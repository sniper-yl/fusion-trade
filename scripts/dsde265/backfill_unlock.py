#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-265 · stock_unlock 解禁回补（近 12 月 + 未来 6 月）

源序动态（DS-DE-264 R7 同口径）：采集前健康探测 em_detail → 可用即取；
不通自动切 sina_queue（逐票候选，样本范围受限如实登记）。
akshare 官方封装白名单：stock_restricted_release_detail_em / stock_restricted_release_queue_sina
  / stock_restricted_release_queue_em；禁裸 URL 拼接（派单 §二）。

落库：首写优先（同 key 异源跳过登记，R2 禁混写）；source_tag 每行必填；
R1：源端缺日/缺行如实登记，不填充。
"""
from __future__ import annotations
import argparse
import datetime
import time
import akshare as ak

from common import (PROD_DB, EVID, map_code, log, db_md5,
                    insert_first_wins, count_rows, write_json)

TABLE = "stock_unlock"
UNLOCK_COLS = ["code", "trade_date", "unlock_type", "volume", "unlock_ratio",
               "source_tag", "level_tag", "validation", "ingest_ts"]
SRC_EM_DETAIL = "em_detail_akshare"
SRC_SINA = "sina_queue_akshare"

# 近 12 月 + 未来 6 月（2026-12-04 立单）
WIN_START, WIN_END = "20251204", "20270604"


def _month_windows(start: str, end: str) -> list:
    """按月分段（派单 §二：窗口分段防单请求超大）。"""
    s = datetime.date(int(start[:4]), int(start[4:6]), int(start[6:8]))
    e = datetime.date(int(end[:4]), int(end[4:6]), int(end[6:8]))
    out, cur = [], s
    while cur <= e:
        nm = (cur.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
        seg_end = min(nm - datetime.timedelta(days=1), e)
        out.append((cur.strftime("%Y%m%d"), seg_end.strftime("%Y%m%d")))
        cur = nm
    return out


def probe_em_detail() -> dict:
    """健康探测：1 个小窗口请求，HTTP/行数/异常判定。"""
    t0 = time.time()
    try:
        df = ak.stock_restricted_release_detail_em(start_date="20261201",
                                                    end_date="20261210")
        ms = round((time.time() - t0) * 1000, 1)
        ok = df is not None
        return {"source": SRC_EM_DETAIL, "ok": ok, "ms": ms,
                "probe_rows": int(len(df)) if df is not None else 0}
    except Exception as e:
        return {"source": SRC_EM_DETAIL, "ok": False,
                "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {e}"[:200]}


def collect_em_detail(windows: list) -> tuple:
    """东财明细按月段采集。返回 (records, stats, errors)。"""
    recs, rows_by_win, errors = [], {}, []
    for i, (ws, we) in enumerate(windows, 1):
        t0 = time.time()
        try:
            df = ak.stock_restricted_release_detail_em(start_date=ws, end_date=we)
        except Exception as e:
            errors.append({"window": [ws, we], "error": f"{type(e).__name__}: {e}"[:200]})
            log(f"[{i}/{len(windows)}] {ws}~{we} 段失败: {errors[-1]['error']}")
            time.sleep(1.0)  # 段间节流（akshare 内建 sleep 保留 + ≥1.0s）
            continue
        n_ok = n_skip = 0
        for _, r in df.iterrows():
            code = map_code(r.get("股票代码"))
            if not code:
                n_skip += 1
                continue
            d = str(r.get("解禁时间"))[:10]
            if not (d >= "2025-12-04" and d <= "2027-06-04"):
                continue
            recs.append({
                "code": code, "trade_date": d,
                "unlock_type": r.get("限售股类型") or None,
                "volume": float(r["解禁数量"]) if r.get("解禁数量") == r.get("解禁数量") and r.get("解禁数量") is not None else None,
                "unlock_ratio": float(r["占解禁前流通市值比例"]) if r.get("占解禁前流通市值比例") is not None else None,
                "source_tag": SRC_EM_DETAIL, "level_tag": "advice",
                "validation": "blocked_pending_resume",
                "ingest_ts": datetime.datetime.now().isoformat(timespec="seconds"),
            })
            n_ok += 1
        rows_by_win[f"{ws}~{we}"] = {"raw": int(len(df)), "mapped": n_ok, "skip_unmapped": n_skip}
        log(f"[{i}/{len(windows)}] {ws}~{we}: raw={len(df)} mapped={n_ok} skip={n_skip} "
            f"({round((time.time()-t0)*1000)}ms)")
        time.sleep(1.0)  # 段间节流
    return recs, {"windows": rows_by_win, "errors": errors,
                  "total_mapped": len(recs)}, errors


def collect_sina(sample_codes: list, future_only: bool = True) -> tuple:
    """新浪队列逐票（候选源/对拍用；禁全票遍历——仅样本，≥1.0s/票）。"""
    recs, rows = [], {}
    for i, code in enumerate(sample_codes, 1):
        num = code.split(".")[1]
        t0 = time.time()
        try:
            df = ak.stock_restricted_release_queue_sina(symbol=num)
        except Exception as e:
            rows[code] = {"error": f"{type(e).__name__}: {e}"[:200]}
            time.sleep(1.0)
            continue
        n = 0
        for _, r in df.iterrows():
            d = str(r.get("解禁日期"))[:10]
            if future_only and d < "2026-12-04":
                continue
            if not ("2025-12-04" <= d <= "2027-06-04"):
                continue
            qty = r.get("解禁数量")
            recs.append({
                "code": code, "trade_date": d, "unlock_type": None,
                "volume": float(qty) * 10000 if qty == qty and qty is not None else None,  # 新浪万股→股
                "unlock_ratio": None, "source_tag": SRC_SINA, "level_tag": "advice",
                "validation": "blocked_pending_resume",
                "ingest_ts": datetime.datetime.now().isoformat(timespec="seconds"),
            })
            n += 1
        rows[code] = {"raw": int(len(df)), "future_mapped": n,
                      "ms": round((time.time() - t0) * 1000, 1)}
        log(f"[sina {i}/{len(sample_codes)}] {code}: raw={len(df)} future={n} "
            f"({rows[code]['ms']}ms)")
        time.sleep(1.0)  # ≥1.0s/票（派单 §二 限流）
    return recs, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "em_detail", "sina"], default="auto")
    ap.add_argument("--sina-codes", type=str, default="",
                    help="sina 源票列表（逗号分隔），--source sina 时必填")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    EVID.mkdir(parents=True, exist_ok=True)
    windows = _month_windows(WIN_START, WIN_END)
    log(f"=== DS-DE-265 stock_unlock 回补启动 ===")
    log(f"窗口 {WIN_START}~{WIN_END} 分 {len(windows)} 个月段")

    probe = probe_em_detail()
    log(f"健康探测 em_detail: {probe}")
    write_json("unlock_probe.json", probe)

    source = args.source
    if source == "auto":
        source = "em_detail" if probe.get("ok") else "sina"
    log(f"源序决策: {'em_detail(东财明细)' if source=='em_detail' else 'sina_queue(新浪队列)'}"
        f"{' [模拟失败切换]' if args.source=='sina' else ''}")

    if source == "em_detail":
        recs, stats, errors = collect_em_detail(windows)
    else:
        codes = [c for c in args.sina_codes.split(",") if c]
        if not codes:
            log("sina 源需 --sina-codes（逐票接口禁全票遍历，R3）")
            return 1
        recs, row_stats = collect_sina(codes)
        stats = {"sina_rows": row_stats, "errors": [], "total_mapped": len(recs)}

    log(f"采集完成: {len(recs)} 行, 错误段 {len(stats.get('errors', []))}")
    write_json("unlock_collect.json", {"source_used": source, "probe": probe,
                                       "stats": stats, "collected": len(recs)})

    if args.dry_run:
        log("--dry-run 仅采集不写库")
        return 0

    md5_before = db_md5()
    n_before = count_rows(TABLE)
    result = insert_first_wins(
        TABLE, ["code", "trade_date"], recs,
        recs[0]["source_tag"] if recs else source, UNLOCK_COLS)
    md5_after = db_md5()
    n_after = count_rows(TABLE)
    write_json("unlock_write.json", {
        "md5_before": md5_before, "md5_after": md5_after,
        "rows_before": n_before, "rows_after": n_after,
        "write_result": result, "source_used": source})
    log(f"落库: {result} 行数 {n_before}→{n_after}")
    log(f"md5 {md5_before} → {md5_after}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
