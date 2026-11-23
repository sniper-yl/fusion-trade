"""Alpha158 因子（158 个，Qlib 公式移植，MIT）。

来源
----
公式取自 `qlib.contrib.data.loader.Alpha158DL.get_feature_config()`（pyqlib 0.9.7，
MIT 许可），逐条原文见 `alpha158_expressions.py`。本项目**不依赖 pyqlib**，
不引入 qrun / MLflow；本模块是纯 pandas 实现。

算子口径（与 Qlib 对齐，详见 docs/alpha158_migration.md）
--------------------------------------------------------
* 滚动窗口统一 `min_periods=1`：Qlib 的 `Rolling` 即如此（`rolling(N, min_periods=1)`），
  因此窗口未满时也有值，早于窗口的历史不可得时才是 NaN；
* `Std` 用样本标准差（ddof=1），与 pandas `rolling().std()` 一致；
* `Rank` 用 `rolling(w).rank(pct=True)`（末值在窗口内的百分位，平均秩处理并列）；
* `IdxMax/IdxMin` 返回窗口内 1-based 位置（Qlib 的 `argmax()+1`）；
* `Slope/Rsquare/Resi` 为窗口内对 [0,1,…,n-1] 的 OLS；样本 <2 时 NaN；
* `Ref($close, n)` 结尾 `shift(n)`，n>0 为过去、n<0 为未来（label 用未来）。

命名规范：`alpha158_<组别>_<窗口>_<指标>`；无窗口的 K 线/价格类用 0。

⚠️ 独立口径域：本模块**不 import `src/indicators`**，两者口径不同（本模块
`min_periods=1`、窗口未满即有值；`src/indicators` 为 `min_periods=w`、窗口未满为 NaN），
且同名因子含义也不同（如 `alpha158_rolling_5_ma`=`Mean(close,5)/close` 比值，
而 `ma_5`=`close.rolling(5).mean()` 价格原值）。**禁止混用、禁止拼接、禁止跨族比大小**；
对照表见 `docs/alpha158_migration.md` §3.1。
"""

import numpy as np
import pandas as pd

WINDOWS = (5, 10, 20, 30, 60)


def _s(df, col):
    if col not in df.columns:
        raise KeyError(f"Alpha158 需要字段 {col!r}，实际列：{list(df.columns)[:12]}")
    return pd.Series(df[col].to_numpy(dtype=float), index=df.index)


def _ref(s, n):
    return s.shift(n)


def _ts_mean(s, w):
    return s.rolling(w, min_periods=1).mean()


def _ts_sum(s, w):
    return s.rolling(w, min_periods=1).sum()


def _ts_std(s, w):
    # ddof=1，与 Qlib Rolling("std") 一致
    return s.rolling(w, min_periods=1).std()


def _ts_max(s, w):
    return s.rolling(w, min_periods=1).max()


def _ts_min(s, w):
    return s.rolling(w, min_periods=1).min()


def _ts_quantile(s, w, q):
    return s.rolling(w, min_periods=1).quantile(q)


def _ts_rank(s, w):
    return s.rolling(w, min_periods=1).rank(pct=True)


def _ts_corr(a, b, w):
    return a.rolling(w, min_periods=1).corr(b)


def _slope_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    if den <= 0:
        return np.nan
    return float(((x - xm) * (y - y.mean())).sum() / den)


def _rsquare_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    ss_tot = ((y - y.mean()) ** 2).sum()
    if den <= 0 or ss_tot <= 0:
        return np.nan
    slope = ((x - xm) * (y - y.mean())).sum() / den
    pred = y.mean() + slope * (x - xm)
    ss_res = ((y - pred) ** 2).sum()
    return float(1.0 - ss_res / ss_tot)


def _resi_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    if den <= 0:
        return np.nan
    slope = ((x - xm) * (y - y.mean())).sum() / den
    pred = y.mean() + slope * (x - xm)
    return float(y[-1] - pred[-1])


def _ts_slope(s, w):
    return s.rolling(w, min_periods=1).apply(_slope_win, raw=True)


def _ts_rsquare(s, w):
    return s.rolling(w, min_periods=1).apply(_rsquare_win, raw=True)


def _ts_resi(s, w):
    return s.rolling(w, min_periods=1).apply(_resi_win, raw=True)


def _ts_idxmax(s, w):
    return s.rolling(w, min_periods=1).apply(
        lambda y: float(np.nanargmax(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _ts_idxmin(s, w):
    return s.rolling(w, min_periods=1).apply(
        lambda y: float(np.nanargmin(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _greater(a, b):
    return np.maximum(a, b)


# 模板里简称用 _gt/_lt（Greater/Less 的等价写法）
_gt = _greater


def _lt(a, b):
    return np.minimum(a, b)


def _log(a):
    return np.log(a)

# ---------------------------------------------------------------------------
# K 线形态（9）
# ---------------------------------------------------------------------------

def alpha158_kbar_0_kmid(df):
    """KMID: ($close-$open)/$open"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_c - _o) / _o

def alpha158_kbar_0_klen(df):
    """KLEN: ($high-$low)/$open"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_h - _l) / _o

def alpha158_kbar_0_kmid2(df):
    """KMID2: ($close-$open)/($high-$low+1e-12)"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_c - _o) / (_h - _l + 1e-12)

def alpha158_kbar_0_kup(df):
    """KUP: ($high-Greater($open, $close))/$open"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_h - _gt(_o, _c)) / _o

def alpha158_kbar_0_kup2(df):
    """KUP2: ($high-Greater($open, $close))/($high-$low+1e-12)"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_h - _gt(_o, _c)) / (_h - _l + 1e-12)

def alpha158_kbar_0_klow(df):
    """KLOW: (Less($open, $close)-$low)/$open"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_lt(_o, _c) - _l) / _o

def alpha158_kbar_0_klow2(df):
    """KLOW2: (Less($open, $close)-$low)/($high-$low+1e-12)"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (_lt(_o, _c) - _l) / (_h - _l + 1e-12)

def alpha158_kbar_0_ksft(df):
    """KSFT: (2*$close-$high-$low)/$open"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (2 * _c - _h - _l) / _o

def alpha158_kbar_0_ksft2(df):
    """KSFT2: (2*$close-$high-$low)/($high-$low+1e-12)"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return (2 * _c - _h - _l) / (_h - _l + 1e-12)

# ---------------------------------------------------------------------------
# 价格位置（4）
# ---------------------------------------------------------------------------

def alpha158_price_0_open(df):
    """OPEN0: $open/$close"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return _o / _c

def alpha158_price_0_high(df):
    """HIGH0: $high/$close"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return _h / _c

def alpha158_price_0_low(df):
    """LOW0: $low/$close"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    return _l / _c

def alpha158_price_0_vwap(df):
    """VWAP0: $vwap/$close"""
    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),
                       _s(df, "high"), _s(df, "low"))
    _vwap = _s(df, "vwap")
    return _vwap / _c

# ---------------------------------------------------------------------------
# 滚动统计 · 窗口 5（29）
# ---------------------------------------------------------------------------

def alpha158_rolling_5_roc(df):
    """ROC5: Ref($close, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ref(_c, 5) / _c

def alpha158_rolling_5_ma(df):
    """MA5: Mean($close, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_c, 5) / _c

def alpha158_rolling_5_std(df):
    """STD5: Std($close, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_c, 5) / _c

def alpha158_rolling_5_beta(df):
    """BETA5: Slope($close, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_slope(_c, 5) / _c

def alpha158_rolling_5_rsqr(df):
    """RSQR5: Rsquare($close, 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rsquare(_c, 5)

def alpha158_rolling_5_resi(df):
    """RESI5: Resi($close, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_resi(_c, 5) / _c

def alpha158_rolling_5_max(df):
    """MAX5: Max($high, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_max(_h, 5) / _c

def alpha158_rolling_5_min(df):
    """MIN5: Min($low, 5)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_min(_l, 5) / _c

def alpha158_rolling_5_qtlu(df):
    """QTLU5: Quantile($close, 5, 0.8)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 5, 0.8) / _c

def alpha158_rolling_5_qtld(df):
    """QTLD5: Quantile($close, 5, 0.2)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 5, 0.2) / _c

def alpha158_rolling_5_rank(df):
    """RANK5: Rank($close, 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rank(_c, 5)

def alpha158_rolling_5_rsv(df):
    """RSV5: ($close-Min($low, 5))/(Max($high, 5)-Min($low, 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_c - _ts_min(_l, 5)) / (_ts_max(_h, 5) - _ts_min(_l, 5) + 1e-12)

def alpha158_rolling_5_imax(df):
    """IMAX5: IdxMax($high, 5)/5"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmax(_h, 5) / 5

def alpha158_rolling_5_imin(df):
    """IMIN5: IdxMin($low, 5)/5"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmin(_l, 5) / 5

def alpha158_rolling_5_imxd(df):
    """IMXD5: (IdxMax($high, 5)-IdxMin($low, 5))/5"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_idxmax(_h, 5) - _ts_idxmin(_l, 5)) / 5

def alpha158_rolling_5_corr(df):
    """CORR5: Corr($close, Log($volume+1), 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c, _log(_v + 1), 5)

def alpha158_rolling_5_cord(df):
    """CORD5: Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), 5)

def alpha158_rolling_5_cntp(df):
    """CNTP5: Mean($close>Ref($close, 1), 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 5)

def alpha158_rolling_5_cntn(df):
    """CNTN5: Mean($close<Ref($close, 1), 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c < _ref(_c, 1)).astype(float), 5)

def alpha158_rolling_5_cntd(df):
    """CNTD5: Mean($close>Ref($close, 1), 5)-Mean($close<Ref($close, 1), 5)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 5) - _ts_mean((_c < _ref(_c, 1)).astype(float), 5)

def alpha158_rolling_5_sump(df):
    """SUMP5: Sum(Greater($close-Ref($close, 1), 0), 5)/(Sum(Abs($close-Ref($close, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_c - _ref(_c, 1), 0), 5) / (_ts_sum((_c - _ref(_c, 1)).abs(), 5) + 1e-12)

def alpha158_rolling_5_sumn(df):
    """SUMN5: Sum(Greater(Ref($close, 1)-$close, 0), 5)/(Sum(Abs($close-Ref($close, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_c, 1) - _c, 0), 5) / (_ts_sum((_c - _ref(_c, 1)).abs(), 5) + 1e-12)

def alpha158_rolling_5_sumd(df):
    """SUMD5: (Sum(Greater($close-Ref($close, 1), 0), 5)-Sum(Greater(Ref($close, 1)-$close, 0), 5))/(Sum(Abs($close-Ref($close, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_c - _ref(_c, 1), 0), 5) - _ts_sum(_greater(_ref(_c, 1) - _c, 0), 5)) / (_ts_sum((_c - _ref(_c, 1)).abs(), 5) + 1e-12)

def alpha158_rolling_5_vma(df):
    """VMA5: Mean($volume, 5)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_v, 5) / (_v + 1e-12)

def alpha158_rolling_5_vstd(df):
    """VSTD5: Std($volume, 5)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_v, 5) / (_v + 1e-12)

def alpha158_rolling_5_wvma(df):
    """WVMA5: Std(Abs($close/Ref($close, 1)-1)*$volume, 5)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std((_c / _ref(_c, 1) - 1).abs() * _v, 5) / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, 5) + 1e-12)

def alpha158_rolling_5_vsump(df):
    """VSUMP5: Sum(Greater($volume-Ref($volume, 1), 0), 5)/(Sum(Abs($volume-Ref($volume, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_v - _ref(_v, 1), 0), 5) / (_ts_sum((_v - _ref(_v, 1)).abs(), 5) + 1e-12)

def alpha158_rolling_5_vsumn(df):
    """VSUMN5: Sum(Greater(Ref($volume, 1)-$volume, 0), 5)/(Sum(Abs($volume-Ref($volume, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_v, 1) - _v, 0), 5) / (_ts_sum((_v - _ref(_v, 1)).abs(), 5) + 1e-12)

def alpha158_rolling_5_vsumd(df):
    """VSUMD5: (Sum(Greater($volume-Ref($volume, 1), 0), 5)-Sum(Greater(Ref($volume, 1)-$volume, 0), 5))/(Sum(Abs($volume-Ref($volume, 1)), 5)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_v - _ref(_v, 1), 0), 5) - _ts_sum(_greater(_ref(_v, 1) - _v, 0), 5)) / (_ts_sum((_v - _ref(_v, 1)).abs(), 5) + 1e-12)

# ---------------------------------------------------------------------------
# 滚动统计 · 窗口 10（29）
# ---------------------------------------------------------------------------

def alpha158_rolling_10_roc(df):
    """ROC10: Ref($close, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ref(_c, 10) / _c

def alpha158_rolling_10_ma(df):
    """MA10: Mean($close, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_c, 10) / _c

def alpha158_rolling_10_std(df):
    """STD10: Std($close, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_c, 10) / _c

def alpha158_rolling_10_beta(df):
    """BETA10: Slope($close, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_slope(_c, 10) / _c

def alpha158_rolling_10_rsqr(df):
    """RSQR10: Rsquare($close, 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rsquare(_c, 10)

def alpha158_rolling_10_resi(df):
    """RESI10: Resi($close, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_resi(_c, 10) / _c

def alpha158_rolling_10_max(df):
    """MAX10: Max($high, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_max(_h, 10) / _c

def alpha158_rolling_10_min(df):
    """MIN10: Min($low, 10)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_min(_l, 10) / _c

def alpha158_rolling_10_qtlu(df):
    """QTLU10: Quantile($close, 10, 0.8)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 10, 0.8) / _c

def alpha158_rolling_10_qtld(df):
    """QTLD10: Quantile($close, 10, 0.2)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 10, 0.2) / _c

def alpha158_rolling_10_rank(df):
    """RANK10: Rank($close, 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rank(_c, 10)

def alpha158_rolling_10_rsv(df):
    """RSV10: ($close-Min($low, 10))/(Max($high, 10)-Min($low, 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_c - _ts_min(_l, 10)) / (_ts_max(_h, 10) - _ts_min(_l, 10) + 1e-12)

def alpha158_rolling_10_imax(df):
    """IMAX10: IdxMax($high, 10)/10"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmax(_h, 10) / 10

def alpha158_rolling_10_imin(df):
    """IMIN10: IdxMin($low, 10)/10"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmin(_l, 10) / 10

def alpha158_rolling_10_imxd(df):
    """IMXD10: (IdxMax($high, 10)-IdxMin($low, 10))/10"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_idxmax(_h, 10) - _ts_idxmin(_l, 10)) / 10

def alpha158_rolling_10_corr(df):
    """CORR10: Corr($close, Log($volume+1), 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c, _log(_v + 1), 10)

def alpha158_rolling_10_cord(df):
    """CORD10: Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), 10)

def alpha158_rolling_10_cntp(df):
    """CNTP10: Mean($close>Ref($close, 1), 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 10)

def alpha158_rolling_10_cntn(df):
    """CNTN10: Mean($close<Ref($close, 1), 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c < _ref(_c, 1)).astype(float), 10)

def alpha158_rolling_10_cntd(df):
    """CNTD10: Mean($close>Ref($close, 1), 10)-Mean($close<Ref($close, 1), 10)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 10) - _ts_mean((_c < _ref(_c, 1)).astype(float), 10)

def alpha158_rolling_10_sump(df):
    """SUMP10: Sum(Greater($close-Ref($close, 1), 0), 10)/(Sum(Abs($close-Ref($close, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_c - _ref(_c, 1), 0), 10) / (_ts_sum((_c - _ref(_c, 1)).abs(), 10) + 1e-12)

def alpha158_rolling_10_sumn(df):
    """SUMN10: Sum(Greater(Ref($close, 1)-$close, 0), 10)/(Sum(Abs($close-Ref($close, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_c, 1) - _c, 0), 10) / (_ts_sum((_c - _ref(_c, 1)).abs(), 10) + 1e-12)

def alpha158_rolling_10_sumd(df):
    """SUMD10: (Sum(Greater($close-Ref($close, 1), 0), 10)-Sum(Greater(Ref($close, 1)-$close, 0), 10))/(Sum(Abs($close-Ref($close, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_c - _ref(_c, 1), 0), 10) - _ts_sum(_greater(_ref(_c, 1) - _c, 0), 10)) / (_ts_sum((_c - _ref(_c, 1)).abs(), 10) + 1e-12)

def alpha158_rolling_10_vma(df):
    """VMA10: Mean($volume, 10)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_v, 10) / (_v + 1e-12)

def alpha158_rolling_10_vstd(df):
    """VSTD10: Std($volume, 10)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_v, 10) / (_v + 1e-12)

def alpha158_rolling_10_wvma(df):
    """WVMA10: Std(Abs($close/Ref($close, 1)-1)*$volume, 10)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std((_c / _ref(_c, 1) - 1).abs() * _v, 10) / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, 10) + 1e-12)

def alpha158_rolling_10_vsump(df):
    """VSUMP10: Sum(Greater($volume-Ref($volume, 1), 0), 10)/(Sum(Abs($volume-Ref($volume, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_v - _ref(_v, 1), 0), 10) / (_ts_sum((_v - _ref(_v, 1)).abs(), 10) + 1e-12)

def alpha158_rolling_10_vsumn(df):
    """VSUMN10: Sum(Greater(Ref($volume, 1)-$volume, 0), 10)/(Sum(Abs($volume-Ref($volume, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_v, 1) - _v, 0), 10) / (_ts_sum((_v - _ref(_v, 1)).abs(), 10) + 1e-12)

def alpha158_rolling_10_vsumd(df):
    """VSUMD10: (Sum(Greater($volume-Ref($volume, 1), 0), 10)-Sum(Greater(Ref($volume, 1)-$volume, 0), 10))/(Sum(Abs($volume-Ref($volume, 1)), 10)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_v - _ref(_v, 1), 0), 10) - _ts_sum(_greater(_ref(_v, 1) - _v, 0), 10)) / (_ts_sum((_v - _ref(_v, 1)).abs(), 10) + 1e-12)

# ---------------------------------------------------------------------------
# 滚动统计 · 窗口 20（29）
# ---------------------------------------------------------------------------

def alpha158_rolling_20_roc(df):
    """ROC20: Ref($close, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ref(_c, 20) / _c

def alpha158_rolling_20_ma(df):
    """MA20: Mean($close, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_c, 20) / _c

def alpha158_rolling_20_std(df):
    """STD20: Std($close, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_c, 20) / _c

def alpha158_rolling_20_beta(df):
    """BETA20: Slope($close, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_slope(_c, 20) / _c

def alpha158_rolling_20_rsqr(df):
    """RSQR20: Rsquare($close, 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rsquare(_c, 20)

def alpha158_rolling_20_resi(df):
    """RESI20: Resi($close, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_resi(_c, 20) / _c

def alpha158_rolling_20_max(df):
    """MAX20: Max($high, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_max(_h, 20) / _c

def alpha158_rolling_20_min(df):
    """MIN20: Min($low, 20)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_min(_l, 20) / _c

def alpha158_rolling_20_qtlu(df):
    """QTLU20: Quantile($close, 20, 0.8)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 20, 0.8) / _c

def alpha158_rolling_20_qtld(df):
    """QTLD20: Quantile($close, 20, 0.2)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 20, 0.2) / _c

def alpha158_rolling_20_rank(df):
    """RANK20: Rank($close, 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rank(_c, 20)

def alpha158_rolling_20_rsv(df):
    """RSV20: ($close-Min($low, 20))/(Max($high, 20)-Min($low, 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_c - _ts_min(_l, 20)) / (_ts_max(_h, 20) - _ts_min(_l, 20) + 1e-12)

def alpha158_rolling_20_imax(df):
    """IMAX20: IdxMax($high, 20)/20"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmax(_h, 20) / 20

def alpha158_rolling_20_imin(df):
    """IMIN20: IdxMin($low, 20)/20"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmin(_l, 20) / 20

def alpha158_rolling_20_imxd(df):
    """IMXD20: (IdxMax($high, 20)-IdxMin($low, 20))/20"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_idxmax(_h, 20) - _ts_idxmin(_l, 20)) / 20

def alpha158_rolling_20_corr(df):
    """CORR20: Corr($close, Log($volume+1), 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c, _log(_v + 1), 20)

def alpha158_rolling_20_cord(df):
    """CORD20: Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), 20)

def alpha158_rolling_20_cntp(df):
    """CNTP20: Mean($close>Ref($close, 1), 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 20)

def alpha158_rolling_20_cntn(df):
    """CNTN20: Mean($close<Ref($close, 1), 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c < _ref(_c, 1)).astype(float), 20)

def alpha158_rolling_20_cntd(df):
    """CNTD20: Mean($close>Ref($close, 1), 20)-Mean($close<Ref($close, 1), 20)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 20) - _ts_mean((_c < _ref(_c, 1)).astype(float), 20)

def alpha158_rolling_20_sump(df):
    """SUMP20: Sum(Greater($close-Ref($close, 1), 0), 20)/(Sum(Abs($close-Ref($close, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_c - _ref(_c, 1), 0), 20) / (_ts_sum((_c - _ref(_c, 1)).abs(), 20) + 1e-12)

def alpha158_rolling_20_sumn(df):
    """SUMN20: Sum(Greater(Ref($close, 1)-$close, 0), 20)/(Sum(Abs($close-Ref($close, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_c, 1) - _c, 0), 20) / (_ts_sum((_c - _ref(_c, 1)).abs(), 20) + 1e-12)

def alpha158_rolling_20_sumd(df):
    """SUMD20: (Sum(Greater($close-Ref($close, 1), 0), 20)-Sum(Greater(Ref($close, 1)-$close, 0), 20))/(Sum(Abs($close-Ref($close, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_c - _ref(_c, 1), 0), 20) - _ts_sum(_greater(_ref(_c, 1) - _c, 0), 20)) / (_ts_sum((_c - _ref(_c, 1)).abs(), 20) + 1e-12)

def alpha158_rolling_20_vma(df):
    """VMA20: Mean($volume, 20)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_v, 20) / (_v + 1e-12)

def alpha158_rolling_20_vstd(df):
    """VSTD20: Std($volume, 20)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_v, 20) / (_v + 1e-12)

def alpha158_rolling_20_wvma(df):
    """WVMA20: Std(Abs($close/Ref($close, 1)-1)*$volume, 20)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std((_c / _ref(_c, 1) - 1).abs() * _v, 20) / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, 20) + 1e-12)

def alpha158_rolling_20_vsump(df):
    """VSUMP20: Sum(Greater($volume-Ref($volume, 1), 0), 20)/(Sum(Abs($volume-Ref($volume, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_v - _ref(_v, 1), 0), 20) / (_ts_sum((_v - _ref(_v, 1)).abs(), 20) + 1e-12)

def alpha158_rolling_20_vsumn(df):
    """VSUMN20: Sum(Greater(Ref($volume, 1)-$volume, 0), 20)/(Sum(Abs($volume-Ref($volume, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_v, 1) - _v, 0), 20) / (_ts_sum((_v - _ref(_v, 1)).abs(), 20) + 1e-12)

def alpha158_rolling_20_vsumd(df):
    """VSUMD20: (Sum(Greater($volume-Ref($volume, 1), 0), 20)-Sum(Greater(Ref($volume, 1)-$volume, 0), 20))/(Sum(Abs($volume-Ref($volume, 1)), 20)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_v - _ref(_v, 1), 0), 20) - _ts_sum(_greater(_ref(_v, 1) - _v, 0), 20)) / (_ts_sum((_v - _ref(_v, 1)).abs(), 20) + 1e-12)

# ---------------------------------------------------------------------------
# 滚动统计 · 窗口 30（29）
# ---------------------------------------------------------------------------

def alpha158_rolling_30_roc(df):
    """ROC30: Ref($close, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ref(_c, 30) / _c

def alpha158_rolling_30_ma(df):
    """MA30: Mean($close, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_c, 30) / _c

def alpha158_rolling_30_std(df):
    """STD30: Std($close, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_c, 30) / _c

def alpha158_rolling_30_beta(df):
    """BETA30: Slope($close, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_slope(_c, 30) / _c

def alpha158_rolling_30_rsqr(df):
    """RSQR30: Rsquare($close, 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rsquare(_c, 30)

def alpha158_rolling_30_resi(df):
    """RESI30: Resi($close, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_resi(_c, 30) / _c

def alpha158_rolling_30_max(df):
    """MAX30: Max($high, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_max(_h, 30) / _c

def alpha158_rolling_30_min(df):
    """MIN30: Min($low, 30)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_min(_l, 30) / _c

def alpha158_rolling_30_qtlu(df):
    """QTLU30: Quantile($close, 30, 0.8)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 30, 0.8) / _c

def alpha158_rolling_30_qtld(df):
    """QTLD30: Quantile($close, 30, 0.2)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 30, 0.2) / _c

def alpha158_rolling_30_rank(df):
    """RANK30: Rank($close, 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rank(_c, 30)

def alpha158_rolling_30_rsv(df):
    """RSV30: ($close-Min($low, 30))/(Max($high, 30)-Min($low, 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_c - _ts_min(_l, 30)) / (_ts_max(_h, 30) - _ts_min(_l, 30) + 1e-12)

def alpha158_rolling_30_imax(df):
    """IMAX30: IdxMax($high, 30)/30"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmax(_h, 30) / 30

def alpha158_rolling_30_imin(df):
    """IMIN30: IdxMin($low, 30)/30"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmin(_l, 30) / 30

def alpha158_rolling_30_imxd(df):
    """IMXD30: (IdxMax($high, 30)-IdxMin($low, 30))/30"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_idxmax(_h, 30) - _ts_idxmin(_l, 30)) / 30

def alpha158_rolling_30_corr(df):
    """CORR30: Corr($close, Log($volume+1), 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c, _log(_v + 1), 30)

def alpha158_rolling_30_cord(df):
    """CORD30: Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), 30)

def alpha158_rolling_30_cntp(df):
    """CNTP30: Mean($close>Ref($close, 1), 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 30)

def alpha158_rolling_30_cntn(df):
    """CNTN30: Mean($close<Ref($close, 1), 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c < _ref(_c, 1)).astype(float), 30)

def alpha158_rolling_30_cntd(df):
    """CNTD30: Mean($close>Ref($close, 1), 30)-Mean($close<Ref($close, 1), 30)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 30) - _ts_mean((_c < _ref(_c, 1)).astype(float), 30)

def alpha158_rolling_30_sump(df):
    """SUMP30: Sum(Greater($close-Ref($close, 1), 0), 30)/(Sum(Abs($close-Ref($close, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_c - _ref(_c, 1), 0), 30) / (_ts_sum((_c - _ref(_c, 1)).abs(), 30) + 1e-12)

def alpha158_rolling_30_sumn(df):
    """SUMN30: Sum(Greater(Ref($close, 1)-$close, 0), 30)/(Sum(Abs($close-Ref($close, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_c, 1) - _c, 0), 30) / (_ts_sum((_c - _ref(_c, 1)).abs(), 30) + 1e-12)

def alpha158_rolling_30_sumd(df):
    """SUMD30: (Sum(Greater($close-Ref($close, 1), 0), 30)-Sum(Greater(Ref($close, 1)-$close, 0), 30))/(Sum(Abs($close-Ref($close, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_c - _ref(_c, 1), 0), 30) - _ts_sum(_greater(_ref(_c, 1) - _c, 0), 30)) / (_ts_sum((_c - _ref(_c, 1)).abs(), 30) + 1e-12)

def alpha158_rolling_30_vma(df):
    """VMA30: Mean($volume, 30)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_v, 30) / (_v + 1e-12)

def alpha158_rolling_30_vstd(df):
    """VSTD30: Std($volume, 30)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_v, 30) / (_v + 1e-12)

def alpha158_rolling_30_wvma(df):
    """WVMA30: Std(Abs($close/Ref($close, 1)-1)*$volume, 30)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std((_c / _ref(_c, 1) - 1).abs() * _v, 30) / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, 30) + 1e-12)

def alpha158_rolling_30_vsump(df):
    """VSUMP30: Sum(Greater($volume-Ref($volume, 1), 0), 30)/(Sum(Abs($volume-Ref($volume, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_v - _ref(_v, 1), 0), 30) / (_ts_sum((_v - _ref(_v, 1)).abs(), 30) + 1e-12)

def alpha158_rolling_30_vsumn(df):
    """VSUMN30: Sum(Greater(Ref($volume, 1)-$volume, 0), 30)/(Sum(Abs($volume-Ref($volume, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_v, 1) - _v, 0), 30) / (_ts_sum((_v - _ref(_v, 1)).abs(), 30) + 1e-12)

def alpha158_rolling_30_vsumd(df):
    """VSUMD30: (Sum(Greater($volume-Ref($volume, 1), 0), 30)-Sum(Greater(Ref($volume, 1)-$volume, 0), 30))/(Sum(Abs($volume-Ref($volume, 1)), 30)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_v - _ref(_v, 1), 0), 30) - _ts_sum(_greater(_ref(_v, 1) - _v, 0), 30)) / (_ts_sum((_v - _ref(_v, 1)).abs(), 30) + 1e-12)

# ---------------------------------------------------------------------------
# 滚动统计 · 窗口 60（29）
# ---------------------------------------------------------------------------

def alpha158_rolling_60_roc(df):
    """ROC60: Ref($close, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ref(_c, 60) / _c

def alpha158_rolling_60_ma(df):
    """MA60: Mean($close, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_c, 60) / _c

def alpha158_rolling_60_std(df):
    """STD60: Std($close, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_c, 60) / _c

def alpha158_rolling_60_beta(df):
    """BETA60: Slope($close, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_slope(_c, 60) / _c

def alpha158_rolling_60_rsqr(df):
    """RSQR60: Rsquare($close, 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rsquare(_c, 60)

def alpha158_rolling_60_resi(df):
    """RESI60: Resi($close, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_resi(_c, 60) / _c

def alpha158_rolling_60_max(df):
    """MAX60: Max($high, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_max(_h, 60) / _c

def alpha158_rolling_60_min(df):
    """MIN60: Min($low, 60)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_min(_l, 60) / _c

def alpha158_rolling_60_qtlu(df):
    """QTLU60: Quantile($close, 60, 0.8)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 60, 0.8) / _c

def alpha158_rolling_60_qtld(df):
    """QTLD60: Quantile($close, 60, 0.2)/$close"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_quantile(_c, 60, 0.2) / _c

def alpha158_rolling_60_rank(df):
    """RANK60: Rank($close, 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_rank(_c, 60)

def alpha158_rolling_60_rsv(df):
    """RSV60: ($close-Min($low, 60))/(Max($high, 60)-Min($low, 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_c - _ts_min(_l, 60)) / (_ts_max(_h, 60) - _ts_min(_l, 60) + 1e-12)

def alpha158_rolling_60_imax(df):
    """IMAX60: IdxMax($high, 60)/60"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmax(_h, 60) / 60

def alpha158_rolling_60_imin(df):
    """IMIN60: IdxMin($low, 60)/60"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_idxmin(_l, 60) / 60

def alpha158_rolling_60_imxd(df):
    """IMXD60: (IdxMax($high, 60)-IdxMin($low, 60))/60"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_idxmax(_h, 60) - _ts_idxmin(_l, 60)) / 60

def alpha158_rolling_60_corr(df):
    """CORR60: Corr($close, Log($volume+1), 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c, _log(_v + 1), 60)

def alpha158_rolling_60_cord(df):
    """CORD60: Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), 60)

def alpha158_rolling_60_cntp(df):
    """CNTP60: Mean($close>Ref($close, 1), 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 60)

def alpha158_rolling_60_cntn(df):
    """CNTN60: Mean($close<Ref($close, 1), 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c < _ref(_c, 1)).astype(float), 60)

def alpha158_rolling_60_cntd(df):
    """CNTD60: Mean($close>Ref($close, 1), 60)-Mean($close<Ref($close, 1), 60)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean((_c > _ref(_c, 1)).astype(float), 60) - _ts_mean((_c < _ref(_c, 1)).astype(float), 60)

def alpha158_rolling_60_sump(df):
    """SUMP60: Sum(Greater($close-Ref($close, 1), 0), 60)/(Sum(Abs($close-Ref($close, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_c - _ref(_c, 1), 0), 60) / (_ts_sum((_c - _ref(_c, 1)).abs(), 60) + 1e-12)

def alpha158_rolling_60_sumn(df):
    """SUMN60: Sum(Greater(Ref($close, 1)-$close, 0), 60)/(Sum(Abs($close-Ref($close, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_c, 1) - _c, 0), 60) / (_ts_sum((_c - _ref(_c, 1)).abs(), 60) + 1e-12)

def alpha158_rolling_60_sumd(df):
    """SUMD60: (Sum(Greater($close-Ref($close, 1), 0), 60)-Sum(Greater(Ref($close, 1)-$close, 0), 60))/(Sum(Abs($close-Ref($close, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_c - _ref(_c, 1), 0), 60) - _ts_sum(_greater(_ref(_c, 1) - _c, 0), 60)) / (_ts_sum((_c - _ref(_c, 1)).abs(), 60) + 1e-12)

def alpha158_rolling_60_vma(df):
    """VMA60: Mean($volume, 60)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_mean(_v, 60) / (_v + 1e-12)

def alpha158_rolling_60_vstd(df):
    """VSTD60: Std($volume, 60)/($volume+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std(_v, 60) / (_v + 1e-12)

def alpha158_rolling_60_wvma(df):
    """WVMA60: Std(Abs($close/Ref($close, 1)-1)*$volume, 60)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_std((_c / _ref(_c, 1) - 1).abs() * _v, 60) / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, 60) + 1e-12)

def alpha158_rolling_60_vsump(df):
    """VSUMP60: Sum(Greater($volume-Ref($volume, 1), 0), 60)/(Sum(Abs($volume-Ref($volume, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_v - _ref(_v, 1), 0), 60) / (_ts_sum((_v - _ref(_v, 1)).abs(), 60) + 1e-12)

def alpha158_rolling_60_vsumn(df):
    """VSUMN60: Sum(Greater(Ref($volume, 1)-$volume, 0), 60)/(Sum(Abs($volume-Ref($volume, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return _ts_sum(_greater(_ref(_v, 1) - _v, 0), 60) / (_ts_sum((_v - _ref(_v, 1)).abs(), 60) + 1e-12)

def alpha158_rolling_60_vsumd(df):
    """VSUMD60: (Sum(Greater($volume-Ref($volume, 1), 0), 60)-Sum(Greater(Ref($volume, 1)-$volume, 0), 60))/(Sum(Abs($volume-Ref($volume, 1)), 60)+1e-12)"""
    _c, _v = _s(df, "close"), _s(df, "volume")
    _h, _l = _s(df, "high"), _s(df, "low")
    return (_ts_sum(_greater(_v - _ref(_v, 1), 0), 60) - _ts_sum(_greater(_ref(_v, 1) - _v, 0), 60)) / (_ts_sum((_v - _ref(_v, 1)).abs(), 60) + 1e-12)

FACTOR_FUNCS = {
    "alpha158_kbar_0_kmid": alpha158_kbar_0_kmid,
    "alpha158_kbar_0_klen": alpha158_kbar_0_klen,
    "alpha158_kbar_0_kmid2": alpha158_kbar_0_kmid2,
    "alpha158_kbar_0_kup": alpha158_kbar_0_kup,
    "alpha158_kbar_0_kup2": alpha158_kbar_0_kup2,
    "alpha158_kbar_0_klow": alpha158_kbar_0_klow,
    "alpha158_kbar_0_klow2": alpha158_kbar_0_klow2,
    "alpha158_kbar_0_ksft": alpha158_kbar_0_ksft,
    "alpha158_kbar_0_ksft2": alpha158_kbar_0_ksft2,
    "alpha158_price_0_open": alpha158_price_0_open,
    "alpha158_price_0_high": alpha158_price_0_high,
    "alpha158_price_0_low": alpha158_price_0_low,
    "alpha158_price_0_vwap": alpha158_price_0_vwap,
    "alpha158_rolling_5_roc": alpha158_rolling_5_roc,
    "alpha158_rolling_10_roc": alpha158_rolling_10_roc,
    "alpha158_rolling_20_roc": alpha158_rolling_20_roc,
    "alpha158_rolling_30_roc": alpha158_rolling_30_roc,
    "alpha158_rolling_60_roc": alpha158_rolling_60_roc,
    "alpha158_rolling_5_ma": alpha158_rolling_5_ma,
    "alpha158_rolling_10_ma": alpha158_rolling_10_ma,
    "alpha158_rolling_20_ma": alpha158_rolling_20_ma,
    "alpha158_rolling_30_ma": alpha158_rolling_30_ma,
    "alpha158_rolling_60_ma": alpha158_rolling_60_ma,
    "alpha158_rolling_5_std": alpha158_rolling_5_std,
    "alpha158_rolling_10_std": alpha158_rolling_10_std,
    "alpha158_rolling_20_std": alpha158_rolling_20_std,
    "alpha158_rolling_30_std": alpha158_rolling_30_std,
    "alpha158_rolling_60_std": alpha158_rolling_60_std,
    "alpha158_rolling_5_beta": alpha158_rolling_5_beta,
    "alpha158_rolling_10_beta": alpha158_rolling_10_beta,
    "alpha158_rolling_20_beta": alpha158_rolling_20_beta,
    "alpha158_rolling_30_beta": alpha158_rolling_30_beta,
    "alpha158_rolling_60_beta": alpha158_rolling_60_beta,
    "alpha158_rolling_5_rsqr": alpha158_rolling_5_rsqr,
    "alpha158_rolling_10_rsqr": alpha158_rolling_10_rsqr,
    "alpha158_rolling_20_rsqr": alpha158_rolling_20_rsqr,
    "alpha158_rolling_30_rsqr": alpha158_rolling_30_rsqr,
    "alpha158_rolling_60_rsqr": alpha158_rolling_60_rsqr,
    "alpha158_rolling_5_resi": alpha158_rolling_5_resi,
    "alpha158_rolling_10_resi": alpha158_rolling_10_resi,
    "alpha158_rolling_20_resi": alpha158_rolling_20_resi,
    "alpha158_rolling_30_resi": alpha158_rolling_30_resi,
    "alpha158_rolling_60_resi": alpha158_rolling_60_resi,
    "alpha158_rolling_5_max": alpha158_rolling_5_max,
    "alpha158_rolling_10_max": alpha158_rolling_10_max,
    "alpha158_rolling_20_max": alpha158_rolling_20_max,
    "alpha158_rolling_30_max": alpha158_rolling_30_max,
    "alpha158_rolling_60_max": alpha158_rolling_60_max,
    "alpha158_rolling_5_min": alpha158_rolling_5_min,
    "alpha158_rolling_10_min": alpha158_rolling_10_min,
    "alpha158_rolling_20_min": alpha158_rolling_20_min,
    "alpha158_rolling_30_min": alpha158_rolling_30_min,
    "alpha158_rolling_60_min": alpha158_rolling_60_min,
    "alpha158_rolling_5_qtlu": alpha158_rolling_5_qtlu,
    "alpha158_rolling_10_qtlu": alpha158_rolling_10_qtlu,
    "alpha158_rolling_20_qtlu": alpha158_rolling_20_qtlu,
    "alpha158_rolling_30_qtlu": alpha158_rolling_30_qtlu,
    "alpha158_rolling_60_qtlu": alpha158_rolling_60_qtlu,
    "alpha158_rolling_5_qtld": alpha158_rolling_5_qtld,
    "alpha158_rolling_10_qtld": alpha158_rolling_10_qtld,
    "alpha158_rolling_20_qtld": alpha158_rolling_20_qtld,
    "alpha158_rolling_30_qtld": alpha158_rolling_30_qtld,
    "alpha158_rolling_60_qtld": alpha158_rolling_60_qtld,
    "alpha158_rolling_5_rank": alpha158_rolling_5_rank,
    "alpha158_rolling_10_rank": alpha158_rolling_10_rank,
    "alpha158_rolling_20_rank": alpha158_rolling_20_rank,
    "alpha158_rolling_30_rank": alpha158_rolling_30_rank,
    "alpha158_rolling_60_rank": alpha158_rolling_60_rank,
    "alpha158_rolling_5_rsv": alpha158_rolling_5_rsv,
    "alpha158_rolling_10_rsv": alpha158_rolling_10_rsv,
    "alpha158_rolling_20_rsv": alpha158_rolling_20_rsv,
    "alpha158_rolling_30_rsv": alpha158_rolling_30_rsv,
    "alpha158_rolling_60_rsv": alpha158_rolling_60_rsv,
    "alpha158_rolling_5_imax": alpha158_rolling_5_imax,
    "alpha158_rolling_10_imax": alpha158_rolling_10_imax,
    "alpha158_rolling_20_imax": alpha158_rolling_20_imax,
    "alpha158_rolling_30_imax": alpha158_rolling_30_imax,
    "alpha158_rolling_60_imax": alpha158_rolling_60_imax,
    "alpha158_rolling_5_imin": alpha158_rolling_5_imin,
    "alpha158_rolling_10_imin": alpha158_rolling_10_imin,
    "alpha158_rolling_20_imin": alpha158_rolling_20_imin,
    "alpha158_rolling_30_imin": alpha158_rolling_30_imin,
    "alpha158_rolling_60_imin": alpha158_rolling_60_imin,
    "alpha158_rolling_5_imxd": alpha158_rolling_5_imxd,
    "alpha158_rolling_10_imxd": alpha158_rolling_10_imxd,
    "alpha158_rolling_20_imxd": alpha158_rolling_20_imxd,
    "alpha158_rolling_30_imxd": alpha158_rolling_30_imxd,
    "alpha158_rolling_60_imxd": alpha158_rolling_60_imxd,
    "alpha158_rolling_5_corr": alpha158_rolling_5_corr,
    "alpha158_rolling_10_corr": alpha158_rolling_10_corr,
    "alpha158_rolling_20_corr": alpha158_rolling_20_corr,
    "alpha158_rolling_30_corr": alpha158_rolling_30_corr,
    "alpha158_rolling_60_corr": alpha158_rolling_60_corr,
    "alpha158_rolling_5_cord": alpha158_rolling_5_cord,
    "alpha158_rolling_10_cord": alpha158_rolling_10_cord,
    "alpha158_rolling_20_cord": alpha158_rolling_20_cord,
    "alpha158_rolling_30_cord": alpha158_rolling_30_cord,
    "alpha158_rolling_60_cord": alpha158_rolling_60_cord,
    "alpha158_rolling_5_cntp": alpha158_rolling_5_cntp,
    "alpha158_rolling_10_cntp": alpha158_rolling_10_cntp,
    "alpha158_rolling_20_cntp": alpha158_rolling_20_cntp,
    "alpha158_rolling_30_cntp": alpha158_rolling_30_cntp,
    "alpha158_rolling_60_cntp": alpha158_rolling_60_cntp,
    "alpha158_rolling_5_cntn": alpha158_rolling_5_cntn,
    "alpha158_rolling_10_cntn": alpha158_rolling_10_cntn,
    "alpha158_rolling_20_cntn": alpha158_rolling_20_cntn,
    "alpha158_rolling_30_cntn": alpha158_rolling_30_cntn,
    "alpha158_rolling_60_cntn": alpha158_rolling_60_cntn,
    "alpha158_rolling_5_cntd": alpha158_rolling_5_cntd,
    "alpha158_rolling_10_cntd": alpha158_rolling_10_cntd,
    "alpha158_rolling_20_cntd": alpha158_rolling_20_cntd,
    "alpha158_rolling_30_cntd": alpha158_rolling_30_cntd,
    "alpha158_rolling_60_cntd": alpha158_rolling_60_cntd,
    "alpha158_rolling_5_sump": alpha158_rolling_5_sump,
    "alpha158_rolling_10_sump": alpha158_rolling_10_sump,
    "alpha158_rolling_20_sump": alpha158_rolling_20_sump,
    "alpha158_rolling_30_sump": alpha158_rolling_30_sump,
    "alpha158_rolling_60_sump": alpha158_rolling_60_sump,
    "alpha158_rolling_5_sumn": alpha158_rolling_5_sumn,
    "alpha158_rolling_10_sumn": alpha158_rolling_10_sumn,
    "alpha158_rolling_20_sumn": alpha158_rolling_20_sumn,
    "alpha158_rolling_30_sumn": alpha158_rolling_30_sumn,
    "alpha158_rolling_60_sumn": alpha158_rolling_60_sumn,
    "alpha158_rolling_5_sumd": alpha158_rolling_5_sumd,
    "alpha158_rolling_10_sumd": alpha158_rolling_10_sumd,
    "alpha158_rolling_20_sumd": alpha158_rolling_20_sumd,
    "alpha158_rolling_30_sumd": alpha158_rolling_30_sumd,
    "alpha158_rolling_60_sumd": alpha158_rolling_60_sumd,
    "alpha158_rolling_5_vma": alpha158_rolling_5_vma,
    "alpha158_rolling_10_vma": alpha158_rolling_10_vma,
    "alpha158_rolling_20_vma": alpha158_rolling_20_vma,
    "alpha158_rolling_30_vma": alpha158_rolling_30_vma,
    "alpha158_rolling_60_vma": alpha158_rolling_60_vma,
    "alpha158_rolling_5_vstd": alpha158_rolling_5_vstd,
    "alpha158_rolling_10_vstd": alpha158_rolling_10_vstd,
    "alpha158_rolling_20_vstd": alpha158_rolling_20_vstd,
    "alpha158_rolling_30_vstd": alpha158_rolling_30_vstd,
    "alpha158_rolling_60_vstd": alpha158_rolling_60_vstd,
    "alpha158_rolling_5_wvma": alpha158_rolling_5_wvma,
    "alpha158_rolling_10_wvma": alpha158_rolling_10_wvma,
    "alpha158_rolling_20_wvma": alpha158_rolling_20_wvma,
    "alpha158_rolling_30_wvma": alpha158_rolling_30_wvma,
    "alpha158_rolling_60_wvma": alpha158_rolling_60_wvma,
    "alpha158_rolling_5_vsump": alpha158_rolling_5_vsump,
    "alpha158_rolling_10_vsump": alpha158_rolling_10_vsump,
    "alpha158_rolling_20_vsump": alpha158_rolling_20_vsump,
    "alpha158_rolling_30_vsump": alpha158_rolling_30_vsump,
    "alpha158_rolling_60_vsump": alpha158_rolling_60_vsump,
    "alpha158_rolling_5_vsumn": alpha158_rolling_5_vsumn,
    "alpha158_rolling_10_vsumn": alpha158_rolling_10_vsumn,
    "alpha158_rolling_20_vsumn": alpha158_rolling_20_vsumn,
    "alpha158_rolling_30_vsumn": alpha158_rolling_30_vsumn,
    "alpha158_rolling_60_vsumn": alpha158_rolling_60_vsumn,
    "alpha158_rolling_5_vsumd": alpha158_rolling_5_vsumd,
    "alpha158_rolling_10_vsumd": alpha158_rolling_10_vsumd,
    "alpha158_rolling_20_vsumd": alpha158_rolling_20_vsumd,
    "alpha158_rolling_30_vsumd": alpha158_rolling_30_vsumd,
    "alpha158_rolling_60_vsumd": alpha158_rolling_60_vsumd,
}

ALPHA158_COUNT = len(FACTOR_FUNCS)


def compute_all(df):
    """一次算完 158 个因子，返回 {factor_id: Series}（键与 alpha158_expressions 一致）。"""
    return {name: fn(df) for name, fn in FACTOR_FUNCS.items()}


def compute_one(name, df):
    """按名取单个因子（供注册表/研究脚本按需调用）。"""
    if name not in FACTOR_FUNCS:
        raise KeyError(f"未知 Alpha158 因子：{name}")
    return FACTOR_FUNCS[name](df)


LABEL_EXPRESSION = "Ref($close, -2)/Ref($close, -1) - 1"


def alpha158_label(df):
    """Alpha158 label【照搬】：close[t+2]/close[t+1]-1。

    语义：T+1 收盘成交、T+2 结算（与现有 5 日前瞻口径不同，仅并行对照，不改用）。
    """
    c = _s(df, "close")
    return c.shift(-2) / c.shift(-1) - 1.0
