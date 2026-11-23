"""四步标准化 Pipeline 单测（SL-DEV-009）。

关键守卫：JOINT 模式必须与 SL-DEV-007 的 preprocess 数值逐值一致（回放对拍的前提）。
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pytest

from src.factors.preprocess import (
    DEFAULT_CONFIG, JOINT_NEUTRALIZE_CONFIG, STEPS, PipelineConfigError,
    PreprocessDataMissing, PreprocessNotAdmissible, StandardizePipeline,
    assert_admission_basis, available_steps, is_admission_basis, preprocess,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _panel(n=200, seed=0, nan_ratio=0.05):
    rng = np.random.RandomState(seed)
    idx = [f"sh.{i:06d}" for i in range(n)]
    f = pd.Series(rng.randn(n) * 3 + 1, index=idx)
    mv = pd.Series(rng.rand(n) * 1e10, index=idx)
    ind = pd.Series(rng.randint(0, 6, n).astype(str), index=idx)
    k = int(n * nan_ratio)
    f.iloc[rng.choice(n, k, replace=False)] = np.nan
    mv.iloc[rng.choice(n, k, replace=False)] = np.nan
    ind.iloc[rng.choice(n, max(k // 2, 1), replace=False)] = np.nan
    return f, mv, ind


# ---------------- 配置 ----------------
def test_default_config_has_four_steps():
    p = StandardizePipeline()
    assert p.describe() == ["winsorize", "industry_neutralize", "mktcap_neutralize", "zscore"]
    assert set(available_steps()) == set(STEPS)


@pytest.mark.parametrize("cfg", [
    [], "notdict", {}, {"steps": []}, {"steps": [{"params": {}}]},
    {"steps": [{"name": "unknown_step"}]},
    {"steps": [{"name": "zscore", "params": []}]},
    {"steps": [{"name": "zscore"}], "fallback": []},
    {"steps": [{"name": "zscore"}], "fallback": {"ghost": {}}},
    {"steps": [{"name": "zscore"}], "fallback": {"zscore": 1}},
])
def test_config_rejects(cfg):
    with pytest.raises(PipelineConfigError):
        StandardizePipeline(cfg)


def test_config_roundtrip():
    p = StandardizePipeline(DEFAULT_CONFIG)
    cfg = p.to_dict()
    p2 = StandardizePipeline.from_dict(cfg)
    assert p2.describe() == p.describe()
    assert cfg == DEFAULT_CONFIG or cfg["steps"] == DEFAULT_CONFIG["steps"]


# ---------------- 各步骤行为 ----------------
def test_winsorize_clips_extremes():
    rng = np.random.RandomState(0)
    idx = [f"s{i}" for i in range(53)]
    base = rng.randn(50) * 1.0            # MAD > 0，可正常裁剪
    v = pd.Series(np.r_[base, 1000.0, -1000.0, 5.0], index=idx)
    p = StandardizePipeline({"steps": [{"name": "winsorize", "params": {"k": 5}}]})
    diag = {}
    out = p.run(v, diag=diag)
    assert out.max() < 1000 and out.min() > -1000
    assert diag["winsor_clipped"] >= 2
    assert "zscore" not in p.describe()


def test_winsorize_zero_mad_skips():
    """MAD=0：中位数±k×0 退化为中位数，按字面裁剪会把离散因子压成 0，故不裁剪。"""
    v = pd.Series([1.0] * 10, index=[f"s{i}" for i in range(10)])
    p = StandardizePipeline({"steps": [{"name": "winsorize"}]})
    diag = {}
    out = p.run(v, diag=diag)
    assert (out == 1.0).all() and diag["mad_zero_periods"] == 1
    assert out.attrs.get("degenerate_steps") == ["winsorize"]


def test_zscore_properties():
    f, _, _ = _panel(n=100, nan_ratio=0.0)
    p = StandardizePipeline({"steps": [{"name": "zscore"}]})
    out = p.run(f)
    assert abs(float(out.mean())) < 1e-12
    assert abs(float(out.std(ddof=0)) - 1.0) < 1e-12


def test_zscore_constant_series_raises():
    """截面标准差为 0 → 标准化无定义，必须拒绝，不得原样返回。"""
    v = pd.Series([2.0] * 20, index=[f"s{i}" for i in range(20)])
    p = StandardizePipeline({"steps": [{"name": "zscore"}]})
    with pytest.raises(PreprocessDataMissing) as ei:
        p.run(v, diag={})
    assert ei.value.step == "zscore"


def test_industry_neutralize_removes_group_means():
    rng = np.random.RandomState(3)
    n = 300
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(rng.choice(list("ABCDE"), n), index=idx)
    offset = ind.map({c: i * 5.0 for i, c in enumerate("ABCDE")}).astype(float)
    f = pd.Series(rng.randn(n) * 0.1, index=idx) + offset
    p = StandardizePipeline({"steps": [{"name": "industry_neutralize"}]})
    out = p.run(f, industry=ind)
    means = out.groupby(ind).mean().abs().max()
    assert means < 1e-10


def test_mktcap_neutralize_removes_mv_correlation():
    rng = np.random.RandomState(4)
    n = 300
    idx = [f"s{i}" for i in range(n)]
    mv = pd.Series(np.exp(rng.randn(n)), index=idx) * 1e9
    f = pd.Series(np.log(mv.to_numpy()) * 3 + rng.randn(n) * 0.01, index=idx)
    p = StandardizePipeline({"steps": [{"name": "mktcap_neutralize"}]})
    out = p.run(f, mv=mv)
    corr = np.corrcoef(out.to_numpy(), np.log(mv.to_numpy()))[0, 1]
    assert abs(corr) < 1e-8


def test_joint_vs_sequential_differ_but_both_valid():
    f, mv, ind = _panel(n=300, seed=5)
    joint = StandardizePipeline(JOINT_NEUTRALIZE_CONFIG).run(f, mv=mv, industry=ind)
    seq = StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=ind)
    assert not joint.equals(seq)          # 两种估计口径结果不同（不可混用）
    assert abs(float(joint.std(ddof=0)) - 1) < 1e-9
    assert abs(float(seq.std(ddof=0)) - 1) < 1e-9


def test_joint_skips_mktcap_step():
    f, mv, ind = _panel(n=120, seed=6)
    diag = {}
    StandardizePipeline(JOINT_NEUTRALIZE_CONFIG).run(f, mv=mv, industry=ind, diag=diag)
    assert diag.get("joint_neutralize") == 1
    assert diag.get("mktcap_skipped_joint_applied") == 1


def test_missing_context_raises():
    """缺行业 + 缺市值 → fail-closed，不得静默返回原值。"""
    f, _, _ = _panel(n=80, seed=7, nan_ratio=0.0)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(DEFAULT_CONFIG).run(f, mv=None, industry=None, diag={})
    assert ei.value.step == "industry_neutralize"


def test_fallback_disables_step():
    f, _, _ = _panel(n=80, seed=8, nan_ratio=0.0)
    cfg = {
        "steps": [{"name": "zscore"}],
        "fallback": {"zscore": {"enabled": False, "reason": "no_industry_map"}},
    }
    diag = {}
    out = StandardizePipeline(cfg).run(f, diag=diag)
    assert out.equals(f)
    assert diag["zscore_disabled"] == 1
    assert diag["fallback_reasons"]["zscore"] == "no_industry_map"


def test_nan_preserved():
    f, mv, ind = _panel(n=60, seed=9, nan_ratio=0.2)
    out = preprocess(f, mv=mv, industry=ind)
    assert out.isna().sum() == f.isna().sum()


def test_insufficient_sample_raises():
    """有效样本 2 < MIN_FIT_N=3 → 拒绝回归，不得留原值。"""
    idx = [f"s{i}" for i in range(4)]
    f = pd.Series([1.0, 2.0, 3.0, 4.0], index=idx)
    mv = pd.Series([1e9, 2e9, np.nan, np.nan], index=idx)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline({"steps": [{"name": "mktcap_neutralize"}]}).run(
            f, mv=mv, diag={})
    assert ei.value.step == "mktcap_neutralize"
    assert ei.value.detail.get("valid") == 2


def test_preprocess_helper_defaults_to_joint():
    f, mv, ind = _panel(n=150, seed=10)
    a = preprocess(f, mv=mv, industry=ind, joint_neutralize=True)
    b = StandardizePipeline(JOINT_NEUTRALIZE_CONFIG).run(f, mv=mv, industry=ind)
    assert a.equals(b)


def test_parity_with_sl_dev_007():
    """守卫：联合口径必须与 SL-DEV-007 的研究脚本逐值相等（回放对拍前提）。"""
    path = os.path.join(ROOT, "data", "sl-dev007", "prototype_sl007.py")
    if not os.path.exists(path):  # 历史产物缺失则跳过（不伪造通过）
        pytest.skip("SL-DEV-007 原型脚本不存在，无法对拍")
    spec = importlib.util.spec_from_file_location("p007_ref", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for seed in range(3):
        f, mv, ind = _panel(n=250, seed=100 + seed)
        ref = mod.preprocess(f.copy(), mv, ind, ind_neutral=True)
        new = preprocess(f.copy(), mv=mv, industry=ind, joint_neutralize=True)
        assert ref.equals(new), f"seed={seed} 与 007 口径不一致"
