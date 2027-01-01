#!/usr/bin/env python
"""SL-DEV-071 · C-1 zb_cnt_30d IS 检验执行（批次 SL2-C1-01）唯一入口。

子命令：
  calibrate  A1：SL-1 锁定算例回归 + C-1 构造夹具（去重/窗口端点/无事件/MIN_N=30/方向）
  probe      A3：zb_cnt_30d 四项构造规则对 stock_zhaaban 真实数据逐锚点复核
  probes     A4：聚合 pit-probe / adj-probe / align-a4（沿用口径回归）
  screen     A2：冻结口径单格 IS 实跑（fail-closed；产物落 data/sldev071/）

约束：
- 只读 URI（file:...?mode=ro&immutable=1）；本脚本无任何写库语句；
- 复用 src/factors/panel_engine.py、src/factors/sl2_screen_engine.py 与
  scripts/sldev069_panel_screen.py，不改其 SL2 冻结常量与既有子命令；
- 解释器一律 .venv/bin/python。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
from datetime import date, timedelta

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
_SCRIPTS = os.path.join(_ROOT, "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from src.factors import c1_zhaaban as c1  # noqa: E402
from src.factors import sl2_screen_engine as engine  # noqa: E402

import sldev069_panel_screen as sl069  # noqa: E402

FROZEN_BATCH = "SL2-C1-01"
FROZEN_M_CUM = 643
FROZEN_COMBO_CELLS = 84
FROZEN_FACTOR_CELLS = 1
FROZEN_M_BATCH = 85
FROZEN_M = 728
ALPHA = 0.05
ALPHA_BONF = ALPHA / FROZEN_M
ALPHA_SENS_EX84 = ALPHA / (FROZEN_M - FROZEN_COMBO_CELLS)

FROZEN_DOC_REL = "虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md"
ROSTER_REL = "虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json"
LEDGER_REL = "data/trials_ledger.json"
FROZEN_DOC = os.path.join(_ROOT, FROZEN_DOC_REL)
ROSTER = os.path.join(_ROOT, ROSTER_REL)
LEDGER = os.path.join(_ROOT, LEDGER_REL)
FROZEN_DOC_MD5 = "d3b513b7e01930a34c26dfc67d44bc39"
ROSTER_MD5 = "495859f555184501cedfc76ae306d908"
LEDGER_MD5 = "8d92a57f9b92ae3a32f86b1cc101c844"

IS_START = "2024-11-01"
IS_END = "2026-11-20"
DATA_START = "2024-05-01"
H = 5
MIN_N = 30


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json(path: str, obj) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


def verify_c1_freeze(args=None) -> dict:
    """C-1 冻结件/名册/账本/参数一致性校验；任一不符抛 RuntimeError（fail-closed）。"""
    for path, label in ((FROZEN_DOC, "冻结件"), (ROSTER, "名册"), (LEDGER, "账本")):
        if not os.path.isfile(path):
            raise RuntimeError(f"{label}不存在：{path}")
    if _md5(FROZEN_DOC) != FROZEN_DOC_MD5:
        raise RuntimeError("C-1 冻结件 MD5 与派单取件指纹不符")
    if _md5(ROSTER) != ROSTER_MD5:
        raise RuntimeError("C-1 名册 MD5 与派单取件指纹不符")
    if _md5(LEDGER) != LEDGER_MD5:
        raise RuntimeError("trials_ledger.json MD5 与派单取件指纹不符")
    with open(ROSTER, encoding="utf-8") as fh:
        roster = json.load(fh)
    if roster.get("batch") != FROZEN_BATCH:
        raise RuntimeError(f"名册 batch 不符：{roster.get('batch')}")
    rows = roster.get("rows") or []
    if len(rows) != FROZEN_FACTOR_CELLS:
        raise RuntimeError(f"名册行数应为 {FROZEN_FACTOR_CELLS}，实际 {len(rows)}")
    row = rows[0]
    if row.get("id") != c1.FACTOR_ID:
        raise RuntimeError(f"名册因子 id 不符：{row.get('id')}")
    if not str(row.get("direction", "")).startswith("negative"):
        raise RuntimeError(f"名册方向不是预注册 negative：{row.get('direction')}")
    if row.get("flip_allowed") is not False:
        raise RuntimeError("名册 flip_allowed 必须为 false")
    if int(row.get("horizon", -1)) != H or int(row.get("cells", -1)) != 1:
        raise RuntimeError("名册 horizon/cells 不符")
    totals = roster.get("totals") or {}
    expect_totals = {
        "factor_cells": FROZEN_FACTOR_CELLS,
        "combo_layer_cells_backfill": FROZEN_COMBO_CELLS,
        "m_batch": FROZEN_M_BATCH,
        "m_cum": FROZEN_M_CUM,
        "m": FROZEN_M,
    }
    for k, v in expect_totals.items():
        if int(totals.get(k, -1)) != int(v):
            raise RuntimeError(f"名册 totals.{k} 不符：{totals.get(k)} != {v}")
    if abs(float(totals.get("alpha_bonf", 0.0)) - ALPHA_BONF) > 1e-18:
        raise RuntimeError("名册 totals.alpha_bonf 与 0.05/728 不符")
    if abs(float(totals.get("alpha_sensitivity_ex84", 0.0)) - ALPHA_SENS_EX84) > 1e-18:
        raise RuntimeError("名册 totals.alpha_sensitivity_ex84 与 0.05/644 不符")
    with open(LEDGER, encoding="utf-8") as fh:
        ledger = json.load(fh)
    if int((ledger.get("r6_ledger") or {}).get("trial_cells", -1)) != FROZEN_M_CUM:
        raise RuntimeError("账本 r6_ledger.trial_cells 与冻结 m_cum=643 不符")
    if args is not None:
        if args.frozen_batch != FROZEN_BATCH:
            raise RuntimeError(f"--frozen-batch={args.frozen_batch!r} != {FROZEN_BATCH}")
        checks = (
            ("--frozen-m-cum", args.frozen_m_cum, FROZEN_M_CUM),
            ("--frozen-combo-cells", args.frozen_combo_cells, FROZEN_COMBO_CELLS),
            ("--frozen-factor-cells", args.frozen_factor_cells, FROZEN_FACTOR_CELLS),
            ("--frozen-m", args.frozen_m, FROZEN_M),
        )
        for flag, got, want in checks:
            if got is None or int(got) != int(want):
                raise RuntimeError(f"{flag}={got!r} != 冻结值 {want}")
    return {
        "batch": FROZEN_BATCH,
        "frozen_doc": {"path": FROZEN_DOC_REL, "md5": FROZEN_DOC_MD5},
        "roster": {"path": ROSTER_REL, "md5": ROSTER_MD5},
        "ledger": {"path": LEDGER_REL, "md5": LEDGER_MD5},
        "m_cum": FROZEN_M_CUM,
        "combo_layer_cells": FROZEN_COMBO_CELLS,
        "factor_cells": FROZEN_FACTOR_CELLS,
        "m_batch": FROZEN_M_BATCH,
        "m": FROZEN_M,
        "alpha_bonf": ALPHA_BONF,
        "alpha_sensitivity_ex84": ALPHA_SENS_EX84,
    }


def _fixtures() -> dict:
    events = [
        ("sh.600001", "2026-01-10"),
        ("sh.600001", "2026-01-10"),
        ("sh.600001", "2026-01-11"),
    ]
    rb = "2026-01-12"
    counts = c1.count_in_window(events, rb)
    dedupe_ok = counts == {"sh.600001": 2}

    rb_w = "2026-01-30"
    lo, hi = c1.window_bounds(rb_w)
    ev_w = [
        ("sh.600001", "2025-12-31"),   # rb-30 窗口外
        ("sh.600001", "2026-01-01"),   # rb-29 起点，含
        ("sh.600001", "2026-01-30"),   # rb 终点，含
        ("sh.600001", "2026-01-31"),   # rb+1 窗口外
    ]
    counts_w = c1.count_in_window(ev_w, rb_w)
    window_ok = (lo == "2026-01-01" and hi == "2026-01-30"
                 and counts_w == {"sh.600001": 2})

    roster_noev = {"sh.600001", "sh.600002"}
    kept_noev = c1.apply_roster({"sh.600001": 1}, roster_noev, min_n=1)
    no_event_excluded_ok = (set(kept_noev or {}) == {"sh.600001"}
                            and "sh.600002" not in (kept_noev or {}))

    ev_29 = [(f"sh.{700000 + i:06d}", "2026-02-01") for i in range(29)]
    counts_29 = c1.count_in_window(ev_29, "2026-02-01")
    roster_30 = {f"sh.{700000 + i:06d}" for i in range(30)}
    too_few = c1.apply_roster(counts_29, roster_30, min_n=30)
    ev_30 = ev_29 + [("sh.700029", "2026-02-01")]
    enough = c1.apply_roster(c1.count_in_window(ev_30, "2026-02-01"), roster_30, min_n=30)
    min_n_ok = (too_few is None and enough is not None and len(enough) == 30)

    raw = {"sh.600001": 3, "sh.600002": 1}
    fvals = c1.positive_equivalent(raw)
    direction_ok = (
        fvals == {"sh.600001": -3.0, "sh.600002": -1.0}
        and c1.DIRECTION == "negative"
        and c1.FLIP_ALLOWED is False
        and c1.POSITIVE_EQUIVALENT == "F = -zb_cnt_30d"
    )

    try:
        sl1 = sl069.a1_regression()
        sl1_ok = bool(sl1.get("all_match"))
    except Exception as exc:  # noqa: BLE001 - 校准项失败须如实报告
        sl1 = {"error": f"{type(exc).__name__}: {exc}"}
        sl1_ok = False
    return {
        "dedupe_ok": bool(dedupe_ok),
        "window_ok": bool(window_ok),
        "no_event_excluded_ok": bool(no_event_excluded_ok),
        "min_n_ok": bool(min_n_ok),
        "direction_ok": bool(direction_ok),
        "sl1_regression_all_match": sl1_ok,
        "sl1_regression": sl1,
        "fixture_values": {
            "dedupe_count": counts,
            "window_bounds": [lo, hi],
            "window_count": counts_w,
            "min_n_29": too_few,
            "min_n_30_len": len(enough or {}),
            "raw": raw,
            "positive_equivalent_F": fvals,
        },
    }


def cmd_calibrate(args) -> int:
    res = _fixtures()
    all_match = all(res[k] for k in (
        "dedupe_ok", "window_ok", "no_event_excluded_ok", "min_n_ok",
        "direction_ok", "sl1_regression_all_match"))
    out = {
        "mode": "calibrate",
        "batch": FROZEN_BATCH,
        "factor_id": c1.FACTOR_ID,
        "direction": c1.DIRECTION,
        "flip_allowed": c1.FLIP_ALLOWED,
        "positive_equivalent": c1.POSITIVE_EQUIVALENT,
        "all_match": bool(all_match),
        **res,
    }
    _write_json(args.json_out, out)
    print(f"[calibrate] all_match={out['all_match']} dedupe_ok={out['dedupe_ok']} "
          f"window_ok={out['window_ok']} no_event_excluded_ok={out['no_event_excluded_ok']} "
          f"min_n_ok={out['min_n_ok']} direction_ok={out['direction_ok']} "
          f"sl1_regression_all_match={out['sl1_regression_all_match']}")
    return 0 if all_match else 1


def _sample_anchors(values: list[str], k: int = 10) -> list[str]:
    if len(values) <= k:
        return list(values)
    step = max(1, len(values) // k)
    picked = values[::step][:k]
    if values[-1] not in picked:
        picked[-1] = values[-1]
    return picked


def cmd_probe(args) -> int:
    con = engine._ro_conn()
    try:
        ev_all = c1.load_events(con, "2024-10-01", IS_END)
        event_dates = sorted({d for _, d in ev_all})
        pool = [d for d in event_dates if IS_START <= d <= IS_END]
        anchors = _sample_anchors(pool, 10)
        event_date_set = set(event_dates)
        boundary = None
        for d in pool:
            d_obj = date.fromisoformat(d)
            if (d_obj - timedelta(days=29)).isoformat() in event_date_set:
                boundary = d
                break
        if boundary and boundary not in anchors:
            anchors.append(boundary)
        anchors = sorted(set(anchors))
        by_date, _rebs = engine._pit_snapshots(con, sorted(set([DATA_START] + anchors)))

        rule_mismatches = {"dedupe": 0, "window": 0, "no_event": 0,
                           "min_n": 0, "direction": 0}
        details = []
        boundary_meta = {}
        for rb in anchors:
            lo, hi = c1.window_bounds(rb)
            ours = c1.count_in_window(ev_all, rb)
            ref_rows = con.execute(
                "SELECT code, COUNT(DISTINCT trade_date) FROM stock_zhaaban "
                "WHERE trade_date BETWEEN ? AND ? GROUP BY code", (lo, hi)
            ).fetchall()
            ref = {str(r[0]): int(r[1]) for r in ref_rows}
            if ref != ours:
                rule_mismatches["window"] += 1
            distinct_pairs = con.execute(
                "SELECT COUNT(*) FROM (SELECT DISTINCT code, trade_date FROM stock_zhaaban "
                "WHERE trade_date BETWEEN ? AND ?)", (lo, hi)
            ).fetchone()[0]
            if int(distinct_pairs) != int(sum(ours.values())):
                rule_mismatches["dedupe"] += 1
            roster = by_date.get(rb, (set(), {}))[0]
            zero_event_roster = len(set(roster) - set(ours))
            kept_min1 = c1.apply_roster(ours, roster, min_n=1) or {}
            expected_min1 = {c: v for c, v in ours.items() if c in set(roster) and v > 0}
            if kept_min1 != expected_min1 or zero_event_roster <= 0:
                rule_mismatches["no_event"] += 1
            eligible = expected_min1
            kept30 = c1.apply_roster(ours, roster, min_n=MIN_N)
            if (kept30 is not None) != (len(eligible) >= MIN_N):
                rule_mismatches["min_n"] += 1
            if len(eligible) >= MIN_N + 1:
                if c1.apply_roster(ours, roster, min_n=len(eligible) + 1) is not None:
                    rule_mismatches["min_n"] += 1
            fvals = c1.positive_equivalent(ours)
            if fvals != {c: -float(v) for c, v in ours.items()} or c1.FLIP_ALLOWED is not False:
                rule_mismatches["direction"] += 1
            details.append({
                "anchor": rb, "window": [lo, hi], "codes_with_event": len(ours),
                "distinct_pairs": int(distinct_pairs), "eligible_in_roster": len(eligible),
                "zero_event_roster": zero_event_roster, "min_n_pass": kept30 is not None,
            })
            if rb == boundary:
                has_lo = any(td == lo for _, td in ev_all)
                has_hi = any(td == hi for _, td in ev_all)
                prev_day = (date.fromisoformat(rb) - timedelta(days=30)).isoformat()
                has_outside = any(td == prev_day for _, td in ev_all)
                boundary_meta = {
                    "anchor": rb, "lo": lo, "hi": hi,
                    "event_at_lo": bool(has_lo), "event_at_rb": bool(has_hi),
                    "event_at_rb_minus_30": bool(has_outside),
                    "count_equals_ref": ref == ours,
                }
                if not (has_lo and has_hi and ref == ours):
                    rule_mismatches["window"] += 1
        if boundary is None:
            rule_mismatches["window"] += 1
        mismatches = int(sum(rule_mismatches.values()))
        out = {
            "mode": "probe",
            "batch": FROZEN_BATCH,
            "factor_id": c1.FACTOR_ID,
            "source_table": c1.SOURCE_TABLE,
            "rules": {
                "dedupe": rule_mismatches["dedupe"] == 0,
                "window": rule_mismatches["window"] == 0,
                "no_event": rule_mismatches["no_event"] == 0,
                "min_n": rule_mismatches["min_n"] == 0,
                "direction": rule_mismatches["direction"] == 0,
            },
            "rule_mismatches": rule_mismatches,
            "mismatches": mismatches,
            "pass": mismatches == 0,
            "boundary": boundary_meta,
            "anchors_checked": len(anchors),
            "details": details,
        }
    finally:
        con.close()
    _write_json(args.json_out, out)
    print(f"[probe] mismatches={out['mismatches']} anchors={len(anchors)} "
          f"rules={out['rules']}")
    return 0 if mismatches == 0 else 1


def cmd_probes(args) -> int:
    results = {}
    all_pass = True
    try:
        pit = sl069.pit_probe()
        pit_ok = bool(pit.get("pass"))
        results["pit-probe"] = {"rc": 0 if pit_ok else 1, "pass": pit_ok,
                                "mode": pit.get("mode"), "as_of": pit.get("as_of")}
        all_pass = all_pass and pit_ok
    except Exception as exc:  # noqa: BLE001 - 诊断项失败须如实落 JSON
        results["pit-probe"] = {"rc": 1, "pass": False,
                                "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    try:
        adj = sl069.adj_probe()
        adj_ok = bool(adj.get("pass"))
        results["adj-probe"] = {"rc": 0 if adj_ok else 1, "pass": adj_ok,
                                "mode": adj.get("mode"), "semantics": adj.get("semantics")}
        all_pass = all_pass and adj_ok
    except Exception as exc:  # noqa: BLE001
        results["adj-probe"] = {"rc": 1, "pass": False,
                                "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    try:
        align = sl069.align_a4()
        align_ok = bool(align.get("pass"))
        results["align-a4"] = {"rc": 0 if align_ok else 1, "pass": align_ok,
                               "mode": align.get("mode"), "rows": align.get("rows")}
        all_pass = all_pass and align_ok
    except Exception as exc:  # noqa: BLE001
        results["align-a4"] = {"rc": 1, "pass": False,
                               "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    out = {
        "mode": "probes",
        "batch": FROZEN_BATCH,
        "pass": bool(all_pass),
        "rc": 0 if all_pass else 1,
        "subcommands": results,
    }
    _write_json(args.json_out, out)
    print(f"[probes] pass={out['pass']} rc={out['rc']} subcommands={results}")
    return 0 if all_pass else 1


def _screen_run(meta: dict) -> dict:
    con = engine._ro_conn()
    try:
        base_row = con.execute(
            "SELECT adj_factor FROM stock_daily WHERE adj_factor IS NOT NULL AND adj_factor>0 "
            "ORDER BY trade_date DESC LIMIT 1"
        ).fetchone()
        if not base_row:
            raise RuntimeError("全库无有效 adj_factor")
        base_factor = float(base_row[0])
        panel = engine._load_daily(con, DATA_START, IS_END, base_factor)
        cal = engine._calendar(con, DATA_START, IS_END)
        trad = engine._tradability(con, DATA_START, IS_END)
        by_date, rebs = engine._pit_snapshots(con, panel["dates"])
        dates = panel["dates"]
        cal_pos = {d: i for i, d in enumerate(cal)}
        signal_dates = [
            d for d in dates
            if d in by_date and by_date[d][0] and d in cal_pos
            and cal_pos[d] + 1 + H < len(cal)
            and IS_START <= d <= IS_END
        ]
        if not signal_dates:
            raise RuntimeError("IS 窗口内无有效信号日")
        ev_start = (date.fromisoformat(signal_dates[0]) - timedelta(days=c1.WINDOW_DAYS - 1)).isoformat()
        ev_end = signal_dates[-1]
        events = c1.load_events(con, ev_start, ev_end)
    finally:
        con.close()

    print(f"[screen] data loaded rows={panel['rows']} dates={len(dates)} "
          f"signal_dates={len(signal_dates)} zhaaban_events={len(events)}", flush=True)
    roster_by_date = {d: by_date[d][0] for d in signal_dates}
    cs = c1.build_cross_sections(events, signal_dates, roster_by_date, min_n=MIN_N)
    f_df = c1.build_factor_frame(cs["f_by_date"])
    print(f"[screen] c1 cross sections periods={cs['stats']['periods']} "
          f"observations={cs['stats']['observations']} "
          f"dropped_min_n={cs['stats']['dates_dropped_min_n']}", flush=True)

    wf = engine.WideFrame(panel["fields"], dates)
    ctx = engine.prepare_eval(
        by_date, cal, trad,
        panel["fields"]["open"], panel["fields"]["close"],
        signal_dates, wf,
    )
    item = {
        "factor_id": c1.FACTOR_ID,
        "group": "c1_zhaaban",
        "library": "c1_frozen_single_cell",
        "direction": c1.DIRECTION,
    }
    meta_eval = {
        "alpha_bonf": meta["alpha_bonf"],
        "alpha_sensitivity_254": meta["alpha_sensitivity_ex84"],
        "alpha_sensitivity_ex84": meta["alpha_sensitivity_ex84"],
    }
    row = engine.evaluate_one(item, f_df, None, ctx, meta_eval)
    engine._holm_bh_diagnostics([row], alpha=ALPHA)
    return assemble_result(
        meta, row, cs_stats=cs["stats"], n_signal_dates=len(signal_dates),
        base_factor=base_factor, n_rebs=len(rebs),
        universe_rows=int(panel["rows"]),
        ctx_stat_dates=len(ctx.get("valid_dates", [])),
        ctx_logs_total=len(ctx.get("logs", [])),
        ctx_dropped=ctx.get("dropped_count"),
        ctx_executed=ctx.get("executed_count"),
    )


def assemble_result(meta: dict, row: dict, *, cs_stats: dict,
                    n_signal_dates: int, base_factor: float, n_rebs: int,
                    universe_rows: int, ctx_stat_dates: int, ctx_logs_total: int,
                    ctx_dropped, ctx_executed) -> dict:
    """把 evaluate_one 行与样本/冻结口径装配为结果 JSON（确定性、无时间戳）。"""
    ic = row.get("ic")
    rankic = row.get("rankic")
    icir_ann = row.get("icir_ann")
    t_eff = row.get("t_eff")
    raw_ic = (-float(ic) if isinstance(ic, (int, float)) and math.isfinite(ic) else None)
    raw_rankic = (-float(rankic) if isinstance(rankic, (int, float)) and math.isfinite(rankic) else None)
    raw_icir_ann = (-float(icir_ann) if isinstance(icir_ann, (int, float)) and math.isfinite(icir_ann) else None)
    raw_t_eff = (-float(t_eff) if isinstance(t_eff, (int, float)) and math.isfinite(t_eff) else None)

    row["raw_factor_id"] = c1.FACTOR_ID
    row["raw_direction"] = c1.DIRECTION
    row["positive_equivalent"] = c1.POSITIVE_EQUIVALENT
    row["flip_allowed"] = False
    row["alpha_sensitivity_ex84"] = meta["alpha_sensitivity_ex84"]
    row["raw_ic"] = raw_ic
    row["raw_rankic"] = raw_rankic
    row["raw_icir_ann"] = raw_icir_ann
    row["raw_t_eff"] = raw_t_eff
    row["metrics"] = {
        "ic": ic, "rankic": rankic, "icir_ann": icir_ann, "t_eff": t_eff,
        "p_bonf": row.get("p_value"),
        "raw_zb_cnt_30d": {
            "ic": raw_ic, "rankic": raw_rankic,
            "icir_ann": raw_icir_ann, "t_eff": raw_t_eff,
        },
        "positive_equivalent_F": {
            "ic": ic, "rankic": rankic,
            "icir_ann": icir_ann, "t_eff": t_eff,
        },
    }
    passed = bool(row.get("passed"))
    gates = dict(row.get("gates") or {})
    gate_details = {
        "G1": {"value": {"ic": ic, "rankic": rankic},
               "threshold": "IC>=0.03 and RankIC>=0.03", "pass": gates.get("G1")},
        "G2": {"value": icir_ann, "threshold": "icir_ann>=0.5", "pass": gates.get("G2")},
        "G3": {"value": t_eff, "threshold": "|t_eff|>=2 (Newey-West)", "pass": gates.get("G3")},
        "G4": {"value": row.get("monotonicity"), "threshold": "diagnostic only",
               "pass": None, "diagnostic": True},
        "G5": {"value": row.get("g5_ret_used"), "threshold": "net_ret>0",
               "pass": gates.get("G5")},
        "G6": {"value": row.get("decay"), "threshold": "decay>=0.5 (windows 1/5/10/20, >=186)",
               "pass": gates.get("G6")},
        "G7": {"value": row.get("corr_max"), "threshold": "diagnostic |corr|<=0.7 vs gtja191_171",
               "pass": gates.get("G7"), "diagnostic": True},
        "Bonferroni": {"value": row.get("p_value"),
                       "threshold": f"p<=alpha_bonf={meta['alpha_bonf']:.12g}",
                       "pass": bool(row.get("pass_main"))},
    }
    result = {
        "mode": "screen",
        "batch": FROZEN_BATCH,
        "frozen_batch": FROZEN_BATCH,
        "n_cells": 1,
        "n_factors": 1,
        "cell_id": c1.FACTOR_ID,
        "factor_id": c1.FACTOR_ID,
        "axis": "炸板轴（适配）",
        "direction": c1.DIRECTION,
        "positive_equivalent": c1.POSITIVE_EQUIVALENT,
        "flip_allowed": False,
        "horizon": H,
        "is_start": IS_START,
        "is_end": IS_END,
        "data_start": DATA_START,
        "lookback_days": engine.LOOKBACK_DAYS,
        "sample": {
            "periods": int(row.get("periods", 0)),
            "observations": int(cs_stats["observations"]),
            "min_n": int(MIN_N),
            "dates_dropped_min_n": int(cs_stats["dates_dropped_min_n"]),
            "zero_event_excluded": int(cs_stats["zero_event_excluded"]),
            "sample_in": int(row.get("sample_in", 0) or 0),
            "sample_out_excluded": int(row.get("sample_out_excluded", 0) or 0),
            "signal_dates": n_signal_dates,
        },
        "m_cum": FROZEN_M_CUM,
        "combo_layer_cells": FROZEN_COMBO_CELLS,
        "factor_cells": FROZEN_FACTOR_CELLS,
        "m_batch": FROZEN_M_BATCH,
        "m": FROZEN_M,
        "alpha_bonf": meta["alpha_bonf"],
        "alpha_sensitivity_ex84": meta["alpha_sensitivity_ex84"],
        "sensitivity_downgrade": bool(row.get("sensitivity_downgrade", False)),
        "multiple_testing": {
            "main": {"m": FROZEN_M, "alpha_bonf": ALPHA_BONF,
                     "z_equiv": float(engine.stats.norm.isf(ALPHA_BONF / 2.0))},
            "sensitivity_disclosure_ex84": {
                "m": FROZEN_M - FROZEN_COMBO_CELLS, "alpha": ALPHA_SENS_EX84,
                "z_equiv": float(engine.stats.norm.isf(ALPHA_SENS_EX84 / 2.0))},
            "note": "154 裁定两列并列披露；主判永远以 m=728 / alpha_Bonf 为准，"
                    "对照列不替代主判；Holm/BH 仅诊断",
        },
        "multiple_testing_diagnostics": {
            "alpha": ALPHA, "m_family": 1,
            "holm_passed": ["zb_cnt_30d"] if row.get("pass_holm") else [],
            "bh_passed": ["zb_cnt_30d"] if row.get("pass_bh") else [],
            "method": "Holm step-down / BH step-up (FDR 0.05); diagnostic only, not a gate",
        },
        "gates": gates,
        "gate_details": gate_details,
        "bonferroni_pass": bool(row.get("pass_main")),
        "passed": passed,
        "rejected": not passed,
        "reject_reason": row.get("reject_reason") or ("" if passed else "未过门槛"),
        "metrics": row["metrics"],
        "row": row,
        "rows": [row],
        "freeze": meta,
        "base_factor": base_factor,
        "pit_rebalances": n_rebs,
        "universe_rows_loaded": universe_rows,
        "exec_stats": {
            "stat_dates": ctx_stat_dates,
            "logs_total": ctx_logs_total,
            "dropped_untradable": ctx_dropped,
            "executed_count": ctx_executed,
        },
    }
    return result


def _write_csv(path: str, row: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    fieldnames = [
        "cell_id", "direction", "flip_allowed", "horizon", "periods",
        "ic", "rankic", "icir_ann", "t_eff", "p_value", "alpha_bonf",
        "raw_ic", "raw_rankic", "raw_icir_ann", "raw_t_eff",
        "alpha_sensitivity_ex84", "bonferroni_pass", "sensitivity_downgrade",
        "passed", "G1", "G2", "G3", "G4", "G5", "G6", "G7",
        "monotonicity", "corr_max", "decay", "g5_ret_used", "reject_reason",
    ]
    rec = {
        "cell_id": row.get("factor_id"),
        "direction": row.get("direction"),
        "flip_allowed": row.get("flip_allowed"),
        "horizon": row.get("horizon"),
        "periods": row.get("periods"),
        "ic": row.get("ic"),
        "rankic": row.get("rankic"),
        "icir_ann": row.get("icir_ann"),
        "t_eff": row.get("t_eff"),
        "p_value": row.get("p_value"),
        "alpha_bonf": row.get("alpha_bonf"),
        "raw_ic": row.get("raw_ic"),
        "raw_rankic": row.get("raw_rankic"),
        "raw_icir_ann": row.get("raw_icir_ann"),
        "raw_t_eff": row.get("raw_t_eff"),
        "alpha_sensitivity_ex84": row.get("alpha_sensitivity_ex84"),
        "bonferroni_pass": row.get("pass_main"),
        "sensitivity_downgrade": row.get("sensitivity_downgrade"),
        "passed": row.get("passed"),
        "G1": (row.get("gates") or {}).get("G1"),
        "G2": (row.get("gates") or {}).get("G2"),
        "G3": (row.get("gates") or {}).get("G3"),
        "G4": (row.get("gates") or {}).get("G4"),
        "G5": (row.get("gates") or {}).get("G5"),
        "G6": (row.get("gates") or {}).get("G6"),
        "G7": (row.get("gates") or {}).get("G7"),
        "monotonicity": row.get("monotonicity"),
        "corr_max": row.get("corr_max"),
        "decay": row.get("decay"),
        "g5_ret_used": row.get("g5_ret_used"),
        "reject_reason": row.get("reject_reason"),
    }
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        w.writerow(rec)


def _fmt(v) -> str:
    if v is None:
        return "NA"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def _write_md(path: str, res: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    row = res["rows"][0]
    gd = res["gate_details"]
    rz = float(engine.stats.norm.isf(ALPHA_BONF / 2.0))
    rz2 = float(engine.stats.norm.isf(ALPHA_SENS_EX84 / 2.0))
    lines = [
        "# C-1 zb_cnt_30d IS 检验报告（批次 SL2-C1-01）",
        "",
        "- 因子：`zb_cnt_30d`（炸板轴 · 适配，`stock_zhaaban`，30 自然日 `[rb-29, rb]` 含端点，"
        "同日同码去重计 1，无事件不入截面，与 PIT 名册交集后 `MIN_N=30`）",
        f"- 方向：预注册 `negative`，检验用正向等价 `F = -zb_cnt_30d`（`flip_allowed=false`，不得事后翻向）",
        f"- 持有期：H={H}；IS 窗口：{IS_START} ~ {IS_END}；数据起点：{DATA_START}（LOOKBACK_DAYS={engine.LOOKBACK_DAYS}）",
        f"- 格数：1 格（factor_cells={res['factor_cells']}，combo_layer_cells={res['combo_layer_cells']}，"
        f"m_batch={res['m_batch']}，m_cum={res['m_cum']}，m={res['m']}）",
        "",
        "## 多重检验与 154 裁定双列披露",
        "",
        f"- 主判列（计入组合层 84）：m=728，`alpha_Bonf=0.05/728={ALPHA_BONF:.12g}`（z≈{rz:.4f}）",
        f"- 对照列（不计组合层 84，敏感性披露，不替代主判）：m=644，`alpha_sensitivity_ex84=0.05/644={ALPHA_SENS_EX84:.12g}`（z≈{rz2:.4f}）",
        f"- `sensitivity_downgrade={_fmt(res['sensitivity_downgrade'])}`（主判过而对照不过时为 true，降级警示）",
        "- Holm / BH（FDR 0.05）仅诊断输出，不替代 Bonferroni 主判",
        "",
        "## 样本",
        "",
        f"- periods={res['sample']['periods']}，observations={res['sample']['observations']}，"
        f"MIN_N={res['sample']['min_n']}，signal_dates={res['sample']['signal_dates']}",
        f"- 不足 MIN_N 被丢弃日期数={res['sample']['dates_dropped_min_n']}，"
        f"无事件票排除累计={res['sample']['zero_event_excluded']}",
        "",
        "## 主检验列（同时列 raw zb_cnt_30d 与 F = -zb_cnt_30d）",
        "",
        "| 口径 | IC | RankIC | ICIR_ann | t_eff | p_value |",
        "|---|---|---|---|---|---|",
        f"| F = -zb_cnt_30d（入 G1–G7） | {_fmt(row.get('ic'))} | {_fmt(row.get('rankic'))} | "
        f"{_fmt(row.get('icir_ann'))} | {_fmt(row.get('t_eff'))} | {_fmt(row.get('p_value'))} |",
        f"| raw zb_cnt_30d（报告并列） | {_fmt(row.get('raw_ic'))} | {_fmt(row.get('raw_rankic'))} | "
        f"{_fmt(row.get('raw_icir_ann'))} | {_fmt(row.get('raw_t_eff'))} | {_fmt(row.get('p_value'))} |",
        "",
        f"- Bonferroni 主判：`bonferroni_pass={_fmt(res['bonferroni_pass'])}`"
        f"（p={_fmt(row.get('p_value'))} vs alpha_Bonf={ALPHA_BONF:.12g}）",
        f"- 最终结论：`passed={_fmt(res['passed'])}`，`rejected={_fmt(res['rejected'])}`，"
        f"淘汰理由：{res.get('reject_reason') or '无'}",
        "",
        "## 逐门结论（G1–G7）",
        "",
        "| 门 | 结论 | 值 | 门槛/说明 |",
        "|---|---|---|---|",
        f"| G1 | {_fmt(gd['G1']['pass'])} | IC={_fmt(row.get('ic'))}, RankIC={_fmt(row.get('rankic'))} | {gd['G1']['threshold']} |",
        f"| G2 | {_fmt(gd['G2']['pass'])} | {_fmt(row.get('icir_ann'))} | {gd['G2']['threshold']} |",
        f"| G3 | {_fmt(gd['G3']['pass'])} | {_fmt(row.get('t_eff'))} | {gd['G3']['threshold']} |",
        f"| G4 | 诊断 | monotonicity={_fmt(row.get('monotonicity'))} | {gd['G4']['threshold']} |",
        f"| G5 | {_fmt(gd['G5']['pass'])} | net_ret={_fmt(row.get('g5_ret_used'))} | {gd['G5']['threshold']} |",
        f"| G6 | {_fmt(gd['G6']['pass'])} | decay={_fmt(row.get('decay'))} | {gd['G6']['threshold']} |",
        f"| G7 | {_fmt(gd['G7']['pass'])} | corr_max={_fmt(row.get('corr_max'))} | {gd['G7']['threshold']} |",
        f"| Bonferroni | {_fmt(res['bonferroni_pass'])} | p={_fmt(row.get('p_value'))} | {gd['Bonferroni']['threshold']} |",
        "",
        "## G4 / G7 诊断输出（非阻塞）",
        "",
        f"- G4 单调性诊断（仅输出不卡）：monotonicity={_fmt(row.get('monotonicity'))}",
        f"- G7 相关性/中性化诊断（对照 custom_factor_registry 唯一登记行 gtja191_171）："
        f"corr_max={_fmt(row.get('corr_max'))}，gate={_fmt((row.get('gates') or {}).get('G7'))}",
        "",
        "## 淘汰理由",
        "",
        f"- {res.get('reject_reason') or ('无（通过）' if res['passed'] else '未过门槛')}",
        "",
        f"## 冻结校验",
        "",
        f"- 冻结件 MD5={FROZEN_DOC_MD5}（{FROZEN_DOC_REL}）",
        f"- 名册 MD5={ROSTER_MD5}（{ROSTER_REL}）",
        f"- 账本 MD5={LEDGER_MD5}（{LEDGER_REL}，执行方只读未改）",
        "",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def cmd_screen(args) -> int:
    try:
        meta = verify_c1_freeze(args)
    except Exception as exc:  # noqa: BLE001 - 冻结/参数不符必须 fail-closed
        print(f"[screen] 拒绝起跑（fail-closed）：{type(exc).__name__}: {exc}")
        return 2
    try:
        res = _screen_run(meta)
    except Exception as exc:  # noqa: BLE001
        print(f"[screen] 执行失败：{type(exc).__name__}: {exc}")
        return 1
    _write_json(args.json_out, res)
    _write_csv(args.csv_out, res["rows"][0])
    _write_md(args.md_out, res)
    print(f"[screen] batch={res['batch']} n_cells={res['n_cells']} m={res['m']} "
          f"alpha_bonf={res['alpha_bonf']:.12g} "
          f"alpha_sensitivity_ex84={res['alpha_sensitivity_ex84']:.12g} "
          f"passed={res['passed']} rejected={res['rejected']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="SL-DEV-071 C-1 zb_cnt_30d IS 检验入口")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("calibrate")
    pc.add_argument("--json-out", required=True)
    pc.set_defaults(func=cmd_calibrate)

    pp = sub.add_parser("probe")
    pp.add_argument("--json-out", required=True)
    pp.set_defaults(func=cmd_probe)

    ps = sub.add_parser("probes")
    ps.add_argument("--json-out", required=True)
    ps.set_defaults(func=cmd_probes)

    sc = sub.add_parser("screen")
    sc.add_argument("--frozen-batch", default=None)
    sc.add_argument("--frozen-m-cum", type=int, default=None)
    sc.add_argument("--frozen-combo-cells", type=int, default=None)
    sc.add_argument("--frozen-factor-cells", type=int, default=None)
    sc.add_argument("--frozen-m", type=int, default=None)
    sc.add_argument("--json-out", required=True)
    sc.add_argument("--csv-out", required=True)
    sc.add_argument("--md-out", required=True)
    sc.set_defaults(func=cmd_screen)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())