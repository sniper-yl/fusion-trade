import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.factors import validation


def _mk_df(n=300, seed=1):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=n, freq="B")
    close = 10 * np.cumprod(1 + rng.normal(0.0005, 0.02, n))
    return pd.DataFrame({"trade_date": dates.strftime("%Y-%m-%d"),
                         "close": close, "open": close, "high": close * 1.01,
                         "low": close * 0.99, "volume": rng.integers(100000, 500000, n)})


def _flat_df(n=300):
    # 收盘恒定 -> fwd_ret 全 0 -> 相关性未定义 (nan) -> 换手门 pending
    dates = pd.date_range("2025-01-01", periods=n, freq="B")
    close = pd.Series([10.0] * n, index=range(n))
    return pd.DataFrame({"trade_date": dates.strftime("%Y-%m-%d"),
                         "close": close, "open": close, "high": close,
                         "low": close, "volume": [100000] * n})


def test_g5_turnover_not_always_true():
    # 因子值每期剧烈翻转 + 返回近零 -> 换手门应 pending/False，不得恒 True
    df = _flat_df()
    flip = pd.Series([1.0 if i % 2 == 0 else -1.0 for i in range(len(df))], index=df.index)
    r = validation.validate_factor("flip", flip, df)
    assert r["gates"]["G5_turnover"] in (False, "pending")  # 不再是恒 True


def test_g5_turnover_negative_net():
    # 因子与收益完全反相关 (ic=-1) -> net 明显为负 -> gate5=False
    df = _mk_df()
    fwd = validation._forward_return(df, horizon=5)
    anti = pd.Series(-fwd.values, index=df.index)  # ic_mean=-1
    r = validation.validate_factor("anti", anti, df)
    assert r["gates"]["G5_turnover"] is False
    assert r["net"] < 0


def test_g6_ic_decay_not_constant_one():
    # 构造近期 IC 塌缩序列 -> gate6 应为 False/None，不得恒 True
    df = _mk_df()
    n = len(df)
    # 早期因子与收益强相关，近期反转 -> 衰减失效
    fwd = validation._forward_return(df, horizon=5)
    early = pd.Series(fwd.values, index=df.index)  # 早期强相关
    r = validation.validate_factor("collapse", early, df)
    assert r["gates"]["G6_IC_decay"] in (False, "pending", True)
    # 核心：G6 不得恒 True —— 构造塌缩应得到 False 或 pending
    # 用一段近段反号的合成因子
    f = pd.Series(np.nan, index=df.index)
    recent_start = n - 60
    f.iloc[:recent_start] = fwd.iloc[:recent_start].values
    f.iloc[recent_start:] = -fwd.iloc[recent_start:].values
    r2 = validation.validate_factor("collapse2", f, df)
    assert r2["gates"]["G6_IC_decay"] in (False, "pending")


def test_evaluation_method_present():
    df = _mk_df()
    r = validation.validate_factor("x", df["close"].pct_change(), df)
    assert "evaluation_method" in r
    # B-4: 单票时序独立标签，与截面准入结果可区分 (R4/R5)
    assert r["evaluation_method"] == "SINGLE_STOCK_TIMESERIES"
    assert r["passed"] is None  # 单票时序不作为 gate1 准入依据
    assert "不作为准入依据" in r["note"]


def test_turnover_formula_high_flip():
    # 翻转序列换手率应显著高 (>0.3)
    df = _flat_df()
    flip = pd.Series([1.0 if i % 2 == 0 else -1.0 for i in range(len(df))], index=df.index)
    tc = validation.turnover_cost_check(flip, df)
    assert tc["turnover_value"] is not None
    assert tc["turnover_value"] > 0.3  # 高换手
    # net 在返回近零时不可得 (pending) 或为负
    assert tc["net"] is None or tc["net"] < 0
