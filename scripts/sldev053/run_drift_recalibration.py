#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DEV-053 · 参数漂移检测 → 再校准闭环 · 可复跑取证脚本（策略线）。

闭环（仅提示不自动改参）：
  E-1 全 factor_cube 因子按 h5 持有期重算滚动 ICIR → `detect_drift` 产出漂移信号；
  E-2 漂移达阈值 → `trigger_recalibration` 调 `src.factors.validation.
      validate_factor_cross_sectional`（验证引擎）重跑受影响因子，产出再校准建议；
  E-3 再校准结果 → `walk_forward_oos`（D-5 walk-forward，embargo=H）样本外验证，
      未过 → 不得提示更新；
  E-4 通过 → `emit_recalibration_hint` 只产提示/建议（applied=False, auto_apply=False）。

只读：所有 DB 访问用 `file:...?mode=ro&query_only=1`；本脚本只写 `data/sldev053/` 取证。
`data/` 不入 git（`.gitignore /data/`）。

用法：
  python scripts/sldev053/run_drift_recalibration.py                 # 全 454 因子（8 进程）
  python scripts/sldev053/run_drift_recalibration.py --max-factors 20 --workers 4
  python scripts/sldev053/run_drift_recalibration.py --out-dir data/sldev053
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts" / "dsde159") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts" / "dsde159"))

import rolling_icir_pipeline as ricp  # noqa: E402
from src.factors.validation import validate_factor_cross_sectional  # noqa: E402
from src.selection.drift_recalibration import (  # noqa: E402
    AutoApplyForbiddenError,
    DriftConfigDriftError,
    LOCKED_DRIFT_CONFIG,
    LOCKED_OOS_CONFIG,
    OosValidationNotPassedError,
    apply_parameter_update,
    detect_drift,
    emit_recalibration_hint,
    ensure_config_locked,
    locked_config_snapshot,
    scan_source_for_auto_write,
    trigger_recalibration,
    walk_forward_oos,
)
from src.selection.window_end_caliber import holding_period_days  # noqa: E402

DB = ROOT / "data" / "fusiontrader.db"
OUT_DEFAULT = ROOT / "data" / "sldev053"
HOLDING_PERIOD = "h5"   # 全因子统一 h5 口径（不混合 h20，SL-AR-009 双口径纪律）
MODULE_PATH = ROOT / "src" / "selection" / "drift_recalibration.py"
RUNNER_PATH = Path(__file__).resolve()

ASOF_MAX = ricp.ASOF_MAX  # 2026-11-06 OOS 封存线（不越界、不触 OOS 一次性判定权）


# ---------------------------------------------------------------------------
# 数据适配（只读；所有连接 mode=ro&query_only=1）
# ---------------------------------------------------------------------------

def _ro_conn():
    return sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)


def load_calendar_and_dates():
    conn = _ro_conn()
    try:
        cal = [r[0] for r in conn.execute(
            "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
        ds = ricp.decision_dates(conn)
    finally:
        conn.close()
    cal = [d for d in cal if d <= ASOF_MAX]
    return cal, ds


def build_periods(factor: str, H: int):
    """为验证引擎构造 [(factor_series, fwd_series)]（index=股票代码，便于换手对齐）。"""
    meta = ricp.load_meta()
    pool = meta["factor_pool"]
    if factor not in pool:
        raise KeyError(f"因子 {factor} 不在 factor_cube factor_pool")
    fi = pool.index(factor)
    codes = meta["codes_union"]
    reb = meta["reb_list"]
    fwd = ricp.load_fwd(H)
    cube = np.load(ricp.CUBE, mmap_mode="r", allow_pickle=False)
    mat = np.asarray(cube[fi])
    periods = []
    for pi in range(len(reb)):
        f = pd.Series(mat[pi], index=codes, dtype=float)
        r = pd.Series(fwd[pi], index=codes, dtype=float)
        mask = f.notna() & r.notna()
        periods.append((f[mask], r[mask]))
    del mat, cube
    return periods


def build_rolling_series(factor: str, H: int, cal_idx, cal_list, ds):
    """滚动 ICIR 序列（复用 dsde159 precompute_ic + rolling_for_D，口径不另写）。"""
    meta = ricp.load_meta()
    per_period = ricp.precompute_ic(
        meta, {"factor": factor, "holding_period": HOLDING_PERIOD, "H": H}, H)
    series = []
    for D in ds:
        r = ricp.rolling_for_D(per_period, H, cal_idx, cal_list, D)
        if r is None:
            continue
        series.append({
            "D": D,
            "icir": r["icir"],
            "T_last_closed": r["T_last_closed"],
            "window_end": r["window_end"],
            "n_closed_periods": r["n_closed_periods"],
        })
    return per_period, series


def recalibration_runner_factory(per_period_ic):
    def _run(signal):
        factor = signal["factor"]
        H = holding_period_days(HOLDING_PERIOD)
        periods = build_periods(factor, H)
        eng = validate_factor_cross_sectional(factor, periods)
        return {
            "factor": factor,
            "holding_period": HOLDING_PERIOD,
            "holding_period_days": H,
            "validation_engine": "src.factors.validation.validate_factor_cross_sectional",
            "engine_ic": eng.get("ic"),
            "engine_icir": eng.get("icir"),
            "engine_t_value": eng.get("t_value"),
            "engine_valid_periods": eng.get("valid_periods"),
            "engine_total_periods": eng.get("total_periods"),
            "engine_gates": eng.get("gates"),
            "engine_passed": eng.get("passed"),   # 仅记录引擎输出，不判 admission
            "recent_icir": signal.get("recent_mean_icir"),
            "baseline_icir": signal.get("baseline_mean_icir"),
            "per_period_ic": list(per_period_ic),
            "hint_only": True,
            "auto_apply": False,
            "requires_human_approval": True,
        }
    return _run


def oos_validator_factory(H):
    def _oos(signal, recal):
        return walk_forward_oos(
            recal["per_period_ic"], holding_period_days=H, factor=signal["factor"])
    return _oos


# ---------------------------------------------------------------------------
# 单因子闭环（worker）
# ---------------------------------------------------------------------------

def process_factor(factor: str):
    # worker 内独立载入日历/决策日（只读；避免跨进程传大对象）
    cal_list, ds = load_calendar_and_dates()
    cal_idx = {d: i for i, d in enumerate(cal_list)}
    t0 = time.time()
    H = holding_period_days(HOLDING_PERIOD)
    try:
        per_period_ic, series = build_rolling_series(factor, H, cal_idx, cal_list, ds)
    except Exception as exc:  # 缺数据/缺因子如实登记，不造数
        return {
            "factor": factor,
            "status": "error",
            "error": repr(exc),
            "elapsed_s": round(time.time() - t0, 3),
        }
    icir_series = [s["icir"] for s in series]
    signal = detect_drift(
        icir_series, factor=factor, parameter_dimension="factor_weight",
        as_of=series[-1]["D"] if series else None,
        source=f"{DB.name}:universe_snapshot/{ricp.RULE_VERSION}",
    )
    signal["holding_period"] = HOLDING_PERIOD
    signal["synthetic_fixture"] = False
    signal["series_sha256"] = hashlib.sha256(
        json.dumps([[round(v, 10) for v in icir_series]], sort_keys=True).encode()).hexdigest()

    record = trigger_recalibration(
        signal,
        recalibration_runner=recalibration_runner_factory([p["ic"] for p in per_period_ic]),
        oos_validator=oos_validator_factory(H),
    )
    hint = None
    if record.get("hint_eligible"):
        recal_for_hint = dict(record["recalibration"])
        recal_for_hint.pop("per_period_ic", None)
        hint = emit_recalibration_hint(
            {**recal_for_hint,
             "factor": factor,
             "parameter_dimension": signal["parameter_dimension"],
             "trigger_conditions": signal["trigger_conditions"],
             "suggested_action": record.get("suggested_action"),
             "suggested_param": record.get("suggested_param"),
             "hint_only": True, "auto_apply": False},
            oos_result=record["oos_validation"],
        )
        hint["synthetic_fixture"] = False
    # 精简落盘：per_period_ic 仅用于 OOS，避免 record 过大
    record_slim = dict(record)
    recal_slim = dict(record.get("recalibration") or {})
    recal_slim.pop("per_period_ic", None)
    record_slim["recalibration"] = recal_slim
    return {
        "factor": factor,
        "status": "ok",
        "signal": signal,
        "trigger_record": record_slim,
        "hint": hint,
        "series": series if signal["triggered"] else None,
        "elapsed_s": round(time.time() - t0, 3),
    }


# ---------------------------------------------------------------------------
# 反例 / 夹具（R1~R3 + E-2/E-3 闭环证伪/证真）
# ---------------------------------------------------------------------------

def _synthetic_ic_series(n=199, uptrend=True):
    """确定性合成 ICIR 序列（仅闭环夹具，非真实因子）。"""
    vals = [0.40] * (n - 80)
    if uptrend:
        vals += [0.45] * 80          # 基线 0.45 / 近期 0.45 → 不漂移
    else:
        vals += [0.55] * 60 + [0.15] * 20   # 基线 0.55 / 近期 0.15 → 绝对下降 + 地板击穿
    return vals


def run_counterexamples():
    checks = {}

    # R1：自动写参入口必须抛错
    r1 = {"apply_parameter_update": None, "set_parameter": None, "write_parameter": None}
    for name, fn in (("apply_parameter_update", apply_parameter_update),):
        try:
            fn(factor="x", value=1.0)
            r1[name] = "FAIL: 未抛错"
        except AutoApplyForbiddenError:
            r1[name] = "PASS: AutoApplyForbiddenError"
    from src.selection.drift_recalibration import set_parameter, write_parameter
    for name, fn in (("set_parameter", set_parameter), ("write_parameter", write_parameter)):
        try:
            fn("x", 1.0)
            r1[name] = "FAIL: 未抛错"
        except AutoApplyForbiddenError:
            r1[name] = "PASS: AutoApplyForbiddenError"

    # R1：源码无自动写参/写库路径
    module_src = MODULE_PATH.read_text(encoding="utf-8")
    runner_src = RUNNER_PATH.read_text(encoding="utf-8")
    r1["module_scan"] = scan_source_for_auto_write(module_src, source_name=str(MODULE_PATH))
    r1["runner_scan"] = scan_source_for_auto_write(runner_src, source_name=str(RUNNER_PATH))
    r1["verdict"] = "PASS" if (r1["module_scan"] == [] and r1["runner_scan"] == []
                               and all(str(v).startswith("PASS") for k, v in r1.items()
                                       if k in ("apply_parameter_update", "set_parameter",
                                                "write_parameter"))) else "FAIL"
    checks["R1_no_auto_apply"] = r1

    # R1b：emit_recalibration_hint(apply=True) 必须抛错
    try:
        emit_recalibration_hint({"factor": "x"}, oos_result={"passed": True}, apply=True)
        checks["R1b_emit_apply_forbidden"] = "FAIL: 未抛错"
    except AutoApplyForbiddenError:
        checks["R1b_emit_apply_forbidden"] = "PASS: AutoApplyForbiddenError"

    # R2：未过 / 无样本外验证即提示更新必须抛错
    r2 = {}
    try:
        emit_recalibration_hint({"factor": "x", "suggested_action": "SUGGEST_RECALIBRATE_WEIGHT"})
        r2["without_oos"] = "FAIL: 未抛错"
    except OosValidationNotPassedError:
        r2["without_oos"] = "PASS: OosValidationNotPassedError"
    try:
        emit_recalibration_hint({"factor": "x"}, oos_result={"passed": False, "reasons": ["x"]})
        r2["oos_failed"] = "FAIL: 未抛错"
    except OosValidationNotPassedError:
        r2["oos_failed"] = "PASS: OosValidationNotPassedError"
    r2["verdict"] = "PASS" if all(v.startswith("PASS") for v in r2.values()) else "FAIL"
    checks["R2_oos_required"] = r2

    # R3：阈值/窗口偏离锁定口径即 raise
    r3 = {}
    for key, bad in (("icir_drop_abs", 0.99), ("recent_window", 19), ("unknown_key", 1)):
        cfg = dict(LOCKED_DRIFT_CONFIG)
        cfg[key] = bad
        try:
            ensure_config_locked(cfg)
            r3[key] = "FAIL: 未抛错"
        except DriftConfigDriftError:
            r3[key] = "PASS: DriftConfigDriftError"
    try:
        detect_drift([0.5] * 199, factor="x", config={**LOCKED_DRIFT_CONFIG, "baseline_window": 30})
        r3["detect_with_tampered"] = "FAIL: 未抛错"
    except DriftConfigDriftError:
        r3["detect_with_tampered"] = "PASS: DriftConfigDriftError"
    r3["verdict"] = "PASS" if all(str(v).startswith("PASS") for v in r3.values()) else "FAIL"
    checks["R3_config_locked"] = r3

    # E-1 夹具：触发 vs 不触发
    up = detect_drift(_synthetic_ic_series(uptrend=True), factor="SYNTHETIC_NO_DRIFT",
                      as_of="2026-11-06")
    down = detect_drift(_synthetic_ic_series(uptrend=False), factor="SYNTHETIC_DRIFT",
                        as_of="2026-11-06")
    checks["E1_synthetic"] = {
        "no_drift_triggered": up["triggered"],
        "drift_triggered": down["triggered"],
        "drift_conditions": down["trigger_conditions"],
        "verdict": "PASS" if (up["triggered"] is False and down["triggered"] is True) else "FAIL",
    }

    # E-3 夹具：OOS 通过 vs 不通过（确定性合成 per-period IC，非真实因子）
    n = 400
    good = [0.05 if i % 2 == 0 else 0.02 for i in range(n)]
    bad = [0.05 if i % 2 == 0 else -0.05 for i in range(n)]
    oos_good = walk_forward_oos(good, holding_period_days=5, factor="SYNTHETIC_OOS_PASS")
    oos_bad = walk_forward_oos(bad, holding_period_days=5, factor="SYNTHETIC_OOS_FAIL")
    checks["E3_walk_forward_fixture"] = {
        "oos_pass": {"passed": oos_good["passed"], "summary": oos_good["summary"]},
        "oos_fail": {"passed": oos_bad["passed"], "reasons": oos_bad["reasons"]},
        "verdict": "PASS" if (oos_good["passed"] is True and oos_bad["passed"] is False) else "FAIL",
    }

    # E-2/E-3/E-4 夹具：触发→重校准→OOS 通过→仅提示
    sig = dict(down)
    sig["factor"] = "SYNTHETIC_FIXTURE_DRIFT_001"
    recal = {
        "factor": sig["factor"], "holding_period": HOLDING_PERIOD,
        "validation_engine": "synthetic_fixture",
        "engine_ic": 0.035, "engine_icir": 2.3,
        "suggested_icir": oos_good["summary"]["mean_oos_icir"],
        "hint_only": True, "auto_apply": False, "requires_human_approval": True,
    }

    def fake_runner(_sig):
        return recal

    def fake_oos(_sig, _recal):
        return oos_good

    rec = trigger_recalibration(sig, recalibration_runner=fake_runner, oos_validator=fake_oos)
    hint = emit_recalibration_hint(
        {**recal, "parameter_dimension": sig["parameter_dimension"],
         "trigger_conditions": sig["trigger_conditions"],
         "suggested_action": rec["suggested_action"],
         "suggested_param": rec["suggested_param"]},
        oos_result=rec["oos_validation"],
    )
    hint["synthetic_fixture"] = True
    hint["fixture_note"] = "合成序列夹具，非真实因子；仅证明闭环与仅提示边界，不作为策略结论"
    checks["E2_E3_E4_synthetic_loop"] = {
        "recalibration_triggered": rec["recalibration_triggered"],
        "oos_passed": rec["oos_passed"],
        "hint_eligible": rec["hint_eligible"],
        "hint_applied": hint["applied"],
        "hint_auto_apply": hint["auto_apply"],
        "hint_requires_human_approval": hint["requires_human_approval"],
        "verdict": "PASS" if (rec["recalibration_triggered"] and rec["hint_eligible"]
                              and hint["applied"] is False and hint["auto_apply"] is False) else "FAIL",
    }
    checks["all_counterexamples_verdict"] = (
        "PASS" if all(v.get("verdict") in ("PASS", None) if isinstance(v, dict) else str(v).startswith("PASS")
                      for v in checks.values()) else "FAIL")
    return checks, hint


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def _write(path: Path, data, *, indent=2):
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=indent, default=str)
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text, encoding="utf-8")
    return path


def _write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(OUT_DEFAULT))
    ap.add_argument("--max-factors", type=int, default=0, help="0=全部 factor_cube 因子")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--quick", action="store_true", help="只跑合成夹具与反例，不扫真实因子")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    log_lines: list[str] = []

    def log(msg: str):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        log_lines.append(line)

    log("SL-DEV-053 参数漂移检测 → 再校准闭环；仅提示不自动改参")
    log(f"ROOT={ROOT} OUT={out} ASOF_MAX={ASOF_MAX} holding={HOLDING_PERIOD}")

    # 取证：锁定口径 + 指纹
    snap = locked_config_snapshot()
    _write(out / "drift_config_locked.json", snap)
    log(f"锁定口径指纹 drift={snap['drift_config_sha256'][:16]}… oos={snap['oos_config_sha256'][:16]}…")

    # 反例 / 夹具
    counterexamples, synthetic_hint = run_counterexamples()
    _write(out / "counterexample_checks.json", counterexamples)
    log(f"反例检查：{counterexamples['all_counterexamples_verdict']}")

    cal_list, ds = load_calendar_and_dates()
    log(f"交易日历 {len(cal_list)} 天；决策日 {len(ds)} 个（≤{ASOF_MAX}）")

    meta = json.loads((ROOT / "data" / "sl-dev029" / "factor_cube_meta.json").read_text("utf-8"))
    factors = list(meta["factor_pool"])
    if args.max_factors > 0:
        factors = factors[:args.max_factors]
    log(f"扫描因子 {len(factors)}（holding={HOLDING_PERIOD}，fwd5_cache）")

    results = []
    if not args.quick:
        with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
            for i, r in enumerate(ex.map(process_factor, factors), 1):
                results.append(r)
                if i % 25 == 0 or i == len(factors):
                    log(f"进度 {i}/{len(factors)} elapsed={time.time()-t_start:.0f}s")
    else:
        log("--quick：跳过真实因子扫描")

    ok = [r for r in results if r.get("status") == "ok"]
    errors = [r for r in results if r.get("status") == "error"]
    triggered = [r for r in ok if r["signal"]["triggered"]]
    eligible = [r for r in triggered if r["trigger_record"].get("hint_eligible")]

    # E-1 漂移信号（全因子）
    signals = [r["signal"] for r in ok]
    _write_jsonl(out / "drift_signals.jsonl", signals)
    by_cond: dict[str, int] = {}
    for r in triggered:
        for c in r["signal"]["trigger_conditions"]:
            by_cond[c] = by_cond.get(c, 0) + 1
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "task": "SL-DEV-053",
        "holding_period": HOLDING_PERIOD,
        "rule_version": ricp.RULE_VERSION,
        "as_of_max": ASOF_MAX,
        "n_factors_scanned": len(factors),
        "n_ok": len(ok),
        "n_error": len(errors),
        "n_insufficient_or_no_drift": len(ok) - len(triggered),
        "n_triggered": len(triggered),
        "n_hint_eligible": len(eligible),
        "triggered_factors": [r["factor"] for r in triggered],
        "trigger_condition_counts": by_cond,
        "errors": errors,
        "drift_config_sha256": snap["drift_config_sha256"],
        "oos_config_sha256": snap["oos_config_sha256"],
        "hint_only": True,
        "auto_apply": False,
    }
    _write(out / "drift_signals_summary.json", summary)
    log(f"漂移扫描：ok={len(ok)} 触发={len(triggered)} 提示合格={len(eligible)} 错误={len(errors)}")

    # E-2 触发记录 + 再校准建议 + E-3 样本外结论
    trigger_records = [r["trigger_record"] for r in ok]
    _write_jsonl(out / "trigger_records.jsonl", trigger_records)
    recs = []
    oos_rows = []
    for r in triggered:
        tr = r["trigger_record"]
        rec = {
            "factor": r["factor"],
            "parameter_dimension": tr.get("parameter_dimension"),
            "trigger_conditions": tr.get("trigger_conditions"),
            "recent_mean_icir": r["signal"].get("recent_mean_icir"),
            "baseline_mean_icir": r["signal"].get("baseline_mean_icir"),
            "suggested_action": tr.get("suggested_action"),
            "suggested_param": tr.get("suggested_param"),
            "recalibration": tr.get("recalibration"),
            "hint_eligible": tr.get("hint_eligible"),
            "applied": False,
            "hint_only": True,
            "auto_apply": False,
            "requires_human_approval": True,
        }
        recs.append(rec)
        oos_rows.append({
            "factor": r["factor"],
            "oos_validation": tr.get("oos_validation"),
            "hint_eligible": tr.get("hint_eligible"),
        })
    _write_jsonl(out / "recalibration_suggestions.jsonl", recs)
    _write_jsonl(out / "oos_validation_results.jsonl", oos_rows)

    # E-4 提示产物（真实 OOS 合格 + 合成夹具）
    hints = [r["hint"] for r in eligible if r.get("hint")]
    hints.append(synthetic_hint)
    _write_jsonl(out / "hint_products.jsonl", hints)
    preview = ["# SL-DEV-053 参数再校准提示（仅提示·不自动改参）", ""]
    for h in hints:
        preview.append(f"## {h['factor']} · {h['suggested_action']}")
        preview.append("")
        preview.append(f"- synthetic_fixture: {h.get('synthetic_fixture')}")
        preview.append(f"- 触发条件: {', '.join(h.get('trigger_conditions') or [])}")
        preview.append(f"- OOS 摘要: {json.dumps(h.get('oos_validation_summary'), ensure_ascii=False)}")
        preview.append(f"- 建议参数: {json.dumps(h.get('suggested_param'), ensure_ascii=False)}")
        preview.append(f"- applied={h['applied']} auto_apply={h['auto_apply']} "
                       f"requires_human_approval={h['requires_human_approval']}")
        preview.append(f"- 文案: {h['message']}")
        preview.append("")
    _write(out / "hint_products_preview.md", "\n".join(preview))
    log(f"提示产物 {len(hints)} 条（其中合成夹具 1 条）")

    # 触发因子的滚动 ICIR 序列取证（检测输入可复跑）
    series_dir = out / "drift_series"
    series_dir.mkdir(exist_ok=True)
    for r in triggered:
        _write(series_dir / f"{r['factor']}.json", {
            "factor": r["factor"], "holding_period": HOLDING_PERIOD,
            "series": r["series"], "series_sha256": r["signal"]["series_sha256"],
        })

    # E-4 源码扫描取证
    scan = {
        "module": str(MODULE_PATH.relative_to(ROOT)),
        "runner": str(RUNNER_PATH.relative_to(ROOT)),
        "module_violations": scan_source_for_auto_write(MODULE_PATH.read_text("utf-8"),
                                                        source_name="drift_recalibration.py"),
        "runner_violations": scan_source_for_auto_write(
            RUNNER_PATH.read_text("utf-8"), source_name="run_drift_recalibration.py",
            exempt_try_except=("AutoApplyForbiddenError",)),
        "forbidden_calls": sorted(__import__("src.selection.drift_recalibration",
                                             fromlist=["_FORBIDDEN_CALL_NAMES"])._FORBIDDEN_CALL_NAMES),
        "verdict": None,
    }
    scan["verdict"] = "PASS" if not scan["module_violations"] and not scan["runner_violations"] else "FAIL"
    _write(out / "no_auto_write_scan.json", scan)
    log(f"无自动写参扫描：{scan['verdict']}")

    # 可复现性：同一输入两次输出逐字节一致
    s = _synthetic_ic_series(uptrend=False)
    a = detect_drift(s, factor="SYNTH", as_of="2026-11-06")
    b = detect_drift(s, factor="SYNTH", as_of="2026-11-06")
    repro = {
        "detect_drift_deterministic": a == b,
        "config_fingerprints": {
            "drift": snap["drift_config_sha256"],
            "oos": snap["oos_config_sha256"],
        },
        "verdict": "PASS" if a == b else "FAIL",
    }
    _write(out / "reproducibility_check.json", repro)
    log(f"可复现性：{repro['verdict']}")

    # 源码快照 + 复跑命令
    snap_dir = out / "source_snapshot"
    snap_dir.mkdir(exist_ok=True)
    shutil.copyfile(MODULE_PATH, snap_dir / MODULE_PATH.name)
    shutil.copyfile(RUNNER_PATH, snap_dir / RUNNER_PATH.name)
    _write(out / "reproduce_commands.txt", "\n".join([
        "# SL-DEV-053 可复跑命令（只读 DB；取证写 data/sldev053，不入 git）",
        f"cd {ROOT}",
        ".venv/bin/python scripts/sldev053/run_drift_recalibration.py --workers 8",
        ".venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q",
        ".venv/bin/python -m json.tool data/sldev053/drift_signals_summary.json",
        "find data/sldev053 -type f -size 0   # 期望无输出（逐文件非零）",
        "",
    ]))

    elapsed = round(time.time() - t_start, 1)
    log(f"完成 elapsed={elapsed}s 取证目录={out}")
    _write(out / "run_log.txt", "\n".join(log_lines) + "\n")

    # 逐文件非零自检（只报，不删）
    zero = [str(p.relative_to(out)) for p in out.rglob("*") if p.is_file() and p.stat().st_size == 0]
    _write(out / "file_size_check.json", {
        "n_files": sum(1 for p in out.rglob("*") if p.is_file()) + 1,  # +本文件
        "zero_files": zero,
        "verdict": "PASS" if not zero else "FAIL",
    })
    if zero:
        print("⛔ 存在 0 字节取证文件：", zero)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
