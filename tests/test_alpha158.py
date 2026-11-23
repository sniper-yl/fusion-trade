"""Alpha158 因子单测（SL-DEV-009 修正重发 §七.3/§七.4）。

覆盖四类：
  1. 结构与命名：158 个、无重复、命名规范 `alpha158_<组别>_<窗口>_<指标>`；
  2. 映射完整：Qlib 表达式 158 条、名字→因子、表达式→因子 三张表自洽；
  3. 数值正确：与 qlib 0.9.7 官方实现的金标准逐值对拍（容差见 test_golden_parity）；
  4. 边界：NaN 传播、常数序列、缺列报错、label 未来函数语义。

金标准由 `data/sl-dev009/build_golden.py` 在隔离环境（pyqlib 0.9.7）生成，
本项目运行时**不依赖 pyqlib**。
"""
import json
import os
import re

import numpy as np
import pandas as pd
import pytest

from src.factors import alpha158 as a158
from src.factors.alpha158_expressions import (
    EXPRESSIONS, EXPRESSION_TO_FACTOR, FUNCTIONS, LABEL_EXPRESSION,
    QLIB_NAME_TO_FACTOR, OPERATOR_MAP,
)
from src.factors.alpha158_registry import register_alpha158, verify_catalog_coverage
from src.factors.registry import FactorMeta, FactorRegistry, builtin_metas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "tests", "fixtures", "alpha158_probe.csv")
GOLDEN = os.path.join(ROOT, "tests", "fixtures", "alpha158_golden.json")
CATALOG = os.path.join(ROOT, "config", "factor_catalog.json")

NAME_RE = re.compile(r"^alpha158_(kbar|price|rolling)_(0|5|10|20|30|60)_[a-z][a-z0-9]*$")


@pytest.fixture(scope="module")
def probe():
    return pd.read_csv(PROBE)


@pytest.fixture(scope="module")
def golden():
    with open(GOLDEN, encoding="utf-8") as fh:
        return json.load(fh)


def _one(probe, code):
    return probe[probe["instrument"] == code].reset_index(drop=True)


# ------------------------------------------------------------------ 结构
def test_count_and_naming():
    assert a158.ALPHA158_COUNT == 158
    assert len(a158.FACTOR_FUNCS) == 158
    assert len(set(a158.FACTOR_FUNCS)) == 158
    for fid in a158.FACTOR_FUNCS:
        assert NAME_RE.match(fid), f"命名不合规：{fid}"
        assert len(fid) <= 64


def test_group_counts():
    groups = {}
    for fid in a158.FACTOR_FUNCS:
        groups[fid.split("_")[1]] = groups.get(fid.split("_")[1], 0) + 1
    assert groups == {"kbar": 9, "price": 4, "rolling": 145}


def test_expression_tables_consistent():
    assert len(EXPRESSIONS) == 158
    assert set(EXPRESSIONS) == set(FUNCTIONS) == set(a158.FACTOR_FUNCS)
    assert len(EXPRESSION_TO_FACTOR) == 158
    assert len(QLIB_NAME_TO_FACTOR) == 158
    assert len(OPERATOR_MAP) >= 15
    assert EXPRESSIONS["alpha158_kbar_0_kmid"] == "($close-$open)/$open"
    assert EXPRESSIONS["alpha158_rolling_5_roc"].startswith("Ref($close, 5)")
    assert all(v.strip() for v in EXPRESSIONS.values())


def test_label_expression_is_official():
    assert LABEL_EXPRESSION.replace(" ", "") == "Ref($close,-2)/Ref($close,-1)-1"


# ------------------------------------------------------------------ 数值
def test_golden_parity(probe, golden):
    """与 qlib 0.9.7 官方 158 因子逐值对拍。

    容差依据：对拍数据经 qlib bin 以 float32 落盘（相对误差 ≤6e-8）；
    分母含 (high-low) 的因子在日内振幅小时会放大到 ~2e-5 绝对误差，
    实测最坏 2.2e-5、0 个单元超 rtol=1e-3/atol=1e-5。
    """
    assert golden["names"] and len(golden["names"]) == 158
    worst = (0.0, None, None)
    bad = []
    for code in golden["instruments"]:
        out = a158.compute_all(_one(probe, code))
        for name in golden["names"]:
            fid = QLIB_NAME_TO_FACTOR[name]
            ref = np.array([np.nan if v is None else v
                            for v in golden["values"][code][name]], dtype=float)
            got = out[fid].to_numpy(dtype=float)
            assert ref.shape == got.shape
            m = np.isfinite(ref) & np.isfinite(got)
            if m.any():
                d = float(np.max(np.abs(ref[m] - got[m])))
                if d > worst[0]:
                    worst = (d, code, name)
            if not np.isclose(ref, got, rtol=1e-3, atol=1e-5, equal_nan=True).all():
                bad.append((code, name))
    assert not bad, f"与 qlib 金标准不一致：{bad[:10]}（共 {len(bad)} 处）"
    assert worst[0] < 5e-5, f"最大绝对偏差超限：{worst}"


def test_nan_semantics(probe):
    df = _one(probe, "SH600001")
    out = a158.compute_all(df)
    # Ref($close,5) 前 5 行为 NaN
    assert out["alpha158_rolling_5_roc"].iloc[:5].isna().all()
    # 每个因子都有值（不应整列为 NaN）
    all_nan = [k for k, v in out.items() if v.isna().all()]
    assert all_nan == []


def test_label_uses_future(probe):
    df = _one(probe, "SH600001")
    lab = a158.alpha158_label(df)
    c = df["close"].astype(float)
    expect = c.shift(-2) / c.shift(-1) - 1.0
    assert lab.equals(expect)
    assert lab.iloc[-2:].isna().all()      # 最后两日无未来值
    assert lab.notna().sum() == len(df) - 2


def test_constant_series_no_crash():
    n = 80
    df = pd.DataFrame({
        "open": np.full(n, 10.0), "high": np.full(n, 10.0),
        "low": np.full(n, 10.0), "close": np.full(n, 10.0),
        "volume": np.full(n, 1000.0), "vwap": np.full(n, 10.0),
    })
    out = a158.compute_all(df)
    assert len(out) == 158
    for k, v in out.items():
        assert len(v) == n, k


def test_missing_field_raises(probe):
    df = _one(probe, "SH600001").drop(columns=["vwap"])
    with pytest.raises(KeyError):
        a158.compute_one("alpha158_price_0_vwap", df)
    with pytest.raises(KeyError):
        a158.compute_one("alpha158_not_exists", df)


# ------------------------------------------------------------------ 注册 + 清单
def test_registry_registration():
    r = FactorRegistry(":memory:")
    added, skipped = register_alpha158(r)
    assert len(added) == 158 and skipped == []
    assert len(r.list(category="price")) == 13          # 9 kbar + 4 price
    assert len(r.list()) == 158
    m = r.get("alpha158_rolling_5_roc")
    assert m.version == "1.0.0" and m.status == "draft"
    assert m.formula == EXPRESSIONS["alpha158_rolling_5_roc"]
    assert m.params["window"] == 5
    assert m.metrics["source_tier"] == "照搬"
    assert "close" in m.dependencies
    r.close()


def test_catalog_covers_all_registered():
    """清单必须可指认且被注册表全覆盖（缺项即失败）。"""
    with open(CATALOG, encoding="utf-8") as fh:
        cat = json.load(fh)
    assert cat["counts"]["total"] == 185
    assert cat["counts"]["by_family"] == {"builtin_indicator": 23, "margin": 4, "alpha158": 158}
    assert cat["counts"]["by_tier"] == {"原创": 27, "照搬": 158}

    r = FactorRegistry(":memory:")
    for meta in builtin_metas():
        r.register(meta)
    register_alpha158(r)
    cov = verify_catalog_coverage(r)
    assert cov["ok"] is True, cov
    assert cov["missing"] == [] and cov["extra"] == []
    assert cov["catalog"] == cov["registry"] == 185
    r.close()


def _seeded_registry():
    r = FactorRegistry(":memory:")
    for meta in builtin_metas():
        r.register(meta)
    register_alpha158(r)
    return r


def test_coverage_fails_when_one_item_missing():
    """缺项即失败：少注册一个，ok 必须为 False 且指名道姓。"""
    r = _seeded_registry()
    r.delete("alpha158_rolling_5_roc")
    cov = verify_catalog_coverage(r)
    assert cov["ok"] is False
    assert cov["missing"] == ["alpha158_rolling_5_roc"]
    r.close()


def test_coverage_fails_on_unregistered_extra():
    """注册表多出清单外的因子同样算不通过（清单与注册表须一一对应）。"""
    r = _seeded_registry()
    r.register(FactorMeta("alpha158_ghost_5_roc", "幽灵因子", "technical", "close",
                          params={"window": 5}))
    cov = verify_catalog_coverage(r)
    assert cov["ok"] is False
    assert cov["extra"] == ["alpha158_ghost_5_roc"]
    r.close()


def test_catalog_lines_point_to_real_defs():
    """每条清单的 文件:行号 必须真的指向对应 def（防止清单腐化）。"""
    with open(CATALOG, encoding="utf-8") as fh:
        cat = json.load(fh)
    for e in cat["factors"]:
        path = os.path.join(ROOT, e["source_file"])
        assert os.path.exists(path), e["source_file"]
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
        line = lines[e["source_line"] - 1]
        assert line.lstrip().startswith(f"def {e['source_symbol']}("), (
            f"{e['factor_id']} 指向 {e['source_file']}:{e['source_line']} 实为 {line.strip()[:60]}")


def test_no_qlib_runtime_dependency():
    """不得引入 pyqlib / qrun / MLflow 作为运行时依赖（按 AST 判真实 import）。"""
    import ast
    path = os.path.join(ROOT, "src", "factors", "alpha158.py")
    tree = ast.parse(open(path, encoding="utf-8").read())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    banned = {"qlib", "pyqlib", "mlflow", "qrun"}
    assert not (mods & banned), f"出现外部框架依赖：{sorted(mods & banned)}"
    assert mods <= {"numpy", "pandas", "typing", "__future__"}, f"非预期依赖：{mods}"
