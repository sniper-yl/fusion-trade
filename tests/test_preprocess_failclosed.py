"""preprocess fail-closed 回归测试（SL-DEV-009 修正重发 §5.1 / §七.2）。

守卫目标：缺行业、行业无区分度、缺市值、秩亏、样本不足、截面退化，
**必须抛错或被旁路标记拦截**，绝不能静默输出正常因子值。

对照历史缺陷：原实现在 `industry is None` / 秩亏时 `return v`，只在 diag 里记一笔，
下游不读 diag 就看不出这期没做中性化（外部监督者轮次03 点名）。
"""
import re
import os

import numpy as np
import pandas as pd
import pytest

from src.factors.preprocess import (
    DEFAULT_CONFIG, JOINT_NEUTRALIZE_CONFIG, PreprocessDataMissing,
    PreprocessNotAdmissible, StandardizePipeline, assert_admission_basis,
    is_admission_basis, markers, preprocess,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "factors", "preprocess.py")


def _panel(n=200, seed=0):
    rng = np.random.RandomState(seed)
    idx = [f"sh.{i:06d}" for i in range(n)]
    f = pd.Series(rng.randn(n) * 2 + 1, index=idx)
    mv = pd.Series(rng.rand(n) * 1e10 + 1e8, index=idx)
    ind = pd.Series(rng.choice(list("ABCDE"), n), index=idx)
    return f, mv, ind


# ---------------------------------------------------------------- 行业缺失
def test_industry_none_raises():
    f, mv, _ = _panel(120, 1)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=None)
    assert ei.value.step == "industry_neutralize"
    assert "行业" in ei.value.reason


def test_industry_all_nan_raises():
    f, mv, ind = _panel(120, 2)
    ind = pd.Series([np.nan] * len(ind), index=ind.index)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=ind)
    assert "全为空" in ei.value.reason


def test_industry_single_category_raises():
    """只有一个行业：哑变量被 drop_first 后为空，中性化退化为去均值 → 必须拒绝。"""
    f, mv, ind = _panel(120, 3)
    ind = pd.Series(["A"] * len(ind), index=ind.index)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=ind)
    assert "无区分度" in ei.value.reason


# ---------------------------------------------------------------- 市值缺失
def test_mktcap_none_raises():
    f, _, ind = _panel(120, 4)
    step = {"steps": [{"name": "mktcap_neutralize"}], "fallback": {}}
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(step).run(f, mv=None, industry=ind)
    assert ei.value.step == "mktcap_neutralize"


def test_joint_missing_mv_raises_not_degrade():
    """联合中性化缺市值：原实现静默退化为"仅行业"（偷换口径），必须拒绝。"""
    f, _, ind = _panel(120, 5)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(JOINT_NEUTRALIZE_CONFIG).run(f, mv=None, industry=ind)
    assert "联合中性化需要市值" in ei.value.reason


# ---------------------------------------------------------------- 秩亏 / 样本
def test_rank_deficient_raises():
    """市值与行业完全共线（每个行业一个固定市值）→ 设计矩阵秩亏。"""
    n = 120
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(np.repeat(["A", "B", "C"], n // 3), index=idx)
    mv_map = {"A": 1e9, "B": 2e9, "C": 3e9}
    mv = pd.Series([mv_map[i] for i in ind], index=idx)
    f = pd.Series(np.random.RandomState(6).randn(n), index=idx)
    cfg = {"steps": [{"name": "industry_neutralize",
                      "params": {"joint_with_mktcap": True}}], "fallback": {}}
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(cfg).run(f, mv=mv, industry=ind)
    assert "秩亏" in ei.value.reason
    assert ei.value.detail["rank"] < ei.value.detail["n_cols"]


def test_insufficient_sample_raises():
    idx = [f"s{i}" for i in range(4)]
    f = pd.Series([1.0, 2.0, 3.0, 4.0], index=idx)
    mv = pd.Series([1e9, 2e9, np.nan, np.nan], index=idx)
    with pytest.raises(PreprocessDataMissing):
        StandardizePipeline({"steps": [{"name": "mktcap_neutralize"}]}).run(f, mv=mv)


def test_zscore_constant_raises():
    v = pd.Series([1.0] * 30, index=[f"s{i}" for i in range(30)])
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline({"steps": [{"name": "zscore"}]}).run(v)
    assert ei.value.step == "zscore"


# ---------------------------------------------------------------- 旁路标记
def test_happy_path_is_admission_basis():
    f, mv, ind = _panel(200, 7)
    out = StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=ind)
    m = markers(out)
    assert m["neutralized"] is True
    assert m["fallback_used"] is False
    assert m["is_admission_basis"] is True
    assert is_admission_basis(out) is True
    assert_admission_basis(out)          # 不抛


def test_unmarked_series_not_admission_basis():
    """不读标记就默认拿不到准入资格（fail-closed 缺省）。"""
    assert is_admission_basis(pd.Series([1.0, 2.0])) is False
    with pytest.raises(PreprocessNotAdmissible):
        assert_admission_basis(pd.Series([1.0, 2.0]))


def test_fallback_disabled_marks_not_admission():
    f, mv, ind = _panel(150, 8)
    cfg = {
        "steps": [{"name": "industry_neutralize"}, {"name": "zscore"}],
        "fallback": {"industry_neutralize": {"enabled": False, "reason": "no_industry_map"}},
    }
    out = StandardizePipeline(cfg).run(f, mv=mv, industry=ind)
    m = markers(out)
    assert m["fallback_used"] is True
    assert m["is_admission_basis"] is False
    assert "industry_neutralize" in m["degraded_steps"]
    with pytest.raises(PreprocessNotAdmissible):
        assert_admission_basis(out)


def test_fallback_enabled_allows_but_marks():
    """显式 fallback 允许缺数据时返回，但结果必须带标记、不得进准入。"""
    f, mv, _ = _panel(150, 9)
    cfg = {
        "steps": [{"name": "industry_neutralize"}, {"name": "zscore"}],
        "fallback": {"industry_neutralize": {"enabled": True, "reason": "legacy_period"}},
    }
    out = StandardizePipeline(cfg).run(f, mv=mv, industry=None)
    m = markers(out)
    assert m["fallback_used"] is True
    assert m["is_admission_basis"] is False
    assert "行业" in m["missing_context"]["industry_neutralize"]
    assert out.notna().all()             # 值保留，但被标记拦截
    with pytest.raises(PreprocessNotAdmissible):
        assert_admission_basis(out)


def test_no_output_when_raising():
    """抛错时不得返回任何值（防止调用方 fallback 到原值）。"""
    f, mv, _ = _panel(100, 10)
    with pytest.raises(PreprocessDataMissing):
        preprocess(f, mv=mv, industry=None)


def test_input_not_mutated():
    f, mv, ind = _panel(120, 11)
    orig = f.copy()
    StandardizePipeline(DEFAULT_CONFIG).run(f, mv=mv, industry=ind)
    assert f.equals(orig)
    assert len(f.attrs) == 0


# ---------------------------------------------------------------- 源码守卫
def test_no_silent_return_in_neutralize_paths():
    """源码级守卫：中性化路径不得再有"记一笔 diag 就返回原值"的静默降级。

    允许的唯一 `return v` 是 `step_mktcap_neutralize` 里"联合中性化已在上一步做过"的跳过
    （这不是降级，是口径设计），且必须紧跟在 joint 分支下。
    """
    src = open(SRC, encoding="utf-8").read()
    for legacy in ("neutral_skipped_reason", "neutral_skipped_periods",
                   "neutral_skipped_no_industry"):
        assert legacy not in src, f"仍残留旧的静默降级标记：{legacy}"

    for fn in ("def _ols_residual", "def step_industry_neutralize"):
        start = src.index(fn)
        end = src.index("\ndef ", start + 1)
        assert not re.search(r"^\s+return v\s*$", src[start:end], re.M), f"{fn} 仍在静默 return v"

    start = src.index("def step_mktcap_neutralize")
    body = src[start:src.index("\ndef ", start + 1)]
    for m in re.finditer(r"return v", body):
        before = body[max(0, m.start() - 260):m.start()]
        assert "joint_neutralize" in before, "step_mktcap_neutralize 出现非 joint 分支的 return v"
