# -*- coding: utf-8 -*-
"""SL-DEV-053 · 参数漂移检测 → 再校准闭环（仅提示不自动改参）· 策略线。

在 `scripts/dsde159/rolling_icir_pipeline.py`（滚动 ICIR 重算）之上，补一条**闭环**：

  E-1 漂移检测   `detect_drift`            —— 基于滚动 ICIR 序列，锁定窗口 + 阈值，
                                               输出因子/参数维度的漂移信号（可复跑）。
  E-2 再校准触发 `trigger_recalibration`   —— 漂移达阈值 → 调用注入的「验证引擎重跑器」
                                               对受影响因子/参数重跑，产出再校准建议。
  E-3 样本外接线 `walk_forward_oos`        —— 再校准结果须经 walk-forward（D-5）样本外验证，
                                               未过样本外 → 不得提示更新（`emit_recalibration_hint`
                                               直接 raise）。
  E-4 仅提示     `emit_recalibration_hint` —— 只产提示/建议，**无任何自动写参路径**：
                                               本模块不建库连接、不写文件、不含 UPDATE/INSERT；
                                               `apply_parameter_update` 恒 raise（R1 反例锁死）。

口径纪律（R3/R5）：
  * 阈值 / 窗口 / 触发条件全部锁定在 `LOCKED_DRIFT_CONFIG` + `LOCKED_OOS_CONFIG`，
    并给出 sha256 指纹；`ensure_config_locked` 对任何偏离（含未知键）一律 raise，
    禁止静默改判。
  * 样本外门槛仅用于「是否允许提示更新」，**不构成 gate / admission 判定**，
    admission 归守门人；本模块不触 OOS 一次性判定权。

边界：不改 `src/factors/` 既有因子逻辑；不判 gate/admission；不写库；不自动改参。
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import re
from typing import Any, Callable, Mapping, Sequence

# ---------------------------------------------------------------------------
# 锁定口径（R3/R5：改这里 = 改口径，必须走架构/守门人裁定并更新指纹）
# ---------------------------------------------------------------------------

LOCKED_DRIFT_CONFIG: dict[str, Any] = {
    "baseline_window": 60,        # 基线窗口：最近 60 个滚动 ICIR 样本
    "recent_window": 20,          # 近期窗口：最近 20 个滚动 ICIR 样本
    "min_baseline_samples": 30,   # 基线窗口有效样本下限
    "min_recent_samples": 10,     # 近期窗口有效样本下限
    "icir_drop_abs": 0.15,        # 绝对下降触发：baseline-recent >= 0.15
    "icir_drop_rel": 0.5,         # 相对下降触发：baseline>0 且 recent < baseline*(1-0.5)
    "icir_floor": 0.2,            # 地板击穿：baseline>=0.2 且 recent<0.2
    "sign_flip": True,            # 符号翻转：baseline 与 recent 均值异号
    "min_direction_abs": 0.05,    # 方向判定最小绝对差（防 0 附近抖动误报）
}

# E-3 样本外（walk-forward）口径，仅用于「提示更新」资格判定，非 admission gate。
LOCKED_OOS_CONFIG: dict[str, Any] = {
    "n_folds": 3,                     # walk-forward 折数
    "is_window": 60,                  # 每折 IS 样本数（per-period IC）
    "oos_window": 20,                 # 每折 OOS 样本数
    "embargo": "H",                   # 隔离期 = 持有期 H 个交易日（防前瞻收益重叠泄漏）
    "min_is_samples": 30,             # IS 有效样本下限
    "min_oos_samples": 10,            # OOS 有效样本下限
    "min_valid_folds": 2,             # 有效折下限
    "min_mean_oos_ic": 0.0,           # 平均 OOS IC 必须 > 0
    "min_mean_oos_icir": 0.2,         # 平均 OOS ICIR 必须 >= 0.2
    "min_positive_icir_folds_ratio": 0.5,  # OOS ICIR>0 的折占比下限
    "min_positive_ic_folds_ratio": 0.5,    # OOS IC 均值>0 的折占比下限
}

_EPS = 1e-12

# 仅提示不自动改参的语义常量（E-4，反例 R1 锁死）
HINT_ONLY = True
AUTO_APPLY = False
REQUIRES_HUMAN_APPROVAL = True

# 反例 R1：这些「写参」入口在本模块内一律抛错，不存在真实写参实现。
_FORBIDDEN_CALL_NAMES = frozenset({
    "apply_parameter_update", "apply_param_update", "apply_param",
    "set_parameter", "set_param", "set_params",
    "update_parameter", "update_param", "update_params",
    "write_parameter", "write_param", "write_params",
    "save_parameter", "save_param", "save_params",
    "mutate_parameter", "patch_parameter",
    "set_config", "update_config", "write_config", "save_config",
    "commit", "executemany", "executescript",
})

_SQL_WRITE_PATTERNS = (
    re.compile(r"\bUPDATE\s+[\w\"'\[\].]+\s+SET\b", re.IGNORECASE),
    re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE),
    re.compile(r"\bREPLACE\s+INTO\b", re.IGNORECASE),
    re.compile(r"\bDELETE\s+FROM\b", re.IGNORECASE),
    re.compile(r"\bALTER\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bCREATE\s+TABLE\b", re.IGNORECASE),
)


# ---------------------------------------------------------------------------
# 异常
# ---------------------------------------------------------------------------

class DriftConfigDriftError(ValueError):
    """R3 反例：阈值/窗口静默改判（口径漂移）。"""


class OosValidationNotPassedError(RuntimeError):
    """R2 反例：未过样本外验证即试图提示「更新」。"""


class AutoApplyForbiddenError(RuntimeError):
    """R1 反例：任何自动写参/自动改参路径一律拒绝（仅提示不自动改参）。"""


class InsufficientDataError(ValueError):
    """输入不足以做确定性判定（宁缺不造，不静默给结论）。"""


# ---------------------------------------------------------------------------
# 口径锁定 / 指纹（R3、R5）
# ---------------------------------------------------------------------------

def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def config_fingerprint(config: Mapping[str, Any]) -> str:
    """稳定指纹：同一口径 → 同一 sha256（可复跑、可追溯）。"""
    return hashlib.sha256(_canonical_json(dict(config)).encode("utf-8")).hexdigest()


def ensure_config_locked(
    config: Mapping[str, Any] | None,
    *,
    reference: Mapping[str, Any] | None = None,
    name: str = "drift",
) -> dict[str, Any]:
    """校验阈值/窗口口径与锁定值逐键一致；任何偏离（含未知键）→ raise。

    `config is None` → 返回锁定口径副本（默认路径）。
    """
    ref = LOCKED_DRIFT_CONFIG if reference is None else reference
    if config is None:
        return dict(ref)
    cfg = dict(config)
    ref = dict(ref)
    missing = sorted(set(ref) - set(cfg))
    unknown = sorted(set(cfg) - set(ref))
    diffs = [f"{k}: {cfg[k]!r} != {ref[k]!r}" for k in sorted(set(ref) & set(cfg)) if cfg[k] != ref[k]]
    if missing or unknown or diffs:
        parts = []
        if missing:
            parts.append(f"缺键 {missing}")
        if unknown:
            parts.append(f"未知键 {unknown}")
        if diffs:
            parts.append("偏离 " + "；".join(diffs))
        raise DriftConfigDriftError(
            f"{name} 口径被静默改判（R3 禁止）：" + "，".join(parts)
            + f"；锁定指纹={config_fingerprint(ref)}")


def locked_config_snapshot() -> dict[str, Any]:
    """锁定口径 + 指纹（取证用；调用方落盘，本模块自身不写文件）。"""
    return {
        "drift_config": dict(LOCKED_DRIFT_CONFIG),
        "drift_config_sha256": config_fingerprint(LOCKED_DRIFT_CONFIG),
        "oos_config": dict(LOCKED_OOS_CONFIG),
        "oos_config_sha256": config_fingerprint(LOCKED_OOS_CONFIG),
        "hint_only": HINT_ONLY,
        "auto_apply": AUTO_APPLY,
        "requires_human_approval": REQUIRES_HUMAN_APPROVAL,
    }


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------

def _finite(x: Any) -> bool:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return False
    return math.isfinite(v)


def _mean(xs: Sequence[float]) -> float:
    return float(sum(xs) / len(xs))


def _valid_values(values: Sequence[Any]) -> list[float]:
    return [float(v) for v in values if _finite(v)]


# ---------------------------------------------------------------------------
# E-1 漂移检测
# ---------------------------------------------------------------------------

def detect_drift(
    icir_series: Sequence[Any],
    *,
    factor: str,
    parameter_dimension: str = "factor_weight",
    config: Mapping[str, Any] | None = None,
    as_of: str | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """基于滚动 ICIR 序列做漂移检测（E-1）。

    `icir_series`：按时间升序的滚动 ICIR 值（可含 None/NaN，非有限值剔除）。
    返回结构化漂移信号（含阈值、窗口、触发条件、样本数、口径指纹）。
    数据不足 → `triggered=False` + `reason="insufficient_data"`（宁缺不造）。
    """
    cfg = ensure_config_locked(config, reference=LOCKED_DRIFT_CONFIG, name="drift")

    vals = _valid_values(icir_series)
    base_w = int(cfg["baseline_window"])
    recent_w = int(cfg["recent_window"])
    signal: dict[str, Any] = {
        "factor": factor,
        "parameter_dimension": parameter_dimension,
        "as_of": as_of,
        "source": source,
        "triggered": False,
        "reason": None,
        "trigger_conditions": [],
        "baseline_window": base_w,
        "recent_window": recent_w,
        "n_series": len(vals),
        "baseline_mean_icir": None,
        "recent_mean_icir": None,
        "delta_icir": None,
        "relative_drop": None,
        "thresholds": dict(cfg),
        "config_sha256": config_fingerprint(cfg),
        "hint_only": HINT_ONLY,
        "auto_apply": AUTO_APPLY,
        "requires_human_approval": REQUIRES_HUMAN_APPROVAL,
    }

    need = base_w + recent_w
    if len(vals) < need:
        signal["reason"] = "insufficient_data"
        signal["detail"] = f"有效 ICIR 样本 {len(vals)} < 窗口合计 {need}"
        return signal
    if len(vals) < int(cfg["min_baseline_samples"]) + int(cfg["min_recent_samples"]):
        signal["reason"] = "insufficient_data"
        signal["detail"] = "有效 ICIR 样本低于最小样本下限"
        return signal

    baseline = vals[-(base_w + recent_w):-recent_w]
    recent = vals[-recent_w:]
    if len(baseline) < int(cfg["min_baseline_samples"]):
        signal["reason"] = "insufficient_baseline"
        signal["detail"] = f"基线样本 {len(baseline)} < {cfg['min_baseline_samples']}"
        return signal
    if len(recent) < int(cfg["min_recent_samples"]):
        signal["reason"] = "insufficient_recent"
        signal["detail"] = f"近期样本 {len(recent)} < {cfg['min_recent_samples']}"
        return signal

    b_mean = _mean(baseline)
    r_mean = _mean(recent)
    delta = r_mean - b_mean
    abs_b = abs(b_mean)
    rel_drop = (b_mean - r_mean) / abs_b if abs_b > _EPS else None

    conds: list[str] = []
    if delta <= -float(cfg["icir_drop_abs"]) - _EPS:
        conds.append("icir_drop_absolute")
    if b_mean > _EPS and r_mean < b_mean * (1.0 - float(cfg["icir_drop_rel"])) - _EPS:
        conds.append("icir_drop_relative")
    if b_mean >= float(cfg["icir_floor"]) - _EPS and r_mean < float(cfg["icir_floor"]) - _EPS:
        conds.append("icir_floor_breach")
    if bool(cfg["sign_flip"]) and b_mean * r_mean < 0 and abs(delta) >= float(cfg["min_direction_abs"]):
        conds.append("sign_flip")

    signal.update({
        "baseline_mean_icir": round(b_mean, 10),
        "recent_mean_icir": round(r_mean, 10),
        "delta_icir": round(delta, 10),
        "relative_drop": None if rel_drop is None else round(rel_drop, 10),
        "n_baseline": len(baseline),
        "n_recent": len(recent),
        "trigger_conditions": conds,
        "triggered": bool(conds),
        "reason": "drift" if conds else "no_drift",
    })
    return signal


# ---------------------------------------------------------------------------
# E-3 样本外验证（D-5 walk-forward 接线）
# ---------------------------------------------------------------------------

def make_walk_forward_folds(
    n_samples: int,
    *,
    n_folds: int,
    is_window: int,
    oos_window: int,
    embargo: int,
) -> list[dict[str, int]]:
    """确定性 walk-forward 折划分（滚动 origin，含 embargo 隔离期）。

    每折：IS=[start, start+is_window)，embargo 跳过 H 期，OOS 紧随其后。
    start 在可容纳全部样本的范围内均匀取值（去重保序），结果可复跑。
    """
    if n_samples <= 0 or n_folds <= 0:
        return []
    max_start = n_samples - is_window - embargo - oos_window
    if max_start < 0:
        return []
    if n_folds == 1:
        starts = [0]
    else:
        starts = [round(i * max_start / (n_folds - 1)) for i in range(n_folds)]
    starts = sorted(set(max(0, min(s, max_start)) for s in starts))
    folds = []
    for k, s in enumerate(starts):
        is_start = s
        is_end = s + is_window
        oos_start = is_end + embargo
        oos_end = oos_start + oos_window
        folds.append({
            "fold": k,
            "is_start": is_start, "is_end": is_end,
            "embargo_start": is_end, "embargo_end": oos_start,
            "oos_start": oos_start, "oos_end": oos_end,
        })
    return folds


def walk_forward_oos(
    per_period_ic: Sequence[Any],
    *,
    holding_period_days: int,
    config: Mapping[str, Any] | None = None,
    factor: str | None = None,
) -> dict[str, Any]:
    """对 per-period IC 序列做 walk-forward 样本外验证（E-3 / D-5 接线）。

    返回 {passed, reasons, folds, summary, thresholds, config_sha256}。
    `passed` 仅决定「是否允许提示更新」，不构成 gate/admission 判定。
    """
    cfg = ensure_config_locked(config, reference=LOCKED_OOS_CONFIG, name="oos")
    if holding_period_days <= 0:
        raise ValueError("holding_period_days 必须为正（embargo 由 H 推导，禁手填）")
    embargo = int(cfg["embargo"]) if isinstance(cfg["embargo"], int) else int(holding_period_days)

    vals = _valid_values(per_period_ic)
    folds_plan = make_walk_forward_folds(
        len(vals),
        n_folds=int(cfg["n_folds"]),
        is_window=int(cfg["is_window"]),
        oos_window=int(cfg["oos_window"]),
        embargo=embargo,
    )

    folds: list[dict[str, Any]] = []
    for plan in folds_plan:
        is_v = vals[plan["is_start"]:plan["is_end"]]
        oos_v = vals[plan["oos_start"]:plan["oos_end"]]
        if len(is_v) < int(cfg["min_is_samples"]) or len(oos_v) < int(cfg["min_oos_samples"]):
            folds.append({**plan, "valid": False,
                          "reason": f"样本不足 is={len(is_v)} oos={len(oos_v)}"})
            continue
        is_icir = _icir(is_v)
        oos_icir = _icir(oos_v)
        if is_icir is None or oos_icir is None:
            folds.append({**plan, "valid": False, "reason": "ICIR 不可定义（常数序列）"})
            continue
        folds.append({
            **plan,
            "valid": True,
            "is_n": len(is_v), "oos_n": len(oos_v),
            "is_ic_mean": round(_mean(is_v), 10),
            "is_icir": round(is_icir, 10),
            "oos_ic_mean": round(_mean(oos_v), 10),
            "oos_icir": round(oos_icir, 10),
        })

    valid = [f for f in folds if f.get("valid")]
    reasons: list[str] = []
    if len(valid) < int(cfg["min_valid_folds"]):
        reasons.append(f"有效折 {len(valid)} < {cfg['min_valid_folds']}")
    if valid:
        mean_oos_ic = _mean([f["oos_ic_mean"] for f in valid])
        mean_oos_icir = _mean([f["oos_icir"] for f in valid])
        pos_ic_ratio = sum(1 for f in valid if f["oos_ic_mean"] > 0) / len(valid)
        pos_icir_ratio = sum(1 for f in valid if f["oos_icir"] > 0) / len(valid)
        if mean_oos_ic <= float(cfg["min_mean_oos_ic"]):
            reasons.append(f"平均 OOS IC {mean_oos_ic:.6f} <= {cfg['min_mean_oos_ic']}")
        if mean_oos_icir < float(cfg["min_mean_oos_icir"]) - _EPS:
            reasons.append(f"平均 OOS ICIR {mean_oos_icir:.6f} < {cfg['min_mean_oos_icir']}")
        if pos_ic_ratio < float(cfg["min_positive_ic_folds_ratio"]) - _EPS:
            reasons.append(f"OOS IC>0 折占比 {pos_ic_ratio:.2f} < {cfg['min_positive_ic_folds_ratio']}")
        if pos_icir_ratio < float(cfg["min_positive_icir_folds_ratio"]) - _EPS:
            reasons.append(f"OOS ICIR>0 折占比 {pos_icir_ratio:.2f} < {cfg['min_positive_icir_folds_ratio']}")
        summary = {
            "mean_oos_ic": round(mean_oos_ic, 10),
            "mean_oos_icir": round(mean_oos_icir, 10),
            "positive_ic_folds_ratio": round(pos_ic_ratio, 10),
            "positive_icir_folds_ratio": round(pos_icir_ratio, 10),
            "n_valid_folds": len(valid),
            "n_folds": len(folds),
        }
    else:
        summary = {"mean_oos_ic": None, "mean_oos_icir": None,
                   "positive_ic_folds_ratio": None, "positive_icir_folds_ratio": None,
                   "n_valid_folds": 0, "n_folds": len(folds)}

    return {
        "factor": factor,
        "holding_period_days": int(holding_period_days),
        "embargo_periods": embargo,
        "passed": not reasons,
        "reasons": reasons,
        "folds": folds,
        "summary": summary,
        "thresholds": dict(cfg),
        "config_sha256": config_fingerprint(cfg),
    }


def _icir(values: Sequence[float]) -> float | None:
    """ICIR = mean(IC)/std(IC, ddof=1)；与 src.factors.validation.icir 同口径。"""
    if len(values) < 2:
        return None
    m = _mean(values)
    var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    sd = math.sqrt(var)
    if sd <= _EPS:
        return None
    return m / sd


# ---------------------------------------------------------------------------
# E-2 再校准触发器
# ---------------------------------------------------------------------------

RecalibrationRunner = Callable[[dict[str, Any]], dict[str, Any]]
OosValidator = Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]


def trigger_recalibration(
    signal: Mapping[str, Any],
    *,
    recalibration_runner: RecalibrationRunner,
    oos_validator: OosValidator,
    parameter_dimension: str | None = None,
) -> dict[str, Any]:
    """漂移达阈值 → 调验证引擎重跑受影响因子/参数 → 产出再校准建议（E-2）。

    - 未触发漂移：不跑重校准，返回 skipped 记录；
    - 触发漂移：`recalibration_runner(signal)` 重跑受影响因子/参数，
      再由 `oos_validator(signal, recalibration)` 做 walk-forward 样本外验证（E-3）。
    - 结果只含建议字段，不含任何写参动作；提示由 `emit_recalibration_hint` 单独产出。
    """
    if parameter_dimension:
        sig = dict(signal)
        sig["parameter_dimension"] = parameter_dimension
    else:
        sig = dict(signal)

    record: dict[str, Any] = {
        "factor": sig.get("factor"),
        "parameter_dimension": sig.get("parameter_dimension"),
        "drift_triggered": bool(sig.get("triggered")),
        "trigger_conditions": list(sig.get("trigger_conditions") or []),
        "recalibration_triggered": False,
        "oos_passed": False,
        "hint_eligible": False,
        "hint_only": HINT_ONLY,
        "auto_apply": AUTO_APPLY,
        "requires_human_approval": REQUIRES_HUMAN_APPROVAL,
    }
    if not sig.get("triggered"):
        record["reason"] = "no_drift"
        return record

    recal = recalibration_runner(sig)
    if not isinstance(recal, dict):
        raise TypeError("recalibration_runner 必须返回 dict")
    oos = oos_validator(sig, recal)
    if not isinstance(oos, dict) or "passed" not in oos:
        raise OosValidationNotPassedError(
            "样本外验证结果缺失或格式非法（R2：未过样本外不得提示更新）")

    passed = bool(oos.get("passed"))
    recent = sig.get("recent_mean_icir")
    baseline = sig.get("baseline_mean_icir")
    floor = float((sig.get("thresholds") or LOCKED_DRIFT_CONFIG)["icir_floor"])

    if not passed:
        action = "SUGGESTION_WITHHELD_OOS_NOT_PASSED"
    elif recent is not None and baseline is not None and recent < baseline and recent < floor:
        action = "SUGGEST_REDUCE_OR_REMOVE_WEIGHT"
    elif recent is not None and baseline is not None and recent < baseline:
        action = "SUGGEST_RECALIBRATE_WEIGHT"
    elif recent is not None and baseline is not None and recent > baseline:
        action = "SUGGEST_RECALIBRATE_WEIGHT_UPWARD"
    else:
        action = "SUGGEST_RECALIBRATE_WEIGHT"

    suggested_value = {
        "suggested_icir_for_weighting": oos.get("summary", {}).get("mean_oos_icir"),
        "recent_mean_icir": recent,
        "baseline_mean_icir": baseline,
    }
    record.update({
        "recalibration_triggered": True,
        "recalibration": recal,
        "oos_validation": oos,
        "oos_passed": passed,
        "hint_eligible": passed,
        "suggested_action": action,
        "suggested_param": suggested_value,
        "applied": False,
        "reason": "recalibrated" if passed else "oos_not_passed",
    })
    return record


# ---------------------------------------------------------------------------
# E-4 仅提示：提示产物 + 自动写参锁死（R1 / R2）
# ---------------------------------------------------------------------------

def emit_recalibration_hint(
    recalibration: Mapping[str, Any],
    *,
    oos_result: Mapping[str, Any] | None = None,
    apply: bool = False,
    auto_apply: bool = False,
    approved_by: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """产出「参数再校准提示」（只提示不自动改参）。

    R2：未过样本外（或缺样本外结果）→ raise OosValidationNotPassedError；
    R1：`apply`/`auto_apply` 为真 → raise AutoApplyForbiddenError；
    即便人工 `approved_by` 存在，本模块也**不写参**，只把审批人记进提示。
    """
    if apply or auto_apply:
        raise AutoApplyForbiddenError(
            "R1：SL-DEV-053 仅提示不自动改参，任何自动写参/自动改参路径一律拒绝；"
            "参数变更须经人工审批后由人工流程落地，本模块无写参实现。")

    oos = dict(oos_result) if oos_result is not None else recalibration.get("oos_validation")
    if not isinstance(oos, Mapping) or not oos.get("passed"):
        raise OosValidationNotPassedError(
            "R2：再校准结果未过样本外验证（walk-forward），不得提示更新。"
            f"oos={None if oos is None else dict(oos).get('reasons')}")

    if recalibration.get("auto_apply") not in (False, None):
        raise AutoApplyForbiddenError("R1：recalibration 记录不得携带 auto_apply=True")
    if recalibration.get("hint_only") not in (True, None):
        raise AutoApplyForbiddenError("R1：recalibration 记录 hint_only 必须为 True")

    factor = recalibration.get("factor")
    action = recalibration.get("suggested_action")
    suggested = recalibration.get("suggested_param") or {}
    summary = oos.get("summary") or {}
    message = (
        f"[参数再校准提示·仅提示] 因子 {factor} 触发漂移"
        f"（{'/'.join(recalibration.get('trigger_conditions') or []) or 'n/a'}），"
        f"建议动作 {action}；OOS 平均 ICIR={summary.get('mean_oos_icir')}、"
        f"平均 IC={summary.get('mean_oos_ic')}，已过 walk-forward 样本外验证。"
        f"建议参数 {json.dumps(suggested, ensure_ascii=False, sort_keys=True)}。"
        "参数变更须人工审批后落地，本提示不自动改参。"
    )
    return {
        "prompt_type": "RECALIBRATION_HINT",
        "factor": factor,
        "parameter_dimension": recalibration.get("parameter_dimension"),
        "suggested_action": action,
        "suggested_param": suggested,
        "trigger_conditions": list(recalibration.get("trigger_conditions") or []),
        "oos_validation_summary": summary,
        "message": message,
        "applied": False,
        "auto_apply": AUTO_APPLY,
        "hint_only": HINT_ONLY,
        "requires_human_approval": REQUIRES_HUMAN_APPROVAL,
        "human_approval_recorded": approved_by if approved_by else None,
        "created_at": created_at,
    }


def apply_parameter_update(*_args: Any, **_kwargs: Any) -> None:
    """R1 锁死：本模块永不提供自动写参实现。调用即抛错。"""
    raise AutoApplyForbiddenError(
        "R1：SL-DEV-053 代码层无自动写参路径；参数更新只能以提示形式提交人工审批。")


def set_parameter(*_args: Any, **_kwargs: Any) -> None:
    """R1 锁死：别名入口同样拒绝。"""
    raise AutoApplyForbiddenError("R1：禁止 set_parameter；参数变更须人工审批。")


def write_parameter(*_args: Any, **_kwargs: Any) -> None:
    """R1 锁死：别名入口同样拒绝。"""
    raise AutoApplyForbiddenError("R1：禁止 write_parameter；参数变更须人工审批。")


# ---------------------------------------------------------------------------
# E-4 取证：源码无自动写参路径扫描（runner 调用；本模块不写文件）
# ---------------------------------------------------------------------------

def scan_source_for_auto_write(
    source_text: str,
    *,
    source_name: str = "<source>",
    exempt_try_except: Sequence[str] = (),
) -> list[str]:
    """AST + SQL 字面量扫描：返回发现的自动写参/写库路径（空列表 = 通过）。

    只扫 **Call 节点**与 SQL 字符串常量，不扫 def/注释（避免把拒绝入口误判为写路径）。

    `exempt_try_except`：显式允许「反例探针」——位于
    `try: ... except <这些异常>: ...` 块体内的调用不计违规（例如测试里故意调用
    `apply_parameter_update` 并断言其抛 AutoApplyForbiddenError）。默认空 = 严格扫描。
    """
    violations: list[str] = []
    try:
        tree = ast.parse(source_text)
    except SyntaxError as exc:  # pragma: no cover - 源码不可解析属异常输入
        raise ValueError(f"{source_name} 无法解析：{exc}") from exc

    exempt_ranges: list[tuple[int, int]] = []
    if exempt_try_except:
        want = set(exempt_try_except)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Try):
                continue
            catches = False
            for handler in node.handlers:
                htype = handler.type
                names: list[str] = []
                if isinstance(htype, ast.Name):
                    names = [htype.id]
                elif isinstance(htype, ast.Tuple):
                    names = [e.id for e in htype.elts if isinstance(e, ast.Name)]
                if want & set(names):
                    catches = True
                    break
            if catches:
                for stmt in node.body:
                    exempt_ranges.append((stmt.lineno, getattr(stmt, "end_lineno", stmt.lineno)))

    def _exempt(lineno: int) -> bool:
        return any(a <= lineno <= b for a, b in exempt_ranges)

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = None
            if isinstance(node.func, ast.Name):
                name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                name = node.func.attr
            if name in _FORBIDDEN_CALL_NAMES and not _exempt(node.lineno):
                violations.append(f"{source_name}:{node.lineno} 调用禁止的写参入口 {name}()")
            if name in {"execute", "executemany", "executescript"}:
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        for pat in _SQL_WRITE_PATTERNS:
                            if pat.search(arg.value):
                                violations.append(
                                    f"{source_name}:{node.lineno} {name}() 含写 SQL：{arg.value[:60]!r}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for pat in _SQL_WRITE_PATTERNS:
                if pat.search(node.value):
                    violations.append(
                        f"{source_name}:{getattr(node, 'lineno', '?')} 字面量含写 SQL：{node.value[:60]!r}")
    return violations
