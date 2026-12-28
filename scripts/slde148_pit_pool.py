#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · PIT 可交易候选池（universe_tradable_pit）

推导规则（写死，派单 §三.4 + R7-5 attempt-3 补正）：
  上市：ipo_date <= t            （北交所取本地首个日线 bar 日；sh/sz 取 stock_meta.ipo_date）
        ipo_date IS NULL 回退：eff_ipo = 该代码首条 volume>0 日线日（first_traded）；
        无任何 volume>0 日线者维持 no_data。输出列 ipo_date 仍保留 stock_meta 原值（NULL），
        仅 listed_at_t / reason / tradable 由 eff_ipo 推导，以把重建差异限于受影响行。
  退市：out_date IS NOT NULL 且 out_date <= t  → 不计入（严格 t < out_date）
  成交：stock_daily 在 t 当日有 volume>0 的行（停牌/无成交不计入；volume=0 标 suspended）
  tradable = 上市 AND 未退市 AND 当日有成交
  reason：not_listed / delisted / suspended（已上市未退市但当日无成交）/ no_data（无任何日线）/ ok

与 universe_snapshot_pit 的关系：
  同 204 个调仓日、同 sh/sz 代码空间，并新增 bj.*（362 只）；本表只回答「当日是否可交易候选」，
  不复刻 included 的市值带/ST/流动性筛选（那是选股层规则，见 rule_version）。

用法：
  python scripts/slde148_pit_pool.py            # dry-run 统计
  python scripts/slde148_pit_pool.py --apply    # 建表/重写本表（不影响其他表）
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
DB = ROOT / "data" / "fusiontrader.db"
TABLE = "universe_tradable_pit"


def main() -> int:
    apply = "--apply" in sys.argv
    bj = json.loads((OUT / "bj_inventory.json").read_text(encoding="utf-8"))
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dates = [r[0] for r in con.execute(f"select distinct rebalance_date from universe_snapshot_pit order by 1")]
    meta = {r[0]: {"exchange": r[1], "ipo": r[2], "out": r[3]}
            for r in con.execute("select code,exchange,ipo_date,out_date from stock_meta")}
    # 退市日补齐：交易所清单优先（stock_meta 对 2026 年新股退市存在滞后，如 002731 萃华退）
    s1 = json.loads((OUT / "s1_exchange.json").read_text(encoding="utf-8"))
    s1d = {r["code"]: r["delist_date"] for r in s1 if r["delist_date"]}
    for code, dt in s1d.items():
        if code in meta and dt and (not meta[code]["out"] or dt < meta[code]["out"]):
            meta[code]["out"] = dt
    for s in bj["stocks"]:
        meta[s["code"]] = {"exchange": "bj", "ipo": s["first"], "out": None}
    dset = set(dates)
    traded: set[tuple[str, str]] = set()
    last_bar: dict[str, str] = {}
    first_traded: dict[str, str] = {}
    for code, td, vol in con.execute("select code, trade_date, volume from stock_daily order by trade_date"):
        last_bar[code] = td
        if vol is not None and vol > 0:
            if code not in first_traded:
                first_traded[code] = td
            if td in dset:
                traded.add((td, code))
    con.close()

    rows = []
    for t in dates:
        for code, m in meta.items():
            ipo, out = m["ipo"], m["out"]
            if not ipo and code not in first_traded:
                reason, listed, delisted, has_trade = "no_data", 0, 0, 0
            else:
                eff_ipo = ipo or first_traded[code]
                listed = 1 if eff_ipo <= t else 0
                delisted = 1 if (out and out <= t) else 0
                has_trade = 1 if (t, code) in traded else 0
                if not listed:
                    reason = "not_listed"
                elif delisted:
                    reason = "delisted"
                elif not has_trade:
                    reason = "suspended" if code in last_bar else "no_data"
                else:
                    reason = "ok"
            rows.append((t, code, m["exchange"], ipo, out, listed, delisted, has_trade,
                         1 if reason == "ok" else 0, reason, "slde148_pit_v1"))

    per_date = {}
    for r in rows:
        d = per_date.setdefault(r[0], {"total": 0, "tradable": 0, "delisted": 0, "suspended": 0, "not_listed": 0})
        d["total"] += 1
        d["tradable"] += r[8]
        d["delisted"] += r[6]
        d["suspended"] += 1 if r[9] == "suspended" else 0
        d["not_listed"] += 1 if r[9] == "not_listed" else 0
    print(f"[pool] 调仓日 {len(dates)}，代码 {len(meta)}，行 {len(rows)}")
    for t in (dates[0], "2015-06-30", "2021-06-30", dates[-1]):
        if t in per_date:
            print(f"   {t}: {per_date[t]}")
    (OUT / "pool_stats.json").write_text(json.dumps(
        {"rows": len(rows), "dates": len(dates), "codes": len(meta), "per_date": per_date},
        ensure_ascii=False, indent=1), encoding="utf-8")
    if not apply:
        print("[pool] dry-run，未写库")
        return 0

    for attempt in range(3):
        con = None
        try:
            con = sqlite3.connect(str(DB), timeout=30000)
            cur = con.cursor()
            cur.execute(f"create table if not exists {TABLE} ("
                        "rebalance_date TEXT NOT NULL, code TEXT NOT NULL, exchange TEXT, ipo_date TEXT, out_date TEXT,"
                        "listed_at_t INTEGER, delisted_before_t INTEGER, traded_at_t INTEGER, tradable INTEGER,"
                        "reason TEXT, source_tag TEXT, PRIMARY KEY (rebalance_date, code))")
            cur.execute(f"delete from {TABLE}")
            cur.executemany(f"insert into {TABLE} values (?,?,?,?,?,?,?,?,?,?,?)", rows)
            con.commit()
            n = cur.execute(f"select count(*) from {TABLE}").fetchone()[0]
            con.close()
            break
        except sqlite3.OperationalError as e:
            if con is not None:
                con.close()
            if "locked" not in str(e).lower() or attempt == 2:
                raise
            import time
            time.sleep(2 * (2 ** attempt))
    print(f"[pool] 写入 {TABLE} {n} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
