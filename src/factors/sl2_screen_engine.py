#!/usr/bin/env python3
"""SL-2 段 3 A2 全量 IS 过筛引擎（SL-DEV-070）。

只由 `scripts/sldev069_panel_screen.py::screen` 调用，不外挂一次性脚本。
口径全部沿用 069.4（R11 SL-QA-168 PASS_WITH_CAVEAT）与 SL-AR-042 / A5：

- 只读 URI `file:...?mode=ro&immutable=1`，零写库、零全表扫（全部按日期范围有界查询）；
- 复权唯一口径 `hfq = close * adj_factor / base_factor`（base_factor 取全库最新 adj_factor，
  与 `src/data/adjust.py::apply_hfq` / `src/factors/panel_engine.py::_apply_adj` 一致），
  禁 cumprod / 第三套复权；
- PIT 双表取交 + 排除北交所 + ST / `sz.000078` caveat 留痕，行业/概念 as-of 不取未来；
- 标签锚点 t 收盘定稿 → t+1 开盘入 → t+1+H 开盘出（H=5）；不可成交顺延 ≤2 交易日、
  逾期弃单留痕；统计标签与可执行收益分列；
- 门槛写死：G1 IC≥0.03 且 RankIC≥0.03；G2 ICIR_ann≥0.5；G3 |t_eff|≥2；
  G5 货币净收益（A5 成本参数）；G6 decay≥0.5；G7 相关性/中性化诊断；G4 单调性诊断；
  多重检验 Bonferroni 主判 `p≤α_Bonf=0.05/643=7.7760e-5`，Holm/BH 仅诊断；
- 方向按 `as_defined`，不翻转、不取绝对值；负 IC 按 G1 否决。
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import math
import os
import sqlite3
import sys
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.factors import alpha101, alpha158, gtja191, pit_filters, testing, cost_model  # noqa: E402
from src.factors import registry as registry_mod  # noqa: E402
from src.factors.cross_section import CrossSection  # noqa: E402
from src.indicators import technical as ind_technical  # noqa: E402
from src.indicators import flow as ind_flow  # noqa: E402
from src.indicators import sentiment as ind_sentiment  # noqa: E402
from src.indicators.custom_eval import evaluate_expr  # noqa: E402

DB = os.path.join(_ROOT, "data", "fusiontrader.db")
ROSTER = os.path.join(_ROOT, "虚拟团队", "流转", "附件-SL2全量过筛预注册名册-守门人.json")
FROZEN_DOC = os.path.join(_ROOT, "虚拟团队", "流转", "预注册-SL2全量过筛冻结-守门人.md")
LEDGER = os.path.join(_ROOT, "data", "trials_ledger.json")
OUT_DIR = os.path.join(_ROOT, "data", "sl2")

FROZEN_BATCH = "SL2-IS-FULL-01"
FROZEN_M_BATCH = 473
FROZEN_M_CUM = 170
FROZEN_M = 643
H = 5
SEED = 20270101
ALPHA = 0.05

# 全量 IS 窗口：日频截面（SL-AR-042 §2.5 要求主检验用日频截面，h5 forward）
# 数据锚点取 stock_daily 有界范围内末日（<=2026-11-20 与 PIT 双表末日对齐）
IS_START = "2024-11-01"
IS_END = "2026-11-20"
LOOKBACK_DAYS = 130  # 覆盖 alpha101 最长窗口 100 交易日 + 缓冲
DATA_START = "2024-05-01"  # IS_START 前 130 交易日 lookback（有界查询）

# 席位/成本（A5 确认件，写死不得改）
ROUNDTRIP_BPS = (cost_model.ROUNDTRIP_BPS_SLIP10, cost_model.ROUNDTRIP_BPS_SLIP20)
MIN_COMMISSION_NOTIONAL = 20000.0


def _ro_conn() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _file_meta(path: str) -> dict:
    st = os.stat(path)
    return {"size": st.st_size, "mtime": int(st.st_mtime), "md5": _md5(path)}


def verify_freeze() -> dict:
    """冻结起跑校验：名册/冻结件/账本/批次全部一致，否则 raise（fail-closed）。"""
    roster_meta = _file_meta(ROSTER)
    frozen_meta = _file_meta(FROZEN_DOC)
    if roster_meta["md5"] != "62f5dbc4b17e569aa514b5a71d716f16":
        raise RuntimeError(f"名册 MD5 与冻结件不符：{roster_meta['md5']}")
    if frozen_meta["md5"] != "148870790940531266e8f62a6faa498f":
        raise RuntimeError(f"冻结件 MD5 不符：{frozen_meta['md5']}")
    with open(ROSTER, encoding="utf-8") as fh:
        roster = json.load(fh)
    if roster["batch"] != FROZEN_BATCH:
        raise RuntimeError(f"批次不符：{roster['batch']}")
    totals = roster["totals"]
    if (totals["m_batch"] != FROZEN_M_BATCH or totals["m_cum"] != FROZEN_M_CUM
            or totals["m"] != FROZEN_M
            or abs(totals["alpha_bonf"] - ALPHA / FROZEN_M) > 1e-12):
        raise RuntimeError(f"冻结分母/α 不符：{totals}")
    factors = roster["factors"]
    if len(factors) != FROZEN_M_BATCH:
        raise RuntimeError(f"名册行数 {len(factors)} != 冻结 {FROZEN_M_BATCH}")
    ids = [f["factor_id"] for f in factors]
    if len(set(ids)) != FROZEN_M_BATCH:
        raise RuntimeError("名册存在重复 factor_id")
    for f in factors:
        if f["cells"] != 1 or f["horizon"] != H or f["direction"] != "as_defined":
            raise RuntimeError(f"名册格定义被改：{f}")
    grp = {g: 0 for g in ("alpha101", "alpha158", "gtja191", "builtin_indicator")}
    for f in factors:
        grp[f["group"]] += 1
    if grp != {"alpha101": 101, "alpha158": 158, "gtja191": 191, "builtin_indicator": 23}:
        raise RuntimeError(f"名册分组计数不符：{grp}")
    banned = {"zb_cnt_30d", "dzjy_inst_net_30d"}
    if banned & set(ids):
        raise RuntimeError("C-1/C-2 不得并入本批")
    if any(x.startswith("academic_") for x in ids):
        raise RuntimeError("academic_classic 不在名册，不得跑")
    with open(LEDGER, encoding="utf-8") as fh:
        led = json.load(fh)
    if led.get("r6_ledger", {}).get("trial_cells") != FROZEN_M_CUM:
        raise RuntimeError("trials_ledger.json m_cum 与冻结值不符")
    return {
        "batch": FROZEN_BATCH,
        "roster": roster_meta,
        "frozen_doc": frozen_meta,
        "ledger": _file_meta(LEDGER),
        "groups": grp,
        "m_cum": FROZEN_M_CUM,
        "m_batch": FROZEN_M_BATCH,
        "m": FROZEN_M,
        "alpha_bonf": ALPHA / FROZEN_M,
        "alpha_sensitivity_254": ALPHA / (FROZEN_M + 84),
        "dedup_note": roster["dedup_note"],
    }


def _load_daily(con: sqlite3.Connection, start: str, end: str, base_factor: float | None) -> dict:
    """按日期范围有界加载日频面板（含 HFQ 比值口径）。"""
    q = ("SELECT code, trade_date, open, high, low, close, volume, amount, adj_factor "
         "FROM stock_daily WHERE trade_date BETWEEN ? AND ? AND adj_factor IS NOT NULL "
         "AND adj_factor>0 AND code NOT LIKE 'bj.%' ORDER BY code, trade_date")
    rows = con.execute(q, (start, end)).fetchall()
    df = pd.DataFrame(rows, columns=["code", "trade_date", "open", "high", "low",
                                     "close", "volume", "amount", "adj_factor"])
    if base_factor and base_factor > 0:
        df["adj_ratio"] = df["adj_factor"] / base_factor
    else:
        df["adj_ratio"] = np.nan
    for c in ("open", "high", "low", "close"):
        df[c] = df[c] * df["adj_ratio"]
    df["vwap"] = df["amount"] / df["volume"].replace(0, np.nan)
    df["circulating_mv"] = df["close"] * df["volume"]
    dates = sorted(df["trade_date"].unique())
    fields = {}
    for col in ("open", "high", "low", "close", "volume", "amount", "vwap",
                "circulating_mv"):
        fields[col] = df.pivot(index="trade_date", columns="code", values=col).reindex(index=dates)
    return {"fields": fields, "dates": dates, "rows": len(rows), "codes": sorted(df["code"].unique())}


class WideFrame:
    """按字段列存（日期 × 股票）的宽表面板，供三个因子库原函数零改动调用。"""

    def __init__(self, fields: dict[str, pd.DataFrame], dates: list[str]):
        self._f = dict(fields)
        self.index = dates
        self.columns = list(fields["close"].columns)

    def __getitem__(self, key):
        return self._f[key]

    def __setitem__(self, key, val):
        self._f[key] = val

    def __contains__(self, key):
        return key in self._f


_ACTIVE_COLS: list | None = None


class _SeriesProxy(pd.DataFrame):
    """宽表面板下把因子库的 `pd.Series(...)` 调用映射到 2D DataFrame。

    因子库原代码面向单票序列；宽表模式下库函数内部的
    `pd.Series(np.where(...), index=df.index)` 按 DataFrame 构造会丢股票列标签
    （RangeIndex 0..N-1），导致后续截面运算/对齐静默全 NaN。构造时若拿到与当前
    宽表面板同形的 2D ndarray 且未显式给 columns，则自动回填股票代码列标签。
    """

    def __init__(self, data=None, index=None, columns=None, **kwargs):
        if (columns is None and isinstance(data, np.ndarray) and data.ndim == 2
                and _ACTIVE_COLS is not None and data.shape[1] == len(_ACTIVE_COLS)):
            columns = _ACTIVE_COLS
        super().__init__(data=data, index=index, columns=columns, **kwargs)


class _PdProxy:
    Series = _SeriesProxy
    DataFrame = pd.DataFrame
    concat = staticmethod(pd.concat)
    isnan = staticmethod(lambda x: (np.isnan(x) if np.ndim(x) == 0 else pd.isna(x)))
    isfinite = staticmethod(lambda x: np.isfinite(x))


def _rank_fn(values: np.ndarray) -> np.ndarray:
    """真实截面百分位秩：同日跨票（axis=1），NaN 保留。"""
    return pd.DataFrame(values).rank(axis=1, pct=True, method="average").to_numpy(dtype=float)


def _scale_fn(values: np.ndarray, a: float) -> np.ndarray:
    """真实截面 scale：逐日 x*a/sum(|x|)（2D 按行；1D 退化整截面）。"""
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 2:
        abs_sum = np.where(np.isfinite(arr), np.abs(arr), 0.0).sum(axis=1, keepdims=True)
        denom = np.broadcast_to(abs_sum, arr.shape)
    else:
        abs_sum = float(np.where(np.isfinite(arr), np.abs(arr), 0.0).sum())
        denom = np.full(arr.shape, abs_sum)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = arr * a / denom
    return np.where(np.isfinite(arr) & (denom > 0), out, np.nan)


def _indneutralize_fn(values: np.ndarray, groups=None) -> np.ndarray:
    """真实截面 indneutralize：按行业组去均值（2D 按行；groups=None → 全截面均值）。"""
    arr = np.asarray(values, dtype=float)
    arr2 = arr[None, :] if arr.ndim == 1 else arr
    T, N = arr2.shape
    out = np.full_like(arr2, np.nan, dtype=float)
    if groups is None:
        grp = np.zeros(N, dtype=np.int64)
    else:
        g = np.asarray(groups)
        if g.ndim != 1 or g.shape[0] != N:
            grp = np.zeros(N, dtype=np.int64)
        else:
            _, grp = np.unique(g.astype(str), return_inverse=True)
    for k in np.unique(grp):
        cols = np.flatnonzero(grp == k)
        blk = arr2[:, cols]
        mask = np.isfinite(blk)
        cnt = mask.sum(axis=1, keepdims=True)
        sm = np.where(mask, blk, 0.0).sum(axis=1, keepdims=True)
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = np.where(cnt > 0, sm / cnt, np.nan)
        out[:, cols] = np.where(mask, blk - mean, np.nan)
    return out[0] if arr.ndim == 1 else out


def _make_xs() -> CrossSection:
    return CrossSection(rank_fn=_rank_fn, scale_fn=_scale_fn,
                        indneutralize_fn=_indneutralize_fn)


def _sma_wide(x: pd.DataFrame, n: int, m: int) -> pd.DataFrame:
    alpha = m / n
    arr = x.to_numpy(dtype=float)
    out = np.full(arr.shape, np.nan)
    prev = np.full(arr.shape[1], np.nan)
    for i in range(arr.shape[0]):
        xi = arr[i]
        ok = np.isfinite(xi)
        prev = np.where(ok, np.where(np.isfinite(prev), xi * alpha + prev * (1 - alpha), xi), prev)
        out[i] = prev
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _regbeta_wide(y: pd.DataFrame, x, d: int) -> pd.DataFrame:
    """滚动一元回归斜率（向量化；x 可为宽表或定长序列，语义同 gtja191._regbeta）。"""
    ya = y.to_numpy(dtype=float)
    T, N = ya.shape
    if isinstance(x, pd.DataFrame):
        xa = x.to_numpy(dtype=float)
    else:
        arr = np.asarray(x, dtype=float)
        if arr.ndim == 1 and len(arr) == d:
            # 库内 `_regbeta` 对序列做按时间 tiling（x_t = arr[t % d]）
            xa = np.broadcast_to(arr[np.arange(T) % d][:, None], (T, N))
        elif arr.ndim == 1:
            xa = np.broadcast_to(arr[None, :], (T, N))
        else:
            xa = np.broadcast_to(arr, (T, N))
    valid = np.isfinite(ya) & np.isfinite(xa)
    yv = np.where(valid, ya, 0.0)
    xv = np.where(valid, xa, 0.0)

    def _win_sum(a):
        pad = np.zeros((1, N), dtype=float)
        c = np.cumsum(np.vstack([pad, a]), axis=0)
        out = np.full((T, N), np.nan, dtype=float)
        out[d - 1:] = c[d:] - c[:-d]
        return out

    k = _win_sum(valid.astype(float))
    sy = _win_sum(yv)
    sx = _win_sum(xv)
    sxy = _win_sum(xv * yv)
    sx2 = _win_sum(xv * xv)
    k2 = np.where(k >= 2, k, np.nan)
    den = sx2 - sx * sx / k2
    cov = sxy - sx * sy / k2
    with np.errstate(divide="ignore", invalid="ignore"):
        beta = np.where((k >= 2) & (den != 0), cov / den, np.nan)
    return pd.DataFrame(beta, index=y.index, columns=y.columns)


def _regresi_wide(y: pd.DataFrame, xs_list, d: int) -> pd.DataFrame:
    """滚动多元回归残差末值（向量化；语义同 gtja191._regresi，按有效样本最小二乘）。"""
    ya = y.to_numpy(dtype=float)
    T, N = ya.shape
    X = np.stack([s.to_numpy(dtype=float) for s in xs_list], axis=2)  # (T, N, K)
    K = X.shape[2]
    out = np.full((T, N), np.nan)
    for t in range(d - 1, T):
        s = t - d + 1
        wy = ya[s:t + 1]                    # (d, N)
        wX = X[s:t + 1]                     # (d, N, K)
        mask = np.isfinite(wy) & np.isfinite(wX).all(axis=2)  # (d, N)
        k = mask.sum(axis=0)
        ok = k >= K + 1
        if not ok.any():
            continue
        # 每个 (t,N) 窗口的 X'X 与 X'y（仅有效样本）
        m = mask[:, :, None]
        Xf = np.where(m, wX, 0.0)           # (d,N,K)
        yf = np.where(mask, wy, 0.0)        # (d,N)
        A = np.einsum("dnk,dnl->nkl", Xf, Xf)
        b = np.einsum("dnk,dn->nk", Xf, yf)
        # 最末有效样本（masked 序列最后一行）：用反向 argmax
        rev = mask[::-1]
        last_idx = d - 1 - np.argmax(rev, axis=0)
        rows = np.arange(N)
        y_last = wy[last_idx, rows]
        X_last = wX[last_idx, rows]         # (N,K)
        try:
            beta = np.linalg.solve(A[ok], b[ok][:, :, None])[:, :, 0]
            resid = y_last[ok] - np.einsum("nk,nk->n", X_last[ok], beta)
            tmp = np.full(N, np.nan)
            tmp[ok] = resid
            out[t] = tmp
        except np.linalg.LinAlgError:
            for j in np.flatnonzero(ok):
                try:
                    beta, *_ = np.linalg.lstsq(wX[mask[:, j], j], wy[mask[:, j], j], rcond=None)
                    out[t, j] = float(wy[mask[:, j], j][-1] - wX[mask[:, j], j][-1] @ beta)
                except np.linalg.LinAlgError:
                    pass
    return pd.DataFrame(out, index=y.index, columns=y.columns)


def _wrap_wide(fn):
    import functools

    @functools.wraps(fn)
    def wrapper(df, xs=None, **kwargs):
        return fn(df, xs=xs, **kwargs)

    return wrapper


def _roll_views(x: pd.DataFrame, w: int) -> np.ndarray:
    """宽表面板滑动窗口视图 (T, N, w)，顶部补 NaN 以对齐 min_periods=1。"""
    arr = x.to_numpy(dtype=float)
    pad = np.full((w - 1, arr.shape[1]), np.nan)
    return np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), w, axis=0)


def _block_rows(N: int, w: int, target: int = 2_000_000) -> int:
    return max(1, int(target // max(1, N * w)))


def _wide_reg_stats(v: np.ndarray):
    """窗口内有效样本的 OLS 统计量（分块计算，语义逐字同 3D 版）。"""
    T, N, w = v.shape
    bs = _block_rows(N, w)
    outs = [np.full((T, N), np.nan) for _ in range(7)]
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        cnt = np.where(valid, 1.0, 0.0)
        c = np.cumsum(cnt, axis=2)
        k = c[..., -1]
        k2 = np.where(k >= 2, k, np.nan)
        sum_x = k2 * (k2 - 1.0) / 2.0
        sum_x2 = k2 * (k2 - 1.0) * (2.0 * k2 - 1.0) / 6.0
        y = np.where(valid, blk, 0.0)
        sum_y = np.nansum(np.where(valid, blk, np.nan), axis=2)
        sum_y2 = np.nansum(np.where(valid, blk * blk, np.nan), axis=2)
        sum_xy = np.sum(y * np.where(valid, c - 1.0, 0.0), axis=2)
        den = sum_x2 - sum_x * sum_x / k2
        cov = sum_xy - sum_x * sum_y / k2
        ss_tot = sum_y2 - sum_y * sum_y / k2
        with np.errstate(divide="ignore", invalid="ignore"):
            slope = cov / den
            intercept = sum_y / k2 - slope * sum_x / k2
            last_y = blk[..., -1]
            pred_last = intercept + slope * np.maximum(k - 1.0, 0.0)
        for arr, val in zip(outs, (k, den, cov, ss_tot, slope, last_y, pred_last)):
            arr[s0:e0] = val
    return tuple(outs)


def _wide_slope(x, w):
    v = _roll_views(x, w)
    k, den, cov, *_ = _wide_reg_stats(v)
    return pd.DataFrame(np.where(k >= 2, cov / den, np.nan), index=x.index, columns=x.columns)


def _wide_rsquare(x, w):
    v = _roll_views(x, w)
    k, den, cov, ss_tot, *_ = _wide_reg_stats(v)
    with np.errstate(divide="ignore", invalid="ignore"):
        r2 = 1.0 - cov * cov / (den * ss_tot)
    return pd.DataFrame(np.where(k >= 2, r2, np.nan), index=x.index, columns=x.columns)


def _wide_resi(x, w):
    v = _roll_views(x, w)
    k, den, cov, ss_tot, slope, last_y, pred_last = _wide_reg_stats(v)
    return pd.DataFrame(np.where(k >= 2, last_y - pred_last, np.nan),
                        index=x.index, columns=x.columns)


def _wide_idxmax(x, w):
    arr = x.to_numpy(dtype=float)
    pad = np.full((w - 1, arr.shape[1]), np.nan)
    full = np.vstack([pad, arr])
    v = np.lib.stride_tricks.sliding_window_view(full, w, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, w)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        fin = np.isfinite(blk)
        vv = np.where(fin, blk, -np.inf)
        any_v = fin.any(axis=2)
        out[s0:e0] = np.where(any_v, np.argmax(vv, axis=2) + 1.0, np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_idxmin(x, w):
    arr = x.to_numpy(dtype=float)
    pad = np.full((w - 1, arr.shape[1]), np.nan)
    full = np.vstack([pad, arr])
    v = np.lib.stride_tricks.sliding_window_view(full, w, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, w)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        fin = np.isfinite(blk)
        any_v = fin.any(axis=2)
        out[s0:e0] = np.where(any_v, np.argmin(np.where(fin, blk, np.inf), axis=2) + 1.0, np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_highday(x, d):
    """HIGHDAY：窗口内最高值距当前交易日数（0=当日最高），与 gtja191._highday 同义。"""
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        out[s0:e0] = np.where(valid.any(axis=2),
                              (d - 1) - np.argmax(np.where(valid, blk, -np.inf), axis=2), np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_lowday(x, d):
    """LOWDAY：窗口内最低值距当前交易日数，与 gtja191._lowday 同义。"""
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        out[s0:e0] = np.where(valid.any(axis=2),
                              (d - 1) - np.argmin(np.where(valid, blk, np.inf), axis=2), np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_corr(a, b, w):
    """滚动 Pearson 相关（按块 cumsum 实现，同 pairwise 有效样本语义）。"""
    aa = a.to_numpy(dtype=float)
    bb = b.to_numpy(dtype=float)
    T, N = aa.shape
    out = np.full((T, N), np.nan)
    cbs = 256
    for cs in range(0, N, cbs):
        ce = min(N, cs + cbs)
        av, bv = aa[:, cs:ce], bb[:, cs:ce]
        valid = np.isfinite(av) & np.isfinite(bv)
        xa = np.where(valid, av, 0.0)
        xb = np.where(valid, bv, 0.0)
        def wsum(arr):
            csum = np.cumsum(np.vstack([np.zeros((1, arr.shape[1]), dtype=float), arr]),
                             axis=0)  # csum[t+1] = sum(arr[0..t])
            idx = np.arange(T)
            lo = np.maximum(0, idx - w + 1)
            return csum[idx + 1] - csum[lo]
        k = wsum(valid.astype(float))
        sx, sy = wsum(xa), wsum(xb)
        sxy = wsum(xa * xb)
        sx2, sy2 = wsum(xa * xa), wsum(xb * xb)
        k2 = np.maximum(k, 1)
        cov = sxy - sx * sy / k2
        vx = sx2 - sx * sx / k2
        vy = sy2 - sy * sy / k2
        with np.errstate(divide="ignore", invalid="ignore"):
            r = cov / np.sqrt(vx * vy)
        out[:, cs:ce] = np.where((k >= 2) & (vx > 0) & (vy > 0), r, np.nan)
    return pd.DataFrame(out, index=a.index, columns=a.columns)


def _wide_cov(a, b, w):
    """滚动样本协方差（ddof=1，pairwise 有效样本，语义同 DataFrame.rolling.cov）。"""
    aa = a.to_numpy(dtype=float)
    bb = b.to_numpy(dtype=float)
    T, N = aa.shape
    out = np.full((T, N), np.nan)
    cbs = 256
    for cs in range(0, N, cbs):
        ce = min(N, cs + cbs)
        av, bv = aa[:, cs:ce], bb[:, cs:ce]
        valid = np.isfinite(av) & np.isfinite(bv)
        xa = np.where(valid, av, 0.0)
        xb = np.where(valid, bv, 0.0)
        def wsum(arr):
            csum = np.cumsum(np.vstack([np.zeros((1, arr.shape[1]), dtype=float), arr]),
                             axis=0)
            idx = np.arange(T)
            lo = np.maximum(0, idx - w + 1)
            return csum[idx + 1] - csum[lo]
        k = wsum(valid.astype(float))
        sx, sy = wsum(xa), wsum(xb)
        sxy = wsum(xa * xb)
        with np.errstate(divide="ignore", invalid="ignore"):
            cov = (sxy - sx * sy / np.maximum(k, 1.0)) / (k - 1.0)
        out[:, cs:ce] = np.where(k >= 2, cov, np.nan)
    return pd.DataFrame(out, index=a.index, columns=a.columns)


def _wide_decay_linear(x, d):
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    wgt = np.arange(1, d + 1, dtype=float)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        sw = np.sum(np.where(valid, wgt, 0.0), axis=2)
        num = np.nansum(np.where(valid, blk, 0.0) * wgt, axis=2)
        with np.errstate(divide="ignore", invalid="ignore"):
            out[s0:e0] = np.where(sw > 0, num / np.where(sw > 0, sw, np.nan), np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_wma(x, d):
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    wgt = np.arange(1, d + 1, dtype=float)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        fin = np.isfinite(blk).all(axis=2)
        out[s0:e0] = np.where(fin, np.sum(np.nan_to_num(blk) * wgt, axis=2) / wgt.sum(), np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_nanprod(x, d):
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        out[s0:e0] = np.where(valid.any(axis=2),
                              np.nanprod(np.where(valid, blk, 1.0), axis=2), np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_argmax(x, d):
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        out[s0:e0] = np.where(valid.any(axis=2),
                              np.argmax(np.where(valid, blk, -np.inf), axis=2) + 1.0, np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _wide_argmin(x, d):
    arr = x.to_numpy(dtype=float)
    pad = np.full((d - 1, arr.shape[1]), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(np.vstack([pad, arr]), d, axis=0)
    T, N = arr.shape
    out = np.full((T, N), np.nan)
    bs = _block_rows(N, d)
    for s0 in range(0, T, bs):
        e0 = min(T, s0 + bs)
        blk = v[s0:e0]
        valid = np.isfinite(blk)
        out[s0:e0] = np.where(valid.any(axis=2),
                              np.argmin(np.where(valid, blk, np.inf), axis=2) + 1.0, np.nan)
    return pd.DataFrame(out, index=x.index, columns=x.columns)


def _gtja191_143_wide(wf: "WideFrame", xs: CrossSection = None) -> pd.DataFrame:
    """GTJA191 Alpha143 宽表版：CLOSE>DELAY(CLOSE,1)?(CLOSE/DELAY-1)*SELF:SELF（初值 1）。"""
    close = wf["close"].astype(float)
    prev_close = close.shift(1)
    arr = close.to_numpy(dtype=float)
    ratio = (close / prev_close - 1.0).to_numpy(dtype=float)
    cond = (close > prev_close).to_numpy(dtype=bool)
    T, N = arr.shape
    out = np.ones((T, N), dtype=float)
    state = np.ones(N, dtype=float)
    for i in range(T):
        upd = cond[i] & np.isfinite(arr[i]) & (np.isfinite(arr[i - 1]) if i > 0 else np.zeros(N, dtype=bool)) & np.isfinite(ratio[i])
        state = np.where(upd, state * ratio[i], state)
        out[i] = state
    return pd.DataFrame(out, index=close.index, columns=close.columns)


@contextlib.contextmanager
def wide_adapters(wf: "WideFrame | None" = None):
    """临时把三个因子库的 pandas/递推算子适配到宽表面板；退出时全部还原。"""
    global _ACTIVE_COLS
    saved = {}
    saved_cols = _ACTIVE_COLS
    if wf is not None:
        _ACTIVE_COLS = list(wf["close"].columns)
    try:
        for mod in (alpha101, alpha158, gtja191):
            saved[mod] = {"pd": mod.pd}
            mod.pd = _PdProxy
        saved[alpha101]["_wrap"] = alpha101._wrap
        alpha101._wrap = _wrap_wide
        saved[alpha101]["_col"] = alpha101._col
        alpha101._col = lambda df, name: df[name].astype(float)
        for i in range(1, 102):
            name = f"alpha101_{i:03d}"
            alpha101.FACTOR_FUNCS[name] = _wrap_wide(getattr(alpha101, name))
        # GTJA191 宽表适配：`_col` 直取字段宽表，不再构造 1D Series；
        # `_wrap` 捕获退化算子并保留原函数签名（df, xs=None）。
        saved[gtja191]["_col"] = gtja191._col
        gtja191._col = lambda df, name: df[name].astype(float)
        saved[gtja191]["_vol"] = gtja191._vol
        gtja191._vol = lambda df: df["volume"].astype(float)
        saved[gtja191]["_vwap"] = gtja191._vwap
        gtja191._vwap = lambda df: df["vwap"].astype(float)
        saved[alpha101]["_cap"] = alpha101._cap
        alpha101._cap = lambda df: df["circulating_mv"].astype(float)
        for k, v in (("_sma", _sma_wide), ("_regbeta", _regbeta_wide),
                     ("_regresi", _regresi_wide), ("_wrap", _wrap_wide)):
            saved[gtja191][k] = getattr(gtja191, k)
            setattr(gtja191, k, v)
        for i in range(1, 192):
            name = f"gtja191_{i:03d}"
            gtja191.FACTOR_FUNCS[name] = _wrap_wide(getattr(gtja191, name))
        saved[gtja191]["FACTOR_FUNCS_143"] = gtja191.FACTOR_FUNCS["gtja191_143"]
        gtja191.FACTOR_FUNCS["gtja191_143"] = _gtja191_143_wide
        saved[alpha158]["_s"] = alpha158._s
        alpha158._s = lambda df, col: df[col].astype(float)
        for k, v in (("_ts_slope", _wide_slope), ("_ts_rsquare", _wide_rsquare),
                     ("_ts_resi", _wide_resi), ("_ts_idxmax", _wide_idxmax),
                     ("_ts_idxmin", _wide_idxmin), ("_ts_corr", _wide_corr),
                     ("_ts_slope", _wide_slope)):
            saved[alpha158][k] = getattr(alpha158, k)
            setattr(alpha158, k, v)
        for k, v in (("_ts_product", _wide_nanprod), ("_ts_argmax", _wide_argmax),
                     ("_ts_argmin", _wide_argmin), ("_decay_linear", _wide_decay_linear)):
            saved[alpha101][k] = getattr(alpha101, k)
            setattr(alpha101, k, v)
        for k, v in (("_ts_argmax", _wide_argmax), ("_ts_argmin", _wide_argmin),
                     ("_decay_linear", _wide_decay_linear), ("_wma", _wide_wma),
                     ("_highday", _wide_highday), ("_lowday", _wide_lowday),
                     ("_corr", _wide_corr), ("_cov", _wide_cov)):
            saved[gtja191][k] = getattr(gtja191, k)
            setattr(gtja191, k, v)
        for k, v in (("_correlation", _wide_corr), ("_covariance", _wide_cov)):
            saved[alpha101][k] = getattr(alpha101, k)
            setattr(alpha101, k, v)
        yield
    finally:
        _ACTIVE_COLS = saved_cols
        for mod, items in saved.items():
            for k, v in items.items():
                if k == "FACTOR_FUNCS_143":
                    gtja191.FACTOR_FUNCS["gtja191_143"] = v
                else:
                    setattr(mod, k, v)
        for i in range(1, 102):
            name = f"alpha101_{i:03d}"
            alpha101.FACTOR_FUNCS[name] = getattr(alpha101, name)
        for i in range(1, 192):
            name = f"gtja191_{i:03d}"
            gtja191.FACTOR_FUNCS[name] = getattr(gtja191, name)


def iter_factor_values(wf: WideFrame, xs: CrossSection):
    """流式逐因子计算（算完即评估即释放，避免 473×宽表面板内存堆积）。"""
    with open(ROSTER, encoding="utf-8") as fh:
        roster = json.load(fh)
    with wide_adapters(wf):
        for f in roster["factors"]:
            fid = f["factor_id"]
            grp = f["group"]
            try:
                if grp == "alpha101":
                    val = alpha101.FACTOR_FUNCS[fid](wf, xs)
                elif grp == "alpha158":
                    val = alpha158.FACTOR_FUNCS[fid](wf)
                elif grp == "gtja191":
                    val = gtja191.FACTOR_FUNCS[fid](wf, xs)
                elif grp == "builtin_indicator":
                    val = _compute_builtin(fid, wf)
                else:
                    raise KeyError(f"未知组别 {grp}")
                if not isinstance(val, pd.DataFrame) or val.shape != wf["close"].shape:
                    raise ValueError(f"返回值形状不符：{getattr(val, 'shape', None)}")
                if not val.columns.equals(wf["close"].columns):
                    raise ValueError(f"返回值列标签不符（丢股票列）：{list(val.columns[:4])}")
                if not np.isfinite(val.to_numpy(dtype=float)).any():
                    raise ValueError("全为 NaN/非有限值")
                yield fid, val, None
            except Exception as exc:  # noqa: BLE001 不可计算占格，记理由
                yield fid, None, f"{type(exc).__name__}: {str(exc)[:160]}"


_BUILTIN_CACHE_WF = None
_BUILTIN_CACHE: dict = {}


def _compute_builtin(fid: str, wf: WideFrame) -> pd.DataFrame:
    """内置 23 指标宽表计算（technical 复用 indicators.technical.compute_all；
    flow/sentiment 在宽表模式下按同公式逐列计算，避免原模块按列名判断宽表 stocks 列）。"""
    global _BUILTIN_CACHE_WF, _BUILTIN_CACHE
    if _BUILTIN_CACHE_WF is not wf:
        out: dict = {}
        out.update(ind_technical.compute_all(wf))
        close = wf["close"].astype(float)
        amount = wf["amount"].astype(float)
        volume = wf["volume"].astype(float)
        out["dollar_volume_proxy"] = close * volume
        out["amount_ma5"] = amount.rolling(5).mean()
        out["amount_ratio"] = amount / amount.rolling(20).mean()
        out["vol_ma5"] = volume.rolling(5).mean()
        out["vol_ratio"] = volume / volume.rolling(20).mean()
        ret = close.pct_change()
        out["flow_proxy"] = ret * volume
        cond = ret >= 0.095
        out["limit_up_flag"] = cond.astype(float)
        out["turnover_anomaly"] = volume / volume.rolling(20).mean()
        arr = cond.to_numpy(dtype=bool)
        T, N = arr.shape
        streak = np.zeros((T, N), dtype=float)
        prev = np.zeros(N, dtype=float)
        for t in range(T):
            prev = np.where(arr[t], prev + 1.0, 0.0)
            streak[t] = prev
        out["limit_streak"] = pd.DataFrame(streak, index=close.index, columns=close.columns)
        _BUILTIN_CACHE = out
        _BUILTIN_CACHE_WF = wf
    if fid in _BUILTIN_CACHE:
        val = _BUILTIN_CACHE[fid]
        if isinstance(val, pd.DataFrame) and val.columns.equals(wf["close"].columns):
            return val.astype(float)
    # 剩余内置公式走 registry 统一求值（若存在）
    for _fid, _name, _cat, formula, _params, _deps in registry_mod._BUILTIN_SPECS:
        if _fid == fid:
            return evaluate_expr(formula, wf).astype(float)
    raise KeyError(f"内置指标 {fid} 无定义")


def _pit_snapshots(con: sqlite3.Connection, dates: list[str]) -> tuple[dict, dict]:
    """按日 PIT 双表取交 + 日频可交易性 + ST + 北交所排除；禁未来行。"""
    reb_rows = con.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot_pit "
        "WHERE rebalance_date BETWEEN ? AND ? AND included=1 ORDER BY rebalance_date",
        (dates[0], dates[-1])
    ).fetchall()
    rebs = [r[0] for r in reb_rows]
    snap = {}
    for reb in rebs:
        kept, st = pit_filters.pit_universe(conn=con, reb=reb, exclude_north=True)
        snap[reb] = (set(kept), st)
    # 日历映射：每个交易日取 <= 当日的最新一次 PIT 快照（step-function，绝不取未来）
    by_date = {}
    idx = 0
    for td in dates:
        while idx + 1 < len(rebs) and rebs[idx + 1] <= td:
            idx += 1
        by_date[td] = snap[rebs[idx]] if rebs and rebs[idx] <= td else (set(), {})
    return by_date, rebs


def _calendar(con: sqlite3.Connection, start: str, end: str) -> list[str]:
    rows = con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date BETWEEN ? AND ? "
        "ORDER BY trade_date", (start, end)
    ).fetchall()
    return [r[0] for r in rows]


def _tradability(con: sqlite3.Connection, start: str, end: str) -> pd.DataFrame:
    rows = con.execute(
        "SELECT code, trade_date, is_suspended, tradable_buy, tradable_sell FROM stock_tradability "
        "WHERE trade_date BETWEEN ? AND ?",
        (start, end)
    ).fetchall()
    return pd.DataFrame(rows, columns=["code", "trade_date", "is_suspended",
                                        "tradable_buy", "tradable_sell"])


def _exec_return_matrix(cal: list[str], close_px: pd.DataFrame, open_px: pd.DataFrame,
                        trad: pd.DataFrame, signal_dates: list[str], codes: list[str],
                        by_date: dict) -> dict:
    """t 收盘定稿 → t+1 开盘入 → t+1+H 开盘出；不可成交顺延 ≤2 交易日、逾期弃单。

    统计标签与可执行收益分列（向量化实现，口径同 `validation.align_entry_exit`）：
    - stat_label: open(t+1) → open(t+1+H)（不判断成交，仅统计口径）；
    - exec_ret: 实际可执行收益，入场/出场各自顺延 ≤2 交易日，逾期弃单留痕，不可成交不计入。
    """
    td_idx = {d: i for i, d in enumerate(cal)}
    td = list(open_px.index)
    row_of = {d: i for i, d in enumerate(td)}
    o = open_px.to_numpy(dtype=float)
    T, N = o.shape
    col_idx = np.arange(N)
    # 可成交矩阵：is_suspended=0 且方向可成交
    tr = trad[trad["is_suspended"] == 0]
    def _mask(col: str) -> np.ndarray:
        if tr.empty:
            return np.zeros((T, N), dtype=bool)
        pv = tr.pivot(index="trade_date", columns="code", values=col)
        return (pv.reindex(index=td, columns=codes).to_numpy() == 1)
    buy_mat = _mask("tradable_buy")
    sell_mat = _mask("tradable_sell")
    stat_mat = np.full((len(signal_dates), N), np.nan)
    exec_mat = np.full((len(signal_dates), N), np.nan)
    logs: list[dict] = []
    deferred = {"entry": 0, "exit": 0}
    dropped_count = 0
    executed_count = 0

    def _pick(masks: list[np.ndarray]) -> np.ndarray:
        chosen = np.zeros(N, dtype=bool)
        idx = np.full(N, -1, dtype=int)
        for k, m in enumerate(masks):
            sel = m & ~chosen
            idx[sel] = k
            chosen |= sel
        return idx

    for si, t in enumerate(signal_dates):
        i = td_idx.get(t)
        if i is None or i + 1 + H >= len(cal):
            continue
        mem = by_date.get(t, (set(), {}))[0]
        if not mem:
            continue
        mem_mask = np.fromiter((c in mem for c in codes), dtype=bool, count=N)
        row_e = row_of.get(cal[i + 1])
        row_x = row_of.get(cal[i + 1 + H])
        if row_e is not None and row_x is not None and row_e < T and row_x < T:
            e0, x0 = o[row_e], o[row_x]
            with np.errstate(divide="ignore", invalid="ignore"):
                stat = x0 / e0 - 1.0
            good = mem_mask & np.isfinite(stat) & (e0 > 0) & np.isfinite(x0)
            stat_mat[si, good] = stat[good]
        # 入场顺延 0..2 交易日
        ent_masks, e_rows = [], []
        for k in range(3):
            r = row_of.get(cal[i + 1 + k]) if i + 1 + k < len(cal) else None
            if r is None or r >= T:
                ent_masks.append(np.zeros(N, dtype=bool))
                e_rows.append(0)
            else:
                ent_masks.append(buy_mat[r] & (o[r] > 0) & np.isfinite(o[r]))
                e_rows.append(r)
        exi_masks, x_rows = [], []
        for k in range(3):
            r = row_of.get(cal[i + 1 + H + k]) if i + 1 + H + k < len(cal) else None
            if r is None or r >= T:
                exi_masks.append(np.zeros(N, dtype=bool))
                x_rows.append(0)
            else:
                exi_masks.append(sell_mat[r] & (o[r] > 0) & np.isfinite(o[r]))
                x_rows.append(r)
        ek = _pick(ent_masks)
        xk = _pick(exi_masks)
        valid = mem_mask & (ek >= 0) & (xk >= 0)
        if valid.any():
            e_row = np.array(e_rows)
            x_row = np.array(x_rows)
            oe = o[e_row[ek[valid]], col_idx[valid]]
            ox = o[x_row[xk[valid]], col_idx[valid]]
            with np.errstate(divide="ignore", invalid="ignore"):
                r = ox / oe - 1.0
            ok = np.isfinite(r)
            v_idx = col_idx[valid][ok]
            exec_mat[si, v_idx] = r[ok]
            executed_count += int(ok.sum())
            deferred["entry"] += int((ek[valid][ok] > 0).sum())
            deferred["exit"] += int((xk[valid][ok] > 0).sum())
            if logs and len(logs) >= 200:
                pass
            elif ok.any() and len(logs) < 200:
                for j in np.flatnonzero(ok)[:3]:
                    logs.append({"signal_date": t, "code": codes[v_idx[j]],
                                 "entry": cal[i + 1 + int(ek[valid][j])],
                                 "exit": cal[i + 1 + H + int(xk[valid][j])],
                                 "entry_defer_days": int(ek[valid][j]),
                                 "exit_defer_days": int(xk[valid][j]),
                                 "status": "executed"})
        miss = mem_mask & ~valid
        dropped_count += int(miss.sum())
        if miss.any() and len(logs) < 200:
            for j in np.flatnonzero(miss)[:3]:
                logs.append({"signal_date": t, "code": codes[j],
                             "entry": cal[i + 1], "exit": cal[i + 1 + H],
                             "defer": 2, "status": "dropped_overdue"})
    stat_df = pd.DataFrame(stat_mat, index=signal_dates, columns=codes)
    exec_df = pd.DataFrame(exec_mat, index=signal_dates, columns=codes)
    return {"stat": stat_df, "exec": exec_df, "logs": logs,
            "dropped_count": dropped_count, "executed_count": executed_count,
            "defer_counts": deferred}
def snap_codes(t: str) -> set[str]:
    return _SNAP_CACHE.get(t, set())



def _rank_weights(values: pd.Series) -> pd.Series:
    v = pd.Series(values, dtype=float)
    keep = v.notna() & np.isfinite(v)
    w = pd.Series(0.0, index=v.index)
    n = int(keep.sum())
    if n == 0:
        return w
    r = v[keep].rank(method="average") - 1.0
    raw = n - r
    return (raw / raw.sum()).reindex(v.index).fillna(0.0)


def _period_metrics(f: pd.Series, ret: pd.Series,
                    exec_ret: pd.Series | None = None,
                    ref: pd.Series | None = None
                    ) -> tuple[float, float, float, float, float, float, float, float, float, float]:
    """单期截面 IC/RankIC + 多空毛收益（统计标签/可执行分列）+ G4 单调性 + G7 相关性诊断。"""
    v = pd.concat([f.rename("f"), ret.rename("r")], axis=1).dropna()
    if len(v) < 30:
        return (np.nan,) * 10
    fv, rv = v["f"].to_numpy(dtype=float), v["r"].to_numpy(dtype=float)
    ic = float(np.corrcoef(fv, rv)[0, 1])
    ric = float(stats.spearmanr(fv, rv).correlation)
    q = max(1, len(v) // 5)
    order = np.argsort(-fv, kind="stable")
    top = v.index[order[:q]]
    bot = v.index[order[-q:]]
    gross = float(rv[order[:q]].mean() - rv[order[-q:]].mean())
    # 五分位（高→低）均值收益与分位序的 Spearman 相关：单调性诊断，不参与硬门槛
    qs = [float(rv[order[i * q:(i + 1) * q]].mean()) for i in range(5)]
    mono = float(stats.spearmanr(np.arange(5, dtype=float), qs).correlation)
    # 可执行收益（分列：仅列入场/出场均可成交样本）
    gross_exec = np.nan
    if exec_ret is not None:
        er = exec_ret.reindex(v.index)
        t_ok, b_ok = er.reindex(top).dropna(), er.reindex(bot).dropna()
        if len(t_ok) and len(b_ok):
            gross_exec = float(t_ok.mean() - b_ok.mean())
    # G7：与已注册因子集合（custom_factor_registry: gtja191_171）的截面 Spearman 相关
    corr_ref = np.nan
    if ref is not None:
        rr = ref.reindex(v.index)
        common = v["f"].dropna().index.intersection(rr.dropna().index)
        if len(common) >= 30:
            corr_ref = float(stats.spearmanr(v["f"].reindex(common), rr.reindex(common)).correlation)
    return ic, ric, gross, float(v["f"].mean()), float(v["f"].std()), float(len(v)), 0.0, mono, gross_exec, corr_ref


def prepare_eval(by_date: dict, cal: list[str], trad: pd.DataFrame,
                 open_px: pd.DataFrame, close_px: pd.DataFrame,
                 signal_dates: list[str], wf: "WideFrame | None" = None
                 ) -> dict:
    """预计算截面执行收益矩阵、参考因子截面与日期对齐（一次算好，逐因子复用）。"""
    codes = list(open_px.columns)
    ex = _exec_return_matrix(cal, close_px, open_px, trad, signal_dates, codes, by_date)
    stat_df, exec_df = ex["stat"], ex["exec"]
    valid_dates = [d for d in signal_dates if d in stat_df.index]
    td_idx = {d: i for i, d in enumerate(cal)}
    # G7 参考因子：`custom_factor_registry` 唯一登记行 gtja191_171（去重后同格），
    # 由 `gtja191.gtja191_171(wf, xs)` 计算；参考不作为冻结名册增格。
    ref_series = {}
    if wf is not None:
        try:
            from src.factors import gtja191
            xs = _make_xs()
            with wide_adapters(wf):
                ref_val = gtja191.FACTOR_FUNCS["gtja191_171"](wf, xs)
            if ref_val is not None:
                ref_series = {d: ref_val.loc[d] for d in valid_dates if d in ref_val.index}
        except Exception as e:  # noqa: BLE001 - G7 为诊断项，不阻断过筛
            print(f"[screen] G7 参考因子计算不可用：{type(e).__name__}: {e}", flush=True)
    return {"by_date": by_date, "stat_df": stat_df, "exec_df": exec_df,
            "ref_series": ref_series,
            "valid_dates": valid_dates, "logs": ex["logs"], "cal": cal,
            "dropped_count": ex["dropped_count"],
            "executed_count": ex.get("executed_count", 0),
            "defer_counts": ex.get("defer_counts", {})}


def _rank_avg(a: np.ndarray) -> np.ndarray:
    """平均秩（等价 scipy.stats.rankdata(method="average")）。"""
    n = a.size
    if n == 0:
        return a.astype(float)
    if n == 1:
        return np.ones(1, dtype=float)
    o = np.argsort(a, kind="stable")
    sv = a[o]
    change = np.empty(n, dtype=bool)
    change[0] = True
    change[1:] = sv[1:] != sv[:-1]
    starts = np.flatnonzero(change)
    ends = np.empty_like(starts)
    ends[:-1] = starts[1:]
    ends[-1] = n
    avg = (starts + ends + 1) / 2.0
    out = np.empty(n, dtype=float)
    out[o] = np.repeat(avg, ends - starts)
    return out


def _pearson_np(x: np.ndarray, y: np.ndarray) -> float:
    if x.size < 2:
        return np.nan
    dx = x - x.mean()
    dy = y - y.mean()
    den = math.sqrt(float((dx * dx).sum()) * float((dy * dy).sum()))
    if not (den > 0):
        return np.nan
    return float((dx * dy).sum() / den)


def _build_fast_ctx(ctx: dict) -> dict:
    """一次性展开截面矩阵到逐日 numpy 数组，避免逐因子逐日 pandas reindex（R 性能：473 因子）。"""
    stat_df = ctx["stat_df"]
    exec_df = ctx["exec_df"]
    valid_dates = ctx["valid_dates"]
    by_date = ctx["by_date"]
    ref_series = ctx["ref_series"]
    cols = stat_df.columns
    col_pos = {c: i for i, c in enumerate(cols)}
    stat_mat = stat_df.reindex(index=valid_dates, columns=cols).to_numpy(dtype=float)
    exec_mat = exec_df.reindex(index=valid_dates, columns=cols).to_numpy(dtype=float)
    ref_mat = None
    if ref_series:
        ref_mat = np.full(stat_mat.shape, np.nan, dtype=float)
        for i, d in enumerate(valid_dates):
            s = ref_series.get(d)
            if s is not None:
                ref_mat[i] = s.reindex(cols).to_numpy(dtype=float)
    mem_pos, stat_m, exec_m, ref_m = [], [], [], []
    for i, d in enumerate(valid_dates):
        codes = by_date.get(d, (set(), {}))[0]
        pos = np.array(sorted(col_pos[c] for c in codes if c in col_pos), dtype=np.int64)
        mem_pos.append(pos)
        stat_m.append(stat_mat[i, pos])
        exec_m.append(exec_mat[i, pos])
        if ref_mat is not None:
            ref_m.append(ref_mat[i, pos])
    return {"cols": cols, "valid_dates": valid_dates, "mem_pos": mem_pos,
            "stat_m": stat_m, "exec_m": exec_m,
            "ref_m": ref_m if ref_mat is not None else None}


def evaluate_one(item: dict, df: pd.DataFrame | None, error: str | None,
                 ctx: dict, meta: dict) -> dict:
    """单因子算 G1–G7 与 Bonferroni 判定（流式调用）。"""
    valid_dates = ctx["valid_dates"]
    fid = item["factor_id"]
    errors = {fid: error} if error else {}
    fast = ctx.get("_fast")
    if fast is None:
        fast = _build_fast_ctx(ctx)
        ctx["_fast"] = fast
    ics, rics, gross, gross_execs, turns, monos, corrs = [], [], [], [], [], [], []
    n_mem_total, n_pairs = 0, 0
    prev_pos, prev_w = None, None
    if df is not None and not df.empty:
        present_i = [i for i, d in enumerate(valid_dates) if d in df.index]
        if present_i:
            fmat = df.reindex(index=[valid_dates[i] for i in present_i],
                              columns=fast["cols"]).to_numpy(dtype=float)
            for k, i in enumerate(present_i):
                pos = fast["mem_pos"][i]
                if pos.size == 0:
                    continue
                fm = fmat[k, pos]
                rm = fast["stat_m"][i]
                n_mem_total += int(pos.size)
                fin = np.isfinite(fm) & np.isfinite(rm)
                nvalid = int(fin.sum())
                if nvalid < 30:
                    continue
                fv = fm[fin]
                rv = rm[fin]
                ic = _pearson_np(fv, rv)
                if not np.isfinite(ic):
                    continue
                ric = _pearson_np(_rank_avg(fv), _rank_avg(rv))
                q = max(1, nvalid // 5)
                order = np.argsort(-fv, kind="stable")
                top_i, bot_i = order[:q], order[-q:]
                g = float(rv[top_i].mean() - rv[bot_i].mean())
                qs = np.array([rv[order[j * q:(j + 1) * q]].mean() for j in range(5)], dtype=float)
                mono = _pearson_np(np.arange(5, dtype=float), _rank_avg(qs))
                g_ex = np.nan
                em = fast["exec_m"][i][fin]
                et, eb = em[top_i], em[bot_i]
                et, eb = et[np.isfinite(et)], eb[np.isfinite(eb)]
                if et.size and eb.size:
                    g_ex = float(et.mean() - eb.mean())
                corr_ref = np.nan
                if fast["ref_m"] is not None:
                    rf = fast["ref_m"][i][fin]
                    cok = np.isfinite(rf)
                    if int(cok.sum()) >= 30:
                        corr_ref = _pearson_np(_rank_avg(fv[cok]), _rank_avg(rf[cok]))
                n_pairs += nvalid
                ics.append(ic)
                rics.append(ric)
                gross.append(g)
                gross_execs.append(g_ex)
                monos.append(mono)
                corrs.append(corr_ref)
                keep = np.isfinite(fm)
                nw = int(keep.sum())
                w = np.zeros(pos.size, dtype=float)
                if nw > 0:
                    r = _rank_avg(fm[keep]) - 1.0
                    raw = nw - r
                    sm = float(raw.sum())
                    if sm != 0:
                        w[keep] = raw / sm
                if prev_pos is not None:
                    idx = np.searchsorted(prev_pos, pos)
                    ok = idx < prev_pos.size
                    ok[ok] &= prev_pos[idx[ok]] == pos[ok]
                    if ok.any():
                        turns.append(float(0.5 * np.abs(w[ok] - prev_w[idx[ok]]).sum()))
                    else:
                        turns.append(0.0)
                prev_pos, prev_w = pos, w
    n = len(ics)
    if n < 20:
        return _empty_row(item, errors.get(fid, "样本不足（有效截面 <20 期）"), meta)
    ics_a = np.array(ics, dtype=float)
    rics_a = np.array(rics, dtype=float)
    ic = float(ics_a.mean())
    ric = float(rics_a.mean())
    ic_std = float(ics_a.std(ddof=1))
    icir = ic / ic_std if ic_std > 0 else np.nan
    P = 50.0  # 日频 H=5 → 250/5 = 50（SL-AR-042 §2.2）
    icir_ann = icir * math.sqrt(P)
    t_raw = icir * math.sqrt(n)
    t_eff = t_raw / math.sqrt(H)  # 重叠样本 T_eff = T/H
    p = float(2 * stats.norm.sf(abs(t_eff))) if np.isfinite(t_eff) else np.nan
    alpha_bonf = meta["alpha_bonf"]
    pass_bonf = bool(np.isfinite(p) and p <= alpha_bonf)
    pass_sens = bool(np.isfinite(p) and p <= meta["alpha_sensitivity_254"])
    turnover = float(np.mean(turns)) if turns else np.nan
    gross_ret = float(np.mean(gross))
    gross_ret_exec = float(np.mean(gross_execs)) if gross_execs else np.nan
    cost10 = (turnover * ROUNDTRIP_BPS[0] / 10000.0) if np.isfinite(turnover) else np.nan
    cost20 = (turnover * ROUNDTRIP_BPS[1] / 10000.0) if np.isfinite(turnover) else np.nan
    net10 = gross_ret - cost10
    net20 = gross_ret - cost20
    net10_exec = gross_ret_exec - cost10 if np.isfinite(gross_ret_exec) else np.nan
    net20_exec = gross_ret_exec - cost20 if np.isfinite(gross_ret_exec) else np.nan
    # G5 主判用可执行（可成交、顺延≤2日/逾期弃单后）毛收益扣成本；统计标签版并列供审查
    g5_ret = net10_exec if np.isfinite(net10_exec) else net10
    # G6：decay（交易日窗口 1 vs 5 vs 10 vs 20）诊断与近/早期比值
    recent = ics_a[-60:]
    early = ics_a[:126]
    decay = float(recent.mean() / early.mean()) if len(early) >= 126 and early.mean() != 0 else np.nan
    g1 = bool(ic >= 0.03 and ric >= 0.03)
    g2 = bool(np.isfinite(icir_ann) and icir_ann >= 0.5)
    g3 = bool(np.isfinite(t_eff) and abs(t_eff) >= 2.0)
    g5 = bool(np.isfinite(g5_ret) and g5_ret > 0)
    g6 = bool(np.isfinite(decay) and decay >= 0.5)
    mono = float(np.nanmean(monos)) if monos else np.nan
    corr_max = float(np.nanmax(np.abs(corrs))) if corrs else np.nan
    g7 = (bool(corr_max <= 0.7) if np.isfinite(corr_max) else None)
    gates = {"G1": g1, "G2": g2, "G3": g3, "G4": None, "G5": g5, "G6": g6, "G7": g7}
    reasons = []
    if fid in errors:
        reasons.append("不可计算：" + errors[fid])
    if not g1:
        reasons.append("G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）")
    if not g2:
        reasons.append("G2 否决（年化 ICIR<0.5）")
    if not g3:
        reasons.append("G3 否决（|t_eff|<2）")
    if not g5:
        reasons.append("G5 否决（货币净收益≤0）")
    if not g6:
        reasons.append("G6 否决（decay<0.5 或早期样本不足）")
    if g7 is False:
        reasons.append(f"G7 相关性否决（|corr|={corr_max:.3f} > 0.7，对 custom_factor_registry.gtja191_171）")
    if not pass_bonf:
        reasons.append(f"Bonferroni 主判不显著（p={p:.3g} > α_Bonf={alpha_bonf:.6g}）")
    passed = g1 and g2 and g3 and g5 and g6 and (g7 is not False) and pass_bonf
    row = {
        "factor_id": fid, "original_name": fid, "group": item["group"],
        "library": item["library"], "cells": 1, "direction": item["direction"],
        "horizon": H, "dedup_map": "custom_factor_registry.gtja191_171 → gtja191_171"
                     if fid == "gtja191_171" else "none",
        "computable": fid not in errors, "error": errors.get(fid),
        "periods": n, "sample_in": int(n_pairs),
        "sample_out_excluded": int(max(0, n_mem_total - n_pairs)),
        "sample_universe_member_periods": int(n_mem_total),
        "ic": ic, "rankic": ric, "icir_raw": icir, "icir_ann": icir_ann,
        "t_raw": t_raw, "t_eff": t_eff, "overlap_adjusted": True,
        "p_value": p, "alpha_bonf": alpha_bonf, "pass_main": pass_bonf,
        "alpha_sensitivity_254": meta["alpha_sensitivity_254"],
        "pass_sensitivity_254": pass_sens,
        "sensitivity_downgrade": bool(pass_bonf and not pass_sens),
        "turnover": turnover,
        "gross_ret": gross_ret_exec if np.isfinite(gross_ret_exec) else gross_ret,
        "gross_ret_stat": gross_ret, "gross_ret_exec": gross_ret_exec,
        "cost_drag_slip10": cost10, "cost_drag_slip20": cost20,
        "net_ret_slip10": net10_exec if np.isfinite(net10_exec) else net10,
        "net_ret_slip20": net20_exec if np.isfinite(net20_exec) else net20,
        "net_ret_stat_slip10": net10, "net_ret_stat_slip20": net20,
        "net_ret_exec_slip10": net10_exec, "net_ret_exec_slip20": net20_exec,
        "g5_ret_used": g5_ret,
        "decay": decay, "decay_recent_window": 60, "decay_early_window": 126,
        "corr_max": corr_max, "monotonicity": mono,
        "gates": gates, "passed": passed, "reject_reason": "; ".join(reasons),
    }
    return row

def _empty_row(item: dict, reason: str, meta: dict) -> dict:
    return {
        "factor_id": item["factor_id"], "original_name": item["factor_id"],
        "group": item["group"], "library": item["library"], "cells": 1,
        "direction": item["direction"], "horizon": H, "dedup_map": "none",
        "computable": False, "error": reason, "periods": 0, "sample_in": 0,
        "sample_out_excluded": 0, "sample_universe_member_periods": 0,
        "ic": None, "rankic": None, "icir_raw": None,
        "icir_ann": None, "t_raw": None, "t_eff": None, "overlap_adjusted": True,
        "p_value": None, "alpha_bonf": meta["alpha_bonf"], "pass_main": False,
        "alpha_sensitivity_254": meta["alpha_sensitivity_254"],
        "pass_sensitivity_254": False, "sensitivity_downgrade": False,
        "turnover": None, "gross_ret": None, "gross_ret_stat": None,
        "gross_ret_exec": None, "cost_drag_slip10": None,
        "cost_drag_slip20": None, "net_ret_slip10": None, "net_ret_slip20": None,
        "net_ret_stat_slip10": None, "net_ret_stat_slip20": None,
        "net_ret_exec_slip10": None, "net_ret_exec_slip20": None,
        "g5_ret_used": None,
        "decay": None, "decay_recent_window": 60, "decay_early_window": 126,
        "corr_max": None, "monotonicity": None,
        "gates": {k: False for k in ("G1", "G2", "G3", "G4", "G5", "G6", "G7")},
        "passed": False, "reject_reason": reason,
    }


def _holm_bh_diagnostics(all_rows: list[dict], alpha: float = 0.05) -> dict:
    """Holm step-down 与 BH(FDR 0.05) 诊断（不替代 Bonferroni 主判，不设第三套门槛）。"""
    cand = [(r["factor_id"], float(r["p_value"])) for r in all_rows
            if r.get("p_value") is not None and np.isfinite(r["p_value"])]
    order = sorted(cand, key=lambda x: (x[1], x[0]))
    n = len(order)
    for r in all_rows:
        r["p_holm"] = None
        r["p_bh"] = None
        r["pass_holm"] = False
        r["pass_bh"] = False
    holm_adj, bh_adj = [0.0] * n, [0.0] * n
    running = 0.0
    for i, (_, p) in enumerate(order, start=1):
        running = max(running, min(1.0, (n - i + 1) * p))
        holm_adj[i - 1] = running
    running = 1.0
    for i in range(n - 1, -1, -1):
        running = min(running, min(1.0, n / (i + 1) * order[i][1]))
        bh_adj[i] = running
    row_map = {r["factor_id"]: r for r in all_rows}
    for (fid, _), pa, pb in zip(order, holm_adj, bh_adj):
        r = row_map[fid]
        r["p_holm"] = float(pa)
        r["p_bh"] = float(pb)
        r["pass_holm"] = bool(pa <= alpha)
        r["pass_bh"] = bool(pb <= alpha)
    return {
        "alpha": alpha, "m_family": n,
        "method": "Holm step-down / BH step-up (FDR 0.05) over batch computable p-values; diagnostic only, not a gate",
        "holm_passed": [f for (f, _), pa in zip(order, holm_adj) if pa <= alpha],
        "bh_passed": [f for (f, _), pb in zip(order, bh_adj) if pb <= alpha],
    }


def run_screen() -> dict:
    """执行一次性全量 IS 过筛，返回完整结果并落 data/sl2/（不入 git）。"""
    meta = verify_freeze()
    con = _ro_conn()
    try:
        base = con.execute(
            "SELECT adj_factor FROM stock_daily WHERE adj_factor IS NOT NULL AND adj_factor>0 "
            "ORDER BY trade_date DESC LIMIT 1"
        ).fetchone()
        if not base:
            raise RuntimeError("全库无有效 adj_factor，拒绝起跑")
        base_factor = float(base[0])
        panel = _load_daily(con, DATA_START, IS_END, base_factor)
        cal = _calendar(con, DATA_START, IS_END)
        trad = _tradability(con, DATA_START, IS_END)
        by_date, rebs = _pit_snapshots(con, panel["dates"])
    finally:
        con.close()
    print(f"[screen] data loaded rows={panel['rows']} dates={len(panel['dates'])}", flush=True)
    dates = panel["dates"]
    wf = WideFrame(panel["fields"], dates)
    xs = _make_xs()
    # 信号日：PIT 快照日且在行情日历内，且距末日 >= H+1（保证 t+1+H 有行情）
    signal_dates = [d for d in dates if d in by_date and d in cal
                    and cal.index(d) + 1 + H < len(cal)]
    with open(ROSTER, encoding="utf-8") as fh:
        roster_items = json.load(fh)["factors"]
    print(f"[screen] pit done rebs={len(rebs)} signal_dates={len(signal_dates)}", flush=True)
    ctx = prepare_eval(by_date, cal, trad,
                       panel["fields"]["open"], panel["fields"]["close"],
                       signal_dates, wf)
    print("[screen] eval prepared, start 473 factors", flush=True)
    all_rows = []
    for _idx, (fid, val, err) in enumerate(iter_factor_values(wf, xs), 1):
        if _idx % 25 == 0:
            print(f"[screen] progress {_idx}/473", flush=True)
        item = next(x for x in roster_items if x["factor_id"] == fid)
        all_rows.append(evaluate_one(item, val, err, ctx, meta))
    mt_diag = _holm_bh_diagnostics(all_rows)
    passed_rows = [r for r in all_rows if r["passed"]]
    rejected_rows = [r for r in all_rows if not r["passed"]]
    evaluated = {"passed": passed_rows, "rejected": rejected_rows, "all": all_rows,
                 "exec_stats": {"stat_dates": len(ctx["valid_dates"]),
                                 "exec_dates": len(ctx["exec_df"]),
                                 "logs_total": len(ctx["logs"]),
                                 "dropped_untradable": ctx["dropped_count"],
                                 "executed_count": ctx.get("executed_count", 0),
                                 "defer_counts": ctx.get("defer_counts", {}),
                                 "anchor": {
                                     "stat": "open(t+1)→open(t+1+H)",
                                     "exec": "open(t+1+defer_e)→open(t+1+H+defer_x), 各自顺延≤2交易日"}}}
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = {
        "mode": "screen", "batch": FROZEN_BATCH,
        "n_factors": len(roster_items),
        "frozen_doc_path": FROZEN_DOC, "roster_path": ROSTER,
        "m_cum": FROZEN_M_CUM, "m_batch": FROZEN_M_BATCH, "m": FROZEN_M,
        "alpha_bonf": meta["alpha_bonf"],
        "alpha_sensitivity_254": meta["alpha_sensitivity_254"],
        "multiple_testing_diagnostics": mt_diag,
        "seed": SEED, "interpreter": sys.executable,
        "is_window": [IS_START, IS_END], "lookback_days": LOOKBACK_DAYS,
        "horizon": H, "base_factor": base_factor,
        "freeze": meta, "code_path": os.path.abspath(__file__),
        "entrypoint": "scripts/sldev069_panel_screen.py screen",
        "pit_rebalances": len(rebs), "signal_dates": len(signal_dates),
        "universe_rows_loaded": panel["rows"],
        "computable": sum(1 for r in evaluated["all"] if r["computable"]),
        "incomputable": sum(1 for r in evaluated["all"] if not r["computable"]),
        "passed_count": len(evaluated["passed"]),
        "rejected_count": len(evaluated["rejected"]),
        "total_cells": len(evaluated["all"]),
        "exec_stats": evaluated["exec_stats"],
        "passed_list": evaluated["passed"],
        "rejected_list": evaluated["rejected"],
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    jp = os.path.join(OUT_DIR, f"screen_{ts}.json")
    mp = os.path.join(OUT_DIR, f"screen_{ts}.md")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    with open(mp, "w", encoding="utf-8") as fh:
        fh.write(f"# SL-2 全量 IS 过筛清单（{FROZEN_BATCH}）\n\n")
        fh.write(f"- 批次：{FROZEN_BATCH}｜n_factors={len(roster_items)}｜m=643｜α_Bonf={meta['alpha_bonf']:.6g}\n")
        fh.write(f"- 窗口：{IS_START} ~ {IS_END}｜H={H}｜信号日 {len(signal_dates)}｜"
                 f"格数 {out['total_cells']}｜可计算 {out['computable']}｜不可计算 {out['incomputable']}\n")
        fh.write(f"- 通过 {out['passed_count']}｜淘汰 {out['rejected_count']}（并列登记，防复活）\n")
        fh.write(f"- Holm 诊断通过 {len(mt_diag['holm_passed'])}：{', '.join(mt_diag['holm_passed']) or '无'}｜"
                 f"BH(FDR 0.05) 诊断通过 {len(mt_diag['bh_passed'])}：{', '.join(mt_diag['bh_passed']) or '无'}"
                 f"（仅诊断，不替代 Bonferroni 主判）\n\n")
        fh.write("## 通过清单\n\n")
        fh.write("| factor_id | group | IC | RankIC | ICIR_ann | t_eff | p | net_ret(10bp) | decay |\n")
        fh.write("|---|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in evaluated["passed"]:
            fh.write(f"| {r['factor_id']} | {r['group']} | {r['ic']:.5f} | {r['rankic']:.5f} | "
                     f"{r['icir_ann']:.4f} | {r['t_eff']:.3f} | {r['p_value']:.3g} | "
                     f"{r['net_ret_slip10']:.6f} | {r['decay']:.4f} |\n")
        fh.write("\n## 淘汰清单（全量并列登记）\n\n")
        fh.write("| factor_id | group | IC | RankIC | 理由 |\n|---|---|---:|---:|---|\n")
        for r in evaluated["rejected"]:
            ic = f"{r['ic']:.5f}" if r["ic"] is not None else "NA"
            ric = f"{r['rankic']:.5f}" if r["rankic"] is not None else "NA"
            fh.write(f"| {r['factor_id']} | {r['group']} | {ic} | {ric} | {r['reject_reason'][:140]} |\n")
    out["artifacts"] = {"json": jp, "markdown": mp}
    print(json.dumps({k: out[k] for k in ("batch", "total_cells", "computable", "incomputable",
                                          "passed_count", "rejected_count", "signal_dates",
                                          "exec_stats", "artifacts")}, ensure_ascii=False, indent=1))
    return out
