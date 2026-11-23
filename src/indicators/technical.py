"""技术指标 (SG-001). 输入 df 必须含 hfq 价格 (open/high/low/close/volume) + trade_date.

DS-DEV-005：自 src/factors/technical.py 逐字搬迁（数值零变化死线，禁止顺手优化）。
含未使用的 _s 辅助函数（保持未使用状态，详见交付文档）。
"""
import numpy as np
import pandas as pd


def _s(df, col):
    return pd.Series(df[col].values, index=df.index, dtype=float)


def ma_system(df, windows=(5, 10, 20, 60)):
    out = {}
    c = df["close"].astype(float)
    for w in windows:
        out[f"ma_{w}"] = c.rolling(w).mean()
    # ma bias
    out["ma_bias_20"] = (c / c.rolling(20).mean() - 1) * 100
    return out


def macd(df, fast=12, slow=26, signal=9):
    c = df["close"].astype(float)
    ema_fast = c.ewm(span=fast, adjust=False).mean()
    ema_slow = c.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    hist = (dif - dea) * 2
    return {"macd_dif": dif, "macd_dea": dea, "macd_hist": hist}


def rsi(df, period=14):
    c = df["close"].astype(float)
    delta = c.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    return {f"rsi_{period}": rsi}


def bollinger(df, period=20, k=2):
    c = df["close"].astype(float)
    mid = c.rolling(period).mean()
    std = c.rolling(period).std()
    upper = mid + k * std
    lower = mid - k * std
    width = (upper - lower) / mid
    pctb = (c - lower) / (upper - lower)
    return {"boll_mid": mid, "boll_upper": upper, "boll_lower": lower,
            "boll_width": width, "boll_pctb": pctb}


def compute_all(df):
    out = {}
    out.update(ma_system(df))
    out.update(macd(df))
    out.update(rsi(df))
    out.update(bollinger(df))
    return out
