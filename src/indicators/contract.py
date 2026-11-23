"""指标模块输入约定工具 (契约 §2.3). 默认不隐式拦截，strict=True 才校验 trade_date 升序。

DS-DEV-005：新增工具模块，不参与数值计算（仅边界显式校验），不破坏数值零变化。
调用方在边界显式调用；默认仅校验必需列与可转 float；strict=True 才校验升序。
新增运行时断言属于行为变化，故默认不得隐式拦截。
"""
import pandas as pd

_REQUIRED_COLS = ["trade_date", "open", "high", "low", "close", "volume"]


def assert_input(df, strict=False):
    """显式调用入口：默认仅校验必需列与可转 float；strict=True 才校验 trade_date 升序。"""
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a pandas DataFrame")
    missing = [c for c in _REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")
    # 可转 float 校验（不修改入参）
    for c in ["open", "high", "low", "close"]:
        try:
            df[c].astype(float)
        except Exception as e:
            raise ValueError(f"column {c} not convertible to float: {e}")
    if strict:
        td = df["trade_date"].astype(str)
        if not (td == td.sort_values().values).all():
            raise ValueError("trade_date not strictly ascending")
    return True
