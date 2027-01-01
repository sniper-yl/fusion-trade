"""SL-DEV-071 C-1 zb_cnt_30d 构造夹具 / 冻结 fail-closed / 结果键单测。"""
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

from src.factors import c1_zhaaban as c1  # noqa: E402
import sldev071_c1_screen as screen_cli  # noqa: E402

REQUIRED_RESULT_KEYS = {
    "batch", "n_cells", "cell_id", "axis", "direction", "flip_allowed",
    "horizon", "is_start", "is_end", "sample", "m_cum", "combo_layer_cells",
    "factor_cells", "m_batch", "m", "alpha_bonf", "alpha_sensitivity_ex84",
    "sensitivity_downgrade", "gates", "gate_details", "bonferroni_pass",
    "passed", "rejected", "metrics", "row", "rows",
}


def test_dedupe_same_code_same_day_counts_once():
    events = [
        ("sh.600001", "2026-01-10"),
        ("sh.600001", "2026-01-10"),
        ("sh.600001", "2026-01-11"),
    ]
    assert c1.count_in_window(events, "2026-01-12") == {"sh.600001": 2}


def test_window_bounds_inclusive_endpoints_exclude_outside():
    assert c1.window_bounds("2026-01-30") == ("2026-01-01", "2026-01-30")
    events = [
        ("sh.600001", "2025-12-31"),
        ("sh.600001", "2026-01-01"),
        ("sh.600001", "2026-01-30"),
        ("sh.600001", "2026-01-31"),
    ]
    assert c1.count_in_window(events, "2026-01-30") == {"sh.600001": 2}


def test_no_event_stock_excluded_not_zero_filled():
    kept = c1.apply_roster({"sh.600001": 1}, {"sh.600001", "sh.600002"}, min_n=1)
    assert kept == {"sh.600001": 1}
    assert "sh.600002" not in kept


def test_min_n_30_threshold():
    roster = {f"sh.{700000 + i:06d}" for i in range(30)}
    ev29 = [(f"sh.{700000 + i:06d}", "2026-02-01") for i in range(29)]
    assert c1.apply_roster(c1.count_in_window(ev29, "2026-02-01"),
                           roster, min_n=30) is None
    ev30 = ev29 + [("sh.700029", "2026-02-01")]
    kept = c1.apply_roster(c1.count_in_window(ev30, "2026-02-01"),
                           roster, min_n=30)
    assert kept is not None and len(kept) == 30


def test_direction_negative_positive_equivalent_not_flippable():
    assert c1.DIRECTION == "negative"
    assert c1.FLIP_ALLOWED is False
    assert c1.POSITIVE_EQUIVALENT == "F = -zb_cnt_30d"
    raw = {"sh.600001": 3, "sh.600002": 1}
    assert c1.positive_equivalent(raw) == {"sh.600001": -3.0, "sh.600002": -1.0}


def test_frozen_m_728_and_wrong_param_fail_closed(tmp_path):
    meta = screen_cli.verify_c1_freeze()
    assert meta["batch"] == "SL2-C1-01"
    assert meta["m_cum"] == 643
    assert meta["combo_layer_cells"] == 84
    assert meta["factor_cells"] == 1
    assert meta["m_batch"] == 85
    assert meta["m"] == 728
    assert abs(meta["alpha_bonf"] - 0.05 / 728) < 1e-18
    assert abs(meta["alpha_sensitivity_ex84"] - 0.05 / 644) < 1e-18

    bad = SimpleNamespace(
        frozen_batch="SL2-C1-01", frozen_m_cum=643, frozen_combo_cells=84,
        frozen_factor_cells=1, frozen_m=727,
        json_out=str(tmp_path / "x.json"), csv_out=str(tmp_path / "x.csv"),
        md_out=str(tmp_path / "x.md"),
    )
    with pytest.raises(RuntimeError):
        screen_cli.verify_c1_freeze(bad)
    assert screen_cli.cmd_screen(bad) == 2
    assert not (tmp_path / "x.json").exists()
    assert not (tmp_path / "x.csv").exists()
    assert not (tmp_path / "x.md").exists()


def test_missing_frozen_param_fail_closed(tmp_path):
    missing = SimpleNamespace(
        frozen_batch="SL2-C1-01", frozen_m_cum=None, frozen_combo_cells=84,
        frozen_factor_cells=1, frozen_m=None,
        json_out=str(tmp_path / "y.json"), csv_out=str(tmp_path / "y.csv"),
        md_out=str(tmp_path / "y.md"),
    )
    assert screen_cli.cmd_screen(missing) == 2
    assert not (tmp_path / "y.json").exists()


def test_result_json_keys_complete():
    row = {
        "factor_id": "zb_cnt_30d", "direction": "negative", "horizon": 5,
        "periods": 400, "ic": 0.01, "rankic": 0.01, "icir_ann": 0.2,
        "t_eff": 1.0, "p_value": 0.3, "pass_main": False,
        "sensitivity_downgrade": False, "passed": False,
        "reject_reason": "G1 否决（IC/RankIC<0.03）",
        "gates": {"G1": False, "G2": False, "G3": False, "G4": None,
                  "G5": False, "G6": False, "G7": True},
        "monotonicity": 0.1, "corr_max": 0.1, "decay": 0.4,
        "g5_ret_used": -0.01, "sample_in": 100, "sample_out_excluded": 0,
        "alpha_sensitivity_254": 0.05 / 644,
    }
    meta = screen_cli.verify_c1_freeze()
    res = screen_cli.assemble_result(
        meta, row, cs_stats={"observations": 1000, "dates_dropped_min_n": 2,
                             "zero_event_excluded": 500},
        n_signal_dates=400, base_factor=6.0, n_rebs=32,
        universe_rows=10000, ctx_stat_dates=400, ctx_logs_total=0,
        ctx_dropped=0, ctx_executed=1000,
    )
    assert REQUIRED_RESULT_KEYS.issubset(res.keys())
    assert res["batch"] == "SL2-C1-01" and res["n_cells"] == 1
    assert res["cell_id"] == "zb_cnt_30d"
    assert res["direction"] == "negative" and res["flip_allowed"] is False
    assert res["m"] == 728 and res["m_batch"] == 85
    assert "G4" in res["gates"] and "G7" in res["gates"]
    assert {"ic", "rankic", "icir_ann", "t_eff", "p_bonf"}.issubset(res["metrics"])
    # 同一输入两次装配字节一致（确定性）
    res2 = screen_cli.assemble_result(
        meta, row, cs_stats={"observations": 1000, "dates_dropped_min_n": 2,
                             "zero_event_excluded": 500},
        n_signal_dates=400, base_factor=6.0, n_rebs=32,
        universe_rows=10000, ctx_stat_dates=400, ctx_logs_total=0,
        ctx_dropped=0, ctx_executed=1000,
    )
    import json
    a = json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True)
    b = json.dumps(res2, ensure_ascii=False, indent=2, sort_keys=True)
    assert a == b