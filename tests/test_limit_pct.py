"""B-4 任务2：P1-1 涨跌停接线的单测（ST ±5% / 普通 ±10% / 板块 / as-of 生效）。"""
import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.backtest import engine
from src.backtest.engine import _limit_pct, _is_st_asof, load_st_history


def test_limit_st():
    assert _limit_pct("sh.600000", is_st=True) == 0.05


def test_limit_normal():
    assert _limit_pct("sh.600000") == 0.10


def test_limit_chinext():
    assert _limit_pct("sz.300001") == 0.20
    assert _limit_pct("sz.301001") == 0.20
    assert _limit_pct("sh.688001") == 0.20


def test_limit_bse():
    assert _limit_pct("bj.830001") == 0.30


def _mk_st_db(tmp_path):
    db = tmp_path / "st.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE stock_st_history (code TEXT, trade_date TEXT, is_st INTEGER)")
    conn.executemany(
        "INSERT INTO stock_st_history VALUES (?,?,?)",
        [("sh.600000", "2025-01-01", 1),
         ("sh.600000", "2025-06-01", 0),
         ("sz.000001", "2025-01-01", 1)],
    )
    conn.commit()
    conn.close()
    return db


def test_limit_p1_1_asof_effective(tmp_path):
    """as-of 生效：ST 状态按 exec_date 取当时记录，不得读当前快照。"""
    old = engine._ST_HIST_CACHE
    try:
        load_st_history(str(_mk_st_db(tmp_path)))
        assert _is_st_asof("sh.600000", "2025-03-01") is True   # 1/1 起 ST
        assert _is_st_asof("sh.600000", "2025-07-01") is False  # 6/1 摘帽
        assert _is_st_asof("sz.000001", "2025-03-01") is True
        # 状态经 _limit_pct 真实传导
        assert _limit_pct("sh.600000", is_st=_is_st_asof("sh.600000", "2025-03-01")) == 0.05
        assert _limit_pct("sh.600000", is_st=_is_st_asof("sh.600000", "2025-07-01")) == 0.10
    finally:
        engine._ST_HIST_CACHE = old


def test_limit_p1_1_asof_no_history_returns_false(tmp_path):
    """无 ST 历史的票按普通票处理（覆盖缺口），且不得回退任何当前快照。"""
    old = engine._ST_HIST_CACHE
    try:
        load_st_history(str(_mk_st_db(tmp_path)))
        assert _is_st_asof("sz.300001", "2025-03-01") is False
        assert _is_st_asof("sh.600000", "2024-12-31") is False  # 早于首条记录
        assert _limit_pct("sz.300001", is_st=_is_st_asof("sz.300001", "2025-03-01")) == 0.20
    finally:
        engine._ST_HIST_CACHE = old
