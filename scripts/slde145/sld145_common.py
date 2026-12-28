#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 公共口径与库连接（批次 C-1 单）。

裁定唯一源：架构裁定件（§三 DDL / §四 规格）已在派单 §二、§三 逐条落成 CAVEAT；
派单 §二 CAVEAT 落实清单为最高优先口径。本模块只承载「口径常量 + 只读/写连接 + DDL 读取」，
不含取数逻辑（取数在 sld145_fetch.py）。

纪律：
  - 只写新表 seat_history（回补写入）与 alias 本批新增行；现役三表零写。
  - 只读连接一律 `file:...?mode=ro&query_only=1`；写连接显式 BEGIN IMMEDIATE 单日事务（不与每日更新争锁）。
  - 分钟线库不在本单范围，任何代码都不得触碰。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

REPO_ROOT = Path("/home/super/workbuddy/fusion-trade")
MAIN_DB = REPO_ROOT / "data" / "fusiontrader.db"
WORK_DIR = REPO_ROOT / "data" / "sld145"          # 批次证据目录（JSONL / 报表 / 缺口清单）
SEAT_HISTORY = "stock_lhb_seat_history"
SEAT_TABLE = "stock_lhb_seat"
ALIAS_TABLE = "stock_lhb_seat_alias"
DETAIL_TABLE = "stock_lhb_detail"

START_DATE = "2005-01-19"

PSEUDO_CODES = {"10000128629", "99999"}  # 已知伪码集；新发现须登记缺口/异常清单后才可加入（禁静默丢行）
INST_AGG_CODE = "0"                      # 机构专用聚合码 → S0 / institution / 行保留（CAVEAT-6）
NORTHBOUND_NAMES = {"沪股通专用", "深股通专用", "沪股通", "深股通",
                    "沪股通投资者", "深股通投资者"}


def ro_conn(db: Path = MAIN_DB) -> sqlite3.Connection:
    """只读连接（不做写锁，不产生 -wal/-shm）。"""
    return sqlite3.connect(f"file:{db}?mode=ro&query_only=1", uri=True, timeout=30)


def rw_conn(db: Path = MAIN_DB) -> sqlite3.Connection:
    """写连接：WAL + busy_timeout，事务由调用方显式 BEGIN IMMEDIATE / COMMIT。"""
    con = sqlite3.connect(str(db), timeout=120)
    con.execute("PRAGMA busy_timeout=120000")
    return con


def table_columns(con: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def readonly_fingerprint(con: sqlite3.Connection, table: str) -> dict:
    """现役表零写对拍指纹：列数 + 行数 + 全列文本拼接聚合（只读聚合，不落盘、不改表）。"""
    cols = table_columns(con, table)
    expr = " || '|' || ".join(f"coalesce(cast({c} as text),'')" for c in cols)
    row = con.execute(f"SELECT count(*), coalesce(sum(length({expr})), 0), "
                      f"coalesce(max({expr}), '') FROM {table}").fetchone()
    import hashlib
    return {"table": table, "cols": len(cols), "rows": row[0],
            "shape": row[1], "sample_md5": hashlib.md5(row[2].encode()).hexdigest()}