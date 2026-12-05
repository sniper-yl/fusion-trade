#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-269 · 通达信分笔自算影子链 · DE 侧入库脚本（80 执行）

【用途】读取 Windows 端回传的 tdx_l4_self_*.csv（tdx_shadow_fetch.py 产出），
       写入影子表 stock_l4_fund_flow_tdx_self（与正式表同构，source='tdx_self'）。
【铁律】
  - 正式表 stock_l4_fund_flow_eastmoney 零改动（本脚本只写影子表，不触正式表）
  - R1 禁造数：CSV 空串/NULL 置 NULL，不填 0、不插值
  - 影子数据不进策略线（src/factors、src/selection 零引用，本脚本不碰）
  - 同一 (code, trade_date) 幂等 upsert
【调用】
  .venv/bin/python scripts/tdx_shadow_ingest.py \
      --csv data/dsde269/tdx_l4_self_YYYYMMDD.csv
  可复跑（幂等）。
【校验】入库前后打印正式表 md5（自证零改动）+ 影子表行数。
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
PROD_DB = ROOT / "data" / "fusiontrader.db"
TABLE = "stock_l4_fund_flow_tdx_self"
SOURCE = "tdx_self"
VENDOR = "tdx"

# 与正式表同构的 13 数据列（+ source/vendor/as_of/ingested_at）
DATA_COLS = [
    "trade_date", "close", "pct_chg",
    "main_net_inflow", "main_net_inflow_pct",
    "super_large_net_inflow", "super_large_net_inflow_pct",
    "large_net_inflow", "large_net_inflow_pct",
    "medium_net_inflow", "medium_net_inflow_pct",
    "small_net_inflow", "small_net_inflow_pct",
]
NUMERIC_COLS = [c for c in DATA_COLS if c != "trade_date"]


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _num(v):
    """CSV 值 → float 或 None（空串/NULL → None，R1 不造数）。"""
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "NULL", "null", "-", "nan", "NaN"):
        return None
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    close REAL,
    pct_chg REAL,
    main_net_inflow REAL,
    main_net_inflow_pct REAL,
    super_large_net_inflow REAL,
    super_large_net_inflow_pct REAL,
    large_net_inflow REAL,
    large_net_inflow_pct REAL,
    medium_net_inflow REAL,
    medium_net_inflow_pct REAL,
    small_net_inflow REAL,
    small_net_inflow_pct REAL,
    source TEXT NOT NULL,
    vendor TEXT NOT NULL,
    as_of TEXT,
    ingested_at TEXT,
    PRIMARY KEY (code, trade_date)
)"""
IDX_SQL = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_code ON {TABLE}(code)"
IDX_SQL_SRC = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_source ON {TABLE}(source)"


def table_md5(con, table: str) -> str:
    """表指纹（对全表排序行 md5），用于自证正式表零改动。"""
    h = hashlib.md5()
    try:
        rows = con.execute(
            f"SELECT * FROM {table} ORDER BY code, trade_date").fetchall()
        for r in rows:
            h.update(repr(r).encode())
        return h.hexdigest()
    except sqlite3.Error as e:
        return f"<err:{e}>"


def main():
    ap = argparse.ArgumentParser(description="DS-DE-269 影子表入库（tdx_self）")
    ap.add_argument("--csv", required=True, help="Windows 回传的 tdx_l4_self CSV")
    ap.add_argument("--dry-run", action="store_true", help="只校验不写库")
    args = ap.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        sys.exit(f"CSV 不存在：{csv_path}（须先回传到 80 data/dsde269/）")

    # 读 CSV
    rows = []
    n_null = 0
    with open(csv_path, encoding="utf-8") as f:
        for rec in csv.DictReader(f):
            code = (rec.get("code") or "").strip()
            td = (rec.get("trade_date") or "").strip()
            if not code or not td:
                continue
            out = {"code": code, "trade_date": td,
                   "source": SOURCE, "vendor": VENDOR,
                   "as_of": td, "ingested_at": _now()}
            any_null = True
            for c in NUMERIC_COLS:
                out[c] = _num(rec.get(c))
                if out[c] is not None:
                    any_null = False
            if any_null:
                n_null += 1
            rows.append(out)
    print(f"CSV 读入 {len(rows)} 行（含 NULL 行 {n_null} 组，R1 如实入库）")
    if not rows:
        sys.exit("CSV 无有效行")

    if args.dry_run:
        print("[dry-run] 不写库。样例行：")
        for r in rows[:3]:
            print("  ", r["code"], r["trade_date"], "main=", r["main_net_inflow"],
                  "close=", r["close"])
        return

    con = sqlite3.connect(str(PROD_DB))
    con.execute("PRAGMA journal_mode=WAL")
    # 正式表 md5（写前）
    prod_md5_before = table_md5(con, "stock_l4_fund_flow_eastmoney")
    # 建影子表
    con.executescript(CREATE_SQL)
    con.execute(IDX_SQL)
    con.execute(IDX_SQL_SRC)

    insert_sql = (f"INSERT INTO {TABLE} "
                  f"(code,trade_date,{','.join(DATA_COLS)},source,vendor,as_of,ingested_at) "
                  f"VALUES (:code,:trade_date,{','.join(DATA_COLS)},:source,:vendor,:as_of,:ingested_at) "
                  f"ON CONFLICT(code,trade_date) DO UPDATE SET "
                  f"{','.join(c+'=excluded.'+c for c in DATA_COLS)}")
    with con:
        con.executemany(insert_sql, rows)

    prod_md5_after = table_md5(con, "stock_l4_fund_flow_eastmoney")
    cnt = con.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    ndates = con.execute(f"SELECT COUNT(DISTINCT trade_date) FROM {TABLE}").fetchone()[0]
    ncodes = con.execute(f"SELECT COUNT(DISTINCT code) FROM {TABLE}").fetchone()[0]
    con.close()

    print(f"入库完成：{TABLE} 共 {cnt} 行（{ndates} 日 × {ncodes} 票）")
    print(f"正式表 md5 零改动自证：{prod_md5_before[:12]}→{prod_md5_after[:12]} "
          f"{'✅ 一致' if prod_md5_before == prod_md5_after else '❌ 变动！'}")


if __name__ == "__main__":
    main()
