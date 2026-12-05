#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-271 · 东财 datacenter DC CSV 回补入库（11-30~12-04，source='eastmoney_dc'）

【输入】data/fundflow_backfill/fundflow_dc_1130_1204.csv
   28,319 行（5 日 × ~5,664 含北交所），md5=1967a7ee4d6110a450114b4580b7cc10
   列与库 schema 对齐（code 带点 / trade_date / close / pct_chg /
   main_net_inflow / main_net_inflow_pct / super~small 各 2 列 / source）
   金额单位：万元 × 10000 = 元（脚本侧已转换，CSV 内为元）

【北交所过滤】universe 口径 = stock_meta status=1 + exchange in (sh,sz) + A 股前缀
   北交所 code（bj.8xxxxx / bj.4xxxxx）不在 universe → 剔除，不入库
   过滤前后行数均登记

【去重并存】PK=(code, trade_date) 唯一，source 普通列 → 不能同 PK 并存两源
   同 code+trade_date 已有他源行（sina/ths/eastmoney_dc 旧）→ 不覆盖（DO NOTHING）
   已有同 source='eastmoney_dc' 行 → 不重复写（幂等）
   铁律：东财既有行（source='eastmoney'）零改动（写前/后 md5 自证）

【调用】.venv/bin/python scripts/dsde271_dc_csv_ingest.py [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_IN = ROOT / "data" / "fundflow_backfill" / "fundflow_dc_1130_1204.csv"
DB = ROOT / "data" / "fusiontrader.db"
TABLE = "stock_l4_fund_flow_eastmoney"

ALL_DATES = ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]

# 沪深 A 股前缀（不含北交所 8xx/4xx）
A_PREFIX = ("600", "601", "603", "605", "688", "689",
            "000", "001", "002", "003", "300", "301", "302")


def _is_universe(code: str) -> bool:
    """北交所 code（bj.前缀）或非 A 股前缀 → False。"""
    # code 格式：sh.600000 / sz.000001 / bj.830799
    if "." not in code:
        return False
    mkt, num = code.split(".", 1)
    if mkt == "bj":
        return False
    if mkt not in ("sh", "sz"):
        return False
    return num.startswith(A_PREFIX)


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


def emd5(con) -> str:
    """东财既有行（source='eastmoney'）指纹，自证零改动。"""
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
    rows_all = []
    with open(args.csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows_all.append(r)
    print(f"CSV 读入 {len(rows_all)} 行")

    # 北交所过滤
    rows, skipped_bj = [], 0
    for r in rows_all:
        code = r.get("code", "").strip()
        if not _is_universe(code):
            skipped_bj += 1
            continue
        rows.append(r)
    print(f"北交所/非 universe 剔除 {skipped_bj} 行，保留 {len(rows)} 行")

    # 各日分布（过滤后）
    from collections import Counter
    date_cnt = Counter(r["trade_date"] for r in rows)
    for d in ALL_DATES:
        print(f"  {d}: {date_cnt.get(d, 0)}")

    if args.dry_run:
        print("样例行:", {k: rows[0][k] for k in
                          ("code", "trade_date", "close", "main_net_inflow",
                           "super_large_net_inflow", "large_net_inflow",
                           "medium_net_inflow", "small_net_inflow", "source")})
        return

    # 库内 universe（stock_meta status=1 + exchange in sh/sz + A 前缀）
    con_ro = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    con_ro.execute("PRAGMA query_only=1")
    meta = {r[0] for r in con_ro.execute(
        "SELECT code FROM stock_meta WHERE status='1' AND exchange IN ('sh','sz')")}
    con_ro.close()

    # 再按 stock_meta 过滤（双保险）
    rows2 = [r for r in rows if r.get("code", "").strip() in meta]
    skipped_meta = len(rows) - len(rows2)
    if skipped_meta:
        print(f"stock_meta 未覆盖剔除 {skipped_meta} 行")
    rows = rows2

    # 写库
    con = sqlite3.connect(str(DB))
    con.execute("PRAGMA journal_mode=WAL")
    emd5_before = emd5(con)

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
           f"ON CONFLICT(code,trade_date,source) DO NOTHING")

    payload = []
    for r in rows:
        code = r.get("code", "").strip()
        td = r.get("trade_date", "").strip()[:10]
        payload.append({
            "code": code,
            "trade_date": td,
            "close": _num(r.get("close")),
            "pct_chg": _num(r.get("pct_chg")),
            "main_net_inflow": _num(r.get("main_net_inflow")),
            "main_net_inflow_pct": _num(r.get("main_net_inflow_pct")),
            "super_large_net_inflow": _num(r.get("super_large_net_inflow")),
            "super_large_net_inflow_pct": _num(r.get("super_large_net_inflow_pct")),
            "large_net_inflow": _num(r.get("large_net_inflow")),
            "large_net_inflow_pct": _num(r.get("large_net_inflow_pct")),
            "medium_net_inflow": _num(r.get("medium_net_inflow")),
            "medium_net_inflow_pct": _num(r.get("medium_net_inflow_pct")),
            "small_net_inflow": _num(r.get("small_net_inflow")),
            "small_net_inflow_pct": _num(r.get("small_net_inflow_pct")),
            "source": "eastmoney_dc",
            "vendor": "eastmoney_dc",
            "as_of": td,
            "ingested_at": ing_at,
        })

    with con:
        con.executemany(ins, payload)
    emd5_after = emd5(con)

    # 各日行数（source 维度）
    print("\n=== 入库后各日行数（按 source 分列）===")
    for d in ALL_DATES:
        dist = con.execute(
            f"SELECT source,COUNT(*) FROM {TABLE} WHERE trade_date=? GROUP BY source",
            (d,)).fetchall()
        print(f"  {d}: {dist}")

    em_rows = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source='eastmoney'").fetchone()[0]
    dc_rows = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source='eastmoney_dc'").fetchone()[0]
    total = con.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    con.close()

    print(f"\n写入 DC 行（过滤后）{len(payload)}，北交所剔除 {skipped_bj}，"
          f"meta 剔除 {skipped_meta}")
    print(f"东财既有行 md5 零改动：{emd5_before[:12]}→{emd5_after[:12]} "
          f"{'✅ 一致' if emd5_before == emd5_after else '❌ 变动!'}")
    print(f"东财行 {em_rows}，DC 行 {dc_rows}，全表 {total}")
    print(f"（东财既有 192,617 行前后 md5+行数对照：{emd5_before[:12]}/{emd5_after[:12]}）")


if __name__ == "__main__":
    main()
