#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-079 · 东财 stock_yysj_em 财报披露日程表采集（全历史）

从 20081231 起逐报告期采集，覆盖至最新期。
输出：data/de079/yysj_raw.parquet（合并全历史）
"""
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de079")
OUT.mkdir(parents=True, exist_ok=True)

SYMBOL = "沪深A股"

# 报告期从 20081231 开始，每季度：0331/0630/0930/1231
# 截至 2026-09-30（2026-12-31 可能未发布）
PERIODS = []
for year in range(2008, 2027):
    for mmdd in ["0331", "0630", "0930", "1231"]:
        PERIODS.append(f"{year}{mmdd}")
# 截断到 2026-09-30（2026-12-31 可能未发布）
PERIODS = [p for p in PERIODS if p <= "20260930"]

all_dfs = []
failed = []

for i, period in enumerate(PERIODS):
    print(f"[{i+1}/{len(PERIODS)}] 采集 {period} ...", flush=True)
    try:
        df = ak.stock_yysj_em(symbol=SYMBOL, date=period)
        if df is None or df.empty:
            print(f"  {period}: 空结果，跳过", flush=True)
            continue
        df["报告期"] = period  # 记录来源报告期
        all_dfs.append(df)
        print(f"  {period}: {df.shape[0]} 行，实际披露时间 {df['实际披露时间'].min()}~{df['实际披露时间'].max()}", flush=True)
    except Exception as e:
        print(f"  {period}: FAIL {e}", flush=True)
        failed.append(period)
    time.sleep(0.3)

if all_dfs:
    merged = pd.concat(all_dfs, ignore_index=True)
    # 标准化日期列
    date_cols = ["首次预约时间", "一次变更日期", "二次变更日期", "三次变更日期", "实际披露时间"]
    for c in date_cols:
        if c in merged.columns:
            merged[c] = pd.to_datetime(merged[c], errors="coerce")

    # 去重（同一股票同一报告期只保留一条）
    merged = merged.drop_duplicates(subset=["股票代码", "报告期"], keep="first")
    merged = merged.reset_index(drop=True)

    out_path = OUT / "yysj_raw.parquet"
    merged.to_parquet(out_path, index=False, engine="pyarrow")
    print(f"\n采集完成：{len(PERIODS) - len(failed)} 期成功，合并 {merged.shape[0]} 行")
    print(f"失败期：{failed}")
    print(f"覆盖实际披露时间：{merged['实际披露时间'].min()} ~ {merged['实际披露时间'].max()}")
    print(f"输出：{out_path}")
else:
    print("无有效数据，退出")
    sys.exit(1)