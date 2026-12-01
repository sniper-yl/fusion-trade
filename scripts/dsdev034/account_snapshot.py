#!/usr/bin/env python3
"""DS-DEV-034 R-C + DS-DEV-036 R-1：账户每日快照（SIM 库，幂等，双闸门）。

用法：
  python3 scripts/dsdev034/account_snapshot.py                     # 默认：SIM 库 + 最新数据日
  python3 scripts/dsdev034/account_snapshot.py --date 2026-11-27   # 指定快照日
  python3 scripts/dsdev034/account_snapshot.py --ensure-only       # 只建表
  python3 scripts/dsdev034/account_snapshot.py --db /tmp/x.db      # 自测副本
  python3 scripts/dsdev034/account_snapshot.py --force             # 仅本单取证自测用：绕过闸门（见 --force 说明）

快照算法（写死，不在页面/用户侧二次录入）：
  cash         = Σ account_cash_event.amount (event_date <= D)
               + Σ ((exit_price - entry_price) * quantity - cost)  [trade_log, exit_date <= D 已平仓]
               - Σ (quantity * cost_price)                          [最新持仓快照建仓成本]
  market_value = Σ quantity * close(D)
                 close(D) = PROD stock_daily 该 code 在 D 或之前最近一个交易日的收盘价；
                 无价可用时回退 position_snapshot.close_price（计数并打印 fallback）
  total_asset  = cash + market_value

【DS-DEV-036 双闸门（R-1 A-1+A-2）——任一不满足即不写库、不出数】
  闸门①（A-1 有本金）：account_cash_event 无 event_type='deposit'（event_date<=D）→
      不写 account_equity_daily；返回 total_asset=null + reason="未录入本金"
  闸门②（A-2 持仓日一致）：position_snapshot 最新 snapshot_date != 快照日 D（落后）→
      不写 account_equity_daily；返回 total_asset=null +
      reason="持仓数据为 MM-DD，落后 N 个交易日" + position_snapshot_date + snapshot_lag_days
  两门都过才计算并写库。--force 仅用于本单取证自测的 P1 正向对照（跳过闸门），默认不带。

幂等保证：account_equity_daily.trade_date 主键 + INSERT OR REPLACE ——
同一 trade_date 重跑只更新同一行，新增行数恒为 0。

硬约束：
  - 只写 SIM 库（--db 默认 data/fusiontrader_sim.db）；PROD 只读（mode=ro）。
  - 不要求用户手工录任何数字：资金事件仅 deposit/withdraw/dividend/fee/adjust，
    其余全部由 trade_log / position_snapshot / stock_daily 推导。
  - 不造数：闸门未过不出任何数字；缺价回退已记录价并打印。
  - 缺日历（trade_calendar 无 D 之后的开市日）时 lag 以可用开市日计数下限表示，不夸大。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DDL_CASH_EVENT = """
CREATE TABLE IF NOT EXISTS account_cash_event (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_date TEXT NOT NULL,          -- 必须是交易日
  event_type TEXT NOT NULL,          -- deposit / withdraw / dividend / fee / adjust
  amount REAL NOT NULL,              -- 入金为正，出金为负
  note TEXT,
  created_at TEXT
)
"""

DDL_EQUITY_DAILY = """
CREATE TABLE IF NOT EXISTS account_equity_daily (
  trade_date TEXT PRIMARY KEY,
  total_asset REAL,                  -- 现金 + 持仓市值
  cash REAL,
  market_value REAL,
  source TEXT,                       -- derived / manual
  created_at TEXT
)
"""


def connect(path: str, readonly: bool) -> sqlite3.Connection:
    if readonly:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
        conn.execute("PRAGMA query_only=ON")
    else:
        conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.execute(DDL_CASH_EVENT)
    conn.execute(DDL_EQUITY_DAILY)
    conn.commit()


def has_deposit(conn: sqlite3.Connection, d: str) -> bool:
    """闸门①（A-1）：是否有本金记录（event_date <= D）。"""
    n = conn.execute(
        "SELECT COUNT(*) FROM account_cash_event WHERE event_type='deposit' AND event_date <= ?", (d,)
    ).fetchone()[0]
    return n > 0


def latest_snapshot_date(conn: sqlite3.Connection, d: str):
    row = conn.execute(
        "SELECT MAX(snapshot_date) FROM position_snapshot WHERE snapshot_date <= ?", (d,)
    ).fetchone()
    return row[0] if row else None


def trading_days_between(conn: sqlite3.Connection, start: str, end: str) -> int:
    """交易日数在 (start, end]（trade_calendar 开市日计数，禁自然日）。"""
    n = conn.execute(
        "SELECT COUNT(*) FROM trade_calendar WHERE trade_date > ? AND trade_date <= ? AND is_open=1",
        (start, end),
    ).fetchone()[0]
    return int(n or 0)


def open_positions(conn: sqlite3.Connection, snap_date: str):
    """同一快照日内每 code 取最新 id 一行（防多 run 重复）。"""
    rows = conn.execute(
        """SELECT p.code, p.quantity, p.cost_price, p.close_price
           FROM position_snapshot p
           JOIN (SELECT code, MAX(id) AS mid FROM position_snapshot
                 WHERE snapshot_date = ? GROUP BY code) x ON p.id = x.mid""",
        (snap_date,),
    ).fetchall()
    return [(r["code"], float(r["quantity"] or 0), float(r["cost_price"] or 0),
             float(r["close_price"] or 0)) for r in rows]


def close_price(prod: sqlite3.Connection, code: str, d: str):
    row = prod.execute(
        """SELECT close FROM stock_daily
           WHERE code=? AND trade_date<=?
           ORDER BY trade_date DESC LIMIT 1""",
        (code, d),
    ).fetchone()
    return None if row is None or row[0] is None else float(row[0])


def gate_check(sim: sqlite3.Connection, prod: sqlite3.Connection, d: str) -> dict | None:
    """DS-DEV-036 R-1 双闸门：返回 None 表示两门都过；否则返回 {reason, ...}，不得写库。

    lag 计数口径：trade_calendar 只在 PROD 库（SIM 库该表 0 行，实测 lag 恒 0），
    故 trading_days_between 必须传 prod 连接（开市日计数，禁自然日）。
    """
    # 闸门①（A-1）：有本金
    if not has_deposit(sim, d):
        return {
            "reason": "未录入本金",
            "gate": "A-1_no_deposit",
        }
    # 闸门②（A-2）：持仓日与快照日一致
    snap_date = latest_snapshot_date(sim, d)
    if snap_date != d:
        # position_snapshot 落后（或缺失），用 PROD 开市日计数 lag
        lag = trading_days_between(prod, snap_date, d) if snap_date else None
        return {
            "reason": f"持仓数据为 {snap_date or '（无）'}，落后 {lag} 个交易日",
            "gate": "A-2_position_date_mismatch",
            "position_snapshot_date": snap_date,
            "snapshot_lag_days": lag,
        }
    return None


def compute_snapshot(sim: sqlite3.Connection, prod: sqlite3.Connection, d: str) -> dict:
    """计算快照（调用前须已过双闸门）。"""
    # 1) 资金事件
    cash_events = sim.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM account_cash_event WHERE event_date <= ?", (d,)
    ).fetchone()[0] or 0.0
    deposit_count = sim.execute(
        "SELECT COUNT(*) FROM account_cash_event WHERE event_type='deposit' AND event_date <= ?", (d,)
    ).fetchone()[0]

    # 2) 已实现盈亏（已平仓）
    realized = sim.execute(
        """SELECT COALESCE(SUM((exit_price - entry_price) * quantity - COALESCE(cost, 0)), 0)
           FROM trade_log
           WHERE exit_date IS NOT NULL AND exit_date <= ?
             AND exit_price IS NOT NULL AND entry_price IS NOT NULL""",
        (d,),
    ).fetchone()[0] or 0.0

    # 3) 持仓（闸门已过：snap_date == d）
    snap_date = latest_snapshot_date(sim, d)
    positions = open_positions(sim, snap_date) if snap_date else []
    open_cost = sum(qty * cost for _c, qty, cost, _cp in positions)

    # 4) 市值（PROD 收盘价，缺价回退快照 close_price）
    market_value = 0.0
    fallback = 0
    price_missing = []
    price_detail = []
    for code, qty, cost, snap_close in positions:
        px = close_price(prod, code, d)
        if px is None:
            px = snap_close
            fallback += 1
            price_missing.append(code)
        market_value += qty * px
        price_detail.append({"code": code, "quantity": qty, "price": round(px, 4),
                             "price_source": "stock_daily" if code not in price_missing else "position_snapshot.close_price"})

    cash = float(cash_events) + float(realized) - float(open_cost)
    total_asset = cash + float(market_value)

    return {
        "trade_date": d,
        "total_asset": round(total_asset, 2),
        "cash": round(cash, 2),
        "market_value": round(market_value, 2),
        "source": "derived",
        "components": {
            "cash_events": round(float(cash_events), 2),
            "deposit_event_count": deposit_count,
            "realized_pnl": round(float(realized), 2),
            "open_cost": round(float(open_cost), 2),
            "position_snapshot_date": snap_date,
            "position_count": len(positions),
            "price_fallback_count": fallback,
            "price_fallback_codes": price_missing,
            "price_detail": price_detail,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DEV-034/036 账户每日快照（SIM 可写，PROD 只读，双闸门）")
    ap.add_argument("--db", default=os.path.join(ROOT, "data/fusiontrader_sim.db"),
                    help="SIM 库路径（可写）")
    ap.add_argument("--prod-db", default=os.path.join(ROOT, "data/fusiontrader.db"),
                    help="PROD 库路径（只读）")
    ap.add_argument("--date", default="", help="快照日 YYYY-MM-DD（默认 PROD stock_daily 最新日）")
    ap.add_argument("--ensure-only", action="store_true", help="只建表，不算快照")
    ap.add_argument("--force", action="store_true",
                    help="[仅取证自测] 跳过双闸门直接算（P1 正向对照用）；默认不带此参数")
    args = ap.parse_args()

    prod = connect(args.prod_db, readonly=True)
    d = args.date.strip()
    if not d:
        row = prod.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
        if not row or not row[0]:
            print("ERROR: PROD stock_daily 无数据，无法确定快照日", file=sys.stderr)
            prod.close()
            return 2
        d = row[0]

    sim = connect(args.db, readonly=False)
    try:
        ensure_tables(sim)
        print(f"[ensure] account_cash_event / account_equity_daily 已就绪 @ {args.db}")

        if args.ensure_only:
            return 0

        created_at = datetime.datetime.now().isoformat(timespec="seconds")

        # === DS-DEV-036 R-1 双闸门（默认生效；--force 仅取证自测跳过）===
        gate = None if args.force else gate_check(sim, prod, d)
        if gate is not None:
            # 闸门未过：不写 account_equity_daily，返回 null + reason
            out = {
                "trade_date": d,
                "total_asset": None,
                "cash": None,
                "market_value": None,
                "source": "derived",
                "components": {**gate, "position_snapshot_date": gate.get("position_snapshot_date"),
                               "snapshot_lag_days": gate.get("snapshot_lag_days")},
                "wrote_row": False,
                "rows_before": sim.execute("SELECT COUNT(*) FROM account_equity_daily").fetchone()[0],
                "rows_after": sim.execute("SELECT COUNT(*) FROM account_equity_daily").fetchone()[0],
                "rows_added": 0,
                "created_at": created_at,
                "gated": True,
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0

        snapshot = compute_snapshot(sim, prod, d)

        # 幂等：同 trade_date 重跑 = 0 新增行（INSERT OR REPLACE 更新同一行）
        before = sim.execute("SELECT COUNT(*) FROM account_equity_daily").fetchone()[0]
        sim.execute(
            """INSERT OR REPLACE INTO account_equity_daily
               (trade_date, total_asset, cash, market_value, source, created_at)
               VALUES (?,?,?,?,?,?)""",
            (snapshot["trade_date"], snapshot["total_asset"], snapshot["cash"],
             snapshot["market_value"], snapshot["source"], created_at),
        )
        sim.commit()
        after = sim.execute("SELECT COUNT(*) FROM account_equity_daily").fetchone()[0]

        if snapshot["components"]["price_fallback_count"]:
            print(f"WARN: {snapshot['components']['price_fallback_count']} 只持仓缺当日收盘价，"
                  f"已回退 position_snapshot.close_price：{snapshot['components']['price_fallback_codes']}",
                  file=sys.stderr)

        out = {
            **snapshot,
            "wrote_row": True,
            "rows_before": before,
            "rows_after": after,
            "rows_added": after - before,
            "created_at": created_at,
            "gated": False,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    finally:
        sim.close()
        prod.close()


if __name__ == "__main__":
    sys.exit(main())