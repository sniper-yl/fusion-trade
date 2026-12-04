#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-265 · E4 动态源序实测：模拟源1(em_detail)失败 → 切源2(sina_queue)落库。

口径同 DS-DE-264 R7：无固定 primary，采集前探测，通即取、不通切下一候选；
source_tag 区分（em_detail_akshare vs sina_queue_akshare），首写优先禁混写（R2）。
样本=20 票未来解禁（探测证据 data/dsde265/probe_future_window.txt 派生）；
sina 逐票接口 ≥1.0s/票，禁全票遍历（R3）。"""
from __future__ import annotations
import argparse
import time

from common import EVID, log, db_md5, insert_first_wins, count_rows, write_json
from backfill_unlock import (UNLOCK_COLS, SRC_EM_DETAIL, SRC_SINA,
                             probe_em_detail, collect_sina)

TABLE = "stock_unlock"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", type=str, required=True,
                    help="样本票（逗号分隔 sh.xxxxxx/sz.xxxxxx，20 票）")
    ap.add_argument("--simulate-fail", action="store_true",
                    help="模拟源1 em_detail 不可用（E4 实测）")
    args = ap.parse_args()

    codes = [c for c in args.codes.split(",") if c]
    log(f"=== DS-DE-265 E4 动态源序实测（样本 {len(codes)} 票）===")

    # ① 源1 探测
    if args.simulate_fail:
        probe1 = {"source": SRC_EM_DETAIL, "ok": False,
                  "error": "SIMULATED_FAILURE (E4 测试钩子)"}
        log(f"探测 em_detail: FAIL (模拟) -> 切下一候选源")
    else:
        probe1 = probe_em_detail()
        log(f"探测 em_detail: {probe1}")
    write_json("e4_probe_source1.json", probe1)

    # ② 源1 不通 → 切源2 sina_queue（逐票样本）
    if not probe1.get("ok"):
        log(f"切换: {SRC_EM_DETAIL} -> {SRC_SINA}（≥1.0s/票 节流）")
        t0 = time.time()
        recs, rows = collect_sina(codes, future_only=True)
        elapsed = round(time.time() - t0, 1)
        stats = {"source_used": SRC_SINA, "source1_down": True,
                 "sina_rows": rows, "elapsed_sec": elapsed,
                 "min_interval_sec": 1.0}
        log(f"源2 采集完成: {len(recs)} 行, 耗时 {elapsed}s")
    else:
        recs, stats = [], {"source_used": SRC_EM_DETAIL, "source1_down": False}
        log("源1 可用（非测试模式），未触发切源")

    write_json("e4_switch_stats.json", stats)

    if not recs:
        log("无采集行，结束（不写库）")
        write_json("e4_write.json", {"written": 0, "note": "no rows collected"})
        return 0

    md5_before = db_md5()
    n_before = count_rows(TABLE)
    result = insert_first_wins(
        TABLE, ["code", "trade_date"], recs, SRC_SINA, UNLOCK_COLS)
    md5_after = db_md5()
    n_after = count_rows(TABLE)
    write_json("e4_write.json", {
        "md5_before": md5_before, "md5_after": md5_after,
        "rows_before": n_before, "rows_after": n_after,
        "write_result": result, "source_written": SRC_SINA})
    log(f"落库(source_tag={SRC_SINA}): {result} 行数 {n_before}→{n_after}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
