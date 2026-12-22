#!/usr/bin/env python
"""SL-DEV-057 · 首批事件族候选因子构造与 IS 六门诊断（PEAD P-1~P-4 + 两融 M-1~M-5）。

边界（派单 §一/§四 写死，本脚本不越界）：
- 只读 URI（主库 mode=ro&query_only=ON；两融库 mode=ro&immutable=1&query_only=ON）；
  零写库、零快照、零回补；不写 factor_validation_results。
- universe 一律 `universe_snapshot_pit`（rule_version='research_universe_v1_pit'，
  756,951 行 / 204 期；对齐口径 = 表内名册全行，与 SL-AR-038/QA-134 的「同日对齐」一致；
  `included=1` 子集仅作敏感性诊断，不作主口径 —— 见交付件 §六 如实登记）。
- 禁 `--official`、不碰 OOS、R3 未消耗；一切结论「未经新样本外验证（R3 路径 b）」。
- 判据只调用 `src.factors.validation.validate_factor_cross_sectional`（G1~G7 原值），
  不改 LOCKED_CONFIG / gates.yaml / validation.py 任一行。
- 收益口径：沿用 `src/factors/cross_section.py::build_period_frame` —— HFQ close，
  reb 当日为基（要求当日有行情且 volume>0），未来第 5 个该票可交易日 close / reb close − 1；
  复权走 `pipeline.load_hfq`（apply_hfq，禁第三套口径）。

用法：
    .venv/bin/python scripts/sldev057_pead_margin_is.py --out-dir data/sldev057
    .venv/bin/python scripts/sldev057_pead_margin_is.py --out-dir /tmp/sldev057 --skip-existing
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as _dt
import json
import math
import os
import sqlite3
import sys
import time
import traceback
from collections import defaultdict

import numpy as np
import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, _ROOT)

from src.factors import pipeline  # noqa: E402
from src.factors import validation  # noqa: E402
import src.factors.gtja191 as _gtja  # noqa: E402
import src.factors.alpha101 as _alpha  # noqa: E402

MAIN_DB = os.path.join(_ROOT, "data", "fusiontrader.db")
MARGIN_DB = os.path.join(_ROOT, "data", "store_sys_margin.db")
UNIVERSE_RULE = "research_universe_v1_pit"
HORIZON = 5
MIN_N = validation.MIN_CROSS_SECTION_N  # 30，只读引用，不改
GATE_VERSION = "validation.py:393-416 / LOCKED_CONFIG 原值（G1 ic_mean&rankic_mean>=0.03 / G2 icir>0.5 / G3 |t|>=2 / 有效期数>=2 / G5 net>=0@双边千三 / G6 decay>=0.5 / G7 |corr|<0.7）"

# PEAD 因子编号（派单 §二 2.1）
PEAD_FACTORS = {
    "P-1_pead_sue": "delta_eps / sigma_delta（sigma 缺失→change_pct 降级并打 sigma_fallback）",
    "P-2_pead_yoy": "change_pct（预告幅度，负值保留）",
    "P-3_pead_stage": "stage 序数（1=预告 / 2=快报）",
    "P-4_pead_chain": "chain_flag 序数（yjyg_only=0 / yjkb_only=1 / chain_linked=2，按信息链完整度）",
}
MARGIN_FACTORS = {
    "M-1_rzr_bal_chg": "Δrzye / rzye_prev（自归一）",
    "M-2_rzr_buy": "rzmre / rzye_prev",
    "M-3_rq_short": "Δrqyl（融券余量变化，原始值）",
    "M-4_rzr_accel": "Δ²rzye（需连续两期，缺期跳过并计数）",
    "M-5_rzrq_ratio": "rzrqye / daily_market_cap.circulating_mv（code+trade_date join，失败率登记）",
}
CHAIN_ORDINAL = {"yjyg_only": 0, "yjkb_only": 1, "chain_linked": 2}
EXISTING_FACTORS = ("gtja191_171", "alpha101_040", "gtja191_144")


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def connect_main():
    con = sqlite3.connect(f"file:{MAIN_DB}?mode=ro&query_only=ON", uri=True)
    con.execute("PRAGMA query_only=ON")
    return con


def connect_margin():
    con = sqlite3.connect(f"file:{MARGIN_DB}?mode=ro&immutable=1&query_only=ON", uri=True)
    con.execute("PRAGMA query_only=ON")
    return con


def parse_date(v):
    if v is None:
        return None
    s = str(v).strip()
    if len(s) == 8 and s.isdigit():
        return _dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    try:
        return _dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


def finite(v):
    return v is not None and isinstance(v, (int, float)) and math.isfinite(float(v))


def clean_json(obj):
    """把 NaN/Inf/numpy 标量转成 JSON 可序列化值。"""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return f if math.isfinite(f) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def series_median(vals):
    a = [v for v in vals if v is not None]
    return float(np.median(a)) if a else None


# --------------------------------------------------------------------------- #
# 1) universe（PIT 名册）
# --------------------------------------------------------------------------- #
def load_universe(con):
    roster = defaultdict(set)
    for reb, code in con.execute(
        "SELECT rebalance_date, code FROM universe_snapshot_pit WHERE rule_version=?", (UNIVERSE_RULE,)
    ):
        roster[reb].add(code)
    rbs = sorted(roster)
    return roster, rbs


def load_universe_included(con):
    out = defaultdict(set)
    for reb, code in con.execute(
        "SELECT rebalance_date, code FROM universe_snapshot_pit WHERE rule_version=? AND included=1",
        (UNIVERSE_RULE,),
    ):
        out[reb].add(code)
    return out


# --------------------------------------------------------------------------- #
# 2) PEAD 截面构造
# --------------------------------------------------------------------------- #
def load_pead_events(con):
    rows = []
    for code, rp, ann, stage, d_eps, sigma, chg, chain in con.execute(
        """SELECT code, report_period, announce_date, stage, delta_eps, sigma_delta,
                  change_pct, chain_flag FROM stock_pead_factor"""
    ):
        rows.append({
            "code": code, "report_period": rp, "announce_date": ann,
            "stage": stage, "delta_eps": d_eps, "sigma_delta": sigma,
            "change_pct": chg, "chain_flag": chain,
        })
    return rows


def build_pead_cross_sections(events, roster, rbs):
    """返回 factor -> {reb: {code: value}} 与 groups -> {reb: {code: flags}}，加统计。"""
    stats = defaultdict(int)
    buckets = defaultdict(lambda: defaultdict(list))  # reb -> code -> [event]
    for e in events:
        ann = parse_date(e["announce_date"])
        if ann is None:
            stats["event_announce_unparsable"] += 1
            continue
        lo = bisect.bisect_left(rbs, ann.isoformat())
        for k in range(lo, len(rbs)):
            reb = rbs[k]
            rb = parse_date(reb)
            d = (rb - ann).days
            if d < 0:
                continue
            if d > 30:
                break
            if e["code"] not in roster[reb]:
                continue
            buckets[reb][e["code"]].append(e)

    factors = {f: defaultdict(dict) for f in PEAD_FACTORS}
    groups = defaultdict(dict)  # reb -> code -> {"stage":..., "late":...}
    for reb, per_code in buckets.items():
        for code, evs in per_code.items():
            # 一期多事件：取最新 announce_date；同日 tie-break 取 |SUE|（σ 可算）或 |change_pct| 更大者
            evs.sort(key=lambda e: (
                str(e["announce_date"]),
                abs((e["delta_eps"] / e["sigma_delta"]) if (finite(e["sigma_delta"]) and float(e["sigma_delta"]) != 0
                                                            and finite(e["delta_eps"])) else (e["change_pct"] if finite(e["change_pct"]) else 0.0)),
            ))
            e = evs[-1]
            stats["event_selected"] += 1
            if len(evs) > 1:
                stats["multi_event_codes"] += 1

            ann = parse_date(e["announce_date"])
            rp = parse_date(e["report_period"])
            late = None
            if rp is not None and ann is not None:
                late = 1 if (ann - rp).days > 180 else 0
                if late:
                    stats["late_disclosure_events"] += 1
            stage = int(e["stage"]) if e["stage"] in (1, 2) else None

            # P-1：sigma 缺失/为 0 → change_pct 降级（打标记，不伪造 σ）
            p1 = None
            sigma_fb = 0
            if finite(e["sigma_delta"]) and float(e["sigma_delta"]) != 0 and finite(e["delta_eps"]):
                p1 = float(e["delta_eps"]) / float(e["sigma_delta"])
            elif finite(e["change_pct"]):
                p1 = float(e["change_pct"])
                sigma_fb = 1
                stats["p1_sigma_fallback"] += 1
            else:
                stats["p1_undefined"] += 1
            if p1 is not None:
                factors["P-1_pead_sue"][reb][code] = p1

            if finite(e["change_pct"]):
                factors["P-2_pead_yoy"][reb][code] = float(e["change_pct"])
            if stage is not None:
                factors["P-3_pead_stage"][reb][code] = float(stage)
            chain = CHAIN_ORDINAL.get(e["chain_flag"])
            if chain is not None:
                factors["P-4_pead_chain"][reb][code] = float(chain)

            groups[reb][code] = {"stage": stage, "late": late, "sigma_fallback": sigma_fb}

    return factors, groups, dict(stats)


# --------------------------------------------------------------------------- #
# 3) 两融截面构造
# --------------------------------------------------------------------------- #
def build_margin_cross_sections(con_main, roster, rbs):
    mcon = connect_margin()
    mdates = [r[0] for r in mcon.execute(
        "SELECT DISTINCT trade_date FROM sys_margin_stock_daily_hist ORDER BY trade_date"
    )]
    row_cache = {}
    stats = defaultdict(int)
    factors = {f: defaultdict(dict) for f in MARGIN_FACTORS}
    seg = {}  # reb -> "pre2020"/"2020plus"
    period_n = {}

    def rows_on(d):
        if d not in row_cache:
            cur = mcon.execute(
                "SELECT code, rzye, rzmre, rqyl, rqye, rzrqye FROM sys_margin_stock_daily_hist "
                "WHERE trade_date=?", (d,)
            )
            row_cache[d] = {r[0]: (r[1], r[2], r[3], r[4], r[5]) for r in cur}
        return row_cache[d]

    mv_cache = {}

    def mv_on(d):
        if d not in mv_cache:
            cur = con_main.execute(
                "SELECT code, circulating_mv FROM daily_market_cap WHERE trade_date=?", (d,)
            )
            mv_cache[d] = {r[0]: r[1] for r in cur}
        return mv_cache[d]

    for reb in rbs:
        if reb < mdates[0] or reb > mdates[-1]:
            stats["period_excluded_outside_margin_range"] += 1
            continue
        i = bisect.bisect_right(mdates, reb) - 1
        if i < 0 or mdates[i] != reb:
            stats["period_excluded_reb_not_margin_date"] += 1
            continue
        if i < 2:
            stats["period_excluded_no_two_prev_dates"] += 1
            continue
        prev1, prev2 = mdates[i - 1], mdates[i - 2]
        r0, r1, r2 = rows_on(reb), rows_on(prev1), rows_on(prev2)
        mv = mv_on(reb)
        codes = roster[reb]
        period_n[reb] = len(codes)
        stats["periods_evaluated"] += 1
        seg[reb] = "2020plus" if reb >= "2020-01-01" else "pre2020"

        for code in codes:
            a = r0.get(code)
            if a is None:
                stats["stock_missing_row_at_reb"] += 1
                continue
            b = r1.get(code)
            if b is None:
                stats["stock_missing_prev1"] += 1
                continue
            rzye, rzmre, rqyl, rqye, rzrqye = a
            rzye_prev = b[0]
            if rzye is not None and rzye_prev is not None and float(rzye_prev) != 0:
                factors["M-1_rzr_bal_chg"][reb][code] = float(rzye) / float(rzye_prev) - 1.0
                if rzmre is not None:
                    factors["M-2_rzr_buy"][reb][code] = float(rzmre) / float(rzye_prev)
                else:
                    stats["m2_rzmre_null"] += 1
            else:
                stats["m1_m2_rzye_prev_zero_or_null"] += 1

            if rqyl is not None and b[2] is not None:
                factors["M-3_rq_short"][reb][code] = float(rqyl) - float(b[2])
            else:
                stats["m3_rqyl_null"] += 1

            c = r2.get(code)
            if c is not None and rzye is not None and rzye_prev is not None and c[0] is not None:
                factors["M-4_rzr_accel"][reb][code] = (
                    float(rzye) - 2.0 * float(rzye_prev) + float(c[0])
                )
            else:
                stats["m4_missing_prev2_row"] += 1

            cap = mv.get(code)
            if cap is not None and rzrqye is not None and float(cap) > 0:
                factors["M-5_rzrq_ratio"][reb][code] = float(rzrqye) / float(cap)
            else:
                stats["m5_join_fail_or_zero_mv"] += 1

    stats["margin_dates"] = len(mdates)
    stats["margin_start"] = mdates[0]
    stats["margin_end"] = mdates[-1]
    stats["periods_total"] = len(rbs)
    return factors, seg, period_n, dict(stats)


# --------------------------------------------------------------------------- #
# 4) HFQ 面板：forward return + 既有三因子（G7）
# --------------------------------------------------------------------------- #
def build_hfq_panel(all_codes, roster, rbs):
    pidx = {reb: i for i, reb in enumerate(rbs)}
    cidx = {c: j for j, c in enumerate(all_codes)}
    P, C = len(rbs), len(all_codes)
    ex171 = np.full((P, C), np.nan)
    ex144 = np.full((P, C), np.nan)
    std040 = np.full((P, C), np.nan)
    corr040 = np.full((P, C), np.nan)
    fwd = np.full((P, C), np.nan)
    anom = np.zeros((P, C), dtype=bool)  # 5 日前瞻窗口内 adj_factor 跳变>10% 的 (期,票)
    stats = defaultdict(int)
    bad = []
    t0 = time.time()
    for j, code in enumerate(all_codes):
        if j % 500 == 0 and j:
            print(f"  [hfq] {j}/{C} codes, {time.time()-t0:.0f}s", flush=True)
        try:
            hfq = pipeline.load_hfq(code, MAIN_DB)
        except Exception as exc:  # noqa: BLE001
            stats["code_load_failed"] += 1
            bad.append({"code": code, "reason": f"{type(exc).__name__}: {exc}"})
            continue
        if len(hfq) < 2:
            stats["code_too_short"] += 1
            continue
        hfq = hfq.sort_values("trade_date").reset_index(drop=True)
        dates = hfq["trade_date"].astype(str).to_numpy()
        close = hfq["close"].astype(float).to_numpy()
        vol = hfq["volume"].astype(float).to_numpy()
        s171 = _gtja.FACTOR_FUNCS["gtja191_171"](hfq).to_numpy(dtype=float)
        s144 = _gtja.FACTOR_FUNCS["gtja191_144"](hfq).to_numpy(dtype=float)
        high = hfq["high"].astype(float)
        std10 = high.rolling(10, min_periods=1).std().to_numpy(dtype=float)
        co10 = high.rolling(10, min_periods=1).corr(hfq["volume"].astype(float)).to_numpy(dtype=float)
        adj = hfq["adj_factor"].astype(float).to_numpy() if "adj_factor" in hfq.columns else None

        for reb in rbs:
            if code not in roster[reb]:
                continue
            i = pidx[reb]
            k = int(np.searchsorted(dates, reb, side="right")) - 1
            if k < 0 or dates[k] != reb:
                stats["no_bar_at_reb"] += 1
                continue
            if not np.isfinite(close[k]) or close[k] == 0:
                stats["zero_close_at_reb"] += 1
                continue
            ex171[i, j] = s171[k]
            ex144[i, j] = s144[k]
            std040[i, j] = std10[k]
            corr040[i, j] = co10[k]
            if vol[k] > 0 and k + HORIZON < len(dates) and np.isfinite(close[k + HORIZON]):
                fwd[i, j] = close[k + HORIZON] / close[k] - 1.0
                if adj is not None and np.isfinite(adj[k]) and adj[k] > 0 and np.isfinite(adj[k + HORIZON]):
                    if abs(adj[k + HORIZON] / adj[k] - 1.0) > 0.10:
                        anom[i, j] = True
                        stats["adj_jump_fwd_window"] += 1
            elif vol[k] <= 0:
                stats["base_volume_zero"] += 1
            else:
                stats["fwd_window_insufficient"] += 1

    # alpha101_040 = -1 * rank(stddev(high,10)) * correlation(high, volume, 10)
    # rank 走截面（当期 roster 内全部有效值，pct=True），与生产 xs.has_rank 语义一致。
    v040 = np.full((P, C), np.nan)
    for i in range(P):
        row = std040[i, :]
        s = pd.Series(row)
        if s.notna().sum() >= 2 and s.nunique(dropna=True) >= 2:
            r = s.rank(pct=True).to_numpy(dtype=float)
            v040[i, :] = -1.0 * r * corr040[i, :]
    stats["codes_total"] = C
    stats["codes_loaded"] = C - stats["code_load_failed"] - stats["code_too_short"]
    stats["elapsed_s"] = round(time.time() - t0, 1)
    return {
        "pidx": pidx, "cidx": cidx,
        "ex171": ex171, "ex144": ex144, "v040": v040, "fwd": fwd, "anom": anom,
        "bad": bad, "stats": dict(stats),
    }


# --------------------------------------------------------------------------- #
# 5) 组内诊断（PEAD 分组 / 两融分段）
# --------------------------------------------------------------------------- #
def group_stats(period_meta, flags, group_keys):
    """按分组键逐期算 rank IC（仅诊断，不参与 gate）。"""
    out = {}
    for gname, pred in group_keys.items():
        ics, rics, ns, filled = [], [], [], 0
        for reb, s, r in period_meta:
            keep = [c for c in s.index if pred(flags.get(reb, {}).get(c, {}))]
            if len(keep) < MIN_N:
                continue
            sub_f = s.loc[keep]
            sub_r = r.loc[keep]
            res, n = validation.cross_sectional_ic_one_period(sub_f, sub_r, min_n=MIN_N)
            filled += 1
            if res:
                ics.append(res["ic"]); rics.append(res["rankic"]); ns.append(n)
        out[gname] = {
            "valid_periods": len(ics),
            "filled_periods": filled,
            "ic_mean": float(np.mean(ics)) if ics else None,
            "rankic_mean": float(np.mean(rics)) if rics else None,
            "n_median": float(np.median(ns)) if ns else None,
        }
    return out


def evaluate_factor(name, definition, cand, scope="roster", exclude_anom=False):
    """cand: {reb: {code: value}}；scope=roster|included；exclude_anom=剔除复权跳变窗口。"""
    allowed = roster_global if scope == "roster" else roster_incl_global
    periods, period_meta, per_period_n = [], [], []
    anom_hits = 0
    for reb in rbs_global:
        vals = cand.get(reb)
        if not vals:
            continue
        allow = allowed.get(reb)
        if not allow:
            continue
        candidates = [c for c, v in vals.items() if finite(v) and c in allow and fwd_ok(reb, c)]
        anom_hits += sum(1 for c in candidates if anom_at(reb, c))
        codes = sorted(c for c in candidates if not (exclude_anom and anom_at(reb, c)))
        if not codes:
            continue
        s = pd.Series([float(vals[c]) for c in codes], index=codes, dtype=float)
        r = pd.Series([fwd_value(reb, c) for c in codes], index=codes, dtype=float)
        periods.append((s, r))
        period_meta.append((reb, s, r))
        per_period_n.append(len(codes))
    if not periods:
        return {"factor": name, "definition": definition, "status": "no_valid_period",
                "periods": 0, "per_period_n": []}, [], []
    existing = build_existing(period_meta)
    res = validation.validate_factor_cross_sectional(name, periods, existing_factors=existing)
    res["definition"] = definition
    res["periods"] = len(periods)
    res["per_period_n"] = per_period_n
    res["sample_median_n"] = float(np.median(per_period_n))
    res["thin_periods"] = [
        {"rebalance_date": pm[0], "n": n}
        for pm, n in zip(period_meta, per_period_n) if n < MIN_N
    ]
    res["adj_jump_window_hits"] = anom_hits
    res["scope"] = scope
    # t 检验 p 值 + Bonferroni(9) 辅助（R3 路径 b 的多重检验登记；不改 gate 阈值）
    tval = res.get("t_value")
    vp = res.get("valid_periods") or 0
    if finite(tval) and vp > 1:
        from scipy import stats as _st
        p = float(2.0 * _st.t.sf(abs(float(tval)), df=vp - 1))
        res["t_pvalue"] = p
        res["bonferroni9_alpha"] = 0.05 / 9.0
        res["bonferroni9_pass"] = bool(p < 0.05 / 9.0)
    else:
        res["t_pvalue"] = None
        res["bonferroni9_alpha"] = 0.05 / 9.0
        res["bonferroni9_pass"] = None
    return res, periods, period_meta


def recommend(res):
    g = res.get("gates") or {}
    core = [g.get("G1_IC_RankIC"), g.get("G2_ICIR"), g.get("G3_t"), g.get("G7_corr_neutral")]
    if all(x is True for x in core):
        return "送验（核心门 G1/G2/G3/G7 全过；未经新样本外验证）"
    if sum(x is True for x in core) >= 2 and res.get("ic") is not None and (res.get("ic") or 0) > 0:
        return "改造（核心门部分未过；未经新样本外验证）"
    return "淘汰（核心门多数未过；未经新样本外验证）"


# --------------------------------------------------------------------------- #
# 主流程（全局容器供 evaluate_factor 使用，脚本单进程顺序执行）
# --------------------------------------------------------------------------- #
rbs_global = []
_fwd = None
_pidx = None
_cidx = None


def fwd_ok(reb, code):
    i = _pidx[reb]
    j = _cidx.get(code)
    return j is not None and math.isfinite(_fwd[i, j])


def fwd_value(reb, code):
    return float(_fwd[_pidx[reb], _cidx[code]])


def anom_at(reb, code):
    j = _cidx.get(code)
    return j is not None and bool(_anom[_pidx[reb], j])


def build_existing(period_meta):
    out = {n: [] for n in EXISTING_FACTORS}
    for reb, s, _r in period_meta:
        i = _pidx[reb]
        for code in s.index:
            j = _cidx.get(code)
            out["gtja191_171"].append(float("nan") if j is None else _ex171[i, j])
            out["alpha101_040"].append(float("nan") if j is None else _v040[i, j])
            out["gtja191_144"].append(float("nan") if j is None else _ex144[i, j])
    return {k: np.asarray(v, dtype=float) for k, v in out.items()}


def main():
    global rbs_global, _fwd, _pidx, _cidx, _ex171, _ex144, _v040, _anom, roster_global, roster_incl_global
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev057"))
    ap.add_argument("--skip-existing", action="store_true", help="跳过既有三因子/HFQ 面板（调试用）")
    ap.add_argument("--limit-codes", type=int, default=0, help="仅调试：限制 HFQ 面板代码数")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t_start = time.time()
    print(f"[SL-DEV-057] 主库={MAIN_DB} 两融库={MARGIN_DB}", flush=True)

    con = connect_main()
    roster, rbs = load_universe(con)
    roster_incl = load_universe_included(con)
    rbs_global = rbs
    print(f"[universe] {len(rbs)} 期 / 名册行 {sum(len(v) for v in roster.values())}", flush=True)

    events = load_pead_events(con)
    pead_factors, pead_groups, pead_stats = build_pead_cross_sections(events, roster, rbs)
    print(f"[pead] events={len(events)} stats={pead_stats}", flush=True)

    margin_factors, margin_seg, margin_period_n, margin_stats = build_margin_cross_sections(con, roster, rbs)
    print(f"[margin] stats={margin_stats}", flush=True)

    # PEAD / 两融 原始样本量（未套 fwd 过滤，供交付件对齐 AR-038 口径）
    def raw_counts(cand):
        out = {}
        for reb, vals in cand.items():
            out[reb] = len(vals)
        return out

    pead_n = raw_counts(pead_factors["P-1_pead_sue"])
    margin_n = raw_counts(margin_factors["M-1_rzr_bal_chg"])
    pead_n_all = defaultdict(int)
    for f in pead_factors.values():
        for reb, vals in f.items():
            pead_n_all[reb] = max(pead_n_all[reb], len(vals))
    margin_n_all = defaultdict(int)
    for f in margin_factors.values():
        for reb, vals in f.items():
            margin_n_all[reb] = max(margin_n_all[reb], len(vals))

    per_period = {
        "pead": {reb: pead_n_all[reb] for reb in rbs if pead_n_all.get(reb)},
        "margin": dict(sorted(margin_n_all.items())),
    }

    # 既有三因子 + fwd
    all_codes = sorted(set().union(*roster.values()))
    if args.limit_codes:
        all_codes = all_codes[: args.limit_codes]
    print(f"[hfq] codes={len(all_codes)} ...", flush=True)
    hp = build_hfq_panel(all_codes, roster, rbs)
    _pidx, _cidx = hp["pidx"], hp["cidx"]
    _ex171, _ex144, _v040, _fwd, _anom = hp["ex171"], hp["ex144"], hp["v040"], hp["fwd"], hp["anom"]
    roster_global, roster_incl_global = roster, roster_incl
    print(f"[hfq] stats={hp['stats']} bad={len(hp['bad'])}", flush=True)

    results = {}
    diagnostics = {}
    def compact(r):
        return {
            "ic": r.get("ic"), "rankic": r.get("rankic"), "icir": r.get("icir"),
            "t_value": r.get("t_value"), "valid_periods": r.get("valid_periods"),
            "periods": r.get("periods"), "gates": r.get("gates"),
            "sample_median_n": r.get("sample_median_n"),
            "recommendation": r.get("recommendation"),
        }

    for fname, defn in PEAD_FACTORS.items():
        res, periods, pmeta = evaluate_factor(fname, defn, pead_factors[fname])
        res["family"] = "PEAD"
        res["recommendation"] = recommend(res)
        inc, _pi, _pm = evaluate_factor(fname, defn, pead_factors[fname], scope="included")
        exa, _pe, _px = evaluate_factor(fname, defn, pead_factors[fname], exclude_anom=True)
        inc["recommendation"] = recommend(inc); exa["recommendation"] = recommend(exa)
        res["sensitivity_included"] = compact(inc)
        res["sensitivity_ex_adj_jump"] = compact(exa)
        results[fname] = res
        key_groups = {
            "stage=1(预告)": lambda fl: fl.get("stage") == 1,
            "stage=2(快报)": lambda fl: fl.get("stage") == 2,
            "timely(<=180d)": lambda fl: fl.get("late") == 0,
            "late(>180d)": lambda fl: fl.get("late") == 1,
        }
        diagnostics[fname] = group_stats(pmeta, pead_groups, key_groups)
        print(f"[gate] {fname}: {res.get('gates')} ic={res.get('ic')} ", flush=True)

    for fname, defn in MARGIN_FACTORS.items():
        res, periods, pmeta = evaluate_factor(fname, defn, margin_factors[fname])
        res["family"] = "MARGIN"
        res["recommendation"] = recommend(res)
        inc, _pi, _pm = evaluate_factor(fname, defn, margin_factors[fname], scope="included")
        exa, _pe, _px = evaluate_factor(fname, defn, margin_factors[fname], exclude_anom=True)
        inc["recommendation"] = recommend(inc); exa["recommendation"] = recommend(exa)
        res["sensitivity_included"] = compact(inc)
        res["sensitivity_ex_adj_jump"] = compact(exa)
        results[fname] = res
        # 2020 前后分段（仅诊断：对分段子集重跑 gate 计算）
        seg_res = {}
        for seg_name in ("pre2020", "2020plus"):
            sub = [(reb, s, r) for (reb, s, r) in pmeta if margin_seg.get(reb) == seg_name]
            if len(sub) >= 2:
                try:
                    ex = build_existing(sub)
                    sr = validation.validate_factor_cross_sectional(f"{fname}::{seg_name}", [(s, r) for _, s, r in sub], existing_factors=ex)
                    seg_res[seg_name] = {
                        "periods": len(sub),
                        "ic": sr.get("ic"), "rankic": sr.get("rankic"), "icir": sr.get("icir"),
                        "t_value": sr.get("t_value"), "gates": sr.get("gates"),
                    }
                except Exception as exc:  # noqa: BLE001
                    seg_res[seg_name] = {"error": f"{type(exc).__name__}: {exc}"}
            else:
                seg_res[seg_name] = {"periods": len(sub), "note": "insufficient periods"}
        diagnostics[fname] = seg_res
        print(f"[gate] {fname}: {res.get('gates')} ic={res.get('ic')} ", flush=True)

    # 薄截面期统计（按各因子实际截面）
    thin = {}
    for fname, res in results.items():
        thin[fname] = {
            "thin_periods_count": len(res.get("thin_periods") or []),
            "thin_periods": (res.get("thin_periods") or [])[:20],
            "min_period_n": res.get("min_period_n"),
            "sample_median_n": res.get("sample_median_n"),
        }

    # included=1 敏感性（只报样本量，不重跑 gate）
    sens = {}
    for fam, cand in (("pead", pead_factors["P-1_pead_sue"]), ("margin", margin_factors["M-1_rzr_bal_chg"])):
        med_all, med_inc = [], []
        for reb, vals in cand.items():
            med_all.append(len(vals))
            med_inc.append(len(set(vals) & roster_incl.get(reb, set())))
        sens[fam] = {
            "scope_roster_median_n": series_median(med_all),
            "scope_included_median_n": series_median(med_inc),
        }

    payload = {
        "meta": {
            "task": "SL-DEV-057",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "baseline_commit_dispatch": "2776240",
            "head_commit_at_run": os.popen(f"cd {_ROOT} && git rev-parse --short HEAD").read().strip(),
            "main_db": "data/fusiontrader.db",
            "margin_db": "data/store_sys_margin.db",
            "uris": "main: mode=ro&query_only=ON; margin: mode=ro&immutable=1&query_only=ON",
            "universe_rule": UNIVERSE_RULE,
            "universe_scope": "universe_snapshot_pit 全名册（含 included=0 行；与 SL-AR-038/QA-134 同日对齐口径一致）；included=1 仅敏感性",
            "horizon": HORIZON,
            "min_cross_section_n": MIN_N,
            "gate_version": GATE_VERSION,
            "r3_path": "(b) IS + 多重检验标注；未跑 --official、未消耗 R3、未经新样本外验证",
            "elapsed_s": round(time.time() - t_start, 1),
        },
        "universe": {
            "periods": len(rbs),
            "roster_rows": int(sum(len(v) for v in roster.values())),
            "period_first": rbs[0], "period_last": rbs[-1],
        },
        "pead_selection": pead_stats,
        "margin_selection": margin_stats,
        "hfq_panel": {k: v for k, v in hp["stats"].items() if k != "elapsed_s"},
        "hfq_bad_codes": hp["bad"][:50],
        "sample_sizes": {
            "pead_per_period_n": {k: per_period["pead"][k] for k in sorted(per_period["pead"])},
            "margin_per_period_n": per_period["margin"],
            "pead_median_n": series_median(list(per_period["pead"].values())),
            "margin_median_n": series_median(list(per_period["margin"].values())),
            "margin_2020plus_median_n": series_median([v for k, v in per_period["margin"].items() if k >= "2020-01-01"]),
            "included_sensitivity": sens,
        },
        "factors": results,
        "group_diagnostics": diagnostics,
        "thin_cross_sections": thin,
    }
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    jpath = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(clean_json(payload), fh, ensure_ascii=False, indent=2)

    # CSV 矩阵
    cpath = os.path.join(args.out_dir, f"is_matrix_{ts}.csv")
    with open(cpath, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["factor", "family", "periods", "valid_periods", "ic_mean", "rankic_mean",
                    "icir", "t_value", "t_pvalue", "bonferroni9_pass", "G1", "G2", "G3",
                    "G4_valid_periods", "G5_turnover", "net", "G6_decay", "G7_corr",
                    "corr_max_abs", "min_period_n", "sample_median_n", "recommendation"])
        for fname, r in results.items():
            g = r.get("gates") or {}
            corrs = r.get("corr_pairs") or []
            cmax = max([abs(x["corr"]) for x in corrs if x.get("corr") is not None], default=None)
            w.writerow([fname, r.get("family"), r.get("periods"), r.get("valid_periods"),
                        r.get("ic"), r.get("rankic"), r.get("icir"), r.get("t_value"),
                        r.get("t_pvalue"), r.get("bonferroni9_pass"),
                        g.get("G1_IC_RankIC"), g.get("G2_ICIR"), g.get("G3_t"),
                        g.get("G6_valid_periods"), g.get("G5_turnover"), r.get("net"),
                        g.get("G6_IC_decay"), g.get("G7_corr_neutral"), cmax,
                        r.get("min_period_n"), r.get("sample_median_n"), r.get("recommendation")])

    # 控制台摘要
    print("\n================ SL-DEV-057 IS 六门诊断摘要 ================")
    print(f"{'factor':22s} {'valid':>5s} {'IC':>8s} {'RankIC':>8s} {'ICIR':>7s} {'t':>7s} {'G1':>4s} {'G2':>4s} {'G3':>4s} {'G5':>4s} {'G6':>4s} {'G7':>4s} {'建议'}")
    for fname, r in results.items():
        g = r.get("gates") or {}
        def fmt(x):
            return "—" if x is None else ("✔" if x is True else ("·" if x == "pending" else "✘"))
        print(f"{fname:22s} {str(r.get('valid_periods')):>5s} "
              f"{(r.get('ic') if r.get('ic') is not None else float('nan')):>8.4f} "
              f"{(r.get('rankic') if r.get('rankic') is not None else float('nan')):>8.4f} "
              f"{(r.get('icir') if r.get('icir') is not None else float('nan')):>7.3f} "
              f"{(r.get('t_value') if r.get('t_value') is not None else float('nan')):>7.3f} "
              f"{fmt(g.get('G1_IC_RankIC')):>4s} {fmt(g.get('G2_ICIR')):>4s} {fmt(g.get('G3_t')):>4s} "
              f"{fmt(g.get('G5_turnover')):>4s} {fmt(g.get('G6_IC_decay')):>4s} {fmt(g.get('G7_corr_neutral')):>4s} "
              f"{r.get('recommendation','')}")
    print(f"\nPEAD 每期票数中位={payload['sample_sizes']['pead_median_n']}；两融中位={payload['sample_sizes']['margin_median_n']}；两融2020+中位={payload['sample_sizes']['margin_2020plus_median_n']}")
    print(f"JSON: {jpath}\nCSV : {cpath}\n耗时: {payload['meta']['elapsed_s']}s")
    con.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
