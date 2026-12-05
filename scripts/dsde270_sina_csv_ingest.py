#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-270 · 新浪 CSV 回补入库（11-30~12-04，source=sina，与 THS/东财 去重并存）

【输入】data/fundflow_backfill/fundflow_sina_1130_1204.csv
   列：code(带点 sh.600000) / opendate(2026-11-30) / netamount / r0_net~r3_net /
        trade / changeratio / turnover / ratioamount
【映射到 stock_l4_fund_flow_eastmoney（schema 18 列）】
   code          ← code（带点，与库内一致，无需转换）
   trade_date    ← opendate
   main_net_inflow      ← netamount（新浪口径 = r0+r1+r2+r3 四档和，**非**东财「主力=超大+大」，口径不同源，E2 不混比）
   main_net_inflow_pct  ← ratioamount × 100（小数→百分比数）
   super_large_net_inflow ← r0_net
   large_net_inflow       ← r1_net
   medium_net_inflow      ← r2_net
   small_net_inflow       ← r3_net
   *_inflow_pct（四档）   ← NULL（CSV 无百分比字段，R1 不造数）
   close                ← trade
   pct_chg              ← changeratio × 100
   source='sina', vendor='sina', as_of=trade_date, ingested_at=now
【去重并存（12-04 等已有 THS 行）】
   同一 (code, trade_date) 已有 ths 行 → 新浪行以不同 source 并存？
   本表 PK=(code,trade_date)（唯一），source 是普通列 → **不能同 PK 并存两源**。
   派单 §二.4「按 PK 去重，新浪仅入库 THS 未覆盖的 code，两源并存」= 12-04 当日
   code 已被 THS 覆盖的 → 新浪不写（保留 THS）；code 未被 THS 覆盖的 → 新浪写入。
   其余四日（11-30/12-01/12-02/12-03）该日无既有行 → 全量写 sina。
   注：12-03 库内是 ths 5220 行 → 同 12-04 去重逻辑（新浪仅补 THS 未覆盖 code）。
【铁律】东财既有行零改动（本脚本只 upsert source=sina 行，绝不动 source in('eastmoney','ths') 已有行；
   写前/后 eastmoney 行 md5 自证）。R1 NULL 不造数。
【调用】.venv/bin/python scripts/dsde270_sina_csv_ingest.py [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_IN = ROOT / "data" / "fundflow_backfill" / "fundflow_sina_1130_1204.csv"
DB = ROOT / "data" / "fusiontrader.db"
TABLE = "stock_l4_fund_flow_eastmoney"

# 派单 §二.2 指定的入库日期（11-30~12-04 五日内，按 PK 去重 THS）
ALL_DATES = ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]


def _num(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "-", "nan", "NULL", "null"):
        return None
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def map_row(r: dict, ing_at: str) -> dict:
    td = r.get("opendate", "").strip()
    close = _num(r.get("trade"))
    chg = _num(r.get("changeratio"))
    return {
        "code": r.get("code", "").strip(),
        "trade_date": td,
        "close": close,
        "pct_chg": (round(chg * 100, 4) if chg is not None else None),
        "main_net_inflow": _num(r.get("netamount")),
        "main_net_inflow_pct": (round(_num(r.get("ratioamount")) * 100, 4)
                                 if _num(r.get("ratioamount")) is not None else None),
        "super_large_net_inflow": _num(r.get("r0_net")),
        "super_large_net_inflow_pct": None,
        "large_net_inflow": _num(r.get("r1_net")),
        "large_net_inflow_pct": None,
        "medium_net_inflow": _num(r.get("r2_net")),
        "medium_net_inflow_pct": None,
        "small_net_inflow": _num(r.get("r3_net")),
        "small_net_inflow_pct": None,
        "source": "sina",
        "vendor": "sina",
        "as_of": td,
        "ingested_at": ing_at,
    }


def emd5(con) -> str:
    """东财既有行（source=eastmoney）指纹，自证零改动。"""
    h = hashlib.md5()
    for r in con.execute(
            f"SELECT * FROM {TABLE} WHERE source='eastmoney' "
            f"ORDER BY code, trade_date"):
        h.update(repr(r).encode())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--csv", default=str(CSV_IN))
    args = ap.parse_args()

    ing_at = datetime.datetime.now().isoformat(timespec="seconds")
    # 读 CSV
    rows = []
    with open(args.csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(map_row(r, ing_at))
    print(f"CSV 读入 {len(rows)} 行")

    if args.dry_run:
        from collections import Counter
        c = Counter(r["trade_date"] for r in rows)
        for d in ALL_DATES:
            print(f"  {d}: {c.get(d,0)}")
        print("  样例行:", {k: rows[0][k] for k in
                            ("code", "trade_date", "close", "main_net_inflow",
                             "super_large_net_inflow", "large_net_inflow",
                             "medium_net_inflow", "small_net_inflow", "source")})
        return

    con = sqlite3.connect(str(DB))
    con.execute("PRAGMA journal_mode=WAL")
    emd5_before = emd5(con)

    # 各日 THS 已覆盖 code 集合（去重依据）
    ths_covered = {}
    for d in ALL_DATES:
        ths_covered[d] = {c for (c,) in con.execute(
            f"SELECT code FROM {TABLE} WHERE trade_date=? AND source='ths'", (d,))}

    # 12-03/12-04 已有 THS 行 → 新浪仅写 THS 未覆盖的 code；11-30/12-01/12-02 全写
    to_write, skipped_dup = [], 0
    for r in rows:
        d = r["trade_date"]
        if r["code"] in ths_covered.get(d, set()):
            skipped_dup += 1
            continue
        to_write.append(r)

    ins = (f"INSERT INTO {TABLE} "
           f"(code,trade_date,close,pct_chg,main_net_inflow,main_net_inflow_pct,"
           f"super_large_net_inflow,super_large_net_inflow_pct,large_net_inflow,"
           f"large_net_inflow_pct,medium_net_inflow,medium_net_inflow_pct,"
           f"small_net_inflow,small_net_inflow_pct,source,vendor,as_of,ingested_at) "
           f"VALUES (:code,:trade_date,:close,:pct_chg,:main_net_inflow,"
           f":main_net_inflow_pct,:super_large_net_inflow,:super_large_net_inflow_pct,"
           f":large_net_inflow,:large_net_inflow_pct,:medium_net_inflow,"
           f":medium_net_inflow_pct,:small_net_inflow,:small_net_inflow_pct,"
           f":source,:vendor,:as_of,:ingested_at) "
           f"ON CONFLICT(code,trade_date) DO NOTHING")
    # DO NOTHING：已有行（含 ths/东财/旧 sina）一律不覆盖，只补新 PK → THS 零改动
    with con:
        con.executemany(ins, to_write)
    emd5_after = emd5(con)

    # 各日行数（source 维度）
    print("\n=== 入库后各日行数（sina/ths 并存口径）===")
    for d in ALL_DATES:
        dist = con.execute(
            f"SELECT source,COUNT(*) FROM {TABLE} WHERE trade_date=? GROUP BY source",
            (d,)).fetchall()
        print(f"  {d}: {dist}  (THS 已覆盖 {len(ths_covered[d])} code)")
    em_rows = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source='eastmoney'").fetchone()[0]
    total = con.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    con.close()

    print(f"\n写入 sina 行 {len(to_write)}，去重跳过 {skipped_dup}（THS 已覆盖 code）")
    print(f"东财既有行 md5 零改动：{emd5_before[:12]}→{emd5_after[:12]} "
          f"{'✅ 一致' if emd5_before==emd5_after else '❌ 变动!'}")
    print(f"东财行 {em_rows}，全表 {total}")


if __name__ == "__main__":
    main()
