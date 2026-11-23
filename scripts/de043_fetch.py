#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-043 · 两融个股逐日数据补齐：把覆盖从 597 交易日扩展到全 A 股交易日。

复用 data/sl-dev005/fetch_margin_em.py 已验证的东财直连方法
（_em_get / _rows / _one / _load_done / _write_batch，reportName=RPTA_WEB_RZRQ_GGMX），
仅把目标日期集合由「{T,T-1,T-7} 调仓子集」改为「trade_calendar 全交易日」。

取数范围：trade_calendar 中 is_open=1 且 2010-04-20 <= trade_date <= 2026-11-06（实查为准）。
纪律：只读外部取数；count=0 记「无数据」非失败；失败页 retries=4+退避后入 fails 清单；
     断点续抓（分片 parquet + jobs meta jsonl），--resume 跳过已成功页；禁填 0/插值/倒推（R1）。
北交所：_db_code 对非 sh/sz 前缀返回 None，自动过滤（P1-3）。

用法：
  python scripts/de043_fetch.py --workers 5 --resume              # 全量
  python scripts/de043_fetch.py --workers 5 --limit 8             # 冒烟（前 8 天）
"""
import argparse
import concurrent.futures as cf
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, "data/sl-dev005")
import fetch_margin_em as fm  # noqa: E402  复用已验证取数方法

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "de043"
ASOF_MAX = "2026-11-06"
START = "2010-04-20"
DB = ROOT / "data" / "fusiontrader.db"


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _all_dates():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    dates = [r[0] for r in con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (START, ASOF_MAX))]
    con.close()
    return dates


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--limit", type=int, default=0, help=">0 时只抓前 N 天（冒烟）")
    ap.add_argument("--out", default=str(OUT_DIR / "margin_em_full_daily.parquet"))
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    parts_dir = Path(a.out.replace(".parquet", "_parts"))
    meta_path = Path(a.out.replace(".parquet", "_jobs_meta.jsonl"))
    done = fm._load_done(str(meta_path)) if a.resume else {}

    dates = _all_dates()
    if a.limit > 0:
        dates = dates[:a.limit]
    print(f"[DE043] 目标交易日={len(dates)} ({dates[0]}~{dates[-1]}) "
          f"workers={a.workers} resume={a.resume} done_jobs={len(done)} start={_now()}", flush=True)

    # 阶段 1：每日期取第 1 页，拿真实页数 / count
    first_jobs = [(d, 1) for d in dates if not done.get((d, 1), {}).get("ok")]
    t0 = time.time()
    if first_jobs:
        with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(fm._one, j): j for j in first_jobs}
            batch, batch_no, n = [], 0, 0
            for fut in cf.as_completed(futs):
                batch.append(fut.result())
                n += 1
                if len(batch) >= 100:
                    batch_no += 1
                    fm._write_batch(str(parts_dir), str(meta_path), batch_no, batch)
                    print(f"  [P1] {n}/{len(first_jobs)} ok={sum(1 for x in batch if x['ok'])}"
                          f"/{len(batch)} elapsed={round(time.time()-t0,1)}s at={_now()}", flush=True)
                    batch = []
            if batch:
                batch_no += 1
                fm._write_batch(str(parts_dir), str(meta_path), batch_no, batch)
    final = fm._load_done(str(meta_path))
    pages_by_date = {d: int(final.get((d, 1), {}).get("pages") or 0) for d in dates}

    # 阶段 2：pages>=2 的剩余页
    rest = [(d, p) for d in dates for p in range(2, pages_by_date.get(d, 0) + 1)
            if not done.get((d, p), {}).get("ok")]
    print(f"[DE043] phase2 pages={len(rest)} total_pages={sum(pages_by_date.values())} "
          f"at={_now()}", flush=True)
    if rest:
        with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(fm._one, j): j for j in rest}
            batch, batch_no, n = [], 10000, 0
            for fut in cf.as_completed(futs):
                batch.append(fut.result())
                n += 1
                if len(batch) >= 200:
                    batch_no += 1
                    fm._write_batch(str(parts_dir), str(meta_path), batch_no, batch)
                    print(f"  [P2] {n}/{len(rest)} ok={sum(1 for x in batch if x['ok'])}"
                          f"/{len(batch)} elapsed={round(time.time()-t0,1)}s at={_now()}", flush=True)
                    batch = []
            if batch:
                fm._write_batch(str(parts_dir), str(meta_path), batch_no, batch)

    # 汇总
    final = fm._load_done(str(meta_path))
    fails = [{"date": k[0], "page": k[1], "attempt": v.get("attempt"), "error": v.get("error")}
             for k, v in final.items() if not v.get("ok")]
    # no_data = 第 1 页成功但 pages=0（源当日返回空，count=0）
    no_data_dates = sorted(d for d in dates
                           if final.get((d, 1), {}).get("ok") and pages_by_date.get(d, 0) == 0)
    frames = []
    if parts_dir.is_dir():
        for fn in sorted(os.listdir(parts_dir)):
            if fn.endswith(".parquet"):
                frames.append(pd.read_parquet(parts_dir / fn))
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=fm.COLS)
    df = df.drop_duplicates(subset=["trade_date", "market", "code"], keep="last")
    for c in ["rzye", "rzmre", "rqyl", "rqye", "rzrqye"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["trade_date", "market", "code"]).reset_index(drop=True)
    df.to_parquet(a.out, index=False)

    with_data = sorted(set(df["trade_date"]))
    meta = {
        "task": "DS-DE-043", "generated_at": _now(),
        "nature": "只读外部取数（复用 SL-DEV-005 东财直连方法，扩展至全交易日）",
        "source": "东方财富 datacenter-web.eastmoney.com/api/data/v1/get "
                  "reportName=RPTA_WEB_RZRQ_GGMX（个股每日融资融券明细）",
        "source_tag": "单源事实型（东财个股两融明细；禁写「双源交叉验证通过」「两家完全独立」PM-088）",
        "as_of": ASOF_MAX, "start": START,
        "target_dates": len(dates), "date_range": [dates[0], dates[-1]],
        "with_data_dates": len(with_data), "no_data_dates": len(no_data_dates),
        "no_data_dates_list": no_data_dates,
        "rows_total": int(len(df)), "distinct_dates": int(df["trade_date"].nunique()),
        "total_pages": int(sum(pages_by_date.values())),
        "failed_pages": len(fails), "fails": fails[:500], "fails_truncated": len(fails) > 500,
        "elapsed_seconds": round(time.time() - t0, 1),
        "missing_value_policy": "失败页 / 原始 null 留 NaN，禁填 0/插值/倒推（R1）",
        "out_parquet": a.out,
    }
    meta_json = a.out.replace(".parquet", "_meta.json")
    Path(meta_json).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DE043] rows={len(df)} distinct_dates={df['trade_date'].nunique()} "
          f"with_data={len(with_data)} no_data={len(no_data_dates)} failed_pages={len(fails)} "
          f"elapsed={meta['elapsed_seconds']}s -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
