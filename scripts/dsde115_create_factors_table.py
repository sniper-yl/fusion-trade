#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-115 · ① 在 store_sys_realtime.db 建 post_close_daily_factors 表。

落点=实时库（precheck.json §1 GREEN：生产库文件零触碰，mtime 不变为最强证据）。
口径=raw 未复权 + src.indicators.compute_all 唯一入口（precheck.json §4 绑定契约，
price_caliber 列显式固化禁漂移）。主键 (code, trade_date) UPSERT 幂等。
30 自然日保留窗口与 A 侧 realtime_daily_snapshot 对称。
仅建表不写数据行（数据行由 dsde115_post_close_factors.py 盘后作业写）。
"""
import sqlite3
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
RT_DB = ROOT / "data" / "store_sys_realtime.db"
CST = timezone(timedelta(hours=8))

DDL = """
CREATE TABLE IF NOT EXISTS post_close_daily_factors (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    factor_json TEXT NOT NULL,
    price_caliber TEXT NOT NULL DEFAULT 'raw',
    source_tag TEXT NOT NULL,
    hist_rows INTEGER,
    as_of TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    note TEXT,
    PRIMARY KEY (code, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_pcdf_trade_date ON post_close_daily_factors(trade_date);
"""

RETENTION_DAYS = 30
PURGE_SQL = "DELETE FROM post_close_daily_factors WHERE trade_date < date('now', ?)"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main():
    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    ev = ROOT / "data" / "dsde115"
    ev.mkdir(parents=True, exist_ok=True)

    # 备份实时库（建表前）
    bak = db_snapshot.snapshot(RT_DB, ev, "store_sys_realtime_backup_createtable", keep=2)
    md5_before_db = md5(RT_DB)

    conn = sqlite3.connect(str(RT_DB))
    try:
        conn.executescript(DDL)
        conn.commit()
        cols = conn.execute("PRAGMA table_info(post_close_daily_factors)").fetchall()
        cur = conn.execute(PURGE_SQL, (f"-{RETENTION_DAYS} days",))
        conn.commit()
        n = conn.execute("SELECT COUNT(*) FROM post_close_daily_factors").fetchone()[0]
    finally:
        conn.close()

    ro = sqlite3.connect(f"file:{RT_DB}?mode=ro", uri=True)
    sql = ro.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='post_close_daily_factors'").fetchone()[0]
    ro.close()

    out = {
        "ran_at": datetime.now(CST).isoformat(timespec="seconds"),
        "db": str(RT_DB),
        "backup": str(bak),
        "backup_md5": md5(bak),
        "db_md5_before": md5_before_db,
        "db_md5_after": md5(RT_DB),
        "columns": [{"name": c[1], "type": c[2], "pk": bool(c[5])} for c in cols],
        "schema_md5": hashlib.md5(sql.encode()).hexdigest(),
        "purged_rows": cur.rowcount,
        "row_count_after": n,
        "note": "仅建表零数据行（R1）；数据行由盘后 T+1 作业写入",
    }
    (ev / f"create_table_summary_{ts}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
