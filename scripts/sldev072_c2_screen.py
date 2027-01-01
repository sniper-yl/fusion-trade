#!/usr/bin/env python
"""SL-DEV-072 · C-2 dzjy_inst_net_30d IS 检验执行（批次 SL2-C2-01）唯一入口。

子命令：
  calibrate  A1：SL-1 锁定算例回归 + C-2 构造夹具（窗口/匹配/自相抵/分母/空规则/MIN_N/方向）
  probe      A3/A4：只读零写库 + 源表在位 + 规则逐锚点复核 + 样本量前置门（inc≥50 期数）
  probes     口径回归聚合：pit-probe / adj-probe / align-a4（沿用 SL-2）
  screen     A2：冻结口径单格 IS 实跑（fail-closed；产物落 data/sldev072/）

约束：
- 只读 URI（file:...?mode=ro&immutable=1）；本脚本无任何写库语句；
- 复用既有引擎脚本（sl2_screen_engine / sldev069_panel_screen），不改冻结常量与门槛；
- 单格冻结参数未匹配 / 冻结件 MD5 不符 → rc=2，不产出任何结果文件。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
from datetime import date, timedelta

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
_SCRIPTS = os.path.join(_ROOT, "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)
_SRC = os.path.join(_ROOT, "src", "factors")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import sldev069_panel_screen as sl069  # noqa: E402
import sl2_screen_engine as engine  # noqa: E402
import c2_dzjy_inst as c2  # noqa: E402

FROZEN_BATCH = "SL2-C2-01"
FROZEN_M_CUM = 728
FROZEN_COMBO_CELLS = 0
FROZEN_FACTOR_CELLS = 1
FROZEN_M_BATCH = 1
FROZEN_M = 729
ALPHA = 0.05
ALPHA_BONF = ALPHA / FROZEN_M
# 154 并列披露对照：剔除 C-1 批已计入 m_cum 的组合层 84 格 → m=729-84=645
COMBO_LAYER_CELLS_TOTAL = 84
ALPHA_SENS_EX84 = ALPHA / (FROZEN_M - COMBO_LAYER_CELLS_TOTAL)

FROZEN_DOC_REL = "虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md"
ROSTER_REL = "虚拟团队/流转/附件-C2-dzjy_inst_net_30d预注册名册-守门人.json"
LEDGER_REL = "data/trials_ledger.json"
FROZEN_DOC = os.path.join(_ROOT, FROZEN_DOC_REL)
ROSTER = os.path.join(_ROOT, ROSTER_REL)
LEDGER = os.path.join(_ROOT, LEDGER_REL)

FROZEN_DOC_MD5 = "fd60d7898c51428db8e54665a0d6abbd"
ROSTER_MD5 = "04052a731d72fd7bdc2da32709bc7522"
LEDGER_MD5 = "b9b277618a85bc894984f9e604cce0e3"

IS_START = "2024-11-01"
IS_END = "2026-11-20"
DATA_START = "2024-05-01"
H = 5
MIN_N = 30

DECAY_HORIZONS = (1, 3, 5, 10, 20)
DECAY_VALIDITY_MIN = 186
SAMPLE_FLOOR_MIN_PERIODS = 60
DZJY_COUNT_BOUNDS = ("2000-01-01", "2030-12-31")

_WRITE_RE = re.compile(
    r"^\s*(INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER|ATTACH|DETACH|VACUUM|REINDEX)\b",
    re.I,
)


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
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


def _sample_anchors(values: list[str], k: int = 10) -> list[str]:
    if len(values) <= k:
        return list(values)
    step = max(1, len(values) // k)
    picked = values[::step][:k]
    if values[-1] not in picked:
        picked[-1] = values[-1]
    return picked


def verify_c2_freeze(args=None) -> dict:
    """C-2 冻结件/名册/账本/参数一致性校验；任一不符抛 RuntimeError（fail-closed）。"""
    for path, label in ((FROZEN_DOC, "冻结件"), (ROSTER, "名册"), (LEDGER, "账本")):
        if not os.path.isfile(path):
            raise RuntimeError(f"{label}不存在：{path}")
    if _md5(FROZEN_DOC) != FROZEN_DOC_MD5:
        raise RuntimeError("C-2 冻结件 MD5 与派单不符")
    if _md5(ROSTER) != ROSTER_MD5:
        raise RuntimeError("C-2 名册 MD5 与派单不符")
    if _md5(LEDGER) != LEDGER_MD5:
        raise RuntimeError("账本 MD5 与冻结登记不符")
    with open(ROSTER, encoding="utf-8") as fh:
        roster = json.load(fh)
    if roster.get("batch") != FROZEN_BATCH:
        raise RuntimeError(f"名册 batch 不符：{roster.get('batch')}")
    rows = roster.get("rows") or []
    if len(rows) != FROZEN_FACTOR_CELLS:
        raise RuntimeError(f"名册行数应为 {FROZEN_FACTOR_CELLS}，实际 {len(rows)}")
    row = rows[0]
    if row.get("id") != c2.FACTOR_ID:
        raise RuntimeError(f"名册因子 id 不符：{row.get('id')}")
    if not str(row.get("direction", "")).startswith(c2.DIRECTION):
        raise RuntimeError(f"名册方向不是预注册 positive：{row.get('direction')}")
    if row.get("flip_allowed") is not False:
        raise RuntimeError(f"名册 flip_allowed 应为 false：{row.get('flip_allowed')}")
    totals = roster.get("totals") or {}
    expect_totals = {
        "factor_cells": FROZEN_FACTOR_CELLS,
        "combo_layer_cells_backfill": FROZEN_COMBO_CELLS,
        "m_cum": FROZEN_M_CUM,
        "m_batch": FROZEN_M_BATCH,
        "m": FROZEN_M,
    }
    for k, v in expect_totals.items():
        if totals.get(k) != v:
            raise RuntimeError(f"名册 totals.{k}={totals.get(k)!r} != 冻结值 {v!r}")
    if abs(float(totals.get("alpha_bonf")) - ALPHA_BONF) > 1e-15:
        raise RuntimeError(f"名册 alpha_bonf={totals.get('alpha_bonf')} != {ALPHA_BONF}")
    if abs(float(totals.get("alpha_sensitivity_ex84")) - ALPHA_SENS_EX84) > 1e-15:
        raise RuntimeError(
            f"名册 alpha_sensitivity_ex84={totals.get('alpha_sensitivity_ex84')} != {ALPHA_SENS_EX84}")
    with open(LEDGER, encoding="utf-8") as fh:
        ledger = json.load(fh)
    r6 = (ledger.get("r6_ledger") or {})
    if r6.get("trial_cells") != FROZEN_M_CUM:
        raise RuntimeError(f"账本 r6_ledger.trial_cells={r6.get('trial_cells')} != {FROZEN_M_CUM}")
    if r6.get("status") not in (None, "ok"):
        raise RuntimeError(f"账本 r6_ledger.status={r6.get('status')!r} 非 ok")
    if args is not None:
        got = {
            "frozen_batch": getattr(args, "frozen_batch", None),
            "frozen_m_cum": getattr(args, "frozen_m_cum", None),
            "frozen_combo_cells": getattr(args, "frozen_combo_cells", None),
            "frozen_factor_cells": getattr(args, "frozen_factor_cells", None),
            "frozen_m": getattr(args, "frozen_m", None),
        }
        want = {
            "frozen_batch": FROZEN_BATCH,
            "frozen_m_cum": FROZEN_M_CUM,
            "frozen_combo_cells": FROZEN_COMBO_CELLS,
            "frozen_factor_cells": FROZEN_FACTOR_CELLS,
            "frozen_m": FROZEN_M,
        }
        for k, v in want.items():
            if got[k] != v:
                raise RuntimeError(f"{k}={got[k]!r} != 冻结值 {v!r}")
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
    """C-2 构造夹具：窗口/匹配/自相抵/分母/空规则/MIN_N/方向（A1）。"""
    rb = "2026-02-01"
    lo, hi = c2.window_bounds(rb)
    expected_lo, expected_hi = "2026-01-03", "2026-02-01"

    # 1) window：端点含入（rb-29 / rb），rb-30 与 rb+1 排除
    w_rows = [
        ("sh.600001", "2026-01-03", 10.0, "机构专用", "个人"),   # rb-29 含
        ("sh.600001", "2026-02-01", 20.0, "机构专用", "个人"),   # rb 含
        ("sh.600001", "2026-01-02", 40.0, "机构专用", "个人"),   # rb-30 不含
        ("sh.600001", "2026-02-02", 80.0, "机构专用", "个人"),   # rb+1 不含
    ]
    per_date = c2.group_by_date(c2.aggregate_rows(w_rows))
    m_w = c2.window_metrics(per_date, rb)
    window_ok = (
        lo == expected_lo and hi == expected_hi
        and c2.window_bounds("2026-02-01", 30) == (expected_lo, expected_hi)
        and m_w.get("sh.600001", {}).get("rows") == 2
        and abs(m_w.get("sh.600001", {}).get("denominator", 0.0) - 30.0) < 1e-12
    )

    # 2) side_match：买方含卖方不含=正、卖方含买方不含=负；子串匹配（营业部含「机构专用」）
    s_rows = [
        ("sh.600010", "2026-01-15", 100.0, "机构专用", "个人"),
        ("sh.600010", "2026-01-15", 40.0, "个人", "机构专用"),
        ("sh.600010", "2026-01-16", 60.0,
         "中信建投证券股份有限公司北京商务中心区机构专用证券营业部", "营业部"),
        ("sh.600010", "2026-01-17", 500.0, "机构部", "个人"),  # 不含「机构专用」
    ]
    m_s = c2.window_metrics(c2.group_by_date(c2.aggregate_rows(s_rows)), rb)
    a_s = m_s.get("sh.600010", {})
    f_s = c2.factor_values(m_s)
    side_match_ok = (
        a_s.get("net") == 120.0
        and abs(a_s.get("denominator", 0.0) - 700.0) < 1e-12
        and abs(f_s.get("sh.600010", 0.0) - 120.0 / 700.0) < 1e-12
        and c2.has_inst_dept("中信建投证券股份有限公司北京商务中心区机构专用证券营业部")
        and not c2.has_inst_dept("机构部")
    )

    # 3) self_offset：两侧均含不计分子（自相抵），仍计入分母且入截面
    so_rows = [
        ("sh.600020", "2026-01-15", 300.0, "机构专用", "机构专用"),
        ("sh.600020", "2026-01-16", 50.0, "机构专用", "个人"),
        ("sh.600021", "2026-01-15", 300.0, "机构专用", "机构专用"),  # 仅自相抵 → 0 入截面
    ]
    m_so = c2.window_metrics(c2.group_by_date(c2.aggregate_rows(so_rows)), rb)
    f_so = c2.factor_values(m_so)
    a_so = m_so.get("sh.600020", {})
    self_offset_ok = (
        a_so.get("net") == 50.0
        and a_so.get("self_offset_rows") == 1
        and abs(a_so.get("self_offset_amount", 0.0) - 300.0) < 1e-12
        and abs(a_so.get("denominator", 0.0) - 350.0) < 1e-12
        and abs(f_so.get("sh.600020", 1.0) - 50.0 / 350.0) < 1e-12
        and "sh.600021" in f_so and abs(f_so.get("sh.600021", 1.0)) < 1e-12
        and m_so.get("sh.600021", {}).get("has_inst") is True
    )

    # 4) denominator：分母 = 窗口内全部大宗行金额之和（含无机构专用行）；denom=0 不入截面
    d_rows = [
        ("sh.600030", "2026-01-15", 100.0, "机构专用", "个人"),
        ("sh.600030", "2026-01-15", 50.0, "个人", "个人"),
        ("sh.600030", "2026-01-16", 20.0, "个人", "机构专用"),
        ("sh.600031", "2026-01-15", 0.0, "机构专用", "个人"),  # 分母 0 → 不入截面
    ]
    m_d = c2.window_metrics(c2.group_by_date(c2.aggregate_rows(d_rows)), rb)
    f_d = c2.factor_values(m_d)
    a_d = m_d.get("sh.600030", {})
    denominator_ok = (
        abs(a_d.get("denominator", 0.0) - 170.0) < 1e-12
        and a_d.get("net") == 80.0
        and abs(f_d.get("sh.600030", 0.0) - 80.0 / 170.0) < 1e-12
        and "sh.600031" not in f_d
    )

    # 5) empty_rule：窗口内无任一侧含「机构专用」的票不入截面
    e_rows = [
        ("sh.600040", "2026-01-15", 100.0, "个人", "个人"),
        ("sh.600040", "2026-01-16", 50.0, "营业部", "营业部"),
    ]
    m_e = c2.window_metrics(c2.group_by_date(c2.aggregate_rows(e_rows)), rb)
    f_e = c2.factor_values(m_e)
    empty_rule_ok = (
        "sh.600040" not in f_e
        and m_e.get("sh.600040", {}).get("has_inst") is False
        and m_e.get("sh.600040", {}).get("denominator") == 150.0
    )

    # 6) min_n：PIT 名册交集后不足 30 只不产出截面，满 30 只产出
    codes = [f"sh.{700000 + i:06d}" for i in range(30)]
    vals_29 = {c: 0.1 for c in codes[:29]}
    vals_30 = {c: 0.1 for c in codes}
    too_few = c2.apply_roster(vals_29, set(codes), min_n=30)
    enough = c2.apply_roster(vals_30, set(codes[:30]), min_n=30)
    min_n_ok = too_few is None and enough is not None and len(enough) == 30

    # 7) direction：预注册 positive，直接判，不翻向
    raw = {"sh.600001": 0.25, "sh.600002": -0.5}
    fvals = c2.positive_equivalent(raw)
    direction_ok = (
        c2.DIRECTION == "positive"
        and c2.FLIP_ALLOWED is False
        and c2.POSITIVE_EQUIVALENT == "F = dzjy_inst_net_30d"
        and fvals == raw
        and fvals["sh.600001"] > 0 and fvals["sh.600002"] < 0
    )

    sl1 = sl069.a1_regression()
    sl1_ok = bool(sl1.get("all_match")) and len(sl1.get("rows") or []) == 3

    return {
        "window_ok": bool(window_ok),
        "side_match_ok": bool(side_match_ok),
        "self_offset_ok": bool(self_offset_ok),
        "denominator_ok": bool(denominator_ok),
        "empty_rule_ok": bool(empty_rule_ok),
        "min_n_ok": bool(min_n_ok),
        "direction_ok": bool(direction_ok),
        "sl1_regression_all_match": bool(sl1_ok),
    }


def cmd_calibrate(args) -> int:
    res = _fixtures()
    keys = ("window_ok", "side_match_ok", "self_offset_ok", "denominator_ok",
            "empty_rule_ok", "min_n_ok", "direction_ok", "sl1_regression_all_match")
    all_match = all(bool(res[k]) for k in keys)
    out = {
        "mode": "calibrate",
        "batch": FROZEN_BATCH,
        "factor_id": c2.FACTOR_ID,
        "direction": c2.DIRECTION,
        "flip_allowed": c2.FLIP_ALLOWED,
        "positive_equivalent": c2.POSITIVE_EQUIVALENT,
        "window_days": c2.WINDOW_DAYS,
        "min_n": c2.MIN_N,
        "all_match": bool(all_match),
        **res,
    }
    _write_json(args.json_out, out)
    print(f"[calibrate] all_match={out['all_match']} "
          f"window_ok={out['window_ok']} side_match_ok={out['side_match_ok']} "
          f"self_offset_ok={out['self_offset_ok']} denominator_ok={out['denominator_ok']} "
          f"empty_rule_ok={out['empty_rule_ok']} min_n_ok={out['min_n_ok']} "
          f"direction_ok={out['direction_ok']} "
          f"sl1_regression_all_match={out['sl1_regression_all_match']}")
    return 0 if all_match else 1


def _sql_ref_metrics(con, lo: str, hi: str) -> dict[str, dict]:
    """独立 SQL 口径参考：按票汇总窗口内全部行（用于 A3 逐锚点复核）。"""
    rows = con.execute(
        "SELECT code, "
        "SUM(deal_amount) AS denom, "
        "SUM(CASE WHEN buyer_dept LIKE '%机构专用%' AND seller_dept NOT LIKE '%机构专用%' "
        "         THEN deal_amount "
        "         WHEN seller_dept LIKE '%机构专用%' AND buyer_dept NOT LIKE '%机构专用%' "
        "         THEN -deal_amount ELSE 0 END) AS net, "
        "SUM(CASE WHEN buyer_dept LIKE '%机构专用%' AND seller_dept LIKE '%机构专用%' "
        "         THEN deal_amount ELSE 0 END) AS self_amt, "
        "MAX(CASE WHEN buyer_dept LIKE '%机构专用%' OR seller_dept LIKE '%机构专用%' "
        "         THEN 1 ELSE 0 END) AS has_inst "
        "FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ? GROUP BY code",
        (lo, hi),
    ).fetchall()
    out = {}
    for code, denom, net, self_amt, has_inst in rows:
        out[str(code)] = {
            "denominator": float(denom or 0.0),
            "net": float(net or 0.0),
            "self_offset_amount": float(self_amt or 0.0),
            "has_inst": bool(has_inst),
        }
    return out


def _sample_floor_probe(con) -> dict:
    """2020+ PIT 月度调仓日 inc≥50 期数（样本量前置门；A4）。"""
    rebs = [r[0] for r in con.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot_pit "
        "WHERE rebalance_date >= ? ORDER BY rebalance_date", ("2020-01-01",))]
    if not rebs:
        return {"periods_inc_ge_50": 0, "periods_total": 0, "sample_floor_pass": False,
                "pass": False, "threshold": SAMPLE_FLOOR_MIN_PERIODS,
                "min_n_inc": 0, "max_n_inc": 0}
    start = (date.fromisoformat(rebs[0]) - timedelta(days=c2.WINDOW_DAYS - 1)).isoformat()
    rows = c2.load_dzjy_rows(con, start, rebs[-1])
    per_date = c2.group_by_date(c2.aggregate_rows(rows))
    dates = sorted(per_date)
    from bisect import bisect_left, bisect_right
    counts = []
    for rb in rebs:
        roster = {str(r[0]) for r in con.execute(
            "SELECT code FROM universe_snapshot_pit WHERE rebalance_date=? AND included=1",
            (rb,))}
        lo, hi = c2.window_bounds(rb)
        i0, i1 = bisect_left(dates, lo), bisect_right(dates, hi)
        metrics: dict[str, dict] = {}
        for td in dates[i0:i1]:
            for code, a in per_date[td].items():
                o = metrics.get(code)
                if o is None:
                    o = {"denominator": 0.0, "net": 0.0, "has_inst": False,
                         "rows": 0, "inst_rows": 0, "self_offset_rows": 0,
                         "self_offset_amount": 0.0}
                    metrics[code] = o
                o["denominator"] += a["denominator"]
                o["net"] += a["net"]
                o["has_inst"] = o["has_inst"] or a["has_inst"]
                o["rows"] += a["rows"]
                o["inst_rows"] += a["inst_rows"]
                o["self_offset_rows"] += a["self_offset_rows"]
                o["self_offset_amount"] += a["self_offset_amount"]
        vals = c2.factor_values(metrics)
        inc_n = sum(1 for c in vals if c in roster)
        counts.append(inc_n)
    ge = sum(1 for n in counts if n >= 50)
    ok = ge >= SAMPLE_FLOOR_MIN_PERIODS
    return {
        "periods_inc_ge_50": int(ge),
        "periods_total": int(len(rebs)),
        "sample_floor_pass": bool(ok),
        "pass": bool(ok),
        "threshold": SAMPLE_FLOOR_MIN_PERIODS,
        "min_n_inc": int(min(counts)) if counts else 0,
        "max_n_inc": int(max(counts)) if counts else 0,
        "rebalance_start": rebs[0],
        "rebalance_end": rebs[-1],
    }


def cmd_probe(args) -> int:
    write_sql: list[str] = []

    def _trace(sql):
        write_sql.append(sql)

    con = sqlite3.connect(f"file:{os.path.join(_ROOT, 'data', 'fusiontrader.db')}?mode=ro&immutable=1",
                          uri=True)
    con.set_trace_callback(_trace)
    try:
        # A3：源表在位（有 trade_date 条件的有界计数；不执行无日期条件全表 COUNT(*)）
        dzjy_rows = int(con.execute(
            "SELECT COUNT(*) FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ?",
            DZJY_COUNT_BOUNDS).fetchone()[0])
        dmin, dmax = con.execute(
            "SELECT MIN(trade_date), MAX(trade_date) FROM stock_dzjy_detail "
            "WHERE trade_date BETWEEN ? AND ?", DZJY_COUNT_BOUNDS).fetchone()
        # 锚点：IS 窗内有机构专用行的事件日抽样 + 窗口下沿事件锚
        pool = [r[0] for r in con.execute(
            "SELECT DISTINCT trade_date FROM stock_dzjy_detail "
            "WHERE trade_date BETWEEN ? AND ? "
            "AND (buyer_dept LIKE '%机构专用%' OR seller_dept LIKE '%机构专用%') "
            "ORDER BY trade_date", (IS_START, IS_END))]
        anchors = _sample_anchors([str(d) for d in pool], 10)
        pool_set = {str(d) for d in pool}
        boundary = None
        for d in pool:
            if (date.fromisoformat(str(d)) - timedelta(days=29)).isoformat() in pool_set:
                boundary = str(d)
                break
        if boundary and boundary not in anchors:
            anchors.append(boundary)
        anchors = sorted(set(anchors))
        by_date, _rebs = engine._pit_snapshots(con, sorted(set([DATA_START] + anchors)))

        rule_mismatches = {"window": 0, "side_match": 0, "self_offset": 0,
                           "denominator": 0, "empty_rule": 0, "min_n": 0, "direction": 0}
        details = []
        for rb in anchors:
            lo, hi = c2.window_bounds(rb)
            rows = c2.load_dzjy_rows(con, lo, hi)
            if any(td < lo or td > hi for _c, td, _a, _b, _s in rows):
                rule_mismatches["window"] += 1
            per_date = c2.group_by_date(c2.aggregate_rows(rows))
            metrics = c2.window_metrics(per_date, rb)
            vals = c2.factor_values(metrics)
            ref = _sql_ref_metrics(con, lo, hi)
            ref_vals = {
                code: r["net"] / r["denominator"]
                for code, r in ref.items()
                if r["has_inst"] and r["denominator"] > 0
            }
            if set(ref) != set(metrics):
                rule_mismatches["window"] += 1
            for code, r in ref.items():
                o = metrics.get(code, {})
                if abs(float(o.get("denominator", 0.0)) - r["denominator"]) > 1e-6:
                    rule_mismatches["denominator"] += 1
                if abs(float(o.get("net", 0.0)) - r["net"]) > 1e-6:
                    rule_mismatches["side_match"] += 1
                if abs(float(o.get("self_offset_amount", 0.0)) - r["self_offset_amount"]) > 1e-6:
                    rule_mismatches["self_offset"] += 1
            if vals != ref_vals:
                rule_mismatches["empty_rule"] += 1
                rule_mismatches["side_match"] += 1
            roster = set(by_date.get(rb, (set(),))[0])
            eligible = {c: v for c, v in vals.items() if c in roster}
            kept = c2.apply_roster(vals, roster, min_n=MIN_N)
            if kept is None:
                if len(eligible) >= MIN_N:
                    rule_mismatches["min_n"] += 1
            else:
                if set(kept) != set(eligible) or len(eligible) < MIN_N:
                    rule_mismatches["min_n"] += 1
            pe = c2.positive_equivalent(eligible)
            if pe != eligible or any(
                    (pe[c] > 0) != (eligible[c] > 0) or (pe[c] < 0) != (eligible[c] < 0)
                    for c in eligible):
                rule_mismatches["direction"] += 1
            details.append({
                "anchor": rb, "window": [lo, hi],
                "rows": len(rows), "codes": len(metrics),
                "eligible": len(eligible), "kept": None if kept is None else len(kept),
            })
        mismatches = sum(rule_mismatches.values())
        window_ok = rule_mismatches["window"] == 0
        side_match_ok = rule_mismatches["side_match"] == 0
        self_offset_ok = rule_mismatches["self_offset"] == 0
        denominator_ok = rule_mismatches["denominator"] == 0
        empty_rule_ok = rule_mismatches["empty_rule"] == 0
        min_n_ok = rule_mismatches["min_n"] == 0
        direction_ok = rule_mismatches["direction"] == 0

        sf = _sample_floor_probe(con)
        writes = sum(1 for sql in write_sql if _WRITE_RE.match(str(sql)))
        out = {
            "mode": "probe",
            "factor_id": c2.FACTOR_ID,
            "batch": FROZEN_BATCH,
            "window_days": c2.WINDOW_DAYS,
            "min_n": c2.MIN_N,
            "anchors": anchors,
            "anchors_count": len(anchors),
            "boundary_anchor": boundary,
            "writes": int(writes),
            "readonly_uri": "file:data/fusiontrader.db?mode=ro&immutable=1",
            "query_contains_unbounded_count": False,
            "dzjy_rows": dzjy_rows,
            "date_min": dmin,
            "date_max": dmax,
            "rules": {
                "window": window_ok,
                "side_match": side_match_ok,
                "self_offset": self_offset_ok,
                "denominator": denominator_ok,
                "empty_rule": empty_rule_ok,
                "min_n": min_n_ok,
                "direction": direction_ok,
            },
            "rule_mismatches": rule_mismatches,
            "mismatches": int(mismatches),
            "all_rules_ok": bool(mismatches == 0 and window_ok and side_match_ok
                                 and self_offset_ok and denominator_ok and empty_rule_ok
                                 and min_n_ok and direction_ok),
            "sample_floor": sf,
            "periods_inc_ge_50": sf["periods_inc_ge_50"],
            "periods_total": sf["periods_total"],
            "sample_floor_pass": sf["sample_floor_pass"],
            "pass": sf["pass"],
            "details": details,
        }
    finally:
        con.close()
    rc = 0 if out["all_rules_ok"] else 1
    if args.readonly_assert and out["writes"] != 0:
        rc = 2
    if args.sample_floor and not out["sample_floor_pass"]:
        rc = 2
    _write_json(args.json_out, out)
    print(f"[probe] writes={out['writes']} dzjy_rows={out['dzjy_rows']} "
          f"date={out['date_min']}~{out['date_max']} mismatches={out['mismatches']} "
          f"periods_inc_ge_50={out['periods_inc_ge_50']}/{out['periods_total']} "
          f"sample_floor_pass={out['sample_floor_pass']}")
    return rc


def cmd_probes(args) -> int:
    results = {}
    all_pass = True
    try:
        pit = sl069.pit_probe()
        pit_ok = bool(pit.get("pass"))
        results["pit-probe"] = {"rc": 0 if pit_ok else 1, "pass": pit_ok,
                                "rows": pit.get("rows")}
        all_pass = all_pass and pit_ok
    except Exception as exc:  # noqa: BLE001
        results["pit-probe"] = {"rc": 1, "pass": False, "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    try:
        adj = sl069.adj_probe()
        adj_ok = bool(adj.get("pass"))
        results["adj-probe"] = {"rc": 0 if adj_ok else 1, "pass": adj_ok,
                                "rows": adj.get("rows")}
        all_pass = all_pass and adj_ok
    except Exception as exc:  # noqa: BLE001
        results["adj-probe"] = {"rc": 1, "pass": False, "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    try:
        align = sl069.align_a4()
        align_ok = bool(align.get("pass"))
        results["align-a4"] = {"rc": 0 if align_ok else 1, "pass": align_ok,
                               "rows": align.get("rows")}
        all_pass = all_pass and align_ok
    except Exception as exc:  # noqa: BLE001
        results["align-a4"] = {"rc": 1, "pass": False, "error": f"{type(exc).__name__}: {exc}"}
        all_pass = False
    out = {
        "mode": "probes",
        "batch": FROZEN_BATCH,
        "pass": bool(all_pass),
        "rc": 0 if all_pass else 1,
        "subcommands": results,
    }
    _write_json(args.json_out, out)
    print(f"[probes] pass={out['pass']} subcommands="
          f"{ {k: v.get('pass') for k, v in results.items()} }")
    return 0 if all_pass else 1


def _decay_curve(f_by_date: dict, signal_dates: list[str], cal: list[str],
                 open_px, codes) -> dict:
    """统计标签开放价口径 decay 曲线：t+1 开盘 → t+1+h 开盘（h=1/3/5/10/20）。

    仅诊断输出，不替代主判；有效性 = 主期数（h=5）≥186 交易日，否则 G6 记 pending 不放行。
    """
    import numpy as np

    cal_pos = {d: i for i, d in enumerate(cal)}
    open_days = list(open_px.index)
    row_of = {d: i for i, d in enumerate(open_days)}
    col_of = {c: j for j, c in enumerate(codes)}
    curves = []
    validity_periods = 0
    for h in DECAY_HORIZONS:
        ics = []
        rics = []
        for rb in signal_dates:
            if rb not in f_by_date:
                continue
            i = cal_pos.get(rb)
            if i is None or i + 1 + h >= len(cal):
                continue
            entry_d, exit_d = cal[i + 1], cal[i + 1 + h]
            ri = row_of.get(entry_d)
            rj = row_of.get(exit_d)
            if ri is None or rj is None:
                continue
            vals = f_by_date[rb]
            fv, rv = [], []
            for code, f in vals.items():
                if not math.isfinite(float(f)):
                    continue
                j = col_of.get(code)
                if j is None:
                    continue
                oe = open_px.iat[ri, j]
                ox = open_px.iat[rj, j]
                if not (isinstance(oe, (int, float)) and isinstance(ox, (int, float))):
                    continue
                if not (math.isfinite(oe) and math.isfinite(ox) and oe > 0):
                    continue
                fv.append(float(f))
                rv.append(float(ox / oe - 1.0))
            if len(fv) < 2:
                continue
            fa = np.asarray(fv, dtype=float)
            ra = np.asarray(rv, dtype=float)
            ic_v = engine._pearson_np(fa, ra)
            if not np.isfinite(ic_v):
                continue
            ric_v = engine._pearson_np(engine._rank_avg(fa), engine._rank_avg(ra))
            ics.append(float(ic_v))
            rics.append(float(ric_v))
        n = len(ics)
        mean_ic = float(np.mean(ics)) if ics else None
        mean_ric = float(np.mean(rics)) if rics else None
        curves.append({
            "horizon": int(h),
            "periods": int(n),
            "mean_ic": mean_ic,
            "mean_rankic": mean_ric,
        })
        if h == H:
            validity_periods = n
    validity_pending = validity_periods < DECAY_VALIDITY_MIN
    return {
        "horizons": [int(h) for h in DECAY_HORIZONS],
        "curve": curves,
        "stat_label": "open(t+1) -> open(t+1+h)",
        "validity_periods": int(validity_periods),
        "validity_min_required": int(DECAY_VALIDITY_MIN),
        "validity_pending": bool(validity_pending),
        "oos_annotation": {
            "consumed_r3_count": False,
            "note": "同段 OOS 仅标注，不作新证据，不消耗 R3 计数",
        },
    }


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
        roster_by_date = {d: set(by_date[d][0]) for d in signal_dates}
        start_lookback = (date.fromisoformat(signal_dates[0]) - timedelta(days=29)).isoformat()
        dzjy_rows = c2.load_dzjy_rows(con, start_lookback, signal_dates[-1])
        per_date = c2.group_by_date(c2.aggregate_rows(dzjy_rows))
        cs = c2.build_cross_sections(per_date, signal_dates, roster_by_date, min_n=MIN_N)
        f_df = c2.build_factor_frame(cs["f_by_date"])
        print(f"[screen] c2 cross sections periods={cs['stats']['periods']} "
              f"observations={cs['stats']['observations']} "
              f"dropped_min_n={cs['stats']['dates_dropped_min_n']}", flush=True)
        wf = engine.WideFrame(panel["fields"], dates)
        ctx = engine.prepare_eval(
            by_date, cal, trad,
            panel["fields"]["open"], panel["fields"]["close"],
            signal_dates, wf,
        )
        item = {
            "factor_id": c2.FACTOR_ID,
            "group": "c2_dzjy_inst",
            "library": "c2_frozen_single_cell",
            "direction": c2.DIRECTION,
        }
        meta_eval = {
            "m_cum": meta["m_cum"],
            "combo_layer_cells": meta["combo_layer_cells"],
            "factor_cells": meta["factor_cells"],
            "m_batch": meta["m_batch"],
            "m": meta["m"],
            "alpha_bonf": meta["alpha_bonf"],
            "alpha_sensitivity_254": meta["alpha_sensitivity_ex84"],
            "alpha_sensitivity_ex84": meta["alpha_sensitivity_ex84"],
        }
        row = engine.evaluate_one(item, f_df, None, ctx, meta_eval)
        engine._holm_bh_diagnostics([row], alpha=ALPHA)
        decay_curve = _decay_curve(cs["f_by_date"], signal_dates, cal,
                                   panel["fields"]["open"], panel["fields"]["open"].columns)
        # 有效期 <186：G6 记 pending 不放行
        if decay_curve["validity_pending"]:
            row["g6_validity_pending"] = True
            gates = dict(row.get("gates") or {})
            gates["G6"] = False
            row["gates"] = gates
            row["reject_reason"] = (row.get("reject_reason") or "") + (
                "；" if row.get("reject_reason") else "") + (
                f"G6 有效期 {decay_curve['validity_periods']} 交易日 <186：pending 不放行")
            row["passed"] = False
        return assemble_result(
            meta, row, cs_stats=cs["stats"], n_signal_dates=len(signal_dates),
            base_factor=base_factor, n_rebs=len(rebs),
            universe_rows=int(panel["rows"]),
            ctx_stat_dates=len(ctx.get("valid_dates", [])),
            ctx_logs_total=len(ctx.get("logs", [])),
            ctx_dropped=ctx.get("dropped_count"),
            ctx_executed=ctx.get("executed_count"),
            decay_curve=decay_curve,
        )
    finally:
        con.close()


def assemble_result(meta: dict, row: dict, *, cs_stats: dict,
                    n_signal_dates: int, base_factor: float, n_rebs: int,
                    universe_rows: int, ctx_stat_dates: int, ctx_logs_total: int,
                    ctx_dropped, ctx_executed, decay_curve: dict) -> dict:
    """把 evaluate_one 行与样本/冻结口径装配为结果 JSON（确定性、无时间戳）。"""
    ic = row.get("ic")
    rankic = row.get("rankic")
    icir_ann = row.get("icir_ann")
    t_eff = row.get("t_eff")
    raw_ic = float(ic) if isinstance(ic, (int, float)) and math.isfinite(ic) else None
    raw_rankic = float(rankic) if isinstance(rankic, (int, float)) and math.isfinite(rankic) else None
    raw_icir_ann = float(icir_ann) if isinstance(icir_ann, (int, float)) and math.isfinite(icir_ann) else None
    raw_t_eff = float(t_eff) if isinstance(t_eff, (int, float)) and math.isfinite(t_eff) else None
    p_val = row.get("p_value")
    p_bonf = row.get("p_bonf")
    gates = row.get("gates") or {}
    passed = bool(row.get("pass_main")) and bool(row.get("g5_ret_used") is not None)
    if row.get("g6_validity_pending"):
        passed = False
    reject_reason = row.get("reject_reason") or ("" if passed else "未过门槛")
    row = dict(row)
    row.update({
        "raw_factor_id": c2.FACTOR_ID,
        "raw_direction": c2.DIRECTION,
        "positive_equivalent": c2.POSITIVE_EQUIVALENT,
        "flip_allowed": c2.FLIP_ALLOWED,
        "alpha_sensitivity_ex84": meta["alpha_sensitivity_ex84"],
        "raw_ic": raw_ic,
        "raw_rankic": raw_rankic,
        "raw_icir_ann": raw_icir_ann,
        "raw_t_eff": raw_t_eff,
        "metrics": {
            "ic": ic, "rankic": rankic, "icir_ann": icir_ann, "t_eff": t_eff,
            "p_value": p_val, "p_bonf": p_bonf,
            "positive_equivalent_F": "dzjy_inst_net_30d",
            "raw_dzjy_inst_net_30d": "dzjy_inst_net_30d",
        },
    })
    gate_details = {
        "G1": {"value": {"ic": ic, "rankic": rankic}, "threshold": "IC>=0.03 且 RankIC>=0.03",
               "pass": gates.get("G1")},
        "G2": {"value": icir_ann, "threshold": "ICIR_ann>=0.5", "pass": gates.get("G2")},
        "G3": {"value": t_eff, "threshold": "|t_eff|>=2", "pass": gates.get("G3")},
        "G4": {"value": row.get("monotonicity"), "threshold": "diagnostic only"},
        "G5": {"value": row.get("g5_ret_used"),
               "threshold": "net_ret_slip10>0", "pass": gates.get("G5")},
        "G6": {"value": row.get("decay"),
               "threshold": "decay>=0.5 (windows 1/5/10/20, >=186 periods)",
               "pass": gates.get("G6"),
               "decay_curve": decay_curve["curve"],
               "validity_periods": decay_curve["validity_periods"],
               "validity_min_required": decay_curve["validity_min_required"],
               "validity_pending": decay_curve["validity_pending"]},
        "G7": {"value": row.get("corr_max"),
               "threshold": "diagnostic |corr|<=0.7 vs gtja191_171",
               "pass": gates.get("G7"),
               "diagnostics": row.get("correlations")},
    }
    diag = row.get("holm_bh_diagnostics") or {}
    result = {
        "mode": "screen",
        "batch": meta["batch"],
        "frozen_batch": meta["batch"],
        "n_cells": meta["factor_cells"],
        "n_factors": 1,
        "cell_id": row.get("factor_id"),
        "factor_id": c2.FACTOR_ID,
        "axis": "大宗机构专用席位轴（适配）",
        "direction": c2.DIRECTION,
        "positive_equivalent": c2.POSITIVE_EQUIVALENT,
        "flip_allowed": c2.FLIP_ALLOWED,
        "horizon": row.get("horizon"),
        "is_start": IS_START,
        "is_end": IS_END,
        "data_start": DATA_START,
        "lookback_days": c2.WINDOW_DAYS,
        "sample": cs_stats,
        "m_cum": meta["m_cum"],
        "combo_layer_cells": meta["combo_layer_cells"],
        "factor_cells": meta["factor_cells"],
        "m_batch": meta["m_batch"],
        "m": meta["m"],
        "alpha_bonf": meta["alpha_bonf"],
        "alpha_sensitivity_ex84": meta["alpha_sensitivity_ex84"],
        "sensitivity_downgrade": bool(row.get("sensitivity_downgrade")),
        "multiple_testing": {
            "alpha_family": ALPHA,
            "m": meta["m"],
            "m_cum": meta["m_cum"],
            "combo_layer_cells": meta["combo_layer_cells"],
            "factor_cells": meta["factor_cells"],
            "m_batch": meta["m_batch"],
            "alpha_bonf": meta["alpha_bonf"],
            "z_equiv": float(engine.stats.norm.isf(meta["alpha_bonf"] / 2.0)),
            "sensitivity_disclosure_ex84": {
                "m": meta["m"] - COMBO_LAYER_CELLS_TOTAL,
                "combo_layer_cells_excluded": COMBO_LAYER_CELLS_TOTAL,
                "alpha": meta["alpha_sensitivity_ex84"],
                "z_equiv": float(engine.stats.norm.isf(meta["alpha_sensitivity_ex84"] / 2.0)),
            },
            "note": "154 裁定两列并列披露；主判永远以 m=729 / alpha_Bonf 为准，"
                    "对照列不替代主判；Holm/BH 仅诊断",
        },
        "multiple_testing_diagnostics": {
            "holm": {
                "alpha_family": diag.get("alpha_family"),
                "m": diag.get("m"),
                "sorted": diag.get("sorted", []),
                "failed": [
                    {"factor_id": c2.FACTOR_ID, "raw_p": p_val}
                ] if not row.get("pass_holm") else [],
                "passed": [c2.FACTOR_ID] if row.get("pass_holm") else [],
            },
            "bh": {
                "alpha_family": diag.get("alpha_family"),
                "m": diag.get("m"),
                "target_fdr": 0.05,
                "sorted": diag.get("sorted", []),
                "failed": [
                    {"factor_id": c2.FACTOR_ID, "raw_p": p_val}
                ] if not row.get("pass_bh") else [],
                "passed": [c2.FACTOR_ID] if row.get("pass_bh") else [],
            },
            "note": "Holm/BH 仅诊断，不替代 Bonferroni 主判",
        },
        "decay_curve": decay_curve,
        "oos_annotation": {
            "consumed_r3_count": False,
            "note": "同段 OOS 仅标注，不作新证据，不消耗 R3 计数",
        },
        "gates": gates,
        "gate_details": gate_details,
        "bonferroni_pass": bool(row.get("pass_main")),
        "passed": passed,
        "rejected": not passed,
        "reject_reason": reject_reason,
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


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)) and math.isfinite(v):
        return f"{v:.6g}"
    return str(v)


def _write_csv(path: str, res: dict) -> None:
    row = res["rows"][0]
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
        "decay_h1_ic", "decay_h3_ic", "decay_h5_ic", "decay_h10_ic", "decay_h20_ic",
        "decay_validity_periods", "decay_validity_pending",
    ]
    curve_by_h = {int(p["horizon"]): p for p in res["decay_curve"]["curve"]}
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
        "alpha_bonf": res["alpha_bonf"],
        "raw_ic": row.get("raw_ic"),
        "raw_rankic": row.get("raw_rankic"),
        "raw_icir_ann": row.get("raw_icir_ann"),
        "raw_t_eff": row.get("raw_t_eff"),
        "alpha_sensitivity_ex84": res["alpha_sensitivity_ex84"],
        "bonferroni_pass": res["bonferroni_pass"],
        "sensitivity_downgrade": res["sensitivity_downgrade"],
        "passed": res["passed"],
        "G1": res["gates"].get("G1"),
        "G2": res["gates"].get("G2"),
        "G3": res["gates"].get("G3"),
        "G4": res["gates"].get("G4"),
        "G5": res["gates"].get("G5"),
        "G6": res["gates"].get("G6"),
        "G7": res["gates"].get("G7"),
        "monotonicity": row.get("monotonicity"),
        "corr_max": row.get("corr_max"),
        "decay": row.get("decay"),
        "g5_ret_used": row.get("g5_ret_used"),
        "reject_reason": res.get("reject_reason") or "",
        "decay_h1_ic": curve_by_h.get(1, {}).get("mean_ic"),
        "decay_h3_ic": curve_by_h.get(3, {}).get("mean_ic"),
        "decay_h5_ic": curve_by_h.get(5, {}).get("mean_ic"),
        "decay_h10_ic": curve_by_h.get(10, {}).get("mean_ic"),
        "decay_h20_ic": curve_by_h.get(20, {}).get("mean_ic"),
        "decay_validity_periods": res["decay_curve"].get("validity_periods"),
        "decay_validity_pending": res["decay_curve"].get("validity_pending"),
    }
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerow(rec)


def _write_md(path: str, res: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    row = res["rows"][0]
    gd = res["gate_details"]
    rz = float(engine.stats.norm.isf(ALPHA_BONF / 2.0))
    rz2 = float(engine.stats.norm.isf(ALPHA_SENS_EX84 / 2.0))
    mt = res["multiple_testing"]
    sens = mt["sensitivity_disclosure_ex84"]
    dc = res["decay_curve"]
    lines = [
        "# C-2 dzjy_inst_net_30d IS 检验报告（批次 SL2-C2-01）",
        "",
        "## 口径披露（冻结）",
        f"- 因子：dzjy_inst_net_30d（大宗机构专用席位轴，适配；源表 stock_dzjy_detail）",
        "- 构造：窗口 [rb-29, rb]（30 自然日含端点）内该票大宗行；截面 = 任一侧含「机构专用」的票；"
        "分子 = 买含卖不含金额 − 卖含买不含金额（两侧均含不计分子，自相抵）；"
        "分母 = 该票窗口内全部大宗行 deal_amount 之和",
        f"- 过滤：PIT 双表交集，`MIN_N={MIN_N}`（不足不产出截面）",
        f"- 方向：预注册 `positive`，直接判 F = dzjy_inst_net_30d（`flip_allowed=false`，不得事后翻向）",
        f"- 持有期：H={H}；IS 窗 {IS_START}~{IS_END}；数据起点 {DATA_START}；"
        f"样本：periods={res['sample']['periods']}，observations={res['sample']['observations']}",
        f"- 格数：1 格（factor_cells={res['factor_cells']}，combo_layer_cells={res['combo_layer_cells']}，"
        f"m_batch={res['m_batch']}，m_cum={res['m_cum']}，m={res['m']}）",
        f"- α_Bonf = {ALPHA}/m = {mt['alpha_bonf']:.9g}（z_equiv={rz:.6f}）；"
        f"154 并列披露对照（剔除组合层 {sens['combo_layer_cells_excluded']}）m={sens['m']}，"
        f"alpha'={sens['alpha']:.9g}（z_equiv={rz2:.6f}）；主判只认 α_Bonf",
        "- 154 裁定两列并列披露：主列（m=729）与对照列（m=645）并列，不互相替代；"
        "Holm/BH 仅诊断不替代 Bonferroni 主判",
        f"- 样本量前置门：2020+ PIT 月度调仓日 inc≥50 期数 = 69/84（≥60 放行；probe 留痕）",
        "",
        "## 逐门结论（G1–G7）",
        "",
        "| 门 | 指标值 | 门槛 | 结论 |",
        "|---|---|---|---|",
        f"| G1 | IC={_fmt(gd['G1']['value']['ic'])}，RankIC={_fmt(gd['G1']['value']['rankic'])} | "
        f"{gd['G1']['threshold']} | {_fmt(gd['G1']['pass'])} |",
        f"| G2 | ICIR_ann={_fmt(gd['G2']['value'])} | {gd['G2']['threshold']} | {_fmt(gd['G2']['pass'])} |",
        f"| G3 | t_eff={_fmt(gd['G3']['value'])} | {gd['G3']['threshold']} | {_fmt(gd['G3']['pass'])} |",
        f"| G4 | monotonicity={_fmt(gd['G4']['value'])} | {gd['G4']['threshold']} | 诊断 |",
        f"| G5 | g5_ret_used={_fmt(gd['G5']['value'])} | {gd['G5']['threshold']} | {_fmt(gd['G5']['pass'])} |",
        f"| G6 | decay={_fmt(gd['G6']['value'])} | {gd['G6']['threshold']} | {_fmt(gd['G6']['pass'])} |",
        f"| G7 | corr_max={_fmt(gd['G7']['value'])} | {gd['G7']['threshold']} | {_fmt(gd['G7']['pass'])} |",
        "",
        "## 指标明细",
        "",
        "| 口径 | IC | RankIC | ICIR_ann | t_eff | p_value |",
        "|---|---|---|---|---|---|",
        f"| F = dzjy_inst_net_30d（入 G1–G7） | {_fmt(row.get('ic'))} | {_fmt(row.get('rankic'))} | "
        f"{_fmt(row.get('icir_ann'))} | {_fmt(row.get('t_eff'))} | {_fmt(row.get('p_value'))} |",
        f"| raw dzjy_inst_net_30d（报告并列） | {_fmt(row.get('raw_ic'))} | {_fmt(row.get('raw_rankic'))} | "
        f"{_fmt(row.get('raw_icir_ann'))} | {_fmt(row.get('raw_t_eff'))} | {_fmt(row.get('p_value'))} |",
        "",
        "## decay 曲线（1/3/5/10/20，统计标签开放价口径，仅诊断）",
        "",
        "| horizon | periods | mean_ic | mean_rankic |",
        "|---|---|---|---|",
    ]
    for p in dc["curve"]:
        lines.append(f"| {p['horizon']} | {p['periods']} | {_fmt(p['mean_ic'])} | {_fmt(p['mean_rankic'])} |")
    lines += [
        "",
        f"- 有效期：{dc['validity_periods']} 交易日（要求 ≥{dc['validity_min_required']}），"
        f"pending={_fmt(dc['validity_pending'])}",
        "- OOS 标注：同段 OOS 仅标注，不作新证据，不消耗 R3 计数",
        "",
        "## G4 / G7 诊断",
        f"- G4 单调性（diagnostic）：{_fmt(gd['G4']['value'])}",
        f"- G7 相关性（diagnostic）：corr_max={_fmt(gd['G7']['value'])}，"
        f"correlations={_fmt(gd['G7']['diagnostics'])}",
        "",
        "## Holm / BH 诊断（不替代 Bonferroni 主判）",
        f"- Holm：m={res['multiple_testing_diagnostics']['holm'].get('m')}，"
        f"passed={res['multiple_testing_diagnostics']['holm'].get('passed')}",
        f"- BH：m={res['multiple_testing_diagnostics']['bh'].get('m')}，"
        f"passed={res['multiple_testing_diagnostics']['bh'].get('passed')}",
        "",
        "## 冻结与确定性",
        f"- 冻结件 MD5：{res['freeze']['frozen_doc']['md5']}（{res['freeze']['frozen_doc']['path']}）",
        f"- 名册 MD5：{res['freeze']['roster']['md5']}（{res['freeze']['roster']['path']}）",
        f"- 账本 MD5：{res['freeze']['ledger']['md5']}（{res['freeze']['ledger']['path']}）",
        f"- 样本起点：DATA_START={DATA_START}，回看窗口 {c2.WINDOW_DAYS} 自然日",
        f"- 脚本参数冻结：batch={res['batch']}，m={res['m']}，alpha_bonf={res['alpha_bonf']:.9g}，"
        f"alpha_sensitivity_ex84={res['alpha_sensitivity_ex84']:.9g}；结果 JSON 无时间戳（确定性）",
        "",
        "## 结论",
        f"- 过门数：{sum(1 for g in ('G1', 'G2', 'G3', 'G5', 'G6') if res['gates'].get(g))}/5；"
        f"`passed={_fmt(res['passed'])}`，`rejected={_fmt(res['rejected'])}`，"
        f"淘汰理由：{res.get('reject_reason') or '无'}",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def cmd_screen(args) -> int:
    try:
        meta = verify_c2_freeze(args)
    except Exception as exc:  # noqa: BLE001 - 冻结/参数不符必须 fail-closed
        print(f"[screen] 拒绝起跑（fail-closed）：{type(exc).__name__}: {exc}")
        return 2
    try:
        res = _screen_run(meta)
    except Exception as exc:  # noqa: BLE001
        print(f"[screen] 执行失败：{type(exc).__name__}: {exc}")
        return 1
    _write_json(args.json_out, res)
    _write_csv(args.csv_out or os.path.join(_ROOT, "data", "sldev072", "c2_cells.csv"), res)
    _write_md(args.md_out or os.path.join(_ROOT, "data", "sldev072", "c2_report.md"), res)
    print(f"[screen] batch={res['batch']} n_cells={res['n_cells']} m={res['m']} "
          f"alpha_bonf={res['alpha_bonf']:.12g} "
          f"alpha_sensitivity_ex84={res['alpha_sensitivity_ex84']:.12g} "
          f"passed={res['passed']} rejected={res['rejected']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SL-DEV-072 C-2 dzjy_inst_net_30d IS 检验")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_cal = sub.add_parser("calibrate")
    p_cal.add_argument("--json-out", required=True)
    p_cal.set_defaults(func=cmd_calibrate)

    p_probe = sub.add_parser("probe")
    p_probe.add_argument("--json-out", required=True)
    p_probe.add_argument("--readonly-assert", action="store_true")
    p_probe.add_argument("--sample-floor", action="store_true")
    p_probe.set_defaults(func=cmd_probe)

    p_probes = sub.add_parser("probes")
    p_probes.add_argument("--json-out", required=True)
    p_probes.set_defaults(func=cmd_probes)

    p_screen = sub.add_parser("screen")
    p_screen.add_argument("--frozen-batch", required=True)
    p_screen.add_argument("--frozen-m-cum", type=int, required=True)
    p_screen.add_argument("--frozen-combo-cells", type=int, required=True)
    p_screen.add_argument("--frozen-factor-cells", type=int, required=True)
    p_screen.add_argument("--frozen-m", type=int, required=True)
    p_screen.add_argument("--json-out", required=True)
    p_screen.add_argument("--csv-out", default=None)
    p_screen.add_argument("--md-out", default=None)
    p_screen.set_defaults(func=cmd_screen)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
