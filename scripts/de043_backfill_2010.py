#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-043 · 补抓 2010-04-20~09-27 缺失的 107 个交易日（独立目录，不碰主 parts）。

背景：de043_fetch.py 阶段1 收尾分支批号 bug 导致 part_00001.parquet 被覆盖，
     107 天数据丢失（脚本已修）。本脚本单独补抓这 107 天到独立 parquet，
     由调用方与主 parquet 合并后再落库。复用 fetch_margin_em.py 已验证方法。
"""
import json
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, "data/sl-dev005")
import fetch_margin_em as fm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "data" / "de043"
BACKFILL_DIR = EVID / "backfill_parts"
OUT = EVID / "margin_em_backfill_2010.parquet"


def main():
    # 从主 meta 找出 pages>0 但主 parquet 缺失的日期
    meta_p = EVID / "margin_em_full_daily_jobs_meta.jsonl"
    p1 = {}
    for line in open(meta_p, encoding="utf-8"):
        j = json.loads(line)
        if j["page"] == 1:
            p1[j["date"]] = {"ok": j.get("ok"), "pages": j.get("pages")}
    main_df_dates = set(pd.read_parquet(EVID / "margin_em_full_daily.parquet",
                                        columns=["trade_date"])["trade_date"].unique())
    missing = sorted(d for d, v in p1.items()
                     if v["ok"] and (v["pages"] or 0) > 0 and d not in main_df_dates)
    print(f"[backfill] 待补抓 {len(missing)} 天 ({missing[0]}~{missing[-1]})", flush=True)

    BACKFILL_DIR.mkdir(parents=True, exist_ok=True)
    rows, no_data, fails = [], [], []
    t0 = time.time()
    for i, d in enumerate(missing, 1):
        # 早期日期均 1 页；仍按 pages 循环以稳妥
        data, pages, count = fm._em_get(d, 1)
        if pages == 0 and count == 0:
            no_data.append(d)
            continue
        got = fm._rows(d, data)
        if len(got) == 0 and count > 0:
            # 有 count 但 _rows 过滤为空（全为非 sh/sz 标的）——记 no_data 并注明
            no_data.append(d)
            fails.append({"date": d, "note": f"count={count} 但 _db_code 过滤后 0 行"})
            continue
        rows.extend(got)
        # 补抓 pages>=2（早期应无，稳妥）
        for p in range(2, pages + 1):
            d2, _, c2 = fm._em_get(d, p)
            rows.extend(fm._rows(d, d2))
        if i % 20 == 0:
            print(f"  {i}/{len(missing)} rows={len(rows)} elapsed={round(time.time()-t0,1)}s", flush=True)

    df = pd.DataFrame(rows, columns=fm.COLS)
    if len(df):
        df = df.drop_duplicates(subset=["trade_date", "market", "code"], keep="last")
        for c in ["rzye", "rzmre", "rqyl", "rqye", "rzrqye"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.sort_values(["trade_date", "market", "code"]).reset_index(drop=True)
    df.to_parquet(OUT, index=False)
    out = {"as_of": time.strftime("%Y-%m-%d %H:%M:%S"), "backfilled_dates": len(missing),
           "rows": int(len(df)), "distinct_dates": int(df["trade_date"].nunique()) if len(df) else 0,
           "no_data_dates": no_data, "notes": fails,
           "elapsed_s": round(time.time() - t0, 1), "out_parquet": str(OUT)}
    (EVID / "backfill_2010_meta.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[backfill] rows={len(df)} distinct_dates={out['distinct_dates']} "
          f"no_data={len(no_data)} notes={len(fails)} elapsed={out['elapsed_s']}s -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
