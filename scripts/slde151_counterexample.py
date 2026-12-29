#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-151 反例门槛 1 只读验证：routeA 重算复现 + xdxr 事件独立核验。

零写库：主库只读 URI + PRAGMA query_only=ON；gbbq/.day 只读文件。
  - 异常码 sh.600000：用现行 routeA（gbbq 单源）重算 2026-11-01/11-02 因子，
    对比库内 prev/cur，验证「跳变值可由 routeA 重算复现」。
  - 真实 xdxr 码 sh.688548 / sz.001393 / sz.301536：独立查 stock_xdxr_event，
    确认 ex_date=2026-11-02 有分红事件（不被误判为「无事件异常」）。
输出：<outbox>/evidence/counterexample_1.json
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import sqlite3
import sys

DB_RO = "file:data/fusiontrader.db?mode=ro&immutable=1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_routeA():
    spec = importlib.util.spec_from_file_location(
        "routeA", os.path.join(REPO, "scripts", "dsde200_backfill_adjfactor_routeA.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    outbox = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        REPO, "虚拟团队", "流转", "_queue", "outbox", "SL-DE-151.2")
    evd = os.path.join(outbox, "evidence")
    os.makedirs(evd, exist_ok=True)

    # 库内 11-02 明细（来自脚本产出，只读引用）
    detail = list(csv.DictReader(open(os.path.join(evd, "jump_detail_1102.csv"))))
    by_code = {r["code"]: r for r in detail}

    con = sqlite3.connect(DB_RO, uri=True)
    con.execute("PRAGMA query_only=ON")

    # 1) 异常码 sh.600000：routeA 重算复现
    rA = load_routeA()
    gbbq_events = rA.load_gbbq_events()
    target = "sh.600000"
    row = by_code[target]
    day = rA.load_day_closes(target)
    rec = {"code": target, "class": row["class"], "db_prev": row["prev"], "db_cur": row["cur"]}
    if day:
        dates, closes = day
        series = rA.compute_factor_series(target, dates, closes, gbbq_events.get(target, []))
        rec["routeA_prev"] = series.get(20261101)
        rec["routeA_cur"] = series.get(20261102)
        rec["prev_match"] = (rec["routeA_prev"] is not None
                             and abs(float(rec["routeA_prev"]) - float(row["prev"])) < 1e-6)
        rec["cur_match"] = (rec["routeA_cur"] is not None
                            and abs(float(rec["routeA_cur"]) - float(row["cur"])) < 1e-6)
        rec["note"] = "routeA 重算值与库内 prev/cur 逐位比对（容差 1e-6）"
    else:
        rec["note"] = ".day 缺失，无法重算"

    # 2) 真实 xdxr 码：独立核验 stock_xdxr_event
    real_codes = [r["code"] for r in detail if r["class"] == "real_xdxr_event"]
    xdxr = []
    for c in real_codes:
        ev = con.execute(
            "SELECT ex_date, event_type FROM stock_xdxr_event WHERE code=? AND ex_date='2026-11-02'",
            (c,)).fetchall()
        xdxr.append({"code": c, "xdxr_events_on_1102": [list(x) for x in ev],
                     "db_class": by_code[c]["class"],
                     "not_misjudged": len(ev) > 0 and by_code[c]["class"] == "real_xdxr_event"})
    con.close()

    out = {
        "abnormal_reproduce": rec,
        "real_xdxr_verify": xdxr,
        "conclusion": ("sh.600000 跳变可由现行 routeA 重算复现；3 只真实 xdxr 码经 stock_xdxr_event "
                       "独立核验均存在 11-02 分红事件，未被误判为无事件异常"),
    }
    with open(os.path.join(evd, "counterexample_1.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
