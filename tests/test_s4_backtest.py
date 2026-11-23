import os
import shutil
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.backtest.engine import (
    SlippageNotSpecified,
    compare_strategies,
    run_backtest,
    slippage_sensitivity,
)

import os
SOURCE_DB = os.environ.get("FT_TEST_DB", "data/fusiontrader.db")
CODES = ["sh.600000", "sz.000001"]


@pytest.fixture()
def db(tmp_path):
    """每个用例一份库副本：读真实数据，写只落副本，不污染 data/fusiontrader.db。"""
    dst = tmp_path / "test_fusiontrader.db"
    shutil.copyfile(SOURCE_DB, dst)
    return str(dst)


def test_slippage_must_be_explicit(db):
    with pytest.raises(SlippageNotSpecified):
        run_backtest(CODES, db_path=db, persist=False,
                     start="2026-01-05", end="2026-03-31")


def test_zero_slippage_rejected(db):
    with pytest.raises(ValueError):
        run_backtest(CODES, slippage=0.0, db_path=db, persist=False,
                     start="2026-01-05", end="2026-03-31")


def test_backtest_runs_persists_and_records_trades(db):
    r = run_backtest(CODES, strategy="ma_cross", params={"fast": 5, "slow": 20},
                     slippage=0.0002, commission=0.003,
                     start="2025-01-02", end="2025-12-31", db_path=db)
    assert r["n_trades"] >= 1
    assert len(r["equity_curve"]) > 100
    assert r["final_equity"] > 0
    assert -1.0 <= r["max_drawdown"] <= 0.0
    assert r["n_unfilled"] == len(r["unfilled_list"])
    for t in r["trade_list"]:
        assert t["signal_date"] is not None
        assert t["signal_date"] < t["entry_date"]
        assert t["exit_date"] > t["entry_date"]
        assert t["mfe"] >= t["mae"]
        assert t["cost"] > 0
    allowed = {"suspended_or_missing", "limit_up", "limit_down", "insufficient_cash"}
    assert all(u["reason"] in allowed for u in r["unfilled_list"])
    c = sqlite3.connect(db)
    try:
        n = c.execute("SELECT COUNT(*) FROM backtest_results WHERE id=?", (r["run_id"],)).fetchone()[0]
        m = c.execute("SELECT COUNT(*) FROM backtest_trades WHERE run_id=?", (r["run_id"],)).fetchone()[0]
        u = c.execute("SELECT COUNT(*) FROM backtest_unfilled WHERE run_id=?", (r["run_id"],)).fetchone()[0]
    finally:
        c.close()
    assert n == 1
    # S6前置 (C1): 引擎新增导出期末未平仓 (entry-only, exit_date=NULL)。
    # backtest_trades 行数 = 已平仓 (n_trades) + 未平仓 (n_open_positions)。
    # 口径调整说明: 原断言 m==n_trades, 因新增 entry-only 行改为
    #   m == n_trades + n_open_positions; 已平仓笔数判定 (n_trades) 不变。
    assert m == r["n_trades"] + r["n_open_positions"]
    # 未平仓行须为 entry-only (exit_date NULL) 且 pnl/return 留空 (R9: 不写成已平仓)
    c = sqlite3.connect(db)
    try:
        open_rows = c.execute(
            "SELECT code,exit_date,pnl,return,exit_reason FROM backtest_trades "
            "WHERE run_id=? AND exit_date IS NULL", (r["run_id"],)).fetchall()
    finally:
        c.close()
    assert len(open_rows) == r["n_open_positions"]
    for row in open_rows:
        assert row[1] is None            # exit_date NULL (未平仓判据)
        assert row[2] is None and row[3] is None  # pnl/return 留空
        assert row[4] == "open_position"  # 标注未平仓
    assert u == r["n_unfilled"]


def test_s3_strategy_runs_and_persists(db):
    r = run_backtest(CODES, strategy="s3_threshold", slippage=0.0002,
                     start="2026-01-05", end="2026-06-30", db_path=db)
    assert len(r["equity_curve"]) > 50
    assert r["run_id"] is not None
    assert r["slippage"] == 0.0002
    assert r["commission"] == 0.003


def test_engine_exports_open_positions_to_snapshot(db):
    # S6前置 (C1) 端到端: 引擎真实导出期末未平仓 -> log_from_backtest -> position_snapshot 非空
    from src.trades.logger import log_from_backtest
    r = run_backtest(CODES, strategy="ma_cross", params={"fast": 5, "slow": 20},
                     slippage=0.0002, commission=0.003,
                     start="2025-01-02", end="2025-12-31", db_path=db)
    # 口径1: 引擎返回 open_positions_list 与库中 exit_date IS NULL 行一致
    c = sqlite3.connect(db)
    open_rows = c.execute(
        "SELECT code,entry_price,shares,exit_price FROM backtest_trades "
        "WHERE run_id=? AND exit_date IS NULL", (r["run_id"],)).fetchall()
    c.close()
    assert len(open_rows) == r["n_open_positions"]
    assert len(open_rows) == len(r["open_positions_list"])
    for row, op in zip(open_rows, r["open_positions_list"]):
        assert row[0] == op["code"]
        assert row[1] == pytest.approx(op["entry_price"])
        assert row[2] == op["shares"]
        assert row[3] == pytest.approx(op["exit_price"])  # 真实最后收盘 (R1)
    # 若期末有未平仓 -> 快照生效 (口径3) + unrealized_pnl 正确 + 幂等 (口径5)
    if r["n_open_positions"] > 0:
        log_from_backtest(r["run_id"], db_path=db)
        log_from_backtest(r["run_id"], db_path=db)  # 幂等: 重复导入
        c = sqlite3.connect(db); c.row_factory = sqlite3.Row
        snaps = c.execute("SELECT * FROM position_snapshot WHERE run_id=?",
                          (r["run_id"],)).fetchall()
        c.close()
        assert len(snaps) == r["n_open_positions"]  # 非空 + 幂等 (不重复)
        for s in snaps:
            # unrealized_pnl = (close - cost) * qty
            expected = (s["close_price"] - s["cost_price"]) * s["quantity"]
            assert s["unrealized_pnl"] == pytest.approx(expected)


def test_slippage_sensitivity_curve(db):
    rows = slippage_sensitivity(CODES, start="2026-01-05", end="2026-06-30", db_path=db)
    assert len(rows) == 6
    slips = [r["slippage"] for r in rows]
    assert slips == sorted(slips)
    assert slips[0] == 0.0001 and slips[-1] == 0.0010
    assert all("total_return" in r and "sharpe" in r for r in rows)


def test_grid_optimize_requires_slippage(db):
    # N-1: 漏传/传 0 滑点须抛 SlippageNotSpecified, 不得静默吞或返回空 trials。
    # S6: 改用 db fixture 库副本, 不读/不写生产库 (零污染验收口径 9)。
    from src.backtest.engine import grid_optimize, SlippageNotSpecified
    # 漏传 slippage -> 抛
    with pytest.raises(SlippageNotSpecified):
        grid_optimize(CODES, {"fast": [5], "slow": [20]}, start="2026-01-05", end="2026-03-31", db_path=db)
    # 传 0 -> 抛
    with pytest.raises(SlippageNotSpecified):
        grid_optimize(CODES, {"fast": [5], "slow": [20]}, slippage=0.0, start="2026-01-05", end="2026-03-31", db_path=db)
    # 有效滑点 -> 正常返回 trials
    r = grid_optimize(CODES, {"fast": [5], "slow": [20]}, slippage=0.0002, start="2026-01-05", end="2026-03-31", db_path=db)
    assert r["trial_count"] == 1
    assert r["best"] is not None


def test_multi_strategy_compare(db):
    res = compare_strategies(
        CODES,
        [("s3_threshold", {}), ("ma_cross", {"fast": 5, "slow": 20}),
         ("ma_cross", {"fast": 10, "slow": 60})],
        slippage=0.0002, start="2026-01-05", end="2026-06-30", db_path=db,
    )
    assert len(res["results"]) == 3
    assert "return_correlation" in res


# ===== S7 必办3: 参数高原判据 (R2 过拟合防护) =====

def _mk_trials(rows):
    """rows: [(fast, slow, sharpe)] -> 按 sharpe 降序的 trials 列表 (同 grid_optimize 排序)。"""
    ts = [{"fast": f, "slow": s, "sharpe": sh, "total_return": sh / 10.0}
          for f, s, sh in rows]
    ts.sort(key=lambda x: x["sharpe"], reverse=True)
    return ts


def test_s7_plateau_isolated_spike_marked_non_plateau():
    # 必办3: 孤立尖峰 (最优点邻域绩效坍塌) -> 判为非高原 (过拟合风险)
    from src.backtest.engine import _plateau_verdict
    spike = _mk_trials([(5, 20, 3.0), (5, 30, 0.32), (10, 20, 0.28), (10, 30, 0.30),
                        (15, 20, 0.25), (15, 30, 0.31), (20, 40, 0.29)])
    v = _plateau_verdict(spike, metric="sharpe")
    assert v["plateau"] is False
    assert v["deficit"] > v["thresholds"]["deficit_max"]      # 邻域劣势超上限
    assert "non-plateau" in v["reason"]


def test_s7_plateau_stable_region_marked_plateau():
    # 必办3: 稳定区间 (邻域绩效接近最优) -> 判为高原 (稳健)
    from src.backtest.engine import _plateau_verdict
    stable = _mk_trials([(5, 20, 1.00), (5, 30, 0.97), (10, 20, 0.98), (10, 30, 0.96),
                         (15, 20, 0.99), (15, 30, 0.95), (20, 40, 0.90)])
    v = _plateau_verdict(stable, metric="sharpe")
    assert v["plateau"] is True
    assert v["deficit"] <= v["thresholds"]["deficit_max"]
    assert v["cv"] <= v["thresholds"]["cv_max"]


def test_s7_plateau_high_neighborhood_variance_rejected():
    # 必办3: 邻域离散过大 (夏普均值-方差检验不通过) -> 非高原, 即使 deficit 未超限
    from src.backtest.engine import _plateau_verdict
    noisy = _mk_trials([(5, 20, 0.60), (5, 30, 0.90), (10, 20, -0.95), (10, 30, 0.88),
                        (15, 20, -0.90), (15, 30, 0.86)])
    v = _plateau_verdict(noisy, metric="sharpe")
    assert v["plateau"] is False
    assert v["cv"] > v["thresholds"]["cv_max"]                # 离散度超限


def test_s7_plateau_degenerate_grid_undetermined():
    # 必办3: 退化网格 (无相邻步长) -> 判据不可判定 (None), 不误判为高原/尖峰
    from src.backtest.engine import _plateau_verdict
    single = _mk_trials([(5, 20, 1.0)])
    v = _plateau_verdict(single, metric="sharpe")
    assert v["plateau"] is None
    assert v["n_neighbors"] == 0


def test_s7_plateau_boundary_optimum_still_evaluable():
    # 必办3: 最优点落在网格边界时, 邻域仍可评估 (仅邻点数减少), 不因边界而恒 None
    from src.backtest.engine import _plateau_verdict
    boundary = _mk_trials([(5, 60, 1.00), (5, 20, 0.95), (10, 60, 0.97),
                           (10, 20, 0.93), (20, 60, 0.92)])
    v = _plateau_verdict(boundary, metric="sharpe")
    assert v["plateau"] is True
    assert v["n_neighbors"] >= 2


def test_s7_grid_optimize_returns_plateau_field(db):
    # 必办3: grid_optimize 返回值含 plateau 字段 (真实网格, 样本内)
    from src.backtest.engine import grid_optimize
    r = grid_optimize(CODES, {"fast": [5, 10, 15], "slow": [20, 30, 60]},
                      slippage=0.0002, commission=0.003,
                      start="2025-01-02", end="2025-12-31", db_path=db)
    assert "plateau" in r
    pv = r["plateau"]
    assert "plateau" in pv and "deficit" in pv and "cv" in pv
    assert "thresholds" in pv
    # 阈值须有可判定数值 (非 None)
    assert pv["thresholds"]["deficit_max"] is not None
    assert pv["thresholds"]["cv_max"] is not None
    assert len(r["trials"]) == r["trial_count"]
