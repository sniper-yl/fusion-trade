#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-293 · 六大数据源补齐（数据侧落库 + 对账）— 数据工程

派单：虚拟团队/流转/派单-DS-DE-293-六大数据源补齐-数据工程.md（PM-1240 立单，索引 #614）

六源落库口径（**只写新表，不改既有表 schema、不覆盖既有数据、不造数**）：

  1. 板块热力日历   → sector_heat_calendar
     源：daily_market_cap × stock_industry.sw_l1
     口径＝GET /api/sector/heat 同源聚合（行业流通市值合计 + 成分数），
     由「端点只给最新日」扩展为「逐交易日历」，字段口径未变，另加 heat_rank（当日名次）。
  2. 资金流板块表   → moneyflow_sector
     源：stock_l4_fund_flow_eastmoney × stock_industry.sw_l1
     主力/超大单/大单/中单/小单净流入求和（板块×日线，a/b/c 量级齐备）。
  3. 连板历史       → board_history + board_calendar
     源：stock_lianban（231083 行，无重复键）× trade_calendar（仅作交易日判定）。
  4. 回测净值/月度  → backtest_equity_snapshot + backtest_equity_monthly
     源：data/dsde288/s3_threshold_equity.json（真实 full-curve artifact）
        + backtest_trades 已平仓重建（与 GET /api/backtest/equity 兜底同算法）。
     partial/original 标记随行落库，禁把重建曲线冒充原始逐日 mark-to-market。
  5. 参数扫描       → param_scan_results
     源：data/dsde288/parameter_grid.json（20 格真实回测网格，DS-DE-288 基线口径）。
  6. 设置配置读写   → settings_kv + settings_history
     源：config/*.yaml|json 真实配置文件（叶子键扁平化 + JSON 整档）。
     写前读快照对比 + history 追加 + 删除项永不删除（软删 deleted=1）由
     scripts/dsde293/settings_kv.py 承担。

用法：
    python scripts/dsde293/build_six_sources.py --dry-run     # 只算不写（默认）
    python scripts/dsde293/build_six_sources.py --apply        # 写库（先快照 + 进程锁 + 对账）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "dsde293"))

import db_snapshot  # noqa: E402

DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "dsde293"
SNAP = OUT / "snapshots"
ARTIFACT_CURVE = ROOT / "data" / "dsde288" / "s3_threshold_equity.json"
ARTIFACT_GRID = ROOT / "data" / "dsde288" / "parameter_grid.json"

NEW_TABLES = (
    "sector_heat_calendar",
    "moneyflow_sector",
    "board_history",
    "board_calendar",
    "backtest_equity_snapshot",
    "backtest_equity_monthly",
    "param_scan_results",
    "settings_kv",
    "settings_history",
)

DDL = """
CREATE TABLE IF NOT EXISTS sector_heat_calendar (
    trade_date      TEXT NOT NULL,
    sector_code     TEXT NOT NULL,
    sector_name     TEXT NOT NULL,
    total_mv        REAL,
    n_members       INTEGER NOT NULL,
    heat_rank       INTEGER,
    is_unclassified INTEGER NOT NULL DEFAULT 0,
    source_tag      TEXT NOT NULL,
    caliber_note    TEXT,
    ingested_at     TEXT NOT NULL,
    PRIMARY KEY (trade_date, sector_code)
);

CREATE TABLE IF NOT EXISTS moneyflow_sector (
    trade_date             TEXT NOT NULL,
    sector_code            TEXT NOT NULL,
    sector_name            TEXT NOT NULL,
    main_net_inflow        REAL,
    super_large_net_inflow REAL,
    large_net_inflow       REAL,
    medium_net_inflow      REAL,
    small_net_inflow       REAL,
    n_members              INTEGER NOT NULL,
    n_members_total        INTEGER,
    flow_rank              INTEGER,
    is_unclassified        INTEGER NOT NULL DEFAULT 0,
    source_tag             TEXT NOT NULL,
    caliber_note           TEXT,
    ingested_at            TEXT NOT NULL,
    PRIMARY KEY (trade_date, sector_code)
);

CREATE TABLE IF NOT EXISTS board_history (
    code                TEXT NOT NULL,
    trade_date          TEXT NOT NULL,
    board               TEXT NOT NULL,
    lianban             INTEGER NOT NULL,
    prev_lianban        INTEGER,
    prev_trade_date     TEXT,
    is_continuation     INTEGER NOT NULL,
    max_lianban_history INTEGER,
    source_tag          TEXT NOT NULL,
    caliber_note        TEXT,
    ingested_at         TEXT NOT NULL,
    PRIMARY KEY (code, trade_date)
);

CREATE TABLE IF NOT EXISTS board_calendar (
    trade_date        TEXT NOT NULL,
    board             TEXT NOT NULL,
    in_trade_calendar INTEGER,
    n_stocks          INTEGER NOT NULL,
    n_first_board     INTEGER NOT NULL,
    n_second_plus     INTEGER NOT NULL,
    n_continuation    INTEGER NOT NULL,
    max_lianban       INTEGER,
    source_tag        TEXT NOT NULL,
    caliber_note      TEXT,
    ingested_at       TEXT NOT NULL,
    PRIMARY KEY (trade_date, board)
);

CREATE TABLE IF NOT EXISTS backtest_equity_snapshot (
    run_id                    TEXT NOT NULL,
    trade_date                TEXT NOT NULL,
    equity                    REAL NOT NULL,
    pnl_day                   REAL,
    source                    TEXT NOT NULL,
    partial                   INTEGER NOT NULL,
    original_backtest_equity  INTEGER NOT NULL,
    matching_backtest_results_id INTEGER,
    note                      TEXT,
    ingested_at               TEXT NOT NULL,
    PRIMARY KEY (run_id, trade_date, source)
);

CREATE TABLE IF NOT EXISTS backtest_equity_monthly (
    run_id                    TEXT NOT NULL,
    month                     TEXT NOT NULL,
    equity_start              REAL,
    equity_end                REAL,
    pnl_month                 REAL,
    ret_month                 REAL,
    n_trades                  INTEGER,
    source                    TEXT NOT NULL,
    partial                   INTEGER NOT NULL,
    matching_backtest_results_id INTEGER,
    ingested_at               TEXT NOT NULL,
    PRIMARY KEY (run_id, month, source)
);

CREATE TABLE IF NOT EXISTS param_scan_results (
    scan_id            TEXT NOT NULL,
    top_n              INTEGER NOT NULL,
    stop_loss_pct      REAL NOT NULL,
    x                  REAL,
    y                  REAL,
    value              REAL,
    annual_return      REAL,
    annual_return_pct  REAL,
    total_return       REAL,
    max_drawdown       REAL,
    sharpe             REAL,
    n_trades           INTEGER,
    n_stop_loss_trades INTEGER,
    n_open_positions   INTEGER,
    n_unfilled         INTEGER,
    strategy           TEXT,
    start_date         TEXT,
    end_date           TEXT,
    initial_capital    REAL,
    slippage           REAL,
    commission         REAL,
    source_artifact    TEXT NOT NULL,
    source_tag         TEXT NOT NULL,
    ingested_at        TEXT NOT NULL,
    PRIMARY KEY (scan_id, top_n, stop_loss_pct)
);

CREATE TABLE IF NOT EXISTS settings_kv (
    key         TEXT PRIMARY KEY,
    value_json  TEXT NOT NULL,
    value_type  TEXT NOT NULL,
    source_file TEXT NOT NULL,
    source_md5  TEXT,
    deleted     INTEGER NOT NULL DEFAULT 0,
    revision    INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    updated_by  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    key           TEXT NOT NULL,
    op            TEXT NOT NULL,
    old_value_json TEXT,
    new_value_json TEXT,
    at            TEXT NOT NULL,
    actor         TEXT NOT NULL,
    reason        TEXT,
    source_file   TEXT
);
"""

HEAT_CALIBER = ("口径＝GET /api/sector/heat 同源聚合：行业流通市值合计（daily_market_cap）"
                 "× stock_industry.sw_l1；由「最新日」扩展为逐交易日历，字段口径未改")
FLOW_CALIBER = ("口径＝stock_l4_fund_flow_eastmoney 板块×日线：主力/超大单/大单/中单/小单净流入求和；"
                "板块＝stock_industry.sw_l1（NULL→未分类，同 /api/sector/heat 口径）")
BOARD_CALIBER = ("口径＝stock_lianban 原样（board=板块类型，lianban=连板数）；"
                 "prev_lianban/max_lianban_history 为同标的按日累计派生，不改源值")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ro(db: Path = DB) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def table_names(con: sqlite3.Connection) -> list[str]:
    return [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def table_digest(con: sqlite3.Connection, table: str) -> tuple[int, str]:
    """逐行 sha256 摘要（rowid 序），返回 (行数, 摘要)。"""
    h = hashlib.sha256()
    n = 0
    cur = con.execute(f'SELECT * FROM "{table}" ORDER BY rowid')
    for row in cur:
        h.update(repr(tuple(row)).encode("utf-8", "replace"))
        h.update(b"\x1e")
        n += 1
    return n, h.hexdigest()


def digest_all(con: sqlite3.Connection) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for t in table_names(con):
        n, d = table_digest(con, t)
        out[t] = {"rows": n, "sha256": d}
    return out


# --------------------------------------------------------------------------
# 六源落库
# --------------------------------------------------------------------------
def fill_sector_heat_calendar(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM sector_heat_calendar")
    con.execute(
        """
        INSERT INTO sector_heat_calendar
            (trade_date, sector_code, sector_name, total_mv, n_members, heat_rank,
             is_unclassified, source_tag, caliber_note, ingested_at)
        SELECT trade_date, sector, sector, total_mv, n_members, heat_rank, is_unc,
               'daily_market_cap+stock_industry.sw_l1', ?, ?
        FROM (
            SELECT m.trade_date AS trade_date,
                   COALESCE(i.sw_l1, '未分类') AS sector,
                   SUM(m.circulating_mv) AS total_mv,
                   COUNT(*) AS n_members,
                   CASE WHEN i.sw_l1 IS NULL THEN 1 ELSE 0 END AS is_unc,
                   RANK() OVER (PARTITION BY m.trade_date ORDER BY SUM(m.circulating_mv) DESC) AS heat_rank
            FROM daily_market_cap m
            LEFT JOIN stock_industry i ON i.code = m.code
            GROUP BY m.trade_date, COALESCE(i.sw_l1, '未分类')
        )
        """,
        (HEAT_CALIBER, ts),
    )
    row = con.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT sector_code) "
        "FROM sector_heat_calendar").fetchone()
    return {"table": "sector_heat_calendar", "rows": row[0], "date_min": row[1],
            "date_max": row[2], "sectors": row[3]}


def fill_moneyflow_sector(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM moneyflow_sector")
    con.execute(
        """
        INSERT INTO moneyflow_sector
            (trade_date, sector_code, sector_name, main_net_inflow, super_large_net_inflow,
             large_net_inflow, medium_net_inflow, small_net_inflow, n_members, n_members_total,
             flow_rank, is_unclassified, source_tag, caliber_note, ingested_at)
        SELECT trade_date, sector, sector, main_sum, super_sum, large_sum, medium_sum, small_sum,
               n_members, total_members, flow_rank, is_unc,
               'stock_l4_fund_flow_eastmoney+stock_industry.sw_l1', ?, ?
        FROM (
            SELECT f.trade_date AS trade_date,
                   COALESCE(i.sw_l1, '未分类') AS sector,
                   SUM(f.main_net_inflow) AS main_sum,
                   SUM(f.super_large_net_inflow) AS super_sum,
                   SUM(f.large_net_inflow) AS large_sum,
                   SUM(f.medium_net_inflow) AS medium_sum,
                   SUM(f.small_net_inflow) AS small_sum,
                   COUNT(DISTINCT f.code) AS n_members,
                   (SELECT COUNT(*) FROM stock_industry i2
                     WHERE COALESCE(i2.sw_l1, '未分类') = COALESCE(i.sw_l1, '未分类')) AS total_members,
                   CASE WHEN i.sw_l1 IS NULL THEN 1 ELSE 0 END AS is_unc,
                   RANK() OVER (PARTITION BY f.trade_date ORDER BY SUM(f.main_net_inflow) DESC) AS flow_rank
            FROM stock_l4_fund_flow_eastmoney f
            LEFT JOIN stock_industry i ON i.code = f.code
            GROUP BY f.trade_date, COALESCE(i.sw_l1, '未分类')
        )
        """,
        (FLOW_CALIBER, ts),
    )
    row = con.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT sector_code) "
        "FROM moneyflow_sector").fetchone()
    return {"table": "moneyflow_sector", "rows": row[0], "date_min": row[1],
            "date_max": row[2], "sectors": row[3]}


def fill_board_history(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM board_history")
    con.execute(
        """
        INSERT INTO board_history
            (code, trade_date, board, lianban, prev_lianban, prev_trade_date,
             is_continuation, max_lianban_history, source_tag, caliber_note, ingested_at)
        SELECT code, trade_date, board, lianban, prev_lianban, prev_trade_date,
               CASE WHEN prev_lianban IS NOT NULL AND lianban = prev_lianban + 1 THEN 1 ELSE 0 END,
               max_h, 'stock_lianban', ?, ?
        FROM (
            SELECT code, trade_date, board, lianban,
                   LAG(lianban) OVER (PARTITION BY code ORDER BY trade_date) AS prev_lianban,
                   LAG(trade_date) OVER (PARTITION BY code ORDER BY trade_date) AS prev_trade_date,
                   MAX(lianban) OVER (PARTITION BY code ORDER BY trade_date
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS max_h
            FROM stock_lianban
        )
        """,
        (BOARD_CALIBER, ts),
    )
    row = con.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT code), "
        "SUM(is_continuation) FROM board_history").fetchone()
    return {"table": "board_history", "rows": row[0], "date_min": row[1], "date_max": row[2],
            "codes": row[3], "continuations": row[4]}


def fill_board_calendar(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM board_calendar")
    con.execute(
        """
        INSERT INTO board_calendar
            (trade_date, board, in_trade_calendar, n_stocks, n_first_board, n_second_plus,
             n_continuation, max_lianban, source_tag, caliber_note, ingested_at)
        SELECT h.trade_date, h.board,
               (SELECT c.is_open FROM trade_calendar c WHERE c.trade_date = h.trade_date),
               h.n_stocks, h.n_first, h.n_second, h.n_cont, h.max_lb,
               'stock_lianban+trade_calendar', ?, ?
        FROM (
            SELECT trade_date, board,
                   COUNT(*) AS n_stocks,
                   SUM(CASE WHEN lianban = 1 THEN 1 ELSE 0 END) AS n_first,
                   SUM(CASE WHEN lianban >= 2 THEN 1 ELSE 0 END) AS n_second,
                   SUM(CASE WHEN is_continuation = 1 THEN 1 ELSE 0 END) AS n_cont,
                   MAX(lianban) AS max_lb
            FROM board_history
            GROUP BY trade_date, board
        ) h
        """,
        (BOARD_CALIBER, ts),
    )
    row = con.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT board), "
        "SUM(in_trade_calendar IS NULL) FROM board_calendar").fetchone()
    return {"table": "board_calendar", "rows": row[0], "date_min": row[1], "date_max": row[2],
            "boards": row[3], "calendar_missing": row[4]}


def _reconstructed_curves(con: sqlite3.Connection) -> list[dict]:
    """与 web/server.py::_reconstruct_realized_equity 同算法的已实现净值重建。"""
    curves: list[dict] = []
    for r in con.execute(
        "SELECT id, initial_capital, start_date FROM backtest_results ORDER BY id"
    ).fetchall():
        trades = con.execute(
            """SELECT entry_date, exit_date, pnl FROM backtest_trades
               WHERE run_id=? AND exit_date IS NOT NULL AND pnl IS NOT NULL
               ORDER BY exit_date, id""", (r["id"],)).fetchall()
        if not trades:
            continue
        initial = float(r["initial_capital"] or 0.0)
        start = r["start_date"]
        pnl_by_date: dict[str, float] = {}
        for t in trades:
            pnl_by_date[str(t["exit_date"])] = pnl_by_date.get(str(t["exit_date"]), 0.0) + float(t["pnl"])
        curve = [{"d": str(start), "equity": round(initial, 4)}] if start else []
        equity = initial
        for d, pnl in sorted(pnl_by_date.items()):
            equity += pnl
            curve.append({"d": d, "equity": round(equity, 4)})
        curves.append({
            "run_id": str(r["id"]), "curve": curve, "initial_capital": initial,
            "n_trades": len(trades),
            "trades_by_month": _trades_by_month(con, r["id"]),
        })
    return curves


def _trades_by_month(con: sqlite3.Connection, run_id: int) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in con.execute(
        "SELECT exit_date FROM backtest_trades WHERE run_id=? AND exit_date IS NOT NULL", (run_id,)
    ).fetchall():
        m = str(t["exit_date"])[:7]
        out[m] = out.get(m, 0) + 1
    return out


def fill_backtest_equity(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM backtest_equity_snapshot")
    con.execute("DELETE FROM backtest_equity_monthly")
    summary = {"artifact": None, "reconstructed": [], "monthly_rows": 0, "snapshot_rows": 0}

    # (a) DS-DE-288 真实 full-curve artifact（端点 /api/backtest/equity 读取的同一文件）
    if ARTIFACT_CURVE.exists():
        payload = json.loads(ARTIFACT_CURVE.read_text(encoding="utf-8"))
        run_id = str(payload.get("run_id") or "s3_threshold")
        src = "dsde288_artifact_full_curve"
        curve = payload.get("equity_curve") or []
        rows = []
        prev = None
        for pt in curve:
            eq = float(pt["equity"])
            rows.append((run_id, str(pt["d"]), eq,
                         None if prev is None else round(eq - prev, 6), src,
                         1 if payload.get("partial") else 0,
                         1 if payload.get("original_backtest_equity") else 0,
                         payload.get("matching_backtest_results_id"),
                         payload.get("note"), ts))
            prev = eq
        con.executemany(
            """INSERT OR REPLACE INTO backtest_equity_snapshot
               (run_id, trade_date, equity, pnl_day, source, partial,
                original_backtest_equity, matching_backtest_results_id, note, ingested_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)
        summary["artifact"] = {"run_id": run_id, "points": len(rows),
                               "partial": bool(payload.get("partial")),
                               "original_backtest_equity": bool(payload.get("original_backtest_equity")),
                               "source": payload.get("source"),
                               "file": str(ARTIFACT_CURVE.relative_to(ROOT))}

    # (b) backtest_trades 已平仓重建（partial=1，非原始 mark-to-market）
    for c in _reconstructed_curves(con):
        src = "reconstructed_closed_trade_realized"
        rows = []
        prev = None
        for pt in c["curve"]:
            eq = float(pt["equity"])
            rows.append((c["run_id"], str(pt["d"]), eq,
                         None if prev is None else round(eq - prev, 6), src, 1, 0, None,
                         "真实已平仓交易重建已实现净值；不是原始逐日 mark-to-market；未平仓与日内波动未纳入", ts))
            prev = eq
        con.executemany(
            """INSERT OR REPLACE INTO backtest_equity_snapshot
               (run_id, trade_date, equity, pnl_day, source, partial,
                original_backtest_equity, matching_backtest_results_id, note, ingested_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)
        summary["reconstructed"].append({"run_id": c["run_id"], "points": len(rows),
                                          "n_trades": c["n_trades"]})

    # (c) 月度 equity（逐月首末权益 + 月度盈亏 + 月收益率）
    monthly_rows = []
    for run_id, source, d, eq in con.execute(
            "SELECT run_id, source, trade_date, equity FROM backtest_equity_snapshot "
            "ORDER BY run_id, source, trade_date").fetchall():
        monthly_rows.append((run_id, source, d[:7], eq))
    by_key: dict[tuple[str, str, str], list[float]] = {}
    for run_id, source, month, eq in monthly_rows:
        by_key.setdefault((run_id, source, month), []).append(eq)
    trades_by_month = {}
    for c in _reconstructed_curves(con):
        trades_by_month[(c["run_id"], "reconstructed_closed_trade_realized")] = c["trades_by_month"]
    mrows = []
    for (run_id, source, month), eqs in by_key.items():
        eq_start, eq_end = eqs[0], eqs[-1]
        pnl = round(eq_end - eq_start, 6)
        ret = (pnl / eq_start) if eq_start else None
        n_tr = trades_by_month.get((run_id, source), {}).get(month)
        mrows.append((run_id, month, eq_start, eq_end, pnl, ret, n_tr, source,
                      1 if source.startswith("reconstructed") else 0, None, ts))
    con.executemany(
        """INSERT OR REPLACE INTO backtest_equity_monthly
           (run_id, month, equity_start, equity_end, pnl_month, ret_month, n_trades,
            source, partial, matching_backtest_results_id, ingested_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""", mrows)
    summary["monthly_rows"] = len(mrows)
    summary["snapshot_rows"] = con.execute("SELECT COUNT(*) FROM backtest_equity_snapshot").fetchone()[0]
    return {"table": "backtest_equity_snapshot+backtest_equity_monthly", **summary}


def fill_param_scan(con: sqlite3.Connection, ts: str) -> dict:
    con.execute("DELETE FROM param_scan_results")
    payload = json.loads(ARTIFACT_GRID.read_text(encoding="utf-8"))
    scan_id = "dsde288_pheat_topn_x_stoploss"
    rows = []
    for it in payload.get("items") or []:
        rows.append((scan_id, int(it["top_n"]), float(it["stop_loss_pct"]), it.get("x"), it.get("y"),
                     it.get("value"), it.get("annual_return"), it.get("annual_return_pct"),
                     it.get("total_return"), it.get("max_drawdown"), it.get("sharpe"),
                     it.get("n_trades"), it.get("n_stop_loss_trades"), it.get("n_open_positions"),
                     it.get("n_unfilled"), payload.get("strategy"), payload.get("start"),
                     payload.get("end"), payload.get("initial_capital"), payload.get("slippage"),
                     payload.get("commission"), str(ARTIFACT_GRID.relative_to(ROOT)),
                     payload.get("source", ""), ts))
    con.executemany(
        """INSERT OR REPLACE INTO param_scan_results
           (scan_id, top_n, stop_loss_pct, x, y, value, annual_return, annual_return_pct,
            total_return, max_drawdown, sharpe, n_trades, n_stop_loss_trades, n_open_positions,
            n_unfilled, strategy, start_date, end_date, initial_capital, slippage, commission,
            source_artifact, source_tag, ingested_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
    return {"table": "param_scan_results", "rows": len(rows), "scan_id": scan_id,
            "grid": payload.get("top_n_grid"), "stop_loss_grid": payload.get("stop_loss_grid"),
            "value": payload.get("value")}


def fill_settings(con: sqlite3.Connection, ts: str, actor: str = "de") -> dict:
    """配置真实文件 → settings_kv（叶子扁平化 + JSON 整档）；删除项永不删除。"""
    from settings_kv import seed_from_config  # 同目录模块

    n_keys, n_hist, files, skipped = seed_from_config(con, ts=ts, actor=actor)
    return {"table": "settings_kv+settings_history", "keys": n_keys, "history": n_hist,
            "files": files, "skipped_soft_deleted": skipped}


def run_fill(con: sqlite3.Connection, ts: str) -> dict:
    out = {
        "sector_heat_calendar": fill_sector_heat_calendar(con, ts),
        "moneyflow_sector": fill_moneyflow_sector(con, ts),
        "board_history": fill_board_history(con, ts),
        "board_calendar": fill_board_calendar(con, ts),
        "backtest_equity": fill_backtest_equity(con, ts),
        "param_scan_results": fill_param_scan(con, ts),
        "settings_kv": fill_settings(con, ts),
    }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DE-293 六大数据源补齐（数据侧）")
    ap.add_argument("--apply", action="store_true", help="真实写库（默认 dry-run）")
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    db = Path(args.db)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    SNAP.mkdir(parents=True, exist_ok=True)
    ts = now_iso()

    # ---- 预检 ----
    if not db.exists():
        print(f"[abort] 数据库不存在：{db}", file=sys.stderr)
        return 2
    import _proc_lock  # noqa: E402  （锁目录 data/_locks）
    if _proc_lock.is_locked("daily_chain"):
        print("[abort] daily_chain 进程锁被占用 → 本轮不写库（禁并发）", file=sys.stderr)
        return 3
    if args.apply:
        _proc_lock.acquire("dsde293_six_sources")
    pre_con = ro(db)
    qc = pre_con.execute("PRAGMA quick_check").fetchone()[0]
    pre_tables = table_names(pre_con)
    pre_md5 = md5_file(db)
    print(f"[pre] quick_check={qc} tables={len(pre_tables)} md5={pre_md5}")

    if not args.apply:
        # dry-run：只算不写
        calc = {}
        calc["sector_heat_calendar_rows"] = pre_con.execute(
            "SELECT COUNT(*) FROM (SELECT m.trade_date, COALESCE(i.sw_l1,'未分类') s "
            "FROM daily_market_cap m LEFT JOIN stock_industry i ON i.code=m.code "
            "GROUP BY 1,2)").fetchone()[0]
        calc["moneyflow_sector_rows"] = pre_con.execute(
            "SELECT COUNT(*) FROM (SELECT f.trade_date, COALESCE(i.sw_l1,'未分类') s "
            "FROM stock_l4_fund_flow_eastmoney f LEFT JOIN stock_industry i ON i.code=f.code "
            "GROUP BY 1,2)").fetchone()[0]
        calc["board_history_rows"] = pre_con.execute("SELECT COUNT(*) FROM stock_lianban").fetchone()[0]
        calc["board_calendar_rows"] = pre_con.execute(
            "SELECT COUNT(*) FROM (SELECT trade_date, board FROM stock_lianban GROUP BY 1,2)").fetchone()[0]
        calc["backtest_trade_runs"] = [r[0] for r in pre_con.execute(
            "SELECT DISTINCT run_id FROM backtest_trades ORDER BY run_id")]
        calc["param_scan_items"] = len(json.loads(
            ARTIFACT_GRID.read_text(encoding="utf-8")).get("items") or [])
        calc["artifact_curve_points"] = len(json.loads(
            ARTIFACT_CURVE.read_text(encoding="utf-8")).get("equity_curve") or [])
        pre_con.close()
        (out / "dry_run_plan.json").write_text(
            json.dumps({"ts": ts, "db": str(db), "pre_md5": pre_md5,
                        "pre_tables": len(pre_tables), "calc": calc}, ensure_ascii=False, indent=2),
            encoding="utf-8")
        print("[dry-run] 计划写入量：", json.dumps(calc, ensure_ascii=False))
        return 0

    # ---- 写前快照（sqlite backup API） ----
    snap = db_snapshot.snapshot(db, SNAP, prefix="backup_prod_dsde293", keep=2, verify=True)
    print(f"[snap] 写前快照：{snap.name} md5={md5_file(snap)}")

    snap_con = ro(snap)
    pre_digest = digest_all(snap_con)
    snap_con.close()
    (out / "table_digest_pre.json").write_text(
        json.dumps(pre_digest, ensure_ascii=False, indent=2), encoding="utf-8")
    pre_con.close()

    # ---- 写库 ----
    con = sqlite3.connect(str(db))
    con.isolation_level = None  # 手工事务：DDL + INSERT 同一事务，失败整体回滚
    con.row_factory = sqlite3.Row
    try:
        con.execute("BEGIN")
        for stmt in [s.strip() for s in DDL.split(";") if s.strip()]:
            con.execute(stmt)
        summary = run_fill(con, ts)
        con.execute("COMMIT")
    except Exception as exc:  # noqa: BLE001
        try:
            con.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        print(f"[abort] 写入失败已回滚：{exc}", file=sys.stderr)
        return 4
    finally:
        con.close()

    # ---- 写后对账 ----
    post_con = ro(db)
    post_digest = digest_all(post_con)
    post_con.close()
    (out / "table_digest_post.json").write_text(
        json.dumps(post_digest, ensure_ascii=False, indent=2), encoding="utf-8")

    changed, added, removed = [], [], []
    for t, before in pre_digest.items():
        after = post_digest.get(t)
        if after is None:
            removed.append(t)
        elif after != before:
            changed.append({"table": t, "before": before, "after": after})
    for t, after in post_digest.items():
        if t not in pre_digest:
            added.append(t)

    recon = {
        "ts": ts,
        "tables_before": len(pre_digest),
        "tables_after": len(post_digest),
        "existing_tables_changed": changed,
        "existing_tables_removed": removed,
        "new_tables": added,
        "new_tables_expected": list(NEW_TABLES),
        "new_tables_all_present": sorted(added) == sorted(NEW_TABLES),
        "verdict": "PASS" if (not changed and not removed
                              and sorted(added) == sorted(NEW_TABLES)) else "FAIL",
    }
    (out / "reconciliation.json").write_text(
        json.dumps(recon, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "six_sources_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[post] 对账 verdict={recon['verdict']} "
          f"existing_changed={len(changed)} new_tables={len(added)}")
    for k, v in summary.items():
        print(f"   - {k}: {json.dumps(v, ensure_ascii=False)[:220]}")
    return 0 if recon["verdict"] == "PASS" else 5


if __name__ == "__main__":
    sys.exit(main())
