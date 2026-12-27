"""SL-DEV-031 · 因子权重自适应引擎单测。

覆盖用例（≥6）：
  1. 等权 2 因子（默认 mode='equal'，1/N）
  2. 等权 5 因子（1/N 恒等）
  3. ICIR 加权 2 因子（ICIR/ΣICIR 正值归一化）
  4. ICIR 加权含负 ICIR（负值权重置 0，正值归一化）
  5. 空因子池（返回 {}，不抛）
  6. get_current_weights 元信息（默认不配：等权 1/N、ICIR 加权未启用）
  7. 全负 ICIR 回退等权（安全兜底，避免全零组合）
  8. 非法 mode 抛 ValueError
  9. 权重和守恒（等权=1.0、icir 正值和=1.0）
 10. 零写库自证（factor_weight_engine.py 无 SQL 写语句）
"""
from __future__ import annotations

import json
import os
import re
import sys

import pytest

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.indicators.factor_weight_engine import (
    compute_weights, get_current_weights, _read_config, CONFIG_PATH,
)
from src.indicators import compute_weights as pkg_compute_weights  # V6：__init__ 追加导入可用


# ===========================================================================
# 1-2 等权（默认 mode）
# ===========================================================================
def test_01_equal_weight_2_factors():
    """等权 2 因子：各 0.5，和为 1.0。"""
    w = compute_weights({"f1": 1.0, "f2": 2.0})           # 默认 mode='equal'，ICIR 值不影响
    assert w == {"f1": 0.5, "f2": 0.5}
    assert abs(sum(w.values()) - 1.0) < 1e-12


def test_02_equal_weight_5_factors():
    """等权 5 因子：各 0.2（1/N 恒等，与 ICIR 值无关）。"""
    icir = {"a": 0.1, "b": 0.5, "c": 2.0, "d": -1.0, "e": 10.0}
    w = compute_weights(icir, mode="equal")
    assert all(abs(v - 0.2) < 1e-12 for v in w.values())
    assert set(w) == set(icir)
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 3-4 ICIR 加权
# ===========================================================================
def test_03_icir_weight_2_factors():
    """ICIR 加权 2 因子：w = ICIR/ΣICIR。"""
    w = compute_weights({"a": 1.0, "b": 3.0}, mode="icir")
    assert abs(w["a"] - 0.25) < 1e-12
    assert abs(w["b"] - 0.75) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12


def test_04_icir_weight_with_negative_icir():
    """ICIR 加权含负 ICIR：负值权重置 0，正值按 ICIR/Σ(正值) 归一化。"""
    w = compute_weights({"a": 2.0, "b": -1.0, "c": 1.0}, mode="icir")
    # 正值只有 a(2.0)、c(1.0)，Σ=3.0
    assert abs(w["a"] - 2.0 / 3.0) < 1e-12
    assert w["b"] == 0.0
    assert abs(w["c"] - 1.0 / 3.0) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 5-7 边界情况
# ===========================================================================
def test_05_empty_factor_pool():
    """空因子池：返回 {}，不抛异常。"""
    assert compute_weights({}, mode="equal") == {}
    assert compute_weights({}, mode="icir") == {}
    assert compute_weights({}) == {}


def test_07_all_negative_icir_falls_back_equal():
    """全负 ICIR（mode='icir'）→ 安全兜底等权 1/N，避免全零组合。"""
    w = compute_weights({"a": -1.0, "b": -2.0}, mode="icir")
    assert w == {"a": 0.5, "b": 0.5}
    assert abs(sum(w.values()) - 1.0) < 1e-12


def test_08_invalid_mode_raises():
    """非法 mode → 抛 ValueError（不静默回退）。"""
    with pytest.raises(ValueError):
        compute_weights({"a": 1.0}, mode="foobar")


# ===========================================================================
# 6 + 9 get_current_weights 可读接口
# ===========================================================================
def test_06_get_current_weights_meta_default_not_configured():
    """get_current_weights() 无 ICIR 输入 → 返回配置元信息，默认不配（等权、ICIR 加权未启用）。"""
    meta = get_current_weights()
    assert isinstance(meta, dict)
    assert meta["default_mode"] == "equal"
    assert meta["icir_weighting_enabled"] is False
    assert "默认不配" in meta["note"]
    assert "config_exists" in meta and "config_path" in meta


def test_09_get_current_weights_returns_dict_and_weights():
    """get_current_weights(icir) 返回 {factor: weight}；默认配置下走等权（ICIR 加权未启用）。"""
    w = get_current_weights({"a": 1.0, "b": 3.0})
    assert isinstance(w, dict)
    # 默认不配 → 即使传 icir，仍走等权（ICIR 加权未启用）
    assert w == {"a": 0.5, "b": 0.5}


def test_09b_pkg_level_import_available():
    """V6：src/indicators/__init__.py 追加导入后，包级 compute_weights 可用。"""
    assert pkg_compute_weights is compute_weights


# ===========================================================================
# C-1 修正后新增单测（SL-DEV-033）：enabled=true 场景
# ===========================================================================
def test_11_enabled_true_default_mode_equal_walks_icir(monkeypatch):
    """enabled=true + default_mode=equal → 走 ICIR 加权（C-1 修正核心场景）。"""
    # 模拟配置：default_mode=equal, enabled=true
    import src.indicators.factor_weight_engine as fwe
    original_read = fwe._read_config

    def mock_read():
        return {
            "version": "1.0.0",
            "default_mode": "equal",
            "icir_weighting": {"enabled": True, "min_icir": 0.0},
        }

    monkeypatch.setattr(fwe, "_read_config", mock_read)
    try:
        w = get_current_weights({"a": 1.0, "b": 3.0})  # 无显式 mode
        # enabled=true 应走 ICIR 加权：a=1.0, b=3.0 → a=0.25, b=0.75
        assert abs(w["a"] - 0.25) < 1e-12
        assert abs(w["b"] - 0.75) < 1e-12
        assert abs(sum(w.values()) - 1.0) < 1e-12
    finally:
        monkeypatch.setattr(fwe, "_read_config", original_read)


def test_12_enabled_true_default_mode_icir_walks_icir(monkeypatch):
    """enabled=true + default_mode=icir → 走 ICIR 加权（显式配置 + 开关双保险）。"""
    import src.indicators.factor_weight_engine as fwe
    original_read = fwe._read_config

    def mock_read():
        return {
            "version": "1.0.0",
            "default_mode": "icir",
            "icir_weighting": {"enabled": True, "min_icir": 0.0},
        }

    monkeypatch.setattr(fwe, "_read_config", mock_read)
    try:
        w = get_current_weights({"a": 2.0, "b": 1.0})  # 无显式 mode
        # ICIR 加权：a=2.0, b=1.0 → a=2/3, b=1/3
        assert abs(w["a"] - 2.0 / 3.0) < 1e-12
        assert abs(w["b"] - 1.0 / 3.0) < 1e-12
        assert abs(sum(w.values()) - 1.0) < 1e-12
    finally:
        monkeypatch.setattr(fwe, "_read_config", original_read)


# ===========================================================================
# 10 零写库自证
# ===========================================================================
def test_10_no_sql_write_in_engine():
    """factor_weight_engine.py 无任何 SQL 写语句（零写库自证）。"""
    src = open(str(CONFIG_PATH).replace("config", "src").replace(
        "factor_weight_config.json", "indicators/factor_weight_engine.py"), encoding="utf-8") \
        if False else open(
        os.path.join(Path(__file__).resolve().parents[1], "src/indicators/factor_weight_engine.py"),
        encoding="utf-8").read()
    write_re = re.compile(
        r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|"
        r"CREATE\s+TABLE|ALTER\s+TABLE|REPLACE\s+INTO|\.commit\(\)|executemany|"
        r"sqlite3\.connect)", re.I)
    assert not write_re.search(src), "factor_weight_engine 出现 SQL 写/连接语句"


def test_10b_does_not_touch_src_factors():
    """引擎不 import src/factors 任何模块（不改既有因子代码，边界隔离）。"""
    src = open(Path(__file__).resolve().parents[1] / "src/indicators/factor_weight_engine.py",
               encoding="utf-8").read()
    assert "from src.factors" not in src
    assert "import src.factors" not in src
    assert "from .factors" not in src


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
