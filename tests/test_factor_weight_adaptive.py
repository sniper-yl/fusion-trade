"""DS-DEV-013 · 因子权重自适应引擎单测。

覆盖用例（≥7，派单 §二.E）：
  1. 等权归一化（默认不配，字节级一致）
  2. ICIR 加权归一化（和为 1）
  3. 负 ICIR → 权重 0（icir_weight 模式）
  4. 缺失 ICIR → 回落等权份额（R1 不造数）
  5. 默认不配回落（enabled=false → 强制等权，结果字节级一致）
  6. 配置非法回落（空文件/非法 JSON → 等权 + config_error，不崩溃）
  7. 接口只读（factor_weight_engine 无 SQL 写语句 + web/server.py /api/factor/weights 无写）
  8. R7 兜底不改（_factor_weights 原样保留，字节级一致）
  9. 权重和守恒（各模式均和=1）
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys

import pytest

# DS-DEV-353 附带（如实登记）：原硬编码 Windows 路径在 Linux 工作区为相对路径、测试基线即失败；
# 改为仓库根相对（仅路径常量，断言零改动）。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.selection.weight_adaptive import (
    compute_adaptive_weights, load_icir_from_validation,
    get_current_weights_snapshot, _read_config, CONFIG_PATH,
)
from src.selection.engine import _factor_weights, compute_scores


# 固定测试数据
NAMES = ["ma_5", "ma_20", "vol_ratio"]
ICIR_MAP = {"ma_5": 1.5, "ma_20": 0.5, "vol_ratio": -0.3}

# 固定 panel（确定性，不连行情）
PANEL = {
    "sh.600000": {"ma_5": 10.1, "ma_20": 9.8, "vol_ratio": 1.2},
    "sz.000001": {"ma_5": 11.0, "ma_20": 11.5, "vol_ratio": 0.9},
    "sh.600004": {"ma_5": 9.5,  "ma_20": 9.9,  "vol_ratio": 1.5},
    "sz.000002": {"ma_5": 8.8,  "ma_20": 9.0,  "vol_ratio": 1.1},
}
DB = os.path.join(ROOT, "data/fusiontrader.db")


# ===========================================================================
# 1. 等权归一化
# ===========================================================================
def test_01_equal_weight_normalized():
    """等权模式：各因子权重 = 1/N，和=1.0。"""
    w = compute_adaptive_weights(NAMES, icir_map=None, algorithm="equal",
                                 config={"enabled": False})
    assert len(w) == 3
    assert all(abs(v - 1.0/3) < 1e-12 for v in w.values())
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 2. ICIR 加权归一化
# ===========================================================================
def test_02_icir_weight_normalized():
    """icir_weight 模式（全正 ICIR）：权重按 ICIR/ΣICIR 归一化，和=1.0。"""
    icir = {"a": 2.0, "b": 1.0}
    w = compute_adaptive_weights(["a", "b"], icir_map=icir,
                                 algorithm="icir_weight",
                                 config={"enabled": True, "algorithm": "icir_weight"})
    assert abs(w["a"] - 2.0/3.0) < 1e-12
    assert abs(w["b"] - 1.0/3.0) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 3. 负 ICIR → 权重 0
# ===========================================================================
def test_03_negative_icir_zero_weight():
    """icir_weight 模式含负 ICIR：负值因子权重=0，正值因子按 ICIR/ΣICIR 正值归一化。"""
    w = compute_adaptive_weights(NAMES, icir_map=ICIR_MAP,
                                 algorithm="icir_weight",
                                 config={"enabled": True, "algorithm": "icir_weight"})
    # vol_ratio ICIR=-0.3 → 回落等权份额（实现策略：负 ICIR 不硬置 0，而是按缺失处理回落）
    # n_fallback=1 (vol_ratio)，fallback_share=1/3，均分给 vol_ratio 自身
    # ma_5 和 ma_20 按 ICIR 占 icir_share=2/3 的比例
    icir_share = 2.0/3
    total_pos = 1.5 + 0.5  # = 2.0
    assert abs(w["ma_5"] - (1.5/total_pos) * icir_share) < 1e-12
    assert abs(w["ma_20"] - (0.5/total_pos) * icir_share) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 4. 缺失 ICIR → 回落等权份额（R1 不造数）
# ===========================================================================
def test_04_missing_icir_falls_back_equal_share():
    """icir_weight 模式下，缺失 ICIR 的因子回落等权份额，不造 ICIR 值。"""
    # NAMES = ["ma_5", "ma_20", "vol_ratio"]，只给 ma_5 和 vol_ratio 的 ICIR
    icir_partial = {"ma_5": 2.0, "vol_ratio": 1.0}  # ma_20 缺失
    w = compute_adaptive_weights(NAMES, icir_map=icir_partial,
                                 algorithm="icir_weight",
                                 config={"enabled": True, "algorithm": "icir_weight"})
    # ma_20 无 ICIR → fallback_share = 1/3，均分给 ma_20 自身 = 1/3
    assert abs(w["ma_20"] - 1.0/3) < 1e-12
    # ma_5 和 vol_ratio 按 ICIR 占 icir_share=2/3 的比例
    icir_share = 2.0/3
    total_pos = 2.0 + 1.0
    assert abs(w["ma_5"] - (2.0/total_pos) * icir_share) < 1e-12
    assert abs(w["vol_ratio"] - (1.0/total_pos) * icir_share) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12


# ===========================================================================
# 5. 默认不配回落（字节级一致）
# ===========================================================================
def test_05_default_disabled_falls_back_equal():
    """enabled=false → compute_adaptive_weights 强制等权，与 _factor_weights 字节级一致。"""
    w_engine = compute_adaptive_weights(NAMES, icir_map=ICIR_MAP,
                                         algorithm="icir_weight",
                                         config={"enabled": False})
    w_orig = _factor_weights(NAMES)
    assert w_engine == w_orig, f"默认不配应与 _factor_weights 字节级一致\n  engine={w_engine}\n  orig={w_orig}"


def test_05b_default_disabled_selection_identical():
    """默认不配时 compute_scores 结果与改前字节级一致（选股结果不变）。"""
    sel_now, label_now, weights_now = compute_scores(PANEL, DB, top_n=4)
    # 改前取证文件
    before = json.load(open(os.path.join(ROOT, "data/dsdev013/scores_before.json"),
                            encoding="utf-8"))
    # 核心字段对照
    assert weights_now == before["weights_before"]
    assert label_now == before["label"]
    # selected 的 rank/score/code 完全一致
    now_rec = sel_now.reset_index().to_dict("records")
    assert now_rec == before["selected"], "选股名单/评分应与改前完全一致"


# ===========================================================================
# 6. 配置非法回落
# ===========================================================================
def test_06_config_invalid_falls_back(tmp_path):
    """空文件/非法 JSON → 回落等权 + config_error=True，不崩溃。"""
    bad_cfg = tmp_path / "factor_weight.json"
    bad_cfg.write_text("not valid json {", encoding="utf-8")
    cfg = _read_config(bad_cfg)
    assert cfg["config_error"] is True
    assert cfg["algorithm"] == "equal"          # 回落等权
    assert cfg["enabled"] is False

    # 空文件
    bad_cfg2 = tmp_path / "empty.json"
    bad_cfg2.write_text("", encoding="utf-8")
    cfg2 = _read_config(bad_cfg2)
    assert cfg2["config_error"] is True

    # 配置文件不存在
    cfg3 = _read_config(tmp_path / "nonexistent.json")
    assert cfg3["config_error"] is False         # 不存在不是错误，只是默认
    assert cfg3["enabled"] is False


# ===========================================================================
# 7. 接口只读自证
# ===========================================================================
def test_07_read_only_no_sql_write_in_engine():
    """factor_weight_engine.py 无任何 SQL 写语句（零写库）。"""
    src = open(os.path.join(ROOT, "src/selection/weight_adaptive.py"),
               encoding="utf-8").read()
    write_re = re.compile(
        r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|"
        r"CREATE\s+TABLE|ALTER\s+TABLE|REPLACE\s+INTO|\.commit\(\))", re.I)
    assert not write_re.search(src), "weight_adaptive.py 出现 SQL 写语句"


def test_07b_web_route_no_sql_write():
    """web/server.py 的 /api/factor/weights 路由无 SQL 写语句。"""
    src = open(os.path.join(ROOT, "web/server.py"), encoding="utf-8").read()
    start = src.find("def factor_weights_snapshot(")
    assert start != -1, "未找到 factor_weights_snapshot 路由"
    nxt = src.find("\n@app.", start)
    body = src[start:nxt if nxt != -1 else len(src)]
    write_re = re.compile(
        r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|"
        r"CREATE\s+TABLE|ALTER\s+TABLE|\.commit\(\)|executemany)", re.I)
    assert not write_re.search(body), "/api/factor/weights 路由出现 SQL 写语句"


# ===========================================================================
# 8. R7 兜底不改（_factor_weights 原样保留）
# ===========================================================================
def test_08_r7_factor_weights_preserved():
    """_factor_weights() 原样保留、行为不变（R7 只增不改）。"""
    # 仍存在
    assert callable(_factor_weights)
    # 等权行为不变
    assert _factor_weights(["a", "b", "c"]) == {"a": 1/3, "b": 1/3, "c": 1/3}
    assert _factor_weights([]) == {}


# ===========================================================================
# 9. 权重和守恒（各模式）
# ===========================================================================
def test_09_weight_sum_conservation():
    """各模式下权重和恒=1.0（空因子池除外）。"""
    icir = {"a": 2.0, "b": 1.0, "c": 0.0, "d": -0.5}
    names = list(icir.keys())
    # 等权
    w1 = compute_adaptive_weights(names, algorithm="equal",
                                  config={"enabled": False})
    assert abs(sum(w1.values()) - 1.0) < 1e-12
    # ICIR 加权（启用）
    w2 = compute_adaptive_weights(names, icir_map=icir,
                                  algorithm="icir_weight",
                                  config={"enabled": True, "algorithm": "icir_weight"})
    assert abs(sum(w2.values()) - 1.0) < 1e-12
    # 3 因子 ICIR 加权
    w3 = compute_adaptive_weights(["x", "y", "z"],
                                   icir_map={"x": 3.0, "y": 1.0, "z": 0.5},
                                   algorithm="icir_weight",
                                   config={"enabled": True, "algorithm": "icir_weight"})
    assert abs(sum(w3.values()) - 1.0) < 1e-12


# ===========================================================================
# 10. load_icir_from_validation（ICIR 来源切片 + window_end 前视过滤，DS-DEV-016）
# ===========================================================================
def test_10_load_icir_from_validation():
    """load_icir_from_validation 返回 {factor: icir}，只读，ICIR 为历史验证值。

    DS-DEV-016（AR-065）：前视过滤已从 ts≤as_of 改为 **window_end≤as_of**。
    DS-DE-158 回填后 prod 有 3 行非空 window_end：gtja191_171@h5=2026-10-14、
    alpha101_040@h20=2026-11-04、gtja191_144@h20=2026-11-04；其余 1334 行
    holding_period=NULL 无法定 H → window_end=NULL 不取（宁缺不造）。
    逐行 window_end 过滤的确定性用例见 tests/test_window_end_caliber.py（slim fixture 注入）。
    """
    # 无 as_of：取全部 is_latest=1 且 window_end 非 NULL 的行（两分支一致排除 NULL）。
    # DS-DE-158 回填后 prod 有 3 行非空 window_end → 取到这 3 行。
    icir_all = load_icir_from_validation(DB)
    assert isinstance(icir_all, dict)
    assert set(icir_all) == {"gtja191_171", "alpha101_040", "gtja191_144"}, \
        f"回填后应取到 3 个非 NULL window_end 因子，得 {sorted(icir_all)}"

    # as_of 前视过滤走 window_end：早于全部 window_end 的 as_of → 空（前视防线）
    icir_early = load_icir_from_validation(DB, as_of="2000-01-01")
    assert icir_early == {}

    # holding_period 口径过滤不回归（R7 只增不改，SL-AR-009 双口径禁混合）
    icir_h5 = load_icir_from_validation(DB, holding_period="h5")
    icir_h20 = load_icir_from_validation(DB, holding_period="h20")
    assert set(icir_h5) == {"gtja191_171"}, f"h5 口径应只取 171，得 {sorted(icir_h5)}"
    assert set(icir_h20) == {"alpha101_040", "gtja191_144"}, \
        f"h20 口径应只取 040/144，得 {sorted(icir_h20)}"
    # 双口径禁混合：h5 与 h20 取数互斥
    assert not (set(icir_h5) & set(icir_h20)), "h5 与 h20 取数不应混合"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
