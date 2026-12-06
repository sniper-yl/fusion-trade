#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-227 B 段 · market_snapshot 建表 + 补数（验收 5/6）

口径裁定（PM-768 §二 R-5）：只建 market_snapshot 一张表，market_daily_summary 作废。
三时段：pre=前一交易日收盘数据、mid=午盘快照（历史日=与 close 同）、close=收盘后终值。
涨跌口径：close vs prev_close（不是 close vs open，修正 L694 原错误）。

六步写库：备份 → 副本验证 → 主库 → 前后指纹 → 差异 → 新锚点。
用法：python scripts/dsde227_market_snapshot.py [--apply]
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "dsde227"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv
TARGET_DAYS = 3  # 最近 N 个交易日（验收5: 3天）


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_fingerprint(conn: sqlite3.Connection, table: str) -> dict:
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        "SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes "
        "FROM data_source_registry ORDER BY name"
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_tables_fingerprint(conn: sqlite3.Connection) -> dict:
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fingerprint(conn, t) for t in tables}


def write_json(obj: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def compute_breadth(conn: sqlite3.Connection, td: str) -> dict:
    """计算 td 当日涨跌家数（close vs prev_close 口径）。

    prev_close = 该票在 stock_daily 中紧邻 td 的前一交易日收盘价（用窗口函数 LAG）。
    零 prev_close（新股首日/停牌复牌首日）不计入 up/down/flat。
    """
    row = conn.execute("""
        SELECT
            SUM(CASE WHEN close > prev_close THEN 1 ELSE 0 END),
            SUM(CASE WHEN close = prev_close THEN 1 ELSE 0 END),
            SUM(CASE WHEN close < prev_close THEN 1 ELSE 0 END),
            SUM(volume),
            SUM(amount),
            SUM(CASE WHEN (close / prev_close - 1) <= -0.095 THEN 1 ELSE 0 END)
        FROM (
            SELECT code, trade_date, close, volume, amount,
                   LAG(close) OVER (PARTITION BY code ORDER BY trade_date) AS prev_close
            FROM stock_daily
            WHERE trade_date <= ?
        ) sub
        WHERE trade_date = ? AND prev_close IS NOT NULL
    """, (td, td)).fetchone()

    up = int(row[0] or 0)
    flat = int(row[1] or 0)
    down = int(row[2] or 0)
    vol = int(row[3] or 0)
    amt = float(row[4] or 0)

    # 涨停/炸板/连板从已有表读（de080 A 段产物）
    limit_up = conn.execute(
        "SELECT COUNT(*) FROM stock_limit_up WHERE trade_date=?", (td,)).fetchone()[0]
    # limit_down：stock_limit_down 表未建（归 P-11），从窗口子查询第 6 列取（跌幅≤-9.5%）
    limit_down = int(row[5] or 0)
    zhaaban = conn.execute(
        "SELECT COUNT(*) FROM stock_zhaaban WHERE trade_date=?", (td,)).fetchone()[0]
    max_board_row = conn.execute(
        "SELECT MAX(lianban) FROM stock_lianban WHERE trade_date=?", (td,)).fetchone()
    max_board = int(max_board_row[0] or 0) if max_board_row else 0
    bomb_rate = round(zhaaban / max(1, limit_up + zhaaban), 4)

    return {
        "up_cnt": up, "down_cnt": down, "flat_cnt": flat,
        "limit_up": limit_up, "limit_down": limit_down,
        "bomb_rate": bomb_rate, "max_board": max_board,
        "amount": amt,
    }


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== DS-DE-227 B 段 market_snapshot ({mode}) {ts} ===")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    # 1) 取最近 TARGET_DAYS 个【有行情的】交易日（11-30 属交易日但 stock_daily 未入库，避免写 0 行）
    recent_days = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date IN "
        "(SELECT trade_date FROM trade_calendar WHERE is_open=1) "
        "ORDER BY trade_date DESC LIMIT ?",
        (TARGET_DAYS,)
    ).fetchall()]
    recent_days.reverse()  # 升序
    print(f"[1] 目标交易日（最近 {TARGET_DAYS} 天有行情）: {recent_days}")

    # 2) 计算三时段数据
    rows_to_insert = []
    for i, td in enumerate(recent_days):
        facts = compute_breadth(conn, td)
        # close: 当日收盘后终值
        rows_to_insert.append((td, "close", facts, td))
        # pre: 前一交易日收盘数据（对历史日=用前一日 facts）
        if i > 0:
            prev_td = recent_days[i - 1]
            prev_facts = compute_breadth(conn, prev_td)
            rows_to_insert.append((td, "pre", prev_facts, td))
        # mid: 历史日 mid=close（无法补历史盘中实时快照）
        rows_to_insert.append((td, "mid", facts, td))
        print(f"    {td} close: up={facts['up_cnt']} down={facts['down_cnt']} "
              f"flat={facts['flat_cnt']} limit_up={facts['limit_up']} "
              f"max_board={facts['max_board']}")

    print(f"[2] 待写入 {len(rows_to_insert)} 行")

    # before_fp 无条件采集（market_snapshot 不存在时其行数=0、md5=SKIPPED，仍进指纹集，防全表误判 changed）
    before_fp = all_tables_fingerprint(conn)
    write_json(before_fp, WORK / f"market_snapshot_fp_before_{ts}.json")

    if not APPLY:
        print("[DRYRUN] 仅预演。加 --apply 写库。")
        conn.close()
        return

    # 3) 六步写库
    backup_path = WORK / f"backup_market_snapshot_{ts}.db"
    print(f"[3] 备份 {backup_path.name} ...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_market_snapshot", keep=2)
    print(f"    md5={md5_file(backup_path)}")

    # 副本验证
    replica_path = WORK / f"replica_market_snapshot_{ts}.db"
    db_snapshot.replica(backup_path, replica_path)
    rc = sqlite3.connect(str(replica_path), timeout=30)
    rc.execute("PRAGMA busy_timeout=30000")
    try:
        rc.execute("BEGIN IMMEDIATE")
        rc.execute("""
            CREATE TABLE IF NOT EXISTS market_snapshot (
                trade_date TEXT NOT NULL,
                session    TEXT NOT NULL,
                up_cnt INTEGER, down_cnt INTEGER, flat_cnt INTEGER,
                limit_up INTEGER, limit_down INTEGER,
                bomb_rate REAL, max_board INTEGER,
                amount REAL,
                created_at TEXT,
                PRIMARY KEY (trade_date, session)
            )
        """)
        # 【DS-DE-241 修正】market_snapshot 是「最近 3 交易日」滚动窗口。窗口滑动时：
        #   ① 旧窗口外行（如 11-25）须删除；② 目标日的旧行须清除——因为 pre/mid/close
        #   三时段组合随窗口滑动变化（如 11-26 在旧窗口有 pre=11-25 事实，新窗口作为首日无 pre），
        #   只 DELETE 窗口外行会残留目标日的旧 pre 行 → 副本行数越界 assert 失败。
        #   故清空全表再 INSERT 目标日 8 行（INSERT OR REPLACE 幂等，重跑不重复）。
        rc.execute("DELETE FROM market_snapshot")
        for td, session, facts, created_at in rows_to_insert:
            rc.execute(
                "INSERT OR REPLACE INTO market_snapshot "
                "(trade_date,session,up_cnt,down_cnt,flat_cnt,limit_up,limit_down,"
                "bomb_rate,max_board,amount,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (td, session, facts["up_cnt"], facts["down_cnt"], facts["flat_cnt"],
                 facts["limit_up"], facts["limit_down"], facts["bomb_rate"],
                 facts["max_board"], facts["amount"], datetime.now().isoformat()))
        rc.commit()
        cnt = rc.execute("SELECT COUNT(*) FROM market_snapshot").fetchone()[0]
        assert cnt == len(rows_to_insert), f"副本行数 {cnt} != 预期 {len(rows_to_insert)}"
        print(f"  副本验证通过：{cnt} 行")
    except Exception as e:
        rc.rollback()
        raise
    finally:
        rc.close()
    replica_path.unlink(missing_ok=True)

    # 主库写入
    conn.execute("PRAGMA busy_timeout=60000")
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS market_snapshot (
            trade_date TEXT NOT NULL,
            session    TEXT NOT NULL,
            up_cnt INTEGER, down_cnt INTEGER, flat_cnt INTEGER,
            limit_up INTEGER, limit_down INTEGER,
            bomb_rate REAL, max_board INTEGER,
            amount REAL,
            created_at TEXT,
            PRIMARY KEY (trade_date, session)
        )
    """)
    # 【DS-DE-241 修正】与副本同口径：清空全表（滚动 3 日窗口，旧 pre/mid/close 组合随窗口滑动失效）
    #   再 INSERT OR REPLACE 目标日（幂等，重跑不重复）。
    conn.execute("DELETE FROM market_snapshot")
    for td, session, facts, created_at in rows_to_insert:
        conn.execute(
            "INSERT OR REPLACE INTO market_snapshot "
            "(trade_date,session,up_cnt,down_cnt,flat_cnt,limit_up,limit_down,"
            "bomb_rate,max_board,amount,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (td, session, facts["up_cnt"], facts["down_cnt"], facts["flat_cnt"],
             facts["limit_up"], facts["limit_down"], facts["bomb_rate"],
             facts["max_board"], facts["amount"], datetime.now().isoformat()))
    conn.commit()

    fp_after = all_tables_fingerprint(conn)
    write_json(fp_after, WORK / f"market_snapshot_fp_after_{ts}.json")

    changed = sorted(t for t in set(fp_after) if t not in before_fp
                     or before_fp[t].get("md5") != fp_after[t].get("md5"))
    print(f"[4] 指纹 changed={changed}")

    anchor = {"ts": ts, "tag": "dsde227_market_snapshot", "backup_md5": md5_file(backup_path),
              "changed": changed, "rows": len(rows_to_insert), "days": recent_days}
    write_json(anchor, WORK / f"market_snapshot_anchor_{ts}.json")
    print(f"[5] 锚点 data/dsde227/market_snapshot_anchor_{ts}.json")
    print("[DONE]")
    conn.close()


if __name__ == "__main__":
    main()
