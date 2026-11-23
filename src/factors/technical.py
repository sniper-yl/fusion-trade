"""技术指标 (SG-001). 薄委托：计算已收拢至 src/indicators/technical (R4 单点).

DS-DEV-005：保留原模块路径与函数签名，函数体改为薄委托 return indicators.technical.xxx(df)；
既有 import 不受影响。_s 占位保留（未使用，原样保留以防"顺手删掉"）。数值零变化死线。
"""
import numpy as np  # noqa: F401 保留占位，兼容历史 import 习惯（本模块计算逻辑已迁至 indicators）
import pandas as pd  # noqa: F401 占位，_s 仍引用

from src.indicators import technical as _ind


def _s(df, col):
    # 占位：原辅助函数逐字搬迁至 indicators/technical.py（保持未使用状态，详见交付 DS-DEV-005）
    return pd.Series(df[col].values, index=df.index, dtype=float)


def ma_system(df, windows=(5, 10, 20, 60)):
    return _ind.ma_system(df, windows)


def macd(df, fast=12, slow=26, signal=9):
    return _ind.macd(df, fast=fast, slow=slow, signal=signal)


def rsi(df, period=14):
    return _ind.rsi(df, period=period)


def bollinger(df, period=20, k=2):
    return _ind.bollinger(df, period=period, k=k)


def compute_all(df):
    return _ind.compute_all(df)
