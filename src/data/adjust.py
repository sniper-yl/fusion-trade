"""复权派生实现 (唯一入口，R4)。hfq = 原始价 * adj_factor / adj_factor_latest。"""
import pandas as pd
from pathlib import Path as _P


def apply_hfq(df: pd.DataFrame, price_cols=None, base_factor=None, db_path=None, code=None) -> pd.DataFrame:
    if price_cols is None:
        price_cols = ["open", "high", "low", "close"]
    df = df.copy()
    if "adj_factor" not in df.columns:
        return df
    
    # P0: 基准必须显式传入或查全库最新交易日因子，禁止用切片末行默认 (R5/AD-001.3)
    if base_factor is None:
        if db_path is None or code is None:
            raise ValueError(
                "apply_hfq requires either base_factor explicitly, or both db_path and code "
                "to query the latest adj_factor from full database. Using window slice is forbidden (R5)."
            )
        from .storage import latest_adj_factor
        base_factor = latest_adj_factor(code, db_path)
        if base_factor is None:
            base_factor = 1.0
    
    factor = df["adj_factor"] / base_factor
    for c in price_cols:
        if c in df.columns:
            df[c] = df[c] * factor
    return df
