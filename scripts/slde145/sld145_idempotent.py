#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 幂等重跑复核（批次 C-1 单，派单 §五.11）。

对指定年份窗口做 only-verify 回放：
  1. 以 (code, trade_date, reason, direction, rank) 为键，对窗口内现有行做 canonical MD5（全列）；
  2. 把窗口内现有行按主键重灌一次（幂等 upsert 同一 SQL，不取数），提交后再算 canonical MD5；
  3. 两轮指纹应完全相同；再抽 200 行对拍金额字段（未变）。
不得触碰窗口外行（WHERE trade_date 区间限定），不取数、不改口径。

用法：
  .venv/bin/python -I scripts/slde145/sld145_idempotent.py --year 2026 --out <证据目录>/idempotent_rerun.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sld145_common import MAIN_DB, SEAT_HISTORY, rw_conn, table_columns  # noqa: E402
from sld145_fetch import upsert_sql  # noqa: E402

PK = ["code", "trade_date", "reason", "direction", "rank"]


def canonical(con, cols: list[str], lo: str, hi: str) -> str:
    h = hashlib.md5()
    sql = (f"SELECT {', '.join(cols)} FROM {SEAT_HISTORY} WHERE trade_date>=? AND trade_date<=? "
           f"ORDER BY {', '.join(PK)}")
    for row in con.execute(sql, (lo, hi)):
        h.update("|".join("" if v is None else str(v) for v in row).encode())
        h.update(b"\n")
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    lo, hi = f"{args.year}-01-01", f"{args.year}-12-31"

    con = rw_conn(MAIN_DB)
    cols = table_columns(con, SEAT_HISTORY)
    n0 = con.execute(f"SELECT count(*) FROM {SEAT_HISTORY} WHERE trade_date BETWEEN ? AND ?",
                     (lo, hi)).fetchone()[0]
    fp0 = canonical(con, cols, lo, hi)
    rows = list(con.execute(
        f"SELECT {', '.join(cols)} FROM {SEAT_HISTORY} WHERE trade_date BETWEEN ? AND ?", (lo, hi)))
    renders = tuple(cols)
    pre = {tuple(r[:5]): r for r in rows}
    with con:
        con.execute("BEGIN IMMEDIATE")
        con.executemany(upsert_sql(cols), rows)   # 同键重灌：幂等 upsert 应产生零变化
    n1 = con.execute(f"SELECT count(*) FROM {SEAT_HISTORY} WHERE trade_date BETWEEN ? AND ?",
                     (lo, hi)).fetchone()[0]
    fp1 = canonical(con, cols, lo, hi)
    sample = con.execute(f"SELECT {', '.join(PK)}, buy_amt, sell_amt, net_amt FROM {SEAT_HISTORY} "
                         f"WHERE trade_date BETWEEN ? AND ? ORDER BY random() LIMIT 200", (lo, hi)).fetchall()
    amt_idx = [cols.index(c) for c in ("buy_amt", "sell_amt", "net_amt")]
    amounts_ok = (len(sample) == 200 and all(
        tuple(s[i + 5] for i in range(3)) == tuple(pre[tuple(s[:5])][i] for i in amt_idx)
        for s in sample))
    con.close()

    rep = {"year": args.year, "rows_before": n0, "rows_after": n1,
           "canonical_md5_before": fp0, "canonical_md5_after": fp1,
           "columns_rendered": list(renders),
           "row_count_unchanged": n0 == n1, "fingerprint_unchanged": fp0 == fp1,
           "amount_sample_size": len(sample), "amount_sample_unchanged": amounts_ok}
    rep["status"] = "通过" if (rep["row_count_unchanged"] and rep["fingerprint_unchanged"]
                               and amounts_ok) else "失败"
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("year", "rows_before", "rows_after", "status",
                                          "fingerprint_unchanged", "canonical_md5_before",
                                          "canonical_md5_after")}, ensure_ascii=False))
    return 0 if rep["status"] == "通过" else 4


if __name__ == "__main__":
    raise SystemExit(main())