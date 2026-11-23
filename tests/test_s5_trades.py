import sys, os, sqlite3, tempfile
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.trades.logger import (record_trade, record_abandoned, snapshot_positions,
                               log_from_backtest, EXECUTION_STATUSES)
from src.trades.is_analysis import is_decompose, win_rate_closed_only, is_from_db, reconcile_total_return


def _tmpdb():
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    f.close()
    return f.name


def test_record_trade_three_state():
    db = _tmpdb()
    # 有效三态可落库
    for st in EXECUTION_STATUSES:
        record_trade("sh.600000", "2026-11-02", "2026-11-03", "2026-11-10",
                     10.0, 11.0, 100, -0.02, 0.03, 5.0, 9.99, 10.0,
                     st, "照计划", source="simulated", db_path=db)
    # 无效状态须拒 (R8)
    try:
        record_trade("sh.600000", "2026-11-02", "2026-11-03", "2026-11-10",
                     10.0, 11.0, 100, 0, 0, 0, 9.99, 10.0, "随便写", "照计划", db_path=db)
        assert False, "should raise"
    except ValueError:
        pass
    c = sqlite3.connect(db)
    n = c.execute("SELECT COUNT(*) FROM trade_log").fetchone()[0]
    c.close()
    assert n == 3
    os.unlink(db)


def test_record_trade_persists_fields():
    db = _tmpdb()
    record_trade("sz.000001", "2026-11-02", "2026-11-03", None, 10.0, None, 100,
                 -0.01, 0.02, 6.0, 9.98, 10.05, "按提示执行", "照计划", db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM trade_log").fetchone()
    c.close()
    assert r["planned_price"] == 9.98
    assert r["actual_price"] == 10.05
    assert r["execution_status"] == "按提示执行"
    assert r["decision_basis"] == "照计划"
    assert r["source"] == "simulated"
    os.unlink(db)


def test_is_decompose_includes_opportunity():
    # R9: 未成交必须计入机会成本, 不得排除 (P0-1: 读 opportunity_cost, 非 confidence)
    trades = [{"planned_price": 10.0, "actual_price": 10.05, "quantity": 100, "cost": 5.0}]
    abandoned = [{"opportunity_cost": 5.0}]
    res = is_decompose(trades, abandoned)
    assert res["opportunity_cost"] == 5.0
    assert res["total_is"] > 0
    # 无未成交时机会成本为 0
    res2 = is_decompose(trades, [])
    assert res2["opportunity_cost"] == 0.0
    os.unlink if False else None


def test_abandoned_r9_not_assumed_filled():
    db = _tmpdb()
    record_abandoned("sh.600000", "2026-11-02", "buy", 0.7, "score_threshold",
                     "limit_up", source="post_close", db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM trade_abandoned").fetchone()
    c.close()
    assert r["reason_abandoned"] == "limit_up"
    assert r["signal_type"] == "buy"
    os.unlink(db)


def test_position_snapshot_unrealized():
    db = _tmpdb()
    snapshot_positions([{"code": "sh.600000", "quantity": 200, "cost_price": 10.0,
                         "close_price": 11.0}], db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM position_snapshot").fetchone()
    c.close()
    assert r["unrealized_pnl"] == 200.0  # (11-10)*200
    assert r["quantity"] == 200
    os.unlink(db)


def test_winrate_closed_only_note():
    # caveat 2.3: 胜率注明仅已平仓
    rows = [{"pnl": 10.0, "exit_price": 1.0, "exit_date": "2026-11-10"},
            {"pnl": -5.0, "exit_price": 1.0, "exit_date": "2026-11-10"},
            {"pnl": 0.0, "exit_price": 11.0, "exit_date": None}]  # 未平仓 (exit_date NULL) 不计入, 即使 exit_price 有值
    wr, n, note = win_rate_closed_only(rows)
    assert n == 2  # 未平仓剔除
    assert wr == 0.5
    assert "closed" in note and "excluded" in note


def test_p01_open_position_not_counted_in_winrate():
    # P0-1: 未平仓 (exit_date NULL 但 exit_price 有值) 不计入胜率 (真实形态, 非 exit_price=None 合成行)
    rows = [{"pnl": None, "exit_price": 11.5, "exit_date": None},   # 未平仓: exit_price 有值但 exit_date NULL
            {"pnl": 10.0, "exit_price": 11.0, "exit_date": "2026-11-10"},  # 已平仓
            {"pnl": -5.0, "exit_price": 9.5, "exit_date": "2026-11-10"}]   # 已平仓
    wr, n, note = win_rate_closed_only(rows)
    assert n == 2  # 未平仓不计入, 即使 exit_price 有值 (P0-1 修复前会误计 3)
    assert wr == 0.5


def test_no_avg_times_count_formula():
    # caveat 2.1: 不得用「交易笔数 × 平均单笔盈亏」解释总收益 —— 模块不应暴露该函数
    import src.trades.is_analysis as m
    assert not hasattr(m, "avg_pnl_times_count")
    assert not hasattr(m, "total_return_from_avg")


def test_log_from_backtest(tmp_path):
    # 构造回测数据 (临时库) -> log_from_backtest 导入 + 未成交入 abandoned
    db = str(tmp_path / "bt.db")
    import datetime
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    cur = c.execute("INSERT INTO backtest_results (ts,strategy,params,codes,slippage,commission,slippage_source,initial_capital) "
                    "VALUES ('2026-11-02','ma_cross','{}','[\"sh.600000\"]',0.0002,0.0003,'explicit',100000.0)")
    rid = cur.lastrowid
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               10.02, 11.0, 100, 5.0, 98.0, -0.01, 0.02))
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000001", "2026-11-02", "buy", "limit_up"))
    c.commit(); c.close()
    created, abandoned = log_from_backtest(rid, db_path=db)
    assert created == 1
    assert abandoned == 1  # R9: 未成交计入, 不假设成交
    c = sqlite3.connect(db)
    tl = c.execute("SELECT * FROM trade_log").fetchone()
    ab = c.execute("SELECT * FROM trade_abandoned").fetchone()
    c.close()
    assert tl is not None
    assert ab is not None


# ===== S5 退修 (P2-4) 补充用例 =====

def _seed_run(c, strategy="ma_cross"):
    """插入一条 backtest_results, 返回 run_id."""
    cur = c.execute(
        "INSERT INTO backtest_results (ts,strategy,params,codes,slippage,commission,slippage_source,initial_capital) "
        "VALUES ('2026-11-03',?, '{}', '[\"sh.600000\"]', 0.0002, 0.0003, 'explicit', 100000.0)",
        (strategy,))
    return cur.lastrowid


def test_p23_quantity_and_cost_validation():
    # P2-3: 100 股整数倍 + 最低佣金 5 元校验 (R10)
    db = _tmpdb()
    # 150 股须拒
    try:
        record_trade("sh.600000", "d", "d", "d", 10, 11, 150, 0, 0, 5.0, 9.9, 10.0,
                     "按提示执行", "照计划", source="simulated", db_path=db)
        assert False, "quantity=150 should raise"
    except ValueError:
        pass
    # cost=3 (低于最低佣金 5) 须拒
    try:
        record_trade("sh.600000", "d", "d", "d", 10, 11, 100, 0, 0, 3.0, 9.9, 10.0,
                     "按提示执行", "照计划", source="simulated", db_path=db)
        assert False, "cost=3 should raise"
    except ValueError:
        pass
    # 模拟对账路径 allow_low_cost 放行 (P2-3 允许的例外)
    record_trade("sh.600000", "d", "d", "d", 10, 11, 100, 0, 0, 3.0, 9.9, 10.0,
                 "按提示执行", "照计划", source="simulated", allow_low_cost=True, db_path=db)
    c = sqlite3.connect(db); n = c.execute("SELECT COUNT(*) FROM trade_log").fetchone()[0]; c.close()
    assert n == 1
    os.unlink(db)


def test_p11_delay_cost_sign_and_no_offset():
    # P1-1: 买入 actual>planned => delay_cost>0 (符号正确, 非负); 滑点不互抵
    trades = [{"planned_price": 10.0, "actual_price": 10.05, "quantity": 100,
               "cost": 5.0, "direction": "long"}]
    res = is_decompose(trades, [])
    assert res["delay_cost"] == pytest.approx(5.0)        # (10.05-10)*100, 符号为正
    assert res["execution_cost"] == 0.0    # cost 5.0 全为滑点, 剔除后为 0
    assert res["total_is"] == pytest.approx(5.0)          # 四项之和 = 5.0 (成本口径)


def test_p12_is_by_status_grouping():
    # P1-2: 「改价改量」单独输出, 不混入标准四分解
    trades = [
        {"planned_price": 10.0, "actual_price": 10.05, "quantity": 100, "cost": 5.0,
         "direction": "long", "execution_status": "按提示执行"},
        {"planned_price": 10.0, "actual_price": 10.30, "quantity": 100, "cost": 30.0,
         "direction": "long", "execution_status": "改价改量"},
    ]
    res = is_decompose(trades, [])
    assert "按提示执行" in res["by_status"]
    assert "改价改量" in res["by_status"]
    assert res["by_status"]["改价改量"]["n"] == 1
    assert res["by_status"]["改价改量"]["delay_cost"] == pytest.approx(30.0)  # (10.30-10)*100
    # 标准四分解只统计「按提示执行」
    assert res["delay_cost"] == pytest.approx(5.0)
    assert res["execution_cost"] == 0.0


def test_p01_opportunity_cost_nonzero_on_unfilled_only_run(tmp_path):
    # P0-1: 只有未成交、无成交的 run, 机会成本不被丢弃。
    # S6 C2 口径: 机会成本 = qty×price×max(subsequent_return_5d,0) (下限 0)。
    # 给未成交补后续 5 日上涨数据 -> C2 折算正机会成本 (旧滑点率代理口径已废除)。
    db = str(tmp_path / "r9.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c, strategy="s3_threshold")
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000001", "2026-11-02", "buy", "limit_up"))
    import datetime
    d = datetime.date(2026, 11, 2)
    for i in range(12):  # 11-02..11-13, 5 日后 (11-09) 收盘高于首日 -> C2 >0
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sz.000001", d.isoformat(), 10.0 + i * 0.1, "test", 1.0))
        d += datetime.timedelta(days=1)
    c.commit(); c.close()
    created, abandoned = log_from_backtest(rid, db_path=db)
    assert created == 0 and abandoned == 1
    res = is_from_db(db_path=db, run_id=rid)
    assert res["opportunity_cost"] > 0          # C2 折算 (后续上涨) -> 正机会成本, 不被丢弃
    assert res["total_is"] == res["opportunity_cost"]


def test_p21_subsequent_returns(tmp_path):
    # P2-1: subsequent_return_5d/10d 从 stock_daily 真实收盘计算
    db = str(tmp_path / "p21.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c, strategy="s3_threshold")
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000001", "2026-11-02", "buy", "limit_up"))
    import datetime
    d = datetime.date(2026, 11, 2)
    for i in range(12):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sz.000001", d.isoformat(), 10.0 + i * 0.1, "test", 1.0))
        d += datetime.timedelta(days=1)
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM trade_abandoned").fetchone(); c.close()
    assert r["subsequent_return_5d"] is not None
    assert r["subsequent_return_10d"] is not None
    assert r["subsequent_return_5d"] > 0 and r["subsequent_return_10d"] > 0


def test_p13_log_from_backtest_idempotent(tmp_path):
    # P1-3: 连续跑 3 次, 行数不变 (幂等)
    db = str(tmp_path / "idem.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c)
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               10.02, 11.0, 100, 5.0, 98.0, -0.01, 0.02))
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000001", "2026-11-02", "buy", "limit_up"))
    c.commit(); c.close()
    for _ in range(3):
        log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db)
    tl = c.execute("SELECT COUNT(*) FROM trade_log WHERE run_id=?", (rid,)).fetchone()[0]
    ab = c.execute("SELECT COUNT(*) FROM trade_abandoned WHERE run_id=?", (rid,)).fetchone()[0]
    c.close()
    assert tl == 1 and ab == 1  # 不重复入库


def test_p02_snapshot_wired(tmp_path):
    # P0-2: log_from_backtest 接线 snapshot_positions; 有未平仓行时快照非空
    db = str(tmp_path / "snap.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c)
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,NULL,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03",
               10.02, None, 100, 5.0, None, -0.01, 0.02))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM position_snapshot").fetchone(); c.close()
    assert r is not None  # 接线生效
    assert r["quantity"] == 100


def test_c5_direction_persisted(tmp_path):
    # C5: direction 落库; 计划字段 (止损/目标/setup/R) 待实盘回填 (当前 NULL)
    db = str(tmp_path / "c5.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c)
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               10.02, 11.0, 100, 5.0, 98.0, -0.01, 0.02))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT direction,stop_loss,target_price,setup_tag,r_result FROM trade_log").fetchone()
    c.close()
    assert r["direction"] == "long"
    # S6 R8: 计划字段开仓前派生回填 (stop_loss/target 需前一日行情, 本测试仅有
    # entry 日单行 -> 无前一交易日 -> 止损/目标/风险可复算值留空, 诚实标注不造数)。
    # setup_tag 由策略名派生, 必有值 (不再恒 NULL)。
    assert r["setup_tag"] == "ma_cross"
    assert r["stop_loss"] is None and r["target_price"] is None
    assert r["r_result"] is None  # 无计划风险数据 -> r_result 不可复算, 留空


# ===== S6 IS 深化 (C2/C3/R8 + 四项分解 + 分组 + 净值对账) =====

def _seed_backtest_run(c, strategy="ma_cross"):
    """插入 backtest_results + 一行已平仓 + 一行未成交 + stock_daily 序列, 返回 run_id."""
    cur = c.execute(
        "INSERT INTO backtest_results (ts,strategy,params,codes,slippage,commission,slippage_source,initial_capital,total_return,final_equity) "
        "VALUES ('2026-11-03',?,'{}','[\"sh.600000\"]',0.0002,0.0003,'explicit',100000.0,0.01,101000.0)",
        (strategy,))
    rid = cur.lastrowid
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe,holding_days,exit_reason) "
              "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               10.02, 11.0, 100, 5.0, 98.0, -0.01, 0.02, 7, "signal"))
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,exec_date,signal_type,reason) "
              "VALUES (?,?,?,?,?,?)", (rid, "sz.000001", "2026-11-02", "2026-11-03", "buy", "limit_up"))
    import datetime
    d = datetime.date(2026, 11, 2)
    # sh.600000: 11-01 (entry 前一日, 用于 R8 止损/目标) .. 11-13
    for i in range(14):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,high,low,vendor,adj_factor) "
                  "VALUES (?,?,?,?,?,?,?)",
                  ("sh.600000", (d + datetime.timedelta(days=i)).isoformat(),
                   10.0 + i * 0.05, 10.1 + i * 0.05, 9.9 + i * 0.05, "test", 1.0))
    # sz.000001 (未成交): 后续 5 日下跌 (C2 下限 0 场景)
    for i in range(12):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sz.000001", (d + datetime.timedelta(days=i)).isoformat(), 10.0 - i * 0.2, "test", 1.0))
    return rid


def test_s6_c2_opportunity_cost_downside_is_zero(tmp_path):
    # C2: 放弃票后续下跌 -> max(ret5,0)=0 -> opportunity_cost=0 (不再误报正)
    db = str(tmp_path / "c2.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c, strategy="s3_threshold")
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    ab = c.execute("SELECT * FROM trade_abandoned WHERE run_id=?", (rid,)).fetchone()
    c.close()
    assert ab["subsequent_return_5d"] < 0        # 后续 5 日确实下跌
    assert ab["opportunity_cost"] == 0.0          # C2 下限 0: 下跌不计错失


def test_s6_c2_opportunity_cost_upside_positive(tmp_path):
    # C2: 放弃票后续上涨 -> opportunity_cost > 0 (正确折算真实错失)
    db = str(tmp_path / "c2up.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c, strategy="s3_threshold")
    # 把 sz.000001 未成交改为后续上涨 (覆盖插入的下跌数据)
    c.execute("DELETE FROM stock_daily WHERE code='sz.000001'")
    import datetime
    d = datetime.date(2026, 11, 2)
    for i in range(12):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sz.000001", (d + datetime.timedelta(days=i)).isoformat(), 10.0 + i * 0.2, "test", 1.0))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    ab = c.execute("SELECT * FROM trade_abandoned WHERE run_id=?", (rid,)).fetchone()
    c.close()
    assert ab["subsequent_return_5d"] > 0
    assert ab["opportunity_cost"] > 0            # 后续上涨 -> 正机会成本


def test_s6_c3_snapshot_idempotent(tmp_path):
    # C3: log_from_backtest 重复导入, position_snapshot 行数恒定
    db = str(tmp_path / "c3.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c)
    # 加入未平仓行 (exit_date NULL) 以产生快照
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe,holding_days,exit_reason) "
              "VALUES (?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
              (rid, "sz.000001", "long", "2026-11-02", "2026-11-03",
               10.02, 10.5, 100, 5.0, None, -0.01, 0.02, 7, "open_position"))
    c.commit(); c.close()
    for _ in range(3):
        log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db)
    snap = c.execute("SELECT COUNT(*) FROM position_snapshot WHERE run_id=?", (rid,)).fetchone()[0]
    c.close()
    assert snap == 1  # 3 次导入仍 1 行 (幂等)


def test_s6_r8_plan_fields_backfilled(tmp_path):
    # R8: 计划字段开仓前回填 (stop_loss=前一日低, target=前一日高, setup_tag); r_result 可复算
    db = str(tmp_path / "r8.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c)
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT stop_loss,target_price,setup_tag,r_result FROM trade_log WHERE run_id=?", (rid,)).fetchone()
    c.close()
    assert r["stop_loss"] is not None            # 前一日 (11-01) 真实低 (9.95)
    assert r["target_price"] is not None          # 前一日 (11-01) 真实高 (10.15)
    assert r["setup_tag"] == "ma_cross"
    # r_result 可复算: (11.0-10.02)*100 / (9.95*100)
    expected_r = (11.0 - 10.02) * 100 / (r["stop_loss"] * 100)
    assert r["r_result"] == pytest.approx(expected_r)


def test_s6_is_four_item_identity(tmp_path):
    # 四项分解恒等式: total_is = delay + execution + opportunity + fixed (独立复算吻合)
    db = str(tmp_path / "iso.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c)
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    res = is_from_db(db_path=db, run_id=rid)
    s = res["delay_cost"] + res["execution_cost"] + res["opportunity_cost"] + res["fixed_cost"]
    assert res["total_is"] == pytest.approx(s)    # 四项之和 = total_is
    # 未成交单独计机会成本 (C2 下限 0, 本场景下跌 -> 0), 不混入 delay/exec/fixed
    assert res["by_status"]["按提示执行"]["n"] == 1


def test_s6_reconcile_net_vs_closed_plus_open(tmp_path):
    # 净值法对账: net_total_return ≈ closed_pnl + open_unrealized (期末未平仓纳入)
    db = str(tmp_path / "recon.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_backtest_run(c)
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe,holding_days,exit_reason) "
              "VALUES (?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
              (rid, "sz.000001", "long", "2026-11-02", "2026-11-03",
               10.02, 10.5, 100, 5.0, None, -0.01, 0.02, 7, "open_position"))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    rc = reconcile_total_return(db_path=db, run_id=rid)
    assert rc["open_unrealized"] > 0              # 期末未平仓浮盈 (10.5-10.02)*100
    assert rc["closed_pnl"] > 0                   # 已平仓 (11.0-10.02)*100-5
    # 对账: closed_plus_open = closed_pnl + open_unrealized (净值法与笔数+浮盈一致口径)
    assert rc["closed_plus_open"] == pytest.approx(rc["closed_pnl"] + rc["open_unrealized"])
    # 禁「笔数×单笔」口径: 模块不暴露 avg_pnl_times_count
    import src.trades.is_analysis as m
    assert not hasattr(m, "avg_pnl_times_count")


# ===== S6 返修 (P0-1 / P0-2 / P1-1 / P1-2) =====

def _seed_hfq_series(c, code, start, n, base_close=10.0, step=0.0, adj=1.0):
    import datetime
    d = datetime.date.fromisoformat(start)
    for i in range(n):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,high,low,vendor,adj_factor) "
                  "VALUES (?,?,?,?,?,?,?)",
                  (code, (d + datetime.timedelta(days=i)).isoformat(),
                   base_close + i * step, base_close + i * step + 0.1,
                   base_close + i * step - 0.1, "test", adj))


def test_s6fix_p01_subsequent_returns_use_hfq(tmp_path):
    # P0-1: 跨除权窗口必须用前复权价求比值 (原始价会系统性算错)
    # 构造: adj_factor 在窗口内从 1.0 -> 2.0; 原始价下跌, 但前复权后应一致(不跌)
    db = str(tmp_path / "p01.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    import datetime
    d = datetime.date(2026, 11, 2)
    # 原始价: 第 4 行 (除权日) 10 送 10, raw 从 10 腰斩到 5, adj 同步 1.0 -> 2.0
    # 前复权后价格连续 (无涨跌); 原始价口径则会误判为 -50% 暴跌
    raw = [10.0, 10.0, 10.0] + [5.0] * 9
    adj = [1.0, 1.0, 1.0] + [2.0] * 9
    for i in range(12):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sh.600000", (d + datetime.timedelta(days=i)).isoformat(), raw[i], "test", adj[i]))
    c.commit(); c.close()
    from src.trades.logger import _calc_subsequent_returns
    s5_hfq, _ = _calc_subsequent_returns("sh.600000", "2026-11-02", db)
    s5_raw = raw[5] / raw[0] - 1.0
    assert s5_raw == pytest.approx(-0.5)        # 原始价口径: 假暴跌 (实为除权, 非真跌)
    assert abs(s5_hfq) < 1e-9                   # 前复权口径: 真实收益 0 (除权非下跌)
    os.unlink(db)


def test_s6fix_p01_plan_fields_use_hfq(tmp_path):
    # P0-1: 止损/目标须为前复权价, 与 trade_log.entry_price 同基准
    db = str(tmp_path / "p01b.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c)
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               99.0, 101.0, 100, 5.0, 98.0, -0.01, 0.02))
    # 前一交易日原始价 low=50/high=60, adj_factor=2.0 / 最新=1.0 -> 前复权 100/120
    c.execute("INSERT INTO stock_daily (code,trade_date,close,high,low,vendor,adj_factor) "
              "VALUES (?,?,?,?,?,?,?)", ("sh.600000", "2026-11-02", 55.0, 60.0, 50.0, "test", 2.0))
    c.execute("INSERT INTO stock_daily (code,trade_date,close,high,low,vendor,adj_factor) "
              "VALUES (?,?,?,?,?,?,?)", ("sh.600000", "2026-11-03", 55.0, 60.0, 50.0, "test", 1.0))
    c.commit(); c.close()
    from src.trades.logger import _plan_fields
    plan = _plan_fields(rid, db)
    sl, tp, tag = plan[("sh.600000", "2026-11-03")]
    # 基准 = 全库最新因子 (11-03 的 1.0) -> 11-02 前复权 low=100, high=120
    assert sl == pytest.approx(100.0)
    assert tp == pytest.approx(120.0)
    os.unlink(db)


def test_s6fix_p01_adj_factor_null_rejected(tmp_path):
    # P0-1/R1: adj_factor 缺失必须抛错 (不填不猜, 不走原始价兜底)
    db = str(tmp_path / "p01c.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
              ("sh.600000", "2026-11-02", 10.0, "test", None))
    c.commit(); c.close()
    from src.trades.logger import _load_hfq
    try:
        _load_hfq("sh.600000", db)
        assert False, "adj_factor NULL should raise (R1)"
    except ValueError:
        pass
    os.unlink(db)


def test_s6fix_p02_plan_fields_per_trade(tmp_path):
    # P0-2: 同一 code 多笔交易, 各自取自己 entry_date 的前一日 (不覆写/不张冠李戴)
    db = str(tmp_path / "p02.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c)
    for ed, ex in [("2026-11-03", "2026-11-05"), ("2026-11-07", "2026-11-09")]:
        c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
                  "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (rid, "sh.600000", "long", "2026-11-02", ed, ex, 10.0, 11.0, 100, 5.0, 98.0, -0.01, 0.02))
    import datetime
    d = datetime.date(2026, 11, 1)
    for i in range(10):  # 11-01 起, low 逐日 +1 -> 各笔前一日低不同
        c.execute("INSERT INTO stock_daily (code,trade_date,close,high,low,vendor,adj_factor) "
                  "VALUES (?,?,?,?,?,?,?)",
                  ("sh.600000", (d + datetime.timedelta(days=i)).isoformat(),
                   10.0, 10.0 + i, 9.0 + i, "test", 1.0))
    c.commit(); c.close()
    from src.trades.logger import _plan_fields
    plan = _plan_fields(rid, db)
    # 首笔 entry=11-03 -> 前一日 11-02 (i=1) low=10.0; 次笔 entry=11-07 -> 前一日 11-06 (i=5) low=14.0
    assert plan[("sh.600000", "2026-11-03")][0] == pytest.approx(10.0)
    assert plan[("sh.600000", "2026-11-07")][0] == pytest.approx(14.0)
    assert plan[("sh.600000", "2026-11-03")][0] != plan[("sh.600000", "2026-11-07")][0]
    os.unlink(db)


def test_s6fix_p11_setup_tag_reads_strategy(tmp_path):
    # P1-1: setup_tag 读 backtest_results.strategy, 不硬编码
    db = str(tmp_path / "p11.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c, strategy="s3_threshold")
    c.execute("INSERT INTO backtest_trades (run_id,code,direction,signal_date,entry_date,exit_date,"
              "entry_price,exit_price,shares,cost,pnl,mae,mfe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, "sh.600000", "long", "2026-11-02", "2026-11-03", "2026-11-10",
               10.02, 11.0, 100, 5.0, 98.0, -0.01, 0.02))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    r = c.execute("SELECT setup_tag FROM trade_log WHERE run_id=?", (rid,)).fetchone()
    c.close()
    assert r["setup_tag"] == "s3_threshold"      # 非 ma_cross
    os.unlink(db)


def test_s6fix_p12_opportunity_undetermined_marked(tmp_path):
    # P1-2: 无后续数据的未成交 -> opportunity_cost=None, is_from_db 区分「未定」与「真 0」
    db = str(tmp_path / "p12.db")
    from src.data.storage import init_schema
    init_schema(db)
    c = sqlite3.connect(db)
    rid = _seed_run(c, strategy="s3_threshold")
    # 未成交信号日在数据末尾之后 -> 无后续 5 日数据
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000001", "2027-01-01", "buy", "limit_up"))
    # 另一条: 有后续数据且下跌 -> 真 0
    c.execute("INSERT INTO backtest_unfilled (run_id,code,signal_date,signal_type,reason) "
              "VALUES (?,?,?,?,?)", (rid, "sz.000002", "2026-11-02", "buy", "limit_up"))
    import datetime
    d = datetime.date(2026, 11, 2)
    for i in range(12):
        c.execute("INSERT INTO stock_daily (code,trade_date,close,vendor,adj_factor) VALUES (?,?,?,?,?)",
                  ("sz.000002", (d + datetime.timedelta(days=i)).isoformat(), 10.0 - i * 0.2, "test", 1.0))
    c.commit(); c.close()
    log_from_backtest(rid, db_path=db)
    c = sqlite3.connect(db)
    opps = [r[0] for r in c.execute(
        "SELECT opportunity_cost FROM trade_abandoned WHERE run_id=? ORDER BY code", (rid,)).fetchall()]
    c.close()
    assert None in opps                          # 未定: 无数据 -> None (非 0)
    res = is_from_db(db_path=db, run_id=rid)
    assert res["opportunity_cost_undetermined"] == 1   # 未定笔数被显式标注
    assert res["opportunity_cost_n"] == 2
    assert res["opportunity_cost"] == 0.0              # 未定不计入合计; 真 0 (下跌) 也是 0
    os.unlink(db)


def test_s6fix_p12_truly_zero_still_zero(tmp_path):
    # P1-2: 「真 0」不因未定标注被误判 -> 无未定时 undetermined=0, 机会成本照常累加
    trades = []
    res = is_decompose(trades, [{"opportunity_cost": 0.0}, {"opportunity_cost": 12.5}])
    assert res["opportunity_cost"] == 12.5
    assert res["opportunity_cost_undetermined"] == 0
    res2 = is_decompose(trades, [{"opportunity_cost": None}, {"opportunity_cost": 3.0}])
    assert res2["opportunity_cost"] == 3.0
    assert res2["opportunity_cost_undetermined"] == 1
