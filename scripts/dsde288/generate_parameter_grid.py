#!/usr/bin/env python3
"""DS-DE-288：生成 `bt:perf:pheat` 真实 topN × daily-close-stop-loss 参数网格。

只读 production；用 SQLite backup API 建临时副本；每个格子都真实调用
`src.backtest.engine.run_backtest(persist=False)`，不造数、不写 production。
输出 `data/dsde288/parameter_grid.json`；默认网格 topN=[5,8,10,15,20]、
stop_loss=[-4%,-5%,-6%,-8%]；value=annual_return。stop_loss 语义=收盘价跌破
entry_price*(1+stop_loss) 后，以当日收盘*(1-slippage) 退出；非 intraday touch。
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import db_snapshot  # noqa: E402
from src.backtest.engine import run_backtest  # noqa: E402

TOP_N_GRID = [5, 8, 10, 15, 20]
STOP_LOSS_GRID = [-0.04, -0.05, -0.06, -0.08]
START = "2024-11-04"
END = "2026-10-30"
SLIPPAGE = 0.0002
COMMISSION = 0.003
INITIAL_CAPITAL = 100000.0
OUT = ROOT / "data" / "dsde288" / "parameter_grid.json"


def choose_codes(db_path: Path, n: int = 20) -> list[str]:
    """选择真实代码；不伪造代码。优先最新 universe included=1，其次最新日线。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        latest_rebalance = conn.execute(
            "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1"
        ).fetchone()[0]
        if latest_rebalance:
            rows = conn.execute(
                """SELECT u.code FROM universe_snapshot u
                   WHERE u.rebalance_date=? AND u.included=1
                     AND u.code NOT IN (SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NULL)
                   ORDER BY u.code LIMIT ?""", (latest_rebalance, n)
            ).fetchall()
            if rows:
                return [r[0] for r in rows]
        asof = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
        rows = conn.execute(
            "SELECT code FROM stock_daily WHERE trade_date=? ORDER BY code LIMIT ?", (asof, n)
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def main() -> int:
    prod_db = ROOT / "data" / "fusiontrader.db"
    codes = choose_codes(prod_db, max(TOP_N_GRID))
    if not codes:
        print("ERROR: no real codes available; no grid generated", file=sys.stderr)
        return 2
    if len(codes) < max(TOP_N_GRID):
        print(f"WARNING: only {len(codes)} real codes; topN cells above that collapse", file=sys.stderr)

    scratch_dir = ROOT / ".pytest_tmp" / "dsde288"
    scratch_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch_dir) as td:
        backup_path = Path(td) / "production_backup.db"
        db_snapshot.snapshot(prod_db, scratch_dir, prefix="parameter_grid", dest=backup_path, verify=True)
        items = []
        for top_n in TOP_N_GRID:
            for stop_loss in STOP_LOSS_GRID:
                result = run_backtest(
                    codes=codes,
                    strategy="s3_threshold",
                    params={},
                    start=START,
                    end=END,
                    slippage=SLIPPAGE,
                    commission=COMMISSION,
                    initial_capital=INITIAL_CAPITAL,
                    max_positions=top_n,
                    db_path=str(backup_path),
                    persist=False,
                    stop_loss=stop_loss,
                )
                item = {
                    "top_n": top_n,
                    "stop_loss": stop_loss,
                    "stop_loss_pct": stop_loss * 100.0,
                    "x": stop_loss * 100.0,
                    "x_label": "stop_loss_pct",
                    "y": top_n,
                    "y_label": "topN",
                    # Prototype pheat uses `[x,y,annualReturnPercent]`, value=annual%, not fraction.
                    "value": result["annual_return"] * 100.0,
                    "value_label": "annual_return_pct",
                    "value_unit": "percent",
                    "annual_return": result["annual_return"],
                    "annual_return_fraction": result["annual_return"],
                    "annual_return_pct": result["annual_return"] * 100.0,
                    "total_return": result["total_return"],
                    "max_drawdown": result["max_drawdown"],
                    "sharpe": result["sharpe"],
                    "n_trades": result["n_trades"],
                    "n_stop_loss_trades": sum(
                        1 for t in result["trade_list"] if t.get("exit_reason") == "stop_loss_daily_close"
                    ),
                    "n_open_positions": result["n_open_positions"],
                    "n_unfilled": result["n_unfilled"],
                }
                items.append(item)
                print(f"topN={top_n} stop_loss={stop_loss * 100:.0f}% annual={item['annual_return_pct']:.4f}%", flush=True)

    payload = {
        "available": True,
        "items": items,
        "count": len(items),
        "x_axis": [x * 100.0 for x in STOP_LOSS_GRID],
        "x_axis_labels": [f"{x * 100:.0f}%" for x in STOP_LOSS_GRID],
        "y_axis": TOP_N_GRID,
        "y_axis_labels": [f"top {x}" for x in TOP_N_GRID],
        "value": "annual_return_pct",
        "value_unit": "percent; annual_return remains fraction; annual_return_pct=annual_return*100",
        "top_n_grid": TOP_N_GRID,
        "stop_loss_grid": STOP_LOSS_GRID,
        "stop_loss_mode": "daily_close",
        "stop_loss_trigger": "bar.close <= holding.entry_price * (1 + stop_loss)",
        "stop_loss_fill": "bar.close * (1 - slippage); exit_reason=stop_loss_daily_close",
        "not_intraday_touch": True,
        "strategy": "s3_threshold",
        "codes": codes,
        "n_codes": len(codes),
        "start": START,
        "end": END,
        "slippage": SLIPPAGE,
        "commission": COMMISSION,
        "initial_capital": INITIAL_CAPITAL,
        "persist": False,
        "source": "src.backtest.engine.run_backtest on read-only production SQLite backup; DS-DE-288 real grid; no mock",
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "caveat": "added optional daily-close stop; grid is real but not necessarily production-calibrated; no production write",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} items={len(items)} n_codes={len(codes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
