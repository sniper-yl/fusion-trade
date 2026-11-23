"""情绪因子 (SG-004).

DS-DEV-005：自 src/factors/sentiment.py 逐字搬迁（数值零变化死线，禁止顺手优化）。
"""
import numpy as np
import pandas as pd


def compute_all(df):
    out = {}
    c = df["close"].astype(float)
    # 涨停计数代理：单日涨幅 > 9.5%
    ret = c.pct_change()
    out["limit_up_flag"] = (ret >= 0.095).astype(int)
    # 换手率异动代理：volume / 20日均量
    if "volume" in df.columns:
        v = df["volume"].astype(float)
        out["turnover_anomaly"] = v / v.rolling(20).mean()
    # 连板计数 (简化)
    streak = (ret >= 0.095).astype(int)
    out["limit_streak"] = streak.groupby((streak == 0).cumsum()).cumsum()
    return out
