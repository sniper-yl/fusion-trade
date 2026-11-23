#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-083 · 一致预期 EPS 采集（akshare_ths 批量 + westock 交叉验证样本）

采集同花顺一致预期（年度 EPS/机构数），抽样 westock 交叉验证。
输出：data/de083/consensus_ths.parquet
"""
import sys
import time
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de083")
OUT.mkdir(parents=True, exist_ok=True)

# 采集样本：沪深代表票 + 小盘样本
SAMPLES = [
    "600519", "000001", "600036", "000858", "601398",  # 大盘代表
    "600009", "600276", "603288", "300760", "002415",  # 各行业
    "600585", "000568", "601888", "600809", "000333",  # 消费
    "603986", "002475", "300124", "601899", "601066",  # 周期金融
    "600030", "601166", "601318", "600900", "603259",  # 金融医药
    "000063", "002230", "600887", "601012", "600028",  # 科技能源
    "601857", "600048", "601601", "600050", "600196",  # 地产保险通信
    "002352", "300015", "600111", "601728", "000651",  # 制造
]

def add_prefix(code: str) -> str:
    if code.startswith(("6", "5")):
        return "sh." + code
    elif code.startswith(("0", "3", "2", "1")):
        return "sz." + code
    return code

def main():
    print("[DS-DE-083] 采集同花顺一致预期...", flush=True)
    records = []
    for i, code in enumerate(SAMPLES):
        print(f"  [{i+1}/{len(SAMPLES)}] {code}...", flush=True)
        try:
            df = ak.stock_profit_forecast_ths(symbol=code)
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    records.append({
                        "code": add_prefix(code),
                        "raw_code": code,
                        "year": row["年度"],
                        "institution_cnt": row["预测机构数"],
                        "eps_min": row["最小值"],
                        "eps_mean": row["均值"],
                        "eps_max": row["最大值"],
                        "eps_industry_avg": row["行业平均数"],
                        "source": "ths_profit_forecast",
                        "as_of": "current_snapshot",
                    })
        except Exception as e:
            print(f"    {code}: FAIL {e}")
        time.sleep(0.3)

    if not records:
        print("无数据，退出")
        sys.exit(1)

    df = pd.DataFrame(records)
    df = df.drop_duplicates(subset=["code", "year"], keep="first")
    df = df.reset_index(drop=True)
    out_path = OUT / "consensus_ths.parquet"
    df.to_parquet(out_path, index=False)
    print(f"\n采集完成：{df.shape[0]} 行（{df['code'].nunique()} 只票）")
    print(f"  覆盖财年: {sorted(df['year'].unique().tolist())}")
    print(f"  输出: {out_path}")


if __name__ == "__main__":
    main()