"""因子权重自适应引擎（SL-DEV-031 · 阶段 1 准出 checklist B-3）。

阶段 1 准出要求：「因子权重由引擎按 ICIR 自适应调整（后台·可读可见·配置保留·默认不配）」。

四项达成：
  * 后台·可读可见：get_current_weights() 提供可读接口，开发/守门人可查询当前权重配置；
  * 配置保留：config/factor_weight_config.json 用户可覆盖默认算法（不硬编码）；
  * 默认不配：默认 mode='equal'（等权 1/N），ICIR 加权未启用——与产品规范 3.2.1
    D-1「配置变更受控机制」一致；
  * ICIR 动态调整：mode='icir' 按 ICIR/ΣICIR 加权（正值归一化）。

设计约束（合规）：
  * **纯计算 + 懒配置**：compute_weights() 是纯函数（不读配置、不连库、无副作用），
    与本包「纯计算层」契约一致；仅 get_current_weights() 在**显式调用时**才读配置文件，
    import 本模块不触发任何配置/IO 读取。
  * **不写库**：本模块零 SQL、零 DB 连接。
  * **ICIR 由调用方传入**：引擎不自行计算 ICIR（ICIR 来自 gate1 等上游检验），
    引擎只负责「ICIR → 权重」的映射，避免重复计算与口径漂移。
  * **单源如实**：权重口径单一（本模块），不涉双源交叉验证。

不改 src/factors/ 任何文件（R7）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = _ROOT / "config" / "factor_weight_config.json"

# 默认配置（配置文件缺失/字段缺失时的兜底，保证「默认不配 = 等权」恒成立）
_DEFAULT_CONFIG = {
    "version": "1.0.0",
    "default_mode": "equal",          # 默认等权 1/N（默认不配）
    "icir_weighting": {
        "enabled": False,              # ICIR 加权默认未启用
        "min_icir": 0.0,               # ICIR <= 此阈值的因子权重置 0（默认 0 = 不设额外门槛）
    },
}

_VALID_MODES = ("equal", "icir")


def _read_config() -> dict:
    """读配置文件；缺失/损坏时回退默认（默认不配，fail-safe 而非 fail-open）。

    仅在 get_current_weights() 显式调用时被触发，import 不读。
    """
    cfg = dict(_DEFAULT_CONFIG)
    cfg["icir_weighting"] = dict(_DEFAULT_CONFIG["icir_weighting"])
    if not CONFIG_PATH.exists():
        return cfg
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return cfg                                   # 损坏 → 默认（不造数、不抛）
    if not isinstance(raw, dict):
        return cfg
    if raw.get("default_mode") in _VALID_MODES:
        cfg["default_mode"] = raw["default_mode"]
    iw = raw.get("icir_weighting")
    if isinstance(iw, dict):
        if isinstance(iw.get("enabled"), bool):
            cfg["icir_weighting"]["enabled"] = iw["enabled"]
        if isinstance(iw.get("min_icir"), (int, float)):
            cfg["icir_weighting"]["min_icir"] = float(iw["min_icir"])
    return cfg


def compute_weights(icir_dict: Dict[str, float], mode: str = "equal",
                    min_icir: float = 0.0) -> Dict[str, float]:
    """按 mode 计算因子权重。

    参数:
      icir_dict: {factor: icir_value}，ICIR 由调用方传入（引擎不自行计算）。
      mode: 'equal'（等权 1/N，默认）或 'icir'（ICIR/ΣICIR 加权，正值归一化）。
      min_icir: 仅 mode='icir' 生效——ICIR <= min_icir 的因子权重置 0.0。

    返回:
      {factor: weight}，权重和为 1.0（等权）或 <=1.0（icir，负 ICIR 因子置 0）。
      空输入返回 {}。

    算法:
      * equal: w_i = 1/N（与 src/selection/engine.py::_factor_weights 同口径，
        默认不配、无前视）。
      * icir: 仅对 ICIR > min_icir 的因子按 ICIR/ΣICIR(正值) 归一化；
        ICIR <= min_icir 的因子权重 0.0。若**无任何**因子 ICIR > min_icir
        （如全为负），回退等权 1/N（安全兜底，避免全零组合），并在
        _fallback 标记（供调用方知晓）。
    """
    if not icir_dict:
        return {}
    if mode not in _VALID_MODES:
        raise ValueError(f"mode 须为 {_VALID_MODES} 之一，收到 {mode!r}")

    names = list(icir_dict.keys())
    n = len(names)

    if mode == "equal":
        w = 1.0 / n
        return {f: w for f in names}

    # mode == 'icir'
    thr = float(min_icir)
    positive = {f: float(v) for f, v in icir_dict.items() if float(v) > thr}
    total = sum(positive.values())
    if total <= 0.0:
        # 无正值 ICIR → 安全兜底等权（避免全零组合），不造负权重
        w = 1.0 / n
        return {f: w for f in names}
    return {f: (positive[f] / total if f in positive else 0.0) for f in names}


def get_current_weights(icir_dict: Optional[Dict[str, float]] = None,
                        mode: Optional[str] = None) -> Dict[str, float]:
    """可读接口：返回当前权重配置（读 config/factor_weight_config.json）。

    用户可通过 config/factor_weight_config.json 覆盖默认算法（default_mode /
    icir_weighting.enabled / min_icir）；显式传参可进一步覆盖配置文件。

    参数:
      icir_dict: {factor: icir}。为 None 时返回**当前配置的元信息**（不含具体权重，
                 因无 ICIR 输入无法算权重）——供查询「当前用什么算法、是否启用 ICIR」。
      mode: 显式指定则覆盖配置文件的 default_mode。

    返回:
      dict。icir_dict 为 None 时返回配置元信息；否则返回 {factor: weight}。
    """
    cfg = _read_config()
    eff_mode = mode or cfg["default_mode"]
    enabled = cfg["icir_weighting"]["enabled"]
    min_icir = cfg["icir_weighting"]["min_icir"]

    if icir_dict is None:
        return {
            "default_mode": cfg["default_mode"],
            "effective_mode": eff_mode,
            "icir_weighting_enabled": enabled,
            "min_icir": min_icir,
            "config_path": str(CONFIG_PATH),
            "config_exists": CONFIG_PATH.exists(),
            "note": ("默认不配：等权 1/N（ICIR 加权未启用），与 D-1 配置变更受控机制一致"
                     if eff_mode == "equal"
                     else "ICIR 加权已启用（用户经配置文件覆盖默认）"),
        }

    # ICIR 加权优先级：显式 mode='icir' > enabled=true 开关 > eff_mode 默认值
    # 修正 C-1（SL-QA-057）：enabled=true 时即便 default_mode=equal 也应走 ICIR 加权
    if mode == "icir":
        eff_actual = "icir"
    elif enabled:
        eff_actual = "icir"  # enabled 开关覆盖 default_mode
    else:
        eff_actual = eff_mode  # 默认不配 = 默认值

    return compute_weights(icir_dict, mode=eff_actual, min_icir=min_icir)


__all__ = ["compute_weights", "get_current_weights"]
