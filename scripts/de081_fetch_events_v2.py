#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-081 · 业绩快报 + 股东增减持 + 大宗交易采集（修复版）

- 业绩快报：stock_yjkb_em（已完成）
- 股东增减持：巨潮 stock_hold_change_cninfo + 上交所/深交所 stock_share_hold_change_sse/szse
- 大宗交易：stock_dzjy_mrmx（已完成）

输出：data/de081/yjkb.parquet, gdhq.parquet, dzjy.parquet
"""
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de081")
OUT.mkdir(parents=True, exist_ok=True)

def main():
    print("=== DS-DE-081 采集开始（修复版） ===", flush=True)

    # 1. 业绩快报（已完成，直接读取）
    print("\n[1/3] 业绩快报 stock_yjkb_em（已完成）...", flush=True)
    yjkb_path = OUT / "yjkb.parquet"
    if yjkb_path.exists():
        yjkb = pd.read_parquet(yjkb_path)
        print(f"  已有: {yjkb.shape[0]} 行")
    else:
        # 采集（仅当文件不存在时）
        PERIODS = []
        for year in range(2010, 2027):
            for mmdd in ["0331", "0630", "0930", "1231"]:
                PERIODS.append(f"{year}{mmdd}")
        PERIODS = [p for p in PERIODS if p <= "20260930"]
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
            yjkb.to_parquet(yjkb_path, index=False)
            print(f"  采集完成: {yjkb.shape[0]} 行")
        else:
            print("  无数据")

    # 2. 股东增减持：巨潮 + 交易所
    print("\n[2/3] 股东增减持（巨潮 + 交易所）...", flush=True)
    
    # 2.1 巨潮 stock_hold_change_cninfo（全市场）
    print("  巨潮 stock_hold_change_cninfo（全市场）...", flush=True)
    try:
        cninfo = ak.stock_hold_change_cninfo(symbol="全部")
        if cninfo is not None and not cninfo.empty:
            cninfo.to_parquet(OUT / "gdhq_cninfo.parquet", index=False)
            print(f"  巨潮全市场: {cninfo.shape[0]} 行")
            print(f"  columns: {list(cninfo.columns)}")
        else:
            print("  巨潮无数据")
    except Exception as e:
        print(f"  巨潮失败: {e}")
    
    # 2.2 上交所 stock_share_hold_change_sse
    print("  上交所 stock_share_hold_change_sse...", flush=True)
    try:
        sse = ak.stock_share_hold_change_sse(symbol="全部")
        if sse is not None and not sse.empty:
            sse.to_parquet(OUT / "gdhq_sse.parquet", index=False)
            print(f"  上交所: {sse.shape[0]} 行")
            print(f"  columns: {list(sse.columns)}")
        else:
            print("  上交所无数据")
    except Exception as e:
        print(f"  上交所失败: {e}")
    
    # 2.3 深交所 stock_share_hold_change_szse
    print("  深交所 stock_share_hold_change_szse...", flush=True)
    try:
        szse = ak.stock_share_hold_change_szse(symbol="全部")
        if szse is not None and not szse.empty:
            szse.to_parquet(OUT / "gdhq_szse.parquet", index=False)
            print(f"  深交所: {szse.shape[0]} 行")
            print(f"  columns: {list(szse.columns)}")
        else:
            print("  深交所无数据")
    except Exception as e:
        print(f"  深交所失败: {e}")

    # 合并三源
    gdhq_parts = []
    for src_name, src_path in [("cninfo", OUT / "gdhq_cninfo.parquet"),
                                 ("sse", OUT / "gdhq_sse.parquet"),
                                 ("szse", OUT / "gdhq_szse.parquet")]:
        if src_path.exists():
            df = pd.read_parquet(src_path)
            df["_source"] = src_name
            gdhq_parts.append(df)
            print(f"  合并 {src_name}: {df.shape[0]} 行")
    
    if gdhq_parts:
        gdhq = pd.concat(gdhq_parts, ignore_index=True)
        gdhq.to_parquet(OUT / "gdhq.parquet", index=False)
        print(f"\n  股东增减持合并: {gdhq.shape[0]} 行")
    else:
        print("  无股东增减持数据")

    # 3. 大宗交易（已完成，直接读取）
    print("\n[3/3] 大宗交易 stock_dzjy_mrmx（已完成）...", flush=True)
    dzjy_path = OUT / "dzjy.parquet"
    if dzjy_path.exists():
        dzjy = pd.read_parquet(dzjy_path)
        print(f"  已有: {dzjy.shape[0]} 行")
    else:
        # 采集（仅当文件不存在时）
        dzjy_dfs = []
        start = "20100101"
        end = "20261118"
        cur = pd.Timestamp(start)
        end_ts = pd.Timestamp(end)
        batch = 90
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
            dzjy.to_parquet(dzjy_path, index=False)
            print(f"  采集完成: {dzjy.shape[0]} 行")

    print("\n=== DS-DE-081 采集完成 ===", flush=True)


if __name__ == "__main__":
    main()