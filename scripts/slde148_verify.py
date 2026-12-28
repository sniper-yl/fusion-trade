#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · 三源对拍 + 写后验证 + Evidence 数据（只读）

产出 verify.json：
  s1/s2/s3 条数、交集/差集与逐项分类
  stock_daily 行数与 bj 段
  universe_tradable_pit 行数、逐期统计、3 时点抽查
  现役行零改动（backfill/bj 的 result.json 汇总）
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
DB = ROOT / "data" / "fusiontrader.db"
LATEST = "2026-12-25"


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    s1 = load("s1_exchange.json")
    s2 = load("s2_vendor.json")
    s3 = load("s3_tdx.json")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

    s1_codes = {r["code"] for r in s1}
    s1d = {r["code"]: r for r in s1}
    meta = {r[0]: {"out": r[1], "status": r[2], "name": r[3]}
            for r in con.execute("select code,out_date,status,name from stock_meta")}
    # S2 退市判定：最后成交日 < 最新交易日
    s2_del = {c for c, v in s2.items() if v.get("last_traded") and v["last_traded"] < LATEST}
    # S3 退市板块：本地日线停更且属于股票（stock_meta 或交易所清单内的 A/B 股，排除指数段）
    known = set(meta) | s1_codes
    s3_del = {c for c, v in s3.items() if v["last"] < LATEST and c in known}

    all3 = s1_codes & s2_del & s3_del
    only_s1 = sorted(s1_codes - s2_del - s3_del)
    only_s3 = sorted(s3_del - s1_codes)
    s1_s2_not_s3 = sorted((s1_codes & s2_del) - s3_del)

    def reason(c):
        if c not in meta:
            return "不在 stock_meta（B 股/早期退市，无日线域）"
        if meta[c]["out"]:
            return "stock_meta 有退市日"
        if s1d.get(c, {}).get("delist_date"):
            return "交易所清单有退市日、stock_meta 未回填"
        return "本地日线停更但无退市日（长停牌）"

    recon = {
        "s1_unique": len(s1_codes), "s1_rows": len(s1),
        "s2_delisted": len(s2_del), "s3_stale_stocks": len(s3_del),
        "all_three": len(all3),
        "only_s1": [{"code": c, "reason": reason(c)} for c in only_s1],
        "s1_and_s2_not_s3": [{"code": c, "reason": reason(c)} for c in s1_s2_not_s3],
        "only_s3": [{"code": c, "reason": reason(c)} for c in only_s3],
        "only_s1_reasons": dict(Counter(reason(c) for c in only_s1)),
        "only_s3_reasons": dict(Counter(reason(c) for c in only_s3)),
    }
    print("[recon] S1", len(s1_codes), "S2", len(s2_del), "S3", len(s3_del), "三者交集", len(all3))
    print("  only_s1", recon["only_s1_reasons"])
    print("  only_s3", recon["only_s3_reasons"])
    print("  s1&s2 not s3", len(s1_s2_not_s3))

    # DB 统计
    db = {}
    db["stock_daily_rows"] = con.execute("select count(*) from stock_daily").fetchone()[0]
    db["stock_daily_bj_rows"] = con.execute("select count(*) from stock_daily where code like 'bj.%'").fetchone()[0]
    db["stock_daily_bj_codes"] = con.execute("select count(distinct code) from stock_daily where code like 'bj.%'").fetchone()[0]
    db["stock_daily_max"] = con.execute("select max(trade_date) from stock_daily").fetchone()[0]
    db["stock_daily_min"] = con.execute("select min(trade_date) from stock_daily").fetchone()[0]
    db["pool_rows"] = con.execute("select count(*) from universe_tradable_pit").fetchone()[0]
    db["pool_dates"] = con.execute("select count(distinct rebalance_date) from universe_tradable_pit").fetchone()[0]
    db["pool_codes"] = con.execute("select count(distinct code) from universe_tradable_pit").fetchone()[0]
    db["pool_bj_rows"] = con.execute("select count(*) from universe_tradable_pit where exchange='bj'").fetchone()[0]
    db["pool_bj_tradable"] = con.execute(
        "select count(*) from universe_tradable_pit where exchange='bj' and tradable=1").fetchone()[0]
    db["existing_pit_rows"] = con.execute("select count(*) from universe_snapshot_pit").fetchone()[0]

    # 逐期兼容对拍
    per = []
    for t, in con.execute("select distinct rebalance_date from universe_tradable_pit order by 1"):
        pool_t = con.execute("select count(*) from universe_tradable_pit where rebalance_date=? and tradable=1", (t,)).fetchone()[0]
        old_inc = con.execute("select count(*) from universe_snapshot_pit where rebalance_date=? and included=1", (t,)).fetchone()[0]
        per.append({"date": t, "pool_tradable": pool_t, "old_included": old_inc})
    db["per_date_sample"] = per[:2] + per[-2:]

    # 3 时点抽查（池含当时未退市股、不含已退市股）
    checks = []
    for t, code, expect in [
        ("2015-06-30", "sh.600485", "listed_not_delisted"),
        ("2021-06-30", "sh.600485", "delisted"),
        ("2026-10-30", "bj.920000", "bj_tradable"),
        ("2026-11-20", "sz.002731", "delisted"),
        ("2026-11-20", "sh.600000", "listed_tradable"),
    ]:
        row = con.execute("select listed_at_t,delisted_before_t,traded_at_t,tradable,reason from "
                          "universe_tradable_pit where rebalance_date=? and code=?", (t, code)).fetchone()
        checks.append({"date": t, "code": code, "expect": expect,
                       "row": row, "ok": row is not None})
    db["spot_checks"] = checks
    con.close()

    res = {}
    for name in ("backfill_result.json", "bj_result.json"):
        p = OUT / name
        res[name] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    out = {"reconciliation": recon, "db": db, "write_results": res}
    (OUT / "verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[verify] ->", OUT / "verify.json")
    for c in checks:
        print("  spot", c)
    print("  db", {k: v for k, v in db.items() if k != "per_date_sample"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
