"""S4 回测引擎：滑点显式、成本建模、绩效与交易记录落库。

红线对应:
- R1: 输入全部来自 S1 落库真实数据 (load_hfq) + S2 因子, 不填充/不插值/不虚构成交。
- R2: 滑点必须显式指定, 未指定 -> 拒绝运行; t 日收盘后出信号, t+1 开盘执行, 无未来函数。
- R4: 复权唯一入口 adjust.py (经 load_hfq), 本层不做复权换算。
- R9: 信号触发但未成交 (停牌/缺数据/涨跌停/资金不足) 全部落 backtest_unfilled, 不假设全部成交。

口径提示: 当前 universe 仅 2 只票 (D-9), 回测结果只证明管线可运行, 不具备统计意义。
"""
import argparse
import datetime as _dt
import json
import os
import sys
import time
from collections import namedtuple

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.data.storage import get_conn, init_schema
from src.factors.pipeline import compute_factors, load_hfq
from src.selection.engine import compute_scores
from src.signals.generator import generate_signals

DEFAULT_DB = "data/fusiontrader.db"
DEFAULT_COMMISSION = 0.003
DEFAULT_SLIPPAGE = 0.0002
LOT_SIZE = 100
SLIPPAGE_GRID = (0.0001, 0.0002, 0.0003, 0.0005, 0.0007, 0.0010)
MA_WINDOWS = {5, 10, 20, 60}

Bar = namedtuple("Bar", "open high low close")


class SlippageNotSpecified(ValueError):
    """滑点未显式指定 (R2: 默认 0 = 零成本幻觉, 拒绝运行)。"""


def _limit_pct(code, is_st=False):
    """涨跌停幅度: ST ±5%, 创业板/科创板 20%, 北交所 30%, 其余 10%。"""
    if is_st:
        return 0.05
    num = str(code).split(".")[-1]
    if num.startswith(("300", "301", "688")):
        return 0.20
    if num.startswith(("8", "4", "92")):
        return 0.30
    return 0.10


_ST_HIST_CACHE = None

def load_st_history(db_path):
    global _ST_HIST_CACHE
    import sqlite3
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT code, trade_date, is_st FROM stock_st_history").fetchall()
    except Exception:
        rows = []
    conn.close()
    d = {}
    for r in rows:
        d.setdefault(r["code"], []).append((r["trade_date"], int(r["is_st"])))
    for c in d:
        d[c].sort()
    _ST_HIST_CACHE = d
    return d

def _is_st_asof(code, exec_date):
    global _ST_HIST_CACHE
    if not _ST_HIST_CACHE:
        return False
    recs = _ST_HIST_CACHE.get(code)
    if not recs:
        return False
    last = None
    for td, flag in recs:
        if td <= exec_date:
            last = flag
        else:
            break
    return bool(last) if last is not None else False


def _load_inputs(codes, db_path):
    """读取真实落库数据并计算因果因子 (滚动窗口只回看, 无未来函数)。"""
    prices, factors = {}, {}
    for code in codes:
        df = load_hfq(code, db_path)
        df = df.sort_values("trade_date").reset_index(drop=True)
        prices[code] = df
        fdict, _ = compute_factors(df)
        fdf = pd.DataFrame({k: np.asarray(v, dtype=float) for k, v in fdict.items()})
        fdf.index = df["trade_date"].astype(str).values
        factors[code] = fdf
    return prices, factors


def _price_maps(prices):
    """构造 date -> Bar 与 date -> 前一交易日收盘价, 用于执行与涨跌停判定。"""
    bars, prev_close = {}, {}
    for code, df in prices.items():
        b, pc = {}, {}
        last = None
        for row in df.itertuples():
            d = str(row.trade_date)
            b[d] = Bar(float(row.open), float(row.high), float(row.low), float(row.close))
            pc[d] = last
            last = float(row.close)
        bars[code] = b
        prev_close[code] = pc
    return bars, prev_close


def _signals_from_s3(date, codes, factors, db_path):
    """复用 S3 截面评分 + 信号生成 (同一口径, 不另写一套指标)。"""
    panel = {}
    for code in codes:
        fdf = factors[code]
        if date not in fdf.index:
            continue
        row = fdf.loc[date]
        vals = {k: float(v) for k, v in row.items() if pd.notna(v) and np.isfinite(v)}
        if vals:
            panel[code] = vals
    if not panel:
        return []
    sel, sel_label, _weights = compute_scores(
        panel, db_path, top_n=len(codes), as_of=date
    )
    # SL-DEV-066（SL-AR-043 §3.2）：仅 admitted 行才进信号；pending → 0 条。
    if sel_label != "admitted":
        return []
    sel = sel[sel["factor_status"] == "admitted"]
    items = [
        {"code": r["code"], "rank": int(r["rank"]), "score": float(r["score"]),
         "factor_status": r.get("factor_status")}
        for _, r in sel.iterrows()
    ]
    return generate_signals(items)


def _signals_ma_cross(date, codes, factors, holdings, fast="ma_5", slow="ma_20"):
    """简单均线交叉策略 (仅用于多策略对比/参数优化的载体, 因子值来自 S2)。"""
    out = []
    for code in codes:
        fdf = factors[code]
        if date not in fdf.index:
            continue
        row = fdf.loc[date]
        f, s = row.get(fast), row.get(slow)
        if f is None or s is None or pd.isna(f) or pd.isna(s):
            continue
        if f > s and code not in holdings:
            out.append({"code": code, "signal_type": "buy", "confidence": 0.5,
                        "trigger_factor": "%s>%s" % (fast, slow), "position_suggestion": 1.0})
        elif f <= s and code in holdings:
            out.append({"code": code, "signal_type": "sell", "confidence": 0.5,
                        "trigger_factor": "%s<=%s" % (fast, slow), "position_suggestion": 0.0})
    return out


def run_backtest(codes, strategy="s3_threshold", params=None, start=None, end=None,
                 slippage=None, commission=DEFAULT_COMMISSION, initial_capital=100000.0,
                 max_positions=None, db_path=DEFAULT_DB, persist=True, stop_loss=None):
    """单策略回测 (BT-001)。slippage 必须显式给定, 否则抛 SlippageNotSpecified。

    DS-DE-288 optional `stop_loss`: negative fraction (e.g. -0.04); daily-close stop.
    `stop_loss=None` preserves original behavior. Stops are checked at daily close,
    not intraday touch; execution is close * (1 - slippage), exit_reason=stop_loss_daily_close.
    """
    if slippage is None:
        raise SlippageNotSpecified(
            "slippage is required explicitly (R2). e.g. --slippage 0.0002; "
            "default 0 is forbidden (zero-cost illusion)."
        )
    slippage = float(slippage)
    commission = float(commission)
    if stop_loss is not None:
        stop_loss = float(stop_loss)
        if not (-1.0 < stop_loss < 0.0):
            raise ValueError("stop_loss must be a negative fraction > -1, e.g. -0.04")
    load_st_history(db_path)
    if not (0.0 < slippage <= 0.05):
        raise ValueError("slippage must be > 0 and <= 0.05")
    if commission < 0:
        raise ValueError("commission must be >= 0")
    if strategy not in ("s3_threshold", "ma_cross"):
        raise ValueError("unknown strategy: %s" % strategy)
    if not codes:
        raise ValueError("codes is empty")

    params = dict(params or {})
    fast, slow = int(params.get("fast", 5)), int(params.get("slow", 20))
    if strategy == "ma_cross":
        if fast not in MA_WINDOWS or slow not in MA_WINDOWS:
            raise ValueError("ma windows must be in %s" % sorted(MA_WINDOWS))
        if fast >= slow:
            raise ValueError("fast window must be < slow window")

    max_positions = int(max_positions or len(codes))
    t0 = time.perf_counter()
    db_path = os.path.abspath(db_path)
    init_schema(db_path)
    prices, factors = _load_inputs(list(codes), db_path)
    bars, prev_close = _price_maps(prices)

    calendar = sorted({d for b in bars.values() for d in b})
    if start:
        calendar = [d for d in calendar if d >= str(start)]
    if end:
        calendar = [d for d in calendar if d <= str(end)]
    if len(calendar) < 2:
        raise ValueError("not enough trading days in range")

    cash = float(initial_capital)
    holdings = {}
    trades, unfilled = [], []
    equity_dates, equity_values = [], []
    last_close = {}
    pending_signals = []

    def signal_fn(date, held):
        if strategy == "ma_cross":
            return _signals_ma_cross(date, list(prices), factors, held,
                                     fast="ma_%d" % fast, slow="ma_%d" % slow)
        return _signals_from_s3(date, list(prices), factors, db_path)

    def mark_value():
        v = cash
        for c, h in holdings.items():
            v += h["shares"] * last_close.get(c, h["entry_price"])
        return v

    for idx, date in enumerate(calendar):
        # 1) 执行上一交易日信号 (T+1 开盘)
        for sig in pending_signals:
            code = sig.get("code")
            if sig.get("signal_type") != "sell" or code not in holdings:
                continue
            h = holdings[code]
            bar = bars.get(code, {}).get(date)
            if bar is None or not np.isfinite(bar.open) or bar.open <= 0:
                unfilled.append({"code": code, "signal_date": h["signal_date"],
                                 "exec_date": date, "signal_type": "sell",
                                 "reason": "suspended_or_missing"})
                continue
            pc = prev_close[code].get(date)
            if pc and pc > 0 and (bar.open / pc - 1.0) <= -_limit_pct(code, is_st=_is_st_asof(code, date)) + 1e-9:
                unfilled.append({"code": code, "signal_date": h["signal_date"],
                                 "exec_date": date, "signal_type": "sell",
                                 "reason": "limit_down"})
                continue
            raw = bar.open
            px = raw * (1.0 - slippage)
            gross = h["shares"] * px
            fee = gross * commission
            proceeds = gross - fee
            cash += proceeds
            slip_cost = h["shares"] * (raw - px)
            total_cost = h["entry_fee"] + fee + slip_cost + h["entry_slip"]
            pnl = proceeds - h["entry_total"]
            trades.append({
                "code": code,
                "direction": "long",
                "signal_date": h["signal_date"],
                "entry_date": h["entry_date"],
                "exit_date": date,
                "entry_price": h["entry_price"],
                "exit_price": px,
                "shares": h["shares"],
                "cost": total_cost,
                "pnl": pnl,
                "return": pnl / h["entry_total"] if h["entry_total"] else 0.0,
                "mae": (h["min_low"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
                "mfe": (h["max_high"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
                "holding_days": idx - h["entry_idx"],
                "exit_reason": sig.get("trigger_factor", "signal"),
            })
            del holdings[code]

        # 2) 买入
        slots = max_positions - len(holdings)
        buy_sigs = [s for s in pending_signals
                    if s.get("signal_type") == "buy" and s.get("code") not in holdings]
        if slots > 0 and buy_sigs:
            equity_now = mark_value()
            weight = 1.0 / max_positions
            for sig in buy_sigs[:slots]:
                code = sig["code"]
                bar = bars.get(code, {}).get(date)
                if bar is None or not np.isfinite(bar.open) or bar.open <= 0:
                    unfilled.append({"code": code, "signal_date": sig.get("signal_date"),
                                     "exec_date": date, "signal_type": "buy",
                                     "reason": "suspended_or_missing"})
                    continue
                pc = prev_close[code].get(date)
                if pc and pc > 0 and (bar.open / pc - 1.0) >= _limit_pct(code, is_st=_is_st_asof(code, date)) - 1e-9:
                    unfilled.append({"code": code, "signal_date": sig.get("signal_date"),
                                     "exec_date": date, "signal_type": "buy",
                                     "reason": "limit_up"})
                    continue
                alloc = min(cash, equity_now * weight)
                raw = bar.open
                px = raw * (1.0 + slippage)
                per_share = px * (1.0 + commission)
                shares = int(alloc / per_share / LOT_SIZE) * LOT_SIZE
                if shares <= 0:
                    unfilled.append({"code": code, "signal_date": sig.get("signal_date"),
                                     "exec_date": date, "signal_type": "buy",
                                     "reason": "insufficient_cash"})
                    continue
                gross = shares * px
                fee = gross * commission
                total = gross + fee
                cash -= total
                holdings[code] = {
                    "shares": shares,
                    "entry_price": px,
                    "entry_raw": raw,
                    "entry_date": date,
                    "entry_idx": idx,
                    "entry_fee": fee,
                    "entry_slip": shares * (px - raw),
                    "entry_total": total,
                    "signal_date": sig.get("signal_date"),
                    "max_high": bar.high,
                    "min_low": bar.low,
                }

        # 3) 更新持仓极值 (MAE/MFE) 与收盘市值
        for code, h in holdings.items():
            bar = bars.get(code, {}).get(date)
            if bar is None:
                continue
            if np.isfinite(bar.high):
                h["max_high"] = max(h["max_high"], bar.high)
            if np.isfinite(bar.low):
                h["min_low"] = min(h["min_low"], bar.low)
            if np.isfinite(bar.close):
                last_close[code] = bar.close
        # 3b. DS-DE-288 optional daily-close stop-loss（默认 None 不改变原口径）
        if stop_loss is not None:
            for code in list(holdings.keys()):
                bar = bars.get(code, {}).get(date)
                if bar is None or not np.isfinite(bar.close):
                    continue
                h = holdings[code]
                stop_trigger = h["entry_price"] * (1.0 + stop_loss)
                if bar.close > stop_trigger:
                    continue
                raw = float(bar.close)
                px = raw * (1.0 - slippage)
                gross = h["shares"] * px
                fee = gross * commission
                proceeds = gross - fee
                cash += proceeds
                total_cost = (h["entry_fee"] + fee + h["entry_slip"]
                              + h["shares"] * (raw - px))
                pnl = proceeds - h["entry_total"]
                trades.append({
                    "code": code,
                    "direction": "long",
                    "signal_date": h["signal_date"],
                    "entry_date": h["entry_date"],
                    "exit_date": date,
                    "entry_price": h["entry_price"],
                    "exit_price": px,
                    "shares": h["shares"],
                    "cost": total_cost,
                    "pnl": pnl,
                    "return": pnl / h["entry_total"] if h["entry_total"] else 0.0,
                    "mae": (h["min_low"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
                    "mfe": (h["max_high"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
                    "holding_days": idx - h["entry_idx"],
                    "exit_reason": "stop_loss_daily_close",
                })
                del holdings[code]

        equity_dates.append(date)
        equity_values.append(mark_value())

        # 4) 收盘后生成下一交易日信号
        if idx < len(calendar) - 1:
            sigs = signal_fn(date, holdings)
            for s in sigs:
                s["signal_date"] = date
            pending_signals = sigs
        else:
            pending_signals = []

    # S6前置 (C1): 导出期末未平仓持仓 -> entry-only 行, exit_date=NULL。
    # 闭合 S4 caveat 2.2 数据源缺口: _derive_open_positions 以 exit_date IS NULL 取数。
    # R1: exit_price 用最后一日真实前复权收盘 (last_close), 禁止填充/插值/倒推。
    # R9: 未平仓是未实现仓位, pnl/return 留空 + exit_reason='open_position' 标注,
    #     不得写成已平仓, 不得计入已平仓 n_trades/win_rate。
    # 口径: cost 为单向成本 (买入侧 entry_fee + entry_slip), 与已平仓往返口径不同, 交付中标注。
    open_positions = []
    for code, h in holdings.items():
        close = last_close.get(code)
        if close is None or not np.isfinite(close):
            close = h["entry_price"]
        open_positions.append({
            "code": code, "direction": "long",
            "signal_date": h["signal_date"], "entry_date": h["entry_date"],
            "exit_date": None,
            "entry_price": h["entry_price"], "exit_price": float(close),
            "shares": h["shares"],
            "cost": h["entry_fee"] + h["entry_slip"],
            "pnl": None, "return": None,
            "mae": (h["min_low"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
            "mfe": (h["max_high"] - h["entry_raw"]) / h["entry_raw"] if h["entry_raw"] else 0.0,
            "holding_days": (len(calendar) - 1) - h["entry_idx"],
            "exit_reason": "open_position",
        })

    eq = pd.Series(equity_values, index=equity_dates, dtype=float)
    rets = eq.pct_change().dropna()
    total_return = float(eq.iloc[-1] / initial_capital - 1.0)
    n_days = len(eq)
    annual_return = float((1.0 + total_return) ** (252.0 / max(n_days, 1)) - 1.0) if total_return > -1 else -1.0
    max_dd = float((eq / eq.cummax() - 1.0).min())
    sharpe = float(rets.mean() / rets.std(ddof=1) * np.sqrt(252)) if len(rets) > 1 and rets.std(ddof=1) > 0 else 0.0
    wins = sum(1 for t in trades if t["pnl"] > 0)
    win_rate = float(wins) / len(trades) if trades else 0.0
    elapsed = time.perf_counter() - t0

    run_id = None
    if persist:
        conn = get_conn(db_path)
        cur = conn.cursor()
        ts = _dt.datetime.now().isoformat()
        cur.execute(
            """INSERT INTO backtest_results
               (ts,strategy,params,codes,start_date,end_date,slippage,commission,slippage_source,
                initial_capital,final_equity,total_return,annual_return,max_drawdown,sharpe,
                n_trades,win_rate,n_unfilled,run_seconds,source)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ts, strategy, json.dumps(params, ensure_ascii=False), json.dumps(list(codes)),
             calendar[0], calendar[-1], slippage, commission, "explicit",
             initial_capital, float(eq.iloc[-1]), total_return, annual_return, max_dd, sharpe,
             len(trades), win_rate, len(unfilled), elapsed, "post_close"),
        )
        run_id = cur.lastrowid
        cur.executemany(
            """INSERT INTO backtest_trades
               (run_id,code,direction,signal_date,entry_date,exit_date,entry_price,exit_price,
                shares,cost,pnl,return,mae,mfe,holding_days,exit_reason)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(run_id, t["code"], t["direction"], t["signal_date"], t["entry_date"],
              t["exit_date"], t["entry_price"], t["exit_price"], t["shares"], t["cost"],
              t["pnl"], t["return"], t["mae"], t["mfe"], t["holding_days"], t["exit_reason"])
             for t in trades],
        )
        # S6前置: 期末未平仓持仓写入 entry-only 行 (exit_date=NULL), 不进 n_trades/win_rate
        if open_positions:
            cur.executemany(
                """INSERT INTO backtest_trades
                   (run_id,code,direction,signal_date,entry_date,exit_date,entry_price,exit_price,
                    shares,cost,pnl,return,mae,mfe,holding_days,exit_reason)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [(run_id, op["code"], op["direction"], op["signal_date"], op["entry_date"],
                  None, op["entry_price"], op["exit_price"], op["shares"], op["cost"],
                  op["pnl"], op["return"], op["mae"], op["mfe"], op["holding_days"],
                  "open_position") for op in open_positions],
            )
        cur.executemany(
            """INSERT INTO backtest_unfilled
               (run_id,code,signal_date,exec_date,signal_type,reason)
               VALUES (?,?,?,?,?,?)""",
            [(run_id, u["code"], u["signal_date"], u["exec_date"],
              u["signal_type"], u["reason"]) for u in unfilled],
        )
        conn.commit()
        conn.close()

    return {
        "run_id": run_id,
        "strategy": strategy,
        "params": params,
        "codes": list(codes),
        "start": calendar[0],
        "end": calendar[-1],
        "slippage": slippage,
        "commission": commission,
        "initial_capital": initial_capital,
        "final_equity": float(eq.iloc[-1]),
        "total_return": total_return,
        "annual_return": annual_return,
        "max_drawdown": max_dd,
        "sharpe": sharpe,
        "n_trades": len(trades),
        "win_rate": win_rate,
        "n_unfilled": len(unfilled),
        "n_open_positions": len(open_positions),
        "trade_list": trades,
        "unfilled_list": unfilled,
        "open_positions_list": open_positions,
        "equity_curve": [(d, float(v)) for d, v in zip(equity_dates, equity_values)],
        "runtime_seconds": elapsed,
        "caveat": "universe=%d; factor library pending (D-9), results prove pipeline only, no statistical meaning" % len(codes),
        # S7 必办4 登记 + P1-0 修复: 权重层前视 caveat A 已切换为全因子等权 (1/N),
        # 原全样本 IC 统计量加权路径已删除, 前视已消除; 字段保留至 universe 扩到样本量要求 (D-9)。
        "caveat_A": ("[BLOCKING] 权重层前视 (caveat A): 已修复为全因子等权 (1/N) —— "
                     "原全样本 IC 统计量加权路径已删除 (该统计量依赖未来收益)。"
                     "本回测收益数字不具策略判断意义 (R2); "
                     "须作为策略线阶段 1 gate 前置修复项 (等权 / 滚动窗口 IC), 未修不得进阶段 1。"),
    }


def slippage_sensitivity(codes, strategy="ma_cross", params=None, start=None, end=None,
                         commission=DEFAULT_COMMISSION, initial_capital=100000.0,
                         max_positions=None, db_path=DEFAULT_DB, grid=SLIPPAGE_GRID):
    """滑点敏感性曲线 (0.01%~0.1%)。"""
    rows = []
    for s in grid:
        r = run_backtest(codes, strategy=strategy, params=params, start=start, end=end,
                         slippage=s, commission=commission, initial_capital=initial_capital,
                         max_positions=max_positions, db_path=db_path, persist=False)
        rows.append({"slippage": s, "total_return": r["total_return"],
                     "sharpe": r["sharpe"], "n_trades": r["n_trades"],
                     "final_equity": r["final_equity"]})
    return rows


def compare_strategies(codes, strategies, **kwargs):
    """多策略对比 (BT-002): strategies = [(name, params), ...], 支持 ≥10 个。"""
    results, curves = [], {}
    for i, (name, params) in enumerate(strategies):
        r = run_backtest(codes, strategy=name, params=params, persist=False, **kwargs)
        key = "%s#%d" % (name, i)
        results.append({"name": key, "params": params, "total_return": r["total_return"],
                        "annual_return": r["annual_return"], "max_drawdown": r["max_drawdown"],
                        "sharpe": r["sharpe"], "n_trades": r["n_trades"],
                        "win_rate": r["win_rate"]})
        curves[key] = pd.Series(dict(r["equity_curve"]), dtype=float)
    corr = {}
    if len(curves) >= 2:
        frame = pd.DataFrame(curves)
        corr = frame.pct_change().corr().round(4).to_dict()
    return {"results": results, "return_correlation": corr}


# S7 必办3: 参数高原判据阈值 (R2 过拟合防护, 产品规范 3.5.1「参数高原」项)
# 依据: ① 邻域劣势上限 0.5 = 邻域均值相对最优的落差不超过最优量级的 50%
#        (S4 敏感性实测: 费率翻倍绩效恶化但未腰斩; 微小参数扰动致绩效腰斩即视为对该参数敏感);
#      ② 邻域夏普变异系数上限 1.0 = 标准差不超过均值量级, 否则邻域离散度过高、均值不可信。
PLATEAU_DEFICIT_MAX = 0.5
PLATEAU_CV_MAX = 1.0


def _plateau_verdict(trials, metric="sharpe"):
    """S7 必办3: 参数高原判据 —— 最优参数须落在稳定区间, 而非孤立尖峰 (R2)。

    判据 (两项须同时满足):
      ① 邻域绩效衰减: deficit = (best - neighbor_mean) / max(|best|, eps) <= PLATEAU_DEFICIT_MAX
         —— 最优点邻域绩效不得相对最优骤降 (尖峰的特征是邻域坍塌)。
      ② 夏普均值-方差检验: cv = std(neighbor) / (|mean(neighbor)| + eps) <= PLATEAU_CV_MAX
         —— 邻域离散度不得过大 (邻域均值须可信)。

    邻域定义: 网格上「紧邻」的格点 —— 各维取排序后的前一位/本位/后一位构成的 3×3 区块
      内的其他格点 (不含最优点自身)。该定义不要求网格等步长, 且最优点落在边界时
      仍能取到邻域 (仅邻点数减少)。邻点数 <2 时判据不可判定 (None), 不硬判。

    返回 dict:
      plateau: True(高原/稳健) / False(孤立尖峰/过拟合风险) / None(不可判定)
      best / neighbor_mean / neighbor_std / deficit / cv: 判据中间量
      n_neighbors / reason / thresholds: 说明与阈值
    """
    if not trials:
        return {"plateau": None, "reason": "no trials", "n_neighbors": 0,
                "best": None, "neighbor_mean": None, "neighbor_std": None,
                "deficit": None, "cv": None, "metric": metric,
                "thresholds": {"deficit_max": PLATEAU_DEFICIT_MAX, "cv_max": PLATEAU_CV_MAX}}
    best = trials[0]
    fx = sorted({int(t["fast"]) for t in trials})
    sx = sorted({int(t["slow"]) for t in trials})
    # 网格退化为单点 (两维都只有单一取值) -> 无法评估邻域
    if len(fx) <= 1 and len(sx) <= 1:
        return {"plateau": None, "reason": "degenerate grid (single point)",
                "n_neighbors": 0, "best": best, "neighbor_mean": None, "neighbor_std": None,
                "deficit": None, "cv": None, "metric": metric,
                "thresholds": {"deficit_max": PLATEAU_DEFICIT_MAX, "cv_max": PLATEAU_CV_MAX}}

    def _block(vals, v):
        i = vals.index(v)
        lo = vals[i - 1] if i - 1 >= 0 else None
        hi = vals[i + 1] if i + 1 < len(vals) else None
        return {x for x in (lo, v, hi) if x is not None}

    bf, bs = int(best["fast"]), int(best["slow"])
    fast_block = _block(fx, bf)
    slow_block = _block(sx, bs)
    neighbors = []
    for t in trials[1:]:
        if int(t["fast"]) in fast_block and int(t["slow"]) in slow_block:
            neighbors.append(float(t.get(metric, 0.0) or 0.0))
    if len(neighbors) < 2:
        return {"plateau": None, "reason": "insufficient neighborhood (<2 usable neighbors)",
                "n_neighbors": len(neighbors), "best": best, "neighbor_mean": None,
                "neighbor_std": None, "deficit": None, "cv": None, "metric": metric,
                "thresholds": {"deficit_max": PLATEAU_DEFICIT_MAX, "cv_max": PLATEAU_CV_MAX}}

    best_v = float(best.get(metric, 0.0) or 0.0)
    nmean = sum(neighbors) / len(neighbors)
    var = sum((x - nmean) ** 2 for x in neighbors) / len(neighbors)
    nstd = var ** 0.5
    denom = abs(best_v) if abs(best_v) > 1e-9 else 1e-9
    deficit = (best_v - nmean) / denom
    cv = nstd / (abs(nmean) + 1e-9)
    plateau = (deficit <= PLATEAU_DEFICIT_MAX) and (cv <= PLATEAU_CV_MAX)
    return {
        "plateau": plateau,
        "best": best,
        "neighbor_mean": nmean,
        "neighbor_std": nstd,
        "deficit": deficit,
        "cv": cv,
        "n_neighbors": len(neighbors),
        "metric": metric,
        "thresholds": {"deficit_max": PLATEAU_DEFICIT_MAX, "cv_max": PLATEAU_CV_MAX},
        "reason": ("plateau (neighborhood performance stable)"
                   if plateau else
                   "non-plateau (isolated peak; overfit risk, R2)"),
    }


def grid_optimize(codes, grid, metric="sharpe", **kwargs):
    """参数网格优化 (BT-003)。仅做样本内搜索, 试验次数须登记 (D-1), 结果须样本外验证 (R2)。

    S7 必办3: 附参数高原判据 (plateau) —— 最优点须落在稳定区间而非孤立尖峰 (3.5.1)。
    """
    # N-1: 滑点必须显式给定, 漏传/传 0 须显式报错, 不得静默吞或返回空 trials
    slippage = kwargs.get("slippage", None)
    if slippage is None or not (0.0 < float(slippage) <= 0.05):
        raise SlippageNotSpecified(
            "slippage is required explicitly (R2). e.g. --slippage 0.0002; "
            "default 0 is forbidden (zero-cost illusion)."
        )
    trials = []
    for fast in grid.get("fast", []):
        for slow in grid.get("slow", []):
            if int(fast) >= int(slow):
                continue
            try:
                r = run_backtest(codes, strategy="ma_cross", params={"fast": int(fast), "slow": int(slow)},
                                 persist=False, **kwargs)
            except SlippageNotSpecified:
                # N-1: 漏传/传 0 滑点必须显式报错, 不得静默吞或返回空 trials
                raise
            except ValueError:
                continue  # 仅吞参数校验类错误（如 fast>=slow 之外的非法参数）
            trials.append({"fast": int(fast), "slow": int(slow),
                           "total_return": r["total_return"], "sharpe": r["sharpe"],
                           "max_drawdown": r["max_drawdown"], "n_trades": r["n_trades"]})
    trials.sort(key=lambda x: x[metric], reverse=True)
    return {"trials": trials, "best": trials[0] if trials else None,
            "trial_count": len(trials),
            "plateau": _plateau_verdict(trials, metric=metric),
            "warning": "in-sample grid search; trial count must be recorded (D-1); re-validate out-of-sample (R2)"}


def _parse_strategy_spec(spec):
    out = []
    for tok in [t.strip() for t in str(spec).split(",") if t.strip()]:
        parts = tok.split(":")
        if parts[0] == "ma" and len(parts) == 3:
            out.append(("ma_cross", {"fast": int(parts[1]), "slow": int(parts[2])}))
        elif parts[0] == "ma_cross":
            out.append(("ma_cross", {}))
        else:
            out.append((parts[0], {}))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="S4 backtest engine (slippage must be explicit)")
    ap.add_argument("--codes", nargs="*", default=None)
    ap.add_argument("--strategy", default="s3_threshold", choices=["s3_threshold", "ma_cross"])
    ap.add_argument("--fast", type=int, default=5)
    ap.add_argument("--slow", type=int, default=20)
    ap.add_argument("--slippage", type=float, default=None)
    ap.add_argument("--commission", type=float, default=DEFAULT_COMMISSION)
    ap.add_argument("--start", default=None)
    ap.add_argument("--end", default=None)
    ap.add_argument("--capital", type=float, default=100000.0)
    ap.add_argument("--max-positions", type=int, default=None)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--sensitivity", action="store_true")
    ap.add_argument("--compare", default=None)
    ap.add_argument("--opt", action="store_true")
    ap.add_argument("--no-persist", action="store_true")
    args = ap.parse_args(argv)

    if args.slippage is None:
        print("[REFUSE] --slippage is required explicitly (R2). Example: --slippage 0.0002", file=sys.stderr)
        return 2

    if args.codes is None:
        try:
            from src.data import universe_store
            rds = universe_store.get_rebalance_dates(db_path=args.db)
            args.codes = universe_store.load_universe(rds[-1], db_path=args.db) if rds else ["sh.600000", "sz.000001"]
        except Exception:
            args.codes = ["sh.600000", "sz.000001"]
    params = {"fast": args.fast, "slow": args.slow} if args.strategy == "ma_cross" else {}
    common = dict(start=args.start, end=args.end, commission=args.commission,
                  initial_capital=args.capital, max_positions=args.max_positions,
                  db_path=args.db)

    if args.sensitivity:
        rows = slippage_sensitivity(args.codes, strategy=args.strategy, params=params,
                                    grid=SLIPPAGE_GRID, **common)
        print("slippage  total_return  sharpe  n_trades")
        for r in rows:
            print("%.4f    %+.4f       %+.3f   %d" % (r["slippage"], r["total_return"], r["sharpe"], r["n_trades"]))
        return 0

    if args.compare:
        res = compare_strategies(args.codes, _parse_strategy_spec(args.compare),
                                 slippage=args.slippage, **common)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.opt:
        # S7 必办3: 用 MA_WINDOWS 合法窗口 {5,10,20,60} 网格, 使最优点「一步邻域」有足够邻点
        res = grid_optimize(args.codes, {"fast": [5, 10, 20, 60], "slow": [10, 20, 60]},
                            slippage=args.slippage, **common)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        pv = res.get("plateau") or {}
        print("[plateau] plateau=%s deficit=%s cv=%s n_neighbors=%s reason=%s"
              % (pv.get("plateau"), pv.get("deficit"), pv.get("cv"),
                 pv.get("n_neighbors"), pv.get("reason")))
        return 0

    r = run_backtest(args.codes, strategy=args.strategy, params=params,
                     slippage=args.slippage, persist=not args.no_persist, **common)
    print("run_id:", r["run_id"])
    print("range:", r["start"], "->", r["end"], "| days:", len(r["equity_curve"]))
    print("slippage:", r["slippage"], "| commission:", r["commission"])
    print("final_equity: %.2f | total_return: %+.4f | annual: %+.4f" %
          (r["final_equity"], r["total_return"], r["annual_return"]))
    print("max_drawdown: %.4f | sharpe: %.3f | trades: %d | win_rate: %.3f | unfilled: %d" %
          (r["max_drawdown"], r["sharpe"], r["n_trades"], r["win_rate"], r["n_unfilled"]))
    print("caveat:", r["caveat"])
    # S7 必办4: 权重层前视 caveat A 前置标注 (每次回测输出必现, 修复前收益不具策略判断意义)
    print("caveat_A:", r.get("caveat_A", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
