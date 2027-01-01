"""六硬门槛验证 + 单调性诊断 (SG-001~SG-005)."""
import numpy as np
import pandas as pd
from scipy import stats

# P1-1 / 阶段1 截面 IC 切换：方法已切为已校准截面 IC。
CALIBRATED_CROSS_SECTIONAL = "CALIBRATED_CROSS_SECTIONAL"
EVALUATION_METHOD = CALIBRATED_CROSS_SECTIONAL
# B-4: 单票时序路径独立标签，避免与截面准入结果混在同一口径 (R4/R5)
SINGLE_STOCK_TIMESERIES = "SINGLE_STOCK_TIMESERIES"

# 换手率门成本参数 (R2)：双边千三。
COST_BPS_PER_SIDE = 3.0
PERIODS_PER_YEAR = 50  # 5 日 forward return, ~250/5
# IC 衰减分段：近 60 交易日 vs 前 126 交易日 (约 6 个月)
RECENT_WINDOW = 60
EARLY_WINDOW = 126


def _forward_return(df, horizon=5):
    c = df["close"].astype(float)
    return c.shift(-horizon) / c - 1


def ic_series(factor, fwd_ret):
    # single-stock time-series Pearson correlation (NOT cross-sectional IC)
    f = pd.Series(factor).astype(float)
    r = pd.Series(fwd_ret).astype(float)
    mask = f.notna() & r.notna()
    if mask.sum() < 10:
        return np.nan
    return float(np.corrcoef(f[mask], r[mask])[0, 1])


def rankic_series(factor, fwd_ret):
    f = pd.Series(factor).astype(float).rank()
    r = pd.Series(fwd_ret).astype(float).rank()
    mask = f.notna() & r.notna()
    if mask.sum() < 10:
        return np.nan
    return float(np.corrcoef(f[mask], r[mask])[0, 1])


def icir(ic_list):
    arr = np.array(ic_list, dtype=float)
    arr = arr[~np.isnan(arr)]
    if len(arr) < 2:
        return np.nan
    return float(arr.mean() / arr.std(ddof=1)) if arr.std(ddof=1) > 0 else np.nan


def t_value(ic_list):
    arr = np.array(ic_list, dtype=float)
    arr = arr[~np.isnan(arr)]
    if len(arr) < 2:
        return np.nan
    return float(stats.ttest_1samp(arr, 0).statistic)


def ic_win_rate(ic_list):
    arr = np.array(ic_list, dtype=float)
    arr = arr[~np.isnan(arr)]
    if len(arr) == 0:
        return np.nan
    return float((arr > 0).mean())


def monotonicity(factor, fwd_ret, n=5):
    f = pd.Series(factor).astype(float)
    r = pd.Series(fwd_ret).astype(float)
    mask = f.notna() & r.notna()
    if mask.sum() < n * 5:
        return {"directions": [], "monotonic": False, "note": "insufficient data"}
    q = pd.qcut(f[mask], n, labels=False, duplicates="drop")
    grp = pd.DataFrame({"q": q, "r": r[mask]}).groupby("q")["r"].mean()
    dirs = [float(x) for x in grp.values]
    inc = all(dirs[i] <= dirs[i+1] for i in range(len(dirs)-1))
    dec = all(dirs[i] >= dirs[i+1] for i in range(len(dirs)-1))
    return {"directions": dirs, "monotonic": bool(inc or dec), "note": "ideal" if (inc or dec) else "non-monotonic (diagnostic only)"}


def turnover_cost_check(factor, df, cost_bps=COST_BPS_PER_SIDE):
    """P0-1: 真实换手率门。用因子值排序的期际变动估算换手率。

    公式:
      turnover_t = |rank(factor_t) - rank(factor_{t-1})| / N   (N = 有效期数)
      turnover   = mean(turnover_t)                            (0~1, 期均换手比例)
    净收益近似 (因子方向收益近似, 每期, 无回测引擎):
      cost_per_period = turnover * 2 * cost_bps/10000          (双边千三)
      net             = ic_mean - cost_per_period
    门槛: gate5 = (net >= 0)
    数据不足 (<30 期) 或 ic 不可得时返回 None (pending, 不计通过)。
    """
    f = pd.Series(factor).astype(float)
    if f.notna().sum() < 30:
        return {"turnover_ok": None, "turnover_value": None, "net": None,
                "note": "insufficient data (pending)"}
    ranks = f.rank()
    delta = (ranks - ranks.shift(1)).abs()
    valid = delta.notna()
    n = max(valid.sum(), 1)
    turnover = float(delta[valid].mean() / n)
    fwd = _forward_return(df, horizon=5)
    f2 = pd.Series(factor).astype(float)
    r2 = pd.Series(fwd).astype(float)
    m = f2.notna() & r2.notna()
    ic_mean = float(np.corrcoef(f2[m], r2[m])[0, 1]) if m.sum() >= 10 else np.nan
    if np.isnan(ic_mean):
        return {"turnover_ok": None, "turnover_value": turnover, "net": None,
                "note": "ic unavailable (pending)"}
    cost_per_period = turnover * 2 * cost_bps / 10000.0
    net = ic_mean - cost_per_period
    # S7 标注1(31-1): G5 换手率净收益为 MVP 近似口径, 失效边界随结果输出 (不改公式)
    #   近似点: 用「排序变动 / N」估换手比例, 假设每次变动全额双边交易、无分批/无持有期调整;
    #   失效边界: 策略线阶段 1 前仅作 MVP 过渡口径, 不得作为策略判断依据;
    #            扩样本 / 进阶段 1 前须补精确口径 (真实持仓换手 + 分档费率)。
    return {"turnover_ok": bool(net >= 0), "turnover_value": turnover,
            "net": net, "ic_mean": ic_mean, "cost_per_period": cost_per_period,
            "formula": "net = ic_mean - turnover * 2 * 0.0003",
            "approximation": "MVP approximate turnover proxy (rank-change/N); "
                             "invalid as strategy-judgment basis before strategy-line stage 1; "
                             "replace with exact turnover accounting before expanding universe (S7 标注1)"}


def ic_decay_calc(factor, fwd_ret, recent=RECENT_WINDOW, early=EARLY_WINDOW):
    """P0-2: 真实 IC 衰减。近 recent 日 vs 此前 early 日两段。

    返回 (ic_recent, ic_6m, decay, note)。
    同号才比；异号记衰减失效 (decay<0)。任一段数据不足 -> None (pending)。
    """
    f = pd.Series(factor).astype(float)
    r = pd.Series(fwd_ret).astype(float)
    idx = f.index
    n = len(idx)
    if n < recent + 10:
        return None, None, None, "insufficient data (pending)"
    # 近段: 最后 recent 个有效位置
    valid_mask = f.notna() & r.notna()
    valid_pos = np.where(valid_mask.values)[0]
    if len(valid_pos) < 10:
        return None, None, None, "insufficient data (pending)"
    # 近段取最后 recent 个(按原始位置)
    recent_pos = valid_pos[valid_pos >= n - recent]
    # 早段取 recent 之前的 early 个
    early_pos = valid_pos[(valid_pos < n - recent)]
    early_pos = early_pos[early_pos >= max(0, n - recent - early)] if len(early_pos) else early_pos

    def _ic(pos):
        if len(pos) < 10:
            return np.nan
        return float(np.corrcoef(f.iloc[pos], r.iloc[pos])[0, 1])

    ic_recent = _ic(recent_pos)
    ic_6m = _ic(early_pos)
    if np.isnan(ic_recent) or np.isnan(ic_6m) or ic_6m == 0:
        return ic_recent if not np.isnan(ic_recent) else None, ic_6m if not np.isnan(ic_6m) else None, None, "pending"
    # 同号才比; 异号记衰减失效 (decay < 0)
    if np.sign(ic_recent) != np.sign(ic_6m):
        return ic_recent, ic_6m, float(-1.0), "sign reversal (decay failure)"
    decay = float(ic_recent / ic_6m)
    return ic_recent, ic_6m, decay, "ok"


def validate_factor(name, factor_series, df, existing_factors=None):
    """返回结构化验证结果 dict."""
    fwd = _forward_return(df, horizon=5)
    ic = ic_series(factor_series, fwd)
    ric = rankic_series(factor_series, fwd)
    f = pd.Series(factor_series).astype(float)
    r = pd.Series(fwd).astype(float)
    window = 20
    ics = []
    for i in range(window, len(f)):
        sl = slice(i - window, i)
        a = f.iloc[sl]; b = r.iloc[sl]
        m = a.notna() & b.notna()
        if m.sum() >= 5:
            ics.append(float(np.corrcoef(a[m], b[m])[0, 1]))
    icir_v = icir(ics)
    t_v = t_value(ics)
    mono = monotonicity(factor_series, fwd)
    # P0-2: 真实 IC 衰减
    ic_recent, ic_6m, decay, decay_note = ic_decay_calc(factor_series, fwd)
    # P0-1: 真实换手率
    tc = turnover_cost_check(factor_series, df)
    turnover_value = tc.get("turnover_value")
    net = tc.get("net")
    # correlation with existing
    corr_ok = True
    if existing_factors:
        for ef, es in existing_factors.items():
            c = pd.Series(factor_series).astype(float).corr(pd.Series(es).astype(float))
            if abs(c) >= 0.7:
                corr_ok = False
                break
    # gates (None = pending 不计通过)
    gate1 = (ic is not None and not np.isnan(ic) and ic >= 0.03 and ric is not None and not np.isnan(ric) and ric >= 0.03)
    gate2 = (icir_v is not None and not np.isnan(icir_v) and icir_v > 0.5)
    gate3 = (t_v is not None and not np.isnan(t_v) and abs(t_v) >= 2.0)
    gate4 = True  # diagnostic
    gate5 = tc.get("turnover_ok")          # None = pending
    gate6 = (decay is not None and not np.isnan(decay) and decay >= 0.5) if decay is not None else None
    gate7 = corr_ok
    # B-4: 单票时序结果不作为 gate1 准入依据，passed 恒 None (pending)。
    # 准入结论只由 validate_factor_cross_sectional (截面编排) 产出。
    passed = None
    # N 样本量：IC 计算中有效 (factor, forward_return) 配对数
    _f = pd.Series(factor_series).astype(float)
    _r = pd.Series(fwd).astype(float)
    n_samples = int((_f.notna() & _r.notna()).sum())
    return {
        "factor": name,
        "evaluation_method": SINGLE_STOCK_TIMESERIES,
        "note": "单票时序，不作为准入依据",
        "passed": None,
        "ic": ic,
        "rankic": ric,
        "icir": icir_v,
        "t_value": t_v,
        "ic_win_rate": ic_win_rate(ics),
        "monotonicity": mono,
        "ic_decay": decay,
        "ic_recent": ic_recent,
        "ic_6m": ic_6m,
        "decay_note": decay_note,
        "turnover_value": turnover_value,
        "net": net,
        "corr_ok": corr_ok,
        "n_samples": n_samples,
        "gates": {
            "G1_IC_RankIC": bool(gate1),
            "G2_ICIR": bool(gate2),
            "G3_t": bool(gate3),
            "G4_monotonic_diag": bool(gate4),
            "G5_turnover": gate5 if gate5 is not None else "pending",
            "G6_IC_decay": gate6 if gate6 is not None else "pending",
            "G7_corr_neutral": bool(gate7),
        },
        "n_samples": n_samples,
    }


# ---------------- 截面 IC（阶段1） ----------------
MIN_CROSS_SECTION_N = 30


def cross_sectional_ic_one_period(factor, fwd_ret, min_n=MIN_CROSS_SECTION_N):
    """单期截面 IC / RankIC。

    factor, fwd_ret: 对齐后的序列（同一批标的）。返回 (result_dict_or_None, n)。
    n < min_n → result None（该期不计入），n 返回实际参与数。
    """
    f = pd.Series(factor).astype(float)
    r = pd.Series(fwd_ret).astype(float)
    mask = f.notna() & r.notna()
    n = int(mask.sum())
    if n < min_n:
        return None, n
    fv, rv = f[mask], r[mask]
    # 常数序列相关系数无定义，按该期不可计算处理（不计入统计）
    if fv.nunique() < 2 or rv.nunique() < 2:
        return None, n
    with np.errstate(invalid="ignore", divide="ignore"):
        ic = float(np.corrcoef(fv, rv)[0, 1])
        ric = float(stats.spearmanr(fv, rv).correlation)
    if np.isnan(ic) or np.isnan(ric):
        return None, n
    return {"ic": ic, "rankic": ric, "n": n}, n


def _cross_section_turnover(periods, ic_mean):
    """SL-DEV-023: 截面换手率门 G5（只输出，不改门槛数值）。

    公式（截面版 rank-change/N 近似，比单票路径更精确：同一批标的在相邻期的截面内排名变动）：
      turnover_p = mean_{i in common(p, p-1)} | rank_norm_p(i) - rank_norm_{p-1}(i) |
      turnover   = mean_p(turnover_p)
      cost_per_period = turnover * 2 * COST_BPS_PER_SIDE / 10000.0   # 双边千三
      net = ic_mean - cost_per_period
      turnover_ok = (net >= 0)
    样本不足（无有效跨期对照，或 ic_mean 不可得）→ turnover_ok=None + note，不默认 True。
    """
    deltas = []
    prev = None
    for (f, _r) in periods:
        s = pd.Series(f).astype(float)
        n = int(s.notna().sum())
        if n < MIN_CROSS_SECTION_N:
            continue
        rn = (s.rank() / n).dropna()
        if prev is not None:
            common = rn.index.intersection(prev.index)
            if len(common) >= MIN_CROSS_SECTION_N:
                deltas.append(float((rn.loc[common] - prev.loc[common]).abs().mean()))
        prev = rn
    ic_ok = (ic_mean is not None and not np.isnan(ic_mean))
    if not deltas or not ic_ok:
        return {"turnover_ok": None, "turnover_value": None, "net": None,
                "ic_mean": None if not ic_ok else float(ic_mean),
                "cost_per_period": None, "n_turnover_pairs": len(deltas),
                "note": "insufficient data for cross-sectional turnover (pending)"}
    turnover = float(np.mean(deltas))
    cost = turnover * 2 * COST_BPS_PER_SIDE / 10000.0
    net = float(ic_mean - cost)
    return {"turnover_ok": bool(net >= 0), "turnover_value": turnover, "net": net,
            "ic_mean": float(ic_mean), "cost_per_period": cost, "n_turnover_pairs": len(deltas),
            "formula": "net = ic_mean - turnover * 2 * 0.0003 (COST_BPS_PER_SIDE=3.0 -> 双边千三)",
            "approximation": "截面内 rank/N 相邻期变动近似换手；无真实成交/持仓，MVP 诊断口径",
            "note": "ok"}


def _cross_section_ic_decay(ics):
    """SL-DEV-023: 截面 IC 衰减门 G6（只输出，不改门槛数值）。

    ic_recent = 最近 RECENT_WINDOW(60) 个有效期截面 IC 均值；
    ic_6m     = 其前 EARLY_WINDOW(126) 个有效期截面 IC 均值；
    decay = ic_recent / ic_6m（同号才比，异号记 -1 = decay failure）；
    gate  = (decay >= 0.5)（沿用单票路径同值门槛，零改动）。
    任一段有效点不足 → (None,None,None,...,None,n)，不得当通过。

    口径张力（如实登记，须守门人裁定；本单不改任何窗口常量或阈值数值）：
      截面路径每期 = 一个（月度）再平衡截面，RECENT_WINDOW/EARLY_WINDOW 在此按「期」计，
      而非规范字面的「交易日」；60 期≈5 年、126 期≈10.5 年，与「近60日/6个月」存在口径张力。
    """
    arr = np.array(ics, dtype=float)
    arr = arr[~np.isnan(arr)]
    n = len(arr)
    if n < RECENT_WINDOW + EARLY_WINDOW:
        return None, None, None, "insufficient (pending)", None, n
    ic_recent = float(np.mean(arr[-RECENT_WINDOW:]))
    ic_6m = float(np.mean(arr[-RECENT_WINDOW - EARLY_WINDOW:-RECENT_WINDOW]))
    if ic_6m == 0 or np.isnan(ic_recent) or np.isnan(ic_6m):
        return ic_recent, ic_6m, None, "pending (zero/undefined denominator)", None, n
    if np.sign(ic_recent) != np.sign(ic_6m):
        return ic_recent, ic_6m, -1.0, "sign reversal (decay failure)", False, n
    decay = float(ic_recent / ic_6m)
    return ic_recent, ic_6m, decay, "ok", bool(decay >= 0.5), n


def validate_factor_cross_sectional(name, periods, existing_factors=None):
    """截面 IC 验证。

    periods: list of (factor_series, fwd_ret_series) 每期一个截面。
    返回结构化 dict，含 per-period N、有效期数、覆盖率、passed。
    全期 N<min_n → passed=None + note '样本不足·未验证'。
    """
    per_period = []
    ics = []
    rics = []
    ns = []
    for (f, r) in periods:
        res, n = cross_sectional_ic_one_period(f, r)
        ns.append(n)
        if res is None:
            per_period.append({"n": n, "ic": None, "rankic": None, "valid": False})
            continue
        per_period.append({"n": res["n"], "ic": res["ic"], "rankic": res["rankic"], "valid": True})
        ics.append(res["ic"])
        rics.append(res["rankic"])
    valid_periods = len(ics)
    total_periods = len(periods)
    coverage = (valid_periods / total_periods) if total_periods else 0.0

    ic_mean = float(np.nanmean(ics)) if ics else np.nan
    ric_mean = float(np.nanmean(rics)) if rics else np.nan
    icir_v = icir(ics) if ics else np.nan
    t_v = t_value(ics) if ics else np.nan
    win = ic_win_rate(ics) if ics else np.nan

    # G7 因子共线性：与已准入因子的截面值求相关（拉平各期），>=0.7 判不通过。
    # SL-DEV-023: 空池时 corr_ok=True 但显式标 pool_empty/pool_size，不得静默恒 True。
    corr_ok = True
    pool_empty = not bool(existing_factors)
    pool_size = len(existing_factors) if existing_factors else 0
    corr_pairs = []
    if not pool_empty:
        cur_flat = pd.concat([pd.Series(f).astype(float) for (f, _r) in periods], ignore_index=True)
        for ef, es in existing_factors.items():
            other = pd.Series(es).astype(float).reset_index(drop=True)
            n = min(len(cur_flat), len(other))
            if n < 3:
                corr_pairs.append({"factor": ef, "n": n, "corr": None, "note": "insufficient overlap"})
                continue
            try:
                c = float(cur_flat.iloc[:n].corr(other.iloc[:n]))
            except Exception:
                c = 0.0
            corr_pairs.append({"factor": ef, "n": n, "corr": c,
                               "breach": bool(not np.isnan(c) and abs(c) >= 0.7)})
            if not np.isnan(c) and abs(c) >= 0.7:
                corr_ok = False
                break

    # SL-DEV-023: G5 换手率 / G6 IC 衰减接线；单调性诊断（仅输出不卡准入）。
    _tc = _cross_section_turnover(periods, ic_mean)
    gate5 = _tc["turnover_ok"]                       # None = pending，不得当通过
    ic_recent, ic_6m, ic_decay, decay_note, gate6_decay, decay_n = _cross_section_ic_decay(ics)
    # 单调性：按因子值分 5 层输出各层前瞻收益与单调标志（诊断，不参与 passed）。
    _flat_f = pd.concat([pd.Series(f).astype(float) for (f, _r) in periods], ignore_index=True) \
        if periods else pd.Series(dtype=float)
    _flat_r = pd.concat([pd.Series(r).astype(float) for (_f, r) in periods], ignore_index=True) \
        if periods else pd.Series(dtype=float)
    mono_diag = monotonicity(_flat_f, _flat_r, n=5)

    gate1 = (not np.isnan(ic_mean) and ic_mean >= 0.03 and not np.isnan(ric_mean) and ric_mean >= 0.03)
    gate2 = (not np.isnan(icir_v) and icir_v > 0.5)
    gate3 = (not np.isnan(t_v) and abs(t_v) >= 2.0)
    gate_valid_periods = (len(ics) >= 2)              # 历史门：保留「有效期数≥2」，与 G6 IC 衰减区分命名
    gate7 = corr_ok

    # passed = all(G1,G2,G3,有效期数,G5,G6,G7)，任一门不可判(None) → passed=None。
    gates_all = [gate1, gate2, gate3, gate_valid_periods, gate5, gate6_decay, gate7]
    min_period_n = int(min(ns)) if ns else 0
    if valid_periods == 0:
        passed = None
        note = "样本不足·未验证"
    elif any(g is None for g in gates_all):
        passed = None
        note = "门不可判·未验证"
    else:
        passed = bool(all(g is True for g in gates_all))
        note = "ok" if passed else "not admitted"

    return {
        "factor": name,
        "evaluation_method": EVALUATION_METHOD,
        "ic": ic_mean,
        "rankic": ric_mean,
        "icir": icir_v,
        "t_value": t_v,
        "ic_win_rate": win,
        "n_samples": int(np.nansum(ns)) if ns else 0,
        "per_period_n": ns,
        "cross_section_periods": valid_periods,
        "min_period_n": min_period_n,
        "valid_periods": valid_periods,
        "total_periods": total_periods,
        "coverage": coverage,
        "passed": passed,
        "note": note,
        "corr_ok": corr_ok,
        # SL-DEV-023 新增字段（只输出到返回值；_persist 落库 null 语义保留、不回溯改历史结论）
        "turnover_value": _tc["turnover_value"],
        "net": _tc["net"],
        "turnover_ok": gate5,
        "turnover_note": _tc["note"],
        "turnover_pairs": _tc["n_turnover_pairs"],
        "turnover_formula": _tc.get("formula"),
        "turnover_approximation": _tc.get("approximation"),
        "ic_recent": ic_recent,
        "ic_6m": ic_6m,
        "ic_decay": ic_decay,
        "decay_note": decay_note,
        "decay_valid_n": decay_n,
        "monotonicity": mono_diag,
        "pool_empty": pool_empty,
        "pool_size": pool_size,
        "corr_pairs": corr_pairs,
        "gates": {
            "G1_IC_RankIC": bool(gate1) if valid_periods > 0 else "pending",
            "G2_ICIR": bool(gate2) if valid_periods > 0 else "pending",
            "G3_t": bool(gate3) if valid_periods > 0 else "pending",
            "G6_valid_periods": gate_valid_periods,   # 历史门，键名保留（≠ G6 IC 衰减）
            "G5_turnover": gate5 if gate5 is not None else "pending",
            "G6_IC_decay": gate6_decay if gate6_decay is not None else "pending",
            "G7_corr_neutral": bool(gate7),
        },
    }


# =============================================================================
# SL-1（SL-AR-042）检验管线口径：方向翻转 / 门槛重定 / 成本 / 截面时序
# 口径唯一源：虚拟团队/流转/裁定-SL-AR-042-检验管线口径裁定-架构.md
# 本段只新增函数，不改既有六门槛（validate_factor_cross_sectional）的门槛值。
# =============================================================================
import math

SL1_IC_MIN = 0.03          # G1：IC ≥ 0.03
SL1_RANKIC_MIN = 0.03      # G1：RankIC ≥ 0.03（双门、不取绝对值）
SL1_ICIR_ANN_MIN = 0.5     # G2：年化 ICIR ≥ 0.5
SL1_T_MIN = 2.0            # G3：|t| ≥ 2（重叠样本须 T_eff = T/H 折减）
SL1_DECAY_MIN = 0.5        # G6：IC 衰减 ≥ 0.5
SL1_ALPHA = 0.05           # 多重检验：α_Bonf = 0.05 / m
SL1_DECAY_WINDOWS = {      # 交易日口径（日频 H=5 用 daily）
    "daily": (60, 126),
    "weekly": (12, 26),
    "monthly": (12, 24),
}
SL1_PERIODS_PER_YEAR = {"daily": 50, "weekly": 52, "monthly": 12}  # daily H=5 → 250/5=50


def icir_annualized(icir_period, periods_per_year=PERIODS_PER_YEAR):
    """G2：ICIR_ann = ICIR_period × sqrt(P)。raw ICIR 仅列示，不作门。"""
    if icir_period is None or np.isnan(icir_period):
        return None
    return float(icir_period) * math.sqrt(float(periods_per_year))


def t_effective(t, horizon=5):
    """G3：重叠样本 T_eff = T/H 折减（t_eff = t / sqrt(H)）；horizon<=1 原值。"""
    if t is None or np.isnan(t):
        return None
    h = max(float(horizon), 1.0)
    return float(t) / math.sqrt(h)


def gate5_net_return(gross_ret, turnover, cost_bps):
    """G5：net_ret = gross_ret − turnover × C / 10000（货币净收益，禁用 IC 减费用）。"""
    return float(gross_ret) - float(turnover) * float(cost_bps) / 10000.0


def flip_allowed(ic, rankic, econ_justified=False):
    """SL-1 方向翻转三条件：IC 与 RankIC 同为负且同号、|RankIC|≥0.03、经济学可反向解释。"""
    if ic is None or rankic is None or np.isnan(ic) or np.isnan(rankic):
        return False
    return bool(ic < 0 and rankic < 0 and abs(rankic) >= SL1_RANKIC_MIN and econ_justified)


def apply_flip(series):
    """翻转 = 因子整体乘以 −1（同截面同一样本整体重算；禁逐期取绝对值）。"""
    return -pd.Series(series).astype(float)


def sl1_decay_window(freq="daily"):
    """按交易日口径返回 (recent, early) 窗口；未知频率显式报错。"""
    if freq not in SL1_DECAY_WINDOWS:
        raise ValueError(f"未知频率 {freq!r}，须为 {sorted(SL1_DECAY_WINDOWS)}")
    return SL1_DECAY_WINDOWS[freq]


def evaluate_sl1_gates(*, ic, rankic, icir_period, t_value, horizon=5,
                       periods_per_year=PERIODS_PER_YEAR, decay=None,
                       gross_ret=None, turnover=None, cost_bps=None):
    """按 SL-1 写死口径逐门判定，返回 {gate: {value, threshold, passed}}。

    None 一律 pending（不计通过）；不修改门槛值。
    """
    out = {}

    def _num(x):
        return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)

    ic_v, ric_v = _num(ic), _num(rankic)
    out["G1"] = {
        "value": {"IC": ic_v, "RankIC": ric_v},
        "threshold": f"IC>={SL1_IC_MIN} and RankIC>={SL1_RANKIC_MIN}",
        "passed": bool(ic_v is not None and ric_v is not None
                       and ic_v >= SL1_IC_MIN and ric_v >= SL1_RANKIC_MIN),
    }
    icir_ann = icir_annualized(icir_period, periods_per_year)
    out["G2"] = {
        "value": icir_ann,
        "threshold": f"ICIR_ann>={SL1_ICIR_ANN_MIN} (ICIR_period*sqrt(P), P={periods_per_year})",
        "passed": bool(icir_ann is not None and icir_ann >= SL1_ICIR_ANN_MIN),
    }
    t_eff = t_effective(t_value, horizon)
    out["G3"] = {
        "value": t_eff,
        "threshold": f"|t_eff|>={SL1_T_MIN} (T_eff=T/H, H={horizon})",
        "passed": bool(t_eff is not None and abs(t_eff) >= SL1_T_MIN),
    }
    if gross_ret is not None and turnover is not None and cost_bps is not None:
        net = gate5_net_return(gross_ret, turnover, cost_bps)
        out["G5"] = {
            "value": net,
            "threshold": "net_ret>=0 (gross_ret - turnover*C/10000)",
            "passed": bool(net >= 0),
        }
    else:
        out["G5"] = {"value": None, "threshold": "net_ret>=0", "passed": None}
    if decay is not None and _num(decay) is not None:
        d = _num(decay)
        out["G6"] = {
            "value": d,
            "threshold": f"decay>={SL1_DECAY_MIN}",
            "passed": bool(d >= SL1_DECAY_MIN),
        }
    else:
        out["G6"] = {"value": None, "threshold": f"decay>={SL1_DECAY_MIN}", "passed": None}
    return out


# =============================================================================
# A4 截面执行对齐（派单 §三-A A4）：t 收盘定稿 → t+1 开盘入 → t+1+H 开盘出
# 不可成交顺延 <=2 交易日、逾期弃单留痕；统计标签收益与可执行收益分列。
# 纯函数、不查库：日历与可交易性由调用方注入，便于锁定算例对拍。
# =============================================================================

def _idx_after(dates: list[str], d: str) -> int:
    """返回第一个 > d 的交易日下标；无则 len(dates)。"""
    for i, x in enumerate(dates):
        if x > d:
            return i
    return len(dates)


def align_entry_exit(
    signal_date: str,
    calendar: list[str],
    horizon: int = 5,
    *,
    buy_ok=None,
    sell_ok=None,
    max_defer: int = 2,
) -> dict:
    """A4 执行对齐：信号 t 收盘定稿，计划 t+1 开盘入、t+1+H 开盘出。

    Args:
        signal_date: 信号日（收盘定稿日 t）
        calendar: 升序交易日列表（含 t）
        horizon: 持有交易日数 H
        buy_ok / sell_ok: 可交易性谓词 date -> bool；None 视为可交易
        max_defer: 不可成交最大顺延交易日数（默认 2）

    Returns:
        {
          "signal_date", "horizon",
          "stat":   {"entry_date", "exit_date"},          # 统计标签窗口（不受可交易性影响）
          "exec":   {"entry_date", "exit_date"},          # 可执行窗口（顺延后实际成交日）
          "entry_defer_days", "exit_defer_days",
          "entry_deferred", "exit_deferred",              # 顺延标记（产物可见，不静默）
          "dropped", "drop_reason",                       # 逾期弃单留痕
          "exec_available": bool,
        }
    """
    dates = sorted(set(calendar))
    i = _idx_after(dates, signal_date)
    out = {
        "signal_date": signal_date,
        "horizon": int(horizon),
        "stat": {"entry_date": None, "exit_date": None},
        "exec": {"entry_date": None, "exit_date": None},
        "entry_defer_days": 0,
        "exit_defer_days": 0,
        "entry_deferred": False,
        "exit_deferred": False,
        "dropped": False,
        "drop_reason": None,
        "exec_available": False,
    }
    if i >= len(dates):
        out["dropped"] = True
        out["drop_reason"] = "无后续交易日（信号日之后日历耗尽）"
        return out
    entry_plan = dates[i]
    j = i + int(horizon)
    exit_plan = dates[j] if j < len(dates) else None
    out["stat"] = {"entry_date": entry_plan, "exit_date": exit_plan}
    if exit_plan is None:
        out["dropped"] = True
        out["drop_reason"] = f"计划出场日超出日历（t+{horizon} 不存在）"
        return out

    def _defer(start_idx: int, ok) -> tuple[str | None, int]:
        """从 start_idx 起最多顺延 max_defer 个交易日找可成交日。"""
        last = min(len(dates) - 1, start_idx + int(max_defer))
        for k in range(start_idx, last + 1):
            d = dates[k]
            if ok is None or ok(d):
                return d, k - start_idx
        return None, last - start_idx + 1

    entry_actual, entry_defer = _defer(i, buy_ok)
    out["entry_defer_days"] = entry_defer
    if entry_actual is None:
        out["dropped"] = True
        out["drop_reason"] = f"入场日顺延 {max_defer} 个交易日仍不可买入（逾期弃单）"
        return out
    out["entry_deferred"] = entry_defer > 0
    out["exec"]["entry_date"] = entry_actual

    # 出场计划 = 计划入场 + H 个交易日（不是实际入场 + H：口径写死在派单 A4）
    k = i + int(horizon)
    exit_actual, exit_defer = _defer(k, sell_ok)
    out["exit_defer_days"] = exit_defer
    out["exit_deferred"] = exit_defer > 0
    if exit_actual is None:
        out["dropped"] = True
        out["drop_reason"] = f"出场日顺延 {max_defer} 个交易日仍不可卖出（逾期弃单）"
        return out
    out["exec"]["exit_date"] = exit_actual
    out["exec_available"] = True
    return out


def compute_exec_returns(
    aligned: dict,
    *,
    open_price,
    close_price=None,
) -> dict:
    """A4 收益分列：**统计标签收益**与**可执行收益**（SL-1 §5.1 唯一口径）。

    - 统计标签（主）＝ `open(t+1) → open(t+1+H)`：信号日 t 只用「数据 ≤ t 收盘」，
      入场在 t+1 开盘，故 t 日收盘价不得进入标签（SL-QA-167 B3 修）。
      `stat` 锚点由 `align_entry_exit` 给出（entry=t+1，exit=t+1+H）。
    - 可执行（参考）＝ 顺延后的实际 `open(exec.entry) → open(exec.exit)`。

    open_price: (date) -> float | None；价格缺失按不可执行留痕，不伪造。
    close_price: 仅为旧调用方保留的兼容参数，**不参与**任何收益计算。
    """
    stat = aligned["stat"]
    ex = aligned["exec"]
    out = {
        "stat_label_return": None,
        "exec_return": None,
        "stat_label_dates": dict(stat),
        "exec_dates": dict(ex),
        "exec_available": bool(aligned.get("exec_available")),
        "stat_anchor": "open(t+1)→open(t+1+H)",
        "note": None,
    }
    try:
        o0, o1 = open_price(stat["entry_date"]), open_price(stat["exit_date"])
        if o0 and o1:
            out["stat_label_return"] = float(o1) / float(o0) - 1.0
        else:
            out["note"] = "统计标签窗口价格缺失，stat_label_return 留空（不伪造）"
    except (KeyError, TypeError):
        out["stat_label_return"] = None

    if aligned.get("exec_available"):
        try:
            o0, o1 = open_price(ex["entry_date"]), open_price(ex["exit_date"])
            if o0 and o1:
                out["exec_return"] = float(o1) / float(o0) - 1.0
            else:
                out["note"] = "可执行窗口价格缺失，exec_return 留空（不伪造）"
        except (KeyError, TypeError):
            out["note"] = "可执行窗口价格缺失，exec_return 留空（不伪造）"
    return out
