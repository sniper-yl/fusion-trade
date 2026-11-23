"""WorldQuant Alpha101 因子公式逐字移植（SL-DEV-027）。

来源
----
公式取自 **Kakushadze, Z. (2016). "101 Formulaic Alphas." Wilmott Magazine, 84:72-80**
（arXiv:1601.00991）。原文逐条见 `docs/source_verification_dev.md` §一 与
各函数 docstring 的 `Alpha#NNN:` 原文。协议：公式为公开学术发表（论文正文），
本研究仅移植公式定义，**不引入 WorldQuant 任何代码/框架/数据**。

本模块**零第三方框架依赖**：仅 `numpy` + `pandas`，与 `alpha158.py` 同风格。

算子口径（与原文对齐，详见 `docs/source_verification_dev.md` §三）
--------------------------------------------------------------
原文定义（Kakushadze §2）：
* `returns` = 日收益率（close/close_prev − 1）
* `vwap` = 成交额 / 成交量（原文本库无 vwap 字段，用 `amount/volume` 等价还原；**口径偏差已登记**）
* `adv{d}` = 过去 d 日平均成交额（原文 "average daily dollar volume"，用 `amount` 的 d 日均值）
* `cap` = 流通市值（`daily_market_cap.circulating_mv`）
* `rank(x)` = 截面百分位秩（0~1）——**截面算子**，需同日多票
* `scale(x, a)` = x * a / sum(|x|) ——**截面算子**
* `indneutralize(x, g)` = 按行业组 g 去均值 ——**截面算子**
* `decay_linear(x, d)` = 加权线性衰减均值，权重 d, d-1, ..., 1
* `delta(x, d)` = x − delay(x, d)
* `signedpower(x, a)` = sign(x) * |x|^a
* `ts_argmax/ts_argmin(x, d)` = 窗口内最大值/最小值的 1-based 位置
* `ts_rank(x, d)` = x 在 d 窗口内的百分位秩

**截面算子处理（关键设计）**
--------------------------
本项目既有因子接口（`alpha158.py`）是**单票时序函数** `f(df) -> Series`；
而 Alpha101 的 `rank`/`scale`/`indneutralize` 是**截面算子**（同日跨票排序）。

本模块给出 **`xs`（cross-section context）可选参数**：
* `xs=None`（默认，单票时序）：截面算子**退化为时序版本**（`rank` → 窗口内时序分位），
  并在返回值的 `.attrs["degraded_xs"]` 标注退化算子清单——**不得当作原公式结果用于准入**；
* `xs=CrossSection(...)`：由截面层注入真实截面排序/中性化函数，公式口径与原文一致。

`admission` 状态：本模块全部因子为 **`admission="pending"`**——未接入验证引擎、
未过 gate1、未触样本外（SL-DEV-027 §六 边界）。接入见后续 `SL-AR-005`。

命名：`alpha101_NNN`（1~101，三位补零）。
"""

from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

ALPHA101_COUNT = 101
SOURCE = "Kakushadze (2016) 101 Formulaic Alphas, Wilmott 84:72-80 (arXiv:1601.00991)"
LICENSE = "公开学术论文公式（仅移植公式定义，不引入任何代码/框架）"
ADMISSION = "pending"


# ===========================================================================
# 截面上下文（CrossSection）— SL-AR-007 统一数据结构
# ===========================================================================
# 使用 cross_section.py 的统一 CrossSection 类，保证全项目一致
from src.factors.cross_section import CrossSection

# ===========================================================================
# 基础列取用
# ===========================================================================
def _col(df, name):
    if name not in df.columns:
        raise KeyError(f"Alpha101 需要字段 {name!r}，实际列：{list(df.columns)[:12]}")
    return pd.Series(df[name].to_numpy(dtype=float), index=df.index)


def _close(df):
    return _col(df, "close")


def _open(df):
    return _col(df, "open")


def _high(df):
    return _col(df, "high")


def _low(df):
    return _col(df, "low")


def _volume(df):
    return _col(df, "volume")


def _amount(df):
    return _col(df, "amount")


def _returns(df):
    """日收益率 close/close_prev − 1（原文 returns）。"""
    c = _close(df)
    return c / c.shift(1) - 1


def _vwap(df):
    """vwap = 成交额/成交量（本库无 vwap 字段，等价还原；零成交置 NaN）。"""
    amt = _amount(df)
    vol = _volume(df)
    return amt / vol.replace(0, np.nan)


def _adv(df, d=20):
    """adv{d} = 过去 d 日平均成交额（原文 average daily dollar volume）。"""
    return _amount(df).rolling(d, min_periods=1).mean()


def _cap(df):
    """cap = 流通市值（须调用方在 df 中提供 circulating_mv 列）。"""
    if "circulating_mv" in df.columns:
        return _col(df, "circulating_mv")
    raise KeyError("Alpha101 部分因子需要 circulating_mv 列（流通市值），未提供")


# ===========================================================================
# 时序算子
# ===========================================================================
def _delay(x, d):
    return x.shift(d)


def _delta(x, d):
    return x - x.shift(d)


def _signedpower(x, a):
    return np.sign(x) * np.abs(x) ** a


def _ts_sum(x, d):
    return x.rolling(d, min_periods=1).sum()


def _ts_mean(x, d):
    return x.rolling(d, min_periods=1).mean()


def _ts_std(x, d):
    return x.rolling(d, min_periods=1).std()


def _ts_min(x, d):
    return x.rolling(d, min_periods=1).min()


def _ts_max(x, d):
    return x.rolling(d, min_periods=1).max()


def _ts_product(x, d):
    return x.rolling(d, min_periods=1).apply(lambda y: np.nanprod(y), raw=True)


def _ts_rank(x, d):
    """x 在过去 d 窗口内的百分位秩（末值在窗口内的位置）。"""
    return x.rolling(d, min_periods=1).rank(pct=True)


def _ts_argmax(x, d):
    return x.rolling(d, min_periods=1).apply(
        lambda y: float(np.nanargmax(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _ts_argmin(x, d):
    return x.rolling(d, min_periods=1).apply(
        lambda y: float(np.nanargmin(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _correlation(a, b, d):
    return a.rolling(d, min_periods=1).corr(b)


def _covariance(a, b, d):
    return a.rolling(d, min_periods=1).cov(b)


def _decay_linear(x, d):
    """加权线性衰减均值：权重 d, d-1, ..., 1（最近值权重最大）。"""
    w = np.arange(1, d + 1, dtype=float)   # 1..d，最后一个（最新）权重最大

    def _wavg(y):
        y = np.asarray(y, dtype=float)
        valid = ~np.isnan(y)
        if not valid.any():
            return np.nan
        ww = w[-len(y):]
        wv = ww * valid
        s = wv.sum()
        return float(np.nansum(y * ww) / s) if s > 0 else np.nan

    return x.rolling(d, min_periods=1).apply(_wavg, raw=True)


# ===========================================================================
# 截面算子（单票退化 + 标注）
# ===========================================================================
# 退化追踪：pandas 的算术运算（如 `-1 * series`）会丢失 `.attrs`，
# 故不能只在算子返回值上设 attrs；改为「调用期缓冲 + 结果回填」（见 `_wrap`）。
_DEGRADE_BUF: list = []


def _mark_degraded(op: str):
    if op not in _DEGRADE_BUF:
        _DEGRADE_BUF.append(op)


def _rank(x, xs, win=20):
    """rank(x)：有 xs 时用截面秩；否则退化为窗口内时序分位并标注。"""
    if xs is not None and xs.has_rank():
        return pd.Series(xs.rank_fn(x.to_numpy(dtype=float)), index=x.index)
    _mark_degraded("rank")
    return x.rolling(win, min_periods=1).rank(pct=True)


def _scale(x, a, xs):
    """scale(x, a) = x * a / sum(|x|)；有 xs 时用截面；否则退化为全序列归一。"""
    if xs is not None and xs.has_scale():
        return pd.Series(xs.scale_fn(x.to_numpy(dtype=float), a), index=x.index)
    _mark_degraded("scale")
    denom = np.abs(x).sum()
    return x * a / denom if denom and np.isfinite(denom) else x * np.nan


def _indneutralize(x, xs, groups=None):
    """indneutralize(x, g)：按行业组去均值；无 xs 时退化为全局去均值并标注。"""
    if xs is not None and xs.has_indneutralize():
        return pd.Series(xs.indneutralize_fn(x.to_numpy(dtype=float), groups), index=x.index)
    _mark_degraded("indneutralize")
    return x - x.mean()


# ===========================================================================
# Alpha#1 ~ Alpha#101（公式逐字，窗口与原文一致）
# ===========================================================================
def alpha101_001(df, xs: Optional[CrossSection] = None):
    """Alpha#1: (rank(Ts_ArgMax(SignedPower(((returns < 0) ? stddev(returns, 20) : close), 2.), 5)) - 0.5)"""
    r = _returns(df)
    cond = pd.Series(np.where(r < 0, _ts_std(r, 20), _close(df)), index=df.index)
    return _rank(_ts_argmax(_signedpower(cond, 2.0), 5), xs) - 0.5


def alpha101_002(df, xs: Optional[CrossSection] = None):
    """Alpha#2: (-1 * correlation(rank(delta(log(volume), 2)), rank(((close - open) / open), 2), 6))"""
    v = _volume(df)
    c = _close(df)
    o = _open(df)
    a = _rank(_delta(np.log(v.replace(0, np.nan)), 2), xs)
    b = _rank((c - o) / o.replace(0, np.nan), xs)
    return -1 * _correlation(a, b, 6)


def alpha101_003(df, xs: Optional[CrossSection] = None):
    """Alpha#3: (-1 * correlation(rank(open), rank(volume), 10))"""
    return -1 * _correlation(_rank(_open(df), xs), _rank(_volume(df), xs), 10)


def alpha101_004(df, xs: Optional[CrossSection] = None):
    """Alpha#4: (-1 * Ts_Rank(rank(low), 9))"""
    return -1 * _ts_rank(_rank(_low(df), xs), 9)


def alpha101_005(df, xs: Optional[CrossSection] = None):
    """Alpha#5: (rank((open - (sum(vwap, 10) / 10))) * (-1 * abs(rank((close - vwap)))))"""
    vwap = _vwap(df)
    a = _rank(_open(df) - (_ts_sum(vwap, 10) / 10), xs)
    b = -1 * np.abs(_rank(_close(df) - vwap, xs))
    return a * b


def alpha101_006(df, xs: Optional[CrossSection] = None):
    """Alpha#6: (-1 * correlation(open, volume, 10))"""
    return -1 * _correlation(_open(df), _volume(df), 10)


def alpha101_007(df, xs: Optional[CrossSection] = None):
    """Alpha#7: ((adv20 < volume) ? ((-1 * ts_rank(abs(delta(close, 7)), 60)) * sign(delta(close, 7))) : (-1 * 1))"""
    adv20 = _adv(df, 20)
    v = _volume(df)
    dc = _delta(_close(df), 7)
    tv = -1 * _ts_rank(np.abs(dc), 60) * np.sign(dc)
    return pd.Series(np.where(adv20 < v, tv, -1.0), index=df.index)


def alpha101_008(df, xs: Optional[CrossSection] = None):
    """Alpha#8: (-1 * rank(((sum(open, 5) * sum(returns, 5)) - delay((sum(open, 5) * sum(returns, 5)), 10))))"""
    so = _ts_sum(_open(df), 5)
    sr = _ts_sum(_returns(df), 5)
    prod = so * sr
    return -1 * _rank(prod - _delay(prod, 10), xs)


def alpha101_009(df, xs: Optional[CrossSection] = None):
    """Alpha#9: ((0 < ts_min(delta(close, 1), 5)) ? delta(close, 1) : ((ts_max(delta(close, 1), 5) < 0) ? delta(close, 1) : (-1 * delta(close, 1))))"""
    dc = _delta(_close(df), 1)
    mn = _ts_min(dc, 5)
    mx = _ts_max(dc, 5)
    out = np.where(mn > 0, dc, np.where(mx < 0, dc, -1 * dc))
    return pd.Series(out, index=df.index)


def alpha101_010(df, xs: Optional[CrossSection] = None):
    """Alpha#10: rank(((0 < ts_min(delta(close, 1), 4)) ? delta(close, 1) : ((ts_max(delta(close, 1), 4) < 0) ? delta(close, 1) : (-1 * delta(close, 1)))))"""
    dc = _delta(_close(df), 1)
    mn = _ts_min(dc, 4)
    mx = _ts_max(dc, 4)
    inner = pd.Series(np.where(mn > 0, dc, np.where(mx < 0, dc, -1 * dc)), index=df.index)
    return _rank(inner, xs)


def alpha101_011(df, xs: Optional[CrossSection] = None):
    """Alpha#11: ((rank(ts_max((vwap - close), 3)) + rank(ts_min((vwap - close), 3))) * rank(delta(volume, 3)))"""
    vw = _vwap(df) - _close(df)
    return (_rank(_ts_max(vw, 3), xs) + _rank(_ts_min(vw, 3), xs)) * _rank(_delta(_volume(df), 3), xs)


def alpha101_012(df, xs: Optional[CrossSection] = None):
    """Alpha#12: (sign(delta(volume, 1)) * (-1 * delta(close, 1)))"""
    return np.sign(_delta(_volume(df), 1)) * (-1 * _delta(_close(df), 1))


def alpha101_013(df, xs: Optional[CrossSection] = None):
    """Alpha#13: (-1 * rank(covariance(rank(close), rank(volume), 5)))"""
    return -1 * _rank(_covariance(_rank(_close(df), xs), _rank(_volume(df), xs), 5), xs)


def alpha101_014(df, xs: Optional[CrossSection] = None):
    """Alpha#14: ((-1 * rank(delta(returns, 3))) * correlation(open, volume, 10))"""
    return -1 * _rank(_delta(_returns(df), 3), xs) * _correlation(_open(df), _volume(df), 10)


def alpha101_015(df, xs: Optional[CrossSection] = None):
    """Alpha#15: (-1 * sum(rank(correlation(rank(high), rank(volume), 3)), 3))"""
    inner = _rank(_correlation(_rank(_high(df), xs), _rank(_volume(df), xs), 3), xs)
    return -1 * _ts_sum(inner, 3)


def alpha101_016(df, xs: Optional[CrossSection] = None):
    """Alpha#16: (-1 * rank(covariance(rank(high), rank(volume), 5)))"""
    return -1 * _rank(_covariance(_rank(_high(df), xs), _rank(_volume(df), xs), 5), xs)


def alpha101_017(df, xs: Optional[CrossSection] = None):
    """Alpha#17: (((-1 * rank(ts_rank(close, 10))) * rank(delta(delta(close, 1), 1))) * rank(ts_rank((volume / adv20), 5)))"""
    adv20 = _adv(df, 20)
    return (-1 * _rank(_ts_rank(_close(df), 10), xs)
            * _rank(_delta(_delta(_close(df), 1), 1), xs)
            * _rank(_ts_rank(_volume(df) / adv20.replace(0, np.nan), 5), xs))


def alpha101_018(df, xs: Optional[CrossSection] = None):
    """Alpha#18: (-1 * rank(((stddev(abs((close - open)), 5) + (close - open)) + correlation(close, open, 10))))"""
    c = _close(df); o = _open(df)
    inner = _ts_std(np.abs(c - o), 5) + (c - o) + _correlation(c, o, 10)
    return -1 * _rank(inner, xs)


def alpha101_019(df, xs: Optional[CrossSection] = None):
    """Alpha#19: ((-1 * sign(((close - delay(close, 7)) + delta(close, 7)))) * (1 + rank((1 + sum(returns, 250)))))"""
    c = _close(df)
    return (-1 * np.sign((c - _delay(c, 7)) + _delta(c, 7))
            * (1 + _rank(1 + _ts_sum(_returns(df), 250), xs)))


def alpha101_020(df, xs: Optional[CrossSection] = None):
    """Alpha#20: (((-1 * rank((open - delay(high, 1)))) * rank((open - delay(close, 1)))) * rank((open - delay(low, 1))))"""
    o = _open(df)
    return (-1 * _rank(o - _delay(_high(df), 1), xs)
            * _rank(o - _delay(_close(df), 1), xs)
            * _rank(o - _delay(_low(df), 1), xs))


def alpha101_021(df, xs: Optional[CrossSection] = None):
    """Alpha#21: ((((sum(close, 8) / 8) + stddev(close, 8)) < (sum(close, 2) / 2)) ? (-1 * 1) : (((sum(close, 2) / 2) < ((sum(close, 8) / 8) - stddev(close, 8))) ? 1 : (((1 < (volume / adv20)) || ((volume / adv20) == 1)) ? 1 : (-1 * 1))))"""
    c = _close(df)
    s8 = _ts_sum(c, 8) / 8
    s2 = _ts_sum(c, 2) / 2
    sd8 = _ts_std(c, 8)
    vr = _volume(df) / _adv(df, 20).replace(0, np.nan)
    out = np.where(s8 + sd8 < s2, -1.0,
                   np.where(s2 < s8 - sd8, 1.0, np.where(vr >= 1, 1.0, -1.0)))
    return pd.Series(out, index=df.index)


def alpha101_022(df, xs: Optional[CrossSection] = None):
    """Alpha#22: (-1 * (delta(correlation(high, volume, 5), 5) * rank(stddev(close, 20))))"""
    return -1 * (_delta(_correlation(_high(df), _volume(df), 5), 5)
                 * _rank(_ts_std(_close(df), 20), xs))


def alpha101_023(df, xs: Optional[CrossSection] = None):
    """Alpha#23: (((sum(high, 20) / 20) < high) ? (-1 * delta(high, 2)) : 0)"""
    h = _high(df)
    return pd.Series(np.where(_ts_sum(h, 20) / 20 < h, -1 * _delta(h, 2), 0.0), index=df.index)


def alpha101_024(df, xs: Optional[CrossSection] = None):
    """Alpha#24: ((((delta((sum(close, 100) / 100), 100) / delay(close, 100)) < 0.05) || ((delta((sum(close, 100) / 100), 100) / delay(close, 100)) == 0.05)) ? (-1 * (close - ts_min(close, 100))) : (-1 * delta(close, 3)))"""
    c = _close(df)
    chg = _delta(_ts_sum(c, 100) / 100, 100) / _delay(c, 100).replace(0, np.nan)
    return pd.Series(np.where(chg <= 0.05, -1 * (c - _ts_min(c, 100)), -1 * _delta(c, 3)),
                     index=df.index)


def alpha101_025(df, xs: Optional[CrossSection] = None):
    """Alpha#25: rank(((((-1 * returns) * adv20) * vwap) * (high - close)))"""
    return _rank(-1 * _returns(df) * _adv(df, 20) * _vwap(df) * (_high(df) - _close(df)), xs)


def alpha101_026(df, xs: Optional[CrossSection] = None):
    """Alpha#26: (-1 * ts_max(correlation(ts_rank(volume, 5), ts_rank(high, 5), 5), 3))"""
    return -1 * _ts_max(_correlation(_ts_rank(_volume(df), 5), _ts_rank(_high(df), 5), 5), 3)


def alpha101_027(df, xs: Optional[CrossSection] = None):
    """Alpha#27: ((0.5 < rank((sum(correlation(rank(volume), rank(vwap), 6), 2) / 2.0))) ? (-1 * 1) : 1)"""
    inner = _ts_sum(_correlation(_rank(_volume(df), xs), _rank(_vwap(df), xs), 6), 2) / 2.0
    return pd.Series(np.where(_rank(inner, xs) > 0.5, -1.0, 1.0), index=df.index)


def alpha101_028(df, xs: Optional[CrossSection] = None):
    """Alpha#28: scale(((correlation(adv20, low, 5) + ((high + low) / 2)) - close))"""
    inner = _correlation(_adv(df, 20), _low(df), 5) + (_high(df) + _low(df)) / 2 - _close(df)
    return _scale(inner, 1.0, xs)


def alpha101_029(df, xs: Optional[CrossSection] = None):
    """Alpha#29: (min(product(rank(rank(scale(log(sum(ts_min(rank(rank((-1 * rank(delta((close - 1), 5))))), 2), 1))))), 1), 5) + ts_rank(delay((-1 * returns), 6), 5))"""
    x = -1 * _rank(_delta(_close(df) - 1, 5), xs)
    x = _rank(_rank(x, xs), xs)
    x = _ts_min(x, 2)
    x = _scale(np.log(_ts_sum(x, 1).where(lambda s: s > 0, np.nan)), 1.0, xs)
    x = _rank(_rank(x, xs), xs)
    x = _ts_product(x, 1)
    a = _ts_min(x, 5)
    b = _ts_rank(_delay(-1 * _returns(df), 6), 5)
    return a + b


def alpha101_030(df, xs: Optional[CrossSection] = None):
    """Alpha#30: (((1.0 - rank(((sign((close - delay(close, 1))) + sign((delay(close, 1) - delay(close, 2)))) + sign((delay(close, 2) - delay(close, 3)))))) * sum(volume, 5)) / sum(volume, 20))"""
    c = _close(df)
    s = (np.sign(c - _delay(c, 1)) + np.sign(_delay(c, 1) - _delay(c, 2))
         + np.sign(_delay(c, 2) - _delay(c, 3)))
    v = _volume(df)
    return (1.0 - _rank(s, xs)) * _ts_sum(v, 5) / _ts_sum(v, 20).replace(0, np.nan)


def alpha101_031(df, xs: Optional[CrossSection] = None):
    """Alpha#31: ((rank(rank(rank(decay_linear((-1 * rank(rank(delta(close, 10)))), 10)))) + rank((-1 * delta(close, 3)))) + sign(scale(correlation(adv20, low, 12))))"""
    x = _rank(_rank(_delta(_close(df), 10), xs), xs)
    a = _rank(_rank(_rank(_decay_linear(-1 * x, 10), xs), xs), xs)
    b = _rank(-1 * _delta(_close(df), 3), xs)
    c = np.sign(_scale(_correlation(_adv(df, 20), _low(df), 12), 1.0, xs))
    return a + b + c


def alpha101_032(df, xs: Optional[CrossSection] = None):
    """Alpha#32: (scale(((sum(close, 7) / 7) - close)) + (20 * scale(correlation(vwap, delay(close, 5), 230))))"""
    a = _scale(_ts_sum(_close(df), 7) / 7 - _close(df), 1.0, xs)
    b = 20 * _scale(_correlation(_vwap(df), _delay(_close(df), 5), 230), 1.0, xs)
    return a + b


def alpha101_033(df, xs: Optional[CrossSection] = None):
    """Alpha#33: rank((-1 * ((1 - (open / close))^1)))"""
    return _rank(-1 * (1 - _open(df) / _close(df).replace(0, np.nan)), xs)


def alpha101_034(df, xs: Optional[CrossSection] = None):
    """Alpha#34: rank(((1 - rank((stddev(returns, 2) / stddev(returns, 5)))) + (1 - rank(delta(close, 1)))))"""
    r = _returns(df)
    a = 1 - _rank(_ts_std(r, 2) / _ts_std(r, 5).replace(0, np.nan), xs)
    b = 1 - _rank(_delta(_close(df), 1), xs)
    return _rank(a + b, xs)


def alpha101_035(df, xs: Optional[CrossSection] = None):
    """Alpha#35: ((Ts_Rank(volume, 32) * (1 - Ts_Rank(((close + high) - low), 16))) * (1 - Ts_Rank(returns, 32)))"""
    return (_ts_rank(_volume(df), 32)
            * (1 - _ts_rank((_close(df) + _high(df)) - _low(df), 16))
            * (1 - _ts_rank(_returns(df), 32)))


def alpha101_036(df, xs: Optional[CrossSection] = None):
    """Alpha#36: (((((2.21 * rank(correlation((close - open), delay(volume, 1), 15))) + (0.7 * rank((open - close)))) + (0.73 * rank(Ts_Rank(delay((-1 * returns), 6), 5)))) + rank(abs(correlation(vwap, adv20, 6)))) + (0.6 * rank((((sum(close, 200) / 200) - open) * (close - open)))))"""
    c = _close(df); o = _open(df); vw = _vwap(df)
    return (2.21 * _rank(_correlation(c - o, _delay(_volume(df), 1), 15), xs)
            + 0.7 * _rank(o - c, xs)
            + 0.73 * _rank(_ts_rank(_delay(-1 * _returns(df), 6), 5), xs)
            + _rank(np.abs(_correlation(vw, _adv(df, 20), 6)), xs)
            + 0.6 * _rank((_ts_sum(c, 200) / 200 - o) * (c - o), xs))


def alpha101_037(df, xs: Optional[CrossSection] = None):
    """Alpha#37: (rank(correlation(delay((open - close), 1), close, 200)) + rank((open - close)))"""
    o = _open(df); c = _close(df)
    return _rank(_correlation(_delay(o - c, 1), c, 200), xs) + _rank(o - c, xs)


def alpha101_038(df, xs: Optional[CrossSection] = None):
    """Alpha#38: ((-1 * rank(Ts_Rank(close, 10))) * rank((close / open)))"""
    return -1 * _rank(_ts_rank(_close(df), 10), xs) * _rank(_close(df) / _open(df).replace(0, np.nan), xs)


def alpha101_039(df, xs: Optional[CrossSection] = None):
    """Alpha#39: ((-1 * rank((delta(close, 7) * (1 - rank(decay_linear((volume / adv20), 9)))))) * (1 + rank(sum(returns, 250))))"""
    v = _volume(df); adv20 = _adv(df, 20).replace(0, np.nan)
    return (-1 * _rank(_delta(_close(df), 7) * (1 - _rank(_decay_linear(v / adv20, 9), xs)), xs)
            * (1 + _rank(_ts_sum(_returns(df), 250), xs)))


def alpha101_040(df, xs: Optional[CrossSection] = None):
    """Alpha#40: ((-1 * rank(stddev(high, 10))) * correlation(high, volume, 10))"""
    return -1 * _rank(_ts_std(_high(df), 10), xs) * _correlation(_high(df), _volume(df), 10)


def alpha101_041(df, xs: Optional[CrossSection] = None):
    """Alpha#41: (((high * low)^0.5) - vwap)"""
    return np.sqrt(_high(df) * _low(df)) - _vwap(df)


def alpha101_042(df, xs: Optional[CrossSection] = None, lag: int = 0):
    """Alpha#42: (rank((vwap - close)) / rank((vwap + close)))

    ⚠️ 纯日内/T+1 口径处置（派单 §三）：
      原文 `vwap` 指当日成交均价。本库无 vwap 字段，用 `amount/volume` 还原——
      这是**当日收盘后才确定的成交量加权均价**（T 日盘后可得，非盘中信息，无前视）。
      若下游要求"严格只用 T-1 日及更早信息"，传 `lag=1` 即整体延迟一日（登记为「延迟一日实现」）。

    Args:
        lag: 0=当日实现（默认，T 日盘后可得）；1=延迟一日实现（仅用 ≤T-1 信息）
    """
    vw = _vwap(df)
    c = _close(df)
    if lag:
        vw = vw.shift(lag)
        c = c.shift(lag)
    return _rank(vw - c, xs) / _rank(vw + c, xs).replace(0, np.nan)


def alpha101_043(df, xs: Optional[CrossSection] = None):
    """Alpha#43: (ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))"""
    return (_ts_rank(_volume(df) / _adv(df, 20).replace(0, np.nan), 20)
            * _ts_rank(-1 * _delta(_close(df), 7), 8))


def alpha101_044(df, xs: Optional[CrossSection] = None):
    """Alpha#44: (-1 * correlation(high, rank(volume), 5))"""
    return -1 * _correlation(_high(df), _rank(_volume(df), xs), 5)


def alpha101_045(df, xs: Optional[CrossSection] = None):
    """Alpha#45: (-1 * ((rank((sum(delay(close, 5), 20) / 20)) * correlation(close, volume, 2)) * rank(correlation(sum(close, 5), sum(close, 20), 2))))"""
    c = _close(df); v = _volume(df)
    return (-1 * (_rank(_ts_sum(_delay(c, 5), 20) / 20, xs)
                  * _correlation(c, v, 2)
                  * _rank(_correlation(_ts_sum(c, 5), _ts_sum(c, 20), 2), xs)))


def alpha101_046(df, xs: Optional[CrossSection] = None):
    """Alpha#46: ((0.25 < (((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10))) ? (-1 * 1) : (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < 0) ? 1 : ((-1 * 1) * (close - delay(close, 1)))))"""
    c = _close(df)
    x = ((_delay(c, 20) - _delay(c, 10)) / 10) - ((_delay(c, 10) - c) / 10)
    return pd.Series(np.where(x > 0.25, -1.0, np.where(x < 0, 1.0, -1.0 * (c - _delay(c, 1)))),
                     index=df.index)


def alpha101_047(df, xs: Optional[CrossSection] = None):
    """Alpha#47: ((((rank((1 / close)) * volume) / adv20) * ((high * rank((high - close))) / (sum(high, 5) / 5))) - rank((vwap - delay(vwap, 5))))"""
    h = _high(df); c = _close(df); adv20 = _adv(df, 20).replace(0, np.nan)
    return (((_rank(1 / c.replace(0, np.nan), xs) * _volume(df)) / adv20)
            * ((h * _rank(h - c, xs)) / (_ts_sum(h, 5) / 5))
            - _rank(_vwap(df) - _delay(_vwap(df), 5), xs))


def alpha101_048(df, xs: Optional[CrossSection] = None):
    """Alpha#48: (indneutralize(((correlation(delta(close, 1), delta(delay(close, 1), 1), 250) * delta(close, 1)) / close), IndClass.subindustry) / sum(((delta(close, 1) / delay(close, 1))^2), 250))"""
    c = _close(df)
    corr = _correlation(_delta(c, 1), _delta(_delay(c, 1), 1), 250)
    num = _indneutralize((corr * _delta(c, 1)) / c.replace(0, np.nan), xs)
    den = _ts_sum((_delta(c, 1) / _delay(c, 1).replace(0, np.nan)) ** 2, 250).replace(0, np.nan)
    return num / den


def alpha101_049(df, xs: Optional[CrossSection] = None):
    """Alpha#49: (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.1)) ? 1 : ((-1 * 1) * (close - delay(close, 1))))"""
    c = _close(df)
    x = ((_delay(c, 20) - _delay(c, 10)) / 10) - ((_delay(c, 10) - c) / 10)
    return pd.Series(np.where(x < -0.1, 1.0, -1.0 * (c - _delay(c, 1))), index=df.index)


def alpha101_050(df, xs: Optional[CrossSection] = None):
    """Alpha#50: (-1 * ts_max(rank(correlation(rank(volume), rank(vwap), 5)), 5))"""
    return -1 * _ts_max(_rank(_correlation(_rank(_volume(df), xs), _rank(_vwap(df), xs), 5), xs), 5)


def alpha101_051(df, xs: Optional[CrossSection] = None):
    """Alpha#51: (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.05)) ? 1 : ((-1 * 1) * (close - delay(close, 1))))"""
    c = _close(df)
    x = ((_delay(c, 20) - _delay(c, 10)) / 10) - ((_delay(c, 10) - c) / 10)
    return pd.Series(np.where(x < -0.05, 1.0, -1.0 * (c - _delay(c, 1))), index=df.index)


def alpha101_052(df, xs: Optional[CrossSection] = None):
    """Alpha#52: ((((-1 * ts_min(low, 5)) + delay(ts_min(low, 5), 5)) * rank(((sum(returns, 240) - sum(returns, 20)) / 220))) * ts_rank(volume, 5))"""
    l = _low(df); r = _returns(df)
    return ((-1 * _ts_min(l, 5) + _delay(_ts_min(l, 5), 5))
            * _rank((_ts_sum(r, 240) - _ts_sum(r, 20)) / 220, xs)
            * _ts_rank(_volume(df), 5))


def alpha101_053(df, xs: Optional[CrossSection] = None):
    """Alpha#53: (-1 * delta((((close - low) - (high - close)) / (close - low)), 9))"""
    c = _close(df); h = _high(df); l = _low(df)
    return -1 * _delta(((c - l) - (h - c)) / (c - l).replace(0, np.nan), 9)


def alpha101_054(df, xs: Optional[CrossSection] = None, lag: int = 0):
    """Alpha#54: ((-1 * ((low - close) * (open^5))) / ((low - high) * (close^5)))

    ⚠️ 纯日内/T+1 口径处置（派单 §三）：
      原文此式仅用 OHLC（日频可得），但 high/low/close 的**日内次序信息**在日频被压缩
      （例如"最高价先出现还是收盘先出现"不可知），故其经济含义依赖日内路径，
      公式本身仍可在 T 日收盘后算出（无前视）。若下游要求更保守口径，传 `lag=1` 延迟一日。

    Args:
        lag: 0=当日实现（默认，T 日盘后可得）；1=延迟一日实现（仅用 ≤T-1 信息）
    """
    l = _low(df); c = _close(df); o = _open(df); h = _high(df)
    if lag:
        l = l.shift(lag); c = c.shift(lag); o = o.shift(lag); h = h.shift(lag)
    num = -1 * (l - c) * (o ** 5)
    den = (l - h) * (c ** 5)
    return num / den.replace(0, np.nan)


def alpha101_055(df, xs: Optional[CrossSection] = None):
    """Alpha#55: (-1 * correlation(rank(((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)))), rank(volume), 6))"""
    c = _close(df); h = _high(df); l = _low(df)
    rng = (_ts_max(h, 12) - _ts_min(l, 12)).replace(0, np.nan)
    return -1 * _correlation(_rank((c - _ts_min(l, 12)) / rng, xs), _rank(_volume(df), xs), 6)


def alpha101_056(df, xs: Optional[CrossSection] = None):
    """Alpha#56: (0 - (1 * (rank((sum(returns, 10) / sum(sum(returns, 2), 3))) * rank((returns * cap)))))"""
    r = _returns(df)
    rat = _ts_sum(r, 10) / _ts_sum(_ts_sum(r, 2), 3).replace(0, np.nan)
    return -1 * (_rank(rat, xs) * _rank(r * _cap(df), xs))


def alpha101_057(df, xs: Optional[CrossSection] = None):
    """Alpha#57: (0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))"""
    c = _close(df)
    return -1 * ((c - _vwap(df)) / _decay_linear(_rank(_ts_argmax(c, 30), xs), 2).replace(0, np.nan))


def alpha101_058(df, xs: Optional[CrossSection] = None):
    """Alpha#58: (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.sector), volume, 3.92795), 7.89291), 5.50322))"""
    vn = _indneutralize(_vwap(df), xs, _industry(df))
    return -1 * _ts_rank(_decay_linear(_correlation(vn, _volume(df), 4), 8), 6)


def alpha101_059(df, xs: Optional[CrossSection] = None):
    """Alpha#59: (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(((vwap * 0.728317) + (vwap * (1 - 0.728317))), IndClass.subindustry), volume, 4.25197), 16.2289), 8.19694))"""
    vw = _vwap(df)
    vn = _indneutralize(vw * 0.728317 + vw * (1 - 0.728317), xs, _industry(df))
    return -1 * _ts_rank(_decay_linear(_correlation(vn, _volume(df), 4), 16), 8)


def alpha101_060(df, xs: Optional[CrossSection] = None):
    """Alpha#60: (0 - (1 * (2 * scale(rank(((((close - low) - (high - close)) / (high - low)) * volume))))))"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = _rank((((c - l) - (h - c)) / (h - l).replace(0, np.nan)) * _volume(df), xs)
    return -1 * (2 * _scale(inner, 1.0, xs))


def alpha101_061(df, xs: Optional[CrossSection] = None):
    """Alpha#61: (rank((vwap - ts_min(vwap, 16.1219))) < rank(correlation(vwap, adv180, 17.9282)))"""
    vw = _vwap(df)
    a = _rank(vw - _ts_min(vw, 16), xs)
    b = _rank(_correlation(vw, _adv(df, 180), 18), xs)
    return (a < b).astype(float)


def alpha101_062(df, xs: Optional[CrossSection] = None):
    """Alpha#62: ((rank(correlation(vwap, sum(adv20, 22.4101), 9.91009)) < rank(((rank(open) + rank(open)) < (rank(((high + low) / 2)) + rank(high))))) * -1)"""
    vw = _vwap(df); o = _open(df); h = _high(df); l = _low(df)
    a = _rank(_correlation(vw, _ts_sum(_adv(df, 20), 22), 10), xs)
    ro = _rank(o, xs)
    b = _rank(((ro + ro) < (_rank((h + l) / 2, xs) + _rank(h, xs))).astype(float), xs)
    return (a < b).astype(float) * -1


def alpha101_063(df, xs: Optional[CrossSection] = None):
    """Alpha#63: ((rank(decay_linear(delta(IndNeutralize(close, IndClass.industry), 2.25164), 8.22237)) - rank(decay_linear(correlation(((vwap * 0.318108) + (open * (1 - 0.318108))), sum(adv180, 37.2467), 13.557), 12.2883))) * -1)"""
    cn = _indneutralize(_close(df), xs, _industry(df))
    vw = _vwap(df) * 0.318108 + _open(df) * (1 - 0.318108)
    a = _rank(_decay_linear(_delta(cn, 2), 8), xs)
    b = _rank(_decay_linear(_correlation(vw, _ts_sum(_adv(df, 180), 37), 14), 12), xs)
    return (a - b) * -1


def alpha101_064(df, xs: Optional[CrossSection] = None):
    """Alpha#64: ((rank(correlation(sum(((open * 0.178404) + (low * (1 - 0.178404))), 12.7054), sum(adv120, 12.7054), 16.6208)) < rank(delta(((((high + low) / 2) * 0.178404) + (vwap * (1 - 0.178404))), 3.69741))) * -1)"""
    o = _open(df); l = _low(df); h = _high(df); vw = _vwap(df)
    x = _ts_sum(o * 0.178404 + l * (1 - 0.178404), 13)
    a = _rank(_correlation(x, _ts_sum(_adv(df, 120), 13), 17), xs)
    y = ((h + l) / 2) * 0.178404 + vw * (1 - 0.178404)
    b = _rank(_delta(y, 4), xs)
    return (a < b).astype(float) * -1


def alpha101_065(df, xs: Optional[CrossSection] = None):
    """Alpha#65: ((rank(correlation(((open * 0.00817205) + (vwap * (1 - 0.00817205))), sum(adv60, 8.6911), 6.40374)) < rank((open - ts_min(open, 13.635)))) * -1)"""
    o = _open(df); vw = _vwap(df)
    x = o * 0.00817205 + vw * (1 - 0.00817205)
    a = _rank(_correlation(x, _ts_sum(_adv(df, 60), 9), 6), xs)
    b = _rank(o - _ts_min(o, 14), xs)
    return (a < b).astype(float) * -1


def alpha101_066(df, xs: Optional[CrossSection] = None):
    """Alpha#66: ((rank(decay_linear(delta(vwap, 3.51013), 7.23052)) + Ts_Rank(decay_linear(((((low * 0.96633) + (low * (1 - 0.96633))) - vwap) / (open - ((high + low) / 2))), 11.4157), 6.72611)) * -1)"""
    vw = _vwap(df); l = _low(df); o = _open(df); h = _high(df)
    a = _rank(_decay_linear(_delta(vw, 4), 7), xs)
    num = (l * 0.96633 + l * (1 - 0.96633)) - vw
    den = (o - (h + l) / 2).replace(0, np.nan)
    b = _ts_rank(_decay_linear(num / den, 11), 7)
    return (a + b) * -1


def alpha101_067(df, xs: Optional[CrossSection] = None):
    """Alpha#67: ((rank((high - ts_min(high, 2.14593)))^rank(correlation(IndNeutralize(vwap, IndClass.sector), IndNeutralize(adv20, IndClass.subindustry), 6.02936))) * -1)"""
    h = _high(df); ind = _industry(df)
    a = _rank(h - _ts_min(h, 2), xs)
    b = _rank(_correlation(_indneutralize(_vwap(df), xs, ind),
                           _indneutralize(_adv(df, 20), xs, ind), 6), xs)
    return (a ** b) * -1


def alpha101_068(df, xs: Optional[CrossSection] = None):
    """Alpha#68: ((Ts_Rank(correlation(rank(high), rank(adv15), 8.91644), 13.9333) < rank(delta(((close * 0.518371) + (low * (1 - 0.518371))), 1.06157))) * -1)"""
    h = _high(df); c = _close(df); l = _low(df)
    a = _ts_rank(_correlation(_rank(h, xs), _rank(_adv(df, 15), xs), 9), 14)
    b = _rank(_delta(c * 0.518371 + l * (1 - 0.518371), 1), xs)
    return (a < b).astype(float) * -1


def alpha101_069(df, xs: Optional[CrossSection] = None):
    """Alpha#69: ((rank(ts_max(delta(IndNeutralize(vwap, IndClass.industry), 2.72412), 4.79344))^Ts_Rank(correlation(((close * 0.490655) + (vwap * (1 - 0.490655))), adv20, 4.92416), 9.0615)) * -1)"""
    ind = _industry(df); vw = _vwap(df)
    a = _rank(_ts_max(_delta(_indneutralize(vw, xs, ind), 3), 5), xs)
    b = _ts_rank(_correlation(_close(df) * 0.490655 + vw * (1 - 0.490655), _adv(df, 20), 5), 9)
    return (a ** b) * -1


def alpha101_070(df, xs: Optional[CrossSection] = None):
    """Alpha#70: ((rank(delta(vwap, 1.29456))^Ts_Rank(correlation(IndNeutralize(close, IndClass.industry), adv50, 17.8256), 17.9171)) * -1)"""
    a = _rank(_delta(_vwap(df), 1), xs)
    b = _ts_rank(_correlation(_indneutralize(_close(df), xs, _industry(df)), _adv(df, 50), 18), 18)
    return (a ** b) * -1


def alpha101_071(df, xs: Optional[CrossSection] = None):
    """Alpha#71: max(Ts_Rank(decay_linear(correlation(Ts_Rank(close, 3.43976), Ts_Rank(adv180, 12.0647), 18.0175), 4.20501), 15.6948), Ts_Rank(decay_linear((rank(((low + open) - (vwap + vwap)))^2), 16.4662), 4.4388))"""
    c = _close(df); l = _low(df); o = _open(df); vw = _vwap(df)
    a = _ts_rank(_decay_linear(_correlation(_ts_rank(c, 3), _ts_rank(_adv(df, 180), 12), 18), 4), 16)
    b = _ts_rank(_decay_linear((_rank((l + o) - (vw + vw), xs)) ** 2, 16), 4)
    return np.maximum(a, b)


def alpha101_072(df, xs: Optional[CrossSection] = None):
    """Alpha#72: (rank(decay_linear(correlation(((high + low) / 2), adv40, 8.93345), 10.1519)) / rank(decay_linear(correlation(Ts_Rank(vwap, 3.72469), Ts_Rank(volume, 18.5188), 6.86671), 2.95011)))"""
    h = _high(df); l = _low(df); vw = _vwap(df); v = _volume(df)
    a = _rank(_decay_linear(_correlation((h + l) / 2, _adv(df, 40), 9), 10), xs)
    b = _rank(_decay_linear(_correlation(_ts_rank(vw, 4), _ts_rank(v, 19), 7), 3), xs)
    return a / b.replace(0, np.nan)


def alpha101_073(df, xs: Optional[CrossSection] = None):
    """Alpha#73: (max(rank(decay_linear(delta(vwap, 4.72775), 2.91864)), Ts_Rank(decay_linear(((delta(((open * 0.147155) + (low * (1 - 0.147155))), 2.03608) / ((open * 0.147155) + (low * (1 - 0.147155)))) * -1), 3.33829), 16.7411)) * -1)"""
    vw = _vwap(df); o = _open(df); l = _low(df)
    a = _rank(_decay_linear(_delta(vw, 5), 3), xs)
    base = o * 0.147155 + l * (1 - 0.147155)
    b = _ts_rank(_decay_linear((_delta(base, 2) / base.replace(0, np.nan)) * -1, 3), 17)
    return np.maximum(a, b) * -1


def alpha101_074(df, xs: Optional[CrossSection] = None):
    """Alpha#74: ((rank(correlation(close, sum(adv30, 37.4843), 15.1365)) < rank(correlation(rank(((high * 0.0261661) + (vwap * (1 - 0.0261661)))), rank(volume), 11.4791))) * -1)"""
    h = _high(df); vw = _vwap(df); v = _volume(df)
    a = _rank(_correlation(_close(df), _ts_sum(_adv(df, 30), 37), 15), xs)
    b = _rank(_correlation(_rank(h * 0.0261661 + vw * (1 - 0.0261661), xs), _rank(v, xs), 11), xs)
    return (a < b).astype(float) * -1


def alpha101_075(df, xs: Optional[CrossSection] = None):
    """Alpha#75: (rank(correlation(vwap, volume, 4.24304)) < rank(correlation(rank(low), rank(adv50), 12.4413)))"""
    a = _rank(_correlation(_vwap(df), _volume(df), 4), xs)
    b = _rank(_correlation(_rank(_low(df), xs), _rank(_adv(df, 50), xs), 12), xs)
    return (a < b).astype(float)


def alpha101_076(df, xs: Optional[CrossSection] = None):
    """Alpha#76: (max(rank(decay_linear(delta(vwap, 1.24383), 11.8259)), Ts_Rank(decay_linear(Ts_Rank(correlation(IndNeutralize(low, IndClass.sector), adv81, 8.14941), 19.569), 17.1543), 19.383)) * -1)"""
    a = _rank(_decay_linear(_delta(_vwap(df), 1), 12), xs)
    ln = _indneutralize(_low(df), xs, _industry(df))
    b = _ts_rank(_decay_linear(_ts_rank(_correlation(ln, _adv(df, 81), 8), 20), 17), 19)
    return np.maximum(a, b) * -1


def alpha101_077(df, xs: Optional[CrossSection] = None):
    """Alpha#77: min(rank(decay_linear(((((high + low) / 2) + high) - (vwap + high)), 20.0451)), rank(decay_linear(correlation(((high + low) / 2), adv40, 3.1614), 5.64125)))"""
    h = _high(df); l = _low(df); vw = _vwap(df)
    a = _rank(_decay_linear(((h + l) / 2 + h) - (vw + h), 20), xs)
    b = _rank(_decay_linear(_correlation((h + l) / 2, _adv(df, 40), 3), 6), xs)
    return np.minimum(a, b)


def alpha101_078(df, xs: Optional[CrossSection] = None):
    """Alpha#78: (rank(correlation(sum(((low * 0.352233) + (vwap * (1 - 0.352233))), 19.7428), sum(adv40, 19.7428), 6.83313))^rank(correlation(rank(vwap), rank(volume), 5.77492)))"""
    l = _low(df); vw = _vwap(df); v = _volume(df)
    x = _ts_sum(l * 0.352233 + vw * (1 - 0.352233), 20)
    a = _rank(_correlation(x, _ts_sum(_adv(df, 40), 20), 7), xs)
    b = _rank(_correlation(_rank(vw, xs), _rank(v, xs), 6), xs)
    return a ** b


def alpha101_079(df, xs: Optional[CrossSection] = None):
    """Alpha#79: (rank(delta(IndNeutralize(((close * 0.60733) + (open * (1 - 0.60733))), IndClass.sector), 1.23438)) < rank(correlation(Ts_Rank(vwap, 3.60973), Ts_Rank(adv150, 9.18637), 14.6644)))"""
    ind = _industry(df)
    x = _indneutralize(_close(df) * 0.60733 + _open(df) * (1 - 0.60733), xs, ind)
    a = _rank(_delta(x, 1), xs)
    b = _rank(_correlation(_ts_rank(_vwap(df), 4), _ts_rank(_adv(df, 150), 9), 15), xs)
    return (a < b).astype(float)


def alpha101_080(df, xs: Optional[CrossSection] = None):
    """Alpha#80: ((rank(Sign(delta(IndNeutralize(((open * 0.868128) + (high * (1 - 0.868128))), IndClass.industry), 4.04545)))^Ts_Rank(correlation(high, adv10, 5.11456), 5.53756)) * -1)"""
    x = _indneutralize(_open(df) * 0.868128 + _high(df) * (1 - 0.868128), xs, _industry(df))
    a = _rank(np.sign(_delta(x, 4)), xs)
    b = _ts_rank(_correlation(_high(df), _adv(df, 10), 5), 6)
    return (a ** b) * -1


def alpha101_081(df, xs: Optional[CrossSection] = None):
    """Alpha#81: ((rank(log(product(rank((rank(correlation(vwap, sum(adv10, 49.6054), 8.47743))^4)), 14.9655))) < rank(correlation(rank(vwap), rank(volume), 5.07914))) * -1)"""
    vw = _vwap(df); v = _volume(df)
    corr = _correlation(vw, _ts_sum(_adv(df, 10), 50), 8)
    inner = _ts_product(_rank(_rank(corr, xs) ** 4, xs), 15)
    a = _rank(np.log(inner.where(inner > 0, np.nan)), xs)
    b = _rank(_correlation(_rank(vw, xs), _rank(v, xs), 5), xs)
    return (a < b).astype(float) * -1


def alpha101_082(df, xs: Optional[CrossSection] = None):
    """Alpha#82: (min(rank(decay_linear(delta(open, 1.46063), 14.8717)), Ts_Rank(decay_linear(correlation(IndNeutralize(volume, IndClass.sector), ((open * 0.634196) + (open * (1 - 0.634196))), 17.4842), 6.92131), 13.4283)) * -1)"""
    o = _open(df)
    a = _rank(_decay_linear(_delta(o, 1), 15), xs)
    vn = _indneutralize(_volume(df), xs, _industry(df))
    b = _ts_rank(_decay_linear(_correlation(vn, o * 0.634196 + o * (1 - 0.634196), 17), 7), 13)
    return np.minimum(a, b) * -1


def alpha101_083(df, xs: Optional[CrossSection] = None):
    """Alpha#83: ((rank(delay(((high - low) / (sum(close, 5) / 5)), 2)) * rank(rank(volume))) / (((high - low) / (sum(close, 5) / 5)) / (vwap - close)))"""
    h = _high(df); l = _low(df); c = _close(df); v = _volume(df)
    base = (h - l) / (_ts_sum(c, 5) / 5).replace(0, np.nan)
    a = _rank(_delay(base, 2), xs) * _rank(_rank(v, xs), xs)
    den = (base / (_vwap(df) - c).replace(0, np.nan)).replace(0, np.nan)
    return a / den


def alpha101_084(df, xs: Optional[CrossSection] = None):
    """Alpha#84: SignedPower(Ts_Rank((vwap - ts_max(vwap, 15.3217)), 20.7127), delta(close, 4.96796))"""
    vw = _vwap(df)
    base = _ts_rank(vw - _ts_max(vw, 15), 21)
    expo = _delta(_close(df), 5)
    return _signedpower(base, expo)


def alpha101_085(df, xs: Optional[CrossSection] = None):
    """Alpha#85: (rank(correlation(((high * 0.876703) + (close * (1 - 0.876703))), adv30, 9.61331))^rank(correlation(Ts_Rank(((high + low) / 2), 3.70596), Ts_Rank(volume, 10.1595), 7.11408)))"""
    h = _high(df); c = _close(df); l = _low(df); v = _volume(df)
    a = _rank(_correlation(h * 0.876703 + c * (1 - 0.876703), _adv(df, 30), 10), xs)
    b = _rank(_correlation(_ts_rank((h + l) / 2, 4), _ts_rank(v, 10), 7), xs)
    return a ** b


def alpha101_086(df, xs: Optional[CrossSection] = None):
    """Alpha#86: ((Ts_Rank(correlation(close, sum(adv20, 14.7444), 6.00049), 20.4195) < rank(((open + close) - (vwap + open)))) * -1)"""
    o = _open(df); c = _close(df)
    a = _ts_rank(_correlation(c, _ts_sum(_adv(df, 20), 15), 6), 20)
    b = _rank((o + c) - (_vwap(df) + o), xs)
    return (a < b).astype(float) * -1


def alpha101_087(df, xs: Optional[CrossSection] = None):
    """Alpha#87: (max(rank(decay_linear(delta(((close * 0.369701) + (vwap * (1 - 0.369701))), 1.91233), 2.65461)), Ts_Rank(decay_linear(abs(correlation(IndNeutralize(adv81, IndClass.industry), close, 13.4132)), 4.89768), 14.4535)) * -1)"""
    x = _close(df) * 0.369701 + _vwap(df) * (1 - 0.369701)
    a = _rank(_decay_linear(_delta(x, 2), 3), xs)
    an = _indneutralize(_adv(df, 81), xs, _industry(df))
    b = _ts_rank(_decay_linear(np.abs(_correlation(an, _close(df), 13)), 5), 14)
    return np.maximum(a, b) * -1


def alpha101_088(df, xs: Optional[CrossSection] = None):
    """Alpha#88: min(rank(decay_linear(((rank(open) + rank(low)) - (rank(high) + rank(close))), 8.06882)), Ts_Rank(decay_linear(correlation(Ts_Rank(close, 8.44728), Ts_Rank(adv60, 20.6966), 8.01266), 6.65053), 2.61957))"""
    o = _open(df); l = _low(df); h = _high(df); c = _close(df)
    a = _rank(_decay_linear((_rank(o, xs) + _rank(l, xs)) - (_rank(h, xs) + _rank(c, xs)), 8), xs)
    b = _ts_rank(_decay_linear(_correlation(_ts_rank(c, 8), _ts_rank(_adv(df, 60), 21), 8), 7), 3)
    return np.minimum(a, b)


def alpha101_089(df, xs: Optional[CrossSection] = None):
    """Alpha#89: (Ts_Rank(decay_linear(correlation(((low * 0.967285) + (low * (1 - 0.967285))), adv10, 6.94279), 5.51607), 3.79744) - Ts_Rank(decay_linear(delta(IndNeutralize(vwap, IndClass.industry), 3.48158), 10.1466), 15.3012))"""
    l = _low(df)
    a = _ts_rank(_decay_linear(_correlation(l * 0.967285 + l * (1 - 0.967285), _adv(df, 10), 7), 6), 4)
    vn = _indneutralize(_vwap(df), xs, _industry(df))
    b = _ts_rank(_decay_linear(_delta(vn, 3), 10), 15)
    return a - b


def alpha101_090(df, xs: Optional[CrossSection] = None):
    """Alpha#90: ((rank((close - ts_max(close, 4.66719)))^Ts_Rank(correlation(IndNeutralize(adv40, IndClass.subindustry), low, 5.38375), 3.21856)) * -1)"""
    c = _close(df)
    a = _rank(c - _ts_max(c, 5), xs)
    an = _indneutralize(_adv(df, 40), xs, _industry(df))
    b = _ts_rank(_correlation(an, _low(df), 5), 3)
    return (a ** b) * -1


def alpha101_091(df, xs: Optional[CrossSection] = None):
    """Alpha#91: ((Ts_Rank(decay_linear(decay_linear(correlation(IndNeutralize(close, IndClass.industry), volume, 9.74928), 16.398), 3.83219), 4.8667) - rank(decay_linear(correlation(vwap, adv30, 4.01303), 2.6809))) * -1)"""
    cn = _indneutralize(_close(df), xs, _industry(df))
    a = _ts_rank(_decay_linear(_decay_linear(_correlation(cn, _volume(df), 10), 16), 4), 5)
    b = _rank(_decay_linear(_correlation(_vwap(df), _adv(df, 30), 4), 3), xs)
    return (a - b) * -1


def alpha101_092(df, xs: Optional[CrossSection] = None):
    """Alpha#92: min(Ts_Rank(decay_linear(((((high + low) / 2) + close) < (low + open)), 14.7221), 18.8683), Ts_Rank(decay_linear(correlation(rank(low), rank(adv30), 7.58555), 6.94024), 6.80584))"""
    h = _high(df); l = _low(df); c = _close(df); o = _open(df)
    cond = (((h + l) / 2 + c) < (l + o)).astype(float)
    a = _ts_rank(_decay_linear(cond, 15), 19)
    b = _ts_rank(_decay_linear(_correlation(_rank(l, xs), _rank(_adv(df, 30), xs), 8), 7), 7)
    return np.minimum(a, b)


def alpha101_093(df, xs: Optional[CrossSection] = None):
    """Alpha#93: (Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.industry), adv81, 17.4193), 19.848), 7.54455) / rank(decay_linear(delta(((close * 0.524434) + (vwap * (1 - 0.524434))), 2.77377), 16.2664)))"""
    vn = _indneutralize(_vwap(df), xs, _industry(df))
    a = _ts_rank(_decay_linear(_correlation(vn, _adv(df, 81), 17), 20), 8)
    x = _close(df) * 0.524434 + _vwap(df) * (1 - 0.524434)
    b = _rank(_decay_linear(_delta(x, 3), 16), xs)
    return a / b.replace(0, np.nan)


def alpha101_094(df, xs: Optional[CrossSection] = None):
    """Alpha#94: ((rank((vwap - ts_min(vwap, 11.5783)))^Ts_Rank(correlation(Ts_Rank(vwap, 19.6462), Ts_Rank(adv60, 4.02992), 18.0926), 2.70756)) * -1)"""
    vw = _vwap(df)
    a = _rank(vw - _ts_min(vw, 12), xs)
    b = _ts_rank(_correlation(_ts_rank(vw, 20), _ts_rank(_adv(df, 60), 4), 18), 3)
    return (a ** b) * -1


def alpha101_095(df, xs: Optional[CrossSection] = None):
    """Alpha#95: (rank((open - ts_min(open, 12.4105))) < Ts_Rank((rank(correlation(sum(((high + low) / 2), 19.1351), sum(adv40, 19.1351), 12.8742))^5), 11.7584))"""
    o = _open(df); h = _high(df); l = _low(df)
    a = _rank(o - _ts_min(o, 12), xs)
    inner = _rank(_correlation(_ts_sum((h + l) / 2, 19), _ts_sum(_adv(df, 40), 19), 13), xs) ** 5
    b = _ts_rank(inner, 12)
    return (a < b).astype(float)


def alpha101_096(df, xs: Optional[CrossSection] = None):
    """Alpha#96: (max(Ts_Rank(decay_linear(correlation(rank(vwap), rank(volume), 3.83878), 4.16783), 8.38151), Ts_Rank(decay_linear(Ts_ArgMax(correlation(Ts_Rank(close, 7.45404), Ts_Rank(adv60, 4.13242), 3.65459), 12.6556), 14.0365), 13.4143)) * -1)"""
    vw = _vwap(df); v = _volume(df); c = _close(df)
    a = _ts_rank(_decay_linear(_correlation(_rank(vw, xs), _rank(v, xs), 4), 4), 8)
    inner = _ts_argmax(_correlation(_ts_rank(c, 7), _ts_rank(_adv(df, 60), 4), 4), 13)
    b = _ts_rank(_decay_linear(inner, 14), 13)
    return np.maximum(a, b) * -1


def alpha101_097(df, xs: Optional[CrossSection] = None):
    """Alpha#97: ((rank(decay_linear(delta(IndNeutralize(((low * 0.721001) + (vwap * (1 - 0.721001))), IndClass.industry), 3.3705), 20.4523)) - Ts_Rank(decay_linear(Ts_Rank(correlation(Ts_Rank(low, 7.87871), Ts_Rank(adv60, 17.255), 4.97547), 18.5925), 15.7152), 6.71659)) * -1)"""
    x = _indneutralize(_low(df) * 0.721001 + _vwap(df) * (1 - 0.721001), xs, _industry(df))
    a = _rank(_decay_linear(_delta(x, 3), 20), xs)
    b = _ts_rank(_decay_linear(
        _ts_rank(_correlation(_ts_rank(_low(df), 8), _ts_rank(_adv(df, 60), 17), 5), 19), 16), 7)
    return (a - b) * -1


def alpha101_098(df, xs: Optional[CrossSection] = None):
    """Alpha#98: (rank(decay_linear(correlation(vwap, sum(adv5, 26.4719), 4.58418), 7.18088)) - rank(decay_linear(Ts_Rank(Ts_ArgMin(correlation(rank(open), rank(adv15), 20.8187), 8.62571), 6.95668), 8.07206)))"""
    a = _rank(_decay_linear(_correlation(_vwap(df), _ts_sum(_adv(df, 5), 26), 5), 7), xs)
    inner = _ts_argmin(_correlation(_rank(_open(df), xs), _rank(_adv(df, 15), xs), 21), 9)
    b = _rank(_decay_linear(_ts_rank(inner, 7), 8), xs)
    return a - b


def alpha101_099(df, xs: Optional[CrossSection] = None):
    """Alpha#99: ((rank(correlation(sum(((high + low) / 2), 19.8975), sum(adv60, 19.8975), 8.8136)) < rank(correlation(low, volume, 6.28259))) * -1)"""
    h = _high(df); l = _low(df)
    a = _rank(_correlation(_ts_sum((h + l) / 2, 20), _ts_sum(_adv(df, 60), 20), 9), xs)
    b = _rank(_correlation(l, _volume(df), 6), xs)
    return (a < b).astype(float) * -1


def alpha101_100(df, xs: Optional[CrossSection] = None):
    """Alpha#100: (0 - (1 * (((1.5 * scale(indneutralize(indneutralize(rank(((((close - low) - (high - close)) / (high - low)) * volume)), IndClass.subindustry), IndClass.subindustry))) - scale(indneutralize((correlation(close, rank(adv20), 5) - rank(ts_argmin(close, 30))), IndClass.subindustry))) * (volume / adv20))))"""
    c = _close(df); h = _high(df); l = _low(df); v = _volume(df); ind = _industry(df)
    r1 = _rank((((c - l) - (h - c)) / (h - l).replace(0, np.nan)) * v, xs)
    a = 1.5 * _scale(_indneutralize(_indneutralize(r1, xs, ind), xs, ind), 1.0, xs)
    x2 = _correlation(c, _rank(_adv(df, 20), xs), 5) - _rank(_ts_argmin(c, 30), xs)
    b = _scale(_indneutralize(x2, xs, ind), 1.0, xs)
    return -1 * ((a - b) * (v / _adv(df, 20).replace(0, np.nan)))


def alpha101_101(df, xs: Optional[CrossSection] = None):
    """Alpha#101: ((close - open) / ((high - low) + 0.001))"""
    return (_close(df) - _open(df)) / ((_high(df) - _low(df)) + 0.001)


def _industry(df):
    """行业列（IndClass）：df 需含 'industry' 列；缺失返回 None（截面算子退化为全局）。"""
    if "industry" in df.columns:
        return df["industry"].to_numpy()
    return None


# ===========================================================================
# 退化标注包装（结果回填 attrs，防算术运算丢失）
# ===========================================================================
def _wrap(fn):
    """包装因子函数：调用期捕获退化算子，把结果写入返回 Series 的 attrs。

    pandas 的 `-1 * series` 等运算会丢弃 `.attrs`，故必须在因子函数**返回后**
    于最终结果上回填，才能保证 `s.attrs["degraded_xs"]` 可靠可见。
    """
    import functools

    @functools.wraps(fn)
    def wrapper(df, xs=None, **kwargs):
        _DEGRADE_BUF.clear()
        try:
            out = fn(df, xs=xs, **kwargs)
        finally:
            ops = list(_DEGRADE_BUF)
            _DEGRADE_BUF.clear()
        if isinstance(out, pd.Series) and ops:
            out = out.copy()
            out.attrs["degraded_xs"] = ",".join(sorted(ops))
        return out

    return wrapper


# ===========================================================================
# 注册表
# ===========================================================================
FACTOR_FUNCS: Dict[str, callable] = {}
for _i in range(1, ALPHA101_COUNT + 1):
    _name = f"alpha101_{_i:03d}"
    _wrapped = _wrap(globals()[_name])
    globals()[_name] = _wrapped          # 让 `A.alpha101_004(df)` 直接带标注
    FACTOR_FUNCS[_name] = _wrapped
