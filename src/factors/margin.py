"""两融因子（4 个代表因子）。

来源：SL-DEV-005/007/008 研究脚本中事前锁定的 4 个公式，**逐字迁入**（不改口径、不改符号）。
本模块只是把研究脚本里的实现收进代码库，使注册表能真正登记并复算；
不引入任何新因子、不调整参数（口径变更须另立架构判定单，R5）。

数据前提：df 含两融快照列（rzye/rzmre/rqye/rzrqye）与成交额/流通市值列。
分母非正一律留 NaN（R1：不造数、不填 0）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _pick(df, *names):
    """按优先级取第一个存在的列名；都没有则抛 KeyError（不静默当 0）。"""
    for n in names:
        if n in df.columns:
            return df[n]
    raise KeyError(f"缺少列：{names}（可用列：{list(df.columns)[:12]}…）")


def safe_div(a, b, *, positive_denominator=True):
    """与 SL-DEV-005/007 的 _safe_div 逐字一致：分母非正（或非有限）留 NaN。"""
    a = pd.to_numeric(a, errors="coerce").astype(float)
    b = pd.to_numeric(b, errors="coerce").astype(float)
    ok = np.isfinite(a) & np.isfinite(b)
    ok &= (b > 0) if positive_denominator else (b != 0)
    return pd.Series(np.where(ok, a / b.replace(0, np.nan), np.nan), index=a.index)


def short_ratio(df, *, num="rqye", den="rzrqye"):
    """A3 融券余额占两融余额比（现版最强）。"""
    return safe_div(_pick(df, num), _pick(df, den))


def buy_turnover(df, *, num="rzmre", den=("amount", "amount_T")):
    """A5 融资买入额占成交额比。"""
    return safe_div(_pick(df, num), _pick(df, den) if isinstance(den, tuple) else df[den])


def buy_to_balance(df, *, num="rzmre", den="rzye"):
    """A6 融资买入额占融资余额比（业界最强基线）。"""
    return safe_div(_pick(df, num), _pick(df, den))


def short_to_mv(df, *, num="rqye", den=("circulating_mv", "mv_T", "mv")):
    """A7 融券余额占流通市值比。"""
    return safe_div(_pick(df, num), _pick(df, den) if isinstance(den, tuple) else df[den])


# 注册表用元数据（公式字符串与 SL-DEV-007 FACTORS 逐字对齐）
MARGIN_SPECS = [
    {"factor_id": "A3_short_ratio", "name": "融券余额占比",
     "formula": "rqye / rzrqye", "params": {},
     "dependencies": ["rqye", "rzrqye"]},
    {"factor_id": "A5_buy_turnover", "name": "融资买入占成交额",
     "formula": "rzmre_T / stock_daily.amount_T", "params": {},
     "dependencies": ["rzmre", "amount"]},
    {"factor_id": "A6_buy_to_balance", "name": "融资买入占融资余额",
     "formula": "rzmre_T / rzye_T", "params": {},
     "dependencies": ["rzmre", "rzye"]},
    {"factor_id": "A7_short_to_mv", "name": "融券余额占流通市值",
     "formula": "rqye_T / circulating_mv_T", "params": {},
     "dependencies": ["rqye", "circulating_mv"]},
]

_FUNCS = {
    "A3_short_ratio": short_ratio,
    "A5_buy_turnover": buy_turnover,
    "A6_buy_to_balance": buy_to_balance,
    "A7_short_to_mv": short_to_mv,
}


def compute_all(df):
    """返回 {factor_id: Series}；缺列时该因子抛 KeyError（由调用方决定是否跳过）。"""
    return {fid: fn(df) for fid, fn in _FUNCS.items()}
