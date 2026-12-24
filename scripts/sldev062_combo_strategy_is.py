#!/usr/bin/env python
"""SL-DEV-062 · 分钟线日内量价因子的组合层策略化（14 个预注册构造 × D/E 切分 × 风险预算暴露档）

派单：虚拟团队/流转/派单-SL-DEV-062-分钟线因子组合层策略化与设计评估段切分-开发.md（#5052，AR-139）

边界（派单 §二 写死，本脚本不越界）：
- **预注册零改动**：切分点（2025-12-31）、池规则（3 条 + 双侧正态近似 p ×6）、14 构造、
  暴露档 {100%, 80%}、v1 四条判据、30% 强度门槛、bootstrap（块长 5、2000 次、固定种子）
  全部按派单字面实现；
- **import 061 脚本**（`sldev061_minute_intraday_is.py`，只读引用函数，不改源码，MD5 前后取证）；
- 复用 057/059/060 的 HFQ T+5 前瞻面板（import，不改）；禁第三套复权口径；
- 零写库：分钟库只读 URI（mode=ro&immutable=1）按 code 走主键聚簇；主库只读 URI（mode=ro&query_only=ON）；
  不写 factor_validation_results / custom_factor_registry / 任何表；
- R3 路径 (b)：仅 IS 诊断 + 组合模拟，禁 --official、禁 OOS、禁消耗 R3；
- 结论标签「未经新样本外验证，不构成实盘准入」。

参数全部在 D 段估计并冻结（池、IC 权重、市场开关状态），E 段只报最终结果。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import math
import os
import sqlite3
import sys
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.factors import validation  # noqa: E402

MIN_DB = os.path.join(_ROOT, "data", "store_str_minute_history.db")
MAIN_DB = os.path.join(_ROOT, "data", "fusiontrader.db")
MIN_URI = f"file:{MIN_DB}?mode=ro&immutable=1"
MAIN_URI = f"file:{MAIN_DB}?mode=ro&query_only=ON"

# ---- 预注册常量（派单 §二，字面写死） ----
D_START, D_END = "2024-12-10", "2025-12-31"   # §2.1 唯一切分点
E_START, E_END = "2026-01-05", "2026-11-09"
SEGMENTS = {"D": (D_START, D_END), "E": (E_START, E_END), "FULL": (D_START, E_END)}
POOL_MIN_ICIR = 0.15          # §2.2 进池阈值
BONF_M = 6                    # 沿用 061 的 m=6
TOP_FRACS = {"V1": 0.10, "V2": 0.10, "V3": 0.10, "V4": 0.10, "V5": 0.10, "V6": 0.20, "V7": 0.10}
EXPOSURES = (1.00, 0.80)      # §2.3 暴露档 {100%, 80%}
COST_PER_SIDE = 0.003         # §2.4 单边千三
REBAL_STEP = 5                # §2.4 5 个交易日
PERIODS_PER_YEAR = 243.0 / REBAL_STEP
MIN_N = 30                    # 061 MIN_N 只读引用
BS_BLOCK = 5                  # §2.7 块长 ≥5 期
BS_N = 2000                   # §2.7 重采样 ≥2000 次
BS_SEED = 20261224            # §2.7 固定随机种子（写入 meta）
SMALL_CAP_DROP = 0.30         # §2.5 第 5 条：剔除流通市值最大 30%
MIN_BARS = 40
WIN_DAYS = 20
PROTECTED = (
    "scripts/sldev061_minute_intraday_is.py",
    "scripts/sldev059_b_family_window_is.py",
    "scripts/sldev057_pead_margin_is.py",
)
PROTECTED_MD5 = {
    "scripts/sldev061_minute_intraday_is.py": "fe4f703bc75c73404765fa0f4d0511d5",
    "scripts/sldev059_b_family_window_is.py": "282e523b14dec746f28d8afebe671b4d",
    "scripts/sldev057_pead_margin_is.py": "476cd4f0c650d5ecf3496fb3bd2c7e33",
}
FACTOR_NAMES = [
    "m_intraday_rev_20d", "m_overnight_mom_20d", "m_downvol_share_20d",
    "m_low_rv_20d", "m_tail_rev_20d", "m_amihud_20d",
]


def _connect(uri: str) -> sqlite3.Connection:
    con = sqlite3.connect(uri, uri=True, timeout=30)
    con.execute("PRAGMA query_only=ON")
    return con


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_module(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


s61 = _load_module(os.path.join(_ROOT, "scripts", "sldev061_minute_intraday_is.py"), "sldev061")
s57 = _load_module(os.path.join(_ROOT, "scripts", "sldev057_pead_margin_is.py"), "sldev057")

load_minute_daily = s61.load_minute_daily
build_factors = s61.build_factors
zscore = s61.zscore
quantile_groups = s61.quantile_groups
max_drawdown = s61.max_drawdown
annualize = s61.annualize
MINUTE_START, MINUTE_END = s61.MINUTE_START, s61.MINUTE_END
minute_code = s61.minute_code


# --------------------------------------------------------------------------- #
# 0) 单因子面板（复用 061 的 6 因子构造，不改定义）
# --------------------------------------------------------------------------- #
def build_factor_panel(con_min, con_main, codes_all, limit_periods=0):
    """逐票主键取 5m → 日频指标 → 6 因子 → (rb, code) 矩阵（061 同口径）。"""
    data, stats = {}, defaultdict(int)
    t0 = time.time()
    for i, code in enumerate(codes_all, 1):
        d = load_minute_daily(con_min, minute_code(code))
        if d is None:
            stats["no_minute"] += 1
            continue
        d["factors"] = build_factors(d)
        data[code] = d
        stats["codes_with_minute"] += 1
        stats["valid_days"] += int(len(d["dates"]))
        stats["days_all"] += len(d["dates"])
        stats["bars_total"] += int(np.sum(d["bars"]))
        if i % 1000 == 0:
            print(f"  [minute] {i}/{len(codes_all)} codes, {time.time() - t0:.0f}s", flush=True)
    print(f"[minute] done {stats['codes_with_minute']}/{len(codes_all)} codes, "
          f"{time.time() - t0:.0f}s", flush=True)

    # 市值（per code，主键 (code,trade_date) 前缀查询）
    mv_by_code = {}
    for code in data:
        rows = con_main.execute(
            "SELECT trade_date, circulating_mv FROM daily_market_cap "
            "WHERE code=? AND trade_date>=? AND trade_date<=?",
            (code, MINUTE_START, MINUTE_END),
        ).fetchall()
        mv_by_code[code] = {r[0]: r[1] for r in rows if r[1] is not None and r[1] > 0}

    # rb 网格 = 061 同口径（全市场有效日并集，前 WIN_DAYS 个作窗口预热）
    date_sets = defaultdict(set)
    for code, d in data.items():
        for dt in d["dates"]:
            date_sets[dt].add(code)
    cal_n = len(date_sets)
    warmup = sorted(date_sets)[:WIN_DAYS]
    rbs = sorted(date_sets)[WIN_DAYS:]
    print(f"[grid] cal={cal_n} warmup={len(warmup)} eval_rbs={len(rbs)} "
          f"first={rbs[0]} last={rbs[-1]}", flush=True)
    if limit_periods:
        rbs = rbs[:limit_periods]

    roster = {reb: {c for c in date_sets[reb] if mv_by_code.get(c, {}).get(reb)}
              for reb in rbs}

    codes = sorted(data)
    cidx = {c: j for j, c in enumerate(codes)}
    pidx = {reb: p for p, reb in enumerate(rbs)}
    F = {n: np.full((len(rbs), len(codes)), np.nan) for n in FACTOR_NAMES}
    for code, d in data.items():
        j = cidx[code]
        ds = d["dates"]
        for k, dt in enumerate(ds):
            p = pidx.get(dt)
            if p is None:
                continue
            for name in FACTOR_NAMES:
                F[name][p, j] = d["factors"][name][k]

    return dict(data=data, mv=mv_by_code, rbs=rbs, roster=roster, codes=codes,
                cidx=cidx, F=F, cal_n=cal_n, warmup=warmup, stats=dict(stats))


# --------------------------------------------------------------------------- #
# 1) 逐期截面 IC（061 同口径：Spearman 秩相关，截面 n≥30）
# --------------------------------------------------------------------------- #
def per_period_ic(F, fwd, anom, roster, rbs, cidx, codes):
    """返回 {factor: {rb: (ic, rankic, n)}}。

    ic/rankic 直接调用 `validation.cross_sectional_ic_one_period`（061 evaluate_factor 同口径：
    ic = Pearson 相关、rankic = Spearman、n<MIN_CROSS_SECTION_N 返回 None）。§2.2 池规则里的
    「D 段 IC 均值」用 **ic（Pearson）**，与派单 §2.2 预跑表（F-1 D 段 IC +0.0430 等）对拍。
    """
    out = {n: {} for n in FACTOR_NAMES}
    p_of = {d: i for i, d in enumerate(rbs)}
    for reb in rbs:
        members = roster.get(reb)
        if not members:
            continue
        p = p_of[reb]
        idx = np.array([cidx[c] for c in members], dtype=int)
        mask0 = ~anom[p, idx] & np.isfinite(fwd[p, idx])
        idx = idx[mask0]
        for name in FACTOR_NAMES:
            f = F[name][p, idx]
            r = fwd[p, idx]
            keep = np.isfinite(f) & np.isfinite(r)
            if int(keep.sum()) < MIN_N:
                continue
            names_held = [codes[idx[j]] for j in np.flatnonzero(keep)]
            fs = pd.Series(f[keep], index=names_held, dtype=float)
            rs = pd.Series(r[keep], index=names_held, dtype=float)
            per = validation.cross_sectional_ic_one_period(fs, rs)
            res_p, n_p = per
            out[name][reb] = (
                None if res_p is None else float(res_p["ic"]),
                None if res_p is None else float(res_p["rankic"]),
                int(n_p),
            )
    return out


def pool_selection(per_ic, rbs_dates):
    """§2.2 池筛选（D 段执行，规则写死）：IC>0 ∧ ICIR≥0.15 ∧ Bonf(6) p<0.05（双侧正态近似）。"""
    res = {}
    for name in FACTOR_NAMES:
        ics = [v[0] for v in (per_ic.get(name, {}).get(d) for d in rbs_dates)
               if v is not None and v[0] is not None]
        if not ics:
            res[name] = dict(ic=None, icir=None, t=None, p=None, in_pool=False)
            continue
        ic_mean = float(np.mean(ics))
        icir = float(ic_mean) / float(np.std(ics, ddof=1)) if len(ics) > 1 else float("nan")
        t = icir * math.sqrt(len(ics))
        p_twoside = math.erfc(abs(t) / math.sqrt(2.0))
        p_bonf = min(1.0, p_twoside * BONF_M)
        res[name] = dict(ic=ic_mean, icir=icir, t=t, p=p_bonf,
                         in_pool=(ic_mean > 0 and icir >= POOL_MIN_ICIR and p_bonf < 0.05))
    return res


# --------------------------------------------------------------------------- #
# 2) 组合构造（14 个预注册构造，构造数值矩阵；暴露档在回测时施加）
# --------------------------------------------------------------------------- #
def composite_panel(F, rule, pool, weights):
    """按构造规则合成 (rb, code) 合成值矩阵。z 化 = 截面 z-score（061 同口径 ddof=1）。"""
    names_pool = [n for n in FACTOR_NAMES if pool.get(n, {}).get("in_pool")]
    if rule == "V1":
        src = {n: F[n] for n in FACTOR_NAMES}          # 全 6 因子 z 等权（锚点）
        wts = {n: 1.0 for n in FACTOR_NAMES}
    elif rule == "V2":
        src = {n: F[n] for n in names_pool}            # D 段选池 z 等权
        wts = {n: 1.0 for n in names_pool}
    elif rule == "V3":
        src = {"m_amihud_20d": F["m_amihud_20d"]}      # amihud 单因子
        wts = {"m_amihud_20d": 1.0}
    elif rule == "V4":
        names4 = [n for n in names_pool if n != "m_amihud_20d"]   # V2 去 amihud
        src = {n: F[n] for n in names4}
        wts = {n: 1.0 for n in names4}
    elif rule == "V5":
        src = {n: F[n] for n in names_pool}            # V2 的 IC 加权（D 段冻结）
        wts = dict(weights)
    elif rule in ("V6", "V7"):
        src = {n: F[n] for n in names_pool}            # 持仓范围不同在回测层处理
        wts = {n: 1.0 for n in names_pool}
    else:
        raise SystemExit(f"unknown rule {rule}")

    Zacc = np.zeros_like(F[FACTOR_NAMES[0]])     # 分子累加器（从 0 起，避免 NaN 传染）
    wsum = np.zeros_like(Zacc)
    for n, arr in src.items():
        # 截面 z-score：当期横截面内标准化（与 061 portfolio 同口径 ddof=1）
        z = zscore_panel(arr)
        valid = np.isfinite(z)
        Zacc = np.where(valid, Zacc + wts[n] * np.where(valid, z, 0.0), Zacc)
        wsum = np.where(valid, wsum + wts[n], wsum)
    Z = np.where(wsum > 0, Zacc / np.maximum(wsum, 1e-12), np.nan)
    return Z


def zscore_panel(arr: np.ndarray) -> np.ndarray:
    """(P,C) 的逐行（当期截面）z-score，061 zscore 同口径（ddof=1，仅有限值）。"""
    m = np.isfinite(arr)
    cnt = m.sum(axis=1, keepdims=True)
    v = np.where(m, arr, 0.0)
    s1 = v.sum(axis=1, keepdims=True)
    s2 = (v * v).sum(axis=1, keepdims=True)
    cnt_safe = np.maximum(cnt, 1)
    mu = s1 / cnt_safe
    with np.errstate(invalid="ignore", divide="ignore"):
        var = (s2 - cnt_safe * mu * mu) / (cnt_safe - 1)
    sd = np.sqrt(np.maximum(var, 0.0))
    ok = (cnt >= 2) & (sd > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        zi = (arr - mu) / np.where(sd > 0, sd, np.nan)
    zi = np.where(ok, zi, np.nan)
    zi = np.where(m, zi, np.nan)     # 原始 NaN 保持 NaN
    return zi


def build_constructions(F, pool, weights):
    """7 规则 × 2 暴露档 = 14 个构造。D 段参数（池、权重）在此冻结。"""
    consts = []
    for rule in ("V1", "V2", "V3", "V4", "V5", "V6", "V7"):
        Z = composite_panel(F, rule, pool, weights)
        for exp in EXPOSURES:
            consts.append(dict(rule=rule, exposure=exp, Z=Z, top_frac=TOP_FRACS[rule]))
    return consts


# --------------------------------------------------------------------------- #
# 3) 组合回测（多头 only、5 日调仓、单边千三、V7 市场风险开关、小盘子口径）
# --------------------------------------------------------------------------- #
def eq_market_index(con_main, start, end):
    """§2.3 V7：等权市场指数（全市场等权日收益复利水平序列）。

    用 `stock_daily` 的 `close × adj_factor` 逐票日收益（组内 shift，不引入未来信息），
    再按 trade_date 取全市场等权平均 → 指数水平；MA20 只用过去 20 个交易日（因果）。
    返回 (level_by_date, ma20_by_date)。用 pandas 组内 shift 而非 SQL 窗口函数（后者在
    2.6M 行上需约 3 分钟）。
    """
    df = pd.read_sql_query(
        "SELECT code, trade_date, close * adj_factor AS px FROM stock_daily "
        "WHERE trade_date >= ? AND trade_date <= ? AND close > 0 AND adj_factor > 0",
        con_main, params=(start, end),
    )
    if df.empty:
        return {}, {}
    df = df.sort_values(["code", "trade_date"], kind="mergesort")
    prev = df.groupby("code", sort=False)["px"].shift(1)
    df["r"] = df["px"] / prev - 1.0
    eqr = df.dropna(subset=["r"]).groupby("trade_date", sort=True)["r"].mean()
    dates = list(eqr.index)
    lvl = np.cumprod(1.0 + eqr.to_numpy(dtype=float))
    ma20 = pd.Series(lvl).rolling(20).mean().to_numpy()
    return ({d: float(lvl[i]) for i, d in enumerate(dates)},
            {d: (None if not np.isfinite(ma20[i]) else float(ma20[i]))
             for i, d in enumerate(dates)})


def run_strategy(Z, fwd, roster, rbs, cidx, codes, mv_by_code, top_frac, exposure,
                 reb_grid, bench_by_rb, small=False, rule="V2", switch_on=None):
    """逐调仓期明细；small=True 当期剔除流通市值最大 30%（§2.5 第 5 条）。

    `switch_on`（仅 V7）：市场风险开关状态。按派单 §2.1/§四-2「市场开关状态只用 D 段估计」，
    主判定传入的是**在 D 段末评估并冻结的单一状态**（bool，全段同值）；传入与 rbs 对齐的
    bool 数组则用于「逐期动态开关」的诊断口径（不计入 14 构造判定）。
    """
    holdings_prev: dict[str, float] = {}
    periods = []
    p_of = {d: i for i, d in enumerate(rbs)}
    for k, reb in enumerate(reb_grid):
        members = roster.get(reb)
        if not members:
            continue
        p = p_of[reb]
        idx = np.array([cidx[c] for c in members], dtype=int)
        f = Z[p, idx]
        r = fwd[p, idx]
        # V7 市场风险开关：等权市场指数收盘 < 20 日均线 → 暴露减半至 50%（派单 §2.3）
        eff_exp = exposure
        if rule == "V7" and switch_on is not None:
            if isinstance(switch_on, bool):
                on = switch_on
            else:
                on = bool(switch_on[p])
            if on:
                eff_exp = exposure * 0.5
        keep = np.isfinite(f) & np.isfinite(r)
        if small and keep.any():
            mvs = np.array([mv_by_code.get(codes[j], {}).get(reb) for j in idx], dtype=float)
            okc = np.isfinite(mvs) & (mvs > 0)
            if int(okc.sum()) >= max(MIN_N, 10):
                thr = float(np.quantile(mvs[okc], 1.0 - SMALL_CAP_DROP))
                keep = keep & okc & (mvs <= thr)
        n_valid = int(keep.sum())
        if n_valid < max(MIN_N, 10):
            continue
        f_k, r_k = f[keep], r[keep]
        k_top = max(1, int(round(n_valid * top_frac)))
        order = np.argsort(-f_k, kind="mergesort")
        hold_idx = order[:k_top]
        w = eff_exp / k_top
        cur = {codes[idx[keep][j]]: w for j in hold_idx}
        # 毛收益 = 组合加权收益（权重和 = eff_exp），故暴露档 <100% 时收益同步缩放；
        # 不可用「均值」代替，否则暴露档只影响成本、不影响收益（错的）。
        gross = float(np.sum(w * r_k[hold_idx]))
        keys = set(cur) | set(holdings_prev)
        traded = sum(abs(cur.get(kk, 0.0) - holdings_prev.get(kk, 0.0)) for kk in keys)
        cost = COST_PER_SIDE * traded
        # 五分位序列（v1 判据第 3 条：Q5 − Q1 > 0）：按因子值分 5 组，各组等权收益
        grp = quantile_groups(f_k, 5)
        q_means = [float(r_k[grp == gi].mean()) if (grp == gi).any() else None for gi in range(5)]
        q5q1 = (q_means[4] - q_means[0]) if (q_means[4] is not None and q_means[0] is not None) else None
        # 多空（诊断 §2.5 第 4 条）：多头 − 空头（末 k_top 名），不做空，只用于诊断
        short_idx = order[-k_top:]
        ls = float(r_k[hold_idx].mean() - r_k[short_idx].mean())
        periods.append(dict(reb=reb, n=n_valid, hold=k_top, gross=gross, cost=cost,
                            net=gross - cost, bench=bench_by_rb.get(reb), traded=traded,
                            ls=ls, q_means=q_means,
                            q5q1=q5q1, switch_on=(rule == "V7" and eff_exp < exposure)))
        holdings_prev = cur
    return periods


def summarize(periods, rule=None):
    if not periods:
        return None
    net = np.array([p["net"] for p in periods])
    gross = np.array([p["gross"] for p in periods])
    bench = np.array([p["bench"] if p["bench"] is not None else np.nan for p in periods])
    bench = pd.Series(bench).ffill().bfill().to_numpy()
    cum_net = float(np.prod(1.0 + net) - 1.0)
    cum_gross = float(np.prod(1.0 + gross) - 1.0)
    mdd = max_drawdown(np.cumprod(1.0 + net))
    excess = net - bench
    eff = excess[np.isfinite(excess)]
    ls_arr = np.array([p["ls"] for p in periods], dtype=float)
    ls_eff = ls_arr[np.isfinite(ls_arr)]
    traded = np.array([p["traded"] for p in periods], dtype=float)
    q_series = []
    for gi in range(5):
        vals = [p["q_means"][gi] for p in periods if p["q_means"][gi] is not None]
        q_series.append(float(np.mean(vals)) if vals else None)
    # 单调比：沿用 061 口径 = 五分位均值序列中相邻递增对的比例（inc/4）
    q_ok = [v for v in q_series if v is not None]
    if len(q_ok) == 5:
        mono = sum(1 for a, b in zip(q_ok, q_ok[1:]) if b > a) / 4.0
    else:
        mono = None
    bench_mdd_v = max_drawdown(np.cumprod(1.0 + bench))
    return dict(
        n=len(periods), cum_net=cum_net, cum_gross=cum_gross, annualized_net=annualize(cum_net, len(periods)),
        max_drawdown_net=mdd, win_rate=float(np.mean(net > 0)),
        mean_net=float(net.mean()), mean_gross=float(gross.mean()),
        mean_cost=float(np.mean([p["cost"] for p in periods])),
        sum_cost=float(sum(p["cost"] for p in periods)),
        turnover_mean=float(traded.mean()), turnover_sum=float(traded.sum()),
        ls_mean=float(ls_eff.mean()) if len(ls_eff) else None,
        ls_t=float(ls_eff.mean() / (ls_eff.std(ddof=1) / math.sqrt(len(ls_eff))))
             if len(ls_eff) > 1 and ls_eff.std(ddof=1) > 0 else None,
        quintile_series=q_series, monotonic_ratio=mono,
        # 061 口径：累计超额 = 组合累计 − 基准累计（算术差）；另给复利差作附加诊断
        excess_cum=float(cum_net - float(np.prod(1.0 + bench) - 1.0)),
        excess_cum_compounded=float(np.prod(1.0 + eff) - 1.0),
        excess_mean=float(eff.mean()) if len(eff) else None,
        excess_t=float(eff.mean() / (eff.std(ddof=1) / math.sqrt(len(eff)))) if len(eff) > 1 else None,
        q5q1_mean=float(np.nanmean([p["q5q1"] for p in periods if p["q5q1"] is not None]))
                 if any(p["q5q1"] is not None for p in periods) else None,
        switch_on_rate=(float(np.mean([p["switch_on"] for p in periods]))
                        if rule == "V7" else None),
        switch_periods=(int(sum(1 for p in periods if p["switch_on"]))
                        if rule == "V7" else None),
        bench_cum=float(np.prod(1.0 + bench) - 1.0),
        bench_mdd=bench_mdd_v,
        benchmark_annualized=annualize(float(np.prod(1.0 + bench) - 1.0), len(periods)),
        # §2.5 第 2 条：组合 MDD 是否深于基准（负值 = 组合更深）
        mdd_vs_bench=float(mdd - bench_mdd_v),
        mdd_deeper_than_bench=bool(mdd < bench_mdd_v),
    )


def block_bootstrap(periods, block=BS_BLOCK, n_boot=BS_N, seed=BS_SEED):
    """§2.7 E 段年化与 MDD 的 block bootstrap 区间（块长≥5、固定种子）。"""
    net = np.array([p["net"] for p in periods])
    n = len(net)
    if n < 2 * block:
        return dict(ann_ci=None, mdd_ci=None, n_boot=0)
    rng = np.random.default_rng(seed)
    b = max(1, int(math.ceil(n / block)))
    anns, mdds = [], []
    for _ in range(n_boot):
        starts = rng.integers(0, n - block + 1, size=b)
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        sample = net[idx]
        if len(sample) < 2:
            continue
        anns.append((float(np.prod(1.0 + sample) - 1.0)) * PERIODS_PER_YEAR / len(sample))
        mdds.append(max_drawdown(np.cumprod(1.0 + sample)))
    return dict(ann_ci=[float(np.percentile(anns, 2.5)), float(np.percentile(anns, 97.5))],
                mdd_ci=[float(np.percentile(mdds, 2.5)), float(np.percentile(mdds, 97.5))],
                ann_mean=float(np.mean(anns)), mdd_mean=float(np.mean(mdds)),
                n_boot=n_boot, block=block, seed=seed)


# --------------------------------------------------------------------------- #
# 4) 主线
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev062"))
    ap.add_argument("--limit-periods", type=int, default=0)
    ap.add_argument("--limit-codes", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    def mtime(path):
        return _dt.datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds")

    meta = dict(
        task="SL-DEV-062",
        generated_at=_dt.datetime.now().isoformat(timespec="seconds"),
        baseline_commit_dispatch="7003057",
        protected_md5_before={p: _md5(os.path.join(_ROOT, p)) for p in PROTECTED},
        minute_db_mtime_before=mtime(MIN_DB),
        main_db_mtime_before=mtime(MAIN_DB),
        eval_window={"D": [D_START, D_END], "E": [E_START, E_END], "FULL": [D_START, E_END]},
        small_cap_drop=SMALL_CAP_DROP,
        bootstrap=dict(block=BS_BLOCK, n_boot=BS_N, seed=BS_SEED),
        prereg=dict(split_point=f"{D_START}~{D_END} / {E_START}~{E_END}",
                    pool_rule="D段 IC>0 ∧ ICIR≥0.15 ∧ Bonf(6) p<0.05（双侧正态近似 erfc）",
                    constructions=14, exposures=list(EXPOSURES),
                    v1=dict(ann_ge=0.10, mdd_le=0.20, q5q1_gt=0.0, excess_gt=0.0),
                    pass_gate=dict(min_constructs=1, strength_ratio=0.30)),
    )

    con_min = _connect(MIN_URI)
    con_main = _connect(MAIN_URI)
    codes_all = sorted(r[0] for r in con_main.execute("SELECT code FROM stock_meta"))
    if args.limit_codes:
        codes_all = codes_all[:args.limit_codes]

    t0 = time.time()
    panel = build_factor_panel(con_min, con_main, codes_all, args.limit_periods)
    rbs, roster, codes = panel["rbs"], panel["roster"], panel["codes"]
    print(f"[panel] rbs={len(rbs)} codes={len(codes)}", flush=True)

    hp = s57.build_hfq_panel(codes, roster, rbs)      # 复用 057 HFQ T+5 面板（不改）
    fwd, anom = hp["fwd"], hp["anom"]
    print(f"[hfq] done {time.time() - t0:.0f}s", flush=True)

    per_ic = per_period_ic(panel["F"], fwd, anom, roster, rbs, panel["cidx"], codes)
    dates_d = [d for d in rbs if D_START <= d <= D_END]
    pool = pool_selection(per_ic, dates_d)
    print("[pool] " + " | ".join(f"{n}:ic={'nan' if v['ic'] is None else format(v['ic'], '.4f')},"
                                 f"icir={'nan' if v['icir'] is None else format(v['icir'], '.3f')},"
                                 f"p={'nan' if v['p'] is None else format(v['p'], '.2e')},"
                                 f"{'IN' if v['in_pool'] else 'OUT'}" for n, v in pool.items()), flush=True)

    # V5 权重 = D 段 IC（负值截 0 后归一化，冻结）。
    # 关键：V5 = 「V2 IC 加权」——V2 的成分池就是 D 段进池因子，故权重只对进池因子分配，
    # 落选因子（如 m_low_rv_20d）不参与加权（否则 V5 ≠ V2 的加权版，违反 §2.3 定义）。
    weights = {}
    for n in FACTOR_NAMES:
        if not pool.get(n, {}).get("in_pool"):
            continue
        weights[n] = max(0.0, pool.get(n, {}).get("ic") or 0.0)
    tot = sum(weights.values())
    weights = {n: (w / tot if tot > 0 else 0.0) for n, w in weights.items()}
    print(f"[weights V5 frozen D段] {({k: round(v, 4) for k, v in weights.items()})}", flush=True)

    consts = build_constructions(panel["F"], pool, weights)
    print(f"[constructions] 14 built", flush=True)

    # 基准（全市场等权 T+5，每个 rb 一次）
    p_of = {d: i for i, d in enumerate(rbs)}
    bench_by_rb = {}
    for reb in rbs:
        members = roster.get(reb)
        if not members:
            continue
        p = p_of[reb]
        idx = np.array([panel["cidx"][c] for c in members], dtype=int)
        r = fwd[p, idx]
        m = np.isfinite(r)
        if int(m.sum()) >= MIN_N:
            bench_by_rb[reb] = float(r[m].mean())

    # V7 市场开关状态：按派单 §2.1「市场开关状态只用 D 段估计」+ §四-2「若随 E 段变化即判 FAIL」，
    # 状态在 D 段末（最后一个 D 段调仓日）评估一次并**冻结**，D/E/FULL 三段同用一个 bool。
    lvl_map, ma20_map = eq_market_index(con_main, MINUTE_START, MINUTE_END)
    d_reb = [d for d in rbs if D_START <= d <= D_END][::REBAL_STEP]
    d_states = [(d, (lvl_map.get(d) is not None and ma20_map.get(d) is not None
                     and lvl_map[d] < ma20_map[d])) for d in d_reb]
    last_d = d_states[-1][0] if d_states else None
    switch_frozen = bool(d_states[-1][1]) if d_states else False
    switch_info = dict(
        eval_date=str(last_d), frozen_state=switch_frozen,
        level=None if last_d is None else lvl_map.get(last_d),
        ma20=None if last_d is None else ma20_map.get(last_d),
        d_on_periods=sum(1 for _, s in d_states if s), d_periods=len(d_states),
        # 逐期动态口径（诊断用，不计入 14 构造判定）
        e_on_periods=sum(1 for d in [x for x in rbs if E_START <= x <= E_END][::REBAL_STEP]
                         if lvl_map.get(d) is not None and ma20_map.get(d) is not None
                         and lvl_map[d] < ma20_map[d]),
        e_periods=len([x for x in rbs if E_START <= x <= E_END][::REBAL_STEP]),
    )
    print(f"[V7] D 段末 {last_d} level={switch_info['level']} ma20={switch_info['ma20']} "
          f"frozen_state={switch_frozen} D_on={switch_info['d_on_periods']}/{switch_info['d_periods']} "
          f"E_dyn_on={switch_info['e_on_periods']}/{switch_info['e_periods']}", flush=True)
    dyn_series = np.array([bool(lvl_map.get(d) is not None and ma20_map.get(d) is not None
                                and lvl_map[d] < ma20_map[d]) for d in rbs])

    results = []
    boot_by_rule = {}
    for c in consts:
        rule, exp, Z, tf = c["rule"], c["exposure"], c["Z"], c["top_frac"]
        for seg, (lo, hi) in SEGMENTS.items():
            seg_rbs = [d for d in rbs if lo <= d <= hi]
            reb_grid = seg_rbs[::REBAL_STEP]
            seg_bench = {reb: bench_by_rb.get(reb) for reb in reb_grid}
            per_all = None
            for small in (False, True):
                periods = run_strategy(Z, fwd, roster, rbs, panel["cidx"], codes, panel["mv"],
                                       tf, exp, reb_grid, seg_bench, small=small, rule=rule,
                                       switch_on=(switch_frozen if rule == "V7" else None))
                s = summarize(periods, rule=rule)
                if s is None:
                    continue
                tag = "small" if small else "all"
                print(f"[{rule} {exp:.0%} {seg} {tag}] n={s['n']} cum={s['cum_net']:.4f} "
                      f"ann={s['annualized_net']:.4f} mdd={s['max_drawdown_net']:.4f}", flush=True)
                s.update(dict(rule=rule, exposure=exp, segment=seg, small_cap=small, top_frac=tf,
                              periods_detail=periods))
                results.append(s)
                if not small:
                    per_all = periods
        # E 段 bootstrap（全沪深口径；small=False 的 E 段明细在此复用，不重跑）
        if per_all is not None and per_all and len(per_all) >= 2 * BS_BLOCK:
            bs = block_bootstrap(per_all)
            boot_by_rule[f"{rule} {exp:.0%}"] = bs
            print(f"[{rule} {exp:.0%} E boot] {bs['ann_ci']} {bs['mdd_ci']}", flush=True)
        else:
            boot_by_rule[f"{rule} {exp:.0%}"] = dict(ann_ci=None, mdd_ci=None, n_boot=0)
            print(f"[{rule} {exp:.0%} E boot] n={0 if not per_all else len(per_all)} 不足块长", flush=True)

    # v1 逐条判定（14 构造 × E 段全沪深口径）
    v1 = []
    for r in results:
        if r["segment"] == "E" and not r["small_cap"]:
            v1.append(dict(rule=r["rule"], exposure=r["exposure"],
                           ann_pass=bool(r["annualized_net"] >= 0.10),
                           mdd_pass=bool(r["max_drawdown_net"] >= -0.20),
                           excess_pass=bool((r["excess_mean"] or 0.0) > 0.0),
                           q5q1_pass=bool((r["q5q1_mean"] or 0.0) > 0.0),
                           passed=bool(r["annualized_net"] >= 0.10 and r["max_drawdown_net"] >= -0.20
                                       and (r["excess_mean"] or 0.0) > 0.0 and (r["q5q1_mean"] or 0.0) > 0.0)))
    n_pass = sum(1 for v in v1 if v["passed"])
    meta["v1_e_segment"] = v1
    meta["pass_count"] = n_pass
    meta["pass_count_ratio"] = n_pass / 14
    meta["v7_switch"] = switch_info
    meta["v7_note"] = ("开关状态按派单 §2.1/§四-2 只用 D 段估计并冻结（D 段末 "
                       f"{switch_info['eval_date']} 评估 = {switch_frozen}）；E 段不重估。"
                       "冻结状态为 False 时 V7 与 V2 数值恒等，属预注册的合法结果。"
                       f"逐期动态口径在 E 段开 {switch_info['e_on_periods']}/{switch_info['e_periods']} 期，"
                       "仅作诊断、不计入 14 构造判定。")

    # V7 逐期动态开关：诊断口径（不进入 v1 判定 / 通过数 / 30% 门槛）
    diag = {}
    for exp in EXPOSURES:
        Z7 = next(c["Z"] for c in consts if c["rule"] == "V7" and c["exposure"] == exp)
        e_rbs = [d for d in rbs if E_START <= d <= E_END][::REBAL_STEP]
        per = run_strategy(Z7, fwd, roster, rbs, panel["cidx"], codes, panel["mv"],
                           TOP_FRACS["V7"], exp, e_rbs, {d: bench_by_rb.get(d) for d in e_rbs},
                           small=False, rule="V7", switch_on=dyn_series)
        s = summarize(per, rule="V7")
        diag[f"V7 {exp:.0%} 动态"] = None if s is None else {
            k: s[k] for k in ("n", "annualized_net", "max_drawdown_net", "excess_cum", "q5q1_mean")}
    meta["v7_dynamic_diagnostic_e"] = diag

    meta["protected_md5_after"] = {p: _md5(os.path.join(_ROOT, p)) for p in PROTECTED}
    meta["minute_db_mtime_after"] = mtime(MIN_DB)
    meta["main_db_mtime_after"] = mtime(MAIN_DB)
    meta["protected_unchanged"] = meta["protected_md5_before"] == meta["protected_md5_after"]
    meta["protected_md5_match_dispatch"] = all(
        meta["protected_md5_before"][p] == PROTECTED_MD5[p] for p in PROTECTED)
    meta["db_mtime_unchanged"] = (meta["minute_db_mtime_before"] == meta["minute_db_mtime_after"]
                                  and meta["main_db_mtime_before"] == meta["main_db_mtime_after"])
    meta["pool"] = pool
    meta["weights_v5"] = {k: round(v, 6) for k, v in weights.items()}
    meta["elapsed_s"] = round(time.time() - t0, 1)

    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join(args.out_dir, f"combo_matrix_{ts}.json")
    csv_path = os.path.join(args.out_dir, f"combo_matrix_{ts}.csv")
    bs_path = os.path.join(args.out_dir, f"bootstrap_{ts}.json")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"meta": meta,
                   "results": [{k: v for k, v in r.items() if k != "periods_detail"}
                               for r in results],
                   "v1_e": v1,
                   "bootstrap_e": boot_by_rule}, f, ensure_ascii=False, indent=1)
    cols = ["rule", "exposure", "segment", "small_cap", "n", "cum_net", "annualized_net",
            "max_drawdown_net", "win_rate", "mean_net", "mean_gross", "mean_cost", "sum_cost",
            "turnover_mean", "ls_mean", "ls_t", "q5q1_mean", "monotonic_ratio",
            "excess_cum", "excess_cum_compounded", "excess_mean", "excess_t",
            "bench_cum", "bench_mdd", "benchmark_annualized",
            "mdd_vs_bench", "switch_on_rate"]
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write(",".join(cols) + "\n")
        for r in results:
            f.write(",".join(str(r.get(c)) for c in cols) + "\n")
    boot_json = boot_by_rule
    with open(bs_path, "w", encoding="utf-8") as f:
        json.dump({"meta": dict(bootstrap=meta["bootstrap"]), "intervals": boot_json},
                  f, ensure_ascii=False, indent=1)
    print(f"[out] {json_path}\n[out] {csv_path}\n[out] {bs_path}", flush=True)
    print(f"[done] elapsed={meta['elapsed_s']}s protected_unchanged={meta['protected_unchanged']} "
          f"db_mtime_unchanged={meta['db_mtime_unchanged']}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        raise SystemExit(2)