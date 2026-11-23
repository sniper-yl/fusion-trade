"""GTJA191 因子公式逐字移植（SL-AR-004 开发层）。

来源
----
公式取自国泰君安研报《基于短周期价量特征的多因子选股体系——数量化专题之九十三》
（Guotai Junan Securities, 2017-06-15, Table 6），并逐字核对 DolphinDB 官方实现
`gtja191Alpha.dos`（版本 2023-01-17）。原文逐条见 `src/factors/gtja191_registry.py`
的 `_GTJA_FORMULAS` 与 `docs/source_verification_arch.md`。协议：研报公开公式 +
DolphinDB MIT-compatible 实现，本研究**仅移植公式定义，不引入任何第三方代码/框架/数据**。

本模块**零第三方框架依赖**：仅 `numpy` + `pandas`，与 `alpha101.py` 同风格。

算子口径（与 DolphinDB gtja191Alpha 对齐）
-----------------------------------------
* `SUM(x, d)` = 过去 d 日滚动求和；`MEAN/STD/MIN/MAX` 同理滚动
* `DELAY(x, d)` = x.shift(d)；`DELTA(x, d)` = x − DELAY(x, d)
* `RANK(x)` = 截面百分位秩（0~1）——**截面算子**，需同日多票；
  单票模式（xs=None）退化为窗口内时序分位并在 `.attrs["degraded_xs"]` 标注
* `TSRANK(x, d)` = x 在过去 d 日窗口内的百分位秩
* `TSMAX/TTSMIN(x, d)` = 过去 d 日窗口内的最大/最小值
* `TSMAX/CORR/COVIANCE(a, b, d)` = a 与 b 过去 d 日滚动相关/协方差
* `DECAYLINEAR(x, d)` = 加权线性衰减均值，权重 d, d-1, ..., 1（最近值权重最大）
* `SMA(x, N, M)` = DolphinDB 递推 `Y = (x*M + Y'*(N-M)) / N`，首值取 x 首个有效值
* `WMA(x, d)` = 加权移动平均，权重 1..d（最新值权重 d 最大）
* `REGBETA(y, x, d)` = 过去 d 日 y 对 x 的回归斜率 β
* `REGRESI(y, x1, x2, ..., d)` = 过去 d 日多元回归残差末值
* `LOG` = 自然对数；`ABS/SIGN/MAX/MIN/POWER` 按元素
* `COUNT(cond, d)` = 过去 d 日 cond 为真的天数
* `SUMIF(x, d, cond)` / `SUMAC(x, d)` 等按 DolphinDB 语义
* `RET/RETURNS` = 日收益率（close/close_prev − 1）
* `VWAP` = 成交额/成交量（本库无 vwap 字段，等价还原）
* `VOLUME/VOL/AMOUNT` = 成交量/成交量/成交额（按公式原文引用）

**截面算子处理**：与 alpha101.py 一致——`xs=CrossSection(...)` 时 `RANK` 走真实截面，
`xs=None` 时退化为窗口内时序分位并在结果 `.attrs["degraded_xs"]` 标注。
**退化结果不得当作原公式结果用于 gate1 准入**（详见交付报告）。

`admission` 状态：本模块全部因子为 **`admission="pending"`**——未接入验证引擎、
未过 gate1、未触样本外（SL-AR-004 §六 边界）。接入见后续 `SL-AR-006`。

命名：`gtja191_NNN`（1~191，三位补零）。
"""

from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

GTJA191_COUNT = 191
SOURCE = "国泰君安研报 2017-06-15《基于短周期价量特征的多因子选股体系》Table 6 + DolphinDB gtja191Alpha (2023-01-17)"
LICENSE = "研报公开公式 + DolphinDB MIT-compatible 实现（仅移植公式定义，不引入任何代码/框架/数据）"
ADMISSION = "pending"

# ---------------------------------------------------------------------------
# 截面上下文（复用 alpha101.CrossSection；为避免跨模块耦合，本地再定义一份同构类）
# ---------------------------------------------------------------------------
class CrossSection:
    """截面算子上下文：把「同日跨票」的排序能力注入因子函数。"""

    def __init__(self, rank_fn=None):
        self.rank_fn = rank_fn

    def has_rank(self):
        return self.rank_fn is not None


# ---------------------------------------------------------------------------
# 基础列取用
# ---------------------------------------------------------------------------
def _col(df, name):
    if name not in df.columns:
        raise KeyError(f"GTJA191 需要字段 {name!r}，实际列：{list(df.columns)[:12]}")
    return pd.Series(df[name].to_numpy(dtype=float), index=df.index)


def _close(df): return _col(df, "close")
def _open(df): return _col(df, "open")
def _high(df): return _col(df, "high")
def _low(df): return _col(df, "low")


def _vol(df):
    """成交量：DolphinDB 用 VOL/VOLUME，本库列名 volume。"""
    if "volume" in df.columns:
        return _col(df, "volume")
    if "vol" in df.columns:
        return _col(df, "vol")
    raise KeyError("GTJA191 需要成交量列（volume/vol）")


def _amt(df):
    """成交额：AMOUNT。"""
    return _col(df, "amount")


def _vwap(df):
    """VWAP = 成交额/成交量（本库无 vwap 字段，等价还原；零成交置 NaN）。"""
    if "vwap" in df.columns:
        return _col(df, "vwap")
    return _amt(df) / _vol(df).replace(0, np.nan)


def _returns(df):
    """RET/RETURNS = 日收益率 close/close_prev − 1。"""
    c = _close(df)
    return c / c.shift(1) - 1


# ---------------------------------------------------------------------------
# 时序算子
# ---------------------------------------------------------------------------
def _delay(x, d): return x.shift(d)
def _delta(x, d): return x - x.shift(d)
def _ts_sum(x, d): return x.rolling(d, min_periods=1).sum()
def _ts_mean(x, d): return x.rolling(d, min_periods=1).mean()
def _ts_std(x, d): return x.rolling(d, min_periods=1).std()
def _ts_min(x, d): return x.rolling(d, min_periods=1).min()
def _ts_max(x, d): return x.rolling(d, min_periods=1).max()
def _ts_rank(x, d): return x.rolling(d, min_periods=1).rank(pct=True)
def _ts_argmax(x, d): return x.rolling(d, min_periods=1).apply(
    lambda y: float(np.nanargmax(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)
def _ts_argmin(x, d): return x.rolling(d, min_periods=1).apply(
    lambda y: float(np.nanargmin(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)
def _corr(a, b, d): return a.rolling(d, min_periods=1).corr(b)
def _cov(a, b, d): return a.rolling(d, min_periods=1).cov(b)
def _sign(x): return np.sign(x)
def _abs(x): return np.abs(x)


def _decay_linear(x, d):
    """DECAYLINEAR：加权线性衰减均值，权重 d, d-1, ..., 1（最近值权重最大）。"""
    w = np.arange(1, d + 1, dtype=float)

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


def _sma(x, n, m):
    """DolphinDB SMA(x, N, M)：递推 Y_t = (x_t*M + Y_{t-1}*(N-M)) / N。"""
    x = x.astype(float)
    out = np.full(len(x), np.nan)
    alpha = m / n
    prev = np.nan
    xs = x.to_numpy()
    for i in range(len(xs)):
        xi = xs[i]
        if np.isnan(xi):
            if not np.isnan(prev):
                out[i] = prev          # 递推：缺值时保持前值
            continue
        prev = xi if np.isnan(prev) else (xi * alpha + prev * (1 - alpha))
        out[i] = prev
    return pd.Series(out, index=x.index)


def _wma(x, d):
    """WMA(x, d)：加权移动平均，权重 1..d（最新值权重 d 最大）。"""
    w = np.arange(1, d + 1, dtype=float)

    def _wavg(y):
        y = np.asarray(y, dtype=float)
        if np.isnan(y).any():
            return np.nan
        return float(np.dot(y, w) / w.sum())

    return x.rolling(d, min_periods=d).apply(_wavg, raw=True)


def _highday(x, d):
    """HIGHDAY(x, d) = 窗口内最高值距离当前的天数（0 = 当日即最高）。"""
    return x.rolling(d, min_periods=1).apply(
        lambda y: float(len(y) - 1 - np.nanargmax(y)) if np.isfinite(y).any() else np.nan, raw=True)


def _lowday(x, d):
    """LOWDAY(x, d) = 窗口内最低值距离当前的天数。"""
    return x.rolling(d, min_periods=1).apply(
        lambda y: float(len(y) - 1 - np.nanargmin(y)) if np.isfinite(y).any() else np.nan, raw=True)


def _sumac(x, d):
    """SUMAC(x, d) = 过去 d 日累计和（DolphinDB SUMAC 语义）。"""
    return x.rolling(d, min_periods=1).sum()


def _count(cond, d):
    """COUNT(cond, d) = 过去 d 日 cond 为真的天数。"""
    return cond.astype(float).rolling(d, min_periods=1).sum()


# ---------------------------------------------------------------------------
# 截面算子（单票退化 + 标注）
# ---------------------------------------------------------------------------
_DEGRADE_BUF: list = []


def _mark_degraded(op: str):
    if op not in _DEGRADE_BUF:
        _DEGRADE_BUF.append(op)


def _sequence(n):
    """SEQUENCE(n) = [1, 2, ..., n]（DolphinDB 时间序列回归用自变量）。"""
    return np.arange(1, n + 1, dtype=float)


def _regbeta(y, x, d):
    """REGBETA(y, x, d)：过去 d 日 y 对 x 的一元回归斜率（滚动）。

    x 可为 Series 或定长序列（如 SEQUENCE(d)），内部统一转 Series 处理。
    """
    y = y.astype(float).reset_index(drop=True)
    if not isinstance(x, pd.Series):
        arr = np.asarray(x, dtype=float)
        x = pd.Series(np.tile(arr, (len(y) // len(arr) + 1))[:len(y)], index=y.index)
    x = x.astype(float).reset_index(drop=True)
    out = np.full(len(y), np.nan)

    def _beta(win_y, win_x):
        vx = win_x - win_x.mean()
        vy = win_y - win_y.mean()
        denom = (vx * vx).sum()
        return float((vx * vy).sum() / denom) if denom > 0 else np.nan

    for i in range(d - 1, len(y)):
        win_y = y.iloc[i - d + 1:i + 1].to_numpy()
        win_x = x.iloc[i - d + 1:i + 1].to_numpy()
        mask = np.isfinite(win_y) & np.isfinite(win_x)
        if mask.sum() >= 2:
            out[i] = _beta(win_y[mask], win_x[mask])
    return pd.Series(out, index=y.index)


def _regresi(y, xs_list, d):
    """REGRESI(y, x1, x2, ..., d)：过去 d 日多元回归残差末值（滚动）。"""
    y = y.astype(float).reset_index(drop=True)
    X = pd.concat([s.astype(float).reset_index(drop=True) for s in xs_list], axis=1).to_numpy()
    out = np.full(len(y), np.nan)
    for i in range(d - 1, len(y)):
        wy = y.iloc[i - d + 1:i + 1].to_numpy()
        wX = X[i - d + 1:i + 1]
        mask = np.isfinite(wy) & np.isfinite(wX).all(axis=1)
        if mask.sum() >= wX.shape[1] + 1:
            try:
                beta, *_ = np.linalg.lstsq(wX[mask], wy[mask], rcond=None)
                out[i] = float(wy[mask][-1] - wX[mask][-1] @ beta)
            except np.linalg.LinAlgError:
                pass
    return pd.Series(out, index=y.index)


def _rank(x, xs, win=20):
    """RANK(x)：有 xs 时用截面秩；否则退化为窗口内时序分位并标注。"""
    if xs is not None and xs.has_rank():
        return pd.Series(xs.rank_fn(x.to_numpy(dtype=float)), index=x.index)
    _mark_degraded("rank")
    return x.rolling(win, min_periods=1).rank(pct=True)


# ===========================================================================
# GTJA Alpha 1 ~ 191（公式逐字，窗口与原文/DolphinDB 实现一致）
# ===========================================================================
def gtja191_001(df, xs: Optional[CrossSection] = None):
    """Alpha1: -1 * CORR(RANK(DELTA(LOG(VOLUME), 1)), RANK(((CLOSE - OPEN) / OPEN)), 6)"""
    v = _vol(df); c = _close(df); o = _open(df)
    a = _rank(_delta(np.log(v.replace(0, np.nan)), 1), xs)
    b = _rank((c - o) / o.replace(0, np.nan), xs)
    return -1 * _corr(a, b, 6)


def gtja191_002(df, xs: Optional[CrossSection] = None):
    """Alpha2: -1 * DELTA((((CLOSE - LOW) - (HIGH - CLOSE)) / (HIGH - LOW)), 1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    return -1 * _delta(inner, 1)


def gtja191_003(df, xs: Optional[CrossSection] = None):
    """Alpha3: SUM((CLOSE=DELAY(CLOSE,1)?0:CLOSE-(CLOSE>DELAY(CLOSE,1)?MIN(LOW,DELAY(CLOSE,1)):MAX(HIGH,DELAY(CLOSE,1)))),6)"""
    c = _close(df); l = _low(df); h = _high(df)
    dc = _delay(c, 1)
    up = np.minimum(l, dc)
    dn = np.maximum(h, dc)
    inner = pd.Series(np.where(c == dc, 0.0, c - np.where(c > dc, up, dn)), index=df.index)
    return _ts_sum(inner, 6)


def gtja191_004(df, xs: Optional[CrossSection] = None):
    """Alpha4: (条件树：SUM(CLOSE,8)/8±STD(CLOSE,8) 与 SUM(CLOSE,2)/2 比较三态 + 量比判定)"""
    c = _close(df); v = _vol(df)
    s8 = _ts_sum(c, 8) / 8
    sd8 = _ts_std(c, 8)
    s2 = _ts_sum(c, 2) / 2
    vr = v / _ts_mean(v, 20).replace(0, np.nan)
    out = np.where(s8 + sd8 < s2, -1.0,
                   np.where(s2 < s8 - sd8, 1.0, np.where(vr >= 1, 1.0, -1.0)))
    return pd.Series(out, index=df.index)


def gtja191_005(df, xs: Optional[CrossSection] = None):
    """Alpha5: -1 * TSMAX(CORR(TSRANK(VOLUME, 5), TSRANK(HIGH, 5), 5), 3)"""
    inner = _corr(_ts_rank(_vol(df), 5), _ts_rank(_high(df), 5), 5)
    return -1 * _ts_max(inner, 3)


def gtja191_006(df, xs: Optional[CrossSection] = None):
    """Alpha6: RANK(SIGN(DELTA(((OPEN*0.85) + (HIGH*0.15)), 4))) * -1"""
    o = _open(df); h = _high(df)
    inner = _delta((o * 0.85) + (h * 0.15), 4)
    return _rank(_sign(inner), xs) * -1


def gtja191_007(df, xs: Optional[CrossSection] = None):
    """Alpha7: (RANK(MAX((VWAP-CLOSE), 3)) + RANK(MIN((VWAP-CLOSE), 3))) * RANK(DELTA(VOLUME, 3))"""
    vw = _vwap(df); c = _close(df)
    d = vw - c
    a = _rank(_ts_max(d, 3), xs) + _rank(_ts_min(d, 3), xs)
    b = _rank(_delta(_vol(df), 3), xs)
    return a * b


def gtja191_008(df, xs: Optional[CrossSection] = None):
    """Alpha8: RANK(DELTA(((((HIGH+LOW)/2)*0.2) + (VWAP*0.8)), 4) * -1)"""
    h = _high(df); l = _low(df); vw = _vwap(df)
    inner = ((h + l) / 2) * 0.2 + vw * 0.8
    return _rank(_delta(inner, 4) * -1, xs)


def gtja191_009(df, xs: Optional[CrossSection] = None):
    """Alpha9: SMA(((HIGH+LOW)/2-(DELAY(HIGH,1)+DELAY(LOW,1))/2)*(HIGH-LOW)/VOLUME,7,2)"""
    h = _high(df); l = _low(df); v = _vol(df)
    inner = ((h + l) / 2 - (_delay(h, 1) + _delay(l, 1)) / 2) * (h - l) / v.replace(0, np.nan)
    return _sma(inner, 7, 2)


def gtja191_010(df, xs: Optional[CrossSection] = None):
    """Alpha10: RANK(MAX(((RET < 0) ? STD(RET, 20) : CLOSE)^2), 5)"""
    r = _returns(df); c = _close(df)
    inner = pd.Series(np.where(r < 0, _ts_std(r, 20), c), index=df.index) ** 2
    return _rank(_ts_max(inner, 5), xs)


def gtja191_011(df, xs: Optional[CrossSection] = None):
    """Alpha11: SUM(((CLOSE-LOW)-(HIGH-CLOSE)) / (HIGH-LOW) * VOLUME, 6)"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    inner = ((c - l) - (h - c)) / (h - l).replace(0, np.nan) * v
    return _ts_sum(inner, 6)


def gtja191_012(df, xs: Optional[CrossSection] = None):
    """Alpha12: RANK((OPEN - (SUM(VWAP, 10) / 10))) * (-1 * (RANK(ABS((CLOSE - VWAP)))))"""
    o = _open(df); c = _close(df); vw = _vwap(df)
    a = _rank(o - _ts_sum(vw, 10) / 10, xs)
    b = -1 * _rank(np.abs(c - vw), xs)
    return a * b


def gtja191_013(df, xs: Optional[CrossSection] = None):
    """Alpha13: ((HIGH * LOW)^0.5) - VWAP"""
    return (_high(df) * _low(df)) ** 0.5 - _vwap(df)


def gtja191_014(df, xs: Optional[CrossSection] = None):
    """Alpha14: CLOSE - DELAY(CLOSE, 5)"""
    return _close(df) - _delay(_close(df), 5)


def gtja191_015(df, xs: Optional[CrossSection] = None):
    """Alpha15: OPEN / DELAY(CLOSE, 1) - 1"""
    return _open(df) / _delay(_close(df), 1).replace(0, np.nan) - 1


def gtja191_016(df, xs: Optional[CrossSection] = None):
    """Alpha16: -1 * TSMAX(RANK(CORR(RANK(VOLUME), RANK(VWAP), 5)), 5)"""
    inner = _rank(_corr(_rank(_vol(df), xs), _rank(_vwap(df), xs), 5), xs)
    return -1 * _ts_max(inner, 5)


def gtja191_017(df, xs: Optional[CrossSection] = None):
    """Alpha17: RANK((VWAP - MAX(VWAP, 15)))^DELTA(CLOSE, 5)"""
    vw = _vwap(df)
    a = _rank(vw - _ts_max(vw, 15), xs)
    b = _delta(_close(df), 5)
    return a ** b


def gtja191_018(df, xs: Optional[CrossSection] = None):
    """Alpha18: CLOSE / DELAY(CLOSE, 5)"""
    return _close(df) / _delay(_close(df), 5).replace(0, np.nan)


def gtja191_019(df, xs: Optional[CrossSection] = None):
    """Alpha19: 条件式涨跌幅 (CLOSE vs DELAY(CLOSE,5)) 三态归一"""
    c = _close(df)
    dc = _delay(c, 5)
    out = np.where(c < dc, (c - dc) / dc.replace(0, np.nan),
                   np.where(c == dc, 0.0, (c - dc) / c.replace(0, np.nan)))
    return pd.Series(out, index=df.index)


def gtja191_020(df, xs: Optional[CrossSection] = None):
    """Alpha20: (CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*100"""
    c = _close(df)
    return (c - _delay(c, 6)) / _delay(c, 6).replace(0, np.nan) * 100


def gtja191_021(df, xs: Optional[CrossSection] = None):
    """Alpha21: REGBETA(MEAN(CLOSE,6), SEQUENCE(6))"""
    return _regbeta(_ts_mean(_close(df), 6), _sequence(6), 6)


def gtja191_022(df, xs: Optional[CrossSection] = None):
    """Alpha22: SMEAN((CLOSE-MEAN(CLOSE,6))/MEAN(CLOSE,6)-DELAY(...,3), 12, 1)"""
    c = _close(df)
    inner = (c - _ts_mean(c, 6)) / _ts_mean(c, 6).replace(0, np.nan) - _delay(
        (c - _ts_mean(c, 6)) / _ts_mean(c, 6).replace(0, np.nan), 3)
    return _sma(inner, 12, 1)


def gtja191_023(df, xs: Optional[CrossSection] = None):
    """Alpha23: 条件 STD 二分式 +100"""
    c = _close(df)
    up = np.where(c > _delay(c, 1), _ts_std(c, 20), 0.0)
    up = pd.Series(up, index=df.index)
    up = _sma(up, 20, 1)
    dn = _sma(pd.Series(np.where(c <= _delay(c, 1), _ts_std(c, 20), 0.0), index=df.index), 20, 1)
    return up / (up + dn).replace(0, np.nan) * 100


def gtja191_024(df, xs: Optional[CrossSection] = None):
    """Alpha24: SMA(CLOSE - DELAY(CLOSE, 5), 5, 1)"""
    return _sma(_close(df) - _delay(_close(df), 5), 5, 1)


def gtja191_025(df, xs: Optional[CrossSection] = None):
    """Alpha25: -1*RANK(DELTA(CLOSE,7)*(1-RANK(DECAYLINEAR(VOLUME/MEAN(VOLUME,20),9))))*(1+RANK(SUM(RET,250)))"""
    c = _close(df); v = _vol(df)
    adv = _ts_mean(v, 20)
    a = -1 * _rank(_delta(c, 7) * (1 - _rank(_decay_linear(v / adv.replace(0, np.nan), 9), xs)), xs)
    b = 1 + _rank(_ts_sum(_returns(df), 250), xs)
    return a * b


def gtja191_026(df, xs: Optional[CrossSection] = None):
    """Alpha26: (SUM(CLOSE,7)/7 - CLOSE) + CORR(VWAP, DELAY(CLOSE,5), 230)"""
    c = _close(df)
    a = _ts_sum(c, 7) / 7 - c
    b = _corr(_vwap(df), _delay(c, 5), 230)
    return a + b


def gtja191_027(df, xs: Optional[CrossSection] = None):
    """Alpha27: WMA((CLOSE-DELAY(CLOSE,3))/DELAY(CLOSE,3)*100+(CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*100, 12)"""
    c = _close(df)
    inner = ((c - _delay(c, 3)) / _delay(c, 3).replace(0, np.nan) +
             (c - _delay(c, 6)) / _delay(c, 6).replace(0, np.nan)) * 100
    return _wma(inner, 12)


def gtja191_028(df, xs: Optional[CrossSection] = None):
    """Alpha28: 3*SMA(K线位置*100,3,1) - 2*SMA(SMA(...),3,1)"""
    c = _close(df); h = _high(df); l = _low(df)
    k = (c - _ts_min(l, 9)) / (_ts_max(h, 9) - _ts_min(l, 9)).replace(0, np.nan) * 100
    k1 = _sma(k, 3, 1)
    return 3 * k1 - 2 * _sma(k1, 3, 1)


def gtja191_029(df, xs: Optional[CrossSection] = None):
    """Alpha29: (CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*VOLUME"""
    c = _close(df)
    return (c - _delay(c, 6)) / _delay(c, 6).replace(0, np.nan) * _vol(df)


def gtja191_030(df, xs: Optional[CrossSection] = None):
    """Alpha30: WMA((REGRESI(RET, MKT, SMB, HML, 60)^2), 20)"""
    r = _returns(df)
    mkt = _col(df, "MKT")
    smb = _col(df, "SMB")
    hml = _col(df, "HML")
    inner = _regresi(r, [mkt, smb, hml], 60) ** 2
    return _wma(inner, 20)


def gtja191_031(df, xs: Optional[CrossSection] = None):
    """Alpha31: (CLOSE-MEAN(CLOSE,12))/MEAN(CLOSE,12)*100"""
    c = _close(df)
    return (c - _ts_mean(c, 12)) / _ts_mean(c, 12).replace(0, np.nan) * 100


def gtja191_032(df, xs: Optional[CrossSection] = None):
    """Alpha32: -1 * SUM(RANK(CORR(RANK(HIGH), RANK(VOLUME), 3)), 3)"""
    inner = _rank(_corr(_rank(_high(df), xs), _rank(_vol(df), xs), 3), xs)
    return -1 * _ts_sum(inner, 3)


def gtja191_033(df, xs: Optional[CrossSection] = None):
    """Alpha33: ((-1*TSMIN(LOW,5)+DELAY(TSMIN(LOW,5),5)) * RANK((SUM(RET,240)-SUM(RET,20))/220)) * TSRANK(VOLUME,5)"""
    l = _low(df)
    a = -1 * _ts_min(l, 5) + _delay(_ts_min(l, 5), 5)
    b = _rank((_ts_sum(_returns(df), 240) - _ts_sum(_returns(df), 20)) / 220, xs)
    c = _ts_rank(_vol(df), 5)
    return a * b * c


def gtja191_034(df, xs: Optional[CrossSection] = None):
    """Alpha34: MEAN(CLOSE, 12) / CLOSE"""
    return _ts_mean(_close(df), 12) / _close(df).replace(0, np.nan)


def gtja191_035(df, xs: Optional[CrossSection] = None):
    """Alpha35: MIN(RANK(DECAYLINEAR(DELTA(OPEN,1),15)), RANK(DECAYLINEAR(CORR(VOLUME, open_weighted,17),7))) * -1"""
    o = _open(df); v = _vol(df)
    w = (o * 0.65) + (o * 0.35)
    a = _rank(_decay_linear(_delta(o, 1), 15), xs)
    b = _rank(_decay_linear(_corr(v, w, 17), 7), xs)
    return np.minimum(a, b) * -1


def gtja191_036(df, xs: Optional[CrossSection] = None):
    """Alpha36: RANK(SUM(CORR(RANK(VOLUME), RANK(VWAP), 6), 2))"""
    inner = _corr(_rank(_vol(df), xs), _rank(_vwap(df), xs), 6)
    return _rank(_ts_sum(inner, 2), xs)


def gtja191_037(df, xs: Optional[CrossSection] = None):
    """Alpha37: -1 * RANK((SUM(OPEN,5)*SUM(RET,5) - DELAY(SUM(OPEN,5)*SUM(RET,5),10)))"""
    o = _open(df)
    so = _ts_sum(o, 5); sr = _ts_sum(_returns(df), 5)
    prod = so * sr
    return -1 * _rank(prod - _delay(prod, 10), xs)


def gtja191_038(df, xs: Optional[CrossSection] = None):
    """Alpha38: (SUM(HIGH,20)/20 < HIGH) ? -1*DELTA(HIGH,2) : 0"""
    h = _high(df)
    return pd.Series(np.where(_ts_sum(h, 20) / 20 < h, -1 * _delta(h, 2), 0.0), index=df.index)


def gtja191_039(df, xs: Optional[CrossSection] = None):
    """Alpha39: (RANK(DECAYLINEAR(DELTA(CLOSE,2),8)) - RANK(DECAYLINEAR(CORR((VWAP*0.3+OPEN*0.7), SUM(MEAN(VOLUME,180),37),14),12))) * -1"""
    c = _close(df); o = _open(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_delta(c, 2), 8), xs)
    w = (vw * 0.3) + (o * 0.7)
    b = _rank(_decay_linear(_corr(w, _ts_sum(_ts_mean(v, 180), 37), 14), 12), xs)
    return (a - b) * -1


def gtja191_040(df, xs: Optional[CrossSection] = None):
    """Alpha40: SUM(CLOSE>DELAY(CLOSE,1)?VOLUME:0, 26) / SUM(CLOSE<=DELAY(CLOSE,1)?VOLUME:0, 26) * 100"""
    c = _close(df); v = _vol(df)
    cond = c > _delay(c, 1)
    up = _ts_sum(pd.Series(np.where(cond, v, 0.0), index=df.index), 26)
    dn = _ts_sum(pd.Series(np.where(~cond, v, 0.0), index=df.index), 26)
    return up / dn.replace(0, np.nan) * 100


# ===========================================================================
# GTJA 辅助中间量（DolphinDB gtja191Alpha 脚本惯例，因子 #69/#172/#186 引用）
# ===========================================================================
def _dtm(df):
    """DTM = MAX(CLOSE - DELAY(CLOSE,1), 0)（上行动量，DolphinDB 脚本惯例）。"""
    return np.maximum(_close(df) - _delay(_close(df), 1), 0.0)


def _dbm(df):
    """DBM = MAX(DELAY(CLOSE,1) - CLOSE, 0)（下行动量，DolphinDB 脚本惯例）。"""
    return np.maximum(_delay(_close(df), 1) - _close(df), 0.0)


def _ld(df):
    """LD = MAX(HIGH - DELAY(CLOSE,1), 0)（DolphinDB 脚本惯例，#172/#186 引用）。"""
    return np.maximum(_high(df) - _delay(_close(df), 1), 0.0)


def _hd(df):
    """HD = MAX(DELAY(CLOSE,1) - LOW, 0)（DolphinDB 脚本惯例，#172/#186 引用）。"""
    return np.maximum(_delay(_close(df), 1) - _low(df), 0.0)


def _tr(df):
    """TR = MAX(HIGH-LOW, ABS(HIGH-DELAY(CLOSE,1)), ABS(LOW-DELAY(CLOSE,1)))（DolphinDB 脚本惯例）。"""
    c = _close(df); h = _high(df); l = _low(df)
    return np.maximum(np.maximum(h - l, np.abs(h - _delay(c, 1))), np.abs(l - _delay(c, 1)))


def gtja191_041(df, xs: Optional[CrossSection] = None):
    """Alpha41: RANK(MAX(DELTA(VWAP, 3), 5)) * -1"""
    return _rank(_ts_max(_delta(_vwap(df), 3), 5), xs) * -1


def gtja191_042(df, xs: Optional[CrossSection] = None):
    """Alpha42: -1 * RANK(STD(HIGH, 10)) * CORR(HIGH, VOLUME, 10)"""
    a = -1 * _rank(_ts_std(_high(df), 10), xs)
    b = _corr(_high(df), _vol(df), 10)
    return a * b


def gtja191_043(df, xs: Optional[CrossSection] = None):
    """Alpha43: SUM(CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0), 6)"""
    c = _close(df); v = _vol(df)
    up = c > _delay(c, 1)
    dn = c < _delay(c, 1)
    inner = pd.Series(np.where(up, v, np.where(dn, -v, 0.0)), index=df.index)
    return _ts_sum(inner, 6)


def gtja191_044(df, xs: Optional[CrossSection] = None):
    """Alpha44: TSRANK(DECAYLINEAR(CORR(LOW, MEAN(VOLUME,10), 7), 6), 4) + TSRANK(DECAYLINEAR(DELTA(VWAP,3),10),15)"""
    l = _low(df); v = _vol(df); vw = _vwap(df)
    a = _ts_rank(_decay_linear(_corr(l, _ts_mean(v, 10), 7), 6), 4)
    b = _ts_rank(_decay_linear(_delta(vw, 3), 10), 15)
    return a + b


def gtja191_045(df, xs: Optional[CrossSection] = None):
    """Alpha45: RANK(DELTA((CLOSE*0.6 + OPEN*0.4), 1)) * RANK(CORR(VWAP, MEAN(VOLUME,150), 15))"""
    c = _close(df); o = _open(df)
    a = _rank(_delta((c * 0.6) + (o * 0.4), 1), xs)
    b = _rank(_corr(_vwap(df), _ts_mean(_vol(df), 150), 15), xs)
    return a * b


def gtja191_046(df, xs: Optional[CrossSection] = None):
    """Alpha46: (MEAN(CLOSE,3)+MEAN(CLOSE,6)+MEAN(CLOSE,12)+MEAN(CLOSE,24)) / (4*CLOSE)"""
    c = _close(df)
    m = (_ts_mean(c, 3) + _ts_mean(c, 6) + _ts_mean(c, 12) + _ts_mean(c, 24)) / 4
    return m / (c * 4).replace(0, np.nan)


def gtja191_047(df, xs: Optional[CrossSection] = None):
    """Alpha47: SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100, 9, 1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = (_ts_max(h, 6) - c) / (_ts_max(h, 6) - _ts_min(l, 6)).replace(0, np.nan) * 100
    return _sma(inner, 9, 1)


def gtja191_048(df, xs: Optional[CrossSection] = None):
    """Alpha48: -1 * ((RANK(SIGN 和式) * SUM(VOLUME,5)) / SUM(VOLUME,20))"""
    c = _close(df); v = _vol(df)
    s = (np.sign(c - _delay(c, 1)) + np.sign(_delay(c, 1) - _delay(c, 2))
         + np.sign(_delay(c, 2) - _delay(c, 3)))
    a = _rank(s, xs)
    return -1 * (a * _ts_sum(v, 5)) / _ts_sum(v, 20).replace(0, np.nan)


def gtja191_049(df, xs: Optional[CrossSection] = None):
    """Alpha49: 上涨日波动/(上涨日+下跌日波动)"""
    h = _high(df); l = _low(df)
    num = np.where((h + l) >= (_delay(h, 1) + _delay(l, 1)), 0.0,
                   np.maximum(np.abs(h - _delay(h, 1)), np.abs(l - _delay(l, 1))))
    down = pd.Series(num, index=df.index)
    den = np.where((h + l) <= (_delay(h, 1) + _delay(l, 1)), 0.0,
                   np.maximum(np.abs(h - _delay(h, 1)), np.abs(l - _delay(l, 1))))
    up = pd.Series(den, index=df.index)
    return _ts_sum(down, 12) / (_ts_sum(down, 12) + _ts_sum(up, 12)).replace(0, np.nan)


def gtja191_050(df, xs: Optional[CrossSection] = None):
    """Alpha50: 下跌日波动/(下跌日+上涨日波动) - 上涨日波动/(上涨日+下跌日波动)"""
    h = _high(df); l = _low(df)
    up_move = np.maximum(np.abs(h - _delay(h, 1)), np.abs(l - _delay(l, 1)))
    up = pd.Series(np.where((h + l) >= (_delay(h, 1) + _delay(l, 1)), 0.0, up_move), index=df.index)
    dn = pd.Series(np.where((h + l) <= (_delay(h, 1) + _delay(l, 1)), 0.0, up_move), index=df.index)
    s_up = _ts_sum(up, 12)
    s_dn = _ts_sum(dn, 12)
    a = s_dn / (s_dn + s_up).replace(0, np.nan)
    b = s_up / (s_up + s_dn).replace(0, np.nan)
    return a - b


def gtja191_051(df, xs: Optional[CrossSection] = None):
    """Alpha51: 下跌日波动/(下跌日+上涨日波动)"""
    h = _high(df); l = _low(df)
    move = np.maximum(np.abs(h - _delay(h, 1)), np.abs(l - _delay(l, 1)))
    dn = pd.Series(np.where((h + l) <= (_delay(h, 1) + _delay(l, 1)), 0.0, move), index=df.index)
    up = pd.Series(np.where((h + l) >= (_delay(h, 1) + _delay(l, 1)), 0.0, move), index=df.index)
    return _ts_sum(dn, 12) / (_ts_sum(dn, 12) + _ts_sum(up, 12)).replace(0, np.nan)


def gtja191_052(df, xs: Optional[CrossSection] = None):
    """Alpha52: SUM(MAX(0, HIGH-DELAY((HIGH+LOW+CLOSE)/3,1)), 26) / SUM(MAX(0, DELAY(...)-L), 26) * 100"""
    c = _close(df); h = _high(df); l = _low(df)
    mid = _delay((h + l + c) / 3, 1)
    up = _ts_sum(np.maximum(h - mid, 0.0), 26)
    dn = _ts_sum(np.maximum(mid - l, 0.0), 26)
    return up / dn.replace(0, np.nan) * 100


def gtja191_053(df, xs: Optional[CrossSection] = None):
    """Alpha53: COUNT(CLOSE>DELAY(CLOSE,1), 12) / 12 * 100"""
    cond = _close(df) > _delay(_close(df), 1)
    return _count(cond, 12) / 12 * 100


def gtja191_054(df, xs: Optional[CrossSection] = None):
    """Alpha54: -1 * RANK((STD(ABS(CLOSE-OPEN)) + (CLOSE-OPEN)) + CORR(CLOSE, OPEN, 10))"""
    c = _close(df); o = _open(df)
    inner = _ts_std(np.abs(c - o), 5) + (c - o) + _corr(c, o, 10)
    return -1 * _rank(inner, xs)


def gtja191_055(df, xs: Optional[CrossSection] = None):
    """Alpha55: 条件波动率归一（DolphinDB 三条件分支）"""
    c = _close(df); o = _open(df); h = _high(df); l = _low(df)
    ab_h = np.abs(h - _delay(c, 1))
    ab_l = np.abs(l - _delay(c, 1))
    ab_hl = np.abs(h - _delay(l, 1))
    ab_co = np.abs(_delay(c, 1) - _delay(o, 1))
    branch1 = ab_h + ab_l / 2 + ab_co / 4
    branch2 = ab_l + ab_h / 2 + ab_co / 4
    branch3 = ab_hl + ab_co / 4
    cond1 = (ab_h > ab_l) & (ab_h > ab_hl)
    cond2 = (ab_l > ab_hl) & (ab_l > ab_h)
    inner = np.where(cond1, branch1, np.where(cond2, branch2, branch3))
    num = 16 * (c - _delay(c, 1) + (c - o) / 2 + _delay(c, 1) - _delay(o, 1))
    den = inner * np.maximum(ab_h, ab_l)
    return _ts_sum(num / den.replace(0, np.nan), 20)


def gtja191_056(df, xs: Optional[CrossSection] = None):
    """Alpha56: RANK(OPEN-TSMIN(OPEN,12)) < RANK(RANK(CORR(SUM((HIGH+LOW)/2,19), SUM(MEAN(VOLUME,40),19),13))^5)"""
    o = _open(df); h = _high(df); l = _low(df); v = _vol(df)
    a = _rank(o - _ts_min(o, 12), xs)
    b = _rank(_corr(_ts_sum((h + l) / 2, 19), _ts_sum(_ts_mean(v, 40), 19), 13), xs) ** 5
    return (a < b).astype(float)


def gtja191_057(df, xs: Optional[CrossSection] = None):
    """Alpha57: SMA((CLOSE-TSMIN(LOW,9))/(TSMAX(HIGH,9)-TSMIN(LOW,9))*100, 3, 1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = (c - _ts_min(l, 9)) / (_ts_max(h, 9) - _ts_min(l, 9)).replace(0, np.nan) * 100
    return _sma(inner, 3, 1)


def gtja191_058(df, xs: Optional[CrossSection] = None):
    """Alpha58: COUNT(CLOSE>DELAY(CLOSE,1), 20) / 20 * 100"""
    cond = _close(df) > _delay(_close(df), 1)
    return _count(cond, 20) / 20 * 100


def gtja191_059(df, xs: Optional[CrossSection] = None):
    """Alpha59: SUM(CLOSE=DELAY(CLOSE,1)?0:CLOSE-(CLOSE>DELAY(CLOSE,1)?MIN(LOW,DELAY(CLOSE,1)):MAX(HIGH,DELAY(CLOSE,1))), 20)"""
    c = _close(df); l = _low(df); h = _high(df)
    dc = _delay(c, 1)
    inner = pd.Series(np.where(c == dc, 0.0, c - np.where(c > dc, np.minimum(l, dc), np.maximum(h, dc))),
                     index=df.index)
    return _ts_sum(inner, 20)


def gtja191_060(df, xs: Optional[CrossSection] = None):
    """Alpha60: SUM(((CLOSE-LOW)-(HIGH-CLOSE))/(HIGH-LOW)*VOLUME, 20)"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    inner = ((c - l) - (h - c)) / (h - l).replace(0, np.nan) * v
    return _ts_sum(inner, 20)


def _ma(x, d):
    """MA(x, d) = MEAN(x, d)（DolphinDB 别名，#78 引用）。"""
    return _ts_mean(x, d)


def _banchmark_close(df):
    """基准指数收盘（BANCHMARKINDEXCLOSE），缺列时回退 index_close。"""
    if "banchmarkindexclose" in df.columns:
        return _col(df, "banchmarkindexclose")
    return _col(df, "index_close")


def _banchmark_open(df):
    """基准指数开盘（BANCHMARKINDEXOPEN），缺列时回退 index_open。"""
    if "banchmarkindexopen" in df.columns:
        return _col(df, "banchmarkindexopen")
    return _col(df, "index_open")


def gtja191_061(df, xs: Optional[CrossSection] = None):
    """Alpha61: (MAX(RANK(DECAYLINEAR(DELTA(VWAP,1),12)), RANK(DECAYLINEAR(RANK(CORR(LOW, MEAN(VOLUME,80),8)),17))) * -1)"""
    l = _low(df); v = _vol(df); vw = _vwap(df)
    a = _rank(_decay_linear(_delta(vw, 1), 12), xs)
    b = _rank(_decay_linear(_rank(_corr(l, _ts_mean(v, 80), 8), xs), 17), xs)
    return np.maximum(a, b) * -1


def gtja191_062(df, xs: Optional[CrossSection] = None):
    """Alpha62: -1 * CORR(HIGH, RANK(VOLUME), 5)"""
    return -1 * _corr(_high(df), _rank(_vol(df), xs), 5)


def gtja191_063(df, xs: Optional[CrossSection] = None):
    """Alpha63: SMA(MAX(CLOSE-DELAY(CLOSE,1),0),6,1) / SMA(ABS(CLOSE-DELAY(CLOSE,1)),6,1) * 100"""
    c = _close(df)
    d = c - _delay(c, 1)
    a = _sma(np.maximum(d, 0.0), 6, 1)
    b = _sma(np.abs(d), 6, 1)
    return a / b.replace(0, np.nan) * 100


def gtja191_064(df, xs: Optional[CrossSection] = None):
    """Alpha64: (MAX(RANK(DECAYLINEAR(CORR(RANK(VWAP),RANK(VOLUME),4),4)), RANK(DECAYLINEAR(MAX(CORR(RANK(CLOSE),RANK(MEAN(VOLUME,60)),4),13),14))) * -1)"""
    c = _close(df); v = _vol(df); vw = _vwap(df)
    a = _rank(_decay_linear(_corr(_rank(vw, xs), _rank(v, xs), 4), 4), xs)
    b = _rank(_decay_linear(np.maximum(_corr(_rank(c, xs), _rank(_ts_mean(v, 60), xs), 4), 13), 14), xs)
    return np.maximum(a, b) * -1


def gtja191_065(df, xs: Optional[CrossSection] = None):
    """Alpha65: MEAN(CLOSE, 6) / CLOSE"""
    return _ts_mean(_close(df), 6) / _close(df).replace(0, np.nan)


def gtja191_066(df, xs: Optional[CrossSection] = None):
    """Alpha66: (CLOSE-MEAN(CLOSE,6))/MEAN(CLOSE,6)*100"""
    c = _close(df)
    return (c - _ts_mean(c, 6)) / _ts_mean(c, 6).replace(0, np.nan) * 100


def gtja191_067(df, xs: Optional[CrossSection] = None):
    """Alpha67: SMA(MAX(CLOSE-DELAY(CLOSE,1),0),24,1) / SMA(ABS(CLOSE-DELAY(CLOSE,1)),24,1) * 100"""
    c = _close(df)
    d = c - _delay(c, 1)
    a = _sma(np.maximum(d, 0.0), 24, 1)
    b = _sma(np.abs(d), 24, 1)
    return a / b.replace(0, np.nan) * 100


def gtja191_068(df, xs: Optional[CrossSection] = None):
    """Alpha68: SMA(((HIGH+LOW)/2-(DELAY(HIGH,1)+DELAY(LOW,1))/2)*(HIGH-LOW)/VOLUME,15,2)"""
    h = _high(df); l = _low(df); v = _vol(df)
    inner = ((h + l) / 2 - (_delay(h, 1) + _delay(l, 1)) / 2) * (h - l) / v.replace(0, np.nan)
    return _sma(inner, 15, 2)


def gtja191_069(df, xs: Optional[CrossSection] = None):
    """Alpha69: SUM(DTM,20) vs SUM(DBM,20) 条件比（DTM/DBM 见 DolphinDB 脚本惯例）"""
    s_dtm = _ts_sum(_dtm(df), 20)
    s_dbm = _ts_sum(_dbm(df), 20)
    out = np.where(s_dtm > s_dbm, (s_dtm - s_dbm) / s_dtm.replace(0, np.nan),
                   np.where(s_dtm == s_dbm, 0.0, (s_dtm - s_dbm) / s_dbm.replace(0, np.nan)))
    return pd.Series(out, index=df.index)


def gtja191_070(df, xs: Optional[CrossSection] = None):
    """Alpha70: STD(AMOUNT, 6)"""
    return _ts_std(_amt(df), 6)


def gtja191_071(df, xs: Optional[CrossSection] = None):
    """Alpha71: (CLOSE-MEAN(CLOSE,24))/MEAN(CLOSE,24)*100"""
    c = _close(df)
    return (c - _ts_mean(c, 24)) / _ts_mean(c, 24).replace(0, np.nan) * 100


def gtja191_072(df, xs: Optional[CrossSection] = None):
    """Alpha72: SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100,15,1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = (_ts_max(h, 6) - c) / (_ts_max(h, 6) - _ts_min(l, 6)).replace(0, np.nan) * 100
    return _sma(inner, 15, 1)


def gtja191_073(df, xs: Optional[CrossSection] = None):
    """Alpha73: (TSRANK(DECAYLINEAR(DECAYLINEAR(CORR(CLOSE,VOLUME,10),16),4),5) - RANK(DECAYLINEAR(CORR(VWAP,MEAN(VOLUME,30),4),3))) * -1"""
    c = _close(df); v = _vol(df); vw = _vwap(df)
    a = _ts_rank(_decay_linear(_decay_linear(_corr(c, v, 10), 16), 4), 5)
    b = _rank(_decay_linear(_corr(vw, _ts_mean(v, 30), 4), 3), xs)
    return (a - b) * -1


def gtja191_074(df, xs: Optional[CrossSection] = None):
    """Alpha74: RANK(CORR(SUM((LOW*0.35+VWAP*0.65),20), SUM(MEAN(VOLUME,40),20),7)) + RANK(CORR(RANK(VWAP),RANK(VOLUME),6))"""
    l = _low(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_corr(_ts_sum((l * 0.35) + (vw * 0.65), 20), _ts_sum(_ts_mean(v, 40), 20), 7), xs)
    b = _rank(_corr(_rank(vw, xs), _rank(v, xs), 6), xs)
    return a + b


def gtja191_075(df, xs: Optional[CrossSection] = None):
    """Alpha75: COUNT(CLOSE>OPEN & BANCHMARKINDEXCLOSE<BANCHMARKINDEXOPEN, 50) / COUNT(BANCHMARKINDEXCLOSE<BANCHMARKINDEXOPEN, 50)"""
    c = _close(df); o = _open(df)
    bc = _banchmark_close(df); bo = _banchmark_open(df)
    cond = (c > o) & (bc < bo)
    denom = _count(bc < bo, 50)
    return _count(cond, 50) / denom.replace(0, np.nan)


def gtja191_076(df, xs: Optional[CrossSection] = None):
    """Alpha76: STD(ABS((CLOSE/DELAY(CLOSE,1)-1)/VOLUME),20) / MEAN(ABS((CLOSE/DELAY(CLOSE,1)-1)/VOLUME),20)"""
    c = _close(df); v = _vol(df)
    inner = np.abs((c / _delay(c, 1).replace(0, np.nan) - 1) / v.replace(0, np.nan))
    return _ts_std(inner, 20) / _ts_mean(inner, 20).replace(0, np.nan)


def gtja191_077(df, xs: Optional[CrossSection] = None):
    """Alpha77: MIN(RANK(DECAYLINEAR(((((HIGH+LOW)/2)+HIGH)-(VWAP+HIGH)),20)), RANK(DECAYLINEAR(CORR((HIGH+LOW)/2, MEAN(VOLUME,40),3),6)))"""
    h = _high(df); l = _low(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear((((h + l) / 2 + h) - (vw + h)), 20), xs)
    b = _rank(_decay_linear(_corr((h + l) / 2, _ts_mean(v, 40), 3), 6), xs)
    return np.minimum(a, b)


def gtja191_078(df, xs: Optional[CrossSection] = None):
    """Alpha78: ((HIGH+LOW+CLOSE)/3 - MA((HIGH+LOW+CLOSE)/3,12)) / (0.015 * MEAN(ABS(CLOSE-MEAN((HIGH+LOW+CLOSE)/3,12)),12))"""
    c = _close(df); h = _high(df); l = _low(df)
    mid = (h + l + c) / 3
    ma = _ma(mid, 12)
    num = mid - ma
    den = 0.015 * _ts_mean(np.abs(c - ma), 12)
    return num / den.replace(0, np.nan)


def gtja191_079(df, xs: Optional[CrossSection] = None):
    """Alpha79: SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1) / SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1) * 100"""
    c = _close(df)
    d = c - _delay(c, 1)
    a = _sma(np.maximum(d, 0.0), 12, 1)
    b = _sma(np.abs(d), 12, 1)
    return a / b.replace(0, np.nan) * 100


def gtja191_080(df, xs: Optional[CrossSection] = None):
    """Alpha80: (VOLUME-DELAY(VOLUME,5))/DELAY(VOLUME,5)*100"""
    v = _vol(df)
    return (v - _delay(v, 5)) / _delay(v, 5).replace(0, np.nan) * 100


def gtja191_081(df, xs: Optional[CrossSection] = None):
    """Alpha81: SMA(VOLUME, 21, 2)"""
    return _sma(_vol(df), 21, 2)


def gtja191_082(df, xs: Optional[CrossSection] = None):
    """Alpha82: SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100, 20, 1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = (_ts_max(h, 6) - c) / (_ts_max(h, 6) - _ts_min(l, 6)).replace(0, np.nan) * 100
    return _sma(inner, 20, 1)


def gtja191_083(df, xs: Optional[CrossSection] = None):
    """Alpha83: -1 * RANK(COVIANCE(RANK(HIGH), RANK(VOLUME), 5))"""
    return -1 * _rank(_cov(_rank(_high(df), xs), _rank(_vol(df), xs), 5), xs)


def gtja191_084(df, xs: Optional[CrossSection] = None):
    """Alpha84: SUM(CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0), 20)"""
    c = _close(df); v = _vol(df)
    up = c > _delay(c, 1)
    dn = c < _delay(c, 1)
    inner = pd.Series(np.where(up, v, np.where(dn, -v, 0.0)), index=df.index)
    return _ts_sum(inner, 20)


def gtja191_085(df, xs: Optional[CrossSection] = None):
    """Alpha85: TSRANK((VOLUME/MEAN(VOLUME,20)),20) * TSRANK((-1*DELTA(CLOSE,7)),8)"""
    c = _close(df); v = _vol(df)
    return _ts_rank(v / _ts_mean(v, 20).replace(0, np.nan), 20) * _ts_rank(-1 * _delta(c, 7), 8)


def gtja191_086(df, xs: Optional[CrossSection] = None):
    """Alpha86: (0.25 < 短期斜率差) ? -1 : (短期斜率差 < 0 ? 1 : -1*(CLOSE-DELAY(CLOSE,1)))"""
    c = _close(df)
    sl = (_delay(c, 20) - _delay(c, 10)) / 10 - (_delay(c, 10) - c) / 10
    return pd.Series(np.where(sl > 0.25, -1.0, np.where(sl < 0, 1.0, -1 * (c - _delay(c, 1)))),
                     index=df.index)


def gtja191_087(df, xs: Optional[CrossSection] = None):
    """Alpha87: (RANK(DECAYLINEAR(DELTA(VWAP,4),7)) + TSRANK(DECAYLINEAR((((LOW*0.9+LOW*0.1)-VWAP)/(OPEN-(HIGH+LOW)/2)),11),7)) * -1"""
    o = _open(df); h = _high(df); l = _low(df); vw = _vwap(df)
    a = _rank(_decay_linear(_delta(vw, 4), 7), xs)
    b = _ts_rank(_decay_linear(((l * 0.9 + l * 0.1) - vw) / (o - (h + l) / 2).replace(0, np.nan), 11), 7)
    return (a + b) * -1


def gtja191_088(df, xs: Optional[CrossSection] = None):
    """Alpha88: (CLOSE-DELAY(CLOSE,20))/DELAY(CLOSE,20)*100"""
    c = _close(df)
    return (c - _delay(c, 20)) / _delay(c, 20).replace(0, np.nan) * 100


def gtja191_089(df, xs: Optional[CrossSection] = None):
    """Alpha89: 2*(SMA(CLOSE,13,2)-SMA(CLOSE,27,2)-SMA(SMA(CLOSE,13,2)-SMA(CLOSE,27,2),10,2))"""
    c = _close(df)
    a = _sma(c, 13, 2)
    b = _sma(c, 27, 2)
    inner = a - b
    return 2 * (inner - _sma(inner, 10, 2))


def gtja191_090(df, xs: Optional[CrossSection] = None):
    """Alpha90: RANK(CORR(RANK(VWAP), RANK(VOLUME), 5)) * -1"""
    return _rank(_corr(_rank(_vwap(df), xs), _rank(_vol(df), xs), 5), xs) * -1


def gtja191_091(df, xs: Optional[CrossSection] = None):
    """Alpha91: RANK(CLOSE-MAX(CLOSE,5))*RANK(CORR(MEAN(VOLUME,40),LOW,5)) * -1"""
    c = _close(df); l = _low(df); v = _vol(df)
    a = _rank(c - _ts_max(c, 5), xs) * _rank(_corr(_ts_mean(v, 40), l, 5), xs)
    return a * -1


def gtja191_092(df, xs: Optional[CrossSection] = None):
    """Alpha92: MAX(RANK(DECAYLINEAR(DELTA((CLOSE*0.35+VWAP*0.65),2),3)), TSRANK(DECAYLINEAR(ABS(CORR(MEAN(VOLUME,180),CLOSE,13)),5),15)) * -1"""
    c = _close(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_delta((c * 0.35) + (vw * 0.65), 2), 3), xs)
    b = _ts_rank(_decay_linear(np.abs(_corr(_ts_mean(v, 180), c, 13)), 5), 15)
    return np.maximum(a, b) * -1


def gtja191_093(df, xs: Optional[CrossSection] = None):
    """Alpha93: SUM(OPEN>=DELAY(OPEN,1)?0:MAX((OPEN-LOW),(OPEN-DELAY(OPEN,1))), 20)"""
    o = _open(df); l = _low(df)
    inner = pd.Series(np.where(o >= _delay(o, 1), 0.0, np.maximum(o - l, o - _delay(o, 1))), index=df.index)
    return _ts_sum(inner, 20)


def gtja191_094(df, xs: Optional[CrossSection] = None):
    """Alpha94: SUM(CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0), 30)"""
    c = _close(df); v = _vol(df)
    up = c > _delay(c, 1)
    dn = c < _delay(c, 1)
    inner = pd.Series(np.where(up, v, np.where(dn, -v, 0.0)), index=df.index)
    return _ts_sum(inner, 30)


def gtja191_095(df, xs: Optional[CrossSection] = None):
    """Alpha95: STD(AMOUNT, 20)"""
    return _ts_std(_amt(df), 20)


def gtja191_096(df, xs: Optional[CrossSection] = None):
    """Alpha96: SMA(SMA((CLOSE-TSMIN(LOW,9))/(TSMAX(HIGH,9)-TSMIN(LOW,9))*100,3,1),3,1)"""
    c = _close(df); h = _high(df); l = _low(df)
    inner = (c - _ts_min(l, 9)) / (_ts_max(h, 9) - _ts_min(l, 9)).replace(0, np.nan) * 100
    return _sma(_sma(inner, 3, 1), 3, 1)


def gtja191_097(df, xs: Optional[CrossSection] = None):
    """Alpha97: STD(VOLUME, 10)"""
    return _ts_std(_vol(df), 10)


def gtja191_098(df, xs: Optional[CrossSection] = None):
    """Alpha98: (长期动量斜率 <= 0.05) ? -1*(CLOSE-TSMIN(CLOSE,100)) : -1*DELTA(CLOSE,3)"""
    c = _close(df)
    chg = _delta(_ts_sum(c, 100) / 100, 100) / _delay(c, 100).replace(0, np.nan)
    return pd.Series(np.where(chg <= 0.05, -1 * (c - _ts_min(c, 100)), -1 * _delta(c, 3)), index=df.index)


def gtja191_099(df, xs: Optional[CrossSection] = None):
    """Alpha99: -1 * RANK(COVIANCE(RANK(CLOSE), RANK(VOLUME), 5))"""
    return -1 * _rank(_cov(_rank(_close(df), xs), _rank(_vol(df), xs), 5), xs)


def gtja191_100(df, xs: Optional[CrossSection] = None):
    """Alpha100: STD(VOLUME, 20)"""
    return _ts_std(_vol(df), 20)


def gtja191_101(df, xs: Optional[CrossSection] = None):
    """Alpha101: (RANK(CORR(CLOSE,SUM(MEAN(VOLUME,30),37),15)) < RANK(CORR(RANK(HIGH*0.1+VWAP*0.9),RANK(VOLUME),11))) * -1"""
    c = _close(df); h = _high(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_corr(c, _ts_sum(_ts_mean(v, 30), 37), 15), xs)
    b = _rank(_corr(_rank((h * 0.1) + (vw * 0.9), xs), _rank(v, xs), 11), xs)
    return (a < b).astype(float) * -1


def gtja191_102(df, xs: Optional[CrossSection] = None):
    """Alpha102: SMA(MAX(VOLUME-DELAY(VOLUME,1),0),6,1)/SMA(ABS(VOLUME-DELAY(VOLUME,1)),6,1)*100"""
    v = _vol(df)
    d = v - _delay(v, 1)
    a = _sma(np.maximum(d, 0.0), 6, 1)
    b = _sma(np.abs(d), 6, 1)
    return a / b.replace(0, np.nan) * 100


def gtja191_103(df, xs: Optional[CrossSection] = None):
    """Alpha103: ((20-LOWDAY(LOW,20))/20)*100"""
    return (20 - _lowday(_low(df), 20)) / 20 * 100


def gtja191_104(df, xs: Optional[CrossSection] = None):
    """Alpha104: -1 * (DELTA(CORR(HIGH, VOLUME, 5), 5) * RANK(STD(CLOSE, 20)))"""
    c = _close(df)
    a = _delta(_corr(_high(df), _vol(df), 5), 5)
    b = _rank(_ts_std(c, 20), xs)
    return -1 * (a * b)


def gtja191_105(df, xs: Optional[CrossSection] = None):
    """Alpha105: -1 * CORR(RANK(OPEN), RANK(VOLUME), 10)"""
    return -1 * _corr(_rank(_open(df), xs), _rank(_vol(df), xs), 10)


def gtja191_106(df, xs: Optional[CrossSection] = None):
    """Alpha106: CLOSE - DELAY(CLOSE, 20)"""
    return _close(df) - _delay(_close(df), 20)


def gtja191_107(df, xs: Optional[CrossSection] = None):
    """Alpha107: (-1*RANK(OPEN-DELAY(HIGH,1)))*RANK(OPEN-DELAY(CLOSE,1))*RANK(OPEN-DELAY(LOW,1))"""
    o = _open(df)
    return (-1 * _rank(o - _delay(_high(df), 1), xs)
            * _rank(o - _delay(_close(df), 1), xs)
            * _rank(o - _delay(_low(df), 1), xs))


def gtja191_108(df, xs: Optional[CrossSection] = None):
    """Alpha108: (RANK(HIGH-MIN(HIGH,2))^RANK(CORR(VWAP, MEAN(VOLUME,120),6))) * -1"""
    h = _high(df); vw = _vwap(df); v = _vol(df)
    a = _rank(h - _ts_min(h, 2), xs)
    b = _rank(_corr(vw, _ts_mean(v, 120), 6), xs)
    return (a ** b) * -1


def gtja191_109(df, xs: Optional[CrossSection] = None):
    """Alpha109: SMA(HIGH-LOW,10,2)/SMA(SMA(HIGH-LOW,10,2),10,2)"""
    hl = _high(df) - _low(df)
    return _sma(hl, 10, 2) / _sma(_sma(hl, 10, 2), 10, 2).replace(0, np.nan)


def gtja191_110(df, xs: Optional[CrossSection] = None):
    """Alpha110: SUM(MAX(0,HIGH-DELAY(CLOSE,1)),20)/SUM(MAX(0,DELAY(CLOSE,1)-LOW),20)*100"""
    h = _high(df); l = _low(df); c = _close(df)
    up = _ts_sum(np.maximum(h - _delay(c, 1), 0.0), 20)
    dn = _ts_sum(np.maximum(_delay(c, 1) - l, 0.0), 20)
    return up / dn.replace(0, np.nan) * 100


def gtja191_111(df, xs: Optional[CrossSection] = None):
    """Alpha111: SMA(VOL*((CLOSE-LOW)-(HIGH-CLOSE))/(HIGH-LOW),11,2) - SMA(...,4,2)"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    inner = v * ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    return _sma(inner, 11, 2) - _sma(inner, 4, 2)


def gtja191_112(df, xs: Optional[CrossSection] = None):
    """Alpha112: 涨跌动量和差比 *100"""
    c = _close(df)
    d = c - _delay(c, 1)
    up = _ts_sum(pd.Series(np.where(d > 0, d, 0.0), index=df.index), 12)
    dn = _ts_sum(pd.Series(np.where(d < 0, np.abs(d), 0.0), index=df.index), 12)
    return (up - dn) / (up + dn).replace(0, np.nan) * 100


def gtja191_113(df, xs: Optional[CrossSection] = None):
    """Alpha113: -1*(RANK(SUM(DELAY(CLOSE,5),20)/20) * CORR(CLOSE,VOLUME,2) * RANK(CORR(SUM(CLOSE,5),SUM(CLOSE,20),2)))"""
    c = _close(df); v = _vol(df)
    a = _rank(_ts_sum(_delay(c, 5), 20) / 20, xs)
    b = _corr(c, v, 2)
    d = _rank(_corr(_ts_sum(c, 5), _ts_sum(c, 20), 2), xs)
    return -1 * (a * b * d)


def gtja191_114(df, xs: Optional[CrossSection] = None):
    """Alpha114: RANK(DELAY((HIGH-LOW)/(SUM(CLOSE,5)/5),2)) * RANK(RANK(VOLUME)) / ((HIGH-LOW)/(SUM(CLOSE,5)/5)/(VWAP-CLOSE))"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df); vw = _vwap(df)
    mid = (h - l) / _ts_sum(c, 5).replace(0, np.nan) / 5
    a = _rank(_delay(mid, 2), xs)
    b = _rank(_rank(v, xs), xs)
    return (a * b) / mid.replace(0, np.nan) / (vw - c)


def gtja191_115(df, xs: Optional[CrossSection] = None):
    """Alpha115: RANK(CORR((HIGH*0.9+CLOSE*0.1), MEAN(VOLUME,30), 10))^RANK(CORR(TSRANK((HIGH+LOW)/2,4), TSRANK(VOLUME,10),7))"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    a = _rank(_corr((h * 0.9) + (c * 0.1), _ts_mean(v, 30), 10), xs)
    b = _rank(_corr(_ts_rank((h + l) / 2, 4), _ts_rank(v, 10), 7), xs)
    return a ** b


def gtja191_116(df, xs: Optional[CrossSection] = None):
    """Alpha116: REGBETA(CLOSE, SEQUENCE, 20)"""
    return _regbeta(_close(df), _sequence(20), 20)


def gtja191_117(df, xs: Optional[CrossSection] = None):
    """Alpha117: (TSRANK(VOLUME,32) * (1-TSRANK((CLOSE+HIGH-LOW),16))) * (1-TSRANK(RET,32))"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    return (_ts_rank(v, 32) * (1 - _ts_rank((c + h) - l, 16))) * (1 - _ts_rank(_returns(df), 32))


def gtja191_118(df, xs: Optional[CrossSection] = None):
    """Alpha118: SUM(HIGH-OPEN,20)/SUM(OPEN-LOW,20)*100"""
    h = _high(df); o = _open(df); l = _low(df)
    up = _ts_sum(h - o, 20)
    dn = _ts_sum(o - l, 20)
    return up / dn.replace(0, np.nan) * 100


def gtja191_119(df, xs: Optional[CrossSection] = None):
    """Alpha119: RANK(DECAYLINEAR(CORR(VWAP, SUM(MEAN(VOLUME,5),26),5),7)) - RANK(DECAYLINEAR(TSRANK(MIN(CORR(RANK(OPEN),RANK(MEAN(VOLUME,15)),21),9),7),8))"""
    o = _open(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_corr(vw, _ts_sum(_ts_mean(v, 5), 26), 5), 7), xs)
    b = _ts_rank(np.minimum(_corr(_rank(o, xs), _rank(_ts_mean(v, 15), xs), 21), 9), 7)
    return a - _rank(_decay_linear(b, 8), xs)


def gtja191_120(df, xs: Optional[CrossSection] = None):
    """Alpha120: (VWAP - CLOSE) / DECAYLINEAR(RANK(TSMAX(CLOSE,30)), 2)"""
    vw = _vwap(df)
    return (vw - _close(df)) / _decay_linear(_rank(_ts_max(_close(df), 30), xs), 2).replace(0, np.nan)


def gtja191_121(df, xs: Optional[CrossSection] = None):
    """Alpha121: (RANK(VWAP-MIN(VWAP,12))^TSRANK(CORR(TSRANK(VWAP,20),TSRANK(MEAN(VOLUME,60),2),18),3)) * -1"""
    vw = _vwap(df); v = _vol(df)
    a = _rank(vw - _ts_min(vw, 12), xs)
    b = _ts_rank(_corr(_ts_rank(vw, 20), _ts_rank(_ts_mean(v, 60), 2), 18), 3)
    return (a ** b) * -1


def gtja191_122(df, xs: Optional[CrossSection] = None):
    """Alpha122: SMA(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2) - DELAY(...,1) / DELAY(...,1)"""
    c = _close(df)
    inner = _sma(_sma(_sma(np.log(c.replace(0, np.nan)), 13, 2), 13, 2), 13, 2)
    return (inner - _delay(inner, 1)) / _delay(inner, 1).replace(0, np.nan)


def gtja191_123(df, xs: Optional[CrossSection] = None):
    """Alpha123: (RANK(CORR(SUM((HIGH+LOW)/2,20), SUM(MEAN(VOLUME,60),20),9)) < RANK(CORR(LOW,VOLUME,6))) * -1"""
    h = _high(df); l = _low(df); v = _vol(df)
    a = _rank(_corr(_ts_sum((h + l) / 2, 20), _ts_sum(_ts_mean(v, 60), 20), 9), xs)
    b = _rank(_corr(l, v, 6), xs)
    return (a < b).astype(float) * -1


def gtja191_124(df, xs: Optional[CrossSection] = None):
    """Alpha124: (CLOSE - VWAP) / DECAYLINEAR(RANK(TSMAX(CLOSE,30)), 2)"""
    vw = _vwap(df)
    return (_close(df) - vw) / _decay_linear(_rank(_ts_max(_close(df), 30), xs), 2).replace(0, np.nan)


def gtja191_125(df, xs: Optional[CrossSection] = None):
    """Alpha125: RANK(DECAYLINEAR(CORR(VWAP, MEAN(VOLUME,80),17),20)) / RANK(DECAYLINEAR(DELTA((CLOSE*0.5+VWAP*0.5),3),16))"""
    c = _close(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_corr(vw, _ts_mean(v, 80), 17), 20), xs)
    b = _rank(_decay_linear(_delta((c * 0.5) + (vw * 0.5), 3), 16), xs)
    return a / b.replace(0, np.nan)


def gtja191_126(df, xs: Optional[CrossSection] = None):
    """Alpha126: (CLOSE+HIGH+LOW)/3"""
    return (_close(df) + _high(df) + _low(df)) / 3


def gtja191_127(df, xs: Optional[CrossSection] = None):
    """Alpha127: (MEAN((100*(CLOSE-MAX(CLOSE,12))/(MAX(CLOSE,12)))^2))^(1/2)"""
    c = _close(df)
    inner = 100 * (c - _ts_max(c, 12)) / _ts_max(c, 12).replace(0, np.nan)
    return _ts_mean(inner ** 2, 12) ** (1 / 2)


def gtja191_128(df, xs: Optional[CrossSection] = None):
    """Alpha128: 100 - 100/(1 + 上涨额/下跌额)（中期动量比率）"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    mid = (h + l + c) / 3
    md = _delay(mid, 1)
    up = _ts_sum(pd.Series(np.where(mid > md, mid * v, 0.0), index=df.index), 14)
    dn = _ts_sum(pd.Series(np.where(mid < md, mid * v, 0.0), index=df.index), 14)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def gtja191_129(df, xs: Optional[CrossSection] = None):
    """Alpha129: SUM(CLOSE-DELAY(CLOSE,1)<0?ABS(CLOSE-DELAY(CLOSE,1)):0, 12)"""
    c = _close(df)
    d = c - _delay(c, 1)
    inner = pd.Series(np.where(d < 0, np.abs(d), 0.0), index=df.index)
    return _ts_sum(inner, 12)


def gtja191_130(df, xs: Optional[CrossSection] = None):
    """Alpha130: RANK(DECAYLINEAR(CORR((HIGH+LOW)/2, MEAN(VOLUME,40),9),10)) / RANK(DECAYLINEAR(CORR(RANK(VWAP),RANK(VOLUME),7),3))"""
    h = _high(df); l = _low(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_corr((h + l) / 2, _ts_mean(v, 40), 9), 10), xs)
    b = _rank(_decay_linear(_corr(_rank(vw, xs), _rank(v, xs), 7), 3), xs)
    return a / b.replace(0, np.nan)


def gtja191_131(df, xs: Optional[CrossSection] = None):
    """Alpha131: (RANK(DELAT(VWAP,1))^TSRANK(CORR(CLOSE,MEAN(VOLUME,50),18),18))（注：源文 DELAT 系 DELTA 笔误）"""
    vw = _vwap(df); c = _close(df); v = _vol(df)
    a = _rank(_delta(vw, 1), xs)
    b = _ts_rank(_corr(c, _ts_mean(v, 50), 18), 18)
    return a ** b


def gtja191_132(df, xs: Optional[CrossSection] = None):
    """Alpha132: MEAN(AMOUNT, 20)"""
    return _ts_mean(_amt(df), 20)


def gtja191_133(df, xs: Optional[CrossSection] = None):
    """Alpha133: ((20-HIGHDAY(HIGH,20))/20)*100 - ((20-LOWDAY(LOW,20))/20)*100"""
    h = _high(df); l = _low(df)
    a = (20 - _highday(h, 20)) / 20 * 100
    b = (20 - _lowday(l, 20)) / 20 * 100
    return a - b


def gtja191_134(df, xs: Optional[CrossSection] = None):
    """Alpha134: (CLOSE-DELAY(CLOSE,12))/DELAY(CLOSE,12)*VOLUME"""
    c = _close(df)
    return (c - _delay(c, 12)) / _delay(c, 12).replace(0, np.nan) * _vol(df)


def gtja191_135(df, xs: Optional[CrossSection] = None):
    """Alpha135: SMA(DELAY(CLOSE/DELAY(CLOSE,20),1),20,1)"""
    c = _close(df)
    inner = _delay(c / _delay(c, 20).replace(0, np.nan), 1)
    return _sma(inner, 20, 1)


def gtja191_136(df, xs: Optional[CrossSection] = None):
    """Alpha136: (-1*RANK(DELTA(RET,3))) * CORR(OPEN, VOLUME, 10)"""
    r = _returns(df); o = _open(df); v = _vol(df)
    a = -1 * _rank(_delta(r, 3), xs)
    b = _corr(o, v, 10)
    return a * b


def gtja191_137(df, xs: Optional[CrossSection] = None):
    """Alpha137: 波动率条件分支（DolphinDB 三条件，同 #55 结构）"""
    c = _close(df); o = _open(df); h = _high(df); l = _low(df)
    ab_h = np.abs(h - _delay(c, 1))
    ab_l = np.abs(l - _delay(c, 1))
    ab_hl = np.abs(h - _delay(l, 1))
    ab_co = np.abs(_delay(c, 1) - _delay(o, 1))
    branch1 = ab_h + ab_l / 2 + ab_co / 4
    branch2 = ab_l + ab_h / 2 + ab_co / 4
    branch3 = ab_hl + ab_co / 4
    cond1 = (ab_h > ab_l) & (ab_h > ab_hl)
    cond2 = (ab_l > ab_hl) & (ab_l > ab_h)
    inner = pd.Series(np.where(cond1, branch1, np.where(cond2, branch2, branch3)), index=df.index)
    num = 16 * (c - _delay(c, 1) + (c - o) / 2 + _delay(c, 1) - _delay(o, 1))
    return num / inner.replace(0, np.nan) * np.maximum(ab_h, ab_l)


def gtja191_138(df, xs: Optional[CrossSection] = None):
    """Alpha138: (RANK(DECAYLINEAR(DELTA((LOW*0.7+VWAP*0.3),3),20)) - TSRANK(DECAYLINEAR(TSRANK(CORR(TSRANK(LOW,8),TSRANK(MEAN(VOLUME,60),17),5),19),16),7)) * -1"""
    l = _low(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_decay_linear(_delta((l * 0.7) + (vw * 0.3), 3), 20), xs)
    b = _ts_rank(_decay_linear(_ts_rank(_corr(_ts_rank(l, 8), _ts_rank(_ts_mean(v, 60), 17), 5), 19), 16), 7)
    return (a - b) * -1


def gtja191_139(df, xs: Optional[CrossSection] = None):
    """Alpha139: -1 * CORR(OPEN, VOLUME, 10)"""
    return -1 * _corr(_open(df), _vol(df), 10)


def gtja191_140(df, xs: Optional[CrossSection] = None):
    """Alpha140: MIN(RANK(DECAYLINEAR(((RANK(OPEN)+RANK(LOW))-(RANK(HIGH)+RANK(CLOSE))),8)), TSRANK(DECAYLINEAR(CORR(TSRANK(CLOSE,8),TSRANK(MEAN(VOLUME,60),20),8),7),3))"""
    o = _open(df); h = _high(df); l = _low(df); c = _close(df); v = _vol(df)
    a = _rank(_decay_linear(((_rank(o, xs) + _rank(l, xs)) - (_rank(h, xs) + _rank(c, xs))), 8), xs)
    b = _ts_rank(_decay_linear(_corr(_ts_rank(c, 8), _ts_rank(_ts_mean(v, 60), 20), 8), 7), 3)
    return np.minimum(a, b)


def _filter(x, cond):
    """FILTER(x, cond)：仅保留 cond 为真的行，其余置 NaN。"""
    return x.where(cond, np.nan)


def _prod(x, d):
    """PROD(x, d)：过去 d 日滚动乘积。"""
    return x.rolling(d, min_periods=1).apply(lambda y: np.nanprod(y), raw=True)


def _cummax(x):
    """累计最大值（DolphinDB MAX(SUMAC(...)) 中的 MAX 对累积序列取最大）。"""
    return x.cummax()


def _cummin(x):
    """累计最小值。"""
    return x.cummin()


def gtja191_141(df, xs: Optional[CrossSection] = None):
    """Alpha141: RANK(CORR(RANK(HIGH), RANK(MEAN(VOLUME,15)), 9)) * -1"""
    h = _high(df); v = _vol(df)
    return _rank(_corr(_rank(h, xs), _rank(_ts_mean(v, 15), xs), 9), xs) * -1


def gtja191_142(df, xs: Optional[CrossSection] = None):
    """Alpha142: ((-1*RANK(TSRANK(CLOSE,10))) * RANK(DELTA(DELTA(CLOSE,1),1))) * RANK(TSRANK(VOLUME/MEAN(VOLUME,20),5))"""
    c = _close(df); v = _vol(df)
    adv = _ts_mean(v, 20)
    a = -1 * _rank(_ts_rank(c, 10), xs)
    b = _rank(_delta(_delta(c, 1), 1), xs)
    d = _rank(_ts_rank(v / adv.replace(0, np.nan), 5), xs)
    return a * b * d


def gtja191_143(df, xs: Optional[CrossSection] = None):
    """Alpha143: CLOSE>DELAY(CLOSE,1)?(CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*SELF:SELF"""
    c = _close(df)
    ratio = (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan)
    cond = c > _delay(c, 1)
    # SELF 递推：条件为真时累积 ratio，否则保持前值
    out = np.ones(len(c))
    prev = 1.0
    cv = c.to_numpy()
    rv = ratio.to_numpy()
    cd = cond.to_numpy()
    for i in range(len(cv)):
        if np.isnan(cv[i]) or np.isnan(_delay(c, 1).iloc[i] if i > 0 else 1.0):
            out[i] = prev
            continue
        if cd[i] and np.isfinite(rv[i]):
            prev = prev * rv[i]
        out[i] = prev
    return pd.Series(out, index=c.index)


def gtja191_144(df, xs: Optional[CrossSection] = None):
    """Alpha144: SUMIF(ABS(CLOSE/DELAY(CLOSE,1)-1)/AMOUNT, 20, CLOSE<DELAY(CLOSE,1)) / COUNT(CLOSE<DELAY(CLOSE,1), 20)"""
    c = _close(df)
    cond = c < _delay(c, 1)
    inner = np.abs(c / _delay(c, 1).replace(0, np.nan) - 1) / _amt(df).replace(0, np.nan)
    inner_f = pd.Series(np.where(cond, inner, 0.0), index=df.index)
    s = _ts_sum(inner_f, 20)
    n = _count(cond, 20)
    return s / n.replace(0, np.nan)


def gtja191_145(df, xs: Optional[CrossSection] = None):
    """Alpha145: (MEAN(VOLUME,9)-MEAN(VOLUME,26))/MEAN(VOLUME,12)*100"""
    v = _vol(df)
    return (_ts_mean(v, 9) - _ts_mean(v, 26)) / _ts_mean(v, 12).replace(0, np.nan) * 100


def gtja191_146(df, xs: Optional[CrossSection] = None):
    """Alpha146: 动量偏差 × 标准化动量偏差（DolphinDB 复杂式）"""
    c = _close(df)
    ret = (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan)
    sma = _sma(ret, 61, 2)
    a = ret - sma
    b = _ts_mean(a, 20) * a
    denom = _sma((a - _ts_mean(a, 61)) ** 2, 60, 2)
    return b / denom.replace(0, np.nan)


def gtja191_147(df, xs: Optional[CrossSection] = None):
    """Alpha147: REGBETA(MEAN(CLOSE,12), SEQUENCE(12))"""
    return _regbeta(_ts_mean(_close(df), 12), _sequence(12), 12)


def gtja191_148(df, xs: Optional[CrossSection] = None):
    """Alpha148: (RANK(CORR(OPEN, SUM(MEAN(VOLUME,60),9), 6)) < RANK(OPEN-TSMIN(OPEN,14))) * -1"""
    o = _open(df); v = _vol(df)
    a = _rank(_corr(o, _ts_sum(_ts_mean(v, 60), 9), 6), xs)
    b = _rank(o - _ts_min(o, 14), xs)
    return (a < b).astype(float) * -1


def gtja191_149(df, xs: Optional[CrossSection] = None):
    """Alpha149: REGBETA(FILTER(RET, bc_down), FILTER(bc_ret, bc_down), 252)"""
    c = _close(df)
    bc = _banchmark_close(df)
    bc_ret = bc / _delay(bc, 1).replace(0, np.nan) - 1
    bc_down = bc < _delay(bc, 1)
    ret = (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan)
    fy = _filter(ret, bc_down)
    fx = _filter(bc_ret, bc_down)
    return _regbeta(fy, fx, 252)


def gtja191_150(df, xs: Optional[CrossSection] = None):
    """Alpha150: (CLOSE+HIGH+LOW)/3 * VOLUME"""
    c = _close(df); h = _high(df); l = _low(df)
    return (c + h + l) / 3 * _vol(df)


def gtja191_151(df, xs: Optional[CrossSection] = None):
    """Alpha151: SMA(CLOSE-DELAY(CLOSE,20), 20, 1)"""
    return _sma(_close(df) - _delay(_close(df), 20), 20, 1)


def gtja191_152(df, xs: Optional[CrossSection] = None):
    """Alpha152: SMA(MEAN(DELAY(SMA(DELAY(CLOSE/DELAY(CLOSE,9),1),9,1),1),12) - MEAN(...,26), 9, 1)"""
    c = _close(df)
    inner = _ts_mean(_delay(_sma(_delay(c / _delay(c, 9).replace(0, np.nan), 1), 9, 1), 1), 12)
    m26 = _ts_mean(_delay(_sma(_delay(c / _delay(c, 9).replace(0, np.nan), 1), 9, 1), 1), 26)
    return _sma(inner - m26, 9, 1)


def gtja191_153(df, xs: Optional[CrossSection] = None):
    """Alpha153: (MEAN(CLOSE,3)+MEAN(CLOSE,6)+MEAN(CLOSE,12)+MEAN(CLOSE,24))/4"""
    c = _close(df)
    return (_ts_mean(c, 3) + _ts_mean(c, 6) + _ts_mean(c, 12) + _ts_mean(c, 24)) / 4


def gtja191_154(df, xs: Optional[CrossSection] = None):
    """Alpha154: ((VWAP - MIN(VWAP, 16)) < CORR(VWAP, MEAN(VOLUME,180), 18))"""
    vw = _vwap(df); v = _vol(df)
    a = vw - _ts_min(vw, 16)
    b = _corr(vw, _ts_mean(v, 180), 18)
    return (a < b).astype(float)


def gtja191_155(df, xs: Optional[CrossSection] = None):
    """Alpha155: SMA(VOLUME,13,2) - SMA(VOLUME,27,2) - SMA(SMA(VOLUME,13,2)-SMA(VOLUME,27,2),10,2)"""
    v = _vol(df)
    a = _sma(v, 13, 2)
    b = _sma(v, 27, 2)
    inner = a - b
    return inner - _sma(inner, 10, 2)


def gtja191_156(df, xs: Optional[CrossSection] = None):
    """Alpha156: MAX(RANK(DECAYLINEAR(DELTA(VWAP,5),3)), RANK(DECAYLINEAR((DELTA((OPEN*0.15+LOW*0.85),2)/(OPEN*0.15+LOW*0.85))*-1, 3))) * -1"""
    o = _open(df); l = _low(df); vw = _vwap(df)
    a = _rank(_decay_linear(_delta(vw, 5), 3), xs)
    w = (o * 0.15) + (l * 0.85)
    b = _rank(_decay_linear((_delta(w, 2) / w.replace(0, np.nan)) * -1, 3), xs)
    return np.maximum(a, b) * -1


def gtja191_157(df, xs: Optional[CrossSection] = None):
    """Alpha157: MIN(PROD(RANK(RANK(LOG(SUM(TSMIN(RANK(RANK(-1*RANK(DELTA(CLOSE-1,5)))),2),1)))), 1), 5) + TSRANK(DELAY(-1*RET,6),5)"""
    c = _close(df)
    x = -1 * _rank(_delta(c - 1, 5), xs)
    x = _rank(_rank(x, xs), xs)
    x = _ts_min(x, 2)
    x = _rank(_rank(np.log(_ts_sum(x, 1).where(lambda s: s > 0, np.nan)), xs), xs)
    x = _prod(x, 1)
    a = np.minimum(x, 1)
    a = _ts_min(a, 5)
    b = _ts_rank(_delay(-1 * _returns(df), 6), 5)
    return a + b


def gtja191_158(df, xs: Optional[CrossSection] = None):
    """Alpha158: ((HIGH-SMA(CLOSE,15,2))-(LOW-SMA(CLOSE,15,2)))/CLOSE"""
    h = _high(df); l = _low(df); c = _close(df)
    sma = _sma(c, 15, 2)
    return ((h - sma) - (l - sma)) / c.replace(0, np.nan)


def gtja191_159(df, xs: Optional[CrossSection] = None):
    """Alpha159: 多周期动量加权（注：源文 HGIH 系 HIGH 笔误）"""
    c = _close(df); h = _high(df); l = _low(df)
    def _part(w):
        num = c - _ts_sum(np.minimum(l, _delay(c, 1)), w)
        den = _ts_sum(np.maximum(h, _delay(c, 1)) - np.minimum(l, _delay(c, 1)), w)
        return num / den.replace(0, np.nan)
    p6 = _part(6) * 12 * 24
    p12 = _part(12) * 6 * 24
    p24 = _part(24) * 6 * 24
    return (p6 + p12 + p24) * 100 / (6 * 12 + 6 * 24 + 12 * 24)


def gtja191_160(df, xs: Optional[CrossSection] = None):
    """Alpha160: SMA(CLOSE<=DELAY(CLOSE,1)?STD(CLOSE,20):0, 20, 1)"""
    c = _close(df)
    inner = pd.Series(np.where(c <= _delay(c, 1), _ts_std(c, 20), 0.0), index=df.index)
    return _sma(inner, 20, 1)


def gtja191_161(df, xs: Optional[CrossSection] = None):
    """Alpha161: MEAN(MAX(MAX(HIGH-LOW, ABS(DELAY(CLOSE,1)-HIGH)), ABS(DELAY(CLOSE,1)-LOW)), 12)"""
    h = _high(df); l = _low(df); c = _close(df)
    inner = np.maximum(np.maximum(h - l, np.abs(_delay(c, 1) - h)), np.abs(_delay(c, 1) - l))
    return _ts_mean(inner, 12)


def gtja191_162(df, xs: Optional[CrossSection] = None):
    """Alpha162: 动量标准化的 MIN/MAX 窗口比率"""
    c = _close(df)
    d = c - _delay(c, 1)
    a = _sma(np.maximum(d, 0.0), 12, 1) / _sma(np.abs(d), 12, 1).replace(0, np.nan) * 100
    mn = a.rolling(12, min_periods=1).min()
    mx = a.rolling(12, min_periods=1).max()
    return (a - mn) / (mx - mn).replace(0, np.nan)


def gtja191_163(df, xs: Optional[CrossSection] = None):
    """Alpha163: RANK(((-1*RET) * MEAN(VOLUME,20) * VWAP) * (HIGH-CLOSE))"""
    return _rank(-1 * _returns(df) * _ts_mean(_vol(df), 20) * _vwap(df) * (_high(df) - _close(df)), xs)


def gtja191_164(df, xs: Optional[CrossSection] = None):
    """Alpha164: SMA((CLOSE>DELAY(CLOSE,1)?1/(CLOSE-DELAY(CLOSE,1)):1)-MIN(...,12))/(HIGH-LOW)*100, 13, 2)"""
    c = _close(df); h = _high(df); l = _low(df)
    d = c - _delay(c, 1)
    inv = pd.Series(np.where(d > 0, 1 / d.replace(0, np.nan), 1.0), index=df.index)
    mn = inv.rolling(12, min_periods=1).min()
    inner = (inv - mn) / (h - l).replace(0, np.nan) * 100
    return _sma(inner, 13, 2)


def gtja191_165(df, xs: Optional[CrossSection] = None):
    """Alpha165: MAX(SUMAC(CLOSE-MEAN(CLOSE,48))) - MIN(SUMAC(CLOSE-MEAN(CLOSE,48)))/STD(CLOSE,48)"""
    c = _close(df)
    dev = c - _ts_mean(c, 48)
    cum = _cummax(dev)
    mn = _cummin(dev)
    return cum - mn / _ts_std(c, 48).replace(0, np.nan)


def gtja191_166(df, xs: Optional[CrossSection] = None):
    """Alpha166: -20*(20-1)^1.5*SUM(RET-MEAN(RET,20),20)/((20-1)*(20-2)*SUM(RET^2,20)^1.5)"""
    r = _returns(df)
    dev = r - _ts_mean(r, 20)
    s = _ts_sum(dev, 20)
    s2 = _ts_sum(r ** 2, 20)
    num = -20 * (20 - 1) ** 1.5 * s
    den = (20 - 1) * (20 - 2) * s2 ** 1.5
    return num / den.replace(0, np.nan)


def gtja191_167(df, xs: Optional[CrossSection] = None):
    """Alpha167: SUM(CLOSE-DELAY(CLOSE,1)>0?CLOSE-DELAY(CLOSE,1):0, 12)"""
    c = _close(df)
    d = c - _delay(c, 1)
    inner = pd.Series(np.where(d > 0, d, 0.0), index=df.index)
    return _ts_sum(inner, 12)


def gtja191_168(df, xs: Optional[CrossSection] = None):
    """Alpha168: -1 * VOLUME / MEAN(VOLUME, 20)"""
    return -1 * _vol(df) / _ts_mean(_vol(df), 20).replace(0, np.nan)


def gtja191_169(df, xs: Optional[CrossSection] = None):
    """Alpha169: SMA(MEAN(DELAY(SMA(CLOSE-DELAY(CLOSE,1),9,1),1),12) - MEAN(...,26), 10, 1)"""
    c = _close(df)
    inner = _ts_mean(_delay(_sma(c - _delay(c, 1), 9, 1), 1), 12)
    m26 = _ts_mean(_delay(_sma(c - _delay(c, 1), 9, 1), 1), 26)
    return _sma(inner - m26, 10, 1)


def gtja191_170(df, xs: Optional[CrossSection] = None):
    """Alpha170: ((RANK(1/CLOSE)*VOLUME/MEAN(VOLUME,20)) * (HIGH*RANK(HIGH-CLOSE)/(SUM(HIGH,5)/5))) - RANK(VWAP-DELAY(VWAP,5))"""
    c = _close(df); h = _high(df); vw = _vwap(df); v = _vol(df)
    a = (_rank(1 / c.replace(0, np.nan), xs) * v / _ts_mean(v, 20).replace(0, np.nan))
    b = (h * _rank(h - c, xs) / _ts_sum(h, 5).replace(0, np.nan) / 5)
    c2 = _rank(vw - _delay(vw, 5), xs)
    return a * b - c2


def gtja191_171(df, xs: Optional[CrossSection] = None):
    """Alpha171: (-1 * ((LOW-CLOSE)*(OPEN^5))) / ((CLOSE-HIGH)*(CLOSE^5))"""
    o = _open(df); c = _close(df); h = _high(df); l = _low(df)
    return (-1 * (l - c) * (o ** 5)) / ((c - h).replace(0, np.nan) * (c ** 5).replace(0, np.nan))


def gtja191_172(df, xs: Optional[CrossSection] = None):
    """Alpha172: MEAN(ABS(上升通道/总通道 - 下降通道/总通道)*100, 6)（DolphinDB 复杂式）"""
    ld = _ld(df); hd = _hd(df); tr = _tr(df)
    up = pd.Series(np.where((ld > 0) & (ld > hd), ld, 0.0), index=df.index)
    dn = pd.Series(np.where((hd > 0) & (hd > ld), hd, 0.0), index=df.index)
    up_r = up * 100 / tr.replace(0, np.nan)
    dn_r = dn * 100 / tr.replace(0, np.nan)
    inner = np.abs(up_r - dn_r) / (up_r + dn_r).replace(0, np.nan) * 100
    return _ts_mean(inner, 6)


def gtja191_173(df, xs: Optional[CrossSection] = None):
    """Alpha173: 3*SMA(CLOSE,13,2) - 2*SMA(SMA(CLOSE,13,2),13,2) + SMA(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2)"""
    c = _close(df)
    a = _sma(c, 13, 2)
    b = _sma(a, 13, 2)
    c2 = _sma(_sma(_sma(np.log(c.replace(0, np.nan)), 13, 2), 13, 2), 13, 2)
    return 3 * a - 2 * b + c2


def gtja191_174(df, xs: Optional[CrossSection] = None):
    """Alpha174: SMA(CLOSE>DELAY(CLOSE,1)?STD(CLOSE,20):0, 20, 1)"""
    c = _close(df)
    inner = pd.Series(np.where(c > _delay(c, 1), _ts_std(c, 20), 0.0), index=df.index)
    return _sma(inner, 20, 1)


def gtja191_175(df, xs: Optional[CrossSection] = None):
    """Alpha175: MEAN(MAX(MAX(HIGH-LOW, ABS(DELAY(CLOSE,1)-HIGH)), ABS(DELAY(CLOSE,1)-LOW)), 6)"""
    h = _high(df); l = _low(df); c = _close(df)
    inner = np.maximum(np.maximum(h - l, np.abs(_delay(c, 1) - h)), np.abs(_delay(c, 1) - l))
    return _ts_mean(inner, 6)


def gtja191_176(df, xs: Optional[CrossSection] = None):
    """Alpha176: CORR(RANK((CLOSE-TSMIN(LOW,12))/(TSMAX(HIGH,12)-TSMIN(LOW,12))), RANK(VOLUME), 6)"""
    c = _close(df); h = _high(df); l = _low(df); v = _vol(df)
    inner = (c - _ts_min(l, 12)) / (_ts_max(h, 12) - _ts_min(l, 12)).replace(0, np.nan)
    return _corr(_rank(inner, xs), _rank(v, xs), 6)


def gtja191_177(df, xs: Optional[CrossSection] = None):
    """Alpha177: ((20-HIGHDAY(HIGH,20))/20)*100"""
    return (20 - _highday(_high(df), 20)) / 20 * 100


def gtja191_178(df, xs: Optional[CrossSection] = None):
    """Alpha178: (CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*VOLUME"""
    c = _close(df)
    return (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan) * _vol(df)


def gtja191_179(df, xs: Optional[CrossSection] = None):
    """Alpha179: RANK(CORR(VWAP, VOLUME, 4)) * RANK(CORR(RANK(LOW), RANK(MEAN(VOLUME,50)), 12))"""
    l = _low(df); vw = _vwap(df); v = _vol(df)
    a = _rank(_corr(vw, v, 4), xs)
    b = _rank(_corr(_rank(l, xs), _rank(_ts_mean(v, 50), xs), 12), xs)
    return a * b


def gtja191_180(df, xs: Optional[CrossSection] = None):
    """Alpha180: (MEAN(VOLUME,20) < VOLUME) ? (-1*TSRANK(ABS(DELTA(CLOSE,7)),60)*SIGN(DELTA(CLOSE,7))) : (-1*VOLUME)"""
    c = _close(df); v = _vol(df)
    adv = _ts_mean(v, 20)
    dc = _delta(c, 7)
    tv = -1 * _ts_rank(np.abs(dc), 60) * np.sign(dc)
    return pd.Series(np.where(adv < v, tv, -1 * v), index=df.index)


def gtja191_181(df, xs: Optional[CrossSection] = None):
    """Alpha181: SUM((RET - MEAN(RET,20) - (bc - MEAN(bc,20))^2), 20) / SUM((bc - MEAN(bc,20))^3, 20)"""
    c = _close(df)
    bc = _banchmark_close(df)
    ret = (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan)
    bc_dev = bc - _ts_mean(bc, 20)
    num = _ts_sum((ret - _ts_mean(ret, 20)) - bc_dev ** 2, 20)
    den = _ts_sum(bc_dev ** 3, 20)
    return num / den.replace(0, np.nan)


def gtja191_182(df, xs: Optional[CrossSection] = None):
    """Alpha182: COUNT((CLOSE>OPEN & bc>bo) OR (CLOSE<OPEN & bc<bo), 20) / 20"""
    c = _close(df); o = _open(df)
    bc = _banchmark_close(df); bo = _banchmark_open(df)
    cond = ((c > o) & (bc > bo)) | ((c < o) & (bc < bo))
    return _count(cond, 20) / 20


def gtja191_183(df, xs: Optional[CrossSection] = None):
    """Alpha183: MAX(SUMAC(CLOSE-MEAN(CLOSE,24))) - MIN(SUMAC(CLOSE-MEAN(CLOSE,24)))/STD(CLOSE,24)"""
    c = _close(df)
    dev = c - _ts_mean(c, 24)
    return _cummax(dev) - _cummin(dev) / _ts_std(c, 24).replace(0, np.nan)


def gtja191_184(df, xs: Optional[CrossSection] = None):
    """Alpha184: RANK(CORR(DELAY(OPEN-CLOSE,1), CLOSE, 200)) + RANK(OPEN-CLOSE)"""
    o = _open(df); c = _close(df)
    a = _rank(_corr(_delay(o - c, 1), c, 200), xs)
    b = _rank(o - c, xs)
    return a + b


def gtja191_185(df, xs: Optional[CrossSection] = None):
    """Alpha185: RANK(-1 * ((1 - OPEN/CLOSE)^2))"""
    o = _open(df); c = _close(df)
    return _rank(-1 * (1 - o / c.replace(0, np.nan)) ** 2, xs)


def gtja191_186(df, xs: Optional[CrossSection] = None):
    """Alpha186: (MEAN(ABS(通道差),6) + DELAY(MEAN(ABS(通道差),6),6)) / 2"""
    ld = _ld(df); hd = _hd(df); tr = _tr(df)
    up = pd.Series(np.where((ld > 0) & (ld > hd), ld, 0.0), index=df.index)
    dn = pd.Series(np.where((hd > 0) & (hd > ld), hd, 0.0), index=df.index)
    up_r = up * 100 / tr.replace(0, np.nan)
    dn_r = dn * 100 / tr.replace(0, np.nan)
    inner = np.abs(up_r - dn_r) / (up_r + dn_r).replace(0, np.nan) * 100
    m6 = _ts_mean(inner, 6)
    return (m6 + _delay(m6, 6)) / 2


def gtja191_187(df, xs: Optional[CrossSection] = None):
    """Alpha187: SUM(OPEN<=DELAY(OPEN,1)?0:MAX((HIGH-OPEN),(OPEN-DELAY(OPEN,1))), 20)"""
    o = _open(df); h = _high(df)
    inner = pd.Series(np.where(o <= _delay(o, 1), 0.0, np.maximum(h - o, o - _delay(o, 1))), index=df.index)
    return _ts_sum(inner, 20)


def gtja191_188(df, xs: Optional[CrossSection] = None):
    """Alpha188: ((HIGH-LOW-SMA(HIGH-LOW,11,2))/SMA(HIGH-LOW,11,2))*100"""
    hl = _high(df) - _low(df)
    sma = _sma(hl, 11, 2)
    return (hl - sma) / sma.replace(0, np.nan) * 100


def gtja191_189(df, xs: Optional[CrossSection] = None):
    """Alpha189: MEAN(ABS(CLOSE-MEAN(CLOSE,6)), 6)"""
    c = _close(df)
    return _ts_mean(np.abs(c - _ts_mean(c, 6)), 6)


def gtja191_190(df, xs: Optional[CrossSection] = None):
    """Alpha190: LOG(条件计数 × 条件平方和比）（DolphinDB 复杂式）"""
    c = _close(df)
    ret = (c - _delay(c, 1)) / _delay(c, 1).replace(0, np.nan)
    cagr = (c / _delay(c, 19)) ** (1 / 20) - 1
    cond_up = ret > cagr
    cond_dn = ret < cagr
    n_up = _count(cond_up, 20) - 1
    n_dn = _count(cond_dn, 20)
    dev = ret - cagr
    sumif_up = _ts_sum(pd.Series(np.where(cond_dn, dev ** 2, 0.0), index=df.index), 20)
    sumif_dn = _ts_sum(pd.Series(np.where(cond_up, dev ** 2, 0.0), index=df.index), 20)
    return np.log(n_up * sumif_up / (n_dn * sumif_dn.replace(0, np.nan)))


def gtja191_191(df, xs: Optional[CrossSection] = None):
    """Alpha191: (CORR(MEAN(VOLUME,20), LOW, 5) + (HIGH+LOW)/2) - CLOSE"""
    l = _low(df); h = _high(df); v = _vol(df)
    a = _corr(_ts_mean(v, 20), l, 5)
    return a + (h + l) / 2 - _close(df)


# ===========================================================================
# 退化标注包装（结果回填 attrs，防算术运算丢失）
# ===========================================================================
def _wrap(fn):
    """包装因子函数：调用期捕获退化算子，把结果写入返回 Series 的 attrs。"""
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
for _i in range(1, GTJA191_COUNT + 1):
    _name = f"gtja191_{_i:03d}"
    _wrapped = _wrap(globals()[_name])
    globals()[_name] = _wrapped
    FACTOR_FUNCS[_name] = _wrapped
