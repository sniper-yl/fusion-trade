#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · 退市股日线缺失检测 + 补齐（写库受控，默认 dry-run）

对账口径（逐股 + 逐日）：
  - 窗口 = S2 采集窗口 [last_tdx-15d, delist_date+90d]（覆盖退市前停牌段与退市整理期）
  - 期望 = S2 窗口内 volume>0 的成交日数；实际 = stock_daily 同窗口行数
  - 不一致的码二次拉取逐日明细，missing = 期望日 - 现有日
  - 另比 vendor.last_traded 与 stock_daily.max(trade_date)，定位尾部缺口

写库（仅缺失行）：
  vendor='sina'/'tencent'（按实际源），source='post_close'，filled=0，filled_span=0，
  adj_factor=该股现有最新非空因子（无前值 NULL），level_tag='advice'；
  INSERT OR IGNORE（PK code,trade_date），绝不 UPDATE 现役行。

用法：
  python scripts/slde148_backfill.py            # dry-run
  python scripts/slde148_backfill.py --apply    # 快照 + 写库 + 写后对账
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
DB = ROOT / "data" / "fusiontrader.db"
LATEST = "2026-12-25"


def main() -> int:
    apply = "--apply" in sys.argv
    s2 = json.loads((OUT / "s2_vendor.json").read_text(encoding="utf-8"))
    s3 = json.loads((OUT / "s3_tdx.json").read_text(encoding="utf-8"))

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cal = {r[0] for r in con.execute("select trade_date from trade_calendar where is_open=1")}
    per_code, plan = [], []
    for code, v in s2.items():
        if v.get("used_source") in (None, "fail"):
            per_code.append({"code": code, "error": v.get("error", "no_source")})
            continue
        start, end = v["window"]
        db_rows = con.execute("select trade_date from stock_daily where code=? and trade_date between ? and ? "
                              "order by 1", (code, start, end)).fetchall()
        db_dates = {r[0] for r in db_rows}
        exp = v["n_traded"]
        act = len(db_dates)
        db_last = con.execute("select max(trade_date) from stock_daily where code=?", (code,)).fetchone()[0]
        per_code.append({"code": code, "window": [start, end], "expected": exp, "actual": act,
                         "count_diff": exp - act, "vendor_last": v["last_traded"], "db_last": db_last,
                         "tail_gap": bool(v["last_traded"] and db_last and v["last_traded"] > db_last),
                         "no_db": db_last is None,
                         "used_source": v.get("used_source")})
    con.close()

    # 分类：pre_2010（表起始日前，无行属正常）/ vendor_artifact（非交易日行）/ real_missing
    for p in per_code:
        if "error" in p:
            p["category"] = "no_source"
        elif p["no_db"]:
            p["category"] = "pre_2010"
        elif p.get("tail_gap"):
            p["category"] = "tail_gap"
        elif p.get("count_diff", 0) != 0:
            p["category"] = "count_diff"
        else:
            p["category"] = "ok"
    mismatch = [p for p in per_code if p["category"] in ("tail_gap", "count_diff")]
    (OUT / "backfill_plan.json").write_text(json.dumps(
        {"codes": len(per_code), "with_data": sum(1 for p in per_code if "error" not in p),
         "mismatch": len(mismatch), "per_code": per_code}, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print(f"[plan] S2 码 {len(per_code)}，有源数据 {sum(1 for p in per_code if 'error' not in p)}，"
          f"分类 {dict(Counter(p.get('category') for p in per_code))}")
    for p in mismatch:
        print(f"   {p['code']} [{p['category']}] 窗口{p['window']} 期望{p['expected']} 实际{p['actual']} "
              f"vendor_last={p['vendor_last']} db_last={p['db_last']}")

    if not apply:
        print("[plan] dry-run，未写库")
        return 0

    # ---- 写前快照 ----
    sys.path.insert(0, str(ROOT / "scripts"))
    import db_snapshot
    snap_dir = OUT / "snapshots"
    snap_dir.mkdir(exist_ok=True)
    snap = db_snapshot.snapshot(DB, snap_dir, prefix="slde148", keep=2, verify=True)
    print(f"[snap] {snap}")

    # 缺失明细（只对不一致码逐日拉取；仅接受交易日历内的交易日，剔除供应商非交易日伪行）
    s1 = json.loads((OUT / "s1_exchange.json").read_text(encoding="utf-8"))
    delisted = {r["code"] for r in s1 if r["delist_date"]}
    con0 = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    delisted |= {c for c, out in con0.execute("select code,out_date from stock_meta") if out}
    con0.close()
    missing_rows, artifacts, skipped = [], [], []
    for p in mismatch:
        code = p["code"]
        if code not in delisted:
            skipped.append({"code": code, "reason": "非退市股（stock_meta 无 out_date 且交易所清单无退市日）"})
            continue
        start, end = p["window"]
        v = s2[code]
        sym = code.replace(".", "")
        rows = None
        for attempt, wait in enumerate((1.5, 4, 9), 1):
            try:
                from slde148_s2_retry import sina
                rows = sina(sym, start)
                if rows:
                    break
            except Exception:  # noqa: BLE001
                pass
            try:
                from slde148_s2_vendor import tencent
                rows = tencent(sym, start, end)
                if rows:
                    break
            except Exception:  # noqa: BLE001
                rows = None
            time.sleep(wait)
        if not rows:
            skipped.append({"code": code, "reason": "明细源不可达（sina/tencent 均失败）"})
            continue
        rows = [r for r in rows if r[0] <= end and float(r[5]) > 0]
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        have = {r[0] for r in con.execute("select trade_date from stock_daily where code=?", (code,))}
        con.close()
        for r in rows:
            if r[0] in have:
                continue
            if r[0] not in cal:
                artifacts.append({"code": code, "trade_date": r[0], "reason": "非交易日历交易日"})
                continue
            missing_rows.append((code, r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4]),
                                 float(r[5]), None, v.get("used_source")))
    print(f"[plan] 逐日明细缺失 {len(missing_rows)} 行；非交易日伪行 {len(artifacts)} 行；"
          f"非退市股跳过 {len(skipped)} 码")
    for a in artifacts[:10]:
        print("   artifact", a)
    for s in skipped:
        print("   skip", s)

    con = sqlite3.connect(str(DB))
    cur = con.cursor()
    before = con.execute("select count(*) from stock_daily").fetchone()[0]
    old = {}
    for code, in con.execute("select distinct code from stock_daily").fetchall():
        old[code] = con.execute("select count(*) from stock_daily where code=?", (code,)).fetchone()[0]
    ins = 0
    for code, ds, o, h, l, c, v, amt, src in missing_rows:
        af = con.execute("select adj_factor from stock_daily where code=? and adj_factor is not null "
                         "order by trade_date desc limit 1", (code,)).fetchone()
        cur.execute("insert or ignore into stock_daily (code,trade_date,open,high,low,close,volume,amount,"
                    "vendor,source,filled,filled_span,adj_factor,level_tag) "
                    f"values (?,?,?,?,?,?,?,?,'{src or 'sina'}','post_close',0,0,?,'advice')",
                    (code, ds, o, h, l, c, v, amt, af[0] if af else None))
        ins += cur.rowcount
    con.commit()
    after = con.execute("select count(*) from stock_daily").fetchone()[0]
    print(f"[write] 插入 {ins} 行，总行 {before} -> {after}")
    con.close()

    # 写后：快照 vs 现库，受影响码逐行对拍
    scon = sqlite3.connect(f"file:{snap}?mode=ro", uri=True)
    lcon = sqlite3.connect(str(DB))
    diff = 0
    for code in {r[0] for r in missing_rows}:
        a = scon.execute("select * from stock_daily where code=? order by trade_date", (code,)).fetchall()
        b = lcon.execute("select * from stock_daily where code=? order by trade_date", (code,)).fetchall()
        b_map = {r[1]: r for r in b}
        for r in a:
            if b_map.get(r[1]) != r:
                diff += 1
    scon.close()
    lcon.close()
    print(f"[verify] 现役行对拍差异 {diff}（0=零改动）")
    (OUT / "backfill_result.json").write_text(json.dumps(
        {"snapshot": str(snap), "inserted": ins, "before": before, "after": after,
         "existing_row_diff": diff}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if diff == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
