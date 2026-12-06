#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-108 · ① 在 store_sys_realtime.db 建 realtime_daily_snapshot 表（AR-049 §二）。

字段契约 / 主键(code,trade_date) UPSERT / 30 自然日保留窗口，严格照裁定。
不新建库、不改生产库。仅建表，不写数据行（数据行由 r5_realtime_snapshot.py 写）。
"""
import sqlite3
import hashlib
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
RT_DB = ROOT / "data" / "store_sys_realtime.db"
CST = timezone(timedelta(hours=8))

DDL = """
CREATE TABLE IF NOT EXISTS realtime_daily_snapshot (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    amount REAL,
    quote_ts TEXT,
    adj_factor REAL,
    factor_json TEXT,
    signal_direction TEXT,
    source TEXT,
    level_tag TEXT,
    vendor TEXT,
    ingested_at TEXT,
    note TEXT,
    PRIMARY KEY (code, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_rds_trade_date ON realtime_daily_snapshot(trade_date);
"""

RETENTION_DAYS = 30
PURGE_SQL = "DELETE FROM realtime_daily_snapshot WHERE trade_date < date('now', ?)"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main():
    print(f"[DS-DE-108 ①] 建 realtime_daily_snapshot 表 · {datetime.now(CST).isoformat(timespec='seconds')}")
    print(f"  库: {RT_DB}")

    # 备份
    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    bak = db_snapshot.snapshot(RT_DB, ROOT / "data" / "dsde108",
                               "store_sys_realtime_backup_createtable", keep=2)
    print(f"  备份: {bak.name} md5={md5(bak)}")

    conn = sqlite3.connect(str(RT_DB))
    try:
        # 建表
        conn.executescript(DDL)
        conn.commit()
        print("  ✅ 建表 realtime_daily_snapshot 完成（IF NOT EXISTS 幂等）")

        # 验证 schema
        cols = conn.execute("PRAGMA table_info(realtime_daily_snapshot)").fetchall()
        print(f"  字段 {len(cols)} 列:")
        for c in cols:
            print(f"    {c[1]} {c[2]}{' PK' if c[5] else ''}")

        # 挂保留窗口清除（30 自然日）
        cur = conn.execute(PURGE_SQL, (f"-{RETENTION_DAYS} days",))
        conn.commit()
        print(f"  ✅ 30 自然日保留窗口清除已执行（清除 {cur.rowcount} 行超期数据）")

        # 计数
        n = conn.execute("SELECT COUNT(*) FROM realtime_daily_snapshot").fetchone()[0]
        print(f"  当前行数: {n}（建表后应为 0，数据由 r5_realtime_snapshot.py 写）")

    finally:
        conn.close()

    # schema md5 自证
    conn = sqlite3.connect(f"file:{RT_DB}?mode=ro", uri=True)
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='realtime_daily_snapshot'").fetchone()[0]
    conn.close()
    print(f"  表 schema md5: {hashlib.md5(sql.encode()).hexdigest()}")
    print(f"  原 realtime 库改后 md5: {md5(RT_DB)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())