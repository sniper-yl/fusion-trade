"""因子自动化测试框架（IC / IR / 换手 / 衰减 / 相关性 / 拥挤度 + 门槛自检）。

定位：**研发自检**工具，不是准入判决。所有结果都带 `is_admission_basis=False`，
真正的准入唯一依据仍是 `src/factors/cross_section.py::run_cross_sectional →
validation.validate_factor_cross_sectional`（阶段 1 口径，R5）。

指标口径（逐项写死，避免"每个脚本一套算法"）
------------------------------------------------
| 指标 | 定义 |
|---|---|
| IC / RankIC | **截面** Pearson / Spearman（每期一个值），复用 `validation.cross_sectional_ic_one_period`，n<min_n 的期不计入 |
| ICIR | mean(IC) / std(IC, ddof=1)，复用 `validation.icir` |
| t | 单样本 t 检验（H0: mean(IC)=0），复用 `validation.t_value`；附 p 值与可选 Bonferroni 校正 |
| 换手率 | 排序权重组合：w_i = (N - rank_i) / Σ(N - rank_j)；turnover_t = 0.5·Σ|w_t − w_{t−1}|；跨期取均值（0~1，越大越费成本） |
| IC 衰减 | 对 horizon ∈ {1,5,10,20} 分别算 IC 均值，输出衰减曲线与 20/1 比值（**监控项，不作门槛**） |
| 相关性 | 与已注册因子在同期的截面 Spearman 均值；>0.7 记冗余 |
| 拥挤度 | **自建口径**（业界无统一标准）：近期 |IC| 分位、离散度分位、换手分位 三项均值 ∈[0,1]，**仅监控** |

门槛（本项目阶段 1 checklist）：|IC|≥0.03、|ICIR|≥0.5、|t|≥2、换手≤0.3、最大相关≤0.7。
任一指标不可得 → 该项记 None，整体判 `insufficient`，**不冒充通过**。
无对比基准（未传入 `existing`）时最大相关维度记 `None`＝**不适用**，不计入判定；
`checks` 中出现 `None` 一律表示"本项未参与判定"，不是"通过"。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .validation import (
    cross_sectional_ic_one_period,
    icir as _icir,
    t_value as _t_value,
    ic_win_rate as _ic_win_rate,
    MIN_CROSS_SECTION_N,
)

IS_ADMISSION_BASIS = False  # 研发自检，不得作为准入依据


class Thresholds:
    """阶段 1 checklist 门槛（集中一处，便于审计；改动须走预注册）。"""

    __slots__ = ("abs_ic", "abs_icir", "abs_t", "turnover_max", "corr_max")

    def __init__(self, abs_ic=0.03, abs_icir=0.5, abs_t=2.0,
                 turnover_max=0.3, corr_max=0.7):
        self.abs_ic = abs_ic
        self.abs_icir = abs_icir
        self.abs_t = abs_t
        self.turnover_max = turnover_max
        self.corr_max = corr_max

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    def __repr__(self):
        return f"Thresholds({self.to_dict()})"


DEFAULT_THRESHOLDS = Thresholds()


# ---------------------------------------------------------------------------
# 基础指标
# ---------------------------------------------------------------------------
def cross_sectional_ic(periods, *, min_n=MIN_CROSS_SECTION_N):
    """对每期截面算 IC/RankIC，返回汇总 dict（含逐期明细）。"""
    ics, rics, ns, per_period = [], [], [], []
    for f, r in periods:
        res, n = cross_sectional_ic_one_period(f, r, min_n=min_n)
        ns.append(int(n))
        if res is None:
            per_period.append({"n": int(n), "ic": None, "rankic": None, "valid": False})
            continue
        ics.append(res["ic"])
        rics.append(res["rankic"])
        per_period.append({"n": int(n), "ic": res["ic"], "rankic": res["rankic"], "valid": True})
    n_periods = len(periods)
    return {
        "ic": float(np.nanmean(ics)) if ics else float("nan"),
        "rankic": float(np.nanmean(rics)) if rics else float("nan"),
        "icir": _icir(ics) if ics else float("nan"),
        "t_value": _t_value(ics) if ics else float("nan"),
        "ic_win_rate": _ic_win_rate(ics) if ics else float("nan"),
        "valid_periods": len(ics),
        "total_periods": n_periods,
        "coverage": (len(ics) / n_periods) if n_periods else 0.0,
        "min_period_n": int(min(ns)) if ns else 0,
        "n_samples": int(sum(ns)),
        "ic_series": ics,
        "per_period": per_period,
        "min_n": min_n,
    }


def p_value(ic_series):
    arr = np.asarray([x for x in ic_series if np.isfinite(x)], dtype=float)
    if len(arr) < 2:
        return float("nan")
    return float(stats.ttest_1samp(arr, 0).pvalue)


def bonferroni(p, n_comparisons, alpha=0.05):
    """返回 (校正后 α, 是否显著)。n_comparisons 必须事前锁定，不得事后挑。"""
    if n_comparisons is None or n_comparisons <= 0:
        raise ValueError("n_comparisons 必须为正整数（比较次数须事前锁定）")
    adj = alpha / n_comparisons
    return adj, bool(np.isfinite(p) and p < adj)


def _rank_weights(values):
    """排序权重：w_i = (N - rank_i) / Σ(N - rank_j)，排名 0 权重最大。"""
    v = pd.Series(values, dtype=float)
    keep = v.notna()
    w = pd.Series(0.0, index=v.index)
    n = int(keep.sum())
    if n == 0:
        return w, 0
    r = v[keep].rank(method="average") - 1.0          # 0..n-1
    raw = (n - r)
    return (raw / raw.sum()).reindex(v.index).fillna(0.0), n


def turnover(periods, *, min_common=10):
    """跨期排序权重换手率（0~1）。期数不足返回 nan。"""
    prev, vals = None, []
    for f, _ in periods:
        cur, n = _rank_weights(f)
        if n < min_common:
            prev = None
            continue
        if prev is not None:
            common = prev.index.intersection(cur.index)
            if len(common) >= min_common:
                vals.append(float(0.5 * (cur[common] - prev[common]).abs().sum()))
        prev = cur
    return float(np.mean(vals)) if vals else float("nan")


def ic_decay(periods_by_horizon, *, min_n=MIN_CROSS_SECTION_N):
    """IC 衰减曲线。periods_by_horizon: {horizon_days: periods}。"""
    curve = {}
    for h, periods in sorted(periods_by_horizon.items()):
        m = cross_sectional_ic(periods, min_n=min_n)
        curve[int(h)] = {"ic": m["ic"], "valid_periods": m["valid_periods"]}
    base = curve.get(1, {}).get("ic") if 1 in curve else None
    tail_key = max(curve) if curve else None
    tail = curve.get(tail_key, {}).get("ic") if tail_key else None
    ratio = (float(tail / base) if (base not in (None, 0) and np.isfinite(base)
                                    and np.isfinite(tail)) else float("nan"))
    return {"curve": curve, "base_horizon": 1 if 1 in curve else None,
            "tail_horizon": tail_key, "tail_over_base": ratio,
            "note": "监控项，不作门槛"}


def cross_corr(periods_a, periods_b, *, min_n=MIN_CROSS_SECTION_N):
    """两个因子在各期截面上的 Spearman 相关均值（按期间下标对齐，取共同标的）。"""
    vals = []
    for (fa, _), (fb, _) in zip(periods_a, periods_b):
        a = pd.Series(fa, dtype=float)
        b = pd.Series(fb, dtype=float)
        common = a.dropna().index.intersection(b.dropna().index)
        if len(common) < min_n:
            continue
        x, y = a[common], b[common]
        if x.nunique() < 2 or y.nunique() < 2:
            continue
        c = stats.spearmanr(x, y).correlation
        if np.isfinite(c):
            vals.append(float(c))
    return float(np.mean(vals)) if vals else float("nan"), len(vals)


def correlation_with(periods, existing, *, min_n=MIN_CROSS_SECTION_N):
    """与已注册因子集合的相关性。existing: {name: periods}。返回 ({name: corr}, max|corr|, 冗余名单)。"""
    out = {}
    for name, other in (existing or {}).items():
        c, n = cross_corr(periods, other, min_n=min_n)
        out[name] = {"corr": c, "periods": n}
    finite = {k: v["corr"] for k, v in out.items() if np.isfinite(v["corr"])}
    max_abs = max((abs(v) for v in finite.values()), default=float("nan"))
    redundant = sorted([k for k, v in finite.items() if abs(v) > 0.7])
    return out, float(max_abs), redundant


def crowding(ic_series, periods, turnover_value, *, recent=12, window=36):
    """拥挤度（自建口径，仅监控，不作门槛）。

    三项等权：
      c1 近期 |IC| 在历史 |IC| 分布中的分位（越高＝近期异常有效，拥挤风险上升）
      c2 近期因子截面离散度的分位取反（越低离散＝持仓趋同）
      c3 近期换手分位（越高＝资金进出加剧）
    """
    arr = np.asarray([x for x in ic_series if np.isfinite(x)], dtype=float)
    if len(arr) < recent + 5:
        return {"score": float("nan"), "components": {}, "note": "样本不足，未计算"}
    abs_ic = np.abs(arr)
    roll = np.convolve(abs_ic, np.ones(recent) / recent, mode="valid")
    c1 = float((roll <= roll[-1]).mean()) if len(roll) else float("nan")

    disp = []
    for f, _ in periods:
        s = pd.Series(f, dtype=float).dropna()
        if len(s) >= 10:
            disp.append(float(s.std(ddof=0)))
    if len(disp) >= recent + 5:
        d = np.asarray(disp, dtype=float)
        recent_disp = float(np.mean(d[-recent:]))
        c2 = 1.0 - float((d <= recent_disp).mean())
    else:
        c2 = float("nan")

    tv = turnover_value
    c3 = float("nan")
    if np.isfinite(tv):
        per = []
        prev = None
        for f, _ in periods:
            cur, n = _rank_weights(f)
            if prev is not None and n >= 10:
                common = prev.index.intersection(cur.index)
                if len(common) >= 10:
                    per.append(float(0.5 * (cur[common] - prev[common]).abs().sum()))
            prev = cur
        if len(per) >= 10:
            p = np.asarray(per)
            c3 = float((p <= np.mean(p[-recent:])).mean())

    comps = {k: v for k, v in (("recent_abs_ic_pct", c1), ("dispersion_pct", c2),
                               ("turnover_pct", c3)) if np.isfinite(v)}
    score = float(np.mean(list(comps.values()))) if comps else float("nan")
    return {"score": score, "components": comps,
            "flag_high": bool(np.isfinite(score) and score > 0.8),
            "note": "自建口径（业界无统一标准），仅监控、不作门槛"}


# ---------------------------------------------------------------------------
# 门槛自检 + 一键跑
# ---------------------------------------------------------------------------
def _num(x):
    return float(x) if x is not None and np.isfinite(x) else None


def evaluate(name, periods, *, existing=None, horizons=None, thresholds=None,
             n_comparisons=None):
    """单因子自检：算全套指标 + 逐项对照门槛。返回结构化 dict。"""
    th = thresholds or DEFAULT_THRESHOLDS
    m = cross_sectional_ic(periods)
    tv = turnover(periods)
    p = p_value(m["ic_series"])
    corr_detail, max_corr, redundant = correlation_with(periods, existing)
    crowd = crowding(m["ic_series"], periods, tv)

    # 相关性维度：无对比基准时**不适用**（记 None），既不算通过也不算不通过；
    # 早期版本直接判 False，导致任何单因子自检恒为 fail（假 FAIL，2026-11-13 修正）。
    corr_applicable = bool(existing)
    checks = {
        "abs_ic_ge": (_num(abs(m["ic"])) is not None and abs(m["ic"]) >= th.abs_ic),
        "abs_icir_ge": (_num(abs(m["icir"])) is not None and abs(m["icir"]) >= th.abs_icir),
        "abs_t_ge": (_num(abs(m["t_value"])) is not None and abs(m["t_value"]) >= th.abs_t),
        "turnover_le": (_num(tv) is not None and tv <= th.turnover_max),
        "corr_le": ((_num(max_corr) is not None and max_corr <= th.corr_max)
                    if corr_applicable else None),
    }
    insuff = [m["valid_periods"] < 3, not np.isfinite(tv)]
    if corr_applicable:
        insuff.append(not np.isfinite(max_corr))


    calc = {
        "ic": _num(m["ic"]),
        "rankic": _num(m["rankic"]),
        "icir": _num(m["icir"]),
        "t_value": _num(m["t_value"]),
        "ic_win_rate": _num(m["ic_win_rate"]),
        "turnover": _num(tv),
        "max_corr": _num(max_corr),
        "corr_applicable": corr_applicable,
        "redundant_with": redundant,
        "corr_detail": corr_detail,
        "crowding": crowd,
        "valid_periods": m["valid_periods"],
        "total_periods": m["total_periods"],
        "coverage": _num(m["coverage"]),
        "min_period_n": m["min_period_n"],
        "n_samples": m["n_samples"],
        "p_value": _num(p),
    }
    if horizons:
        calc["ic_decay"] = ic_decay(horizons)

    if n_comparisons:
        adj, sig = bonferroni(p, n_comparisons)
        calc["bonferroni"] = {"n_comparisons": n_comparisons,
                              "alpha_family": 0.05, "alpha_adjusted": adj,
                              "significant": sig}

    # checks 里 None＝不适用（无对比基准），不计入判定、也不冒充通过
    applicable = [v for v in checks.values() if v is not None]
    status = "insufficient" if any(insuff) else ("pass" if all(applicable) else "fail")
    return {
        "name": name,
        "metrics": calc,
        "thresholds": th.to_dict(),
        "checks": checks,
        "status": status,
        "is_admission_basis": IS_ADMISSION_BASIS,
        "note": "研发自检，不构成准入结论；准入唯一依据为 cross_sectional 验证口径",
    }


def run_suite(factors, *, existing=None, horizons_by_factor=None,
              thresholds=None, n_comparisons=None):
    """一键跑多因子自检。factors: {name: periods}。

    相关性用「其余已注册因子」做基准：传入的 factors 之间互相比较 + existing 合并。
    """
    results = {}
    names = list(factors)
    for name in names:
        others = {k: v for k, v in factors.items() if k != name}
        others.update(existing or {})
        h = (horizons_by_factor or {}).get(name)
        results[name] = evaluate(name, factors[name], existing=others,
                                 horizons=h, thresholds=thresholds,
                                 n_comparisons=n_comparisons)
    summary = {
        "n_factors": len(results),
        "passed": sorted([k for k, v in results.items() if v["status"] == "pass"]),
        "failed": sorted([k for k, v in results.items() if v["status"] == "fail"]),
        "insufficient": sorted([k for k, v in results.items() if v["status"] == "insufficient"]),
        "is_admission_basis": IS_ADMISSION_BASIS,
    }
    return {"summary": summary, "results": results}


# =============================================================================
# SL-1（SL-AR-042 §四）多重检验校正入口
# m 唯一来源 = data/trials_ledger.json 的 r6_ledger.trial_cells（现行 170）；
# m = m_cum + m_batch；α_Bonf = 0.05 / m；缺账本 / 未预注册 / 超格数一律 fail-closed。
# =============================================================================
import json as _json

SL1_ALPHA = 0.05
DEFAULT_TRIALS_LEDGER = "data/trials_ledger.json"


class CorrectionInputError(ValueError):
    """SL-1 校正入口 fail-closed：缺账本 / 未预注册 / 超预注册冻结格数。"""


def resolve_m_cum(ledger_path=None):
    """读 r6_ledger.trial_cells 作为 m_cum；缺账本或字段缺失 → raise（fail-closed）。"""
    path = ledger_path or DEFAULT_TRIALS_LEDGER
    try:
        with open(path, encoding="utf-8") as fh:
            ledger = _json.load(fh)
    except (OSError, ValueError) as exc:
        raise CorrectionInputError(f"试验次数台账不可读（{path}）：{exc}") from exc
    r6 = ledger.get("r6_ledger") if isinstance(ledger, dict) else None
    if not isinstance(r6, dict) or r6.get("trial_cells") is None:
        raise CorrectionInputError(
            f"试验次数台账缺 r6_ledger.trial_cells（{path}），不得自造 m_cum。")
    try:
        m_cum = int(r6["trial_cells"])
    except (TypeError, ValueError) as exc:
        raise CorrectionInputError(f"r6_ledger.trial_cells 非整数：{r6['trial_cells']!r}") from exc
    if m_cum < 1:
        raise CorrectionInputError(f"r6_ledger.trial_cells={m_cum} < 1，非法。")
    return m_cum


def resolve_m(m_batch, *, ledger_path=None, frozen_m_batch=None):
    """SL-1 m 解析：m = m_cum + m_batch，α_Bonf = 0.05 / m。

    m_batch 必须来自预注册（frozen_m_batch 给出冻结格数）：
      - m_batch is None → 未预注册 → raise（fail-closed，拒绝起跑）
      - m_batch > frozen_m_batch → 超预注册冻结格数 → raise
    """
    if m_batch is None:
        raise CorrectionInputError("m_batch 未预注册（预注册冻结格数缺失）→ 拒绝起跑。")
    if frozen_m_batch is None:
        raise CorrectionInputError("未提供预注册冻结格数 frozen_m_batch → 拒绝起跑。")
    try:
        mb = int(m_batch)
        fb = int(frozen_m_batch)
    except (TypeError, ValueError) as exc:
        raise CorrectionInputError("m_batch / frozen_m_batch 须为整数。") from exc
    if mb < 1:
        raise CorrectionInputError(f"m_batch={mb} < 1，非法。")
    if mb > fb:
        raise CorrectionInputError(
            f"m_batch={mb} 超过预注册冻结格数 {fb} → 拒绝起跑（R3）。")
    m_cum = resolve_m_cum(ledger_path)
    m = m_cum + mb
    return {
        "m_cum": m_cum,
        "m_batch": mb,
        "frozen_m_batch": fb,
        "m": m,
        "alpha": SL1_ALPHA,
        "alpha_bonf": SL1_ALPHA / m,
    }


def bonferroni_sl1(p, m):
    """Bonferroni 主判：p ≤ α_Bonf = 0.05 / m。"""
    if m is None or m < 1:
        raise CorrectionInputError("m 非法，无法做 Bonferroni 校正。")
    return bool(p <= SL1_ALPHA / m)


def holm(pvals, alpha=SL1_ALPHA):
    """Holm 诊断（非主判）：返回逐步拒绝标记列表。"""
    idx = sorted(range(len(pvals)), key=lambda i: pvals[i])
    rejected = [False] * len(pvals)
    m = len(pvals)
    for rank, i in enumerate(idx):
        if pvals[i] <= alpha / (m - rank):
            rejected[i] = True
        else:
            break
    return rejected


def bh(pvals, alpha=SL1_ALPHA):
    """Benjamini-Hochberg 诊断（非主判）：返回拒绝标记列表。"""
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i], reverse=True)
    rejected = [False] * m
    kmax = 0
    for k in range(m, 0, -1):
        i = idx[m - k]
        if pvals[i] <= k / m * alpha:
            kmax = k
            break
    for k in range(1, kmax + 1):
        rejected[idx[m - k]] = True
    return rejected
