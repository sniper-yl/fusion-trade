"""SL-DEV-072 C-2 dzjy_inst_net_30d 构造夹具 / 冻结 fail-closed / 结果键单测。"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from src.factors import c2_dzjy_inst as c2  # noqa: E402
import sldev072_c2_screen as screen_cli  # noqa: E402

REQUIRED_RESULT_KEYS = {
    "batch", "n_cells", "cell_id", "axis", "direction", "positive_equivalent",
    "flip_allowed", "horizon", "is_start", "is_end", "sample", "m_cum",
    "combo_layer_cells", "factor_cells", "m_batch", "m", "alpha_bonf",
    "alpha_sensitivity_ex84", "sensitivity_downgrade", "multiple_testing",
    "multiple_testing_diagnostics", "decay_curve", "oos_annotation", "gates",
    "gate_details", "bonferroni_pass", "passed", "rejected", "reject_reason",
    "metrics", "row", "rows", "freeze",
}


def _metrics(rows):
    per_date = c2.group_by_date(c2.aggregate_rows(rows))
    return c2.window_metrics(per_date, "2026-02-01")


def test_window_bounds_inclusive_endpoints_exclude_outside():
    lo, hi = c2.window_bounds("2026-02-01")
    assert (lo, hi) == ("2026-01-03", "2026-02-01")
    rows = [
        ("sh.600001", "2026-01-02", 40.0, "机构专用", "个人"),  # rb-30 排除
        ("sh.600001", "2026-01-03", 10.0, "机构专用", "个人"),  # rb-29 含
        ("sh.600001", "2026-02-01", 20.0, "机构专用", "个人"),  # rb 含
        ("sh.600001", "2026-02-02", 80.0, "机构专用", "个人"),  # rb+1 排除
    ]
    m = _metrics(rows)
    a = m["sh.600001"]
    assert a["rows"] == 2
    assert a["denominator"] == 30.0
    assert a["net"] == 30.0


def test_side_match_positive_negative_and_substring():
    rows = [
        ("sh.600010", "2026-01-15", 100.0, "机构专用", "个人"),
        ("sh.600010", "2026-01-15", 40.0, "个人", "机构专用"),
        ("sh.600010", "2026-01-16", 60.0,
         "中信建投证券股份有限公司北京商务中心区机构专用证券营业部", "营业部"),
        ("sh.600010", "2026-01-17", 500.0, "机构部", "个人"),
    ]
    m = _metrics(rows)
    vals = c2.factor_values(m)
    assert m["sh.600010"]["net"] == 120.0
    assert m["sh.600010"]["denominator"] == 700.0
    assert vals["sh.600010"] == pytest.approx(120.0 / 700.0)
    assert c2.has_inst_dept("中信建投证券股份有限公司北京商务中心区机构专用证券营业部")
    assert not c2.has_inst_dept("机构部")


def test_self_offset_excluded_from_numerator_not_denominator():
    rows = [
        ("sh.600020", "2026-01-15", 300.0, "机构专用", "机构专用"),
        ("sh.600020", "2026-01-16", 50.0, "机构专用", "个人"),
        ("sh.600021", "2026-01-15", 300.0, "机构专用", "机构专用"),
    ]
    m = _metrics(rows)
    vals = c2.factor_values(m)
    assert m["sh.600020"]["net"] == 50.0
    assert m["sh.600020"]["self_offset_rows"] == 1
    assert m["sh.600020"]["self_offset_amount"] == 300.0
    assert m["sh.600020"]["denominator"] == 350.0
    assert vals["sh.600020"] == pytest.approx(50.0 / 350.0)
    assert vals["sh.600021"] == pytest.approx(0.0)
    assert m["sh.600021"]["has_inst"] is True


def test_denominator_all_rows_and_empty_rule():
    rows = [
        ("sh.600030", "2026-01-15", 100.0, "机构专用", "个人"),
        ("sh.600030", "2026-01-15", 50.0, "个人", "个人"),
        ("sh.600030", "2026-01-16", 20.0, "个人", "机构专用"),
        ("sh.600031", "2026-01-15", 0.0, "机构专用", "个人"),  # 分母 0 排除
        ("sh.600040", "2026-01-15", 100.0, "个人", "个人"),  # 无机构专用排除
    ]
    m = _metrics(rows)
    vals = c2.factor_values(m)
    assert m["sh.600030"]["denominator"] == 170.0
    assert m["sh.600030"]["net"] == 80.0
    assert vals["sh.600030"] == pytest.approx(80.0 / 170.0)
    assert "sh.600031" not in vals
    assert "sh.600040" not in vals
    assert m["sh.600030"]["has_inst"] is True
    assert m["sh.600040"]["has_inst"] is False
    assert m["sh.600040"]["denominator"] == 100.0


def test_min_n_30_threshold():
    codes = [f"sh.{700000 + i:06d}" for i in range(30)]
    vals_29 = {c: 0.1 for c in codes[:29]}
    vals_30 = {c: 0.1 for c in codes}
    assert c2.apply_roster(vals_29, set(codes), min_n=30) is None
    enough = c2.apply_roster(vals_30, set(codes), min_n=30)
    assert enough is not None and len(enough) == 30


def test_direction_positive_positive_equivalent_not_flippable():
    assert c2.DIRECTION == "positive"
    assert c2.FLIP_ALLOWED is False
    assert c2.POSITIVE_EQUIVALENT == "F = dzjy_inst_net_30d"
    raw = {"sh.600001": 0.25, "sh.600002": -0.5}
    assert c2.positive_equivalent(raw) == raw
    old = c2.FLIP_ALLOWED
    try:
        c2.FLIP_ALLOWED = True
        with pytest.raises(RuntimeError):
            c2.positive_equivalent(raw)
    finally:
        c2.FLIP_ALLOWED = old


def test_verify_freeze_passes_and_wrong_param_fail_closed(tmp_path):
    good = SimpleNamespace(frozen_batch="SL2-C2-01", frozen_m_cum=728,
                           frozen_combo_cells=0, frozen_factor_cells=1,
                           frozen_m=729)
    meta = screen_cli.verify_c2_freeze(good)
    assert meta["m"] == 729 and meta["m_cum"] == 728
    bad = SimpleNamespace(frozen_batch="SL2-C2-01", frozen_m_cum=728,
                          frozen_combo_cells=0, frozen_factor_cells=1,
                          frozen_m=728)
    with pytest.raises(RuntimeError):
        screen_cli.verify_c2_freeze(bad)
    out_path = tmp_path / "should_not_exist.json"
    rc = screen_cli.main([
        "screen", "--frozen-batch", "SL2-C2-01", "--frozen-m-cum", "728",
        "--frozen-combo-cells", "0", "--frozen-factor-cells", "1",
        "--frozen-m", "728", "--json-out", str(out_path),
    ])
    assert rc == 2
    assert not out_path.exists()


def test_result_json_keys_complete_and_deterministic():
    meta = {
        "batch": "SL2-C2-01", "m_cum": 728, "combo_layer_cells": 0,
        "factor_cells": 1, "m_batch": 1, "m": 729,
        "alpha_bonf": screen_cli.ALPHA_BONF,
        "alpha_sensitivity_ex84": screen_cli.ALPHA_SENS_EX84,
        "frozen_doc": {"path": "doc", "md5": "d"},
        "roster": {"path": "roster", "md5": "r"},
        "ledger": {"path": "ledger", "md5": "l"},
    }
    row = {
        "factor_id": c2.FACTOR_ID, "direction": c2.DIRECTION, "horizon": 5,
        "periods": 10, "ic": 0.05, "rankic": 0.04, "icir_ann": 0.8,
        "t_eff": 2.1, "p_value": 0.01, "p_bonf": 7.0,
        "g5_ret_used": 0.001, "decay": 0.7, "monotonicity": 0.1,
        "corr_max": 0.2, "correlations": None, "pass_main": True,
        "pass_holm": True, "pass_bh": True, "sensitivity_downgrade": False,
        "reject_reason": "",
        "gates": {"G1": True, "G2": True, "G3": True, "G4": None,
                  "G5": True, "G6": True, "G7": True},
        "holm_bh_diagnostics": {"alpha_family": 0.05, "m": 729,
                                "sorted": []},
    }
    decay_curve = {
        "horizons": [1, 3, 5, 10, 20],
        "curve": [{"horizon": h, "periods": 10, "mean_ic": 0.05, "mean_rankic": 0.04}
                  for h in (1, 3, 5, 10, 20)],
        "stat_label": "open(t+1) -> open(t+1+h)",
        "validity_periods": 493, "validity_min_required": 186,
        "validity_pending": False,
        "oos_annotation": {"consumed_r3_count": False, "note": "同段 OOS 仅标注"},
    }
    res = screen_cli.assemble_result(
        meta, row, cs_stats={"periods": 10, "observations": 100},
        n_signal_dates=10, base_factor=1.0, n_rebs=204,
        universe_rows=1000, ctx_stat_dates=10, ctx_logs_total=0,
        ctx_dropped=0, ctx_executed=100, decay_curve=decay_curve,
    )
    assert REQUIRED_RESULT_KEYS.issubset(res.keys())
    assert res["m"] == 729 and res["m_cum"] == 728
    assert res["multiple_testing"]["sensitivity_disclosure_ex84"]["m"] == 645
    assert res["decay_curve"] is decay_curve
    assert res["oos_annotation"]["consumed_r3_count"] is False
    assert json.dumps(res, ensure_ascii=False, sort_keys=True) == json.dumps(
        screen_cli.assemble_result(
            meta, row, cs_stats={"periods": 10, "observations": 100},
            n_signal_dates=10, base_factor=1.0, n_rebs=204,
            universe_rows=1000, ctx_stat_dates=10, ctx_logs_total=0,
            ctx_dropped=0, ctx_executed=100, decay_curve=decay_curve,
        ), ensure_ascii=False, sort_keys=True)
