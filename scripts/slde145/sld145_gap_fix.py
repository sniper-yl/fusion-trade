#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 缺口日补抓（批次 C-1 单）。

复用 sld145_fetch 的取数/解析口径（与全量回补同一套），只做两件事：
  1. 从 `stock_lhb_detail` 读某日应覆盖的票清单作为对账基准（C2 基准修正）：
     detail 有票而新表 0 行 = 缺口；逐码对拍，不再拿新表自身的 0 行当基准。
  2. 补抓该日买/卖两榜全页 → 落原始 JSONL 一手证据 → 单日单事务幂等 upsert 写入 seat_history
     → 提交后回读逐码对账。

用法：
  .venv/bin/python -I scripts/slde145/sld145_gap_fix.py --date 2026-01-05 \
      --out 虚拟团队/流转/_queue/outbox/<单号>.<次数>/evidence
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sld145_common import (DETAIL_TABLE, MAIN_DB, SEAT_HISTORY, ro_conn, rw_conn,  # noqa: E402
                           table_columns)
from sld145_fetch import Fetcher, as_of_for, build_rows, dump_jsonl, upsert_sql  # noqa: E402

CAL_SQL = ("SELECT trade_date FROM trade_calendar UNION "
           "SELECT DISTINCT trade_date FROM stock_lhb_detail")


def day_recon(date_str: str) -> dict:
    """以 detail 当日票清单为基准的逐码对账（只读）。"""
    con = ro_conn()
    try:
        hist_codes = {r[0] for r in con.execute(
            f"SELECT DISTINCT code FROM {SEAT_HISTORY} WHERE trade_date=?", (date_str,))}
        det = list(con.execute(
            f"SELECT code, count(*) FROM {DETAIL_TABLE} WHERE trade_date=? GROUP BY code",
            (date_str,)))
        hist_rows = con.execute(
            f"SELECT count(*) FROM {SEAT_HISTORY} WHERE trade_date=?", (date_str,)).fetchone()[0]
    finally:
        con.close()
    det_codes = {c for c, _ in det}
    return {"date": date_str,
            "detail_rows": sum(n for _, n in det),
            "detail_codes": len(det_codes),
            "history_rows": hist_rows,
            "history_codes": len(hist_codes),
            "missing_codes": sorted(det_codes - hist_codes),
            "extra_codes": sorted(hist_codes - det_codes),
            "ok": not (det_codes - hist_codes) and hist_rows > 0}


def gap_days() -> dict:
    """全表逐日对账：detail 有票而 seat_history 当日 0 行的交易日清单（只读，不扫明细表全表）。"""
    con = ro_conn()
    try:
        det = dict(con.execute(f"SELECT trade_date, count(*) FROM {DETAIL_TABLE} GROUP BY 1"))
        hist = dict(con.execute(f"SELECT trade_date, count(*) FROM {SEAT_HISTORY} GROUP BY 1"))
    finally:
        con.close()
    missing = sorted(d for d in det if not hist.get(d))
    return {"detail_days": len(det), "history_days": len(hist),
            "gap_days": missing, "missing_rows_if_any": {d: det[d] for d in missing}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", required=True, help="证据目录（原始 JSONL + 补抓报表）")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    if args.workers > 3:
        return print("[fail] 派单 §四.1 禁并发 >3") or 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    d = args.date

    con = ro_conn()
    cal = sorted({r[0] for r in con.execute(CAL_SQL)})
    det_codes = {r[0] for r in con.execute(
        f"SELECT DISTINCT code FROM {DETAIL_TABLE} WHERE trade_date=?", (d,))}
    con.close()
    if not det_codes:
        print(f"[fail] {d} 在 {DETAIL_TABLE} 无记录，对账基准缺失，不补抓")
        return 3

    as_of = as_of_for(d, cal)
    fetcher = Fetcher()
    t0 = time.time()
    raw, meta = {}, {}
    for direction in ("buy", "sell"):
        recs, m = fetcher.fetch_day(d, direction)
        raw[direction] = recs
        meta[direction] = m
        dump_jsonl(out_dir / f"raw_{d}_{direction}.jsonl", {"date": d, "direction": direction,
                                                            "pages": m, "rows": recs})

    counters = {k: 0 for k in ("raw_buy", "raw_sell", "out_domain", "no_reason",
                               "empty_seat_name", "rank_overflow", "uid_normal",
                               "uid_pseudo", "uid_empty", "uid_agg",
                               "type_institution", "type_northbound", "type_brokerage",
                               "type_other")}
    unseen: dict[str, int] = {}
    rows = build_rows(d, as_of, raw, counters, unseen)

    wcon = rw_conn(MAIN_DB)
    cols = table_columns(wcon, SEAT_HISTORY)
    with wcon:  # 单日单事务：BEGIN IMMEDIATE → UPSERT → COMMIT
        wcon.execute("BEGIN IMMEDIATE")
        wcon.executemany(upsert_sql(cols), rows)
    wcon.close()

    recon = day_recon(d)
    rec = {"date": d, "as_of": as_of, "requests": fetcher.requests,
           "throttled": fetcher.throttled, "serial": fetcher.serial,
           "empty_retries": fetcher.empty_retries,
           "pages": {k: v["pages"] for k, v in meta.items()},
           "api_count": {k: v["api_count"] for k, v in meta.items()},
           "api_rows": {k: v["rows"] for k, v in meta.items()},
           "out_rows": len(rows), "counters": counters, "unseen_pseudo": unseen,
           "elapsed_s": round(time.time() - t0, 3), "recon": recon,
           "generated_at": datetime.now().astimezone().isoformat(timespec="seconds")}
    dump_jsonl(out_dir / f"gapfix_{d}.jsonl", rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0 if recon["ok"] else 4


if __name__ == "__main__":
    raise SystemExit(main())