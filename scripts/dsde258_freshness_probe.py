#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-258 · daily_chain 日检监控探针（只读，mode=ro）

供 S_check_live_tables 步调用：对事件驱动/季频/策略线派生表做只读新鲜度探测
（st_period / universe_snapshot / share_capital——真实取数为批次/季频/策略线，
本探针只做链可见性 + 表 max 日期留痕，**零写库**）。

用法：
  python scripts/dsde258_freshness_probe.py --table stock_st_period --date-col start_date
  python scripts/dsde258_freshness_probe.py --all   # 探测三表（默认日期列）

零写库纪律：全程 mode=ro + PRAGMA query_only=1；禁任何写。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"

# 表 → 新鲜度基准日期列（与 DS-DE-257 24 表口径一致）
DEFAULT_COLS = {
    "stock_st_period": "ann_date",
    "universe_snapshot": "rebalance_date",
    "share_capital": "change_date",
}


def probe(table: str, date_col: str) -> dict:
    """读单表 MAX(日期列) + COUNT(*)。只读；表不存在 → 记录 critical 态（返回，不抛）。"""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    try:
        exists = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if not exists:
            return {"table": table, "date_col": date_col, "max_date": None,
                    "rows": None, "ok": False, "reason": "表不存在"}
        row = con.execute(f"SELECT MAX({date_col}), COUNT(*) FROM {table}").fetchone()
    finally:
        con.close()
    return {"table": table, "date_col": date_col, "max_date": row[0],
            "rows": row[1], "ok": True, "reason": None}


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DE-258 新鲜度探针（只读）")
    ap.add_argument("--table", help="单表探测")
    ap.add_argument("--date-col", help="覆盖日期列（默认按表映射）")
    ap.add_argument("--all", action="store_true", help="探测三表（默认）")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    args = ap.parse_args()

    if args.table:
        col = args.date_col or DEFAULT_COLS.get(args.table)
        if not col:
            print(f"[probe] 表 {args.table} 无默认日期列，需 --date-col", file=sys.stderr)
            return 1
        results = [probe(args.table, col)]
    else:
        results = [probe(t, c) for t, c in DEFAULT_COLS.items()]

    if args.json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        for r in results:
            flag = "OK" if r["ok"] else "FAIL"
            print(f"[probe] {flag} {r['table']}.{r['date_col']} "
                  f"max={r['max_date']} rows={r['rows']}"
                  + (f" ({r['reason']})" if r["reason"] else ""))
    # 探针只报告，exit 0（表缺失/过期由 S4 freshness 判级；探针本身不判失败）
    return 0


if __name__ == "__main__":
    sys.exit(main())
