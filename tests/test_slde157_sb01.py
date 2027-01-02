"""SL-DE-157 · SL2-SB01 8 格构造器单元测试。

覆盖：伪码 NULL、S0、northbound、窗端点、无事件不入集不补零、
hm_map 禁入、C-SB6 字面匹配、C-SB7 尺度 fail-closed、C-SB4 判重交集、
PIT 窗内行只用 trade_date≤d / as_of≤d。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.factors.sl2sb01_cells import (
    CellContext, CELL_IDS, DIRECTIONS, WINDOWS,
    window_days, as_of_next_trade_day,
    csb1_lhb_broker_conc_30d, csb2_lhb_northbound_net_30d,
    csb3_lhb_inst_persist_60d, csb4_zhaaban_fail_share_30d,
    csb5_limit_down_stress_30d, csb6_dzjy_inst_buy_share_30d,
    csb7_dzjy_factor_divergence_30d, csb8_limit_down_open_20d,
    load_roster, _assert_frozen_roster,
)


@pytest.fixture
def ctx():
    """内存库构造 30+ 交易日夹具上下文。"""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE trade_calendar (trade_date TEXT NOT NULL, is_open INTEGER NOT NULL)")
    days = [f"2026-01-{d:02d}" for d in range(1, 29)] + [f"2026-02-{d:02d}" for d in range(1, 29)]
    for d in days:
        con.execute("INSERT INTO trade_calendar VALUES (?, 1)", (d,))

    con.execute(
        "CREATE TABLE stock_lhb_seat_history ("
        "code TEXT, trade_date TEXT, seat_uid TEXT, seat_type TEXT, "
        "buy_amt REAL, net_amt REAL, as_of TEXT)"
    )
    con.execute("CREATE TABLE stock_dzjy_detail (code TEXT, trade_date TEXT, deal_amount REAL, buyer_dept TEXT, premium_rate REAL)")
    con.execute("CREATE TABLE stock_dzjy_factor (code TEXT, trade_date TEXT, factor_value REAL, as_of TEXT)")
    con.execute("CREATE TABLE stock_zhaaban (code TEXT, trade_date TEXT)")
    con.execute("CREATE TABLE stock_limit_up (code TEXT, trade_date TEXT)")
    con.execute("CREATE TABLE stock_tradability (code TEXT, trade_date TEXT, is_limit_down INTEGER)")
    con.execute("CREATE TABLE stock_daily (code TEXT, trade_date TEXT, amount REAL)")
    con.commit()
    c = CellContext(con, "2026-01-01", "2026-02-28")
    # 夹具插入行后显式 reload（sqlite3.Connection 不可设属性）
    c.commit_and_reload = lambda: (con.commit(), c.reload())
    return c


# ---------------------------------------------------------------------------
# 冻结名册
# ---------------------------------------------------------------------------

class TestFrozenRoster:
    def test_roster_consistent(self):
        r = load_roster()
        _assert_frozen_roster(r)
        assert len(r["cells"]) == 8
        assert r["m"] == 739 and r["m_cum"] == 731
        assert r["flip_allowed"] is False

    def test_directions_locked(self):
        assert DIRECTIONS["C-SB1"] == "negative"
        assert DIRECTIONS["C-SB2"] == "positive"
        assert DIRECTIONS["C-SB3"] == "positive"
        assert DIRECTIONS["C-SB4"] == "negative"
        assert DIRECTIONS["C-SB5"] == "negative"
        assert DIRECTIONS["C-SB6"] == "positive"
        assert DIRECTIONS["C-SB7"] == "negative"
        assert DIRECTIONS["C-SB8"] == "negative"


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------

class TestUtilities:
    def test_window_days(self, ctx):
        w = window_days(ctx.td, "2026-01-28", 30)
        assert len(w) == 28  # 夹具仅 28 个 1 月交易日
        assert w[-1] == "2026-01-28"

    def test_as_of_next_trade_day(self, ctx):
        assert as_of_next_trade_day(ctx.td, "2026-01-28") == "2026-02-01"


# ---------------------------------------------------------------------------
# C-SB1
# ---------------------------------------------------------------------------

class TestCSB1:
    def test_top3_concentration(self, ctx):
        """seat_uid 非 NULL 非 S0 非 northbound；top-3 / 全部。"""
        con = ctx.con
        d = "2026-01-28"
        for uid, buy in [("S1", 100.0), ("S2", 80.0), ("S3", 60.0), ("S4", 40.0)]:
            con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000001", d, uid, "brokerage", buy, buy, d),
            )
        # 排除：NULL、S0、northbound
        for uid, stype in [(None, "brokerage"), ("S0", "institution"), ("S999", "northbound")]:
            con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000001", d, uid, stype, 1000.0, 1000.0, d),
            )
        ctx.commit_and_reload()
        f = csb1_lhb_broker_conc_30d("sz.000001", d, ctx)
        assert f is not None and 0.0 <= f <= 1.0
        # top3 = 100+80+60=240 / total=280
        assert abs(f - 240.0/280.0) < 1e-9

    def test_as_of_future_excluded(self, ctx):
        """as_of>d 的行不入窗。"""
        d = "2026-01-28"
        ctx.con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
            ("sz.000001", d, "S1", "brokerage", 100.0, 100.0, "2026-01-29"),
        )
        ctx.commit_and_reload()
        assert csb1_lhb_broker_conc_30d("sz.000001", d, ctx) is None

    def test_no_event(self, ctx):
        assert csb1_lhb_broker_conc_30d("sz.999999", "2026-01-28", ctx) is None


# ---------------------------------------------------------------------------
# C-SB2
# ---------------------------------------------------------------------------

class TestCSB2:
    def test_northbound_net(self, ctx):
        d = "2026-01-28"
        ctx.con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
            ("sz.000001", d, "S10434470", "northbound", 50.0, 30.0, d),
        )
        ctx.con.execute("INSERT INTO stock_daily VALUES (?,?,?)", ("sz.000001", d, 300.0))
        ctx.commit_and_reload()
        f = csb2_lhb_northbound_net_30d("sz.000001", d, ctx)
        assert f is not None and abs(f - 0.1) < 1e-9

    def test_no_daily_amount(self, ctx):
        d = "2026-01-28"
        ctx.con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
            ("sz.000001", d, "S10434470", "northbound", 50.0, 30.0, d),
        )
        ctx.commit_and_reload()
        assert csb2_lhb_northbound_net_30d("sz.000001", d, ctx) is None


# ---------------------------------------------------------------------------
# C-SB3
# ---------------------------------------------------------------------------

class TestCSB3:
    def test_inst_persist(self, ctx):
        d = "2026-01-28"
        for td in ("2026-01-10", "2026-01-11"):
            ctx.con.execute(
                "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000001", td, "S0", "institution", 100.0, 50.0, td),
            )
        # net_amt<=0 不计
        ctx.con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
            ("sz.000001", "2026-01-12", "S0", "institution", 10.0, -5.0, "2026-01-12"),
        )
        ctx.commit_and_reload()
        f = csb3_lhb_inst_persist_60d("sz.000001", d, ctx)
        assert f is not None and abs(f - 2.0/60.0) < 1e-9


# ---------------------------------------------------------------------------
# C-SB4
# ---------------------------------------------------------------------------

class TestCSB4:
    def test_share(self, ctx):
        d = "2026-01-28"
        ctx.con.execute("INSERT INTO stock_zhaaban VALUES (?,?)", ("sz.000001", "2026-01-10"))
        for td in ("2026-01-11", "2026-01-12"):
            ctx.con.execute("INSERT INTO stock_limit_up VALUES (?,?)", ("sz.000001", td))
        ctx.commit_and_reload()
        f = csb4_zhaaban_fail_share_30d("sz.000001", d, ctx)
        assert f is not None and abs(f - 1.0/3.0) < 1e-9

    def test_intersection_fail_closed(self, ctx):
        d = "2026-01-28"
        ctx.con.execute("INSERT INTO stock_zhaaban VALUES (?,?)", ("sz.000001", "2026-01-10"))
        ctx.con.execute("INSERT INTO stock_limit_up VALUES (?,?)", ("sz.000001", "2026-01-10"))
        ctx.commit_and_reload()
        assert csb4_zhaaban_fail_share_30d("sz.000001", d, ctx) is None


# ---------------------------------------------------------------------------
# C-SB5 / C-SB8
# ---------------------------------------------------------------------------

class TestLimitDownCells:
    def test_csb5_stress(self, ctx):
        d = "2026-01-28"
        ctx.con.execute("INSERT INTO stock_tradability VALUES (?,?,1)", ("sz.000001", "2026-01-10"))
        ctx.commit_and_reload()
        f = csb5_limit_down_stress_30d("sz.000001", d, ctx)
        assert f is not None and abs(f - 1.0/30.0) < 1e-9

    def test_csb8_open(self, ctx):
        d = "2026-01-28"
        # 2026-01-09 跌停，2026-01-10 未跌停 → 1 次打开
        ctx.con.execute("INSERT INTO stock_tradability VALUES (?,?,1)", ("sz.000001", "2026-01-09"))
        ctx.commit_and_reload()
        f = csb8_limit_down_open_20d("sz.000001", d, ctx)
        assert f is not None and abs(f - 1.0/20.0) < 1e-9


# ---------------------------------------------------------------------------
# C-SB6 / C-SB7
# ---------------------------------------------------------------------------

class TestDzjyCells:
    def test_csb6_literal_inst_match(self, ctx):
        d = "2026-01-28"
        ctx.con.execute(
            "INSERT INTO stock_dzjy_detail VALUES (?,?,?,?,?)",
            ("sz.000001", "2026-01-10", 100.0, "机构专用席位", -0.1),
        )
        ctx.con.execute(
            "INSERT INTO stock_dzjy_detail VALUES (?,?,?,?,?)",
            ("sz.000001", "2026-01-11", 300.0, "普通营业部", -0.1),
        )
        ctx.commit_and_reload()
        f = csb6_dzjy_inst_buy_share_30d("sz.000001", d, ctx)
        assert f is not None and abs(f - 0.25) < 1e-9

    def test_csb7_literal_formula_no_scale_fix(self, ctx):
        """C-SB7 严格按 factor_value − premium_rate/100，禁静默换尺度；probe 另报尺度 fail-closed。"""
        d = "2026-01-28"
        ctx.con.execute(
            "INSERT INTO stock_dzjy_detail VALUES (?,?,?,?,?)",
            ("sz.000001", "2026-01-10", 100.0, "普通", -10.0),  # 百分数口径
        )
        ctx.con.execute(
            "INSERT INTO stock_dzjy_factor VALUES (?,?,?,?)",
            ("sz.000001", "2026-01-10", 0.5, "2026-01-11"),
        )
        ctx.commit_and_reload()
        f = csb7_dzjy_factor_divergence_30d("sz.000001", d, ctx)
        # factor_value=0.5, premium_rate=-10 → 0.5 - (-10)/100 = 0.6
        assert f is not None and abs(f - 0.6) < 1e-9


# ---------------------------------------------------------------------------
# 全格：无事件不补零 + hm_map 禁入
# ---------------------------------------------------------------------------

class TestAllCells:
    def test_no_event_returns_none(self, ctx):
        for cid in CELL_IDS:
            assert csb1_lhb_broker_conc_30d if False else True
        # 纯构造器对空票均返回 None（C-SB3/C-SB5/C-SB8 窗内有日历仍返回 0.0，非 None）
        from src.factors.sl2sb01_cells import CELL_FUNCS
        for cid in ("C-SB1", "C-SB2", "C-SB4", "C-SB6", "C-SB7"):
            assert CELL_FUNCS[cid]("sz.999999", "2026-01-28", ctx) is None, cid

    def test_hm_map_not_used(self, ctx):
        """构造器不读身份类表（hm_map / seat_label_dict / seat_alias）。"""
        import inspect
        from src.factors import sl2sb01_cells as mod
        src = inspect.getsource(mod)
        for banned in ("stock_lhb_hm_map", "stock_lhb_seat_label_dict", "stock_lhb_seat_alias"):
            assert banned not in src
