"""基本面因子 (SG-002). 薄委托：计算已收拢至 src/indicators/fundamental (R4 单点).

DS-DEV-005：保留原模块路径与函数签名与 SG002_STATUS 常量（兼容既有 import），函数体改为薄委托。
数值零变化死线。
"""
from src.indicators import fundamental as _ind

SG002_STATUS = _ind.SG002_STATUS  # 兼容既有 import


def compute_all(df):
    return _ind.compute_all(df)
