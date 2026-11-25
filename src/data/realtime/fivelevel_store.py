"""L3 五档盘口实时库存储（DS-DE-136 块 C）。

**选型**：新建独立表 `realtime_five_level_snapshot`（在 `store_sys_realtime.db`），
**不改**现有 `realtime_daily_snapshot`、**不动** `fusiontrader.db` 生产核心表。

理由：
1. 现有 `realtime_daily_snapshot` 被 DS-DEV-011 / DS-DE-108 在途单依赖，
   ALTER TABLE 加列会破坏已有写入管道（R7 风险规避）
2. 五档主键语义 = (code, ts)，与日级快照 (code, trade_date) 不同，独立表语义更清晰
3. R7 只增不改：新建表是"只增"，不删不改任何现有表/列
4. 零写生产业务库核心表（AD-023/R1）

**单源标记（R5/AD-023）**：每行记 `vendor`（tencent/sina/tdx）+ `source`（realtime/realtime_degraded），
单源禁单独持久化当作双源互验（PM-088），复盘按 vendor 分组。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List

from .quote import StockQuote
from .fivelevel import FiveLevelResult

CST = timezone(timedelta(hours=8))

# DDL（R7 只增，幂等）
DDL = """
CREATE TABLE IF NOT EXISTS realtime_five_level_snapshot (
    code            TEXT NOT NULL,
    ts              TEXT NOT NULL,            -- 行情时间戳（ISO 或 tdx HQDate+HQTime 拼接）
    name            TEXT,
    price           REAL,
    bid1_price REAL, bid1_volume INTEGER,
    bid2_price REAL, bid2_volume INTEGER,
    bid3_price REAL, bid3_volume INTEGER,
    bid4_price REAL, bid4_volume INTEGER,
    bid5_price REAL, bid5_volume INTEGER,
    ask1_price REAL, ask1_volume INTEGER,
    ask2_price REAL, ask2_volume INTEGER,
    ask3_price REAL, ask3_volume INTEGER,
    ask4_price REAL, ask4_volume INTEGER,
    ask5_price REAL, ask5_volume INTEGER,
    vendor          TEXT NOT NULL,            -- tencent / sina / tdx（R5 单源标记）
    source          TEXT NOT NULL,            -- realtime / realtime_degraded（R5 source 标记）
    volume_unit     TEXT,                     -- hand / share
    sanity_pass     INTEGER,                  -- 1=通过 0=违规（违规不静默入库）
    sanity_note     TEXT,                     -- sanity 违规明细 JSON
    ingested_at     TEXT NOT NULL,            -- 本行采集落库时刻（UTC+8）
    PRIMARY KEY (code, ts)
);
"""


def ensure_table(conn: sqlite3.Connection) -> None:
    """幂等建表（IF NOT EXISTS）。"""
    conn.execute(DDL)


def upsert_five_level(conn: sqlite3.Connection, results: List[FiveLevelResult],
                      ingested_at: str = None) -> int:
    """批量写入五档快照。仅写 sanity_pass=True 的行（sanity 违规不静默入库，R1/N-5）。

    返回实际写入行数。
    """
    now_iso = ingested_at or datetime.now(CST).isoformat(timespec="seconds")
    written = 0
    for r in results:
        if not r.ok or not r.quote or not r.sanity_pass:
            continue  # 失败/违规行跳过，不写库
        q = r.quote
        conn.execute(
            """INSERT INTO realtime_five_level_snapshot
               (code, ts, name, price,
                bid1_price, bid1_volume, bid2_price, bid2_volume,
                bid3_price, bid3_volume, bid4_price, bid4_volume, bid5_price, bid5_volume,
                ask1_price, ask1_volume, ask2_price, ask2_volume,
                ask3_price, ask3_volume, ask4_price, ask4_volume, ask5_price, ask5_volume,
                vendor, source, volume_unit, sanity_pass, sanity_note, ingested_at)
               VALUES (?,?,?,?,
                       ?,?,?,?,
                       ?,?,?,?,?,?,
                       ?,?,?,?,
                       ?,?,?,?,?,?,
                       ?,?,?,?,?,?)
               ON CONFLICT(code, ts) DO UPDATE SET
                 name=excluded.name, price=excluded.price,
                 bid1_price=excluded.bid1_price, bid1_volume=excluded.bid1_volume,
                 bid2_price=excluded.bid2_price, bid2_volume=excluded.bid2_volume,
                 bid3_price=excluded.bid3_price, bid3_volume=excluded.bid3_volume,
                 bid4_price=excluded.bid4_price, bid4_volume=excluded.bid4_volume,
                 bid5_price=excluded.bid5_price, bid5_volume=excluded.bid5_volume,
                 ask1_price=excluded.ask1_price, ask1_volume=excluded.ask1_volume,
                 ask2_price=excluded.ask2_price, ask2_volume=excluded.ask2_volume,
                 ask3_price=excluded.ask3_price, ask3_volume=excluded.ask3_volume,
                 ask4_price=excluded.ask4_price, ask4_volume=excluded.ask4_volume,
                 ask5_price=excluded.ask5_price, ask5_volume=excluded.ask5_volume,
                 vendor=excluded.vendor, source=excluded.source,
                 volume_unit=excluded.volume_unit, sanity_pass=excluded.sanity_pass,
                 sanity_note=excluded.sanity_note, ingested_at=excluded.ingested_at""",
            (q.code, q.timestamp, q.name, q.price,
             q.bid1_price, q.bid1_volume, q.bid2_price, q.bid2_volume,
             q.bid3_price, q.bid3_volume, q.bid4_price, q.bid4_volume, q.bid5_price, q.bid5_volume,
             q.ask1_price, q.ask1_volume, q.ask2_price, q.ask2_volume,
             q.ask3_price, q.ask3_volume, q.ask4_price, q.ask4_volume, q.ask5_price, q.ask5_volume,
             r.vendor, q.source, r.volume_unit,
             1 if r.sanity_pass else 0,
             json.dumps(r.sanity_violations) if r.sanity_violations else None,
             now_iso))
        written += 1
    return written
