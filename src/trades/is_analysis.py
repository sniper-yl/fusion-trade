"""S5/S6 IS 执行落差分析 (机制 5) + 胜率 (caveat 2 三条件).

S4 caveat 2 书面条件落地:
  2.1 禁止用「交易笔数 × 平均单笔盈亏」解释总收益 —— 本模块不提供该函数; IS 以
      mark-to-market 净值曲线为基准 (由回测引擎 equity 序列提供)。
  2.2 持仓快照由 logger.snapshot_positions 提供 (S4 caveat 2.2)。
  2.3 胜率函数显式注明「仅统计已平仓交易, 未平仓仓位不计入」。
"""
import os, sys, datetime
try:
    from src.data.storage import get_conn, init_schema
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import get_conn, init_schema

# 固定成本: 佣金最低 5 元 (R10 真实交易规则)
MIN_COMMISSION = 5.0
# 印花税 (卖出单边)
STAMP_TAX = 0.0005


def _is_one_trade(t):
    """单笔成交的 IS 分解 (P1-1: 方向感知 + 滑点不双计).

    返回 (delay, exec, fixed)。delay 为价格偏离成本 (成本为正);
    exec 从 cost 中剔除价格偏离部分 (滑点), 避免与 cost 内滑点互抵/双计。
    """
    planned = t.get("planned_price") or 0
    actual = t.get("actual_price") or 0
    qty = t.get("quantity") or 0
    direction = (t.get("direction") or "long").lower()
    # 买入 dir_sign=+1 (买贵=成本); 卖出 dir_sign=-1 (卖便宜=成本)
    dir_sign = -1.0 if direction in ("sell", "short", "flat") else 1.0
    cost = t.get("cost") or 0
    delay = 0.0
    if planned > 0 and actual > 0:
        price_dev = (actual - planned) * qty * dir_sign  # 成本为正
        delay = price_dev
        # 滑点已由 price_dev 捕捉; cost 若含滑点则剔除, 避免双计
        exec_contrib = cost - abs(price_dev)
        exec = exec_contrib if exec_contrib > 0 else 0.0
    else:
        exec = cost
    fixed = (MIN_COMMISSION - cost) if 0 < cost < MIN_COMMISSION else 0.0
    return delay, exec, fixed


def is_decompose(trade_rows, abandoned_rows):
    """IS 四项分解 (Perold 1988)。未成交必须计入机会成本 (R9)。

    P1-1: delay_cost 方向感知 (买入 actual-planned, 卖出 planned-actual, 均为成本为正);
          execution_cost 剔除价格偏离 (滑点), 避免与 cost 内滑点互抵/双计。
    P1-2: 按 execution_status 分组; 「改价改量」单独输出, 不混入标准四分解。
         标准四分解 (delay/exec/fixed) 只统计「按提示执行」, 其余状态进 by_status。
    P1-2(S6返修): 机会成本区分「真 0」与「未定」—— opportunity_cost=None 表无后续数据,
          计入 opportunity_cost_undetermined 笔数并在 total_is 中排除, 不静默当 0。

    trade_rows: [{planned_price, actual_price, cost, quantity, direction, execution_status, ...}]
    abandoned_rows: [{opportunity_cost, ...}]  (R9 未成交, 不排除)
    返回 {delay_cost, execution_cost, opportunity_cost, fixed_cost, total_is,
          opportunity_cost_undetermined, opportunity_cost_n, by_status}
    """
    groups = {}
    for t in trade_rows:
        status = t.get("execution_status") or "按提示执行"
        d, e, f = _is_one_trade(t)
        g = groups.setdefault(status, {"delay_cost": 0.0, "execution_cost": 0.0,
                                       "fixed_cost": 0.0, "n": 0})
        g["delay_cost"] += d
        g["execution_cost"] += e
        g["fixed_cost"] += f
        g["n"] += 1
    # 标准四分解 = 「按提示执行」组 (P1-2: 改价改量不混入)
    std = groups.get("按提示执行", {"delay_cost": 0.0, "execution_cost": 0.0,
                                    "fixed_cost": 0.0, "n": 0})
    delay_cost = std["delay_cost"]
    execution_cost = std["execution_cost"]
    fixed_cost = std["fixed_cost"]
    # R9: 机会成本 = 未成交信号的机会损失 (读存储的 opportunity_cost, 不为 0)
    # P1-2(S6返修): None = 无后续数据 -> 未定, 不计入合计, 单独计数; 0.0 = 真 0 (后续下跌)
    opportunity_cost = 0.0
    undetermined = 0
    for a in abandoned_rows:
        v = a.get("opportunity_cost")
        if v is None:
            undetermined += 1
            continue
        opportunity_cost += float(v)
    total = delay_cost + execution_cost + opportunity_cost + fixed_cost
    return {
        "delay_cost": delay_cost,
        "execution_cost": execution_cost,
        "opportunity_cost": opportunity_cost,
        "fixed_cost": fixed_cost,
        "total_is": total,
        "opportunity_cost_undetermined": undetermined,
        "opportunity_cost_n": len(abandoned_rows),
        # S7 标注2: C2 下限 0 口径 —— 输出层显式标注, 防下游误读为对称机会成本 (R9 精神)
        "opportunity_cost_note": ("下限 0: 仅放弃票后续上涨计入错失, 后续下跌为 0 "
                                  "(非对称机会成本; 无非对称的另一半, 不代表真实错失为 0); "
                                  "未定 (无后续数据) 单列 opportunity_cost_undetermined, 不计入合计"),
        "by_status": {k: {"delay_cost": round(v["delay_cost"], 8),
                          "execution_cost": round(v["execution_cost"], 8),
                          "fixed_cost": round(v["fixed_cost"], 8),
                          "n": v["n"]} for k, v in groups.items()},
    }


def win_rate_closed_only(trade_rows):
    """胜率: 仅统计已平仓交易 (caveat 2.3)。未平仓仓位不计入。

    返回 (win_rate, n_closed, note)。note 显式注明限制。
    """
    # P0-1: 以 exit_date 是否非 NULL 判定是否平仓 (未平仓 exit_date=NULL 但 exit_price 有值, 不能混入已平仓)
    closed = [t for t in trade_rows if t.get("exit_date") is not None]
    if not closed:
        return 0.0, 0, "win_rate limited to closed trades; open positions excluded (caveat 2.3)"
    wins = sum(1 for t in closed if (t.get("pnl") or 0) > 0)
    note = "win_rate limited to closed trades (n=%d); open positions excluded (caveat 2.3)" % len(closed)
    return float(wins) / len(closed), len(closed), note


def reconcile_total_return(db_path="data/fusiontrader.db", run_id=None):
    """S6 对账口径 (caveat 2 延续): 净值法总收益 ≈ 已平仓笔数收益 + 未平仓浮盈。

    - 净值法总收益: backtest_results.total_return × initial_capital (引擎 equity 曲线末值, mark-to-market)。
    - 已平仓笔数收益: trade_log 已平仓 (exit_date IS NOT NULL) 的 (exit-entry)*qty - cost 之和。
    - 未平仓浮盈: position_snapshot.unrealized_pnl 之和 (期末 mark-to-market)。
    返回 dict, 含 net_total_return / closed_pnl / open_unrealized / closed_plus_open /
    gap (净值法 - (已平仓+未平仓))。禁止用「笔数 × 单笔盈亏」解释总收益 (caveat 2.1)。
    """
    init_schema(db_path)
    conn = get_conn(db_path)
    conn.row_factory = None
    if run_id:
        res = conn.execute(
            "SELECT total_return, initial_capital FROM backtest_results WHERE id=?", (run_id,)).fetchone()
        closed = conn.execute(
            "SELECT (exit_price-entry_price)*quantity-cost FROM trade_log "
            "WHERE run_id=? AND exit_date IS NOT NULL", (run_id,)).fetchall()
        open_upnl = [r[0] or 0 for r in conn.execute(
            "SELECT unrealized_pnl FROM position_snapshot WHERE run_id=?", (run_id,)).fetchall()]
    else:
        res = conn.execute(
            "SELECT total_return, initial_capital FROM backtest_results ORDER BY id DESC LIMIT 1").fetchone()
        closed = conn.execute(
            "SELECT (exit_price-entry_price)*quantity-cost FROM trade_log WHERE exit_date IS NOT NULL").fetchall()
        open_upnl = [r[0] or 0 for r in conn.execute(
            "SELECT unrealized_pnl FROM position_snapshot").fetchall()]
    conn.close()
    net_total = float(res[0]) * float(res[1]) if res and res[0] is not None else 0.0
    closed_pnl = sum(r[0] or 0 for r in closed)
    open_unrealized = sum(open_upnl)
    closed_plus_open = closed_pnl + open_unrealized
    return {
        "net_total_return": net_total,
        "closed_pnl": closed_pnl,
        "open_unrealized": open_unrealized,
        "closed_plus_open": closed_plus_open,
        "gap": net_total - closed_plus_open,
        "gap_cause": "trading-cost accounting residual (slippage + commission)",
        "note": "reconciliation: net_total_return (mark-to-market) vs closed_pnl + open_unrealized. "
                "gap 归因 = 交易成本记账残差 (slippage + commission): 引擎成交价已含滑点、"
                "逐笔 pnl 已扣佣金, 但净值法 T 日中间时点的现金流/持仓重估与逐笔口径不完全同源, "
                "故残留随费率单调变化 (F.1 裁决, QA 独立实证 slip↑→gap↑)。"
                "旧 run3 的 gap=5298.34 为历史未导出开仓持仓所致 (当时 open_unrealized=0); "
                "同区间重跑补齐未平仓后: 5298.34 - 5353.80(未平仓浮盈) = -55.46 (真残差)。 "
                "'n×per-trade' explanation forbidden (caveat 2.1)",
    }


def is_from_db(db_path="data/fusiontrader.db", run_id=None):
    """从 trade_log + trade_abandoned 读取并做 IS 分解。

    P0-1: 放弃票按 run_id 直接归属 (不再用 signal_date 间接关联), 保证
          「只有未成交、无成交」的 run 机会成本不为 0。
    """
    init_schema(db_path)
    conn = get_conn(db_path)
    conn.row_factory = None
    if run_id:
        rows = conn.execute(
            "SELECT planned_price,actual_price,quantity,cost,execution_status,direction,exit_date "
            "FROM trade_log WHERE run_id=?", (run_id,),
        ).fetchall()
        ab = conn.execute(
            "SELECT opportunity_cost FROM trade_abandoned WHERE run_id=?", (run_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT planned_price,actual_price,quantity,cost,execution_status,direction,exit_date "
            "FROM trade_log").fetchall()
        ab = conn.execute("SELECT opportunity_cost FROM trade_abandoned").fetchall()
    conn.close()
    trades = [{"planned_price": r[0], "actual_price": r[1], "quantity": r[2],
               "cost": r[3], "execution_status": r[4], "direction": r[5],
               "exit_date": r[6]} for r in rows]
    abandoned = [{"opportunity_cost": r[0]} for r in ab]  # P1-2: 保留 None (未定), 不抹成 0
    return is_decompose(trades, abandoned)
