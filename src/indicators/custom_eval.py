"""自定义因子纯表达式求值 (SG-005). 不查注册表、不碰全局状态；注册表 CRUD 仍留在 factors/custom.py.

DS-DEV-005：自 src/factors/custom.py::evaluate 抽出纯求值逻辑（eval 白名单 + 列名注入 +
Series/标量归一化），逐字搬迁。本模块只做纯表达式求值，使指标定义只有这一份 (R4 单点)。
"""
import numpy as np
import pandas as pd


def evaluate_expr(expr, df):
    ns = {"df": df, "pd": pd, "np": np}
    # expose columns as variables
    for col in df.columns:
        ns[col] = df[col]
    val = eval(expr, {"__builtins__": {}}, ns)
    if isinstance(val, pd.Series):
        return val
    return pd.Series(val, index=df.index)
