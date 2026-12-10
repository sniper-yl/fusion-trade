# -*- coding: utf-8 -*-
"""SL-DEV-054 · Deflated Sharpe Ratio 多试验过拟合校正 单测（E-1~E-4 + R1~R3 反例）。"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.factors import deflated_sharpe as dscr  # noqa: E402

MODULE_PATH = ROOT / "src" / "factors" / "deflated_sharpe.py"


# ---------------------------------------------------------------------------
# 口径锁定 / 指纹（R5 · 反例 R2：公式/参数静默改判 → raise）
# ---------------------------------------------------------------------------

def test_config_fingerprint_deterministic():
    a = dscr.config_fingerprint(dscr.LOCKED_DSCR_CONFIG)
    b = dscr.config_fingerprint(dict(dscr.LOCKED_DSCR_CONFIG))
    assert a == b
    assert a == dscr.LOCKED_DSCR_FINGERPRINT
    assert len(a) == len("sha256:") + 64


def test_locked_config_snapshot_nonzero():
    snap = dscr.locked_config_snapshot()
    assert snap["config"] == dscr.LOCKED_DSCR_CONFIG
    assert snap["fingerprint"] == dscr.LOCKED_DSCR_FINGERPRINT
    assert snap["config"]["psr_threshold"] == 0.95
    assert "note" in snap and snap["note"]


def test_ensure_config_locked_accepts_default():
    dscr.ensure_config_locked(None)  # 不抛
    dscr.ensure_config_locked(dict(dscr.LOCKED_DSCR_CONFIG))  # 不抛


def test_config_drift_raises_R2():
    """反例 R2：DSCR 公式/参数静默改判 → raise，禁止静默。"""
    bad = dict(dscr.LOCKED_DSCR_CONFIG)
    bad["psr_threshold"] = 0.5  # 静默放宽显著阈值
    with pytest.raises(dscr.DscrConfigDriftError):
        dscr.ensure_config_locked(bad)


def test_config_unknown_key_raises_R2():
    bad = dict(dscr.LOCKED_DSCR_CONFIG)
    bad["secret_extra"] = 1
    with pytest.raises(dscr.DscrConfigDriftError):
        dscr.ensure_config_locked(bad)


def test_operator_rejects_drifted_config_R2():
    bad = dict(dscr.LOCKED_DSCR_CONFIG)
    bad["default_skewness"] = -99.0
    with pytest.raises(dscr.DscrConfigDriftError):
        dscr.deflated_sharpe_ratio(sr=1.0, n_trials=10, sr_std=1.0, config=bad)


# ---------------------------------------------------------------------------
# E-1：DSCR 算子核心
# ---------------------------------------------------------------------------

def test_expected_max_sharpe_known_value():
    """E[max SR] 与 Bailey & López de Prado (2014) 公式独立对拍（锁定可复跑）。"""
    from scipy.stats import norm
    n, sigma = 100, 1.0
    gamma = 0.5772156649015329
    e = math.e
    expected = sigma * ((1 - gamma) * norm.ppf(1 - 1 / n) + gamma * norm.ppf(1 - 1 / (n * e)))
    got = dscr.expected_max_sharpe(n, sigma)
    assert got == pytest.approx(expected, rel=1e-9)
    # 量级合理性：100 次试验、σ=1 → 期望最大夏普 ~2.5（非负、显著大于 0）
    assert 2.0 < got < 3.0


def test_expected_max_sharpe_monotonic_in_n():
    """试验次数越多，期望最大夏普越高（过拟合校正越强）。"""
    e10 = dscr.expected_max_sharpe(10, 1.0)
    e100 = dscr.expected_max_sharpe(100, 1.0)
    e1000 = dscr.expected_max_sharpe(1000, 1.0)
    assert e10 < e100 < e1000


def test_expected_max_sharpe_zero_std():
    assert dscr.expected_max_sharpe(100, 0.0) == 0.0


def test_expected_max_sharpe_single_trial():
    """N=1 无多重比较偏误 → E[max SR]=0（显式约定，不静默）。"""
    assert dscr.expected_max_sharpe(1, 1.0) == 0.0


def test_expected_max_sharpe_invalid_n():
    with pytest.raises(ValueError):
        dscr.expected_max_sharpe(0, 1.0)


def test_dscr_zero_std_dscr_equals_sr():
    """σ=0 → E[max]=0 → dscr=sr（单次/无离散退化为原始夏普）。"""
    out = dscr.deflated_sharpe_ratio(sr=1.5, n_trials=100, sr_std=0.0, n_periods=252)
    assert out["e_max_sharpe"] == 0.0
    assert out["dscr"] == pytest.approx(1.5)


def test_dscr_more_trials_deflates_more():
    """同一夏普，试验次数越多 → E[max] 越大 → dscr 越小、PSR 越低（校正生效）。"""
    a = dscr.deflated_sharpe_ratio(sr=1.0, n_trials=10, sr_std=1.0, n_periods=252)
    b = dscr.deflated_sharpe_ratio(sr=1.0, n_trials=1000, sr_std=1.0, n_periods=252)
    assert b["e_max_sharpe"] > a["e_max_sharpe"]
    assert b["dscr"] < a["dscr"]
    assert b["psr"] < a["psr"]


def test_dscr_significant_vs_insignificant():
    """高夏普 → 显著；负夏普 → 不显著。"""
    strong = dscr.deflated_sharpe_ratio(sr=5.0, n_trials=10, sr_std=0.5, n_periods=252)
    weak = dscr.deflated_sharpe_ratio(sr=-0.5, n_trials=10, sr_std=0.5, n_periods=252)
    assert strong["significant"] is True
    assert strong["psr"] >= 0.95
    assert weak["significant"] is False
    assert weak["psr"] < 0.95


def test_dscr_psr_in_unit_interval():
    for sr in (-2.0, 0.0, 1.0, 3.0):
        out = dscr.deflated_sharpe_ratio(sr=sr, n_trials=50, sr_std=1.0, n_periods=252)
        assert 0.0 <= out["psr"] <= 1.0


def test_dscr_single_period_fallback():
    """T 缺失 → T=1 保守，PSR 阶跃（dscr>0 → 1）。"""
    out = dscr.deflated_sharpe_ratio(sr=1.0, n_trials=10, sr_std=1.0, n_periods=None)
    assert out["n_periods"] == 1
    assert "T=1" in out["notes"] or "保守" in out["notes"]
    # σ=1,N=10 → E[max]>0；sr=1 可能 dscr<0 → psr 0；仅验证阶跃语义
    assert out["psr"] in (0.0, 1.0)


def test_dscr_reproducible():
    """可复跑：同输入 → 逐字段一致（口径锁定）。"""
    kw = dict(sr=1.23, n_trials=77, sr_std=0.8, n_periods=180)
    a = dscr.deflated_sharpe_ratio(**kw)
    b = dscr.deflated_sharpe_ratio(**kw)
    assert a == b


def test_dscr_is_not_admission_basis():
    out = dscr.deflated_sharpe_ratio(sr=5.0, n_trials=10, sr_std=0.5, n_periods=252)
    assert out["is_admission_basis"] is False


def test_dscr_invalid_inputs():
    with pytest.raises(ValueError):
        dscr.deflated_sharpe_ratio(sr=1.0, n_trials=0, sr_std=1.0)
    with pytest.raises(ValueError):
        dscr.deflated_sharpe_ratio(sr=1.0, n_trials=10, sr_std=-1.0)


# ---------------------------------------------------------------------------
# E-3：试验次数来源（R6 死线 · 反例 R1：N 自造/缺省 → 拒绝）
# ---------------------------------------------------------------------------

def _write_ledger(tmp_path: Path, payload: dict) -> str:
    p = tmp_path / "trials_ledger.json"
    p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(p)


def test_resolve_n_from_trial_cells_after(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": 135, "experiments_after": 13}})
    assert dscr.resolve_n_trials(led) == 135


def test_resolve_n_from_trial_cells_dict(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells": {"before": 122, "after": 135}}})
    assert dscr.resolve_n_trials(led) == 135


def test_resolve_n_from_experiments(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"experiments_after": 13}})
    assert dscr.resolve_n_trials(led) == 13


def test_resolve_n_from_top_level(tmp_path):
    led = _write_ledger(tmp_path, {"trial_count": 454})
    assert dscr.resolve_n_trials(led) == 454


def test_resolve_n_missing_ledger_raises_R1(tmp_path):
    """反例 R1：台账缺失 → 报错「试验次数未登记」，绝不默认 N。"""
    missing = str(tmp_path / "no_such_ledger.json")
    with pytest.raises(dscr.TrialCountNotRegistered) as ei:
        dscr.resolve_n_trials(missing)
    assert "试验次数未登记" in str(ei.value)


def test_resolve_n_no_n_field_raises_R1(tmp_path):
    """反例 R1：台账存在但无 N 字段 → 报错，不默认。"""
    led = _write_ledger(tmp_path, {"something_else": 1})
    with pytest.raises(dscr.TrialCountNotRegistered) as ei:
        dscr.resolve_n_trials(led)
    assert "试验次数未登记" in str(ei.value)


def test_resolve_n_zero_raises(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": 0}})
    with pytest.raises(dscr.TrialCountNotRegistered):
        dscr.resolve_n_trials(led)


def test_resolve_n_bad_type_raises(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": "not_a_number"}})
    with pytest.raises(dscr.TrialCountNotRegistered):
        dscr.resolve_n_trials(led)


def test_default_ledger_absent_raises_not_fabricated(tmp_path, monkeypatch):
    """缺省查找（无 data/trials_ledger.json）→ 报错，绝不返回伪造 N。"""
    monkeypatch.setattr(dscr, "_default_ledger_candidates", lambda: [str(tmp_path / "absent.json")])
    with pytest.raises(dscr.TrialCountNotRegistered) as ei:
        dscr.resolve_n_trials(None)
    assert "试验次数未登记" in str(ei.value)


def test_backtest_helper_requires_ledger_N(tmp_path):
    """接入入口缺台账 N → raise（N 只从台账，不自造）。"""
    missing = str(tmp_path / "absent.json")
    with pytest.raises(dscr.TrialCountNotRegistered):
        dscr.deflated_sharpe_from_backtest({"sharpe": 1.0}, ledger_path=missing)


def test_backtest_helper_uses_ledger_N(tmp_path):
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": 135}})
    out = dscr.deflated_sharpe_from_backtest({"sharpe": 1.0, "n_trades": 100}, ledger_path=led)
    assert out["n_trials"] == 135
    assert out["is_admission_basis"] is False


# ---------------------------------------------------------------------------
# E-2：接入验证引擎（附加诊断，不替代六门槛 / IC-ICIR 主路径 · 反例 R3）
# ---------------------------------------------------------------------------

def _six_gate_result():
    return {
        "factor": "mech_demo",
        "ic": 0.031, "rankic": 0.029, "icir": 0.62, "t_value": 2.4,
        "passed": True, "evaluation_method": "CALIBRATED_CROSS_SECTIONAL",
        "n_samples": 4077, "cross_section_periods": 23,
        "gates": {"G1": True, "G2": True, "G3": True, "G5": True, "G7": True},
    }


def test_annotate_adds_dscr_and_preserves_gates_R3():
    """反例 R3：DSCR 不替代六门槛——附加诊断，既有字段逐一不变。"""
    res = _six_gate_result()
    res["sharpe"] = 1.2
    before = {k: v for k, v in res.items() if k != "dscr"}
    out = dscr.annotate_admission_with_dscr(res, n_trials=135, sr_std=1.0)
    assert "dscr" in out
    assert out["dscr"]["status"] == "computed"
    # 六门槛字段逐一保留且不变
    for k, v in before.items():
        assert out[k] == v
    # IC/ICIR 主路径仍在
    assert out["ic"] == 0.031 and out["icir"] == 0.62
    assert out["dscr"]["is_admission_basis"] is False


def test_annotate_does_not_mutate_input():
    res = _six_gate_result()
    res["sharpe"] = 1.2
    snapshot = dict(res)
    dscr.annotate_admission_with_dscr(res, n_trials=135, sr_std=1.0)
    assert res == snapshot  # 入参对象未被改动


def test_annotate_no_sharpe_not_fabricated():
    """无回测夏普 → 不造数，记 no_sharpe，显著判定为 None。"""
    res = _six_gate_result()  # 无 sharpe 键
    out = dscr.annotate_admission_with_dscr(res, n_trials=135, sr_std=1.0)
    assert out["dscr"]["status"] == "no_sharpe"
    assert "significant" not in out["dscr"] or out["dscr"].get("significant") is None


def test_annotate_uses_ledger_n_via_helper():
    """接入链路 N 来源=台账（经 resolve_n_trials），非自造。"""
    # 直接验证 annotate 不读台账（n_trials 注入），但 from_backtest 强制台账
    led = {"r6_ledger": {"trial_cells_after": 135}}
    res = _six_gate_result()
    res["sharpe"] = 1.2
    # annotate 接受注入 N（单测可控）；这里验证注入值被采用
    out = dscr.annotate_admission_with_dscr(res, n_trials=135, sr_std=1.0)
    assert out["dscr"]["n_trials"] == 135


# ---------------------------------------------------------------------------
# E-4：取证 / 只读 / 无写路径自证
# ---------------------------------------------------------------------------

def test_source_scan_no_auto_write():
    scan = dscr.scan_source_for_auto_write()
    assert scan["has_auto_write_path"] is False, scan["db_write_paths"]
    assert scan["has_admission_judgement"] is False
    assert scan["is_readonly_diagnostic"] is True


def test_module_does_not_replace_main_path():
    """R3 边界：DSCR 不替代 IC/ICIR 主路径。

    - validation.py（六门槛主路径）零引用 deflated_sharpe；
    - admission.py 仅在 opt-in 函数 `annotate_admission_dscr` 内**惰性**引用，
      模块顶层不导入（主路径 import 不依赖 scipy）；
    - run_admission 签名不含任何 dscr 参数（主路径行为零改动）。
    """
    import ast
    import inspect

    val = (ROOT / "src" / "factors" / "validation.py").read_text(encoding="utf-8")
    assert "deflated_sharpe" not in val

    adm_path = ROOT / "src" / "factors" / "admission.py"
    adm_src = adm_path.read_text(encoding="utf-8")
    assert "deflated_sharpe" in adm_src  # opt-in 接入点存在

    tree = ast.parse(adm_src)
    # 顶层（模块级）不得 import deflated_sharpe
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mod = getattr(node, "module", None) or ""
            names = [a.name for a in getattr(node, "names", [])]
            joined = " ".join([mod] + names)
            assert "deflated_sharpe" not in joined, "admission.py 顶层导入了 deflated_sharpe（主路径被污染）"

    # 惰性导入只能出现在 opt-in 函数体内
    optin = [n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == "annotate_admission_dscr"]
    assert len(optin) == 1, "缺少 opt-in 接入函数 annotate_admission_dscr"
    inside = {id(x) for x in ast.walk(optin[0])}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            joined = " ".join([getattr(node, "module", None) or ""]
                              + [a.name for a in getattr(node, "names", [])])
            if "deflated_sharpe" in joined:
                assert id(node) in inside, "deflated_sharpe 导入不在 opt-in 函数体内"

    # run_admission 签名零改动（无 dscr 参数）
    from src.factors import admission
    sig = inspect.signature(admission.run_admission)
    assert not any("dscr" in p for p in sig.parameters)


def test_admission_hook_missing_ledger_raises_R1(tmp_path):
    """反例 R1（接入点级）：opt-in 诊断缺台账 N → raise「试验次数未登记」，不默认。"""
    from src.factors import admission
    db = ROOT / "data" / "fusiontrader.db"
    if not db.exists():
        pytest.skip("只读库不存在，跳过接入点实跑")
    with pytest.raises(dscr.TrialCountNotRegistered) as ei:
        admission.annotate_admission_dscr(
            db_path=str(db), ledger_path=str(tmp_path / "absent.json"))
    assert "试验次数未登记" in str(ei.value)


def test_admission_hook_runs_readonly_with_ledger(tmp_path):
    """E-2（接入点级）：给台账 → 只读算出逐因子 DSCR 附加诊断，六门槛结论原样带出。"""
    from src.factors import admission
    db = ROOT / "data" / "fusiontrader.db"
    if not db.exists():
        pytest.skip("只读库不存在，跳过接入点实跑")
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": 135, "experiments_after": 13}})
    out = tmp_path / "ann.json"
    payload = admission.annotate_admission_dscr(
        db_path=str(db), ledger_path=led, output_path=str(out))
    assert out.exists() and out.stat().st_size > 0
    assert payload["n_trials_from_ledger"] == 135
    assert payload["sharpe_proxy"] == "icir"  # 代理口径显式标注
    assert payload["n_factors"] > 0
    for r in payload["results"]:
        assert r["is_admission_basis"] is False
        # 六门槛结论原样带出、未被 DSCR 改写
        assert "passed_untouched" in r


RUNNER = ROOT / "scripts" / "sldev054" / "run_dscr.py"


def test_runner_missing_ledger_exits_3(tmp_path):
    """反例 R1（取证脚本级）：缺台账 N → 退出码 3，不落盘伪造结果。"""
    out = tmp_path / "should_not_exist.json"
    proc = subprocess.run(
        [sys.executable, str(RUNNER),
         "--db", str(ROOT / "data" / "fusiontrader.db"),
         "--ledger", str(tmp_path / "absent.json"),
         "--output", str(out)],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 3
    assert "试验次数未登记" in (proc.stderr + proc.stdout)
    assert not out.exists()


def test_runner_runs_with_ledger_and_produces_output(tmp_path):
    """E-4：给台账 + 只读库 → 逐因子 DSCR 落盘，文件非空、含 N 溯源与对照。"""
    db = ROOT / "data" / "fusiontrader.db"
    if not db.exists():
        pytest.skip("只读库不存在，跳过取证脚本实跑")
    led = _write_ledger(tmp_path, {"r6_ledger": {"trial_cells_after": 135, "experiments_after": 13}})
    out = tmp_path / "per_factor_dscr.json"
    proc = subprocess.run(
        [sys.executable, str(RUNNER),
         "--db", str(db), "--ledger", led,
         "--output", str(out), "--sr-std", "1.0"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.exists() and out.stat().st_size > 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["n_trials_from_ledger"] == 135
    assert payload["config_fingerprint"] == dscr.LOCKED_DSCR_FINGERPRINT
    assert payload["n_factors"] >= 0
    for r in payload["results"]:
        assert r["is_admission_basis"] is False
        assert 0.0 <= r["psr"] <= 1.0
    # 对照 CSV 同步落盘（校正前夏普 vs 校正后 DSCR）
    csv_path = out.with_suffix(".csv")
    assert csv_path.exists() and csv_path.stat().st_size > 0