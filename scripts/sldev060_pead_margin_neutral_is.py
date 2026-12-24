#!/usr/bin/env python
"""SL-DEV-060 · PEAD 预告子组（stage=1）与两融 2020+ 中性化候选因子构造与 IS 六门诊断

派单：虚拟团队/流转/派单-SL-DEV-060-PEAD预告子组与两融2020+中性化候选因子构造与IS六门诊断-开发.md（#5048 / AR-133 / 交付回合 DEV-107）

预注册 6 因子（试验计数 17–22，Bonferroni m=6，α=0.008333，方向锁死，改即作废本轮）：
  N-1 pead_s1_yoy_neu      PEAD stage=1   窗口内最新 stage=1 预告的 change_pct（最新行空则取最新非空）→ 中性化       方向 正
  N-2 pead_s1_type_neu     PEAD stage=1   最新预告 forecast_type 类型分（预增/扭亏=+2, 略增/续盈/减亏=+1, 不确定/其它/空=0, 略减/增亏=-1, 预减/首亏/续亏=-2）→ 中性化 方向 正
  N-3 pead_s1_recency_neu  PEAD stage=1   −(rb − 最新预告 announce_date).days（越近越大）→ 中性化                    方向 正
  N-4 mg_buy_int_neu       两融 2020+     最近 5 个两融交易日 rzmre/rzye 均值（rzye>0；有效日<3→空）→ 中性化           方向 正
  N-5 mg_short_press_neu   两融 2020+     −(最近 20 个两融交易日 rqye/rzye 均值)（rzye>0；有效日<10→空）→ 中性化       方向 正（口径：负向取反）
  N-6 mg_bal_mom_neu       两融 2020+     rzye(rb)/rzye(rb 前第 5 个两融交易日) − 1（两端非空）→ 中性化               方向 正

统一中性化流程（派单 §二 写死）：
  winsorize 1%/99% → sw_l1 行业组<3 整组剔除（NULL→UNKNOWN）→ f ~ 行业哑变量 + log(circulating_mv) OLS 残差
  → 残差 z-score → 处理后截面 n<30 期无效（与 validation.MIN_N=30 一致）。

边界（派单 §三/§四 写死，本脚本不越界）：
- 只读 URI（主库 mode=ro&query_only=ON；两融库 mode=ro&immutable=1&query_only=ON）；零写库、零快照、零回补；
  不写 factor_validation_results；产物只落 --out-dir（默认 data/sldev060/，不进 git）。
- universe 一律 universe_snapshot_pit（rule_version='research_universe_v1_pit'，204 期）；
  行业/市值用当前快照（stock_industry 非 PIT，属分类前视，交付件须如实登记为口径局限）。
- PEAD 窗口：announce_date ∈ [rb-29d, rb]（rb=rebalance_date，含 rb 当日）；同码取 announce_date 最新，并列取 report_period 较大。
- 两融评估窗口：2020-01-01~2026-08-31；以外 reb 期不入 margin 因子评估。
- 禁 --official、不碰 OOS、R3 未消耗；R3 路径 (b)：仅 IS 六门诊断，未经新样本外验证。
- 前瞻收益 / 六门判据全部复用 scripts/sldev057_pead_margin_is.py（importlib 载入，**不修改**该文件）；
  build_hfq_panel（HFQ 5 个可交易日 forward + G7 + adj 跳变标记）、evaluate_factor（G1–G7 原值）。
- 禁改 sldev057 与 sldev059；禁窗口搜索/多阈值择优；方向锁死（IC 符号相反即淘汰，禁止事后翻转）。

用法：
    .venv/bin/python scripts/sldev060_pead_margin_neutral_is.py --out-dir data/sldev060
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as _dt
import importlib.util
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
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _ROOT)

# ---- 复用 sldev057（只 import，不改该文件；MD5 应保持 476cd4f0…） ----
_spec = importlib.util.spec_from_file_location(
    "sldev057", os.path.join(_SCRIPTS, "sldev057_pead_margin_is.py"))
s57 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s57)

MAIN_DB = s57.MAIN_DB
MARGIN_DB = os.path.join(_ROOT, "data", "store_sys_margin.db")
HORIZON = s57.HORIZON
MIN_N = s57.MIN_N
UNIVERSE_RULE = s57.UNIVERSE_RULE
BONF_M = 6
BONF_ALPHA = 0.05 / BONF_M
BONF_M_CUM = 22                      # 累计试验保守口径（仅报告，不改门）
BONF_ALPHA_CUM = 0.05 / BONF_M_CUM
WIN_DAYS = 30
EVAL_MARGIN_START = "2020-01-01"
EVAL_MARGIN_END = "2026-08-31"
BASELINE_COMMIT_DISPATCH = "ecd34c0"

# ---- 预注册清单（派单 §二 写死，改即作废本轮） ----
PREREG = {
    "task": "SL-DEV-060",
    "index": "#5048",
    "ledger_dispatch": "AR-133",
    "ledger_delivery_round": "DEV-107",
    "trial_no": "事件族线第 17~22 次试验（057 批次 9 + 058 T1 1 + 059 B 族 6 + 本单 6 = 累计 22）",
    "window": "PEAD: announce_date ∈ [rb-29d, rb]（30 自然日 as-of）；两融：2020-01-01~2026-08-31 两融交易日回溯",
    "bonferroni": {"m": BONF_M, "alpha": BONF_ALPHA},
    "bonferroni_cumulative_report_only": {"m": BONF_M_CUM, "alpha": BONF_ALPHA_CUM},
    "r3_path": "(b) IS 六门诊断；未跑 --official、未消耗 R3、未经新样本外验证",
    "invariants": (
        "PIT 全名册 / 5 个可交易日 HFQ forward / G1–G7 原值 / winsorize 1/99 → 行业组<3 剔除 → 残差回归 → z-score / "
        "n<30 期无效 / G6 有效期数<186 标 pending / 方向锁死"
    ),
    "forbidden": (
        "禁窗口搜索；禁多阈值择优；禁改方向；禁 stock_lianban / stock_dzjy_factor / 龙虎榜席位；禁第三套复权口径；"
        "禁改 sldev057 / sldev059；禁 --official / OOS"
    ),
    "factors": [
        {
            "name": "pead_s1_yoy_neu",
            "family": "PEAD stage=1",
            "carrier": "stock_pead_factor",
            "window_field": "announce_date",
            "definition": "窗口内最新 stage=1 预告 change_pct（最新行空则取最新非空）→ 行业+市值中性化",
            "direction": "+",
        },
        {
            "name": "pead_s1_type_neu",
            "family": "PEAD stage=1",
            "carrier": "stock_pead_factor",
            "window_field": "announce_date",
            "definition": "最新预告 forecast_type 类型分（预增/扭亏=+2, 略增/续盈/减亏=+1, 不确定/其它/空=0, 略减/增亏=-1, 预减/首亏/续亏=-2）→ 中性化",
            "direction": "+",
        },
        {
            "name": "pead_s1_recency_neu",
            "family": "PEAD stage=1",
            "carrier": "stock_pead_factor",
            "window_field": "announce_date",
            "definition": "−(rb − 最新预告 announce_date).days（越近越大）→ 中性化",
            "direction": "+",
        },
        {
            "name": "mg_buy_int_neu",
            "family": "两融 2020+",
            "carrier": "sys_margin_stock_daily_hist",
            "window_field": "trade_date",
            "definition": "最近 5 个两融交易日 rzmre/rzye 均值（rzye>0；有效日<3→空）→ 中性化",
            "direction": "+",
        },
        {
            "name": "mg_short_press_neu",
            "family": "两融 2020+",
            "carrier": "sys_margin_stock_daily_hist",
            "window_field": "trade_date",
            "definition": "−(最近 20 个两融交易日 rqye/rzye 均值)（rzye>0；有效日<10→空）→ 中性化",
            "direction": "+",
        },
        {
            "name": "mg_bal_mom_neu",
            "family": "两融 2020+",
            "carrier": "sys_margin_stock_daily_hist",
            "window_field": "trade_date",
            "definition": "rzye(rb)/rzye(rb 前第 5 个两融交易日) − 1（两端非空）→ 中性化",
            "direction": "+",
        },
    ],
}

FACTOR_NAMES = [f["name"] for f in PREREG["factors"]]


# --------------------------------------------------------------------------- #
# DB 连接（只读）
# --------------------------------------------------------------------------- #
def connect_main():
    return s57.connect_main()  # file:...?mode=ro&query_only=ON


def connect_margin():
    con = sqlite3.connect(
        f"file:{MARGIN_DB}?mode=ro&immutable=1&query_only=ON", uri=True
    )
    con.execute("PRAGMA query_only=ON")
    return con


def db_stat(path):
    st = os.stat(path)
    return {"path": os.path.relpath(path, _ROOT), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


# --------------------------------------------------------------------------- #
# 基础数据加载
# --------------------------------------------------------------------------- #
def load_universe(con):
    roster = defaultdict(set)
    for reb, code in con.execute(
        "SELECT rebalance_date, code FROM universe_snapshot_pit WHERE rule_version=?",
        (UNIVERSE_RULE,),
    ):
        roster[reb].add(code)
    rbs = sorted(roster)
    return roster, rbs


def load_industry(con):
    """当前快照（非 PIT）：code → sw_l1，NULL→UNKNOWN。仅作中性化协变。"""
    latest = con.execute("SELECT MAX(snapshot_date) FROM stock_industry").fetchone()[0]
    m = {}
    for code, sw in con.execute(
        "SELECT code, sw_l1 FROM stock_industry WHERE snapshot_date=?", (latest,)
    ):
        m[code] = sw if sw is not None else "UNKNOWN"
    return m, latest


def forecast_type_score(ft):
    """派单 §二 写死映射。"""
    if ft is None:
        return 0
    ft = str(ft).strip()
    if ft in ("预增", "扭亏"):
        return 2
    if ft in ("略增", "续盈", "减亏"):
        return 1
    if ft in ("不确定", "其它", ""):
        return 0
    if ft in ("略减", "增亏"):
        return -1
    if ft in ("预减", "首亏", "续亏"):
        return -2
    return 0


def build_pead_raw(con, rbs):
    """返回 {factor: {reb: {code: raw_value}}}，raw 未中性化。"""
    out = {n: defaultdict(dict) for n in ("pead_s1_yoy_neu", "pead_s1_type_neu", "pead_s1_recency_neu")}
    stats = defaultdict(int)
    for reb in rbs:
        start = (_dt.date.fromisoformat(reb) - _dt.timedelta(days=WIN_DAYS - 1)).isoformat()
        rows = con.execute(
            "SELECT code, announce_date, report_period, change_pct, forecast_type "
            "FROM stock_pead_factor WHERE stage=1 AND announce_date BETWEEN ? AND ?",
            (start, reb),
        ).fetchall()
        by_code = defaultdict(list)
        for code, ad, rp, chg, ft in rows:
            by_code[code].append((ad, rp, chg, ft))
        rb_date = _dt.date.fromisoformat(reb)
        for code, entries in by_code.items():
            entries.sort(key=lambda x: (x[0], x[1] or ""))
            latest_ad, latest_rp, latest_chg, latest_ft = entries[-1]
            yoy = latest_chg
            if yoy is None:
                for e in reversed(entries):
                    if e[2] is not None:
                        yoy = e[2]
                        break
            if yoy is not None:
                out["pead_s1_yoy_neu"][reb][code] = float(yoy)
                stats["yoy"] += 1
            out["pead_s1_type_neu"][reb][code] = float(forecast_type_score(latest_ft))
            stats["type"] += 1
            out["pead_s1_recency_neu"][reb][code] = float(
                -(rb_date - _dt.date.fromisoformat(latest_ad)).days
            )
            stats["recency"] += 1
    print(f"[pead raw] {dict(stats)}", flush=True)
    return {n: dict(v) for n, v in out.items()}


def load_margin_dates(con):
    """评估窗口内的两融交易日序列，升序。"""
    return [r[0] for r in con.execute(
        "SELECT DISTINCT trade_date FROM sys_margin_stock_daily_hist "
        "WHERE trade_date BETWEEN ? AND ? ORDER BY trade_date",
        (EVAL_MARGIN_START, EVAL_MARGIN_END),
    ).fetchall()]


def build_margin_raw(con, rbs, margin_dates):
    """返回 {factor: {reb: {code: raw_value}}}，仅评估窗口内 reb。

    hist 表主键 (trade_date, code)，trade_date 为前导列 → `trade_date IN (...)` 走索引，
    逐 reb 查询不构成全表扫。
    """
    out = {n: defaultdict(dict) for n in ("mg_buy_int_neu", "mg_short_press_neu", "mg_bal_mom_neu")}
    stats = defaultdict(int)
    for reb in rbs:
        if reb < EVAL_MARGIN_START or reb > EVAL_MARGIN_END:
            continue
        i = bisect.bisect_right(margin_dates, reb) - 1
        if i < 0:
            continue
        buy_dates = margin_dates[max(0, i - 4): i + 1]
        short_dates = margin_dates[max(0, i - 19): i + 1]
        denom_date = margin_dates[i - 5] if i - 5 >= 0 else None
        needed = sorted(set(buy_dates) | set(short_dates) | ({denom_date} if denom_date else set()))
        placeholders = ",".join("?" for _ in needed)
        rows = con.execute(
            f"SELECT code, trade_date, rzye, rzmre, rqye FROM sys_margin_stock_daily_hist "
            f"WHERE trade_date IN ({placeholders})", needed,
        ).fetchall()
        mdata = defaultdict(dict)
        for code, d, rzye, rzmre, rqye in rows:
            mdata[code][d] = (rzye, rzmre, rqye)
        for code, data in mdata.items():
            buy_ratios = []
            for d in buy_dates:
                if d in data:
                    rzye, rzmre, _rqye = data[d]
                    if rzye is not None and rzye > 0 and rzmre is not None:
                        buy_ratios.append(rzmre / rzye)
            if len(buy_ratios) >= 3:
                out["mg_buy_int_neu"][reb][code] = sum(buy_ratios) / len(buy_ratios)
                stats["buy_int"] += 1
            short_ratios = []
            for d in short_dates:
                if d in data:
                    rzye, _rzmre, rqye = data[d]
                    if rzye is not None and rzye > 0 and rqye is not None:
                        short_ratios.append(rqye / rzye)
            if len(short_ratios) >= 10:
                out["mg_short_press_neu"][reb][code] = -sum(short_ratios) / len(short_ratios)
                stats["short_press"] += 1
            rzye_rb = data.get(margin_dates[i], (None,))[0] if margin_dates[i] in data else None
            rzye_d = data.get(denom_date, (None,))[0] if denom_date and denom_date in data else None
            if rzye_rb is not None and rzye_d is not None and rzye_d != 0:
                out["mg_bal_mom_neu"][reb][code] = rzye_rb / rzye_d - 1.0
                stats["bal_mom"] += 1
    print(f"[margin raw] {dict(stats)}", flush=True)
    return {n: dict(v) for n, v in out.items()}


def load_caps(con, roster, rbs):
    """一次性加载 204 个 reb 日的 circulating_mv：{reb: {code: mv}}。

    daily_market_cap 主键 (code, trade_date)，按 trade_date 过滤会全表扫；
    故按 code 分块 + trade_date IN (...) 走主键索引，避免逐期全表扫（实测 62GB 读的根因）。
    """
    rb_list = list(rbs)
    caps = {reb: {} for reb in rb_list}
    codes = sorted(set().union(*roster.values()))
    n_q = 0
    for i in range(0, len(codes), 400):
        chunk = codes[i:i + 400]
        q = (
            "SELECT code, trade_date, circulating_mv FROM daily_market_cap "
            f"WHERE code IN ({','.join('?' * len(chunk))}) AND trade_date IN ({','.join('?' * len(rb_list))})"
        )
        for code, td, mv in con.execute(q, chunk + rb_list):
            if mv is not None and mv > 0 and td in caps:
                caps[td][code] = float(mv)
        n_q += 1
    print(f"[caps] {n_q} 批 / 期均 {np.mean([len(v) for v in caps.values()]):.0f} 票", flush=True)
    return caps


# --------------------------------------------------------------------------- #
# 中性化：winsorize 1/99 → 行业组<3 剔除 → OLS 残差 → z-score
# --------------------------------------------------------------------------- #
def neutralize(reb, codes, raw_vals, industry_map, cap_map):
    """返回 (cand_dict, trajectory_dict)。"""
    traj = {
        "reb": reb,
        "n_universe": len(codes),
        "n_raw": 0,
        "n_cap_missing": 0,
        "n_base": 0,
        "n_after_industry": 0,
        "n_final": 0,
        "winsor_lo": None,
        "winsor_hi": None,
        "status": "ok",
    }
    n_raw = 0
    base = []
    for c in codes:
        if c not in raw_vals or not s57.finite(raw_vals[c]):
            continue
        n_raw += 1
        if c not in cap_map or cap_map[c] is None or cap_map[c] <= 0:
            traj["n_cap_missing"] += 1
            continue
        base.append(c)
    traj["n_raw"] = n_raw
    traj["n_base"] = len(base)
    if len(base) < MIN_N:
        traj["status"] = "base_lt_min"
        return {}, traj
    vals = np.array([raw_vals[c] for c in base], dtype=float)
    lo, hi = float(np.percentile(vals, 1)), float(np.percentile(vals, 99))
    traj["winsor_lo"], traj["winsor_hi"] = lo, hi
    winsorized = np.clip(vals, lo, hi)
    ind_groups = defaultdict(list)
    for c, w in zip(base, winsorized):
        ind_groups[industry_map.get(c, "UNKNOWN")].append((c, w))
    surviving = []
    for members in ind_groups.values():
        if len(members) >= 3:
            surviving.extend(members)
    traj["n_after_industry"] = len(surviving)
    if len(surviving) < MIN_N:
        traj["status"] = "industry_lt_min"
        return {}, traj
    codes_s = [c for c, _ in surviving]
    y = np.array([w for _, w in surviving], dtype=float)
    log_cap = np.array([math.log(cap_map[c]) for c in codes_s], dtype=float)
    industries = sorted(set(industry_map.get(c, "UNKNOWN") for c in codes_s))
    X_cols = [np.ones(len(codes_s))]
    for ind in industries[1:]:
        X_cols.append(np.array([1.0 if industry_map.get(c, "UNKNOWN") == ind else 0.0 for c in codes_s]))
    X_cols.append(log_cap)
    X = np.column_stack(X_cols)
    try:
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
    except np.linalg.LinAlgError:
        traj["status"] = "lstsq_failed"
        return {}, traj
    resid = y - X @ beta
    rstd = float(resid.std(ddof=1))
    if not math.isfinite(rstd) or rstd == 0.0:
        traj["status"] = "zero_residual_std"
        return {}, traj
    z = (resid - float(resid.mean())) / rstd
    out = {c: float(zi) for c, zi in zip(codes_s, z) if math.isfinite(zi)}
    traj["n_final"] = len(out)
    if len(out) < MIN_N:
        traj["status"] = "final_lt_min"
        return {}, traj
    return out, traj


# --------------------------------------------------------------------------- #
# 诊断辅助（与 SL-DEV-059 口径一致，仅诊断不进结论）
# --------------------------------------------------------------------------- #
def ic_series(period_meta):
    ics = []
    for reb, s, r in period_meta:
        res2, _n = s57.validation.cross_sectional_ic_one_period(s, r, min_n=MIN_N)
        if res2 and res2.get("ic") is not None and math.isfinite(res2["ic"]):
            ics.append((reb, float(res2["ic"])))
    return ics


def overlap_diag(period_meta, lags=(1, 2, 3, 5)):
    ics = ic_series(period_meta)
    out = {"valid_periods": len(ics)}
    if len(ics) < 10:
        out["note"] = "有效期数<10，自相关不可估"
        return out
    v = np.asarray([x[1] for x in ics], dtype=float)
    out["ic_mean"] = float(np.mean(v))
    out["ic_std"] = float(np.std(v, ddof=1)) if len(v) > 1 else None
    acf = {}
    for k in lags:
        if len(v) > k + 2:
            a, b = v[:-k], v[k:]
            if np.std(a) > 0 and np.std(b) > 0:
                acf[str(k)] = float(np.corrcoef(a, b)[0, 1])
    out["acf"] = acf
    rho1 = acf.get("1")
    out["rho1"] = rho1
    if rho1 is not None and -1.0 < rho1 < 1.0:
        out["n_eff_ar1"] = float(len(v) * (1.0 - rho1) / (1.0 + rho1))
        out["t_inflation"] = float(math.sqrt(len(v) / out["n_eff_ar1"])) if out["n_eff_ar1"] > 0 else None
    return out


def segment_diag(period_meta):
    """预声明分段：pre-2020 / 2020+。"""
    out = {}
    for tag, lo, hi in (("pre2020", "0000-00-00", "2020-01-01"), ("y2020p", "2020-01-01", "9999-99-99")):
        sub = [p for p in period_meta if lo <= p[0] < hi]
        ics = ic_series(sub)
        d = {"valid_periods": len(ics)}
        if ics:
            v = np.asarray([x[1] for x in ics], dtype=float)
            d["ic_mean"] = float(np.mean(v))
            if len(v) > 1 and np.std(v, ddof=1) > 0:
                d["icir"] = float(np.mean(v) / np.std(v, ddof=1))
                d["t"] = float(np.mean(v) / (np.std(v, ddof=1) / math.sqrt(len(v))))
        out[tag] = d
    return out


def yearly_diag(period_meta):
    """2020± 分年（派单 §四 交付件 §五 要求）。"""
    by_year = defaultdict(list)
    for reb, s, r in period_meta:
        res2, _n = s57.validation.cross_sectional_ic_one_period(s, r, min_n=MIN_N)
        if res2 and res2.get("ic") is not None and math.isfinite(res2["ic"]):
            by_year[reb[:4]].append(float(res2["ic"]))
    out = {}
    for y, vals in sorted(by_year.items()):
        v = np.asarray(vals, dtype=float)
        d = {"n": int(len(v)), "ic_mean": float(v.mean())}
        if len(v) > 1 and v.std(ddof=1) > 0:
            d["icir"] = float(v.mean() / v.std(ddof=1))
            d["t"] = float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v))))
        out[y] = d
    return out


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def _bonferroni(res):
    p = res.get("t_pvalue")
    res["bonferroni6_m"] = BONF_M
    res["bonferroni6_alpha"] = BONF_ALPHA
    res["bonferroni6_pass"] = (bool(p < BONF_ALPHA) if p is not None else None)
    res["bonferroni22_m"] = BONF_M_CUM
    res["bonferroni22_alpha"] = BONF_ALPHA_CUM
    res["bonferroni22_pass_report_only"] = (bool(p < BONF_ALPHA_CUM) if p is not None else None)
    return res


def main():
    ap = argparse.ArgumentParser(description="SL-DEV-060 PEAD+两融中性化 6 因子 IS 六门诊断")
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev060"))
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t0 = time.time()
    print("[SL-DEV-060] PEAD 预告子组 stage=1 + 两融 2020+ 中性化 6 因子 IS 六门诊断启动", flush=True)

    db_before = {"main": db_stat(MAIN_DB), "margin": db_stat(MARGIN_DB)}

    con = connect_main()
    mcon = connect_margin()
    roster, rbs = load_universe(con)
    industry_map, industry_snapshot = load_industry(con)
    s57.rbs_global = rbs
    print(
        f"[universe] {len(rbs)} 期 / 名册行 {sum(len(v) for v in roster.values())} / 行业快照 {industry_snapshot}",
        flush=True,
    )

    pead_raw = build_pead_raw(con, rbs)
    margin_dates = load_margin_dates(mcon)
    print(f"[margin] 评估窗口交易日 {len(margin_dates)} 个 ({margin_dates[0]}~{margin_dates[-1]})", flush=True)
    margin_raw = build_margin_raw(mcon, rbs, margin_dates)
    caps = load_caps(con, roster, rbs)

    all_codes = sorted(set().union(*roster.values()))
    print(f"[hfq] codes={len(all_codes)} ...", flush=True)
    hp = s57.build_hfq_panel(all_codes, roster, rbs)
    s57._pidx, s57._cidx = hp["pidx"], hp["cidx"]
    s57._ex171, s57._ex144, s57._v040 = hp["ex171"], hp["ex144"], hp["v040"]
    s57._fwd, s57._anom = hp["fwd"], hp["anom"]
    roster_incl = s57.load_universe_included(con)
    s57.roster_global, s57.roster_incl_global = roster, roster_incl
    print(f"[hfq] done, {time.time() - t0:.0f}s", flush=True)

    results = {}
    for f in PREREG["factors"]:
        name = f["name"]
        family = f["family"]
        if name.startswith("pead_s1_"):
            raw = pead_raw[name]
            eval_rbs = rbs
        else:
            raw = margin_raw[name]
            eval_rbs = [rb for rb in rbs if EVAL_MARGIN_START <= rb <= EVAL_MARGIN_END]

        cand = {}
        cand_raw = {}
        traj = {}
        for reb in eval_rbs:
            rv = raw.get(reb, {})
            if not rv:
                continue
            codes = sorted(roster[reb])
            cand_raw[reb] = {c: rv[c] for c in codes if c in rv}
            neu, tj = neutralize(reb, codes, rv, industry_map, caps.get(reb, {}))
            if neu:
                cand[reb] = neu
            traj[reb] = tj

        res, periods, pmeta = s57.evaluate_factor(name, f["definition"], cand)
        res = _bonferroni(res)
        res["recommendation"] = s57.recommend(res)
        res["definition"] = f["definition"]
        res["carrier"] = f["carrier"]
        res["window_field"] = f["window_field"]
        res["direction"] = f["direction"]
        res["family"] = family
        res["neutralization_trajectory"] = traj
        res["overlap"] = overlap_diag(pmeta)
        res["segment"] = segment_diag(pmeta)
        res["yearly"] = yearly_diag(pmeta)

        # 敏感性：included=1 / 剔除 adj 跳变 / 未中性化对照（行业剔除前后）
        res_incl, _, _ = s57.evaluate_factor(name, f["definition"], cand, scope="included")
        res_exanom, _, _ = s57.evaluate_factor(name, f["definition"], cand, exclude_anom=True)
        res_raw, _, _ = s57.evaluate_factor(name, f["definition"], cand_raw)
        res["sensitivity"] = {
            "included_only": {
                k: res_incl.get(k) for k in ("valid_periods", "ic", "rankic", "icir", "t_value", "gates")
            },
            "exclude_adj_jump": {
                k: res_exanom.get(k) for k in ("valid_periods", "ic", "rankic", "icir", "t_value", "gates", "anom_hits")
            },
            "raw_unneutralized": {
                k: res_raw.get(k) for k in ("valid_periods", "ic", "rankic", "icir", "t_value")
            },
        }
        pn = [n for n in (res.get("per_period_n") or []) if n]
        res["period_n"] = {
            "median": float(np.median(pn)) if pn else None,
            "min": min(pn) if pn else None,
            "max": max(pn) if pn else None,
            "periods_n_ge_50": sum(1 for n in pn if n >= 50),
            "periods_thin_lt30": sum(1 for n in pn if n < MIN_N),
        }
        results[name] = res
        g = res.get("gates") or {}
        print(
            f"[gate] {name}: ic={res.get('ic')} rankic={res.get('rankic')} icir={res.get('icir')} "
            f"t={res.get('t_value')} p={res.get('t_pvalue')} bonf6={res.get('bonferroni6_pass')} "
            f"valid={res.get('valid_periods')} G1={g.get('G1_IC_RankIC')} G2={g.get('G2_ICIR')} "
            f"G3={g.get('G3_t')} G6={g.get('G6_IC_decay')} G7={g.get('G7_corr_neutral')} "
            f"rec={res.get('recommendation')}",
            flush=True,
        )

    db_after = {"main": db_stat(MAIN_DB), "margin": db_stat(MARGIN_DB)}
    con.close()
    mcon.close()

    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    jpath = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    payload = {
        "meta": {
            "task": "SL-DEV-060",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "baseline_commit_dispatch": BASELINE_COMMIT_DISPATCH,
            "head_commit_at_run": os.popen(f"cd {_ROOT} && git rev-parse --short HEAD").read().strip(),
            "main_db": "data/fusiontrader.db",
            "margin_db": "data/store_sys_margin.db",
            "uris": "main: mode=ro&query_only=ON; margin: mode=ro&immutable=1&query_only=ON",
            "universe_rule": UNIVERSE_RULE,
            "universe_scope": "universe_snapshot_pit 全名册；行业/市值用当前快照（非 PIT，仅作中性化协变）；included=1 仅敏感性",
            "horizon": HORIZON,
            "min_cross_section_n": MIN_N,
            "gate_version": s57.GATE_VERSION,
            "bonferroni": {"m": BONF_M, "alpha": BONF_ALPHA},
            "bonferroni_cumulative_report_only": {"m": BONF_M_CUM, "alpha": BONF_ALPHA_CUM},
            "r3_path": PREREG["r3_path"],
            "elapsed_s": round(time.time() - t0, 1),
            "db_mtime": {"before": db_before, "after": db_after,
                         "unchanged": db_before == db_after},
        },
        "prereg": PREREG,
        "universe": {
            "periods": len(rbs),
            "roster_rows": sum(len(v) for v in roster.values()),
            "period_first": rbs[0],
            "period_last": rbs[-1],
        },
        "hfq_panel": {"codes": len(all_codes), "stats": dict(hp.get("stats") or {}), "bad_codes": len(hp.get("bad") or [])},
        "results": results,
    }
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(s57.clean_json(payload), fh, ensure_ascii=False, indent=2)
    print(f"JSON: {jpath}", flush=True)

    cpath = os.path.join(args.out_dir, f"is_matrix_{ts}.csv")
    with open(cpath, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "factor", "family", "carrier", "window_field", "direction", "periods", "valid_periods",
            "ic_mean", "rankic_mean", "icir", "t_value", "t_pvalue", "bonferroni6_pass",
            "G1", "G2", "G3", "G4_valid", "G5_net", "G6_decay", "G7_corr",
            "corr_max_abs", "sample_median_n", "min_period_n", "rho1_ic", "n_eff_ar1", "rec", "definition",
        ])
        for f in PREREG["factors"]:
            r = results[f["name"]]
            g = r.get("gates") or {}
            ov = r.get("overlap") or {}
            w.writerow([
                f["name"], f["family"], f["carrier"], f["window_field"], f["direction"],
                r.get("periods"), r.get("valid_periods"),
                r.get("ic"), r.get("rankic"), r.get("icir"), r.get("t_value"), r.get("t_pvalue"),
                r.get("bonferroni6_pass"),
                g.get("G1_IC_RankIC"), g.get("G2_ICIR"), g.get("G3_t"), g.get("G6_valid_periods"),
                r.get("net"), g.get("G6_IC_decay"), g.get("G7_corr_neutral"),
                r.get("corr_max_abs"), r.get("sample_median_n"), r.get("min_period_n"),
                ov.get("rho1"), ov.get("n_eff_ar1"), r.get("recommendation"), f["definition"],
            ])
    print(f"CSV: {cpath}", flush=True)
    print(f"耗时: {round(time.time() - t0, 1)}s", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)