#!/usr/bin/env python3
"""
DS-DE-058 · 任务 4：首次灌数前 sync_state 建基准（DS-AR-030 §六.5）
当前 0 行 → 建 5m/1m 各 1 行基准（last_synced_date=NULL, rows=0）
"""
import sqlite3
from datetime import datetime

db = "d:/文档/WorkBuddy/FusionTrader/data/store_sys_realtime.db"
conn = sqlite3.connect(db)
cur = conn.cursor()

cnt = cur.execute("SELECT COUNT(*) FROM sync_state").fetchone()[0]
print(f"sync_state current rows: {cnt}")

if cnt == 0:
    now = datetime.now().isoformat(timespec="seconds")
    cur.execute(
        """INSERT INTO sync_state (freq, last_synced_date, rows, note, updated_at, vendor, source, level_tag)
           VALUES (?, NULL, 0, ?, ?, ?, ?, ?)""",
        ("5m", "DS-DE-058 首次建基准（DS-AR-030 §六.5）", now, "eastmoney_push2", "realtime", "advice"),
    )
    cur.execute(
        """INSERT INTO sync_state (freq, last_synced_date, rows, note, updated_at, vendor, source, level_tag)
           VALUES (?, NULL, 0, ?, ?, ?, ?, ?)""",
        ("1m", "DS-DE-058 首次建基准（DS-AR-030 §六.5）", now, "eastmoney_push2", "realtime", "advice"),
    )
    conn.commit()
    cnt2 = cur.execute("SELECT COUNT(*) FROM sync_state").fetchone()[0]
    print(f"sync_state after baseline: {cnt2} rows")
    for r in cur.execute("SELECT * FROM sync_state").fetchall():
        print(f"  {r}")
else:
    print("baseline already exists, skipping")
    for r in cur.execute("SELECT * FROM sync_state").fetchall():
        print(f"  {r}")

conn.close()
print("Done.")
