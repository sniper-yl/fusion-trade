"""S5 交易日志 (RV-001~RV-007) + 三态执行状态。

R8: 执行状态三态在落库时写入, 不得事后修改。
R9: 信号触发但未成交 -> trade_abandoned (RV-007 放弃票跟踪), 不假设成交。
R4: 交易价格须经 adjust.py 派生 —— 本层读 stock_daily 时带 adj_factor 列,
    统一调 src.data.adjust.apply_hfq 换算前复权, 不另写复权实现 (单点)。
R5: 与 trade_log 的 entry_price/exit_price (引擎 load_hfq 前复权) 保持同一价格基准。
"""
import os, sys, datetime
try:
    from src.data.storage import get_conn, init_schema
    from src.data.adjust import apply_hfq
    from src.trades.is_analysis import MIN_COMMISSION
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import get_conn, init_schema
    from src.data.adjust import apply_hfq
    from src.trades.is_analysis import MIN_COMMISSION

# R8: 三态执行状态
EXECUTION_STATUSES = ("按提示执行", "改价改量", "未执行")
LOT_SIZE = 100


def _validate_status(status):
    if status not in EXECUTION_STATUSES:
        raise ValueError("execution_status must be one of %s, got %r (R8)" % (EXECUTION_STATUSES, status))
    return status


def _validate_quantity(quantity, allow_odd=False):
    """R10: 数量必须为 100 股整数倍且 >0 (P2-3)."""
    qty = int(quantity or 0)
    if qty <= 0:
        raise ValueError("quantity must be > 0 (got %r, R10)" % (quantity,))
    if not allow_odd and qty % LOT_SIZE != 0:
        raise ValueError("quantity must be multiple of %d (got %d, R10)" % (LOT_SIZE, qty))
    return qty


def _validate_cost(cost, source="simulated", allow_low_cost=False):
    """R10: cost 不得为 0 或低于最低佣金 (P2-3).

    模拟对账路径 (source='simulated' 且 allow_low_cost=True) 放行; 真实路径必须校验。
    """
    c = float(cost or 0)
    if c <= 0:
        if source == "simulated" and allow_low_cost:
            return c
        raise ValueError("cost must be > 0 (got %r, R10)" % (cost,))
    if c < MIN_COMMISSION:
        if source == "simulated" and allow_low_cost:
            return c
        raise ValueError("cost %.4f below min commission %.2f (R10)" % (c, MIN_COMMISSION))
    return c


def record_trade(code, signal_date, entry_date, exit_date, entry_price, exit_price,
                 quantity, mae, mfe, cost, planned_price, actual_price,
                 execution_status, decision_basis, source="simulated",
                 direction=None, stop_loss=None, target_price=None,
                 setup_tag=None, r_result=None, run_id=None,
                 allow_low_cost=False, db_path="data/fusiontrader.db"):
    """单笔成交落库 (R8: 三态在落库时写入; R10: 交易规则校验)."""
    init_schema(db_path)
    _validate_status(execution_status)
    qty = _validate_quantity(quantity, allow_odd=(source == "simulated" and allow_low_cost))
    cost_v = _validate_cost(cost, source=source, allow_low_cost=allow_low_cost)
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    position_value = (entry_price or 0) * qty
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO trade_log
           (run_id,code,direction,signal_date,entry_date,exit_date,entry_price,exit_price,quantity,
            position_value,mae,mfe,cost,planned_price,actual_price,stop_loss,target_price,
            setup_tag,r_result,execution_status,decision_basis,source,created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, code, direction, signal_date, entry_date, exit_date, entry_price, exit_price,
         qty, position_value, mae, mfe, cost_v, planned_price, actual_price, stop_loss,
         target_price, setup_tag, r_result,
         _validate_status(execution_status), decision_basis, source, ts),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def record_abandoned(code, signal_date, signal_type, confidence, trigger_factor,
                     reason_abandoned, subsequent_return_5d=None, subsequent_return_10d=None,
                     opportunity_cost=None, run_id=None, source="post_close",
                     db_path="data/fusiontrader.db"):
    """RV-007: 信号触发但未成交 -> 放弃票跟踪 (R9)."""
    init_schema(db_path)
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO trade_abandoned
           (run_id,code,signal_date,signal_type,confidence,trigger_factor,reason_abandoned,
            opportunity_cost,subsequent_return_5d,subsequent_return_10d,source,created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, code, signal_date, signal_type, confidence, trigger_factor, reason_abandoned,
         opportunity_cost, subsequent_return_5d, subsequent_return_10d, source, ts),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def _load_hfq(code, db_path="data/fusiontrader.db"):
    """读取该 code 全序列前复权行情 (R4 单点: 只经 adjust.apply_hfq 换算)。

    stock_daily 存原始价 + adj_factor; 前复权 = 原始价 × adj_factor / 库内最新因子。
    这里与 src.factors.pipeline.load_hfq 走同一入口同一基准 (全年限最新因子),
    保证 trades 层读到的价与引擎写入 trade_log 的 entry/exit_price 同基准 (R5)。
    adj_factor 缺失 -> 抛错 (R1: 不填不猜)。
    返回 DataFrame[trade_date, open, high, low, close, adj_factor] 或 None (无数据)。
    """
    import pandas as pd
    conn = get_conn(db_path)
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,adj_factor FROM stock_daily "
        "WHERE code=? ORDER BY trade_date", conn, params=(code,),
    )
    conn.close()
    if df.empty:
        return None
    if df["adj_factor"].isna().any():
        raise ValueError("adj_factor NULL for %s in stock_daily (R1: reject, 非造数)" % code)
    return apply_hfq(df, db_path=db_path, code=code)


def _calc_subsequent_returns(code, signal_date, db_path="data/fusiontrader.db"):
    """P2-1: 信号日后 5/10 个交易日收益 (相对信号日/其后首个交易日收盘).

    P0-1: 收盘价经 adjust.apply_hfq 换算为前复权 —— 跨除权窗口不能用原始价求比值
          (R5: 与 IS 其余项同基准)。数据不足返回 (None, None), 不造数。
    """
    df = _load_hfq(code, db_path)
    if df is None:
        return None, None
    win = df[df["trade_date"] >= signal_date]
    if win.empty:
        return None, None
    closes = [float(x) for x in win["close"].tolist()]
    base = closes[0]
    if not base or base <= 0:
        return None, None

    def ret_after(n):
        if len(closes) > n and closes[n] and closes[n] > 0:
            return float(closes[n]) / float(base) - 1.0
        return None

    return ret_after(5), ret_after(10)


def _signal_price(code, signal_date, db_path="data/fusiontrader.db"):
    """信号价 = 该股 signal_date 及之前最近交易日的前复权收盘价 (P0-1/R1 不造数)。"""
    df = _load_hfq(code, db_path)
    if df is None:
        return 0.0
    win = df[df["trade_date"] <= signal_date]
    if win.empty:
        return 0.0
    v = win["close"].iloc[-1]
    return float(v) if v and float(v) > 0 else 0.0


def _unfilled_quantity(run_id, code, db_path="data/fusiontrader.db"):
    """数量 = 该 run 同 code 已成交 shares 均值, 缺省 LOT_SIZE (R1 不造数)."""
    conn = get_conn(db_path)
    conn.row_factory = None
    qty_row = conn.execute(
        "SELECT AVG(shares) FROM backtest_trades WHERE run_id=? AND code=?", (run_id, code),
    ).fetchone()
    conn.close()
    return float(qty_row[0]) if qty_row and qty_row[0] else float(LOT_SIZE)


def _c2_opportunity_cost(code, signal_date, run_id, db_path="data/fusiontrader.db"):
    """C2 口径: 机会成本 = qty × price × max(subsequent_return_5d, 0).

    - subsequent_return_5d 由 _calc_subsequent_returns 经 adjust.apply_hfq 前复权收盘计算 (R1/R5)。
    - 下限 0: 放弃票后续下跌 (return<0) 不计入错失 (max(...,0)=0), 仅后续上涨才计。
    - 替代 S5 旧代理口径 (信号价×数量×滑点率, 系统性高估), 旧口径已废除。
    - 数据不足 (后续 5 日无真实收盘) → 返回 (None, None), 落库为 NULL (未定),
      由 is_decompose 计入 opportunity_cost_undetermined, 不静默当 0 (R1 不造数)。
    返回 (opportunity_cost, subsequent_return_5d) 或 (None, None)。
    """
    s5, _s10 = _calc_subsequent_returns(code, signal_date, db_path)
    if s5 is None:
        return None, None
    qty = _unfilled_quantity(run_id, code, db_path)
    price = _signal_price(code, signal_date, db_path)
    if qty <= 0 or price <= 0:
        return 0.0, s5
    opp = qty * price * max(s5, 0.0)
    return opp, s5


def _run_strategy(run_id, db_path="data/fusiontrader.db"):
    """读该 run 的策略名 (P1-1: setup_tag 不得硬编码)。缺失返回 None (不编造)。"""
    conn = get_conn(db_path)
    conn.row_factory = None
    row = conn.execute("SELECT strategy FROM backtest_results WHERE id=?", (run_id,)).fetchone()
    conn.close()
    if not row or not row[0]:
        return None
    return str(row[0]).strip() or None


def _plan_fields(run_id, db_path="data/fusiontrader.db"):
    """R8: 计划字段开仓前派生回填。返回 {(code, entry_date): (stop_loss, target_price, setup_tag)}.

    P0-2: 键为 (code, entry_date) 逐笔派生 —— 同一 code 多笔交易各自取自己的
          开仓前一日行情, 不再后写覆盖前写 (消除张冠李戴)。
    P0-1: 低/高经 adjust.apply_hfq 换算前复权, 与 trade_log 的 entry_price 同基准 (R5)。
    P1-1: setup_tag 读 backtest_results.strategy (不硬编码), 缺失为 None。
    止损 = 开仓日前一交易日真实最低价, 目标 = 其真实最高价 (均为前复权)。
    开仓前取值 (前一日数据), 开仓后不改 (R8)。无前一交易日数据 -> (None, None, tag) 不造数。
    仅派生 trades 层字段, 不改 src/backtest/ 引擎 (R11 边界)。
    """
    setup_tag = _run_strategy(run_id, db_path)
    conn = get_conn(db_path)
    conn.row_factory = None
    rows = conn.execute(
        "SELECT code, entry_date FROM backtest_trades WHERE run_id=? AND entry_date IS NOT NULL",
        (run_id,),
    ).fetchall()
    conn.close()
    out = {}
    cache = {}
    for code, entry_date in rows:
        key = (code, entry_date)
        if key in out:
            continue
        if code not in cache:
            cache[code] = _load_hfq(code, db_path)
        df = cache[code]
        if df is None:
            out[key] = (None, None, setup_tag)
            continue
        prev = df[df["trade_date"] < entry_date]
        if prev.empty:
            out[key] = (None, None, setup_tag)
            continue
        last = prev.iloc[-1]
        low = float(last["low"]) if last["low"] is not None else None
        high = float(last["high"]) if last["high"] is not None else None
        out[key] = (low if low and low > 0 else None,
                    high if high and high > 0 else None,
                    setup_tag)
    return out


def snapshot_positions(positions, run_id=None, snapshot_date=None, source="simulated",
                       db_path="data/fusiontrader.db"):
    """期末未平仓持仓快照 (S4 caveat 2.2). positions: [{code,quantity,cost_price,close_price}]"""
    init_schema(db_path)
    conn = get_conn(db_path)
    sd = snapshot_date or datetime.date.today().isoformat()
    cur = conn.cursor()
    for p in positions:
        upnl = (p.get("close_price") - p.get("cost_price")) * p.get("quantity", 0)
        cur.execute(
            """INSERT INTO position_snapshot
               (run_id,code,quantity,cost_price,close_price,unrealized_pnl,snapshot_date,source)
               VALUES (?,?,?,?,?,?,?,?)""",
            (run_id, p["code"], p.get("quantity"), p.get("cost_price"),
             p.get("close_price"), upnl, sd, source),
        )
    conn.commit()
    conn.close()


def log_from_backtest(run_id, db_path="data/fusiontrader.db"):
    """从回测结果 (backtest_trades + backtest_unfilled) 构建交易日志 + 放弃票 (source=simulated).

    仅用于验证引擎内部对账 (回测成交 = 模拟成交, 执行状态固定"按提示执行")。
    planned_price 由 backtest_results.slippage 反推信号价 (IS 基准端)。

    P1-3: 幂等 —— 先删后写该 run_id 的 simulated 行 (含 position_snapshot), 重复不入库。
    C2:   机会成本改用 subsequent_return_5d 折算 (qty×price×max(ret5,0)), 下限 0; 旧滑点率代理废除。
    R8:   计划字段开仓前派生回填 (止损=前一日真实低/目标=前一日真实高/setup=策略标签);
          r_result = 盈利÷计划风险 (已平仓可复算, 未平仓 NULL)。
    C3:   接线期末未平仓持仓快照 (S6 前置 C1 导出 entry-only 行, 本层幂等消费)。
    P0-1: 未成交写 opportunity_cost + run_id (P2-2)。
    P2-1: 写 subsequent_return_5d/10d (从 stock_daily 真实收盘计算)。
    C7:   模拟来源的放弃票 source='simulated' (不标 post_close, 禁止跨源比对)。
    """
    init_schema(db_path)
    conn = get_conn(db_path)
    conn.row_factory = None
    res = conn.execute("SELECT slippage FROM backtest_results WHERE id=?", (run_id,)).fetchone()
    slippage = float(res[0]) if res and res[0] is not None else 0.0002
    trades = conn.execute(
        "SELECT code,signal_date,entry_date,exit_date,entry_price,exit_price,shares,cost,mae,mfe,direction "
        "FROM backtest_trades WHERE run_id=?", (run_id,),
    ).fetchall()
    unfilled = conn.execute(
        "SELECT code,signal_date,signal_type,reason FROM backtest_unfilled WHERE run_id=?", (run_id,),
    ).fetchall()
    # P1-3: 幂等 —— 先删后写该 run 的 simulated 行 (含 position_snapshot, S6前置 C1)
    conn.execute("DELETE FROM trade_log WHERE run_id=? AND source='simulated'", (run_id,))
    conn.execute("DELETE FROM trade_abandoned WHERE run_id=? AND source='simulated'", (run_id,))
    conn.execute("DELETE FROM position_snapshot WHERE run_id=? AND source='simulated'", (run_id,))
    conn.commit()
    conn.close()

    # R8: 计划字段开仓前派生 (P0-1 前复权 / P0-2 逐笔 / P1-1 读策略名), 开仓后不改
    plan = _plan_fields(run_id, db_path)
    plan_tag = _run_strategy(run_id, db_path)
    created = []
    for t in trades:
        # SELECT 列序: 0=code,1=signal_date,2=entry_date,3=exit_date,
        #              4=entry_price,5=exit_price,6=shares,7=cost,8=mae,9=mfe,10=direction
        # P0-1: 未平仓 (exit_date NULL) 只进 position_snapshot, 不进 trade_log,
        #       不得污染已平仓胜率/IS (R9)。
        if t[3] is None:
            continue
        code = t[0]
        entry_price = t[4]
        exit_price = t[5]
        quantity = int(t[6])
        cost = t[7]
        mae = t[8]
        mfe = t[9]
        direction = t[10] if len(t) > 10 else "long"
        # 反推信号价: 买入含 +slippage (近似, IS 基准端)
        planned = entry_price / (1.0 + slippage)
        # R8: 计划字段开仓前派生回填 (P0-2 逐笔键: 按该笔 entry_date 取前一日真实低/高, 前复权)
        stop_loss, target_price, setup_tag = plan.get((code, t[2]), (None, None, plan_tag))
        # R8: r_result = 盈利 ÷ 计划风险。计划风险 = 开仓前已知的止损位 (止损价 × 数量),
        #     盈利 = (出场-入场)×数量 (已平仓, 未平仓在 P0-1 已剔除故不在此处)。
        risk = (stop_loss * quantity) if (stop_loss is not None and quantity) else None
        pnl_trade = ((exit_price - entry_price) * quantity) if exit_price else None
        r_result = (pnl_trade / risk) if (risk and risk != 0 and pnl_trade is not None) else None
        tid = record_trade(
            code=code, signal_date=t[1], entry_date=t[2], exit_date=t[3],
            entry_price=entry_price, exit_price=exit_price, quantity=quantity,
            mae=mae, mfe=mfe, cost=cost, planned_price=planned, actual_price=entry_price,
            execution_status="按提示执行", decision_basis="照计划", source="simulated",
            direction=direction,
            stop_loss=stop_loss, target_price=target_price,
            setup_tag=setup_tag, r_result=r_result,
            run_id=run_id, allow_low_cost=True, db_path=db_path,
        )
        created.append(tid)
    # C2/R9: 未成交 -> trade_abandoned (机会成本按 subsequent_return_5d 折算, 下限 0)
    for u in unfilled:
        opp, s5 = _c2_opportunity_cost(u[0], u[1], run_id, db_path)
        s10 = _calc_subsequent_returns(u[0], u[1], db_path)[1]
        record_abandoned(
            code=u[0], signal_date=u[1], signal_type=u[2], confidence=None,
            trigger_factor=None, reason_abandoned=u[3], opportunity_cost=opp,
            subsequent_return_5d=s5, subsequent_return_10d=s10, run_id=run_id,
            source="simulated", db_path=db_path,
        )
    # C3/P0-2: 接线期末未平仓持仓快照 (S6 前置 C1 导出 entry-only 行, 幂等消费)
    open_positions = _derive_open_positions(run_id, db_path)
    if open_positions:
        snapshot_positions(open_positions, run_id=run_id, source="simulated", db_path=db_path)
    return len(created), len(unfilled)


def _derive_open_positions(run_id, db_path="data/fusiontrader.db"):
    """从 backtest_trades 派生期末未平仓仓位 (exit_date IS NULL 的行)。

    当前引擎 (engine.py) 只在平仓时写 backtest_trades, 故无未平仓行;
    本函数为 caveat 2.2 提供接线点, 一旦数据源导出 entry-only 行即生效。
    返回 [{code, quantity, cost_price, close_price}]。
    """
    conn = get_conn(db_path)
    conn.row_factory = None
    rows = conn.execute(
        "SELECT code,shares,entry_price,exit_price FROM backtest_trades "
        "WHERE run_id=? AND exit_date IS NULL", (run_id,),
    ).fetchall()
    conn.close()
    return [{"code": r[0], "quantity": int(r[1]), "cost_price": r[2],
             "close_price": r[3] if r[3] is not None else r[2]} for r in rows]


def main(argv=None):
    """CLI: 从最新回测 run 导入交易日志, 输出 IS 分解。用法: python -m src.trades.logger"""
    import argparse
    from .is_analysis import is_from_db, win_rate_closed_only, reconcile_total_return
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", type=int, default=None, help="指定回测 run_id; 缺省取最新")
    ap.add_argument("--db", default="data/fusiontrader.db")
    args = ap.parse_args(argv)
    db_path = args.db
    init_schema(db_path)
    conn = get_conn(db_path)
    conn.row_factory = None
    if args.run_id is None:
        row = conn.execute("SELECT id FROM backtest_results ORDER BY id DESC LIMIT 1").fetchone()
        run_id = row[0] if row else None
    else:
        run_id = args.run_id
    conn.close()
    if run_id is None:
        print("no backtest run found; run backtest first")
        return 1
    created, abandoned = log_from_backtest(run_id, db_path=db_path)
    isres = is_from_db(db_path=db_path, run_id=run_id)
    recon = reconcile_total_return(db_path=db_path, run_id=run_id)
    print("run_id=%s imported_trades=%d abandoned=%d" % (run_id, created, abandoned))
    # P1-2: by_status 为分组 dict, 单独打印; 四项为数值; 未定机会成本单独标注
    std = {k: round(v, 4) for k, v in isres.items()
           if k not in ("by_status",) and isinstance(v, (int, float))}
    print("IS decompose:", std)
    n_und = isres.get("opportunity_cost_undetermined", 0)
    n_ab = isres.get("opportunity_cost_n", 0)
    print("IS opportunity_cost: determined=%d/%d undetermined=%d (未定: 无后续5日数据, 未计入合计, 不造数)"
          % (n_ab - n_und, n_ab, n_und))
    # S7 标注2: C2 下限 0 口径输出层标注 (防误读为对称机会成本, R9 精神)
    print("IS opportunity_cost_note: %s" % isres.get("opportunity_cost_note", ""))
    if isres.get("by_status"):
        print("IS by_status:", {k: {kk: (round(vv, 4) if isinstance(vv, float) else vv)
                                    for kk, vv in v.items()} for k, v in isres["by_status"].items()})
    # S6 caveat 2: 净值法总收益 对账 已平仓笔数收益 + 未平仓浮盈 (禁笔数×单笔)
    # P2-3(必办1): gap 归因 = 交易成本记账残差 (slippage + commission), 随费率单调增大
    #   (F.1 裁决 + QA 独立实证: slip↑ → gap↑)。旧归因措辞已作废, 不再沿用。
    #   旧 run3 gap=5298.34 系历史未导出开仓持仓 (open_unrealized 缺失), 补齐后收敛至 -55.46。
    print("reconcile: net_total_return=%.2f closed_pnl=%.2f open_unrealized=%.2f "
          "(closed+open=%.2f gap=%.2f gap_cause=%s)"
          % (recon["net_total_return"], recon["closed_pnl"],
             recon["open_unrealized"], recon["closed_plus_open"], recon["gap"],
             recon.get("gap_cause", "trading-cost accounting residual (slippage + commission)")))
    conn = get_conn(db_path)
    conn.row_factory = None
    closed = conn.execute(
        "SELECT (exit_price - entry_price) * quantity - cost AS pnl, exit_price, entry_date, exit_date "
        "FROM trade_log WHERE run_id=? AND exit_date IS NOT NULL", (run_id,)).fetchall()
    conn.close()
    wr, n, note = win_rate_closed_only(
        [{"pnl": r[0], "exit_price": r[1], "exit_date": r[3]} for r in closed])
    print("win_rate_closed_only=%.3f (n=%d) note: %s" % (wr, n, note))
    return 0


if __name__ == "__main__":
    sys.exit(main())
