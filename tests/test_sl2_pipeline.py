"""SL-DEV-069 段1/段2 单测：panel 引擎、成本模型、PIT 池（不依赖生产库，mock 数据）。"""
import os
import sqlite3
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.factors import cost_model, pit_filters, preprocess, validation


def test_cost_roundtrip_30_2bp():
    """ADR-042 A5：滑点 10bp/边 往返 30.2bp；20bp 边 50.2bp。"""
    assert cost_model.roundtrip_cost_bps(10) == pytest.approx(30.2, abs=1e-9)
    assert cost_model.roundtrip_cost_bps(20) == pytest.approx(50.2, abs=1e-9)


def test_cost_min_notional_20000():
    """佣金最低 5 元：notional<=20000 取 5 元；>20000 按 2.5bp。"""
    assert cost_model.commission_cost(20_000) == pytest.approx(5.0)
    assert cost_model.commission_cost(19_999) == pytest.approx(5.0)
    assert cost_model.commission_cost(30_000) == pytest.approx(7.5)


def test_cost_net_return_g5():
    """G5：net = gross - turnover*C/10000（货币净收益，禁用 IC 减费用）。"""
    gross = 0.01
    net = cost_model.net_return(gross, 1.0, 30.2)
    assert net == pytest.approx(0.01 - 30.2 / 10_000)


def test_preprocess_fail_closed_missing_industry():
    """缺行业/市值 → PreprocessDataMissing（fail-closed，不返回原值）。"""
    rng = np.random.default_rng(0)
    idx = pd.date_range("2026-01-01", periods=60, freq="B")
    factor = pd.Series(rng.normal(size=60), index=idx)
    with pytest.raises(Exception):
        preprocess.preprocess(factor, mv=None, industry=None)


def test_pit_filters_excludes_north_and_st():
    """pit_universe：默认排除北交所(83/87/92)；可注入 tradability/ST 表。"""
    # 纯函数逻辑用构造数据验证（不依赖生产库）
    assert pit_filters._is_north("830799")
    assert pit_filters._is_north("871234")
    assert pit_filters._is_north("920001")
    assert not pit_filters._is_north("000001")


def test_pit_universe_dual_table_intersection(tmp_path):
    """B1：候选池 = `universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`。

    只出现在单表的票必须被剔除（双表取交），且不再依赖非 PIT `universe_snapshot`。
    """
    db = tmp_path / "pit_dual.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE universe_snapshot_pit(rebalance_date TEXT, code TEXT, "
                "included INT, exclude_reason TEXT, circulating_mv_at_screen REAL, "
                "rule_version TEXT, n_cross_section INT, level_tag TEXT)")
    con.execute("CREATE TABLE universe_tradable_pit(rebalance_date TEXT, code TEXT, "
                "exchange TEXT, tradable INT, traded_at_t INT)")
    con.execute("CREATE TABLE stock_tradability(code TEXT, trade_date TEXT, "
                "is_suspended INT, suspend_basis TEXT, tradable_buy INT, tradable_sell INT)")
    con.execute("CREATE TABLE stock_st_history(code TEXT, trade_date TEXT, is_st INT)")
    reb = "2026-11-20"
    # 快照池：A(两表都有) B(仅快照) D(停牌) E(零成交) H(北交所) I(ST) J(无日频行)
    con.executemany(
        "INSERT INTO universe_snapshot_pit VALUES (?,?,?,?,?,?,?,?)",
        [(reb, c, 1, None, 1e9, "research_universe_v1_pit", 5000, "advice")
         for c in ("sz.000001", "sz.000002", "sz.000004", "sz.000005",
                   "bj.830799", "sz.000006", "sz.000007")])
    # 可交易池：A 有；B 无；D/E/H/I/J 有
    con.executemany(
        "INSERT INTO universe_tradable_pit VALUES (?,?,?,?,?)",
        [(reb, c, c[:2], 1, 1) for c in ("sz.000001", "sz.000004", "sz.000005",
                                         "bj.830799", "sz.000006", "sz.000007")])
    con.executemany(
        "INSERT INTO stock_tradability VALUES (?,?,?,?,?,?)",
        [("sz.000001", reb, 0, "trading", 1, 1),
         ("sz.000004", reb, 1, "trading", 1, 1),          # 停牌
         ("sz.000005", reb, 1, "zero_volume", 1, 1),      # 零成交
         ("bj.830799", reb, 0, "trading", 1, 1),
         ("sz.000006", reb, 0, "trading", 1, 1)])         # ST（无日频记录 J=000007）
    con.execute("INSERT INTO stock_st_history VALUES (?,?,?)", ("sz.000006", reb, 1))
    con.commit()
    con.close()

    kept, stats = pit_filters.pit_universe(reb, str(db))
    assert kept == ["sz.000001"]
    assert stats["source"] == "universe_snapshot_pit∩universe_tradable_pit"
    assert stats["snapshot_included"] == 7
    assert stats["not_tradable_at_t"] == 1      # B：只在快照表 → 第二表未命中
    assert stats["north"] == 1                  # 北交所
    assert stats["st"] == 1
    assert stats["suspended"] == 1
    assert stats["zero_volume"] == 1
    assert stats["no_tradability"] == 1         # J：无日频记录（fail-closed）
    assert stats["kept"] == 1


def test_pit_universe_zero_volume_excluded(tmp_path):
    """B1：`suspend_basis='zero_volume'` 必须落码剔除（真实行值：sz.000805 @ 2013-02-28）。"""
    db = tmp_path / "pit_zero_volume.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE universe_snapshot_pit(rebalance_date TEXT, code TEXT, "
                "included INT, exclude_reason TEXT, circulating_mv_at_screen REAL, "
                "rule_version TEXT, n_cross_section INT, level_tag TEXT)")
    con.execute("CREATE TABLE universe_tradable_pit(rebalance_date TEXT, code TEXT, "
                "exchange TEXT, tradable INT, traded_at_t INT)")
    con.execute("CREATE TABLE stock_tradability(code TEXT, trade_date TEXT, "
                "is_suspended INT, suspend_basis TEXT, tradable_buy INT, tradable_sell INT)")
    con.execute("CREATE TABLE stock_st_history(code TEXT, trade_date TEXT, is_st INT)")
    reb = "2013-02-28"   # 真实库该日存在 zero_volume 行
    con.executemany(
        "INSERT INTO universe_snapshot_pit VALUES (?,?,?,?,?,?,?,?)",
        [(reb, c, 1, None, 5e8, "research_universe_v1_pit", 2400, "advice")
         for c in ("sz.000805", "sz.000002")])
    con.executemany(
        "INSERT INTO universe_tradable_pit VALUES (?,?,?,?,?)",
        [(reb, "sz.000805", "sz", 1, 1), (reb, "sz.000002", "sz", 1, 1)])
    con.executemany(
        "INSERT INTO stock_tradability VALUES (?,?,?,?,?,?)",
        [("sz.000805", reb, 1, "zero_volume", 1, 1),   # 真实行值（零成交）
         ("sz.000002", reb, 0, "trading", 1, 1)])
    con.commit()
    con.close()

    kept, stats = pit_filters.pit_universe(reb, str(db))
    assert kept == ["sz.000002"]
    assert stats["zero_volume"] == 1
    assert "sz.000805" not in kept


def test_pit_universe_sz_000078_caveat_recorded(tmp_path):
    """B1：sz.000078 caveat 必须是**代码级**留痕（docstring 不算），入池内即进 stats。"""
    db = tmp_path / "pit_caveat.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE universe_snapshot_pit(rebalance_date TEXT, code TEXT, "
                "included INT, exclude_reason TEXT, circulating_mv_at_screen REAL, "
                "rule_version TEXT, n_cross_section INT, level_tag TEXT)")
    con.execute("CREATE TABLE universe_tradable_pit(rebalance_date TEXT, code TEXT, "
                "exchange TEXT, tradable INT, traded_at_t INT)")
    con.execute("CREATE TABLE stock_tradability(code TEXT, trade_date TEXT, "
                "is_suspended INT, suspend_basis TEXT, tradable_buy INT, tradable_sell INT)")
    con.execute("CREATE TABLE stock_st_history(code TEXT, trade_date TEXT, is_st INT)")
    reb = "2026-11-20"
    con.execute("INSERT INTO universe_snapshot_pit VALUES (?,?,?,?,?,?,?,?)",
                (reb, "sz.000078", 1, None, 1e9, "research_universe_v1_pit", 5000, "advice"))
    con.execute("INSERT INTO universe_tradable_pit VALUES (?,?,?,?,?)",
                (reb, "sz.000078", "sz", 1, 1))
    con.execute("INSERT INTO stock_tradability VALUES (?,?,?,?,?,?)",
                ("sz.000078", reb, 0, "trading", 1, 1))
    con.commit()
    con.close()

    kept, stats = pit_filters.pit_universe(reb, str(db))
    assert kept == ["sz.000078"]
    assert stats["caveats"] and stats["caveats"][0]["code"] == "sz.000078"
    assert "caveat" in stats["caveats"][0]
    # 常量必须在模块层（代码级），不是仅写在 docstring
    assert "sz.000078" in pit_filters.CAVEAT_CODES


def test_load_universe_uses_pit_dual_table(tmp_path):
    """B1 接线：`panel_engine.load_universe` 必须等于 PIT 双表取交结果。"""
    from src.factors import panel_engine

    db = tmp_path / "pit_wiring.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE universe_snapshot_pit(rebalance_date TEXT, code TEXT, "
                "included INT, exclude_reason TEXT, circulating_mv_at_screen REAL, "
                "rule_version TEXT, n_cross_section INT, level_tag TEXT)")
    con.execute("CREATE TABLE universe_tradable_pit(rebalance_date TEXT, code TEXT, "
                "exchange TEXT, tradable INT, traded_at_t INT)")
    con.execute("CREATE TABLE stock_tradability(code TEXT, trade_date TEXT, "
                "is_suspended INT, suspend_basis TEXT, tradable_buy INT, tradable_sell INT)")
    con.execute("CREATE TABLE stock_st_history(code TEXT, trade_date TEXT, is_st INT)")
    reb = "2026-11-20"
    con.executemany("INSERT INTO universe_snapshot_pit VALUES (?,?,?,?,?,?,?,?)",
                    [(reb, c, 1, None, 1e9, "research_universe_v1_pit", 1, "advice")
                     for c in ("sh.600000", "sz.000001", "sz.000002")])
    con.executemany("INSERT INTO universe_tradable_pit VALUES (?,?,?,?,?)",
                    [(reb, c, c[:2], 1, 1) for c in ("sh.600000", "sz.000001")])
    con.executemany("INSERT INTO stock_tradability VALUES (?,?,?,?,?,?)",
                    [("sh.600000", reb, 0, "trading", 1, 1),
                     ("sz.000001", reb, 1, "trading", 1, 1)])
    con.commit()
    kept_pit, stats = pit_filters.pit_universe(reb, str(db))
    assert kept_pit == ["sh.600000"]
    con.close()

    con = sqlite3.connect(db)
    try:
        assert panel_engine.load_universe(con, reb) == kept_pit
    finally:
        con.close()


def test_industry_asof_never_uses_future_snapshot(tmp_path):
    """B1：行业 as-of 只准取 `snapshot_date <= as_of` 的最近快照；无则缺失（不取未来行）。"""
    db = tmp_path / "industry_asof.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE stock_industry(code TEXT, tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, "
                "sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT, source_tag TEXT, snapshot_date TEXT)")
    con.executemany("INSERT INTO stock_industry VALUES (?,?,?,?,?,?,?,?,?)", [
        ("sh.600000", None, None, None, "银行", None, None, "baostock", "2026-11-11"),
        ("sh.600000", None, None, None, "非银金融", None, None, "baostock", "2026-12-06"),
    ])
    con.commit()

    s, stats = pit_filters.industry_asof(con, ["sh.600000"], "2026-11-20")
    assert s["sh.600000"] == "银行"
    assert stats["snapshot_dates"] == {"2026-11-11": 1}
    assert stats["available"] == 1 and stats["missing"] == 0

    # as_of 早于首个快照 → 缺失（不得取未来行）
    s2, stats2 = pit_filters.industry_asof(con, ["sh.600000"], "2000-01-01")
    assert s2["sh.600000"] is None
    assert stats2["available"] == 0 and stats2["missing"] == 1
    assert stats2["snapshot_dates"] == {}
    con.close()


def test_apply_adj_ratio_semantics_matches_apply_hfq():
    """B2：`_apply_adj` 必须是比值口径 close*adj/base，逐点等于唯一入口 apply_hfq。"""
    from src.data.adjust import apply_hfq
    from src.factors import panel_engine

    df = pd.DataFrame({
        "trade_date": ["2026-11-02", "2026-11-03", "2026-11-04"],
        "close": [10.06, 10.10, 10.26],
        "adj_factor": [2.0, 4.0, 5.0],
    })
    base = 5.0
    out = panel_engine._apply_adj(df, base)
    assert out == pytest.approx([10.06 * 2.0 / 5.0, 10.10 * 4.0 / 5.0, 10.26 * 5.0 / 5.0])
    ref = apply_hfq(df.copy(), price_cols=["close"], base_factor=base)
    assert out == pytest.approx(ref["close"].to_numpy(dtype=float))

    # 必须**不是** cumprod 口径（旧实现首日会衰减到 ~1e-25）
    adj = df["adj_factor"].to_numpy(dtype=float)
    mult = np.cumprod(adj)                                            # [2, 8, 40]
    old = df["close"].to_numpy(dtype=float) * mult / mult[-1]
    assert old[0] == pytest.approx(10.06 * 2.0 / 40.0)   # cumprod 与比值口径数值不同
    assert not np.allclose(old, out)

    # base 缺失：不臆造，回退原始价
    assert panel_engine._apply_adj(df, None) == pytest.approx(df["close"].to_numpy(dtype=float))


# ---- A4 截面执行对齐（SL-DEV-069 返工补：t 收盘定稿→t+1 开盘入→t+1+H 开盘出）----
CAL = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07",
       "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14",
       "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]


def test_a4_normal_alignment():
    """t 收盘定稿 → t+1 开盘入 → t+1+H 开盘出；无停牌时统计窗口=执行窗口。"""
    a = validation.align_entry_exit("2026-12-01", CAL, horizon=5)
    assert a["stat"] == {"entry_date": "2026-12-02", "exit_date": "2026-12-09"}
    assert a["exec"] == a["stat"]
    assert a["exec_available"] is True
    assert a["dropped"] is False
    assert a["entry_defer_days"] == 0 and a["exit_defer_days"] == 0


def test_a4_entry_suspended_defer_one_day():
    """入场日停牌 → 顺延 1 个交易日；顺延标记可见，不静默。"""
    a = validation.align_entry_exit(
        "2026-12-01", CAL, horizon=5,
        buy_ok=lambda d: d != "2026-12-02", sell_ok=lambda d: True)
    assert a["exec"]["entry_date"] == "2026-12-03"
    assert a["entry_defer_days"] == 1
    assert a["entry_deferred"] is True
    # 出场窗口锚定计划入场 + H（口径写死），不随实际入场漂移
    assert a["exec"]["exit_date"] == "2026-12-09"
    assert a["exec_available"] is True


def test_a4_defer_exhausted_drops_order():
    """连续停牌超过 max_defer=2 → 弃单留痕，不得产出可执行收益。"""
    susp = {"2026-12-02", "2026-12-03", "2026-12-04"}
    a = validation.align_entry_exit(
        "2026-12-01", CAL, horizon=5,
        buy_ok=lambda d: d not in susp, sell_ok=lambda d: d not in susp)
    assert a["dropped"] is True
    assert a["exec_available"] is False
    assert "逾期弃单" in a["drop_reason"]
    px = lambda d: 10.0
    out = validation.compute_exec_returns(a, open_price=px, close_price=px)
    assert out["exec_return"] is None      # 弃单不得计入可成交收益
    assert out["exec_available"] is False


def test_a4_stat_vs_exec_returns_separated():
    """B3：统计标签收益 = `open(t+1) → open(t+1+H)`，不得用 t 日收盘价做锚。"""
    a = validation.align_entry_exit("2026-12-01", CAL, horizon=5)
    assert a["stat"] == {"entry_date": "2026-12-02", "exit_date": "2026-12-09"}
    # 刻意让「t 收盘→t+H 收盘」与「t+1 开盘→t+1+H 开盘」给出不同数值
    closes = {"2026-12-01": 10.0, "2026-12-08": 11.0, "2026-12-09": 10.5}
    opens = {"2026-12-02": 10.2, "2026-12-09": 10.6}
    out = validation.compute_exec_returns(
        a, open_price=lambda d: opens.get(d), close_price=lambda d: closes.get(d))
    assert out["stat_label_return"] == pytest.approx(10.6 / 10.2 - 1)   # t+1 开盘 → t+1+H 开盘
    assert out["exec_return"] == pytest.approx(10.6 / 10.2 - 1)
    assert out["stat_anchor"] == "open(t+1)→open(t+1+H)"
    # 反证：旧口径（t 收盘 10.0 → stat.exit 收盘 10.5 = 0.05）不得复现
    assert out["stat_label_return"] != pytest.approx(10.5 / 10.0 - 1)


def test_a4_stat_label_is_t_plus_1_anchor_not_close_of_signal_day():
    """B3 回归：统计标签收益等于 t+1 开盘价的比值，且与 t 日收盘无关。"""
    a = validation.align_entry_exit("2026-12-01", CAL, horizon=5)
    opens = {"2026-12-02": 20.0, "2026-12-09": 22.0}

    def close_that_would_change_answer(d):
        # 若实现偷用信号日收盘价，返回 100 会让结果明显偏离
        return 100.0 if d == "2026-12-01" else 21.0

    out = validation.compute_exec_returns(
        a, open_price=lambda d: opens.get(d), close_price=close_that_would_change_answer)
    assert out["stat_label_return"] == pytest.approx(22.0 / 20.0 - 1)
    assert out["stat_label_dates"] == a["stat"]

    # 价格缺失 → 留空不伪造
    out2 = validation.compute_exec_returns(a, open_price=lambda d: None)
    assert out2["stat_label_return"] is None
    assert out2["note"]
    assert out["exec_available"] is True
