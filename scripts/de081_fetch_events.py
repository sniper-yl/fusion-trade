#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-081 · 业绩快报 + 股东增减持 + 大宗交易采集

东财系三接口：
- stock_yjkb_em: 业绩快报（按报告期，从 20100331 起）
- stock_gdfx_holding_change_em: 股东增减持（按报告期）
- stock_dzjy_mrmx: 大宗交易（按日期区间）

输出：data/de081/yjkb.parquet, gdhq.parquet, dzjy.parquet
"""
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de081")
OUT.mkdir(parents=True, exist_ok=True)

# 报告期列表
PERIODS = []
for year in range(2010, 2027):
    for mmdd in ["0331", "0630", "0930", "1231"]:
        PERIODS.append(f"{year}{mmdd}")
PERIODS = [p for p in PERIODS if p <= "20260930"]

print("=== DS-DE-081 采集开始 ===", flush=True)

# 1. 业绩快报
print("\n[1/3] 采集业绩快报 stock_yjkb_em...", flush=True)
yjkb_dfs = []
for i, period in enumerate(PERIODS):
    print(f"  [{i+1}/{len(PERIODS)}] {period}...", flush=True)
    try:
        df = ak.stock_yjkb_em(date=period)
        if df is not None and not df.empty:
            df["报告期"] = period
            yjkb_dfs.append(df)
    except Exception as e:
        print(f"  {period}: FAIL {e}", flush=True)
    time.sleep(0.3)

if yjkb_dfs:
    yjkb = pd.concat(yjkb_dfs, ignore_index=True)
    yjkb.to_parquet(OUT / "yjkb.parquet", index=False)
    print(f"  业绩快报: {yjkb.shape[0]} 行")
else:
    print("  业绩快报: 无数据")

# 2. 股东增减持
print("\n[2/3] 采集股东增减持 stock_gdfx_holding_change_em...", flush=True)
gdhq_dfs = []
for i, period in enumerate(PERIODS):
    print(f"  [{i+1}/{len(PERIODS)}] {period}...", flush=True)
    try:
        df = ak.stock_gdfx_holding_change_em(date=period)
        if df is not None and not df.empty:
            df["报告期"] = period
            gdhq_dfs.append(df)
    except Exception as e:
        print(f"  {period}: FAIL {e}", flush=True)
    time.sleep(0.3)

if gdhq_dfs:
    gdhq = pd.concat(gdhq_dfs, ignore_index=True)
    gdhq.to_parquet(OUT / "gdhq.parquet", index=False)
    print(f"  股东增减持: {gdhq.shape[0]} 行")
else:
    print("  股东增减持: 无数据")

# 3. 大宗交易（按日期区间，从 2010 起，逐月采集）
print("\n[3/3] 采集大宗交易 stock_dzjy_mrmx...", flush=True)
dzjy_dfs = []
start = "20100101"
end = "20261118"
# 按季度分批采集
cur = pd.Timestamp(start)
end_ts = pd.Timestamp(end)
batch = 90  # 90天一批
while cur <= end_ts:
    batch_end = min(cur + pd.Timedelta(days=batch - 1), end_ts)
    s = cur.strftime("%Y%m%d")
    e = batch_end.strftime("%Y%m%d")
    print(f"  {s} ~ {e}...", flush=True)
    try:
        df = ak.stock_dzjy_mrmx(symbol="A股", start_date=s, end_date=e)
        if df is not None and not df.empty:
            dzjy_dfs.append(df)
    except Exception as e:
        print(f"  {s}~{e}: FAIL {e}", flush=True)
    cur = batch_end + pd.Timedelta(days=1)
    time.sleep(0.3)

if dzjy_dfs:
    dzjy = pd.concat(dzjy_dfs, ignore_index=True)
    dzjy.to_parquet(OUT / "dzjy.parquet", index=False)
    print(f"  大宗交易: {dzjy.shape[0]} 行")
else:
    print("  大宗交易: 无数据")

print("\n=== DS-DE-081 采集完成 ===", flush=True)