"""D1 数值健壮性修复单测（SL-DEV-012）。

守卫目标：`_ols_residual` 判秩前丢弃零方差列（截距除外）后——
  1. "某行业仅 1 只票且被 ok 剔除"的秩亏场景 → 修复后不再抛错、正常出残差；
  2. 无零方差列的正常输入 → 残差与旧逻辑（秩亏即抛、lstsq 于全列）逐值一致；
  3. 截距列永不被丢；
  4. 其他 fail-closed 分支（无行业/无市值/样本不足/行业无区分度）全部保留。
口径零改动：MAD→行业中性→市值中性→Z-score 四步与顺序不动。
"""
import numpy as np
import pandas as pd
import pytest

from src.factors.preprocess import (
    DEFAULT_CONFIG, JOINT_NEUTRALIZE_CONFIG, PreprocessDataMissing,
    StandardizePipeline, _ols_residual,
)


def _zero_var_rankdef_panel():
    """构造"某行业仅 1 只票且该票被 ok 剔除"→ 哑变量整列变 0 的截面。

    行业 E 只有 1 只票，且该票因子值为 NaN（被 ok 掩码剔除）→ 其哑变量列在
    ok 子集上全 0（零方差）。旧逻辑在未剔零方差列的矩阵上算秩会误判秩亏抛错。
    """
    idx = [f"s{i}" for i in range(12)]
    # 行业 A/B/C/D 各 2 只 + 行业 E 仅 1 只（s11），再补 1 只 A（共 12）
    ind_list = ["A", "A", "B", "B", "C", "C", "D", "D", "A", "B", "C", "E"]
    ind = pd.Series(ind_list, index=idx)
    rng = np.random.RandomState(0)
    f = pd.Series(rng.randn(12) * 2 + 1, index=idx)
    f.iloc[11] = np.nan          # 行业 E 唯一票因子缺失 → ok 剔除 → E 哑变量列全 0
    return f, ind


# ------------------------------------------------ 1. 零方差列场景不再秩亏
def test_zero_var_dummy_col_no_longer_rank_deficient():
    """行业 E 单票被 ok 剔除 → 修复后不再抛"秩亏"，正常返回残差。"""
    f, ind = _zero_var_rankdef_panel()
    diag = {}
    # 直接对中性化步骤调用（industry_neutralize，仅行业、无市值）
    out = StandardizePipeline(
        {"steps": [{"name": "industry_neutralize"}], "fallback": {}}
    ).run(f, industry=ind, diag=diag)
    # 修复前：E 哑变量列全 0 → matrix_rank 判秩亏 → 抛 PreprocessDataMissing
    # 修复后：丢零方差列 → 正常出残差（ok 行非 NaN，被剔行保持 NaN）
    assert diag.get("dropped_zero_var_cols", 0) >= 1
    ok_rows = f.notna()
    assert out[ok_rows].notna().all()
    # 残差应近似按行业去均值（中性化生效）
    resid_by_ind = out[ok_rows].groupby(ind[ok_rows]).mean().abs().max()
    assert resid_by_ind < 1e-8


def test_zero_var_dummy_col_joint_mode():
    """联合口径（行业+市值）同样受益：单行业单票被剔不再秩亏。"""
    f, ind = _zero_var_rankdef_panel()
    mv = pd.Series(np.random.RandomState(1).rand(12) * 1e10 + 1e8, index=f.index)
    diag = {}
    out = StandardizePipeline(JOINT_NEUTRALIZE_CONFIG).run(
        f, mv=mv, industry=ind, diag=diag)
    assert diag.get("dropped_zero_var_cols", 0) >= 1
    assert out.notna().sum() == f.notna().sum()


# ------------------------------------------------ 2. 残差数学不变
def _legacy_ols_residual(v, industry):
    """复刻修复前的旧逻辑（不剔零方差列，秩亏即抛，lstsq 于全列），用于对拍。"""
    cols = [np.ones(len(v))]
    ok = np.isfinite(v.to_numpy(float))
    ind = pd.Series(industry, index=v.index).astype(object)
    valid = ind.dropna()
    if len(valid) == 0:
        raise PreprocessDataMissing("x", "行业标签全为空")
    dum = pd.get_dummies(valid, drop_first=True)
    if dum.shape[1] == 0:
        raise PreprocessDataMissing("x", "行业标签无区分度")
    D = dum.reindex(v.index, fill_value=0).to_numpy(dtype=float)
    ok = ok & ind.notna().to_numpy()
    cols.append(D)
    X = np.column_stack(cols)
    ok = ok & np.isfinite(X).all(axis=1)
    if int(ok.sum()) < 3:
        raise PreprocessDataMissing("x", "有效样本不足")
    rank = int(np.linalg.matrix_rank(X[ok]))
    if rank < X.shape[1]:
        raise PreprocessDataMissing("x", "设计矩阵秩亏，回归不可识别")
    beta, *_ = np.linalg.lstsq(X[ok], v.to_numpy(float)[ok], rcond=None)
    out = v.copy()
    out.iloc[np.where(ok)[0]] = v.to_numpy(float)[ok] - X[ok] @ beta
    return out


def test_residual_unchanged_when_no_zero_var_cols():
    """无零方差列的正常输入：修复前后残差逐值一致（浮点级容差）。"""
    rng = np.random.RandomState(7)
    for seed in range(5):
        n = 80
        idx = [f"s{i}" for i in range(n)]
        ind = pd.Series(rng.choice(list("ABCDE"), n), index=idx)
        f = pd.Series(rng.randn(n) * 3 + 1, index=idx)
        # 行业分布均匀、无被整列剔除的行业 → 无零方差列
        diag = {}
        new = _ols_residual(f, None, ind, use_mv=False, use_ind=True,
                            diag=diag, step="industry_neutralize")
        assert diag.get("dropped_zero_var_cols", 0) == 0  # 未丢弃任何列
        legacy = _legacy_ols_residual(f, ind)             # 旧逻辑可算（不满秩亏）
        np.testing.assert_allclose(
            new.to_numpy(float), legacy.to_numpy(float),
            rtol=0, atol=1e-10)


def test_residual_unchanged_recovered_period_matches_drop_col_solution():
    """恢复期：新逻辑残差 = 旧逻辑"手动剔零方差列后再 lstsq"的结果（数学等价）。"""
    f, ind = _zero_var_rankdef_panel()
    diag = {}
    new = _ols_residual(f, None, ind, use_mv=False, use_ind=True,
                        diag=diag, step="industry_neutralize")
    # 旧逻辑在此场景直接抛秩亏
    with pytest.raises(PreprocessDataMissing):
        _legacy_ols_residual(f, ind)
    # 数学等价参照：手动丢全 0 列后 lstsq
    ok = np.isfinite(f.to_numpy(float)) & ind.notna().to_numpy()
    ind_valid = ind[ok]
    D = pd.get_dummies(ind_valid, drop_first=True).to_numpy(dtype=float)
    Xref = np.column_stack([np.ones(int(ok.sum())), D])
    var = Xref.var(axis=0)
    keep = (var > 0)
    keep[0] = True
    beta, *_ = np.linalg.lstsq(Xref[:, keep], f.to_numpy(float)[ok], rcond=None)
    ref = f.copy()
    ref.iloc[np.where(ok)[0]] = f.to_numpy(float)[ok] - Xref[:, keep] @ beta
    np.testing.assert_allclose(
        new.to_numpy(float), ref.to_numpy(float), rtol=0, atol=1e-10)


# ------------------------------------------------ 3. 截距列保护
def test_intercept_col_never_dropped():
    """截距列（全 1，方差>0）永不进丢弃集合；且单列输入（仅截距）不崩。"""
    rng = np.random.RandomState(3)
    n = 40
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(rng.choice(list("AB"), n), index=idx)  # drop_first → 1 哑变量
    f = pd.Series(rng.randn(n), index=idx)
    diag = {}
    _ols_residual(f, None, ind, use_mv=False, use_ind=True, diag=diag,
                  step="industry_neutralize")
    # 截距方差>0 恒成立，dropped 计数只可能来自哑变量/市值列
    assert diag.get("dropped_zero_var_cols", 0) == 0


def test_intercept_survives_when_all_dummies_zero():
    """极端：唯一非截距的哑变量列也全 0 被丢，截距列仍在、回归仍可识别。"""
    n = 10
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(["A"] * (n - 1) + ["B"], index=idx)
    f = pd.Series(np.arange(n, dtype=float), index=idx)
    f.iloc[n - 1] = np.nan  # 行业 B 唯一票被剔 → B 哑变量列全 0
    diag = {}
    out = _ols_residual(f, None, ind, use_mv=False, use_ind=True,
                        diag=diag, step="industry_neutralize")
    assert diag["dropped_zero_var_cols"] == 1
    assert out[:n - 1].notna().all()  # 截距仍在 → 残差可算（此时退化为去均值）


# ------------------------------------------------ 4. 其他 fail-closed 分支保留
def test_no_industry_still_raises():
    f = pd.Series(np.random.RandomState(0).randn(50), index=[f"s{i}" for i in range(50)])
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(DEFAULT_CONFIG).run(f, mv=None, industry=None, diag={})
    assert ei.value.step == "industry_neutralize"


def test_no_mktcap_still_raises():
    f = pd.Series(np.random.RandomState(0).randn(50), index=[f"s{i}" for i in range(50)])
    ind = pd.Series(np.random.RandomState(1).choice(list("ABC"), 50),
                    index=f.index)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(
            {"steps": [{"name": "mktcap_neutralize"}], "fallback": {}}
        ).run(f, mv=None, industry=ind, diag={})
    assert ei.value.step == "mktcap_neutralize"


def test_insufficient_sample_still_raises():
    """有效样本 < MIN_FIT_N 仍抛，不因丢零方差列而放行。"""
    idx = [f"s{i}" for i in range(4)]
    f = pd.Series([1.0, 2.0, 3.0, 4.0], index=idx)
    mv = pd.Series([1e9, 2e9, np.nan, np.nan], index=idx)
    with pytest.raises(PreprocessDataMissing):
        StandardizePipeline(
            {"steps": [{"name": "mktcap_neutralize"}], "fallback": {}}
        ).run(f, mv=mv, diag={})


def test_industry_single_category_still_raises():
    """行业无区分度（drop_first 后哑变量为空）仍抛，与零方差列修复无关。"""
    n = 50
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(["A"] * n, index=idx)
    f = pd.Series(np.random.RandomState(2).randn(n), index=idx)
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(
            {"steps": [{"name": "industry_neutralize"}], "fallback": {}}
        ).run(f, industry=ind, diag={})
    assert "无区分度" in ei.value.reason


def test_genuine_rank_deficiency_still_raises():
    """真·秩亏（市值与行业共线、各列方差均>0、无零方差列）仍须抛错——
    零方差列修复只丢"零信息列"，不掩盖结构性共线。"""
    n = 120
    idx = [f"s{i}" for i in range(n)]
    ind = pd.Series(np.repeat(["A", "B", "C"], n // 3), index=idx)
    mv_map = {"A": 1e9, "B": 2e9, "C": 3e9}
    mv = pd.Series([mv_map[i] for i in ind], index=idx)
    f = pd.Series(np.random.RandomState(6).randn(n), index=idx)
    cfg = {"steps": [{"name": "industry_neutralize",
                      "params": {"joint_with_mktcap": True}}], "fallback": {}}
    with pytest.raises(PreprocessDataMissing) as ei:
        StandardizePipeline(cfg).run(f, mv=mv, industry=ind, diag={})
    assert "秩亏" in ei.value.reason
