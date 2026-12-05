#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-271 · 表 PK 迁移：(code,trade_date) → (code,trade_date,source)

目的：支持多源并存（东财/sina/ths/eastmoney_dc 同 code+trade_date 各存一行，source 区分）
方法：SQLite 12 步迁移（建 V2 → 拷贝数据 → RENAME 原子切换 → 验行数）
铁律：东财既有 192,617 行零改动（md5+行数前后对照）

【备份】执行前必须 cp data/fusiontrader.db data/dsde271_backup_fusiontrader.db
【调用】.venv/bin/python scripts/dsde271_pk_migrate.py [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
TABLE = "stock_l4_fund_flow_eastmoney"
TABLE_V2 = TABLE + "_v2"


def md5_table(con, table: str) -> str:
    h = hashlib.md5()
    for r in con.execute(f"SELECT * FROM {table} ORDER BY code, trade_date, source"):
        h.update(repr(r).encode())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    print(f"=== DS-DE-271 PK 迁移 {TABLE} → {TABLE_V2} ===")

    con = sqlite3.connect(str(DB))
    con.execute("PRAGMA journal_mode=WAL")

    # 前校验
    rows_before = con.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    md5_before = md5_table(con, TABLE)
    em_before = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source='eastmoney'").fetchone()[0]
    print(f"前: 总行 {rows_before}, 东财 {em_before}, md5(前12)={md5_before[:12]}")

    if args.dry_run:
        # 检查是否已迁移
        if con.execute(
                f"SELECT COUNT(*) FROM sqlite_master WHERE name=?",
                (TABLE_V2,)).fetchone()[0]:
            print(f"{TABLE_V2} 已存在（已迁移过），跳过")
        con.close()
        return

    # 检查是否已迁移
    if con.execute(
            f"SELECT COUNT(*) FROM sqlite_master WHERE name=?",
            (TABLE_V2,)).fetchone()[0]:
        print(f"{TABLE_V2} 已存在，跳过迁移")
        con.close()
        return

    # ① 建 V2 表（PK = code+trade_date+source）
    print("① 建 V2 表...")
    con.execute(f"DROP TABLE IF EXISTS {TABLE_V2}")
    con.execute(f"""
    CREATE TABLE {TABLE_V2} (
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
        source TEXT NOT NULL DEFAULT 'eastmoney',
        vendor TEXT NOT NULL DEFAULT 'eastmoney',
        as_of TEXT,
        ingested_at TEXT,
        PRIMARY KEY (code, trade_date, source)
    )""")

    # ② 拷贝数据
    print("② 拷贝数据...")
    con.execute(f"""
    INSERT OR IGNORE INTO {TABLE_V2} (
        code,trade_date,close,pct_chg,main_net_inflow,main_net_inflow_pct,
        super_large_net_inflow,super_large_net_inflow_pct,
        large_net_inflow,large_net_inflow_pct,
        medium_net_inflow,medium_net_inflow_pct,
        small_net_inflow,small_net_inflow_pct,
        source,vendor,as_of,ingested_at
    ) SELECT
        code,trade_date,close,pct_chg,main_net_inflow,main_net_inflow_pct,
        super_large_net_inflow,super_large_net_inflow_pct,
        large_net_inflow,large_net_inflow_pct,
        medium_net_inflow,medium_net_inflow_pct,
        small_net_inflow,small_net_inflow_pct,
        source,vendor,as_of,ingested_at
    FROM {TABLE}""")
    con.commit()

    rows_v2 = con.execute(f"SELECT COUNT(*) FROM {TABLE_V2}").fetchone()[0]
    em_v2 = con.execute(
        f"SELECT COUNT(*) FROM {TABLE_V2} WHERE source='eastmoney'").fetchone()[0]
    print(f"  V2: 总行 {rows_v2}, 东财 {em_v2}")

    # ③ 建索引
    print("③ 建索引...")
    con.execute(
        f"CREATE INDEX IF NOT EXISTS ix_{TABLE_V2}_code "
        f"ON {TABLE_V2}(code)")
    con.execute(
        f"CREATE INDEX IF NOT EXISTS ix_{TABLE_V2}_source "
        f"ON {TABLE_V2}(source)")
    con.commit()

    # ④ 原子切换
    print("④ 原子切换...")
    con.execute(f"PRAGMA foreign_keys=OFF")
    con.execute(f"BEGIN IMMEDIATE")
    con.execute(f"ALTER TABLE {TABLE} RENAME TO {TABLE + '_old_pk'}")
    con.execute(f"ALTER TABLE {TABLE_V2} RENAME TO {TABLE}")
    con.execute(f"COMMIT")

    # ⑤ 重建索引（新表名）
    con.execute(
        f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_code ON {TABLE}(code)")
    con.execute(
        f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_source ON {TABLE}(source)")
    con.commit()

    # ⑥ 验行数
    rows_after = con.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    em_after = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source='eastmoney'").fetchone()[0]
    md5_after = md5_table(con, TABLE)
    print(f"⑥ 后: 总行 {rows_after}, 东财 {em_after}, md5(前12)={md5_after[:12]}")

    ok = (rows_before == rows_after and em_before == em_after
          and md5_before == md5_after)
    print(f"迁移校验: {'✅ 通过' if ok else '❌ 失败'}")
    if not ok:
        print("回滚中...")
        con.execute(f"PRAGMA foreign_keys=OFF")
        con.execute(f"BEGIN IMMEDIATE")
        con.execute(f"DROP TABLE IF EXISTS {TABLE}")
        con.execute(f"ALTER TABLE {TABLE + '_old_pk'} RENAME TO {TABLE}")
        con.execute(f"COMMIT")
        con.execute(f"DROP TABLE IF EXISTS {TABLE_V2}")
        con.commit()
        print("已回滚，表恢复原状")
        con.close()
        sys.exit(1)

    # ⑦ 删旧表
    con.execute(f"DROP TABLE IF EXISTS {TABLE + '_old_pk'}")
    con.commit()
    con.close()
    print(f"✅ 迁移完成，旧表已删，新 PK=(code,trade_date,source)")


if __name__ == "__main__":
    main()
