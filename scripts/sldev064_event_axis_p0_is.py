#!/usr/bin/env python
"""SL-DEV-064 · 分钟线事件轴 P0 七构造 IS 六门诊断

派单：虚拟团队/流转/派单-SL-DEV-064-事件轴P0七构造IS六门诊断-开发.md（#5056 / SL-338）
上游设计：虚拟团队/流转/交付-SL-DEV-063-事件轴可行性盘点与预注册设计-开发.md §三 + §十一（§十一 优先）

边界（派单 §一/§七 写死，本脚本不越界）：
- 只实现 7 个构造：A-1/A-2/A-3/A-4/B-1/B-2/B-3（B-3 为事件研究，非截面因子）。
  公式/方向/窗口与 063 §三 逐字一致；不加第 8 个、不做 C/D、不改参数。
- 时点唯一源 063 §十一：
    当日收盘后全日条件 D 通过（48 根 5m 齐、0935/1500 在位、零量 >24 整日剔除、不插补）
    → 输入可得性已证、S≥V 冻结 → t+1 开盘 O[t+1] 入场
    R_open(t,k) = C[t+1+k] / O[t+1] − 1, k ∈ {2,3,5}（5 日为主窗）
    R_close(t,k) = C[t+k] / C[t] − 1 只作 061 对照列，不进判据。
    交易日偏移一律按**市场交易日历**（不跳过个股停牌日另找有价日）。
- 分钟库只读 URI（file:...mode=ro&immutable=1），按 code 分块走主键聚簇；
  禁全表扫 / 禁 count(*) / 禁 integrity_check / 只用 5m。
- 复权：单口径 HFQ（复用 sldev057.build_hfq_panel 与 src.factors.pipeline.load_hfq）。
- 名册：universe_snapshot_pit（included=1），按 as-of（rebalance_date ≤ t 的最近一期）。
- 门：G1 IC 与 RankIC 同号且 RankIC>0；G2 ICIR>0.5；G3 |t|>2；G5 换手（validation 的
  G5 近似口径）：扣双边千三 net>=0；G6 有效期数>=186 且近 6 月 IC 不衰减（validation）；
  G7 与池（gtja191_171/alpha101_040/gtja191_144）截面值相关 |ρ|<0.5。
- 节点 14（同轴 |ρ|>0.8 只保留 ICIR 高者）与节点 15（与 061 六因子逐期 IC 相关 |ρ|>0.6
  → 截面残差化并报前后两套）。两口径并列：① 逐期 IC 相关 ② 截面值相关。
- 多重检验 m=13（为 C/D 预留），α=0.05/13；迭代轮数=1；不跑 OOS、禁 --official、零写库。
"""
from __future__ import annotations

import argparse
import bisect
import importlib.util
import json
import math
import os
import sys
import time
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def _load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- 复用既有模块（只 import，不改它们） ----
s57 = _load_mod(os.path.join(_SCRIPTS, "sldev057_pead_margin_is.py"), "sldev057")
s61 = _load_mod(os.path.join(_SCRIPTS, "sldev061_minute_intraday_is.py"), "sldev061")
validation = s61.validation
pipeline = s57.pipeline

MAIN_DB = s61.MAIN_DB
MIN_DB = s61.MIN_DB
MINUTE_START = s61.MINUTE_START      # 2024-11-01（分钟库实测起点 2024-11-12）
MINUTE_END = s61.MINUTE_END          # 2026-11-30（数据实到 2026-11-09）
EVAL_START = s61.EVAL_START          # 2024-11-01
EVAL_END = s61.EVAL_END              # 2026-11-30
MIN_N = s61.MIN_N                    # 30
COST_PER_SIDE = s61.COST_PER_SIDE    # 0.003，只用于说明（G5 用 validation）
EXISTING_FACTORS = list(s57.EXISTING_FACTORS)  # G7 池 3 个

# ---- 预注册常量（改即作废本轮） ----
M_TESTS = 13
ALPHA = 0.05 / M_TESTS
ITERS = 1
WINDOWS = (5, 2, 3)          # 5 日为主窗
EPS_PRICE = 1e-8             # A-4 分母 ε（价格单位）
GAP_MIN = 0.002              # A-4 仅在 |gap| >= 0.2% 取值
WINSOR = 3.0                 # A-4 winsorize 到 ±3
G7_THRESH = 0.5
NODE14_THRESH = 0.8
NODE15_THRESH = 0.6
G6_MIN_PERIODS = 186

# 预注册构造（公式/方向/轴 = 064 派单 §一 + 063 §三 逐字）
CONSTRUCTIONS = [
    {"id": "A-1", "name": "ax_open5_ret", "axis": "A", "dir": -1, "kind": "cross",
     "formula": "close0935 / open0935 - 1"},
    {"id": "A-2", "name": "ax_open30_vwap_dev", "axis": "A", "dir": +1, "kind": "cross",
     "formula": "(sum(amt 0935..1000) / sum(vol 0935..1000)) / open0935 - 1"},
    {"id": "A-3", "name": "ax_open_vol_share", "axis": "A", "dir": -1, "kind": "cross",
     "formula": "sum(amt 0935) / sum(amt day)"},
    {"id": "A-4", "name": "ax_gap_extend", "axis": "A", "dir": -1, "kind": "cross",
     "formula": "(close1000-open0935)/(|open0935-prev_close_hfq|+eps)*sign(open0935-prev_close_hfq)"},
    {"id": "B-1", "name": "ax_tail_signed_share", "axis": "B", "dir": -1, "kind": "cross",
     "formula": "sum(amt*sign(close-open) 1435..1500) / sum(amt day)"},
    {"id": "B-2", "name": "ax_tail_vol_ratio", "axis": "B", "dir": -1, "kind": "cross",
     "formula": "sum(amt 1435..1500) / (sum(amt day) * 6/48)"},
    {"id": "B-3", "name": "ax_tail_carry", "axis": "B", "dir": +1, "kind": "event",
     "formula": "event study: sign(r_tail30) groups vs t+1 overnight r_on[t+1]"},
]

OPEN30_TIMES = ["0935", "0940", "0945", "0950", "0955", "1000"]
TAIL_TIMES = ["1435", "1440", "1445", "1450", "1455", "1500"]


# --------------------------------------------------------------------------- #
# 1) 分钟 5m → 064 日频构造值（按 code 分块走主键聚簇，只读）
# --------------------------------------------------------------------------- #
def load_minute_daily64(con_min, mcode: str) -> dict | None:
    """读该票 [MINUTE_START, MINUTE_END] 的 5m 分钟线，返回 064 构造所需日频值。

    有效日（节点 1–2）：当日 5m bar 数 == 48 且 0935/1500 在位，且零量 bar
    （amount==0 或 volume==0）<= 24；零量 >24 整日剔除；缺根/不插补。
    """
    rows = con_min.execute(
        "SELECT trade_date, bar_time, open, close, volume, amount FROM min_bar "
        "WHERE code=? AND freq='5m' AND trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date, bar_time",
        (mcode, MINUTE_START, MINUTE_END),
    ).fetchall()
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["trade_date", "bar_time", "open", "close",
                                     "volume", "amount"])
    df["trade_date"] = df["trade_date"].astype(str)
    df["bar_time"] = df["bar_time"].astype(str)
    for c in ("open", "close", "volume", "amount"):
        df[c] = df[c].astype(float)
    df["volume"] = df["volume"].fillna(0.0)
    df["amount"] = df["amount"].fillna(0.0)

    g = df.groupby("trade_date", sort=True)
    nbars = g.size()
    first_bt = g["bar_time"].first().reindex(nbars.index)
    last_bt = g["bar_time"].last().reindex(nbars.index)
    zbar = ((df["amount"] == 0) | (df["volume"] == 0))
    zcnt = zbar.groupby(df["trade_date"]).sum().reindex(nbars.index).fillna(0)

    dates = nbars.index.to_numpy(dtype=str)

    def at(t: str, col: str) -> pd.Series:
        s = df.loc[df["bar_time"] == t, ["trade_date", col]]
        s = s.drop_duplicates("trade_date").set_index("trade_date")[col]
        return s.reindex(nbars.index).astype(float)

    open0935 = at("0935", "open")
    close0935 = at("0935", "close")
    close1000 = at("1000", "close")
    close1430 = at("1430", "close")
    close1500 = at("1500", "close")
    amt_0935 = at("0935", "amount")
    vol_0935 = at("0935", "volume")

    amt_all = g["amount"].sum().reindex(nbars.index)
    m30 = df["bar_time"].isin(OPEN30_TIMES)
    amt_open30 = df[m30].groupby("trade_date")["amount"].sum().reindex(nbars.index).fillna(0.0)
    vol_open30 = df[m30].groupby("trade_date")["volume"].sum().reindex(nbars.index).fillna(0.0)
    tail = df["bar_time"].isin(TAIL_TIMES)
    tdf = df[tail].copy()
    tdf["signed_amt"] = tdf["amount"] * np.sign(tdf["close"] - tdf["open"]).fillna(0.0)
    tail_amt = tdf.groupby("trade_date")["amount"].sum().reindex(nbars.index).fillna(0.0)
    tail_signed = tdf.groupby("trade_date")["signed_amt"].sum().reindex(nbars.index).fillna(0.0)

    valid = ((nbars == 48) & (first_bt == "0935") & (last_bt == "1500")
             & (zcnt <= 24))
    valid = valid.to_numpy(dtype=bool)

    with np.errstate(divide="ignore", invalid="ignore"):
        a1 = (close0935 / open0935 - 1.0).to_numpy(dtype=float)
        vwap = (amt_open30 / vol_open30).to_numpy(dtype=float)
        a2 = np.where(vol_open30.to_numpy() > 0, vwap / open0935.to_numpy(dtype=float) - 1.0, np.nan)
        a3 = np.where(amt_all.to_numpy() > 0, amt_0935.to_numpy() / amt_all.to_numpy(), np.nan)
        b1 = np.where(amt_all.to_numpy() > 0, tail_signed.to_numpy() / amt_all.to_numpy(), np.nan)
        b2 = np.where(amt_all.to_numpy() > 0,
                      tail_amt.to_numpy() / (amt_all.to_numpy() * 6.0 / 48.0), np.nan)
        # r_tail30 = close1500 / close1430 - 1；零量端 bar 不进收益序列 → NaN
        z1430 = (at("1430", "volume").to_numpy() > 0) & (close1430.to_numpy() > 0)
        z1500 = (at("1500", "volume").to_numpy() > 0) & (close1500.to_numpy() > 0)
        rt30 = close1500.to_numpy(dtype=float) / close1430.to_numpy(dtype=float) - 1.0
        rt30 = np.where(z1430 & z1500, rt30, np.nan)

    out = {
        "dates": dates[valid],
        "A1": a1[valid], "A2": a2[valid], "A3": a3[valid],
        "B1": b1[valid], "B2": b2[valid], "r_tail30": rt30[valid],
        "open0935": open0935.to_numpy(dtype=float)[valid],
        "close1000": close1000.to_numpy(dtype=float)[valid],
        "stats": {
            "days_all": int(len(nbars)),
            "days_valid": int(valid.sum()),
            "days_zero_gt24": int((zcnt > 24).sum()),
            "days_bars_ne48": int((nbars != 48).sum()),
        },
    }
    return out


# --------------------------------------------------------------------------- #
# 2) 市场交易日历 / PIT 名册
# --------------------------------------------------------------------------- #
def load_calendar(con_main) -> list[str]:
    rows = con_main.execute(
        "SELECT DISTINCT trade_date FROM stock_daily "
        "WHERE trade_date>=? AND trade_date<=? ORDER BY trade_date",
        ("2024-10-01", "2026-12-31"),
    ).fetchall()
    return [r[0] for r in rows]


def load_pit(con_main):
    """universe_snapshot_pit（included=1）→ {snapshot_date: set(codes)}。"""
    out: dict[str, set] = defaultdict(set)
    for rd, code in con_main.execute(
            "SELECT rebalance_date, code FROM universe_snapshot_pit WHERE included=1"):
        out[str(rd)].add(code)
    return out


def roster_asof(snap_dates: list[str], pit: dict[str, set], t: str) -> set:
    i = bisect.bisect_right(snap_dates, t) - 1
    if i < 0:
        return set()
    return pit[snap_dates[i]]


# --------------------------------------------------------------------------- #
# 3) 前向收益（t+1 开盘入场 / 061 对照 R_close）与 A-4 跨日量
# --------------------------------------------------------------------------- #
def build_forward_and_a4(con_main, codes, rbs, cal, d64_cache, cidx, A4_raw,
                         progress_every: int = 500):
    P, C = len(rbs), len(codes)
    cal_pos = {d: i for i, d in enumerate(cal)}
    rb_pos = np.array([cal_pos.get(d, -1) for d in rbs], dtype=int)
    Rb = {k: np.full((P, C), np.nan) for k in WINDOWS}      # R_open
    Rc = {k: np.full((P, C), np.nan) for k in WINDOWS}      # R_close（061 对照）
    r_on_next = np.full((P, C), np.nan)
    prev_close = np.full((P, C), np.nan)
    adj_ratio = np.full((P, C), np.nan)
    t0 = time.time()
    n_ok = 0
    for j, code in enumerate(codes):
        if j and j % progress_every == 0:
            print(f"  [hfq] {j}/{C} codes, {time.time() - t0:.0f}s", flush=True)
        try:
            hfq = pipeline.load_hfq(code, MAIN_DB)
        except Exception:  # noqa: BLE001
            continue
        if len(hfq) < 2:
            continue
        hfq = hfq.sort_values("trade_date").reset_index(drop=True)
        dut = pd.to_datetime(hfq["trade_date"].astype(str)).dt.strftime("%Y-%m-%d").to_numpy()
        pos = np.array([cal_pos.get(d, -1) for d in dut], dtype=int)
        ok = pos >= 0
        if not ok.any():
            continue
        full_o = np.full(len(cal), np.nan)
        full_c = np.full(len(cal), np.nan)
        full_a = np.full(len(cal), np.nan)
        full_o[pos[ok]] = hfq["open"].to_numpy(dtype=float)[ok]
        full_c[pos[ok]] = hfq["close"].to_numpy(dtype=float)[ok]
        if "adj_factor" in hfq.columns:
            full_a[pos[ok]] = hfq["adj_factor"].to_numpy(dtype=float)[ok]
        ncal = len(cal)
        base = rb_pos.copy()
        okp = base >= 0
        t1 = np.where(okp, base + 1, -1)
        o1 = np.where((t1 >= 0) & (t1 < ncal), full_o[np.clip(t1, 0, ncal - 1)], np.nan)
        c_t = np.where(okp, full_c[np.clip(base, 0, ncal - 1)], np.nan)
        prev = np.where((base - 1 >= 0), full_c[np.clip(base - 1, 0, ncal - 1)], np.nan)
        a_t = np.where(okp, full_a[np.clip(base, 0, ncal - 1)], np.nan)
        a_p = np.where((base - 1 >= 0), full_a[np.clip(base - 1, 0, ncal - 1)], np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            ron = o1 / c_t - 1.0
            adjr = a_t / a_p
            r_on_next[:, j] = ron
            prev_close[:, j] = prev
            adj_ratio[:, j] = adjr
            for k in WINDOWS:
                tk = np.where(okp, base + 1 + k, -1)
                ck = np.where((tk >= 0) & (tk < ncal), full_c[np.clip(tk, 0, ncal - 1)], np.nan)
                Rb[k][:, j] = ck / o1 - 1.0
                tc = np.where(okp, base + k, -1)
                ckc = np.where((tc >= 0) & (tc < ncal), full_c[np.clip(tc, 0, ncal - 1)], np.nan)
                Rc[k][:, j] = ckc / c_t - 1.0
        n_ok += 1

        # ---- A-4（需要分钟 open0935/close1000 + HFQ 前收/复权比）----
        d = d64_cache.get(code)
        if d is not None:
            dmap = {str(x): i for i, x in enumerate(d["dates"])}
            for p in range(P):
                i = dmap.get(str(rbs[p]))
                if i is None:
                    continue
                if not (np.isfinite(prev[p]) and np.isfinite(adjr[p])
                        and np.isfinite(a_t[p]) and a_t[p] > 0):
                    # 无 HFQ 跨日基准 → A-4 NaN（其它构造不受影响）
                    continue
                o935 = d["open0935"][i]
                c1000 = d["close1000"][i]
                if not (np.isfinite(o935) and np.isfinite(c1000) and o935 > 0):
                    continue
                # 把 prev_close 换到 t 日复权基准：prev_on_t = prev_close * adj_t / adj_{t-1}
                prev_t = prev[p] * adjr[p]
                gap = o935 / prev_t - 1.0
                if abs(gap) < GAP_MIN:
                    continue  # 无跳空不适用
                denom = abs(o935 - prev_t) + EPS_PRICE
                A4_raw[p, j] = (c1000 - o935) / denom * np.sign(o935 - prev_t)
    print(f"[hfq] done codes={n_ok}/{C} {time.time() - t0:.0f}s", flush=True)
    return {"Rb": Rb, "Rc": Rc, "r_on_next": r_on_next, "prev_close": prev_close,
            "adj_ratio": adj_ratio}


# --------------------------------------------------------------------------- #
# 4) 评估工具
# --------------------------------------------------------------------------- #
def make_periods(F, R, roster_idx, rbs, codes):
    """按 PIT 名册 + MIN_N 生成 periods；返回 [(p, idx_keep, f, r, codes_k)]。"""
    out = []
    for p in range(len(rbs)):
        idx = roster_idx[p]
        if len(idx) == 0:
            continue
        f = F[p, idx]
        r = R[p, idx]
        keep = np.isfinite(f) & np.isfinite(r)
        if int(keep.sum()) < MIN_N:
            continue
        codes_k = [codes[j] for j in idx[keep]]
        out.append((p, idx[keep], f[keep], r[keep], codes_k))
    return out


def eval_metrics(periods, existing=None, name="x"):
    """返回 validation 结果 + 逐期 IC + 两口径相关（existing 传 {name: 扁平值}）。"""
    ps = []
    per = []
    for (p, _idx, f, r, codes_k) in periods:
        fs = pd.Series(f, index=codes_k, dtype=float)
        rs = pd.Series(r, index=codes_k, dtype=float)
        ps.append((fs, rs))
    if not ps:
        return None
    res = validation.validate_factor_cross_sectional(name, ps, existing_factors=existing)
    # 逐期 IC/rankic（对齐 periods 顺序）
    for (p, _idx, f, r, codes_k) in periods:
        bb, nn = validation.cross_sectional_ic_one_period(
            pd.Series(f, index=codes_k, dtype=float),
            pd.Series(r, index=codes_k, dtype=float))
        per.append({"n": int(nn),
                    "ic": None if bb is None else bb["ic"],
                    "rankic": None if bb is None else bb["rankic"]})
    return res, per


def ols_residualize(y, X, add_const=True):
    """截面回归取残差；X 的 NaN 行整行剔除（返回与 y 同长，剔除位置 NaN）。"""
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    out = np.full(len(y), np.nan)
    if int(m.sum()) < MIN_N:
        return out
    Xm = X[m]
    if add_const:
        Xm = np.column_stack([np.ones(int(m.sum())), Xm])
    ym = y[m]
    try:
        beta, *_ = np.linalg.lstsq(Xm, ym, rcond=None)
        out[m] = ym - Xm @ beta
    except Exception:  # noqa: BLE001
        return np.full(len(y), np.nan)
    return out


def gate_eval(res, corr_pairs=None, alpha=ALPHA):
    """064 六门（G1/G2/G3/G5/G6/G7）+ Bonferroni（m=13）。"""
    ic = res.get("ic"); ric = res.get("rankic")
    icir = res.get("icir"); tv = res.get("t_value")
    vp = int(res.get("valid_periods") or 0)
    g1 = bool(ic is not None and ric is not None and np.isfinite(ic) and np.isfinite(ric)
              and (ic * ric > 0) and ric > 0)
    g2 = bool(icir is not None and np.isfinite(icir) and icir > 0.5)
    g3 = bool(tv is not None and np.isfinite(tv) and abs(tv) > 2.0)
    g5 = res.get("turnover_ok")  # validation 的 G5 近似口径
    g5v = res.get("turnover_value"); net = res.get("net")
    g6v = bool(vp >= G6_MIN_PERIODS)
    g6d = (res.get("gates") or {}).get("G6_IC_decay")
    # G7：与 G7 池同口径截面值相关 |ρ| < 0.5（corr_pairs 来自 validation 的池化截面值相关）
    g7 = None
    max_abs = None
    if corr_pairs is not None:
        cs = [c.get("corr") for c in corr_pairs if c.get("corr") is not None]
        if cs:
            max_abs = float(max(abs(c) for c in cs))
            g7 = bool(max_abs < G7_THRESH)
    p_raw = s61.bonferroni_p(tv, vp) if (tv is not None and np.isfinite(tv) and vp >= 3) else None
    bonf = bool(p_raw is not None and np.isfinite(p_raw) and p_raw < alpha)
    gates = {
        "G1_IC_RankIC_same_sign_rankic>0": g1,
        "G2_ICIR>0.5": g2,
        "G3_abs_t>2": g3,
        "G5_turnover_net>=0": g5,
        "G6_valid_periods>=186": g6v,
        "G6_IC_decay": g6d,
        "G7_pool_corr<0.5": g7,
    }
    known = [v for v in gates.values() if v is True or v is False]
    all_pass = (all(v is True for v in gates.values() if v is not None)
                and g5 is True and g6d is not None and g7 is not None)
    return {
        "gates": gates,
        "all_pass": bool(all_pass),
        "invalid_or_unknown_gates": [k for k, v in gates.items() if v is None],
        "G6_pending": (not g6v) or (g6d is None),
        "max_abs_pool_corr": max_abs,
        "p_raw": p_raw,
        "bonferroni_alpha": alpha,
        "bonferroni_pass": bonf,
    }


def ic_series_for_factor(F, R, roster_idx, rbs, codes):
    """计算某因子矩阵在给定 periods 下的逐期 IC（rb→ic）与有效期数。"""
    out = {}
    for (p, idx, f, r, codes_k) in make_periods(F, R, roster_idx, rbs, codes):
        fs = pd.Series(F[p, idx], index=codes_k, dtype=float)
        rs = pd.Series(R[p, idx], index=codes_k, dtype=float)
        res_p, _n = validation.cross_sectional_ic_one_period(fs, rs)
        if res_p is not None:
            out[str(rbs[p])] = float(res_p["ic"])
    return out


def pearson_on_common(a: dict, b: dict) -> tuple[float | None, int]:
    keys = sorted(set(a) & set(b))
    if len(keys) < 3:
        return None, len(keys)
    x = np.array([a[k] for k in keys], dtype=float)
    y = np.array([b[k] for k in keys], dtype=float)
    m = np.isfinite(x) & np.isfinite(y)
    if int(m.sum()) < 3 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return None, int(m.sum())
    return float(np.corrcoef(x[m], y[m])[0, 1]), int(m.sum())


def pooled_corr(F1, F2, roster_idx, rbs):
    """两构造的截面值相关（池化各期，两口径之②）。"""
    a, b = [], []
    for p in range(len(rbs)):
        idx = roster_idx[p]
        if len(idx) == 0:
            continue
        x = F1[p, idx]; y = F2[p, idx]
        m = np.isfinite(x) & np.isfinite(y)
        if int(m.sum()) < MIN_N:
            continue
        a.append(x[m]); b.append(y[m])
    if not a:
        return None, 0
    a = np.concatenate(a); b = np.concatenate(b)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return None, int(len(a))
    return float(np.corrcoef(a, b)[0, 1]), int(len(a))


# --------------------------------------------------------------------------- #
# 5) 主流程
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev064"))
    ap.add_argument("--limit-codes", type=int, default=0, help="调试：限制股票数")
    ap.add_argument("--limit-periods", type=int, default=0, help="调试：限制期数")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t_start = time.time()

    con_main = s61.connect_main()
    con_min = s61.connect_min()
    codes = s61.list_stock_codes(con_main)
    if args.limit_codes:
        codes = codes[: args.limit_codes]
    print(f"[SL-DEV-064] codes={len(codes)} {datetime.now().isoformat(timespec='seconds')}",
          flush=True)

    cal = load_calendar(con_main)
    pit = load_pit(con_main)
    snap_dates = sorted(pit)
    print(f"[cal] {len(cal)} days [{cal[0]}..{cal[-1]}]  pit snapshots={len(snap_dates)}",
          flush=True)

    # ---- 1) 分钟数据逐票加载（064 日频 + 061 六因子） ----
    t0 = time.time()
    d64_cache: dict[str, dict] = {}
    f61_cache: dict[str, dict[str, pd.Series]] = {}
    union_dates: set[str] = set()
    stats64 = {"no_minute": 0, "with_minute": 0, "no_minute_061": 0}
    for j, code in enumerate(codes):
        mcode = s61.minute_code(code)
        d = load_minute_daily64(con_min, mcode)
        if d is None:
            stats64["no_minute"] += 1
            continue
        d64_cache[code] = d
        union_dates.update(str(x) for x in d["dates"])
        stats64["with_minute"] += 1
        d61 = s61.load_minute_daily(con_min, mcode)
        if d61 is not None:
            fac = s61.build_factors(d61)
            f61_cache[code] = {k: pd.Series(v, index=d61["dates"].astype(str))
                               for k, v in fac.items()}
        else:
            stats64["no_minute_061"] += 1
        if j and j % 500 == 0:
            print(f"  [minute] {j}/{len(codes)} codes, {time.time() - t0:.0f}s",
                  flush=True)
    print(f"[minute] done {stats64} {time.time() - t0:.0f}s", flush=True)

    rbs = sorted(d for d in union_dates if EVAL_START <= d <= EVAL_END)
    if args.limit_periods:
        rbs = rbs[: args.limit_periods]
    P, C = len(rbs), len(codes)
    print(f"[panel] rbs={P} [{rbs[0] if P else '-'}..{rbs[-1] if P else '-'}] C={C}",
          flush=True)

    cidx = {c: j for j, c in enumerate(codes)}
    cal_set = set(cal)
    # 交易日历需覆盖 t+1+k 的最右端
    roster_idx = []
    for t in rbs:
        mem = roster_asof(snap_dates, pit, t)
        roster_idx.append(np.array([cidx[c] for c in mem if c in cidx], dtype=int))

    # ---- 2) 构造矩阵 ----
    F: dict[str, np.ndarray] = {c["id"]: np.full((P, C), np.nan) for c in CONSTRUCTIONS
                                if c["kind"] == "cross"}
    A4_raw = np.full((P, C), np.nan)
    r_tail30 = np.full((P, C), np.nan)
    a1_raw = np.full((P, C), np.nan)
    b3_rt = np.full((P, C), np.nan)
    rb_map = {d: i for i, d in enumerate(rbs)}
    for j, code in enumerate(codes):
        d = d64_cache.get(code)
        if d is None:
            continue
        for i, dt in enumerate(d["dates"]):
            p = rb_map.get(str(dt))
            if p is None:
                continue
            a1_raw[p, j] = d["A1"][i]
            F["A-1"][p, j] = d["A1"][i]
            F["A-2"][p, j] = d["A2"][i]
            F["A-3"][p, j] = d["A3"][i]
            F["B-1"][p, j] = d["B1"][i]
            F["B-2"][p, j] = d["B2"][i]
            r_tail30[p, j] = d["r_tail30"][i]

    # ---- 3) HFQ 前向收益 + A-4 ----
    t0 = time.time()
    fw = build_forward_and_a4(con_main, codes, rbs, cal, d64_cache, cidx, A4_raw)
    Rb, Rc, r_on_next = fw["Rb"], fw["Rc"], fw["r_on_next"]
    # A-4 winsorize ±3（按每期截面）
    A4 = A4_raw.copy()
    for p in range(P):
        row = A4[p]
        m = np.isfinite(row)
        if m.any():
            A4[p, m] = np.clip(row[m], -WINSOR, WINSOR)
    F["A-4"] = A4

    # ---- 4) G7 池（复用 057 build_hfq_panel：ex171/ex144/v040 + 061 原 fwd）----
    t0 = time.time()
    roster_dict = {rbs[p]: set(codes[j] for j in roster_idx[p]) for p in range(P)}
    hp = s57.build_hfq_panel(codes, roster_dict, rbs)
    print(f"[g7-pool] build_hfq_panel done {time.time() - t0:.0f}s", flush=True)
    EX_MAT = {"gtja191_171": hp["ex171"], "gtja191_144": hp["ex144"],
              "alpha101_040": hp["v040"]}

    # ---- 5) 061 六因子矩阵 ----
    f61_names = None
    for code, sd in f61_cache.items():
        f61_names = sorted(sd.keys())
        break
    f61_names = f61_names or []
    F61 = {n: np.full((P, C), np.nan) for n in f61_names}
    for j, code in enumerate(codes):
        sd = f61_cache.get(code)
        if not sd:
            continue
        for n in f61_names:
            s = sd.get(n)
            if s is None:
                continue
            for dt, v in s.items():
                p = rb_map.get(str(dt))
                if p is not None and np.isfinite(v):
                    F61[n][p, j] = float(v)

    # ---- 6) 逐构造评估（主窗 k=5；2/3 日对照；R_close 对照） ----
    results = {}
    per_period_rows = []
    corr_rows = []
    R_main = Rb[5]
    R_close_child = Rc[5]
    # 预计算池/061 六因子的逐期 IC 序列（每因子只算一次，供两口径相关复用）
    pool_ic = {en: ic_series_for_factor(EX_MAT[en], R_main, roster_idx, rbs, codes)
               for en in EXISTING_FACTORS}
    f61_ic_series = {n: ic_series_for_factor(F61[n], R_main, roster_idx, rbs, codes)
                     for n in f61_names}
    print(f"[eval] main window k=5 roster periods={P}", flush=True)

    for c in CONSTRUCTIONS:
        cid = c["id"]
        name = c["name"]
        if c["kind"] == "event":
            continue
        dsign = c["dir"]
        Fm = F[cid] * dsign   # 预注册方向取符号：正向 IC 即符合预注册方向
        raw_periods = make_periods(Fm, R_main, roster_idx, rbs, codes)
        if not raw_periods:
            results[cid] = {"id": cid, "name": name, "error": "no valid periods"}
            continue
        # existing for G7 corr（与 periods 顺序/长度对齐）
        existing = {}
        for en in EXISTING_FACTORS:
            parts = []
            for (p, idx, f, r, codes_k) in raw_periods:
                parts.append(EX_MAT[en][p, idx])
            existing[en] = np.concatenate(parts) if parts else np.array([])
        ev = eval_metrics(raw_periods, existing=existing, name=name)
        res, per = ev

        # 逐期 IC 序列（rb→ic）
        ic_ser = {}
        for rec, (p, *_rest) in zip(per, raw_periods):
            ic_ser[str(rbs[p])] = rec["ic"]
        for rec, (p, *_rest) in zip(per, raw_periods):
            per_period_rows.append({
                "construct": cid, "name": name, "rb": rbs[p], "n": rec["n"],
                "ic": rec["ic"], "rankic": rec["rankic"],
            })

        # 两口径相关：vs G7 池 / vs 061 六因子 / vs 同轴构造
        two_cal = {"ic_corr": {}, "xs_corr": {}}
        for en in EXISTING_FACTORS:
            xs = None
            for cp in (res.get("corr_pairs") or []):
                if cp.get("factor") == en:
                    xs = cp.get("corr")
            two_cal["xs_corr"][en] = xs
        # 逐期 IC 相关 vs G7 池因子
        for en in EXISTING_FACTORS:
            cr, nn = pearson_on_common(ic_ser, pool_ic[en])
            two_cal["ic_corr"][en] = {"corr": cr, "n": nn}
            corr_rows.append({"c1": cid, "c2": en, "caliber": "ic_corr",
                              "corr": cr, "n": nn})
        for en, cp in zip(EXISTING_FACTORS, res.get("corr_pairs") or []):
            corr_rows.append({"c1": cid, "c2": en, "caliber": "xs_corr",
                              "corr": cp.get("corr"), "n": cp.get("n")})

        # 061 六因子逐期 IC 相关（节点 15 trigger）
        f61_corr = {}
        for n in f61_names:
            f61_ser = f61_ic_series[n]
            cr, nn = pearson_on_common(ic_ser, f61_ser)
            f61_corr[n] = {"corr": cr, "n": nn}
            corr_rows.append({"c1": cid, "c2": n, "caliber": "ic_corr",
                              "corr": cr, "n": nn})

        # 窗口对照：k=2,3 与 R_close
        windows = {}
        for k in WINDOWS:
            if k == 5:
                continue
            pk = make_periods(Fm, Rb[k], roster_idx, rbs, codes)
            evk = eval_metrics(pk, existing=None, name=f"{name}_k{k}") if pk else None
            if evk:
                rk, _pk = evk
                windows[f"k{k}"] = {
                    "ic": rk.get("ic"), "rankic": rk.get("rankic"),
                    "icir": rk.get("icir"), "t": rk.get("t_value"),
                    "valid_periods": rk.get("valid_periods")}
        # R_close 对照（只作对照，不进判据）
        pc = make_periods(Fm, R_close_child, roster_idx, rbs, codes)
        evc = eval_metrics(pc, existing=None, name=f"{name}_Rclose5") if pc else None
        rclose = None
        if evc:
            rc, _pc = evc
            rclose = {"ic": rc.get("ic"), "rankic": rc.get("rankic"),
                      "icir": rc.get("icir"), "t": rc.get("t_value"),
                      "valid_periods": rc.get("valid_periods")}

        g = gate_eval(res, corr_pairs=res.get("corr_pairs"))
        results[cid] = {
            "id": cid, "name": name, "axis": c["axis"], "dir": dsign,
            "formula": c["formula"],
            "ic": res.get("ic"), "rankic": res.get("rankic"),
            "icir": res.get("icir"), "t": res.get("t_value"),
            "ic_win_rate": res.get("ic_win_rate"),
            "n_samples": res.get("n_samples"),
            "valid_periods": res.get("valid_periods"),
            "turnover": res.get("turnover_value"), "net": res.get("net"),
            "turnover_ok": res.get("turnover_ok"),
            "ic_recent": res.get("ic_recent"), "ic_6m": res.get("ic_6m"),
            "decay": res.get("ic_decay"),
            "gates_raw": res.get("gates"),
            "corr_two_calibers": two_cal,
            "f61_ic_corr": f61_corr,
            "windows": windows, "rclose5": rclose,
            "gate_eval": g,
            "per_period_ic": ic_ser,
        }

    # ---- 7) 节点 14：同轴两两 |ρ|>0.8 → 保留 |ICIR| 高者 ----
    node14 = {"pairs": [], "eliminated": []}
    axis_ids = defaultdict(list)
    for c in CONSTRUCTIONS:
        if c["kind"] == "cross":
            axis_ids[c["axis"]].append(c["id"])
    for axis, ids in axis_ids.items():
        for i in range(len(ids)):
            for j2 in range(i + 1, len(ids)):
                a, b = ids[i], ids[j2]
                if (a not in results or b not in results
                        or "per_period_ic" not in results[a]
                        or "per_period_ic" not in results[b]):
                    continue
                ic_corr, nn = pearson_on_common(results[a]["per_period_ic"],
                                                results[b]["per_period_ic"])
                xs, xn = pooled_corr(F[a] * dict((x["id"], x["dir"]) for x in CONSTRUCTIONS)[a],
                                     F[b] * dict((x["id"], x["dir"]) for x in CONSTRUCTIONS)[b],
                                     roster_idx, rbs)
                node14["pairs"].append({"a": a, "b": b, "ic_corr": ic_corr, "ic_n": nn,
                                        "xs_corr": xs, "xs_n": xn})
                if ic_corr is not None and abs(ic_corr) > NODE14_THRESH:
                    ia = abs(results[a].get("icir") or 0.0)
                    ib = abs(results[b].get("icir") or 0.0)
                    drop = b if ib <= ia else a
                    keep = a if drop == b else b
                    node14["eliminated"].append({"axis": axis, "drop": drop, "keep": keep,
                                                 "ic_corr": ic_corr,
                                                 "reason": f"axis |ic_corr|>0.8, keep higher |ICIR|"})

    # ---- 8) 节点 15：与 061 六因子逐期 IC 相关 |ρ|>0.6 → 残差化并报前后 ----
    node15 = {"triggered": [], "results": {}}
    for cid, r in results.items():
        if "f61_ic_corr" not in r:
            continue
        trig = [n for n, v in r["f61_ic_corr"].items()
                if v.get("corr") is not None and abs(v["corr"]) > NODE15_THRESH]
        if not trig:
            continue
        node15["triggered"].append({"construct": cid, "f61": trig})
        # 残差化（对 061 六因子截面回归，含截距）
        Fm = F[cid] * r["dir"]
        resF = np.full((P, C), np.nan)
        for p in range(P):
            idx = roster_idx[p]
            if len(idx) == 0:
                continue
            x = np.column_stack([F61[n][p, idx] for n in f61_names])
            y = Fm[p, idx]
            resF[p, idx] = ols_residualize(y, x, add_const=True)
        pr = make_periods(resF, R_main, roster_idx, rbs, codes)
        if pr:
            ev2 = eval_metrics(pr, existing=None, name=f"{r['name']}_resid")
            r2, per2 = ev2
            g2 = gate_eval(r2)
            node15["results"][cid] = {
                "before": {"ic": r["ic"], "rankic": r["rankic"], "icir": r["icir"],
                           "t": r["t"], "valid_periods": r["valid_periods"],
                           "gate_eval": r["gate_eval"]},
                "after": {"ic": r2.get("ic"), "rankic": r2.get("rankic"),
                          "icir": r2.get("icir"), "t": r2.get("t_value"),
                          "valid_periods": r2.get("valid_periods"),
                          "gate_eval": g2},
                "f61_used": list(f61_names),
            }
        else:
            node15["results"][cid] = {"before": {"ic": r["ic"], "icir": r["icir"]},
                                      "after": None, "note": "no valid periods after resid"}

    # ---- 9) B-3 事件研究 ----
    R_on = r_on_next
    pos_vals, neg_vals = [], []
    per_day_b3 = []
    for p in range(P):
        idx = roster_idx[p]
        if len(idx) == 0:
            continue
        rt = r_tail30[p, idx]
        ro = R_on[p, idx]
        m = np.isfinite(rt) & np.isfinite(ro) & (rt != 0)
        if int(m.sum()) == 0:
            continue
        pos = ro[m][rt[m] > 0]
        neg = ro[m][rt[m] < 0]
        pos_vals.append(pos); neg_vals.append(neg)
        per_day_b3.append({
            "rb": rbs[p], "n_pos": int(len(pos)), "n_neg": int(len(neg)),
            "mean_pos": float(np.mean(pos)) if len(pos) else None,
            "mean_neg": float(np.mean(neg)) if len(neg) else None,
            "diff": (float(np.mean(pos) - np.mean(neg))
                     if len(pos) and len(neg) else None),
        })
    if pos_vals:
        pv = np.concatenate(pos_vals); nv = np.concatenate(neg_vals)
    else:
        pv = nv = np.array([])

    def _t2(a, b):
        if len(a) < 3 or len(b) < 3:
            return None
        va = a.var(ddof=1) / len(a); vb = b.var(ddof=1) / len(b)
        den = math.sqrt(va + vb)
        if den == 0:
            return None
        return float((a.mean() - b.mean()) / den)

    b3 = {
        "id": "B-3", "name": "ax_tail_carry", "kind": "event_study",
        "formula": "sign(r_tail30) group vs t+1 overnight r_on[t+1]=O[t+1]/C[t]-1",
        "dir": +1,
        "n_pos": int(len(pv)), "n_neg": int(len(nv)),
        "mean_pos": float(pv.mean()) if len(pv) else None,
        "mean_neg": float(nv.mean()) if len(nv) else None,
        "median_pos": float(np.median(pv)) if len(pv) else None,
        "median_neg": float(np.median(nv)) if len(nv) else None,
        "diff_pos_minus_neg": float(pv.mean() - nv.mean()) if len(pv) and len(nv) else None,
        "t_welch_diff": _t2(pv, nv),
        "valid_periods": len(per_day_b3),
        "per_period": per_day_b3,
        "note": "事件研究，非截面因子；隔夜不计入策略可赚收益、不进截面 IC；t+1 开价只作结果",
    }

    # ---- 10) 汇总与结论 ----
    cross_ids = [c["id"] for c in CONSTRUCTIONS if c["kind"] == "cross"]
    all_fail_g1g2 = all(
        (not results.get(cid, {}).get("gate_eval", {}).get("gates", {})
         .get("G1_IC_RankIC_same_sign_rankic>0", False))
        or (not results.get(cid, {}).get("gate_eval", {}).get("gates", {})
            .get("G2_ICIR>0.5", False))
        for cid in cross_ids)
    full_pass = [cid for cid in cross_ids
                 if results.get(cid, {}).get("gate_eval", {}).get("all_pass") is True]
    if full_pass:
        conclusion = ("候选可进组合层：" + ",".join(full_pass) +
                      "；C/D 是否跑由守门人另立单决定（α 仍按 13 计）")
    elif all_fail_g1g2:
        conclusion = "P0 两轴无独立信号（7 个构造全部 G1 或 G2 不过）；建议 C/D 不跑，登记负面结论，不重试参数"
    else:
        conclusion = "无构造 G1–G7 全过；逐构造见 gates（不得放宽门槛/改窗/换向后重测）"

    out = {
        "task": "SL-DEV-064",
        "meta": {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "baseline_commit": "bea276d",
            "git_head": os.popen("git -C %s rev-parse HEAD" % _ROOT).read().strip(),
            "main_db_mtime": s61.file_mtime(MAIN_DB),
            "minute_db_mtime": s61.file_mtime(MIN_DB),
            "minute_uri": s61.MIN_URI,
            "minute_window": [MINUTE_START, MINUTE_END],
            "eval_window": [EVAL_START, EVAL_END],
            "rbs_n": P, "rbs_first": rbs[0] if P else None,
            "rbs_last": rbs[-1] if P else None,
            "codes_n": C,
            "minutes_stats": stats64,
            "minute_load_sec": round(time.time() - t_start, 1),
            "alpha": ALPHA, "m_tests": M_TESTS, "iterations": ITERS,
            "prereg_constraints": {
                "windows": list(WINDOWS), "entry": "t+1 open O[t+1]",
                "R_open": "C[t+1+k]/O[t+1]-1", "R_close": "C[t+k]/C[t]-1 (对照)",
                "min_n": MIN_N, "eps_price": EPS_PRICE, "gap_min": GAP_MIN,
                "winsor": WINSOR, "g7_thresh": G7_THRESH,
                "node14_thresh": NODE14_THRESH, "node15_thresh": NODE15_THRESH,
                "g6_min_periods": G6_MIN_PERIODS,
                "minute_rule": "5m 48根+0935/1500在位+零量<=24(>24整日剔除,不插补)",
                "roster": "universe_snapshot_pit included=1 as-of",
                "adj": "HFQ pipeline.load_hfq single convention",
            },
            "protected_scripts_md5": {
                p: s61.md5_file(os.path.join(_ROOT, p))
                for p in ("scripts/sldev061_minute_intraday_is.py",
                          "scripts/sldev062_combo_strategy_is.py")
                if hasattr(s61, "md5_file") and os.path.exists(os.path.join(_ROOT, p))
            },
        },
        "prereg": {
            "task": "SL-DEV-064",
            "source": "交付-SL-DEV-063 §三 + §十一 / 派单-SL-DEV-064 §一–§四",
            "constructions": CONSTRUCTIONS,
            "m_tests": M_TESTS, "alpha": ALPHA, "iterations": ITERS,
            "gates": {
                "G1": "IC 与 RankIC 同号且 RankIC > 0（按预注册方向取符号）",
                "G2": "ICIR > 0.5", "G3": "|t| > 2",
                "G5": "validation.py _cross_section_turnover G5 近似口径：net=ic_mean-turnover*2*0.003 >= 0",
                "G6": "valid_periods>=186 且近6月IC不衰减(validation G6_IC_decay)",
                "G7": "与 gtja191_171/alpha101_040/gtja191_144 截面值相关 |rho|<0.5",
                "node14": "同轴两构造逐期IC相关 |rho|>0.8 只保留 |ICIR| 高者",
                "node15": "与 061 六因子逐期IC相关 |rho|>0.6 → 截面残差化并报前后",
            },
        },
        "results": results,
        "node14": node14,
        "node15": node15,
        "b3_event": b3,
        "conclusion": conclusion,
    }

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    jp = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=lambda o: None)

    # CSV：逐期 IC
    if per_period_rows:
        pd.DataFrame(per_period_rows).to_csv(
            os.path.join(args.out_dir, f"per_period_ic_{ts}.csv"), index=False)
    # CSV：相关性两口径
    if corr_rows:
        pd.DataFrame(corr_rows).to_csv(
            os.path.join(args.out_dir, f"correlations_{ts}.csv"), index=False)
    # CSV：B-3
    if per_day_b3:
        pd.DataFrame(per_day_b3).to_csv(
            os.path.join(args.out_dir, f"b3_event_{ts}.csv"), index=False)

    # 逐构造指标表 CSV
    rows = []
    for cid in [c["id"] for c in CONSTRUCTIONS]:
        r = results.get(cid)
        if not r:
            continue
        ge = (r.get("gate_eval") or {})
        rows.append({
            "id": cid, "name": r.get("name"), "axis": r.get("axis"), "dir": r.get("dir"),
            "ic": r.get("ic"), "rankic": r.get("rankic"), "icir": r.get("icir"),
            "t": r.get("t"), "valid_periods": r.get("valid_periods"),
            "turnover": r.get("turnover"), "net": r.get("net"),
            "max_abs_pool_corr": ge.get("max_abs_pool_corr"),
            "p_raw": ge.get("p_raw"), "bonferroni_pass": ge.get("bonferroni_pass"),
            "all_pass": ge.get("all_pass"),
        })
    pd.DataFrame(rows).to_csv(os.path.join(args.out_dir, f"summary_{ts}.csv"), index=False)

    print("[SL-DEV-064] done in %.0fs -> %s" % (time.time() - t_start, jp), flush=True)
    print("[conclusion]", conclusion, flush=True)


if __name__ == "__main__":
    main()
