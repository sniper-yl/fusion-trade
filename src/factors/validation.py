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
