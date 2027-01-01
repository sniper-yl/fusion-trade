"""SL-DE-156 · SL-4 席位轴构造器单元测试。

覆盖 calibrate 全部夹具（A1）：端点、institution 识别、伪码排除、
trailing 窗口边界、F 范围、无事件不入集不补零。
"""
from __future__ import annotations

import sqlite3
import tempfile
import os

import pytest

from src.factors.sl4_lhb_seat import (
    lhb_inst_net_ratio,
    lhb_hotseat_follow,
    trailing_window,
    is_institution,
    is_hot_seat_uid,
    load_trading_days,
    HOT_SEAT_LOOKBACK,
    HOT_SEAT_MIN_NET_BUY,
)


# ---------------------------------------------------------------------------
# 夹具：内存库 + 构造夹具数据
# ---------------------------------------------------------------------------

@pytest.fixture
def con():
    """内存库，预填 trade_calendar + stock_lhb_seat_history 夹具行。"""
    c = sqlite3.connect(":memory:")
    c.execute("PRAGMA query_only=0")
    # trade_calendar：2025-01-01~2026-01-31 全量（测试不区分周末）
    c.execute(
        "CREATE TABLE trade_calendar (trade_date TEXT NOT NULL, is_open INTEGER NOT NULL)"
    )
    for month in range(1, 13):
        for day in range(1, 29):
            c.execute("INSERT INTO trade_calendar VALUES (?, 1)",
                      (f"2025-{month:02d}-{day:02d}",))
    for day in range(1, 32):
        c.execute("INSERT INTO trade_calendar VALUES (?, 1)",
                  (f"2026-01-{day:02d}",))

    # stock_lhb_seat_history
    c.execute(
        "CREATE TABLE stock_lhb_seat_history ("
        "code TEXT NOT NULL, trade_date TEXT NOT NULL, reason TEXT NOT NULL, "
        "direction TEXT NOT NULL, rank INTEGER NOT NULL, seat_name TEXT NOT NULL, "
        "operate_dept_code TEXT, seat_uid TEXT, seat_type TEXT NOT NULL, "
        "buy_amt REAL, sell_amt REAL, net_amt REAL NOT NULL, "
        "buy_ratio REAL, sell_ratio REAL, as_of TEXT NOT NULL)"
    )
    c.execute(
        "CREATE INDEX idx_lhb_seat_hist_code_date "
        "ON stock_lhb_seat_history(code, trade_date)"
    )
    c.commit()
    return c


@pytest.fixture
def trading_days(con):
    return load_trading_days(con)


# ---------------------------------------------------------------------------
# C-3a lhb_inst_net_ratio
# ---------------------------------------------------------------------------

class TestInstNetRatio:
    """事件定义、institution 识别、F 范围、无事件不入集不补零。"""

    def test_event_with_institution(self, con):
        """票在 e 上榜且有 institution 行 → 有事件、F ∈ [−1,1]。"""
        e = "2026-01-05"
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'inst1', 'OC1', 'S0', 'institution', 100.0, 20.0, 80.0, 0.5, 0.1, ?)",
            (e, e),
        )
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'sell', 1, 'broker1', 'OC2', 'S100001', 'brokerage', 50.0, 60.0, -10.0, 0.3, 0.4, ?)",
            (e, e),
        )
        con.commit()
        f = lhb_inst_net_ratio(con, "sz.000001", e)
        assert f is not None
        # F = (100 - 20) / ((100+20) + (50+60)) = 80/230
        assert f == pytest.approx(80.0 / 230.0)
        assert -1.0 <= f <= 1.0

    def test_no_institution_no_event(self, con):
        """票上榜但无 institution 行 → None（不补零）。"""
        e = "2026-01-05"
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'broker1', 'OC2', 'S100001', 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_inst_net_ratio(con, "sz.000001", e) is None

    def test_not_on_lhb_no_event(self, con):
        """票不上榜 → None。"""
        assert lhb_inst_net_ratio(con, "sz.999999", "2026-01-05") is None

    def test_institution_only_seat_type(self, con):
        """只认 seat_type='institution'，brokerage 名称含「机构」不算。"""
        e = "2026-01-05"
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, '机构专用', 'OC3', 'S100002', 'brokerage', 100.0, 0.0, 100.0, 1.0, 0.0, ?)",
            (e, e),
        )
        con.commit()
        # brokerage even if seat_name contains '机构' → no institution → None
        assert lhb_inst_net_ratio(con, "sz.000001", e) is None

    def test_f_range_negative(self, con):
        """sell_amt_inst > buy_amt_inst → F < 0。"""
        e = "2026-01-05"
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'inst1', 'OC1', 'S0', 'institution', 10.0, 200.0, -190.0, 0.05, 0.9, ?)",
            (e, e),
        )
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'sell', 1, 'broker1', 'OC2', 'S100001', 'brokerage', 50.0, 60.0, -10.0, 0.3, 0.4, ?)",
            (e, e),
        )
        con.commit()
        f = lhb_inst_net_ratio(con, "sz.000001", e)
        assert f is not None
        assert f < 0

    def test_zero_denominator(self, con):
        """分母 ≤0 → None。"""
        e = "2026-01-05"
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'inst1', 'OC1', 'S0', 'institution', 0.0, 0.0, 0.0, 0.0, 0.0, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_inst_net_ratio(con, "sz.000001", e) is None


# ---------------------------------------------------------------------------
# C-3b lhb_hotseat_follow
# ---------------------------------------------------------------------------

class TestHotseatFollow:
    """热席位定义、trailing 窗口边界、伪码排除、F 范围。"""

    def _seed_hot_seat(self, con, seat_uid: str, e_minus: str, n: int = 3):
        """在 e_minus 日播种 n 行 net_amt>0 的 brokerage 行（跨全市场）。

        e_minus 必须在 e 的 trailing 窗口内（e−120 交易日 ~ e−1）。
        """
        for i in range(n):
            code = f"sh.60000{i}"
            con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES "
                "(?, ?, 'reason1', 'buy', 1, 'broker', 'OC1', ?, 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, ?)",
                (code, e_minus, seat_uid, e_minus),
            )
        con.commit()

    def test_event_with_hot_seat(self, con, trading_days):
        """热席位在 trailing 窗口净买入≥3 → 事件、F ∈ [0,1]。"""
        e = "2026-01-05"
        # 在 e 之前播种热席位
        self._seed_hot_seat(con, "S100001", "2025-12-01", n=3)
        # 事件日 e：该票有买方行属热席位
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'broker_hot', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 2, 'broker_other', 'OC2', 'S100002', 'brokerage', 100.0, 30.0, 70.0, 0.3, 0.1, ?)",
            (e, e),
        )
        con.commit()
        f = lhb_hotseat_follow(con, "sz.000001", e, trading_days)
        assert f is not None
        # F = 200 / (200 + 100) = 2/3
        assert f == pytest.approx(200.0 / 300.0)
        assert 0.0 <= f <= 1.0

    def test_no_hot_seat_no_event(self, con, trading_days):
        """无热席位（trailing 不够 3 次）→ None。"""
        e = "2026-01-05"
        self._seed_hot_seat(con, "S100001", "2025-12-01", n=2)  # 只 2 次
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'broker_hot', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_hotseat_follow(con, "sz.000001", e, trading_days) is None

    def test_pseudo_code_excluded(self, con, trading_days):
        """seat_uid=NULL（伪码）不入热席位。"""
        e = "2026-01-05"
        # 播种 NULL seat_uid 行（不应成为热席位）
        for i in range(5):
            code = f"sh.60000{i}"
            con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES "
                "(?, '2025-06-01', 'reason1', 'buy', 1, 'pseudo', 'OC1', NULL, 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, '2025-06-01')",
                (code,),
            )
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'pseudo', 'OC1', NULL, 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_hotseat_follow(con, "sz.000001", e, trading_days) is None

    def test_s0_excluded(self, con, trading_days):
        """seat_uid='S0'（institution）不入热席位。"""
        e = "2026-01-05"
        self._seed_hot_seat(con, "S0", "2025-12-01", n=5)  # S0 不算热
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'inst', 'OC1', 'S0', 'institution', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_hotseat_follow(con, "sz.000001", e, trading_days) is None

    def test_trailing_window_boundary(self, con, trading_days):
        """trailing 窗口只用 trade_date<e 的行（PIT 安全）。"""
        e = "2026-01-05"
        # 在 e 当天播种热席位（不应计入 trailing）
        for i in range(5):
            code = f"sh.60000{i}"
            con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES "
                "(?, ?, 'reason1', 'buy', 1, 'broker', 'OC1', 'S100001', 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, ?)",
                (code, e, e),
            )
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'buy', 1, 'broker_hot', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.commit()
        # e 当天的行不进 trailing → 无热席位 → None
        assert lhb_hotseat_follow(con, "sz.000001", e, trading_days) is None

    def test_no_buy_direction_hot_seat(self, con, trading_days):
        """热席位只出现在 sell 方（非 buy 行）→ 无事件。"""
        e = "2026-01-05"
        self._seed_hot_seat(con, "S100001", "2025-12-01", n=3)
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "('sz.000001', ?, 'reason1', 'sell', 1, 'broker_hot', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, ?)",
            (e, e),
        )
        con.commit()
        assert lhb_hotseat_follow(con, "sz.000001", e, trading_days) is None


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

class TestUtilities:

    def test_is_institution(self):
        assert is_institution("institution") is True
        assert is_institution("brokerage") is False
        assert is_institution("northbound") is False
        assert is_institution("other") is False

    def test_is_hot_seat_uid(self):
        assert is_hot_seat_uid("S100001") is True
        assert is_hot_seat_uid("S0") is False
        assert is_hot_seat_uid(None) is False
        assert is_hot_seat_uid("") is False

    def test_trailing_window_excludes_e(self, trading_days):
        """trailing 窗口上界 = e−1，不含 e。"""
        e = "2026-01-05"
        start, end = trailing_window(trading_days, e)
        assert end < e
        assert start <= end

    def test_trailing_window_lookback(self, trading_days):
        """trailing 窗口长度 ≤ lookback 交易日。"""
        e = "2026-01-05"
        start, end = trailing_window(trading_days, e)
        # 计算 [start, end] 内的开市日数
        idx_s = trading_days.index(start) if start in trading_days else 0
        idx_e = trading_days.index(end) if end in trading_days else 0
        window_len = idx_e - idx_s + 1
        assert window_len <= HOT_SEAT_LOOKBACK

    def test_trailing_window_no_prior(self, trading_days):
        """e 是最早交易日 → 无前置窗口。"""
        start, end = trailing_window(trading_days, trading_days[0])
        assert start == "" and end == ""
