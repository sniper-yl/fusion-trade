#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-082 · 分红除权除息事件表采集（东财 + 巨潮双源）

本地 pytdx xdxr 不可用，改用东财 stock_fhps_em（分红送配）+ 巨潮 stock_dividend_cninfo 交叉验证
"""
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de082")
OUT.mkdir(parents=True, exist_ok=True)

def add_prefix(code):
    code = str(code).zfill(6)
    if code.startswith(("6", "5")):
        return "sh." + code
    elif code.startswith(("0", "3", "2", "1")):
        return "sz." + code
    elif code.startswith(("8", "4", "9")):
        return "bj." + code
    return code

def main():
    print("=== DS-DE-082 采集开始 ===", flush=True)

    # 1. 东财分红送配（按报告期采集）
    print("\n[1/3] 东财 stock_fhps_em（分红送配）...", flush=True)
    PERIODS = []
    for year in range(2005, 2027):
        for mmdd in ["0331", "0630", "0930", "1231"]:
            PERIODS.append(f"{year}{mmdd}")
    PERIODS = [p for p in PERIODS if p <= "20260930"]

    fhps_dfs = []
    for i, period in enumerate(PERIODS):
        if i % 20 == 0:
            print(f"  [{i+1}/{len(PERIODS)}] {period}...", flush=True)
        try:
            df = ak.stock_fhps_em(date=period)
            if df is not None and not df.empty:
                df["报告期"] = period
                fhps_dfs.append(df)
        except Exception as e:
            pass
        time.sleep(0.2)

    if not fhps_dfs:
        print("  东财无数据")
        return

    fhps = pd.concat(fhps_dfs, ignore_index=True)
    print(f"  原始 concat 后 columns: {list(fhps.columns)}")
    # 先重命名，再处理
    rename_map = {
        "名称": "name",
        "送转股份-送转总比例": "bonus_total_ratio",
        "送转股份-送转比例": "bonus_ratio",
        "送转股份-转股比例": "convert_ratio",
        "现金分红-现金分红比例": "cash_dividend_ratio",
        "现金分红-股息率": "dividend_yield",
        "每股收益": "eps",
        "每股净资产": "bps",
        "每股公积金": "capital_reserve",
        "每股未分配利润": "undistributed_profit",
        "净利润同比增长": "net_profit_yoy",
        "总股本": "total_shares",
        "预案公告日": "plan_announce_date",
        "股权登记日": "record_date",
        "除权除息日": "ex_date",
        "方案进度": "plan_status",
        "最新公告日期": "latest_announce_date",
    }
    fhps = fhps.rename(columns=rename_map)
    print(f"  重命名后 columns: {list(fhps.columns)}")
    # code 列由 代码 转换
    if "代码" in fhps.columns:
        fhps["code"] = fhps["代码"].apply(add_prefix)
        fhps = fhps.drop(columns=["代码"])
    # 去重 name（原 名称 已重命名为 name）
    keep_cols = ["code", "name", "报告期"]
    for v in rename_map.values():
        if v in fhps.columns:
            keep_cols.append(v)
    # 去重 keep_cols 中的重复
    keep_cols = list(dict.fromkeys(keep_cols))
    fhps_out = fhps[keep_cols].copy()
    # 强制添加 ex_date 列（若不存在）
    if "ex_date" not in fhps_out.columns:
        print(f"  ⚠️ ex_date 列不存在，检查数据质量")
        for col in ["股权登记日", "ex_date"]:
            if col in fhps.columns:
                fhps_out["ex_date"] = fhps[col]
                break
    fhps_out = fhps_out.dropna(subset=["code", "ex_date"])
    fhps_out = fhps_out.drop_duplicates(subset=["code", "ex_date"], keep="first")
    fhps_out.to_parquet(OUT / "fhps_em.parquet", index=False)
    print(f"  东财分红送配: {fhps_out.shape[0]} 行，除权除息日 {fhps_out['ex_date'].min()}~{fhps_out['ex_date'].max()}")

    # 2. 巨潮分红（抽样 100 票）
    print("\n[2/3] 巨潮 stock_dividend_cninfo（抽样交叉验证）...", flush=True)
    sample_codes = fhps_out["code"].drop_duplicates().head(100).tolist()
    cninfo_dfs = []
    for j, code in enumerate(sample_codes):
        if j % 20 == 0:
            print(f"  抽样 {j+1}/100: {code}", flush=True)
        try:
            df = ak.stock_dividend_cninfo(symbol=code.replace(".", ""))
            if df is not None and not df.empty:
                df["code"] = add_prefix(code)
                cninfo_dfs.append(df)
        except Exception as e:
            pass
        time.sleep(0.1)

    if cninfo_dfs:
        cninfo = pd.concat(cninfo_dfs, ignore_index=True)
        cninfo = cninfo.rename(columns={
            "实施方案公告日期": "plan_announce_date",
            "分红类型": "div_type",
            "送股比例": "bonus_ratio",
            "转增比例": "convert_ratio",
            "派息比例": "cash_dividend_ratio",
            "股权登记日": "record_date",
            "除权日": "ex_date",
            "派息日": "pay_date",
            "股份到账日": "arrival_date",
            "实施方案分红说明": "plan_note",
            "报告时间": "report_time",
        })
        cninfo["code"] = cninfo["code"].apply(add_prefix)
        keep_cn = [c for c in cninfo.columns if c in ["code", "plan_announce_date", "div_type", "bonus_ratio",
                              "convert_ratio", "cash_dividend_ratio",
                              "record_date", "ex_date", "pay_date",
                              "arrival_date", "plan_note", "report_time"]]
        cninfo_out = cninfo[keep_cn].copy()
        cninfo_out = cninfo_out.dropna(subset=["code", "ex_date"])
        cninfo_out.to_parquet(OUT / "dividend_cninfo.parquet", index=False)
        print(f"  巨潮抽样: {cninfo_out.shape[0]} 行")
    else:
        print("  巨潮无抽样数据")
        cninfo_out = pd.DataFrame()

    # 3. 交叉验证报告
    print("\n[3/3] 交叉验证...", flush=True)
    if cninfo_out.shape[0] > 0:
        merged = pd.merge(
            fhps_out[["code", "ex_date", "cash_dividend_ratio", "bonus_ratio", "convert_ratio"]],
            cninfo_out[["code", "ex_date", "cash_dividend_ratio", "bonus_ratio", "convert_ratio"]],
            on=["code", "ex_date"], how="outer", indicator=True, suffixes=("_em", "_cninfo")
        )
        both = merged[merged["_merge"] == "both"]
        left_only = merged[merged["_merge"] == "left_only"]
        right_only = merged[merged["_merge"] == "right_only"]
        print(f"  双方都有: {both.shape[0]} 行")
        print(f"  仅东财: {left_only.shape[0]} 行")
        print(f"  仅巨潮: {right_only.shape[0]} 行")
        if both.shape[0] > 0:
            cash_match = (both["cash_dividend_ratio_em"] == both["cash_dividend_ratio_cninfo"]).sum()
            bonus_match = (both["bonus_ratio_em"] == both["bonus_ratio_cninfo"]).sum()
            print(f"  现金分红比例一致: {cash_match}/{both.shape[0]} = {cash_match/both.shape[0]*100:.1f}%")
            print(f"  送股比例一致: {bonus_match}/{both.shape[0]} = {bonus_match/both.shape[0]*100:.1f}%")

    print("\n=== DS-DE-082 采集完成 ===", flush=True)


if __name__ == "__main__":
    main()