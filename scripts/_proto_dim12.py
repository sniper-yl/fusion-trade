"""阶段2 · 维度1/维度2 因子原型探索（守门人研究脚本，只读，不写库）。

目的：按 `研究-阶段2-因子重设计与新建章程-守门人.md` §三 的逻辑方向，
构造一批"信号更强"的候选因子原型，用 gate1 同款截面 IC 框架评估其
IC / RankIC / ICIR / t（样本内 23 期 × 全成分），按入围线 |ICIR|>0.5 且 |t|>2 筛选。

关键约束（章程 §四 / R2/R3/R6）：
- 只读：不写生产库、不改 src 正式代码、不动阈值。候选仅在本脚本内计算。
- 只用样本内：rebalance 取 gate1 同款期集（末期为 2026-10-30，其 5 日前瞻越界被
  build_period_frame 同款逻辑自动剔除 -> 有效 23 期），样本外 2026-11-06 后新期一次不看。
- 逻辑驱动：每个候选对应明确经济学逻辑，非暴力扫参数。参数变体少量、且全部计入试探台账。
- 因子窗口严格 <= reb（无未来函数）；复权价经 pipeline.load_hfq 单点。

经济学逻辑（构造依据，非结论）：
维度1 短期反转/超跌——A股小盘短线反转效应（涨幅高者未来收益低，跌深者弹性大）。
维度2 量价——缩量回调=抛压衰竭；量价背离=卖压边际衰竭；换手相对自身历史=剔除活跃度差异。
"""
import sys, os, json
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.data import universe_store
from src.data.storage import get_conn
from src.factors import pipeline
from src.factors.validation import cross_sectional_ic_one_period, icir as _icir, t_value as _tval

DB = os.path.join(ROOT, "data", "fusiontrader.db")
HORIZON = 5


# ---------------- 候选因子构造：每个函数输入单票 <=reb 的 hfq 窗口，输出当日因子值或 NaN ----------------
def _close(df):
    return df["close"].astype(float)

def _vol(df):
    return df["volume"].astype(float)

def _ret(df, n):
    return _close(df).pct_change(n)

def _roll_vol(df, n):
    """波动率代理：日收益 n 日标准差。"""
    return _close(df).pct_change().rolling(n).std()


# 维度1 · 超跌反弹 / 反转×波动过滤
def f_drawdown_10(df):
    """D1-a 超跌深度(10日)：现价距 10 日内最高收盘的回撤。深回撤=错杀候选。"""
    c = _close(df)
    return c / c.rolling(10).max() - 1.0

def f_drawdown_20(df):
    """D1-b 超跌深度(20日)：同上，20 日窗（参数变体）。"""
    c = _close(df)
    return c / c.rolling(20).max() - 1.0

def f_drawdown_10_lowvol(df):
    """D1-c 反转×波动过滤(10日)：深回撤 且 低波动（回撤质量高，非高波动真跌）。"""
    dd = f_drawdown_10(df)
    vol20 = _roll_vol(df, 20)
    # 波动过滤用乘法耦合：低波动时信号更纯。用 rank-free 的 z 乘不稳健，
    # 这里用"回撤 / 波动"的标准化比值，使低波动票的回撤被放大权重。
    return dd / vol20.replace(0, np.nan)

def f_reversal_5(df):
    """D1-d 短期反转(5日)：近 5 日涨幅取负（经典反转，作对照）。"""
    return -_ret(df, 5)


# 维度2 · 缩量回调 / 量价背离 / 换手相对自身历史
def f_pullback_voldry_5(df):
    """D2-a 缩量回调(5日)：价格回调 × 成交量萎缩。逻辑=抛压衰竭。
    构造：5 日收益为负时，取 (5日收益 / 量比)，量比=今量/20日均量。
    缩量下跌 -> 量比<1 -> 比值放大（负值更负=抛压衰竭更深）。"""
    r5 = _ret(df, 5)
    vr = _vol(df) / _vol(df).rolling(20).mean()
    return r5 / vr.replace(0, np.nan)

def f_pullback_voldry_10(df):
    """D2-b 缩量回调(10日)：同上，10 日窗（参数变体）。"""
    r10 = _ret(df, 10)
    vr = _vol(df) / _vol(df).rolling(20).mean()
    return r10 / vr.replace(0, np.nan)

def f_volprice_div_20(df):
    """D2-c 量价背离(20日)：价创新低但量不放大=卖压边际衰竭。
    构造：量百分位 - 价百分位。价处低位(低百分位)而量也低位(不放量下跌) -> 值偏高。"""
    c = _close(df)
    v = _vol(df)
    w = 20
    # 价在其 20 日区间的相对位置(0=最低,1=最高)
    cmin = c.rolling(w).min(); cmax = c.rolling(w).max()
    price_pos = (c - cmin) / (cmax - cmin).replace(0, np.nan)
    vmin = v.rolling(w).min(); vmax = v.rolling(w).max()
    vol_pos = (v - vmin) / (vmax - vmin).replace(0, np.nan)
    return vol_pos - price_pos

def f_turnover_own_pct(df):
    """D2-d 换手相对自身历史分位：今量在自身过去 60 日的分位（高=情绪高潮，预期反转向下）。"""
    v = _vol(df)
    return v.rolling(60).apply(lambda x: pd.Series(x).rank().iloc[-1] / len(x), raw=False)


CANDIDATES = {
    # 维度1
    "proto_dd10": f_drawdown_10,
    "proto_dd20": f_drawdown_20,
    "proto_dd10_lowvol": f_drawdown_10_lowvol,
    "proto_rev5": f_reversal_5,
    # 维度2
    "proto_pull_vd5": f_pullback_voldry_5,
    "proto_pull_vd10": f_pullback_voldry_10,
    "proto_vpdiv20": f_volprice_div_20,
    "proto_turn_ownpct": f_turnover_own_pct,
}


def last_valid(series):
    s = pd.Series(series).astype(float)
    if s.empty:
        return np.nan
    val = s.iloc[-1]
    return float(val) if np.isfinite(val) else np.nan


def main():
    rds = universe_store.get_rebalance_dates(db_path=DB)
    reb_dates = rds[:-1] if len(rds) >= 1 else rds  # 末期前瞻越界会被剔除，显式去掉更清晰
    print(f"[原型] 样本内 rebalance 期数 = {len(reb_dates)}（末={reb_dates[-1]}）", flush=True)

    # 预筛：只对库内确有行情的票构造
    conn = get_conn(DB)
    available = {row[0] for row in conn.execute("SELECT DISTINCT code FROM stock_daily")}
    conn.close()

    price_cache = {}
    per_factor_ics = {k: [] for k in CANDIDATES}
    per_factor_rics = {k: [] for k in CANDIDATES}
    per_factor_ns = {k: [] for k in CANDIDATES}
    last_window_len = {}

    for pi, reb in enumerate(reb_dates, 1):
        codes = universe_store.load_universe(reb, db_path=DB)
        codes = [c for c in codes if c in available]
        # 组装本期截面
        fac_rows = {k: {} for k in CANDIDATES}   # cand -> {code: value}
        fwd = {}
        for code in codes:
            if code not in price_cache:
                try:
                    price_cache[code] = pipeline.load_hfq(code, DB)
                except Exception:
                    price_cache[code] = None
            hfq = price_cache[code]
            if hfq is None or len(hfq) == 0:
                continue
            hfq = hfq.sort_values("trade_date").reset_index(drop=True)
            sub = hfq[hfq["trade_date"] <= reb]
            if sub.empty:
                continue
            future = hfq[hfq["trade_date"] > reb]
            if len(future) < HORIZON:
                continue
            base = sub.iloc[-1]
            if str(base["trade_date"]) != str(reb) or not (float(base.get("volume") or 0) > 0):
                continue
            try:
                fr = float(future.iloc[HORIZON - 1]["close"]) / float(base["close"]) - 1.0
            except (ValueError, TypeError, ZeroDivisionError):
                continue
            if not np.isfinite(fr):
                continue
            # 窗口长度下限：换手分位需 60 日，波动需 20 日
            if len(sub) < 61:
                continue
            fwd[code] = fr
            for k, fn in CANDIDATES.items():
                try:
                    val = last_valid(fn(sub))
                except Exception:
                    val = np.nan
                if np.isfinite(val):
                    fac_rows[k][code] = val

        # 本期逐候选截面 IC
        for k in CANDIDATES:
            rows = fac_rows[k]
            common = [c for c in rows if c in fwd]
            if len(common) < 2:
                per_factor_ns[k].append(len(common))
                continue
            fs = pd.Series([rows[c] for c in common], dtype=float)
            rs = pd.Series([fwd[c] for c in common], dtype=float)
            res, n = cross_sectional_ic_one_period(fs, rs)
            per_factor_ns[k].append(n)
            if res is not None:
                per_factor_ics[k].append(res["ic"])
                per_factor_rics[k].append(res["rankic"])
        last_window_len = {"codes_universe": len(codes), "fwd_valid": len(fwd)}
        print(f"  期 {pi}/{len(reb_dates)} {reb} 成分={len(codes)} 有效前瞻={len(fwd)}", flush=True)

    # 汇总
    results = {}
    for k in CANDIDATES:
        ics = per_factor_ics[k]
        rics = per_factor_rics[k]
        ns = per_factor_ns[k]
        ic_mean = float(np.nanmean(ics)) if ics else np.nan
        ric_mean = float(np.nanmean(rics)) if rics else np.nan
        icir_v = float(_icir(ics)) if len(ics) >= 2 else np.nan
        t_v = float(_tval(ics)) if len(ics) >= 2 else np.nan
        win = float(np.mean(np.array(ics) > 0)) if ics else np.nan
        results[k] = {
            "ic": ic_mean, "rankic": ric_mean, "icir": icir_v, "t_value": t_v,
            "ic_win_rate": win, "valid_periods": len(ics), "min_period_n": int(min(ns)) if ns else 0,
            "abs_icir": abs(icir_v) if np.isfinite(icir_v) else 0.0,
            "abs_t": abs(t_v) if np.isfinite(t_v) else 0.0,
            # 章程入围线（样本内原型层面）
            "shortlist": bool(np.isfinite(icir_v) and abs(icir_v) > 0.5 and np.isfinite(t_v) and abs(t_v) > 2.0),
        }

    order = sorted(results, key=lambda k: -results[k]["abs_icir"])
    print("\n=== 维度1/2 候选原型 · 样本内截面（23 期 × 全成分） ===", flush=True)
    print(f"{'候选':22s} {'IC':>7s} {'RankIC':>7s} {'ICIR':>7s} {'t':>7s} {'胜率':>5s} {'有效P':>5s} {'入围':>4s}")
    for k in order:
        r = results[k]
        print(f"{k:22s} {r['ic']:7.4f} {r['rankic']:7.4f} {r['icir']:7.3f} {r['t_value']:7.2f} "
              f"{r['ic_win_rate']:5.2f} {r['valid_periods']:5d} {'★' if r['shortlist'] else ''}")

    n_short = sum(1 for r in results.values() if r["shortlist"])
    print(f"\n入围候选数（|ICIR|>0.5 且 |t|>2）= {n_short} / {len(results)}", flush=True)

    # 试探台账：本次正式原型评估的构造数（含参数变体）
    out = {
        "sample": {"rebalance_periods": len(reb_dates), "first": str(reb_dates[0]),
                   "last": str(reb_dates[-1]), "horizon": HORIZON,
                   "note": "gate1 同款截面 IC 框架，样本内，只读不落库"},
        "shortlist_rule": "|ICIR|>0.5 且 |t|>2（样本内原型入围线，章程 §二）",
        "n_shortlist": n_short,
        "candidates": results,
        "trials_ledger": {
            "n_constructs_evaluated": len(CANDIDATES),
            "constructs": list(CANDIDATES.keys()),
            "note": "全部计入 R6 试探次数；发新预注册时须如实登记并对挑中者打更大折扣",
        },
        "last_period_window": last_window_len,
        "discipline": "只读/不写库/不改src/不动阈值/不窥探样本外(R3)；逻辑驱动非暴力搜索(R2)",
    }
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "proto_dim12_results.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print("\n证据已存 data/proto_dim12_results.json", flush=True)


if __name__ == "__main__":
    main()
