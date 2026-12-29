#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-151 判据 4 补查：11 码 .day / gbbq 锚点只读探查。

零写库：只读 gbbq 文件与 .day 文件（经 routeA 模块的只读 reader），不连主库、不写任何表。
输出：<outbox>/evidence/null_anchors_day_gbbq.json
  - day_exists / day_rows：本地通达信 .day 日线文件是否存在及行数
  - gbbq_events / gbbq_last_event_date：gbbq 复权事件条数与最后事件日
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODES = ["sh.601399", "sh.688130", "sz.002305", "sh.603183", "sh.603159",
         "sh.603360", "sz.301073", "sh.600807", "sz.002382", "sz.002689", "sz.301611"]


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

    rA = load_routeA()
    gbbq = rA.load_gbbq_events()

    out = []
    for c in CODES:
        p = rA.day_path(c)
        exists = p.exists()
        rows = None
        if exists:
            day = rA.load_day_closes(c)
            rows = len(day[0]) if day else None
        evs = gbbq.get(c, [])
        out.append({
            "code": c,
            "day_file": str(p),
            "day_exists": exists,
            "day_rows": rows,
            "gbbq_events": len(evs),
            "gbbq_last_event_date": str(max((e[0] for e in evs), default="")),
        })

    with open(os.path.join(evd, "null_anchors_day_gbbq.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
