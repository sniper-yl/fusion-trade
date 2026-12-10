# -*- coding: utf-8 -*-
"""SL-DEV-053 · 参数漂移检测 → 再校准闭环 单测（E-1~E-4 + R1~R3 反例）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.selection import drift_recalibration as dr  # noqa: E402

MODULE_PATH = ROOT / "src" / "selection" / "drift_recalibration.py"
RUNNER_PATH = ROOT / "scripts" / "sldev053" / "run_drift_recalibration.py"


def _series(baseline: float, recent: float, n_base: int = 60, n_recent: int = 20):
    return [baseline] * n_base + [recent] * n_recent


def _oos_pass():
    return {
        "passed": True,
        "reasons": [],
        "summary": {"mean_oos_ic": 0.03, "mean_oos_icir": 1.5,
                    "positive_ic_folds_ratio": 1.0, "positive_icir_folds_ratio": 1.0,
                    "n_valid_folds": 3, "n_folds": 3},
    }


def _recal_dict(factor="F1"):
    return {
        "factor": factor,
        "holding_period": "h5",
        "validation_engine": "unit-test-fake",
        "engine_ic": 0.02,
        "engine_icir": 0.8,
        "hint_only": True,
        "auto_apply": False,
        "requires_human_approval": True,
    }


# ---------------------------------------------------------------------------
# 口径锁定 / 指纹（R3、R5）
# ---------------------------------------------------------------------------

def test_config_fingerprint_deterministic():
    a = dr.config_fingerprint(dr.LOCKED_DRIFT_CONFIG)
    b = dr.config_fingerprint(dict(dr.LOCKED_DRIFT_CONFIG))
    assert a == b
    assert len(a) == 64


def test_locked_config_snapshot_nonzero():
    snap = dr.locked_config_snapshot()
    assert snap["drift_config_sha256"] == dr.config_fingerprint(dr.LOCKED_DRIFT_CONFIG)
    assert snap["oos_config_sha256"] == dr.config_fingerprint(dr.LOCKED_OOS_CONFIG)
    assert snap["hint_only"] is True and snap["auto_apply"] is False


def test_r3_tampered_config_raises():
    for key, bad in (("icir_drop_abs", 0.99), ("baseline_window", 30),
                     ("recent_window", 10), ("icir_floor", 0.0)):
        cfg = dict(dr.LOCKED_DRIFT_CONFIG)
        cfg[key] = bad
        with pytest.raises(dr.DriftConfigDriftError):
            dr.ensure_config_locked(cfg)


def test_r3_unknown_key_raises():
    cfg = dict(dr.LOCKED_DRIFT_CONFIG)
    cfg["new_threshold"] = 1
    with pytest.raises(dr.DriftConfigDriftError):
        dr.ensure_config_locked(cfg)


def test_r3_detect_drift_with_tampered_config_raises():
    with pytest.raises(dr.DriftConfigDriftError):
        dr.detect_drift(_series(0.6, 0.2), factor="F",
                        config={**dr.LOCKED_DRIFT_CONFIG, "recent_window": 5})


def test_r3_oos_config_tampered_raises():
    cfg = dict(dr.LOCKED_OOS_CONFIG)
    cfg["min_mean_oos_icir"] = -99
    with pytest.raises(dr.DriftConfigDriftError):
        dr.walk_forward_oos([0.01, 0.02] * 200, holding_period_days=5, config=cfg)


# ---------------------------------------------------------------------------
# E-1 漂移检测
# ---------------------------------------------------------------------------

def test_e1_insufficient_data_is_honest():
    sig = dr.detect_drift([0.5] * 50, factor="F")
    assert sig["triggered"] is False
    assert sig["reason"] == "insufficient_data"
    assert sig["factor"] == "F"


def test_e1_no_drift():
    sig = dr.detect_drift(_series(0.50, 0.49), factor="F", parameter_dimension="factor_weight")
    assert sig["triggered"] is False
    assert sig["trigger_conditions"] == []
    assert sig["parameter_dimension"] == "factor_weight"
    assert sig["hint_only"] is True and sig["auto_apply"] is False


def test_e1_absolute_drop_triggers():
    sig = dr.detect_drift(_series(0.60, 0.29), factor="F")
    assert sig["triggered"] is True
    assert "icir_drop_absolute" in sig["trigger_conditions"]
    assert sig["delta_icir"] < -dr.LOCKED_DRIFT_CONFIG["icir_drop_abs"]


def test_e1_floor_breach_triggers():
    sig = dr.detect_drift(_series(0.25, 0.15), factor="F")
    assert sig["triggered"] is True
    assert "icir_floor_breach" in sig["trigger_conditions"]


def test_e1_sign_flip_triggers():
    sig = dr.detect_drift(_series(0.05, -0.05), factor="F")
    assert sig["triggered"] is True
    assert "sign_flip" in sig["trigger_conditions"]


def test_e1_output_carries_locked_thresholds_and_windows():
    sig = dr.detect_drift(_series(0.6, 0.3), factor="F", as_of="2026-11-06")
    assert sig["thresholds"] == dr.LOCKED_DRIFT_CONFIG
    assert sig["baseline_window"] == 60 and sig["recent_window"] == 20
    assert sig["config_sha256"] == dr.config_fingerprint(dr.LOCKED_DRIFT_CONFIG)


def test_e1_reproducible():
    s = _series(0.6, 0.3)
    assert dr.detect_drift(s, factor="F", as_of="2026-11-06") == \
        dr.detect_drift(s, factor="F", as_of="2026-11-06")


# ---------------------------------------------------------------------------
# E-3 walk-forward 样本外
# ---------------------------------------------------------------------------

def test_walk_forward_folds_no_leakage():
    folds = dr.make_walk_forward_folds(400, n_folds=3, is_window=60,
                                       oos_window=20, embargo=5)
    assert len(folds) == 3
    for f in folds:
        assert f["oos_start"] == f["is_end"] + 5
        assert f["is_end"] <= f["oos_start"]
    assert folds == dr.make_walk_forward_folds(400, n_folds=3, is_window=60,
                                               oos_window=20, embargo=5)


def test_walk_forward_oos_pass_and_fail():
    good = [0.05 if i % 2 == 0 else 0.02 for i in range(400)]
    bad = [0.05 if i % 2 == 0 else -0.05 for i in range(400)]
    ok = dr.walk_forward_oos(good, holding_period_days=5, factor="G")
    ng = dr.walk_forward_oos(bad, holding_period_days=5, factor="B")
    assert ok["passed"] is True
    assert ok["summary"]["n_valid_folds"] >= 2
    assert ng["passed"] is False
    assert ng["reasons"]


def test_walk_forward_requires_positive_holding_period():
    with pytest.raises(ValueError):
        dr.walk_forward_oos([0.1] * 200, holding_period_days=0)


def test_walk_forward_embargo_equals_holding_period():
    out = dr.walk_forward_oos([0.05, 0.01] * 200, holding_period_days=20)
    assert out["embargo_periods"] == 20


# ---------------------------------------------------------------------------
# E-2 再校准触发
# ---------------------------------------------------------------------------

def test_e2_no_drift_skips_recalibration():
    called = []
    sig = dr.detect_drift(_series(0.5, 0.5), factor="F")
    rec = dr.trigger_recalibration(
        sig,
        recalibration_runner=lambda s: called.append("r") or {},
        oos_validator=lambda s, r: called.append("o") or {})
    assert called == []
    assert rec["recalibration_triggered"] is False
    assert rec["reason"] == "no_drift"


def test_e2_drift_triggers_recalibration_and_oos():
    called = []
    sig = dr.detect_drift(_series(0.6, 0.2), factor="F")

    def runner(s):
        called.append(("recal", s["factor"]))
        return _recal_dict(s["factor"])

    def oos(s, r):
        called.append(("oos", r["factor"]))
        return _oos_pass()

    rec = dr.trigger_recalibration(sig, recalibration_runner=runner, oos_validator=oos)
    assert called == [("recal", "F"), ("oos", "F")]
    assert rec["recalibration_triggered"] is True
    assert rec["oos_passed"] is True and rec["hint_eligible"] is True
    assert rec["suggested_action"].startswith("SUGGEST_")
    assert rec["applied"] is False and rec["auto_apply"] is False


def test_e2_oos_failure_withholds_update_suggestion():
    sig = dr.detect_drift(_series(0.6, 0.2), factor="F")
    rec = dr.trigger_recalibration(
        sig,
        recalibration_runner=lambda s: _recal_dict(s["factor"]),
        oos_validator=lambda s, r: {"passed": False, "reasons": ["OOS IC<=0"], "summary": {}})
    assert rec["hint_eligible"] is False
    assert rec["suggested_action"] == "SUGGESTION_WITHHELD_OOS_NOT_PASSED"
    assert rec["applied"] is False


# ---------------------------------------------------------------------------
# E-4 / R2 仅提示不自动改参
# ---------------------------------------------------------------------------

def test_r1_rejector_entries_raise():
    with pytest.raises(dr.AutoApplyForbiddenError):
        dr.apply_parameter_update("F", 0.1)
    with pytest.raises(dr.AutoApplyForbiddenError):
        dr.set_parameter("F", 0.1)
    with pytest.raises(dr.AutoApplyForbiddenError):
        dr.write_parameter("F", 0.1)


def test_r1_emit_with_apply_flag_raises():
    with pytest.raises(dr.AutoApplyForbiddenError):
        dr.emit_recalibration_hint({"factor": "F"}, oos_result=_oos_pass(), apply=True)
    with pytest.raises(dr.AutoApplyForbiddenError):
        dr.emit_recalibration_hint({"factor": "F"}, oos_result=_oos_pass(), auto_apply=True)


def test_r2_emit_without_oos_raises():
    with pytest.raises(dr.OosValidationNotPassedError):
        dr.emit_recalibration_hint({"factor": "F", "suggested_action": "x"})


def test_r2_emit_with_failed_oos_raises():
    with pytest.raises(dr.OosValidationNotPassedError):
        dr.emit_recalibration_hint({"factor": "F"}, oos_result={"passed": False, "reasons": ["x"]})


def test_e4_emit_hint_flags_and_message():
    rec = dr.trigger_recalibration(
        dr.detect_drift(_series(0.6, 0.2), factor="F"),
        recalibration_runner=lambda s: _recal_dict("F"),
        oos_validator=lambda s, r: _oos_pass())
    hint = dr.emit_recalibration_hint(
        {**_recal_dict("F"),
         "parameter_dimension": "factor_weight",
         "trigger_conditions": ["icir_drop_absolute"],
         "suggested_action": rec["suggested_action"],
         "suggested_param": rec["suggested_param"]},
        oos_result=rec["oos_validation"],
        created_at="2026-12-10T00:00:00Z")
    assert hint["prompt_type"] == "RECALIBRATION_HINT"
    assert hint["applied"] is False
    assert hint["auto_apply"] is False
    assert hint["hint_only"] is True
    assert hint["requires_human_approval"] is True
    assert "不自动改参" in hint["message"]
    assert json.dumps(hint, ensure_ascii=False)


def test_e4_module_has_no_write_path():
    src = MODULE_PATH.read_text(encoding="utf-8")
    assert dr.scan_source_for_auto_write(src) == []
    assert "import sqlite3" not in src
    # 模块本身不含写 SQL / 写库连接
    tree_src = src.lower()
    for bad in ("insert into", "update ", "delete from", "alter table"):
        assert bad not in tree_src.replace("update/insert", "")


def test_e4_runner_has_no_write_path_with_probe_exemption():
    src = RUNNER_PATH.read_text(encoding="utf-8")
    assert dr.scan_source_for_auto_write(
        src, exempt_try_except=("AutoApplyForbiddenError",)) == []


def test_e4_scan_detects_artificial_write_paths():
    bad = (
        "def f(conn):\n"
        "    conn.execute('UPDATE factor_weight SET w=1')\n"
        "def g():\n"
        "    apply_parameter_update('F', 1)\n"
    )
    v = dr.scan_source_for_auto_write(bad)
    assert any("写 SQL" in x for x in v)
    assert any("apply_parameter_update" in x for x in v)


def test_e4_scan_probe_exemption_only_inside_caught_try():
    src = (
        "try:\n"
        "    apply_parameter_update('F', 1)\n"
        "except AutoApplyForbiddenError:\n"
        "    pass\n"
        "apply_parameter_update('F', 2)\n"
    )
    v = dr.scan_source_for_auto_write(src, exempt_try_except=("AutoApplyForbiddenError",))
    assert len(v) == 1
    assert "行" in v[0] or ":" in v[0]
