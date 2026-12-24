#!/usr/bin/env python
"""SL-DEV-061 · 分钟线日内量价 6 因子构造、IS 六门诊断与组合层可用性验证

派单：虚拟团队/流转/派单-SL-DEV-061-分钟线日内量价6因子与组合层可用性验证-开发.md
      （#5050 / AR-137 / 交付回合 DEV-109）

边界（派单 §三/§四 写死，本脚本不越界）：
- 分钟库只读 URI（file:data/store_str_minute_history.db?mode=ro&immutable=1），
  **只按 code 分块走主键聚簇**（PK = code,freq,trade_date,bar_time）；
  禁全表扫 / 禁 SELECT DISTINCT code / 禁 `WHERE trade_date=?` 单日全市场扫；单频 5m，禁 1m。
- 主库只读 URI（file:data/fusiontrader.db?mode=ro&query_only=ON）；零写库、零快照、零回补；
  不写 factor_validation_results；诊断产物只落 --out-dir（默认 data/sldev061/，不进 git）。
- 前瞻收益一律 `import` 复用 sldev057.build_hfq_panel（HFQ，T+5 收盘），禁第三套复权口径；
  不改 sldev059 / sldev057 / sldev060（运行前后 MD5 取证写入 meta）。
- 预注册 6 因子、窗口 = 最近 20 个该票有效交易日、方向锁死、Bonferroni m=6（α=0.008333）、
  R3 路径 (b)：仅 IS 诊断 + 组合层模拟，不跑 --official、不消耗 R3、不做 OOS。
- 不做行业/市值中性化（派单 §二：SL-DEV-060 已证伪其徒增稀释）。

用法：
    .venv/bin/python scripts/sldev061_minute_intraday_is.py --out-dir data/sldev061
    .venv/bin/python scripts/sldev061_minute_intraday_is.py --limit-codes 40   # 调试
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as _dt
import hashlib
import importlib.util
import json
import math
import os
import sqlite3
import sys
import time
import traceback
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# ---- 复用 sldev057（只 import，不改该文件） ----
_spec = importlib.util.spec_from_file_location(
    "sldev057", os.path.join(_SCRIPTS, "sldev057_pead_margin_is.py"))
s57 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s57)  # noqa: E402

from src.factors import validation  # noqa: E402
from scipy import stats as _st  # noqa: E402

MAIN_DB = s57.MAIN_DB
HORIZON = s57.HORIZON            # 5 个可交易日
MIN_N = s57.MIN_N                # 30，只读引用，不改
EXISTING_FACTORS = s57.EXISTING_FACTORS  # gtja191_171 / alpha101_040 / gtja191_144（G7 池）

MIN_DB = os.path.join(_ROOT, "data", "store_str_minute_history.db")
MIN_URI = f"file:{MIN_DB}?mode=ro&immutable=1"
MAIN_URI = f"file:{MAIN_DB}?mode=ro&query_only=ON"

MINUTE_START = "2024-11-01"      # 分钟库 5m 实测起点 2024-11-12（派单 §一.2「483 交易日」）；左侧留缓冲
MINUTE_END = "2026-11-30"        # 数据实到 2026-11-09（派单 §二「样本截止」）
EVAL_START = "2024-11-01"        # 派单 §三.1「分钟库有效交易日」全区间；窗口预热由 rbs[WIN_DAYS:] 扣除
EVAL_END = "2026-11-30"
WIN_DAYS = 20                    # 派单 §二：最近 20 个有效交易日
MIN_BARS = 40                    # 派单 §二：当日有效 bar ≥40 根
BONF_M = 6
BONF_ALPHA = 0.05 / BONF_M
BASELINE_COMMIT_DISPATCH = "481d916"
PROTECTED_SCRIPTS = (
    "scripts/sldev059_b_family_window_is.py",
    "scripts/sldev057_pead_margin_is.py",
    "scripts/sldev060_pead_margin_neutral_is.py",
)
# 组合层：5 交易日调仓、多头取前 10%、单边千三
REBAL_STEP = 5
TOP_FRAC = 0.10
COST_PER_SIDE = 0.003
PERIODS_PER_YEAR = 243.0 / REBAL_STEP

# ---- 预注册清单（派单 §二 写死，改即作废本轮） ----
PREREG = {
    "task": "SL-DEV-061",
    "factors": [
        {"id": "F-1", "name": "m_intraday_rev_20d", "formula": "-mean20(r_id)", "dir": "+",
         "basis": "日内过度反应反转（A股 T+1，券商金工「理想反转」族）"},
        {"id": "F-2", "name": "m_overnight_mom_20d", "formula": "mean20(r_on)", "dir": "+",
         "basis": "隔夜溢价 / 情绪延续（A股隔夜-日内分解经典结论）"},
        {"id": "F-3", "name": "m_downvol_share_20d", "formula": "mean20(dv)", "dir": "+",
         "basis": "下行波动率占比（下行风险过度定价补偿）"},
        {"id": "F-4", "name": "m_low_rv_20d", "formula": "-mean20(rv)", "dir": "+",
         "basis": "低波异象（A股小盘低博弈波动溢价）"},
        {"id": "F-5", "name": "m_tail_rev_20d", "formula": "-mean20(r_tail)", "dir": "+",
         "basis": "尾盘异动次日反转（收盘集合竞价过度反应）"},
        {"id": "F-6", "name": "m_amihud_20d", "formula": "mean20(illiq)", "dir": "+",
         "basis": "非流动性溢价（Amihud 2002，小盘信息消化慢）"},
    ],
    "window": f"截至 rb（含）的最近 {WIN_DAYS} 个该票有效交易日；逐因子要求 {WIN_DAYS} 日全非空，不插补",
    "bar_rule": f"5m，bar_time 升序 0935–1500，当日有效 bar ≥{MIN_BARS} 根",
    "neutralization": "无（不做行业/市值中性化）",
    "bonferroni": {"m": BONF_M, "alpha": BONF_ALPHA},
    "r3_path": "(b) IS 六门诊断 + 组合层模拟；未跑 --official、未消耗 R3、未经新样本外验证",
    "portfolio": {
        "rebalance": f"每 {REBAL_STEP} 个有效交易日调仓一次，持有至 T+{HORIZON}",
        "long": f"合成值前 {int(TOP_FRAC * 100)}% 等权",
        "cost": f"单边 {COST_PER_SIDE:.4f}（cost = {COST_PER_SIDE} × Σ|w_t − w_(t−1)|，含买卖双边名义额）",
        "criteria": "成本后年化 ≥10% 且 最大回撤 ≤20% 且 Q5−Q1>0 且 成本后超额>0（四项全成立才标可用）",
    },
}


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def md5_file(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_mtime(path: str) -> str:
    return _dt.datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds")


def connect_min():
    con = sqlite3.connect(MIN_URI, uri=True, timeout=30)
    con.execute("PRAGMA query_only=ON")
    return con


def connect_main():
    con = sqlite3.connect(MAIN_URI, uri=True, timeout=30)
    con.execute("PRAGMA query_only=ON")
    return con


def minute_code(code: str) -> str:
    return code.replace(".", "")


def main_code(mcode: str) -> str:
    return mcode[:2] + "." + mcode[2:]


def list_stock_codes(con_main) -> list[str]:
    return sorted(r[0] for r in con_main.execute("SELECT code FROM stock_meta"))


def clean_json(obj):
    """NaN/Inf → None；numpy 标量 → python 原生（写 JSON 用）。"""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return clean_json(obj.tolist())
    return obj


# --------------------------------------------------------------------------- #
# 1) 单票 5m → 日频指标（按 code 分块走主键聚簇）
# --------------------------------------------------------------------------- #
def load_minute_daily(con_min, mcode: str) -> dict | None:
    """返回该票在 [MINUTE_START, MINUTE_END] 的日频指标（仅保留有效交易日 n≥40）。"""
    rows = con_min.execute(
        "SELECT trade_date, bar_time, open, close, amount FROM min_bar "
        "WHERE code=? AND freq='5m' AND trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date, bar_time",
        (mcode, MINUTE_START, MINUTE_END),
    ).fetchall()
    if not rows:
        return None
    n = len(rows)
    arr = np.array(rows, dtype=object)
    dates = arr[:, 0].astype(str)
    bt = arr[:, 1].astype(str)
    op = arr[:, 2].astype(float)
    cl = arr[:, 3].astype(float)
    am = np.nan_to_num(arr[:, 4].astype(float), nan=0.0)

    uniq, starts = np.unique(dates, return_index=True)
    ends = np.r_[starts[1:], n]
    cnt = (ends - starts).astype(float)

    # 当日首/末 bar：0935 open / 1500 close / 1445 close
    open0935 = np.where(bt[starts] == "0935", op[starts], np.nan)
    close1500 = np.where(bt[ends - 1] == "1500", cl[ends - 1], np.nan)
    c1445 = np.where(bt == "1445", cl, np.nan)
    close1445 = np.fmax.reduceat(c1445, starts)
    amount_sum = np.add.reduceat(am, starts)

    # 日内 5m 对数收益（跨日不连）
    pos = cl > 0
    logc = np.where(pos, np.log(np.where(pos, cl, 1.0)), np.nan)
    dlog = np.diff(logc)
    ok = (dates[1:] == dates[:-1]) & np.isfinite(dlog)
    d_al = np.zeros(n)
    ok_al = np.zeros(n, dtype=bool)
    d_al[1:] = np.where(ok, dlog, 0.0)
    ok_al[1:] = ok
    c1 = np.add.reduceat(ok_al.astype(float), starts)
    s1 = np.add.reduceat(d_al, starts)
    s2 = np.add.reduceat(d_al * d_al, starts)
    var = (s2 - s1 * s1 / np.maximum(c1, 1.0)) / np.maximum(c1 - 1.0, 1.0)
    rv = np.sqrt(np.maximum(var, 0.0)) * np.sqrt(cnt)
    dv_num = np.add.reduceat(np.where(ok_al & (d_al < 0), d_al * d_al, 0.0), starts)
    dv = np.where(s2 > 0, dv_num / np.where(s2 > 0, s2, 1.0), np.nan)

    with np.errstate(divide="ignore", invalid="ignore"):
        r_id = np.where(open0935 > 0, close1500 / open0935 - 1.0, np.nan)
        r_tail = np.where(close1445 > 0, close1500 / close1445 - 1.0, np.nan)
        illiq = np.where(amount_sum > 0, np.abs(r_id) / amount_sum * 1e8, np.nan)

    valid = ((cnt >= MIN_BARS) & (c1 == cnt - 1) & np.isfinite(open0935)
             & np.isfinite(close1500))
    if not valid.any():
        return None
    return {
        "dates": uniq[valid],
        "open0935": open0935[valid],
        "close1500": close1500[valid],
        "r_id": r_id[valid],
        "rv": rv[valid],
        "dv": dv[valid],
        "r_tail": r_tail[valid],
        "illiq": illiq[valid],
        "bars": cnt[valid],
        "days_all": int(len(uniq)),
    }


def roll_mean_strict(a: np.ndarray, win: int = WIN_DAYS) -> np.ndarray:
    """最近 win 个有效日的严格均值：窗口内任一空 → 该日空（不插补）。"""
    out = np.full(len(a), np.nan)
    if len(a) >= win:
        w = sliding_window_view(a, win)
        ok = np.isfinite(w).all(axis=1)
        m = w.mean(axis=1)
        out[win - 1:] = np.where(ok, m, np.nan)
    return out


def build_factors(d: dict) -> dict:
    """6 个预注册因子（方向已写入符号）。"""
    r_on = np.full(len(d["dates"]), np.nan)
    if len(r_on) > 1:
        r_on[1:] = d["open0935"][1:] / d["close1500"][:-1] - 1.0
    return {
        "m_intraday_rev_20d": -roll_mean_strict(d["r_id"]),
        "m_overnight_mom_20d": roll_mean_strict(r_on),
        "m_downvol_share_20d": roll_mean_strict(d["dv"]),
        "m_low_rv_20d": -roll_mean_strict(d["rv"]),
        "m_tail_rev_20d": -roll_mean_strict(d["r_tail"]),
        "m_amihud_20d": roll_mean_strict(d["illiq"]),
    }


# --------------------------------------------------------------------------- #
# 2) 截面与评估
# --------------------------------------------------------------------------- #
def zscore(x: np.ndarray) -> np.ndarray:
    m = np.isfinite(x)
    if m.sum() < 2:
        return np.full(len(x), np.nan)
    v = x[m]
    mu, sd = v.mean(), v.std(ddof=1)
    out = np.full(len(x), np.nan)
    if sd > 0:
        out[m] = (v - mu) / sd
    return out


def quantile_groups(x: np.ndarray, k: int = 5) -> np.ndarray:
    """按因子值升序分 k 组（0..k-1），仅对有限值；返回 int 数组（-1=空）。"""
    out = np.full(len(x), -1, dtype=int)
    m = np.isfinite(x)
    n = int(m.sum())
    if n < k:
        return out
    order = np.argsort(x[m], kind="mergesort")
    ranks = np.empty(n, dtype=int)
    ranks[order] = np.arange(n)
    groups = np.minimum((ranks * k) // n, k - 1)
    out[m] = groups
    return out


def max_drawdown(cum: np.ndarray) -> float:
    if len(cum) == 0:
        return float("nan")
    peak = np.maximum.accumulate(cum)
    dd = cum / np.where(peak > 0, peak, 1.0) - 1.0
    return float(dd.min())


def annualize(cum_final: float, n_periods: int) -> float:
    if n_periods <= 0 or not np.isfinite(cum_final) or cum_final <= -1:
        return float("nan")
    return float((1.0 + cum_final) ** (PERIODS_PER_YEAR / n_periods) - 1.0)


def t_stat(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 3 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))


def bonferroni_p(t: float, n: int) -> float:
    if not np.isfinite(t) or n < 3:
        return float("nan")
    return float(2.0 * (1.0 - _st.t.cdf(abs(t), df=n - 1)))


def evaluate_factor(name, F, fwd, anom, roster, rbs, cidx, codes):
    """单因子六门 + Bonferroni + 逐期 IC + 分段（2025/2026）。"""
    periods, ex_vals = [], {n: [] for n in EXISTING_FACTORS}
    per_period, ns = [], []
    for p, reb in enumerate(rbs):
        members = roster.get(reb)
        if not members:
            continue
        idx = np.array([cidx[c] for c in members], dtype=int)
        f = F[p, idx]
        r = fwd[p, idx]
        keep = np.isfinite(f) & np.isfinite(r)
        if anom is not None:
            keep &= ~anom[p, idx]
        if int(keep.sum()) < MIN_N:
            continue
        codes_k = [codes[j] for j in idx[keep]]
        fs = pd.Series(f[keep], index=codes_k, dtype=float)
        rs = pd.Series(r[keep], index=codes_k, dtype=float)
        periods.append((fs, rs))
        per = validation.cross_sectional_ic_one_period(fs, rs)
        res_p, n_p = per
        ns.append(n_p)
        per_period.append({
            "rb": reb, "n": n_p,
            "ic": None if res_p is None else float(res_p["ic"]),
            "rankic": None if res_p is None else float(res_p["rankic"]),
        })
        for en in EXISTING_FACTORS:
            ex_vals[en].append(_EX_MAT[en][p, idx][keep])

    existing = {en: np.concatenate(ex_vals[en]) for en in EXISTING_FACTORS
                if ex_vals[en]}
    res = validation.validate_factor_cross_sectional(name, periods, existing_factors=existing)

    # Bonferroni（G3 双侧 p，m=6）
    p_b = bonferroni_p(res.get("t_value"), int(res.get("valid_periods") or 0))
    res["bonferroni"] = {
        "m": BONF_M, "alpha": BONF_ALPHA, "p_value": p_b,
        "pass": bool(np.isfinite(p_b) and p_b < BONF_ALPHA),
    }
    # 分段（派单 §三.3 要求 2025 / 2026；本单样本自 2024-12 起，2024 段一并报出）
    seg = {}
    for y in ("2024", "2025", "2026"):
        vals = [x["ic"] for x in per_period if x["rb"].startswith(y) and x["ic"] is not None]
        seg[y] = {
            "periods": len(vals),
            "ic_mean": float(np.mean(vals)) if vals else None,
            "rankic_mean": None,
        }
        rv = [x["rankic"] for x in per_period if x["rb"].startswith(y) and x["rankic"] is not None]
        seg[y]["rankic_mean"] = float(np.mean(rv)) if rv else None
    res["segments"] = seg
    res["per_period"] = per_period
    res["per_period_n"] = ns
    # 结论口径（六门不放宽 + Bonf6；不设「改造」这类非认可出口）
    # 键名以 validation.py 返回为准：G4(有效期数≥2)=G6_valid_periods、G5=G5_turnover；
    # 值域 True/False/"pending"（pending 记未判，不记淘汰）。
    g = res.get("gates") or {}
    all_gates = ["G1_IC_RankIC", "G2_ICIR", "G3_t", "G6_valid_periods",
                 "G5_turnover", "G6_IC_decay", "G7_corr_neutral"]
    failed = [k for k in all_gates if g.get(k) is False]
    unknown = [k for k in all_gates if g.get(k) is not True and g.get(k) is not False]
    bonf_fail = not res["bonferroni"]["pass"]
    if not failed and not unknown and not bonf_fail:
        res["recommend"] = "送验（六门全过 + Bonf6；未经新样本外验证）"
    elif failed or bonf_fail:
        reasons = failed + (["Bonferroni(m=6)"] if bonf_fail else [])
        res["recommend"] = "淘汰（未过：" + "、".join(reasons) + "；未经新样本外验证）"
    else:
        res["recommend"] = "未判（门不可判：" + "、".join(unknown) + "）"
    return res, periods


def portfolio_run(label, comp, fwd, roster, rbs, cidx, codes, mv_by_code):
    """5 日调仓多头 + 多空 + 5 分位 + 市值五分位。"""
    holdings_prev: dict[str, float] = {}
    gross_list, net_list, bench_list, ls_list = [], [], [], []
    q_means = {i: [] for i in range(5)}
    mv_means = {i: [] for i in range(5)}
    period_meta = []

    rebal_idx = list(range(0, len(rbs), REBAL_STEP))
    for p in rebal_idx:
        reb = rbs[p]
        members = roster.get(reb)
        if not members:
            continue
        idx = np.array([cidx[c] for c in members], dtype=int)
        f = comp[p, idx]
        r = fwd[p, idx]
        keep = np.isfinite(f) & np.isfinite(r)
        if int(keep.sum()) < max(MIN_N, 10):
            continue
        codes_k = [codes[j] for j in idx[keep]]
        f_k, r_k = f[keep], r[keep]
        n_k = len(codes_k)

        # 5 分位（升序：Q1 低值 … Q5 高值）
        grp = quantile_groups(f_k, 5)
        for gi in range(5):
            sel = grp == gi
            if sel.any():
                q_means[gi].append(float(r_k[sel].mean()))

        # 多头 = 前 10%（合成值最高）
        k_top = max(1, int(round(n_k * TOP_FRAC)))
        order = np.argsort(-f_k, kind="mergesort")
        hold_idx = order[:k_top]
        w = 1.0 / k_top
        cur = {codes_k[j]: w for j in hold_idx}
        gross = float(r_k[hold_idx].mean())

        # 换手：Σ|w_t − w_(t−1)|（缺失=0，双边名义额）
        keys = set(cur) | set(holdings_prev)
        traded = sum(abs(cur.get(k, 0.0) - holdings_prev.get(k, 0.0)) for k in keys)
        cost = COST_PER_SIDE * traded
        net = gross - cost

        bench = float(r_k.mean())
        # 多空：多头 − 空头（后 10%）
        k_bot = k_top
        short_idx = order[-k_bot:]
        ls = float(r_k[hold_idx].mean() - r_k[short_idx].mean())

        # 市值五分位（多头持仓按当日 circulating_mv 分组）
        mv = np.array([mv_by_code.get(c, {}).get(reb, np.nan) for c in codes_k], dtype=float)
        mv_grp = quantile_groups(mv, 5)
        for gi in range(5):
            sel = mv_grp[hold_idx] == gi
            if sel.any():
                mv_means[gi].append(float(r_k[hold_idx][sel].mean()))

        holdings_prev = cur
        gross_list.append(gross)
        net_list.append(net)
        bench_list.append(bench)
        ls_list.append(ls)
        period_meta.append({"rb": reb, "n": n_k, "hold": k_top,
                            "gross": gross, "cost": cost, "net": net,
                            "traded": traded, "bench": bench, "ls": ls})

    net_arr = np.array(net_list, dtype=float)
    gross_arr = np.array(gross_list, dtype=float)
    bench_arr = np.array(bench_list, dtype=float)
    cum = np.cumprod(1.0 + net_arr) if len(net_arr) else np.array([])
    cum_final = float(cum[-1] - 1.0) if len(cum) else float("nan")
    cum_bench = np.cumprod(1.0 + bench_arr) if len(bench_arr) else np.array([])
    bench_final = float(cum_bench[-1] - 1.0) if len(cum_bench) else float("nan")
    excess = float(net_arr.mean() - bench_arr.mean()) if len(net_arr) else float("nan")

    q5 = float(np.mean(q_means[4])) if q_means[4] else float("nan")
    q1 = float(np.mean(q_means[0])) if q_means[0] else float("nan")
    q_series = [float(np.mean(q_means[i])) if q_means[i] else float("nan") for i in range(5)]
    mono = None
    if all(np.isfinite(q_series)):
        inc = sum(1 for a, b in zip(q_series, q_series[1:]) if b > a)
        mono = inc / 4.0

    ann = annualize(cum_final, len(net_arr))
    mdd = max_drawdown(cum) if len(cum) else float("nan")
    winrate = float((net_arr > 0).mean()) if len(net_arr) else float("nan")
    criteria = {
        "annualized_ge_10pct": bool(np.isfinite(ann) and ann >= 0.10),
        "maxdd_le_20pct": bool(np.isfinite(mdd) and mdd >= -0.20),
        "q5_minus_q1_gt_0": bool(np.isfinite(q5 - q1) and (q5 - q1) > 0),
        "excess_gt_0": bool(np.isfinite(excess) and excess > 0),
    }
    usable = all(criteria.values())
    return {
        "label": label,
        "periods": len(net_arr),
        "rebalance_step": REBAL_STEP,
        "top_frac": TOP_FRAC,
        "cost_per_side": COST_PER_SIDE,
        "cum_return_net": cum_final,
        "annualized_net": ann,
        "max_drawdown_net": mdd,
        "win_rate_net": winrate,
        "cum_return_gross": float(np.prod(1.0 + gross_arr) - 1.0) if len(gross_arr) else None,
        "benchmark_cum_return": bench_final,
        "benchmark_annualized": annualize(bench_final, len(bench_arr)),
        "excess_mean_per_period_net": excess,
        "excess_cum_net": (cum_final - bench_final) if np.isfinite(cum_final) and np.isfinite(bench_final) else None,
        "long_short_mean": float(np.mean(ls_list)) if ls_list else None,
        "long_short_t": t_stat(np.array(ls_list, dtype=float)),
        "quintile_means": q_series,
        "q5_minus_q1": q5 - q1,
        "monotonic_ratio": mono,
        "mv_quintile_long_means": [float(np.mean(mv_means[i])) if mv_means[i] else None for i in range(5)],
        "criteria": criteria,
        "usable": bool(usable),
        "period_detail": period_meta,
    }


_EX_MAT: dict[str, np.ndarray] = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev061"))
    ap.add_argument("--limit-codes", type=int, default=0, help="仅调试：限制股票数")
    ap.add_argument("--limit-periods", type=int, default=0, help="仅调试：限制 rb 数")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t_start = time.time()

    print(f"[SL-DEV-061] baseline={BASELINE_COMMIT_DISPATCH} out={args.out_dir}", flush=True)
    protected_before = {p: md5_file(os.path.join(_ROOT, p)) for p in PROTECTED_SCRIPTS}
    db_mtime_before = {MIN_DB: file_mtime(MIN_DB), MAIN_DB: file_mtime(MAIN_DB)}

    con_main = connect_main()
    con_min = connect_min()
    codes_all = list_stock_codes(con_main)
    if args.limit_codes:
        codes_all = codes_all[: args.limit_codes]
    print(f"[codes] stock_meta={len(codes_all)}", flush=True)

    # ---- 1) 分钟 5m → 日频指标（按 code 分块） ----
    data: dict[str, dict] = {}
    stats = defaultdict(int)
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
        stats["days_all"] += int(d["days_all"])
        stats["bars_total"] += int(d["bars"].sum())
        if i % 500 == 0:
            print(f"  [minute] {i}/{len(codes_all)} codes, ok={stats['codes_with_minute']} "
                  f"{time.time() - t0:.0f}s", flush=True)
    print(f"[minute] done {stats['codes_with_minute']}/{len(codes_all)} codes, "
          f"valid_days={stats['valid_days']}, {time.time() - t0:.0f}s", flush=True)

    # ---- 2) 市值（per code，主键 (code,trade_date) 前缀） ----
    mv_by_code: dict[str, dict] = {}
    for code in data:
        rows = con_main.execute(
            "SELECT trade_date, circulating_mv FROM daily_market_cap "
            "WHERE code=? AND trade_date>=? AND trade_date<=?",
            (code, EVAL_START, MINUTE_END),
        ).fetchall()
        mv_by_code[code] = {r[0]: float(r[1]) for r in rows if r[1] and r[1] > 0}

    # ---- 3) rb 网格与 roster ----
    date_sets = defaultdict(set)
    for code, d in data.items():
        for dt in d["dates"]:
            if EVAL_START <= dt <= EVAL_END:
                date_sets[dt].add(code)
    rbs = sorted(date_sets)
    cal_n = len(rbs)
    # 派单 §三.1「（约 483 日，扣除窗口与前瞻后约 450 期）」：
    # 前 WIN_DAYS 个市场交易日只作 20 日窗口预热（该票 20 个有效交易日窗口尚未满），不作为评估期。
    warmup = rbs[:WIN_DAYS]
    rbs = rbs[WIN_DAYS:]
    print(f"[grid] cal={cal_n} warmup={len(warmup)} "
          f"[{warmup[0] if warmup else None}..{warmup[-1] if warmup else None}] "
          f"eval_rbs={len(rbs)}", flush=True)
    if args.limit_periods:
        rbs = rbs[: args.limit_periods]
    roster = {}
    for reb in rbs:
        roster[reb] = {c for c in date_sets[reb] if mv_by_code.get(c, {}).get(reb)}
    period_n = [len(roster[r]) for r in rbs]
    print(f"[grid] rbs={len(rbs)} first={rbs[0] if rbs else None} last={rbs[-1] if rbs else None} "
          f"n_median={int(np.median(period_n)) if period_n else 0} n_min={min(period_n) if period_n else 0}", flush=True)

    codes = sorted(data)
    cidx = {c: j for j, c in enumerate(codes)}
    P, C = len(rbs), len(codes)
    pidx = {reb: p for p, reb in enumerate(rbs)}

    # ---- 4) 因子矩阵 ----
    F = {f["name"]: np.full((P, C), np.nan) for f in PREREG["factors"]}
    for code, d in data.items():
        j = cidx[code]
        ds = d["dates"]
        for k, dt in enumerate(ds):
            p = pidx.get(dt)
            if p is None:
                continue
            for f in PREREG["factors"]:
                F[f["name"]][p, j] = d["factors"][f["name"]][k]

    # ---- 4b) 数据质量：无 5m bar 日（停牌/缺数据/未上市），以全市场有效日为日历 ----
    expected_days = 0
    missing_days = 0
    codes_with_any_factor = 0
    f0 = PREREG["factors"][0]["name"]
    for code, d in data.items():
        ds = d["dates"]
        if len(ds) == 0:
            continue
        exp = bisect.bisect_right(rbs, ds[-1]) - bisect.bisect_left(rbs, ds[0])
        expected_days += exp
        missing_days += max(exp - int(len(ds)), 0)
        if np.isfinite(F[f0][:, cidx[code]]).any():
            codes_with_any_factor += 1
    print(f"[quality] days_all={stats['days_all']} valid_days={stats['valid_days']} "
          f"dropped_bars={stats['days_all'] - stats['valid_days']} "
          f"expected={expected_days} missing={missing_days} "
          f"codes_with_factor={codes_with_any_factor}", flush=True)

    # ---- 5) HFQ 面板（复用 057：T+5 forward + G7 既有因子 + 复权跳变标记） ----
    t0 = time.time()
    hp = s57.build_hfq_panel(codes, roster, rbs)
    fwd = hp["fwd"]
    _EX_MAT["gtja191_171"] = hp["ex171"]
    _EX_MAT["gtja191_144"] = hp["ex144"]
    _EX_MAT["alpha101_040"] = hp["v040"]
    anom = hp.get("anom")
    print(f"[hfq] done codes={len(codes)} rbs={len(rbs)} {time.time() - t0:.0f}s "
          f"stats={dict(hp.get('stats') or {})}", flush=True)

    # ---- 6) 单因子六门 ----
    results = {}
    periods_by_factor = {}
    for f in PREREG["factors"]:
        name = f["name"]
        res, periods = evaluate_factor(name, F[name], fwd, anom, roster, rbs, cidx, codes)
        res["id"] = f["id"]
        res["formula"] = f["formula"]
        res["prereg_dir"] = f["dir"]
        res["direction_ok"] = bool((res.get("ic") or 0) > 0)
        results[name] = res
        periods_by_factor[name] = periods
        print(f"[gate] {name}: ic={res.get('ic')} rankic={res.get('rankic')} "
              f"icir={res.get('icir')} t={res.get('t_value')} valid={res.get('valid_periods')} "
              f"p_b={res['bonferroni']['p_value']} pass={res['bonferroni']['pass']}", flush=True)

    # ---- 7) 组合层 ----
    # comp_eq = 6 因子每期 z-score 等权
    comp_eq = np.full((P, C), np.nan)
    zs = []
    for f in PREREG["factors"]:
        Z = np.full((P, C), np.nan)
        for p in range(P):
            Z[p] = zscore(F[f["name"]][p])
        zs.append(Z)
    stack = np.stack(zs)                      # (6,P,C)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        comp_eq = np.nanmean(stack, axis=0)

    gate_names = [n for n, r in results.items()
                  if (r.get("gates") or {}).get("G1_IC_RankIC") is True
                  and (r.get("gates") or {}).get("G2_ICIR") is True
                  and (r.get("gates") or {}).get("G3_t") is True
                  and r["bonferroni"]["pass"]]
    if gate_names:
        idxs = [PREREG["factors"].index(next(f for f in PREREG["factors"] if f["name"] == n))
                for n in gate_names]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            comp_gate = np.nanmean(stack[idxs], axis=0)
    else:
        comp_gate = np.full((P, C), np.nan)

    # 单因子组合（诊断，便于对照）
    port = {
        "comp_eq": portfolio_run("comp_eq", comp_eq, fwd, roster, rbs, cidx, codes, mv_by_code),
        "comp_gate": portfolio_run("comp_gate", comp_gate, fwd, roster, rbs, cidx, codes, mv_by_code),
    }
    port["comp_gate"]["factors"] = gate_names
    for f in PREREG["factors"]:
        name = f["name"]
        port[name] = portfolio_run(name, F[name], fwd, roster, rbs, cidx, codes, mv_by_code)

    # 因子间相关矩阵（G7 池外补充，派单要求；逐期按公共标的对齐后拼接）
    corr = {}
    names = list(results)

    def pair_corr(pa, pb):
        xs, ys = [], []
        for (fa, _), (fb, _) in zip(pa, pb):
            common = fa.index.intersection(fb.index)
            if len(common) < MIN_N:
                continue
            xs.append(fa.loc[common].to_numpy(dtype=float))
            ys.append(fb.loc[common].to_numpy(dtype=float))
        if not xs:
            return None
        x = np.concatenate(xs)
        y = np.concatenate(ys)
        m = np.isfinite(x) & np.isfinite(y)
        if int(m.sum()) <= 10:
            return None
        return float(np.corrcoef(x[m], y[m])[0, 1])

    for i, a in enumerate(names):
        for b in names[i + 1:]:
            corr[f"{a}~{b}"] = pair_corr(periods_by_factor[a], periods_by_factor[b])

    protected_after = {p: md5_file(os.path.join(_ROOT, p)) for p in PROTECTED_SCRIPTS}
    db_mtime_after = {MIN_DB: file_mtime(MIN_DB), MAIN_DB: file_mtime(MAIN_DB)}

    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = {
        "meta": {
            "task": "SL-DEV-061",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "baseline_commit_dispatch": BASELINE_COMMIT_DISPATCH,
            "head_commit_at_run": _git_head(),
            "main_db": os.path.relpath(MAIN_DB, _ROOT),
            "minute_db": os.path.relpath(MIN_DB, _ROOT),
            "minute_uri": MIN_URI.replace(MIN_DB, "<minute_db>"),
            "eval_window": [EVAL_START, EVAL_END],
            "minute_fetch_window": [MINUTE_START, MINUTE_END],
            "horizon": HORIZON,
            "win_days": WIN_DAYS,
            "min_bars": MIN_BARS,
            "min_cross_section_n": MIN_N,
            "gate_version": "validation.py:validate_factor_cross_sectional（G1–G7 原值，未放宽）",
            "protected_scripts_md5_before": protected_before,
            "protected_scripts_md5_after": protected_after,
            "protected_scripts_unchanged": protected_before == protected_after,
            "db_mtime_before": db_mtime_before,
            "db_mtime_after": db_mtime_after,
            "db_mtime_unchanged": db_mtime_before == db_mtime_after,
            "elapsed_s": None,
            "limit_codes": args.limit_codes,
            "limit_periods": args.limit_periods,
        },
        "prereg": PREREG,
        "universe": {
            "stock_meta_codes": len(codes_all),
            "codes_with_minute": stats["codes_with_minute"],
            "codes_no_minute": stats["no_minute"],
            "codes_with_any_factor": codes_with_any_factor,
            "factor_cover_rate": (codes_with_any_factor / stats["codes_with_minute"]
                                  if stats["codes_with_minute"] else None),
            "valid_days_total": stats["valid_days"],
            "days_all_total": stats["days_all"],
            "days_dropped_bars": stats["days_all"] - stats["valid_days"],
            "valid_rate": (stats["valid_days"] / stats["days_all"]
                           if stats["days_all"] else None),
            "bars_total": stats["bars_total"],
            "bars_per_valid_day": (stats["bars_total"] / stats["valid_days"]
                                   if stats["valid_days"] else None),
            "expected_days": expected_days,
            "missing_days": missing_days,
            "missing_rate": (missing_days / expected_days if expected_days else None),
            "periods": len(rbs),
            "calendar_days": cal_n,
            "window_warmup_days": len(warmup),
            "window_warmup_span": [warmup[0], warmup[-1]] if warmup else None,
            "period_first": rbs[0] if rbs else None,
            "period_last": rbs[-1] if rbs else None,
            "n_median": int(np.median(period_n)) if period_n else 0,
            "n_min": int(min(period_n)) if period_n else 0,
            "n_max": int(max(period_n)) if period_n else 0,
            "bars_rule": f"当日 5m bar ≥{MIN_BARS} 根",
            "mv_rule": "daily_market_cap.circulating_mv 非空且>0",
        },
        "hfq_panel": {"codes": len(codes), "stats": dict(hp.get("stats") or {})},
        "results": results,
        "portfolio": port,
        "factor_corr_matrix": corr,
    }
    out["meta"]["elapsed_s"] = round(time.time() - t_start, 1)

    json_path = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    csv_path = os.path.join(args.out_dir, f"is_matrix_{ts}.csv")
    port_path = os.path.join(args.out_dir, f"portfolio_{ts}.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(clean_json(out), fh, ensure_ascii=False, indent=1)
    with open(port_path, "w", encoding="utf-8") as fh:
        json.dump(clean_json({"meta": out["meta"], "portfolio": port,
                              "factor_corr_matrix": corr}), fh, ensure_ascii=False, indent=1)

    cols = ["factor", "id", "ic", "rankic", "icir", "t_value", "ic_win_rate",
            "valid_periods", "total_periods", "coverage", "min_period_n",
            "bonf_p", "bonf_pass", "direction_ok", "passed", "recommend",
            "G1_IC_RankIC", "G2_ICIR", "G3_t", "G6_valid_periods", "G5_turnover",
            "G6_IC_decay", "G7_corr_neutral", "decay_note", "decay_valid_n"]
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for name, r in results.items():
            g = r.get("gates") or {}
            w.writerow([
                name, r.get("id"), r.get("ic"), r.get("rankic"), r.get("icir"),
                r.get("t_value"), r.get("ic_win_rate"), r.get("valid_periods"),
                r.get("total_periods"), r.get("coverage"), r.get("min_period_n"),
                r["bonferroni"]["p_value"], r["bonferroni"]["pass"],
                r.get("direction_ok"), r.get("passed"), r.get("recommend"),
                g.get("G1_IC_RankIC"), g.get("G2_ICIR"), g.get("G3_t"),
                g.get("G6_valid_periods"), g.get("G5_turnover"), g.get("G6_IC_decay"),
                g.get("G7_corr_neutral"), r.get("decay_note"), r.get("decay_valid_n"),
            ])

    print(f"[out] {json_path}\n[out] {csv_path}\n[out] {port_path}", flush=True)
    print(f"[done] elapsed={time.time() - t_start:.1f}s protected_unchanged="
          f"{protected_before == protected_after} db_mtime_unchanged="
          f"{db_mtime_before == db_mtime_after}", flush=True)
    return 0


def _git_head() -> str:
    try:
        import subprocess
        return subprocess.check_output(["git", "-C", _ROOT, "rev-parse", "--short", "HEAD"],
                                       text=True).strip()
    except Exception:  # noqa: BLE001
        return ""


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(2)
