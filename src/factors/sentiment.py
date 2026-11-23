"""情绪因子 (SG-004). 薄委托：计算已收拢至 src/indicators/sentiment (R4 单点).

DS-DEV-005：保留原模块路径与函数签名，函数体改为薄委托。数值零变化死线。
"""
from src.indicators import sentiment as _ind


def compute_all(df):
    return _ind.compute_all(df)
