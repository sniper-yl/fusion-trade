#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-080 · 东财近 14 天涨停池互验

采集最近 14 个交易日的 stock_zt_pool_em，与本地派生结果对拍。
输出：data/de080/verify_em.parquet + 一致率报告
"""
import sqlite3
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de080")
OUT.mkdir(parents=True, exist_ok=True)

def main():
    t0 = time.time()
    print("[DS-DE-080] 互验：采集东财近 14 交易日涨停池...")

    # 1. 获取最近 14 个交易日（≤ 今天）
    import datetime
    today = datetime.date.today().strftime("%Y-%m-%d")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    trade_cal = pd.read_sql(
        f"SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date <= '{today}' ORDER BY trade_date DESC LIMIT 14",
        conn
    )
    conn.close()
    dates = trade_cal["trade_date"].tolist()
    print(f"  互验日期: {dates}")

    # 2. 采集东财涨停池
    em_records = []
    for d in dates:
        print(f"  采集 {d}...", flush=True)
        try:
            df = ak.stock_zt_pool_em(date=d)
            if df is not None and not df.empty:
                df["trade_date"] = d
                em_records.append(df)
        except Exception as e:
            print(f"    {d}: FAIL {e}")
        time.sleep(0.2)

    if not em_records:
        print("  无东财数据，退出")
        return

    em_df = pd.concat(em_records, ignore_index=True)
    # 标准化代码
    def add_prefix(code):
        code = str(code).zfill(6)
        if code.startswith(("6", "5")):
            return "sh." + code
        elif code.startswith(("0", "3", "2", "1")):
            return "sz." + code
        elif code.startswith(("8", "4", "9")):
            return "bj." + code
        return code
    em_df["code"] = em_df["代码"].apply(add_prefix)
    em_df = em_df.rename(columns={
        "名称": "name",
        "涨跌幅": "em_pct_chg",
        "最新价": "em_close",
        "涨停价": "em_limit_price",
        "换手率": "em_turnover",
        "流通市值": "em_float_mv",
        "所属行业": "em_industry",
    })
    em_df = em_df[["code", "trade_date", "name", "em_pct_chg", "em_close", "em_limit_price"]]

    # 3. 读取本地派生结果
    local = pd.read_parquet(OUT / "limit_marks.parquet")
    # 只取互验日期范围内的涨停行
    local_up = local[(local["trade_date"].isin(dates)) & (local["is_limit_up"] == 1)][
        ["code", "trade_date", "pct_chg", "close", "effective_limit_pct", "board", "is_st"]
    ]

    # 4. 合并对比
    merged = pd.merge(local_up, em_df, on=["code", "trade_date"], how="outer", indicator=True)

    # 统计
    both = merged[merged["_merge"] == "both"]
    local_only = merged[merged["_merge"] == "left_only"]
    em_only = merged[merged["_merge"] == "right_only"]

    print(f"\n=== 互验结果 ===")
    print(f"  交叉验证天数: {len(dates)}")
    print(f"  本地派生涨停: {local_up.shape[0]} 行")
    print(f"  东财池涨停: {em_df.shape[0]} 行")
    print(f"  双方都有 (匹配): {both.shape[0]} 行")
    print(f"  仅本地有: {local_only.shape[0]} 行")
    print(f"  仅东财有: {em_only.shape[0]} 行")

    # 一致率
    if local_up.shape[0] > 0:
        recall = both.shape[0] / local_up.shape[0]
        print(f"  本地召回率 (东财覆盖本地): {recall*100:.1f}%")
    if em_df.shape[0] > 0:
        precision = both.shape[0] / em_df.shape[0]
        print(f"  东财精确率 (本地覆盖东财): {precision*100:.1f}%")

    # 差异样例
    if local_only.shape[0] > 0:
        print(f"\n  差异样例 (仅本地有，前 5):")
        for _, r in local_only.head(5).iterrows():
            print(f"    {r['code']} {r['trade_date']} pct={r['pct_chg']:.4f} board={r['board']} st={r['is_st']}")
    if em_only.shape[0] > 0:
        print(f"  差异样例 (仅东财有，前 5):")
        for _, r in em_only.head(5).iterrows():
            print(f"    {r['code']} {r['trade_date']} pct={r['em_pct_chg']:.4f}")

    # 保存
    merged.to_parquet(OUT / "verify_em.parquet", index=False)
    print(f"\n  互验详情已保存: {OUT / 'verify_em.parquet'}")


if __name__ == "__main__":
    main()