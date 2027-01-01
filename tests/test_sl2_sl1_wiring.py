"""SL-DEV-069 段2 返工：SL-1 门槛/校正接线单测（不依赖生产库，mock 数据）。"""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.factors import validation, testing, cost_model, deflated_sharpe  # noqa: E402


# ---- G1 / G2 / G3 / G6 / G5 -------------------------------------------------
def test_g1_double_gate_no_abs():
    g = validation.evaluate_sl1_gates(ic=0.0361, rankic=-0.0011, icir_period=0.40,
                                      t_value=5.589, periods_per_year=12)
    assert g["G1"]["passed"] is False          # 异号 + RankIC<0.03 → G1 否决
    assert g["G2"]["passed"] is True           # 0.40*sqrt(12)=1.39 ≥0.5
    assert g["G3"]["passed"] is True           # 5.589 ≥2
    g2 = validation.evaluate_sl1_gates(ic=0.0357, rankic=0.0729, icir_period=0.2436,
                                       t_value=5.2406, horizon=5, periods_per_year=50)
    assert g2["G1"]["passed"] is True
    assert abs(g2["G2"]["value"] - 0.2436 * math.sqrt(50)) < 1e-6
    assert abs(g2["G2"]["value"] - 1.722) < 0.01
    assert abs(g2["G3"]["value"] - 5.2406 / math.sqrt(5)) < 1e-6
    assert abs(g2["G3"]["value"] - 2.34) < 0.01


def test_g2_annualized_icir():
    assert abs(validation.icir_annualized(0.2436, 50) - 1.722) < 0.01
    assert validation.icir_annualized(None, 50) is None


def test_g3_t_effective():
    assert abs(validation.t_effective(5.2406, 5) - 2.3437) < 0.001
    assert validation.t_effective(3.0, 1) == 3.0


def test_g5_net_return_monetary():
    net = validation.gate5_net_return(gross_ret=0.00698, turnover=0.10,
                                      cost_bps=cost_model.ROUNDTRIP_BPS_SLIP10)
    assert abs(net - (0.00698 - 0.10 * 30.2 / 10000)) < 1e-12
    assert cost_model.ROUNDTRIP_BPS_SLIP10 == 30.2
    assert cost_model.ROUNDTRIP_BPS_SLIP20 == 50.2


def test_flip_gate_rejects_opposite_sign():
    assert validation.flip_allowed(0.0361, -0.0011, econ_justified=True) is False
    assert validation.flip_allowed(-0.0308, -0.0440, econ_justified=True) is True
    assert validation.flip_allowed(-0.0308, -0.0440, econ_justified=False) is False
    flipped = validation.apply_flip([0.1, -0.2])
    assert list(flipped) == [-0.1, 0.2]


# ---- m = m_cum + m_batch / α_Bonf = 0.05/m / fail-closed --------------------
def _write_ledger(path, cells=170):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"r6_ledger": {"trial_cells": cells}}, fh)


def test_resolve_m_uses_ledger(tmp_path):
    lp = tmp_path / "ledger.json"
    _write_ledger(lp, 170)
    r = testing.resolve_m(6, ledger_path=str(lp), frozen_m_batch=6)
    assert r["m_cum"] == 170 and r["m_batch"] == 6 and r["m"] == 176
    assert abs(r["alpha_bonf"] - 0.05 / 176) < 1e-15
    r2 = deflated_sharpe.resolve_m_total(6, ledger_path=str(lp), frozen_m_batch=6)
    assert r2["m"] == 176 and abs(r2["alpha_bonf"] - 0.05 / 176) < 1e-15


def test_resolve_m_fail_closed_missing_ledger(tmp_path):
    with pytest.raises(testing.CorrectionInputError):
        testing.resolve_m(6, ledger_path=str(tmp_path / "nope.json"), frozen_m_batch=6)
    with pytest.raises(Exception):
        deflated_sharpe.resolve_m_total(6, ledger_path=str(tmp_path / "nope.json"),
                                        frozen_m_batch=6)


def test_resolve_m_fail_closed_no_prereg_or_over(tmp_path):
    lp = tmp_path / "ledger.json"
    _write_ledger(lp, 170)
    with pytest.raises(testing.CorrectionInputError):
        testing.resolve_m(None, ledger_path=str(lp))
    with pytest.raises(testing.CorrectionInputError):
        testing.resolve_m(999, ledger_path=str(lp), frozen_m_batch=10)
    with pytest.raises(testing.CorrectionInputError):
        testing.resolve_m(6, ledger_path=str(lp))


def test_bonferroni_holm_bh():
    assert testing.bonferroni_sl1(0.0001, 170) is True
    assert testing.bonferroni_sl1(0.01, 170) is False
    assert testing.holm([0.001, 0.5, 0.6])[0] is True
    assert testing.bh([0.001, 0.5, 0.6])[0] is True
