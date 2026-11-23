"""因子自检框架单测（SL-DEV-009）。"""
import numpy as np
import pandas as pd
import pytest

from src.factors.testing import (
    DEFAULT_THRESHOLDS, IS_ADMISSION_BASIS, Thresholds, bonferroni, cross_corr,
    cross_sectional_ic, crowding, evaluate, ic_decay, p_value, run_suite, turnover,
)


def _periods(n_periods=40, n_stocks=120, ic_strength=0.5, seed=0, horizon_shift=0):
    """构造面板：因子与前瞻收益的真实相关随 ic_strength 变化。

    两条夹具口径（缺陷 2026-11-13 修正，见交付件 SL-DEV-009 §缺陷登记）：
      1. **index 不含期号**——真实面板是同一票池逐期观测；若每期换一批代码，
         跨期交集为空，换手率物理上无法计算（只能 nan），夹具会伪造出「换手不可得」。
      2. **因子具跨期持续性**——每期独立抽样会让相邻期秩相关≈0，换手结构性≈1/3，
         与真实因子（月度调仓换手通常 0.1~0.3）不符，会让所有因子在门槛上假 FAIL。
    """
    rng = np.random.RandomState(seed)
    idx = [f"sh.{i:03d}" for i in range(n_stocks)]
    base = rng.randn(n_stocks)                       # 票的稳定暴露，提供跨期秩相关
    periods = []
    for t in range(n_periods):
        f = base + 0.25 * rng.randn(n_stocks)        # 连续两期 Spearman ≈ 0.93
        r = ic_strength * f + rng.randn(n_stocks) * 1.0
        if horizon_shift:
            r = np.roll(r, horizon_shift)
        periods.append((pd.Series(f, index=idx), pd.Series(r, index=idx)))
    return periods


def _horizons(n_periods=20):
    return {h: _periods(n_periods=n_periods, seed=h) for h in (1, 5, 10, 20)}


# ---------------- IC ----------------
def test_ic_positive_when_factor_predictive():
    m = cross_sectional_ic(_periods(ic_strength=0.8))
    assert m["ic"] > 0.2 and m["rankic"] > 0.2
    assert m["valid_periods"] == m["total_periods"] == 40
    assert m["coverage"] == 1.0


def test_ic_none_when_sample_too_small():
    periods = _periods(n_periods=5, n_stocks=10)
    m = cross_sectional_ic(periods, min_n=30)
    assert m["valid_periods"] == 0
    assert np.isnan(m["ic"])


def test_ic_skips_constant_series():
    idx = [f"s{i}" for i in range(50)]
    periods = [(pd.Series([1.0] * 50, index=idx), pd.Series(np.arange(50.0), index=idx))]
    m = cross_sectional_ic(periods, min_n=30)
    assert m["valid_periods"] == 0


def test_p_value_and_bonferroni():
    m = cross_sectional_ic(_periods(ic_strength=1.0))
    p = p_value(m["ic_series"])
    assert 0 <= p <= 1
    adj, sig = bonferroni(p, 16)
    assert abs(adj - 0.05 / 16) < 1e-12
    assert sig is True
    with pytest.raises(ValueError):
        bonferroni(p, 0)


# ---------------- 换手 ----------------
def test_turnover_zero_for_identical_periods():
    p = _periods(n_periods=1, n_stocks=80)
    identical = [p[0]] * 5                      # 同一期原样重复＝持仓完全不动
    assert turnover(identical) == pytest.approx(0.0, abs=1e-12)


def test_turnover_nan_when_universe_disjoint():
    """相邻期标的完全不重叠时必须返回 nan，不得静默当成换手 0。"""
    a = _periods(n_periods=1, n_stocks=60)
    idx_b = [f"sz.{i:03d}" for i in range(60)]
    b = [(pd.Series(np.arange(60.0), index=idx_b),
          pd.Series(np.arange(60.0), index=idx_b))]
    assert np.isnan(turnover(a + b))


def test_turnover_high_for_reversed_ranks():
    """满秩反转的换手理论上限＝n/(2(n+1))（n→∞ 才逼近 0.5，永远取不到）。"""
    rng = np.random.RandomState(0)
    idx = [f"s{i}" for i in range(100)]
    a = pd.Series(rng.randn(100), index=idx)
    b = pd.Series(-a.to_numpy(), index=idx)
    val = turnover([(a, a), (b, b)])
    assert val == pytest.approx(100 / (2 * 101), abs=1e-12)


def test_turnover_nan_when_single_period():
    p = _periods(n_periods=1)
    assert np.isnan(turnover(p))


# ---------------- 衰减 ----------------
def test_ic_decay_curve_structure():
    d = ic_decay(_horizons())
    assert set(d["curve"]) == {1, 5, 10, 20}
    assert d["base_horizon"] == 1 and d["tail_horizon"] == 20
    assert "监控项" in d["note"]


# ---------------- 相关性 ----------------
def test_cross_corr_identical_is_one():
    p = _periods(n_periods=10)
    assert cross_corr(p, p)[0] == pytest.approx(1.0, abs=1e-9)


def test_cross_corr_opposite_is_minus_one():
    p = _periods(n_periods=10)
    neg = [(f, r) for f, r in p]
    flipped = [(f * -1, r) for f, r in neg]
    assert cross_corr(p, flipped)[0] == pytest.approx(-1.0, abs=1e-9)


# ---------------- 拥挤度 ----------------
def test_crowding_range_and_note():
    p = _periods(n_periods=60)
    m = cross_sectional_ic(p)
    c = crowding(m["ic_series"], p, turnover(p))
    assert 0.0 <= c["score"] <= 1.0
    assert "自建口径" in c["note"]


def test_crowding_insufficient():
    p = _periods(n_periods=5)
    m = cross_sectional_ic(p)
    c = crowding(m["ic_series"], p, turnover(p))
    assert np.isnan(c["score"])


# ---------------- evaluate / suite ----------------
def test_evaluate_passes_strong_factor():
    r = evaluate("strong", _periods(n_periods=60, n_stocks=200, ic_strength=1.2))
    assert r["status"] == "pass"
    assert r["is_admission_basis"] is False
    assert "不构成准入结论" in r["note"]


def test_evaluate_fails_weak_factor():
    r = evaluate("weak", _periods(n_periods=60, ic_strength=0.0, seed=1))
    assert r["status"] == "fail"
    assert r["checks"]["abs_ic_ge"] is False


def test_corr_check_not_applicable_without_baseline():
    """无对比基准时相关性维度记 None（不适用），不得据此判 FAIL。"""
    r = evaluate("solo", _periods(n_periods=30, n_stocks=200, ic_strength=1.5))
    assert r["checks"]["corr_le"] is None
    assert r["metrics"]["corr_applicable"] is False
    assert r["status"] != "fail"


def test_evaluate_insufficient_when_too_few_periods():
    r = evaluate("tiny", _periods(n_periods=2, n_stocks=100))
    assert r["status"] == "insufficient"


def test_evaluate_redundancy_flags():
    p = _periods(n_periods=20)
    r = evaluate("dup", p, existing={"same": p})
    assert r["metrics"]["max_corr"] == pytest.approx(1.0, abs=1e-9)
    assert "same" in r["metrics"]["redundant_with"]
    assert r["checks"]["corr_le"] is False


def test_evaluate_with_horizons_and_bonferroni():
    r = evaluate("h", _periods(n_periods=30), horizons=_horizons(10), n_comparisons=4)
    assert "ic_decay" in r["metrics"]
    assert r["metrics"]["bonferroni"]["alpha_adjusted"] == pytest.approx(0.0125)


def test_custom_thresholds():
    th = Thresholds(abs_ic=99.0)
    r = evaluate("x", _periods(n_periods=20), thresholds=th)
    assert r["status"] == "fail"
    assert r["thresholds"]["abs_ic"] == 99.0


def test_run_suite_summary():
    factors = {
        "strong": _periods(n_periods=40, n_stocks=200, ic_strength=1.5),
        "weak": _periods(n_periods=40, n_stocks=200, ic_strength=0.0, seed=3),
    }
    out = run_suite(factors)
    assert out["summary"]["n_factors"] == 2
    assert "strong" in out["summary"]["passed"]
    assert "weak" in out["summary"]["failed"]
    assert out["summary"]["is_admission_basis"] is False


def test_is_admission_basis_constant():
    assert IS_ADMISSION_BASIS is False
    assert DEFAULT_THRESHOLDS.abs_icir == 0.5
