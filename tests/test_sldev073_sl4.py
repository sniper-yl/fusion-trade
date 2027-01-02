#!/usr/bin/env python3
"""SL-DEV-073 · SL-4 席位轴 screen 执行 单元测试。

覆盖：
- G-4 冻结指纹校验
- 事件集 caliber（≥60 events per factor）
- G1–G7 判定逻辑
- α 披露（m=731, α_Bonf 正确）
- 确定性（同参同码 → 同哈希）
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pytest
from scipy import stats

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from scripts.sldev073_sl4_screen import (
    ALPHA_BONF,
    ALPHA_SENSITIVITY_EX84,
    COMBO_LAYER_CELLS,
    DIRECTION,
    FLIP_ALLOWED,
    FROZEN_BATCH,
    FROZEN_M,
    FROZEN_M_BATCH,
    FROZEN_M_CUM,
    G4_FINGERPRINTS,
    G7_CORR_THRESHOLD,
    H,
    M_PRIME_EX84,
    MIN_EVENTS_PER_FACTOR,
    _evaluate_event_factor,
    _md5,
    _verify_fingerprints,
    _verify_ledger,
    _verify_roster,
)


# ── G-4 冻结指纹校验 ──────────────────────────────────────────────────

class TestG4Fingerprints:
    """G-4 冻结指纹校验：7 个文件的 MD5 必须与冻结件一致。"""

    def test_all_fingerprints_pass(self):
        results = _verify_fingerprints()
        assert len(results) == 7
        for r in results:
            assert r["ok"], f"{r['gid']} MD5 mismatch: {r.get('md5_actual')} != {r.get('md5_expected')}"

    def test_g4_1_frozen_doc(self):
        """G-4-1: 预注册冻结件"""
        fp = G4_FINGERPRINTS["G-4-1"]
        assert os.path.exists(fp["path"]), f"file not found: {fp['path']}"
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_2_roster_json(self):
        """G-4-2: 名册 JSON"""
        fp = G4_FINGERPRINTS["G-4-2"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_3_trials_ledger(self):
        """G-4-3: trials_ledger.json (trial_cells=729)"""
        fp = G4_FINGERPRINTS["G-4-3"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_4_de_delivery(self):
        """G-4-4: SL-DE-156 交付件"""
        fp = G4_FINGERPRINTS["G-4-4"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_5_factor_source(self):
        """G-4-5: sl4_lhb_seat.py 因子源码"""
        fp = G4_FINGERPRINTS["G-4-5"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_6_probe_script(self):
        """G-4-6: slde156 probe 脚本"""
        fp = G4_FINGERPRINTS["G-4-6"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]

    def test_g4_7_qa_report(self):
        """G-4-7: QA-173 复核报告"""
        fp = G4_FINGERPRINTS["G-4-7"]
        assert os.path.exists(fp["path"])
        assert _md5(fp["path"]) == fp["md5"]


# ── 名册与账本一致性 ──────────────────────────────────────────────

class TestRosterLedger:
    """名册 JSON 与 trials_ledger 一致性校验。"""

    def test_roster_all_ok(self):
        result = _verify_roster()
        assert result["all_ok"], f"roster checks failed: {result['checks']}"

    def test_roster_batch(self):
        result = _verify_roster()
        assert result["roster"]["batch"] == FROZEN_BATCH

    def test_roster_totals(self):
        result = _verify_roster()
        t = result["roster"]["totals"]
        assert t["m_cum"] == FROZEN_M_CUM
        assert t["m_batch"] == FROZEN_M_BATCH
        assert t["m"] == FROZEN_M
        assert t["combo_layer_cells"] == COMBO_LAYER_CELLS

    def test_ledger_trial_cells(self):
        result = _verify_ledger()
        assert result["ok"], f"trial_cells={result['trial_cells']} != {result['expected']}"
        assert result["trial_cells"] == 729


# ── α 披露 ──────────────────────────────────────────────────────

class TestAlphaDisclosure:
    """冻结参数 α 披露正确性。"""

    def test_alpha_bonf_value(self):
        """α_Bonf = 0.05 / 731"""
        expected = 0.05 / 731
        assert abs(ALPHA_BONF - expected) < 1e-15
        assert abs(ALPHA_BONF - 6.839945280437756e-05) < 1e-15

    def test_alpha_sensitivity_value(self):
        """α_sensitivity_ex84 = 0.05 / 647"""
        expected = 0.05 / 647
        assert abs(ALPHA_SENSITIVITY_EX84 - expected) < 1e-15
        assert abs(ALPHA_SENSITIVITY_EX84 - 7.727975270479135e-05) < 1e-15

    def test_m_value(self):
        assert FROZEN_M == 731

    def test_m_cum_value(self):
        assert FROZEN_M_CUM == 729

    def test_m_batch_value(self):
        assert FROZEN_M_BATCH == 2

    def test_m_prime_ex84(self):
        assert M_PRIME_EX84 == 647

    def test_direction_and_flip(self):
        assert DIRECTION == "positive"
        assert FLIP_ALLOWED is False

    def test_h_value(self):
        assert H == 5

    def test_g7_threshold(self):
        """SL-4 G7 阈值 = 0.8（非 SL-2 的 0.7）"""
        assert G7_CORR_THRESHOLD == 0.8

    def test_min_events(self):
        assert MIN_EVENTS_PER_FACTOR == 60


# ── G1–G7 判定逻辑 ──────────────────────────────────────────────

class TestGates:
    """G1–G7 + Bonferroni 判定逻辑（用合成数据）。"""

    @staticmethod
    def _make_synthetic(n=100, ic=0.05, seed=42):
        """生成合成事件数据。"""
        rng = np.random.RandomState(seed)
        f = rng.randn(n)
        noise = rng.randn(n)
        r = ic * f + (1 - ic) * noise
        fv = {f"code{i}|2025-01-{(i % 28)+1:02d}": float(f[i]) for i in range(n)}
        ret = {f"code{i}|2025-01-{(i % 28)+1:02d}": {"ret": float(r[i])} for i in range(n)}
        return fv, ret

    def test_g1_pass_with_positive_ic(self):
        """IC≥0.03 且 RankIC≥0.03 → G1 pass"""
        fv, ret = self._make_synthetic(n=200, ic=0.15, seed=1)
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G1"] is True

    def test_g1_fail_with_zero_ic(self):
        """IC≈0 → G1 fail"""
        fv, ret = self._make_synthetic(n=200, ic=0.0, seed=2)
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G1"] is False
        assert any("G1" in reason for reason in r["reasons"])

    def test_g5_pass_with_positive_return(self):
        """net_ret > 0 → G5 pass"""
        fv, ret = self._make_synthetic(n=200, ic=0.0, seed=3)
        # make all returns positive
        for k in ret:
            ret[k]["ret"] = abs(ret[k]["ret"]) + 0.01
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G5"] is True

    def test_g5_fail_with_negative_return(self):
        """net_ret ≤ 0 → G5 fail"""
        fv, ret = self._make_synthetic(n=200, ic=0.0, seed=4)
        for k in ret:
            ret[k]["ret"] = -abs(ret[k]["ret"]) - 0.01
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G5"] is False

    def test_g7_pass_with_low_correlation(self):
        """|corr| ≤ 0.8 → G7 pass"""
        fv, ret = self._make_synthetic(n=200, ic=0.1, seed=5)
        c1_c2 = {
            "zb_cnt_30d": {k: np.random.rand() for k in fv},
            "dzjy_inst_net_30d": {k: np.random.rand() for k in fv},
        }
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G7"] is True

    def test_g7_fail_with_high_correlation(self):
        """|corr| > 0.8 → G7 fail"""
        fv, ret = self._make_synthetic(n=200, ic=0.1, seed=6)
        # make C-1 perfectly correlated with factor
        c1_c2 = {
            "zb_cnt_30d": {k: v for k, v in fv.items()},
            "dzjy_inst_net_30d": {},
        }
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["G7"] is False
        assert any("G7" in reason for reason in r["reasons"])

    def test_bonferroni_alpha_disclosed(self):
        """Bonferroni α 正确披露在结果中"""
        fv, ret = self._make_synthetic(n=200, ic=0.1, seed=7)
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test_factor", fv, ret, c1_c2)
        assert r["alpha_bonf"] == ALPHA_BONF
        assert r["alpha_sensitivity_ex84"] == ALPHA_SENSITIVITY_EX84

    def test_empty_factor_values(self):
        """无事件 → 空行返回"""
        r = _evaluate_event_factor("test", {}, {}, {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}})
        assert r["n_events"] == 0
        assert r["all_pass"] is False

    def test_min_events_caliber(self):
        """事件集 ≥60 门槛"""
        # 59 events < 60 → should still evaluate but n_events < 60
        fv, ret = self._make_synthetic(n=59, ic=0.1, seed=8)
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r = _evaluate_event_factor("test", fv, ret, c1_c2)
        assert r["n_events"] == 59


# ── 确定性 ──────────────────────────────────────────────────────

class TestDeterminism:
    """同参同码 → 同哈希。"""

    def test_same_input_same_output(self):
        """相同输入 → 相同输出"""
        fv, ret = TestGates._make_synthetic(n=200, ic=0.1, seed=42)
        c1_c2 = {"zb_cnt_30d": {}, "dzjy_inst_net_30d": {}}
        r1 = _evaluate_event_factor("test", fv, ret, c1_c2)
        r2 = _evaluate_event_factor("test", fv, ret, c1_c2)
        # Results should be identical
        assert r1["IC"] == r2["IC"]
        assert r1["RankIC"] == r2["RankIC"]
        assert r1["all_pass"] == r2["all_pass"]

    def test_frozen_params_deterministic(self):
        """冻结参数是常量，不随运行改变"""
        assert FROZEN_BATCH == "SL2-SL4-01"
        assert FROZEN_M == 731
        assert FROZEN_M_CUM == 729
        # These are module-level constants, verify they don't change
        import scripts.sldev073_sl4_screen as mod
        assert mod.FROZEN_M == 731
        assert mod.ALPHA_BONF == 0.05 / 731


# ── screen_result.json 结构校验 ──────────────────────────────────

class TestScreenResult:
    """screen_result.json 输出结构校验（如果已生成）。"""

    @pytest.fixture
    def screen_result(self):
        path = os.path.join(_REPO_ROOT, "data", "sldev073", "screen_result.json")
        if not os.path.exists(path):
            pytest.skip("screen_result.json not found (run screen first)")
        with open(path) as f:
            return json.load(f)

    def test_frozen_params_in_output(self, screen_result):
        fp = screen_result["frozen_params"]
        assert fp["m_cum"] == 729
        assert fp["m_batch"] == 2
        assert fp["m"] == 731
        assert fp["combo_layer_cells"] == 0
        assert abs(fp["alpha_bonf"] - 6.839945280437756e-05) < 1e-15
        assert abs(fp["alpha_sensitivity_ex84"] - 7.727975270479135e-05) < 1e-15
        assert fp["direction"] == "positive"
        assert fp["flip_allowed"] is False

    def test_two_factor_results(self, screen_result):
        assert len(screen_result["factor_results"]) == 2
        fids = {r["factor_id"] for r in screen_result["factor_results"]}
        assert fids == {"lhb_inst_net_ratio", "lhb_hotseat_follow"}

    def test_each_factor_has_gates(self, screen_result):
        for r in screen_result["factor_results"]:
            for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7"):
                assert g in r, f"missing gate {g} in {r['factor_id']}"
            assert "pass_bonf" in r
            assert "alpha_bonf" in r
            assert "n_events" in r

    def test_min_events_per_factor(self, screen_result):
        for r in screen_result["factor_results"]:
            assert r["n_events"] >= MIN_EVENTS_PER_FACTOR, \
                f"{r['factor_id']}: n_events={r['n_events']} < {MIN_EVENTS_PER_FACTOR}"

    def test_g4_fingerprints_in_output(self, screen_result):
        fps = screen_result["g4_fingerprints"]
        assert len(fps) == 7
        assert all(fp["ok"] for fp in fps)

    def test_caliber_is_event_cohort(self, screen_result):
        assert screen_result["caliber"] == "event_cohort"
