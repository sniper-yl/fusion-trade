"""自定义因子 (SG-005)：用户 Python 表达式，总量上限 <=20 (R6).

DS-DEV-005：注册表 CRUD (_custom_registry / register / unregister / list_custom) 与
compute_all（try/except 填 NaN 行为）保留在本模块（属状态管理，非指标定义）；仅把纯表达式求值
薄委托至 src/indicators/custom_eval.evaluate_expr（R4 单点）。数值零变化死线。
"""
import numpy as np
import pandas as pd
from . import CUSTOM_FACTOR_CAP
from src.indicators.custom_eval import evaluate_expr  # 纯求值收拢至 indicators (R4 单点)

_custom_registry = {}  # name -> expr


def register(name, expr, db_path=None):
    if name in _custom_registry:
        raise ValueError(f"custom factor '{name}' already registered")
    if len(_custom_registry) >= CUSTOM_FACTOR_CAP:
        raise ValueError(f"custom factor cap exceeded: {CUSTOM_FACTOR_CAP}")
    # compile check
    compile(expr, f"<factor:{name}>", "eval")
    _custom_registry[name] = expr
    return True


def unregister(name):
    _custom_registry.pop(name, None)


def list_custom():
    return list(_custom_registry.keys())


def evaluate(name, df):
    # 薄委托：表达式求值收拢至 indicators.custom_eval.evaluate_expr（不查注册表、不碰全局状态）
    expr = _custom_registry[name]
    return evaluate_expr(expr, df)


def compute_all(df):
    out = {}
    for name in _custom_registry:
        try:
            out[name] = evaluate(name, df)
        except Exception:
            out[name] = pd.Series([np.nan] * len(df), index=df.index)
    return out
