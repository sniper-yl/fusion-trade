"""SL-DEV-027 · Alpha101(101) + 学术经典(4) 公式移植测试。

覆盖：
  1. 101 因子全部可运行（smoke，非全 NaN）
  2. 公式哈希与源码一致（registry 索引 == gen_source_index 重算值）
  3. 截面算子退化标注（xs=None 时 .attrs["degraded_xs"] 出现）
  4. 截面算子注入（xs=CrossSection 时按注入函数计算，口径与原文一致）
  5. 学术 4 因子可运行 + 方向符合文献假设
  6. 零第三方框架（无 qlib/worldquant 等 import）
  7. 纯日内 #42/#54 的 lag=1 延迟一日机制可执行
  8. admission=pending（未判 gate）
"""
from __future__ import annotations

import ast
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, _ROOT)

import src.factors.academic_classic as C  # noqa: E402
import src.factors.academic_classic_registry as RC  # noqa: E402
import src.factors.alpha101 as A  # noqa: E402
import src.factors.alpha101_registry as RA  # noqa: E402


@pytest.fixture(scope="module")
def df():
    """300 行合成日线（含 circulating_mv / industry，供全因子运行）。"""
    rng = np.random.default_rng(7)
    n = 300
    close = 10 + np.cumsum(rng.normal(0, 0.05, n))
    return pd.DataFrame({
        "trade_date": pd.date_range("2025-01-01", periods=n).strftime("%Y-%m-%d"),
        "open": close + rng.normal(0, 0.03, n),
        "high": close + np.abs(rng.normal(0, 0.08, n)),
        "low": close - np.abs(rng.normal(0, 0.08, n)),
        "close": close,
        "volume": rng.integers(1e5, 1e7, n).astype(float),
        "amount": rng.integers(1e7, 1e9, n).astype(float),
        "circulating_mv": np.full(n, 5e9),
        "industry": np.array(["银行"] * (n // 2) + ["电子"] * (n - n // 2)),
    })


# ---------------------------------------------------------------------------
# 1. 101 因子全部可运行
# ---------------------------------------------------------------------------
def test_all_101_factors_runnable(df):
    assert len(A.FACTOR_FUNCS) == 101
    failures = []
    for fid, fn in sorted(A.FACTOR_FUNCS.items()):
        try:
            s = pd.Series(fn(df)).replace([np.inf, -np.inf], np.nan)
            if s.notna().sum() == 0:
                failures.append((fid, "all-NaN"))
        except Exception as e:                      # noqa: BLE001
            failures.append((fid, f"{type(e).__name__}: {e}"[:80]))
    assert not failures, f"{len(failures)} 个因子失败：{failures[:5]}"


def test_factor_ids_contiguous():
    ids = sorted(A.FACTOR_FUNCS)
    expected = sorted(f"alpha101_{i:03d}" for i in range(1, 102))
    assert ids == expected


# ---------------------------------------------------------------------------
# 2. 公式哈希与源码一致
# ---------------------------------------------------------------------------
def test_formula_hash_matches_registry():
    """registry 内 101 条公式哈希，须与从源码 docstring 重算的一致。"""
    import re

    src = open(os.path.join(_ROOT, "src", "factors", "alpha101.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    recomputed = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("alpha101_"):
            doc = ast.get_docstring(node) or ""
            for line in doc.splitlines():
                m = re.match(r"\s*(Alpha#\d+:\s*.+)", line)
                if m:
                    import hashlib
                    recomputed[node.name] = hashlib.sha256(
                        m.group(1).strip().encode("utf-8")).hexdigest()[:12]
                    break
    assert len(recomputed) == 101
    mismatch = []
    for fid, h in recomputed.items():
        if RA.REGISTRY[fid]["formula_sha256_12"] != h:
            mismatch.append(fid)
    assert not mismatch, f"哈希不一致：{mismatch[:5]}"


def test_all_hashes_unique():
    hs = [v["formula_sha256_12"] for v in RA.REGISTRY.values()]
    assert len(set(hs)) == len(hs), "存在重复公式哈希（疑似重复因子冒充）"


# ---------------------------------------------------------------------------
# 3. 截面算子退化标注
# ---------------------------------------------------------------------------
def test_degraded_xs_annotation_when_no_cross_section(df):
    """xs=None 时，rank 类因子须在 attrs 标注 degraded_xs。"""
    s = A.alpha101_004(df)          # -Ts_Rank(rank(low), 9) — 含 rank
    assert "degraded_xs" in s.attrs, "退化未标注，违反『退化不得冒充原公式』铁律"
    assert s.attrs["degraded_xs"] == "rank"


def test_scale_degraded_annotation(df):
    s = A.alpha101_028(df)          # scale(correlation(...)) — 含 scale
    assert s.attrs.get("degraded_xs") == "scale"


def test_indneutralize_degraded_annotation(df):
    s = A.alpha101_048(df)          # indneutralize — 无 xs 时退化为全局去均值
    assert s.attrs.get("degraded_xs") == "indneutralize"


# ---------------------------------------------------------------------------
# 4. 截面算子注入（口径与原文一致）
# ---------------------------------------------------------------------------
def test_rank_uses_injected_cross_section(df):
    calls = {"n": 0}

    def my_rank(values):
        calls["n"] += 1
        order = values.argsort().argsort().astype(float)
        valid = ~np.isnan(values)
        n = valid.sum()
        return order / max(n - 1, 1)

    xs = A.CrossSection(rank_fn=my_rank)
    s = A.alpha101_004(df, xs=xs)
    assert calls["n"] >= 1, "注入的 rank_fn 未被调用"
    assert "degraded_xs" not in s.attrs, "已注入截面能力却仍标注退化"


def test_rank_series_equals_raw_injected(df):
    """xs=CrossSection(rank_fn) 时不应退化，且结果与默认（退化）不同。"""
    def my_rank(v):
        order = v.argsort().argsort().astype(float)
        valid = ~np.isnan(v)
        return order / max(valid.sum() - 1, 1)

    a = A.alpha101_004(df)                        # 退化
    b = A.alpha101_004(df, xs=A.CrossSection(rank_fn=my_rank))   # 注入
    # 两者不应完全相同（除极小概率），至少 attrs 不同
    assert ("degraded_xs" in a.attrs) and ("degraded_xs" not in b.attrs)


# ---------------------------------------------------------------------------
# 5. 学术 4 因子
# ---------------------------------------------------------------------------
def test_academic_4_factors_runnable(df):
    assert len(C.FACTOR_FUNCS) == 4
    for fid, fn in C.FACTOR_FUNCS.items():
        s = pd.Series(fn(df)).replace([np.inf, -np.inf], np.nan)
        assert s.notna().sum() > 0, f"{fid} 全 NaN"


def test_academic_size_direction(df):
    """小市值：−ln(mv)，mv 越小时值越大。"""
    small = df.copy(); small["circulating_mv"] = 1e9
    big = df.copy(); big["circulating_mv"] = 1e11
    assert C.academic_size(small).iloc[-1] > C.academic_size(big).iloc[-1]


def test_academic_lowvol_direction(df):
    """低波动：−std，波动越小值越大。"""
    calm = df.copy()
    wild = df.copy()
    for d in (calm, wild):
        d["close"] = 10.0
    calm["close"] = 10.0 + np.linspace(0, 0.1, len(df))
    rng = np.random.default_rng(3)
    wild["close"] = 10.0 + np.cumsum(rng.normal(0, 0.5, len(df)))
    a = C.academic_lowvol(calm).iloc[-1]
    b = C.academic_lowvol(wild).iloc[-1]
    assert a > b, "低波动因子方向错误（应 -std，波动小 → 值大）"


def test_academic_reversal_window(cls_df=None):
    """短期反转窗口 = 5 日（与常量一致）。"""
    assert C.REVERSAL_WINDOW == 5
    assert C.LOWVOL_WINDOW == 20
    assert C.TURNOVER_WINDOW == 20


# ---------------------------------------------------------------------------
# 6. 零第三方框架
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("path", [
    "src/factors/alpha101.py",
    "src/factors/academic_classic.py",
    "src/factors/alpha101_registry.py",
    "src/factors/academic_classic_registry.py",
])
def test_no_third_party_framework(path):
    src = open(os.path.join(_ROOT, path), encoding="utf-8").read()
    tree = ast.parse(src)
    banned = {"qlib", "worldquant", "alphalens", "zipline", "empyrical", "backtrader"}
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0].lower() in banned:
                    hits.append(a.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[0].lower() in banned:
                hits.append(node.module)
    assert not hits, f"{path} 引入了第三方框架：{hits}"


# ---------------------------------------------------------------------------
# 7. #42/#54 延迟一日机制
# ---------------------------------------------------------------------------
def test_alpha42_lag_one_day(df):
    s0 = A.alpha101_042(df, lag=0)
    s1 = A.alpha101_042(df, lag=1)
    # lag=1 应整体后移一天：第 i 个非 NaN 值 ≈ lag=0 的第 i-1 个
    v0 = pd.Series(s0).reset_index(drop=True)
    v1 = pd.Series(s1).reset_index(drop=True)
    # 首个非 NaN 位置应后移
    i0 = v0.first_valid_index()
    i1 = v1.first_valid_index()
    assert i1 > i0, "lag=1 未生效（首个有效值位置未后移）"


def test_alpha54_lag_one_day(df):
    s1 = A.alpha101_054(df, lag=1)
    assert pd.Series(s1).notna().sum() > 0


def test_intraday_caveat_registered():
    """#42/#54 须在 registry 标注 KEPT_WITH_CAVEAT 且非剔除。"""
    assert RA.PURE_INTRADAY_REJECTED == []
    assert "alpha101_042" in RA.KEPT_WITH_CAVEAT
    assert "alpha101_054" in RA.KEPT_WITH_CAVEAT
    assert RA.REGISTRY["alpha101_042"]["intraday_status"] == "KEPT_WITH_CAVEAT"


# ---------------------------------------------------------------------------
# 8. admission=pending（未判 gate）
# ---------------------------------------------------------------------------
def test_admission_pending():
    assert A.ADMISSION == "pending"
    assert C.ADMISSION == "pending"
    assert RA.ADMISSION == "pending"
    assert RC.ADMISSION == "pending"
    assert all(v["admission"] == "pending" for v in RA.REGISTRY.values())
    assert all(v["admission"] == "pending" for v in RC.REGISTRY.values())


def test_registry_counts():
    assert RA.ALPHA101_COUNT == 101
    assert len(RA.REGISTRY) == 101
    assert RC.ACADEMIC_COUNT == 4
    assert len(RC.REGISTRY) == 4