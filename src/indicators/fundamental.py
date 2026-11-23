"""基本面因子 (SG-002). 仅在 df 含对应字段时计算；缺失字段置空 (R1 禁止填充).

DS-DEV-005：自 src/factors/fundamental.py 逐字搬迁（数值零变化死线，禁止顺手优化）。
含二元组返回与 SG002_STATUS 原值。
"""
import numpy as np
import pandas as pd

# P1-2: SG-002 状态。S1 库无财务字段 -> pending_fundamental_data，不得静默以错名因子冒充。
SG002_STATUS = "pending_fundamental_data"


def compute_all(df):
    out = {}
    found_fundamental = False
    # PE/PB/ROE/营收增速/毛利率 若存在则原样透传 (不造数)
    for col in ["pe", "pb", "roe", "revenue_growth", "gross_margin"]:
        if col in df.columns and df[col].notna().any():
            found_fundamental = True
            out[col] = pd.Series(df[col].values, index=df.index, dtype=float)
    # P1-2: 成交额类代理 (close*volume)，非市值；更名为 dollar_volume_proxy 消除误导
    if "close" in df.columns and "volume" in df.columns:
        out["dollar_volume_proxy"] = df["close"].astype(float) * df["volume"].astype(float)
    return out, SG002_STATUS if not found_fundamental else "ok"
