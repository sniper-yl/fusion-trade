"""资金流向因子 (SG-003).

DS-DEV-005：自 src/factors/flow.py 逐字搬迁（数值零变化死线，禁止顺手优化）。
"""
import numpy as np
import pandas as pd


def compute_all(df):
    out = {}
    if "amount" in df.columns:
        amt = df["amount"].astype(float)
        out["amount_ma5"] = amt.rolling(5).mean()
        out["amount_ratio"] = amt / amt.rolling(20).mean()
    if "volume" in df.columns:
        v = df["volume"].astype(float)
        out["vol_ma5"] = v.rolling(5).mean()
        out["vol_ratio"] = v / v.rolling(20).mean()
    # 主力净流入代理：当日涨跌幅 * 成交量
    if "close" in df.columns and "volume" in df.columns:
        ret = df["close"].astype(float).pct_change()
        out["flow_proxy"] = ret * df["volume"].astype(float)
    return out
