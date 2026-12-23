#!/usr/bin/env python
"""SL-DEV-059 · B 族事件窗口化候选因子构造与 IS 六门诊断
（30 日 as-of 累积：大宗折价 / 龙虎榜 / 涨停结构）

派单：虚拟团队/流转/派单-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.md（#5046 / AR-130 / 交付回合 DEV-105）

边界（派单 §三/§四 写死，本脚本不越界）：
- 只读 URI（file:data/fusiontrader.db?mode=ro&query_only=ON）；零写库、零快照、零回补；
  不写 factor_validation_results；诊断产物只落 --out-dir（默认 data/sldev059/，不进 git）。
- universe 一律 universe_snapshot_pit（rule_version='research_universe_v1_pit'）；
  included=1 仅作敏感性诊断，不作主口径；禁 universe_snapshot（67.7% 生存者偏差）。
- 30 自然日 as-of 累积窗口：BETWEEN rb-29d AND rb（rb=rebalance_date，含 rb 当日）。
- 龙虎榜一律 as_of ∈ [rb-29d, rb] 入窗，**严禁 trade_date 入窗**；大宗/涨停用 trade_date ∈ [rb-29d, rb]。
- 禁 stock_lianban / stock_dzjy_factor / 龙虎榜席位 / is_st 回补；禁窗口搜索 / 多阈值择优；
  禁第三套复权口径（forward 一律复用 sldev057 build_hfq_panel 的 HFQ）。
- 禁 --official、不碰 OOS；R3 路径 (b)：只做 IS 六门诊断，**未消耗 R3**，
  全部结论标注「未经新样本外验证」。
- forward return / 六门判据全部复用 scripts/sldev057_pead_margin_is.py（importlib 载入，
  **不修改该文件**）：build_hfq_panel（HFQ 5 个可交易日 forward + 既有三因子 G7 + adj 跳变标记）、
  evaluate_factor（G1–G7 原值；期内 n<MIN_N=30 的薄截面不计入）。
- 多重检验：派单 §二 预注册 6 个候选 → Bonferroni m=6，α=0.05/6（与 057 的 m=9 分列，
  本脚本同时保留 bonferroni9 原值供对照）。

数据口径备注（实测，非自造）：
- stock_lhb_detail 同一 (code, as_of) 可多行（多上榜原因），且 **net_buy_amt 逐原因不同**
  （2024 年 17,681 组不一致）→ 分子 Σnet_buy_amt 逐行求和；float_mktcap 是同票同日重复值
  → 分母按 (code, as_of) **去重**，避免分母被原因数放大。
- premium_rate / amount_to_mv 为比率（非百分数），取值如 0.0 / 0.0103。
- 30 日窗口内有可用行的票才给因子值（无事件 = 不入截面，对应派单 §一「窗口去重票数」口径）。

用法：
    .venv/bin/python scripts/sldev059_b_family_window_is.py --out-dir data/sldev059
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
import sys
import time
import traceback
from collections import defaultdict

import numpy as np
import pandas as pd

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _ROOT)

# ---- 复用 sldev057（只 import，不改该文件） ----
_spec = importlib.util.spec_from_file_location(
    "sldev057", os.path.join(_SCRIPTS, "sldev057_pead_margin_is.py"))
s57 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s57)

MAIN_DB = s57.MAIN_DB
HORIZON = s57.HORIZON
MIN_N = s57.MIN_N
UNIVERSE_RULE = s57.UNIVERSE_RULE
BONF_M = 6                       # 派单 §二 预注册 6 个候选
BONF_ALPHA = 0.05 / BONF_M
WIN_DAYS = 30                    # 30 自然日窗口（含 rb 当日）
BASELINE_COMMIT_DISPATCH = "f0811ad"

# ---- 预注册清单（派单 §二 写死，改即作废本轮） ----
PREREG = {
    "task": "SL-DEV-059",
    "index": "#5046",
    "ledger_dispatch": "AR-130",
    "ledger_delivery_round": "DEV-105",
    "trial_no": "事件族线第 11~16 次试验（057 批次 9 次 + 058 T1 1 次 + 本单预注册 6 个候选）",
    "window": "30 自然日 as-of 累积：BETWEEN rb-29d AND rb（含 rb 当日）",
    "bonferroni": {"m": BONF_M, "alpha": BONF_ALPHA},
    "r3_path": "(b) IS 六门诊断；未跑 --official、未消耗 R3、未经新样本外验证",
    "invariants": (
        "PIT 全名册 / 5 个可交易日 HFQ forward / G1–G7 原值 / 期内 n<30 薄截面不计入 / "
        "G6 有效期数<186 标 pending / G7 对既有三因子"
    ),
    "forbidden": (
        "禁窗口搜索；禁多阈值择优；禁 stock_lianban / stock_dzjy_factor / 龙虎榜席位 / is_st 回补；"
        "禁第三套复权口径；禁改 sldev057；禁 --official / OOS"
    ),
    "factors": [
        {
            "name": "dzjy_disc_30d",
            "family": "B-大宗折价",
            "carrier": "stock_dzjy_detail",
            "window_field": "trade_date",
            "definition": "Σ(deal_amount × premium_rate) / Σ deal_amount（成交额加权折价率，负=折价）",
        },
        {
            "name": "dzjy_amt_mv_30d",
            "family": "B-大宗折价",
            "carrier": "stock_dzjy_detail",
            "window_field": "trade_date",
            "definition": "Σ amount_to_mv（30 日累计大宗成交额/市值，供应商口径，不得自造分母）",
        },
        {
            "name": "lhb_net_mv_30d",
            "family": "B-龙虎榜",
            "carrier": "stock_lhb_detail",
            "window_field": "as_of",
            "definition": "Σ net_buy_amt / Σ float_mktcap（30 日龙虎榜净买入强度；float_mktcap 按 (code,as_of) 去重）",
        },
        {
            "name": "lhb_freq_30d",
            "family": "B-龙虎榜",
            "carrier": "stock_lhb_detail",
            "window_field": "as_of",
            "definition": "30 日内上榜去重天数（SL-AR-038 §1.3 ③ 原定义）",
        },
        {
            "name": "zt_first_30d",
            "family": "B-涨停结构",
            "carrier": "stock_limit_up",
            "window_field": "trade_date",
            "definition": "count(lianban = 1)（SL-AR-038 §1.2 ① 窗口化）",
        },
        {
            "name": "zt_height_30d",
            "family": "B-涨停结构",
            "carrier": "stock_limit_up",
            "window_field": "trade_date",
            "definition": "max(lianban)（SL-AR-038 §1.2 ② 窗口化）",
        },
    ],
}

FACTOR_NAMES = [f["name"] for f in PREREG["factors"]]


# --------------------------------------------------------------------------- #
# 1) 载体加载 + 30 日 as-of 窗口截面构造（逐 (rb, code)）
# --------------------------------------------------------------------------- #
def _sorted_series(raw):
    out = {}
    for code, rows in raw.items():
        rows.sort(key=lambda r: r[0])
        out[code] = ([r[0] for r in rows], rows)
    return out


def _win(prep, code, start, end):
    ent = prep.get(code)
    if ent is None:
        return ()
    dates, rows = ent
    i = bisect.bisect_left(dates, start)
    j = bisect.bisect_right(dates, end)
    return rows[i:j]


def load_carriers(con):
    """只读拉取三族载体（信息到达日字段：dzjy/limit_up=trade_date，lhb=as_of）。"""
    dzjy = defaultdict(list)
    lhb = defaultdict(list)
    zt = defaultdict(list)
    for code, td, pr, da, amv in con.execute(
            "SELECT code, trade_date, premium_rate, deal_amount, amount_to_mv "
            "FROM stock_dzjy_detail"):
        if td:
            dzjy[code].append((td, pr, da, amv))
    for code, ao, nb, fmv in con.execute(
            "SELECT code, as_of, net_buy_amt, float_mktcap FROM stock_lhb_detail"):
        if ao:                      # as_of 空的行不入窗（派单 §一：一律 as_of ≤ rb）
            lhb[code].append((ao, nb, fmv))
    for code, td, lb in con.execute(
            "SELECT code, trade_date, lianban FROM stock_limit_up"):
        if td:
            zt[code].append((td, lb))
    return _sorted_series(dzjy), _sorted_series(lhb), _sorted_series(zt)


def build_cross_sections(con, roster, rbs):
    """返回 {factor: {reb: {code: value}}}；无可用行的票不入截面。"""
    dzjy, lhb, zt = load_carriers(con)
    print(f"[carriers] dzjy codes={len(dzjy)} lhb codes={len(lhb)} zt codes={len(zt)}", flush=True)
    out = {n: defaultdict(dict) for n in FACTOR_NAMES}
    per_n = {n: {} for n in FACTOR_NAMES}
    stats = defaultdict(int)

    for reb in rbs:
        start = (_dt.date.fromisoformat(reb) - _dt.timedelta(days=WIN_DAYS - 1)).isoformat()
        uni = roster[reb]
        for code in uni:
            # --- 大宗折价 ---
            rows = _win(dzjy, code, start, reb)
            if rows:
                num = den = amv_tot = 0.0
                for _td, pr, da, amv in rows:
                    amt = float(da) if da is not None else 0.0
                    if pr is not None:
                        num += amt * float(pr)
                        den += amt
                    if amv is not None:
                        amv_tot += float(amv)
                if den > 0:
                    out["dzjy_disc_30d"][reb][code] = num / den
                out["dzjy_amt_mv_30d"][reb][code] = amv_tot
                stats["dzjy_hit"] += 1
            # --- 龙虎榜（as_of 入窗；分子逐行求和、分母按 (code,as_of) 去重） ---
            rows = _win(lhb, code, start, reb)
            if rows:
                by_day = {}
                for ao, nb, fmv in rows:
                    d = by_day.get(ao)
                    if d is None:
                        by_day[ao] = [float(nb) if nb is not None else 0.0,
                                      float(fmv) if fmv is not None else 0.0]
                    else:
                        d[0] += float(nb) if nb is not None else 0.0
                        if fmv is not None:
                            d[1] = max(d[1], float(fmv))
                num = sum(v[0] for v in by_day.values())
                den = sum(v[1] for v in by_day.values())
                if den > 0:
                    out["lhb_net_mv_30d"][reb][code] = num / den
                out["lhb_freq_30d"][reb][code] = float(len(by_day))
                stats["lhb_hit"] += 1
            # --- 涨停结构 ---
            rows = _win(zt, code, start, reb)
            if rows:
                c1 = 0
                mx = 0
                for _td, lb in rows:
                    if lb is None:
                        continue
                    if lb == 1:
                        c1 += 1
                    if lb > mx:
                        mx = lb
                out["zt_first_30d"][reb][code] = float(c1)
                out["zt_height_30d"][reb][code] = float(mx)
                stats["zt_hit"] += 1

        for n in FACTOR_NAMES:
            per_n[n][reb] = len(out[n].get(reb) or {})

    print(f"[window] {stats}", flush=True)
    return {n: dict(v) for n, v in out.items()}, per_n


# --------------------------------------------------------------------------- #
# 2) 诊断：IC 序列自相关（窗口重叠）/ 分段 / 薄截面
# --------------------------------------------------------------------------- #
def ic_series(period_meta):
    ics = []
    for reb, s, r in period_meta:
        res, _n = s57.validation.cross_sectional_ic_one_period(s, r, min_n=MIN_N)
        if res and res.get("ic") is not None and math.isfinite(res["ic"]):
            ics.append((reb, float(res["ic"])))
    return ics


def overlap_diag(period_meta, lags=(1, 2, 3, 5)):
    """30 日窗口 × 5 日前瞻 → IC 序列重叠自相关；AR(1) 有效样本数 n_eff = n(1-ρ1)/(1+ρ1)。"""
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
            a = v[:-k]
            b = v[k:]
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
    """预声明分段诊断（只作诊断，不作主口径）：<2020 / >=2020。"""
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


# --------------------------------------------------------------------------- #
# 3) 主流程
# --------------------------------------------------------------------------- #
def _bonferroni6(res):
    p = res.get("t_pvalue")
    res["bonferroni6_m"] = BONF_M
    res["bonferroni6_alpha"] = BONF_ALPHA
    res["bonferroni6_pass"] = (bool(p < BONF_ALPHA) if p is not None else None)
    return res


def main():
    ap = argparse.ArgumentParser(description="SL-DEV-059 B-family 30d as-of window IS diagnosis")
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev059"))
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t0 = time.time()
    print("[SL-DEV-059] B 族 30 日 as-of 窗口化 6 因子 IS 六门诊断启动", flush=True)

    con = s57.connect_main()
    roster, rbs = s57.load_universe(con)
    roster_incl = s57.load_universe_included(con)
    s57.rbs_global = rbs
    print(f"[universe] {len(rbs)} 期 / 名册行 {sum(len(v) for v in roster.values())}", flush=True)

    cand, per_n = build_cross_sections(con, roster, rbs)
    for n in FACTOR_NAMES:
        ns = [v for v in per_n[n].values() if v]
        print(f"[cross-section] {n}: 期数={len(per_n[n])} n 中位={np.median(ns) if ns else 0} "
              f"min={min(ns) if ns else 0} max={max(ns) if ns else 0}", flush=True)

    all_codes = sorted(set().union(*roster.values()))
    print(f"[hfq] codes={len(all_codes)} ...", flush=True)
    hp = s57.build_hfq_panel(all_codes, roster, rbs)
    s57._pidx, s57._cidx = hp["pidx"], hp["cidx"]
    s57._ex171, s57._ex144, s57._v040 = hp["ex171"], hp["ex144"], hp["v040"]
    s57._fwd, s57._anom = hp["fwd"], hp["anom"]
    s57.roster_global, s57.roster_incl_global = roster, roster_incl
    print(f"[hfq] done, {time.time() - t0:.0f}s", flush=True)

    results = {}
    for f in PREREG["factors"]:
        name = f["name"]
        res, periods, pmeta = s57.evaluate_factor(name, f["definition"], cand[name])
        res = _bonferroni6(res)
        res["recommendation"] = s57.recommend(res)
        res["overlap"] = overlap_diag(pmeta)
        res["segment"] = segment_diag(pmeta)
        # 敏感性：included=1 子集 / 剔除复权跳变窗口
        res_incl, _p1, _m1 = s57.evaluate_factor(name, f["definition"], cand[name], scope="included")
        res_exanom, _p2, _m2 = s57.evaluate_factor(name, f["definition"], cand[name], exclude_anom=True)
        res["sensitivity"] = {
            "included_only": {k: res_incl.get(k) for k in
                              ("valid_periods", "ic", "rankic", "icir", "t_value", "gates")},
            "exclude_adj_jump": {k: res_exanom.get(k) for k in
                                 ("valid_periods", "ic", "rankic", "icir", "t_value", "gates",
                                  "anom_hits")},
        }
        res["period_n"] = {
            "median": float(np.median([v for v in per_n[name].values() if v])) if any(per_n[name].values()) else None,
            "min": min([v for v in per_n[name].values() if v]) if any(per_n[name].values()) else None,
            "max": max(per_n[name].values()) if per_n[name].values() else None,
            "periods_n_ge_50": sum(1 for v in per_n[name].values() if v >= 50),
            "periods_thin_lt30": sum(1 for v in per_n[name].values() if v < MIN_N),
        }
        res["definition"] = f["definition"]
        res["carrier"] = f["carrier"]
        res["window_field"] = f["window_field"]
        results[name] = res
        g = res.get("gates") or {}
        print(f"[gate] {name}: ic={res.get('ic')} icir={res.get('icir')} t={res.get('t_value')} "
              f"valid={res.get('valid_periods')} G1={g.get('G1_IC_RankIC')} G2={g.get('G2_ICIR')} "
              f"G3={g.get('G3_t')} G6={g.get('G6_IC_decay')} G7={g.get('G7_corr_neutral')} "
              f"bonf6={res.get('bonferroni6_pass')}", flush=True)

    con.close()

    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    jpath = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    payload = {
        "meta": {
            "task": "SL-DEV-059",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "baseline_commit_dispatch": BASELINE_COMMIT_DISPATCH,
            "head_commit_at_run": os.popen(f"cd {_ROOT} && git rev-parse --short HEAD").read().strip(),
            "main_db": "data/fusiontrader.db",
            "uris": "main: mode=ro&query_only=ON",
            "universe_rule": UNIVERSE_RULE,
            "universe_scope": "universe_snapshot_pit 全名册（含 included=0 行）；included=1 仅敏感性",
            "horizon": HORIZON,
            "min_cross_section_n": MIN_N,
            "gate_version": s57.GATE_VERSION,
            "bonferroni": {"m": BONF_M, "alpha": BONF_ALPHA},
            "r3_path": PREREG["r3_path"],
            "elapsed_s": round(time.time() - t0, 1),
        },
        "prereg": PREREG,
        "universe": {
            "periods": len(rbs),
            "roster_rows": sum(len(v) for v in roster.values()),
            "period_first": rbs[0],
            "period_last": rbs[-1],
        },
        "hfq_panel": {"codes": len(all_codes), "stats": dict(hp.get("stats") or {}),
                      "bad_codes": len(hp.get("bad") or [])},
        "results": results,
    }
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(s57.clean_json(payload), fh, ensure_ascii=False, indent=2)
    print(f"JSON: {jpath}", flush=True)

    cpath = os.path.join(args.out_dir, f"is_matrix_{ts}.csv")
    with open(cpath, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["factor", "family", "carrier", "window_field", "periods", "valid_periods",
                    "ic_mean", "rankic_mean", "icir", "t_value", "t_pvalue",
                    "bonferroni6_pass", "G1", "G2", "G3", "G4_valid", "G5_net", "G6_decay",
                    "G7_corr", "corr_max_abs", "sample_median_n", "min_period_n",
                    "rho1_ic", "n_eff_ar1", "rec", "definition"])
        for f in PREREG["factors"]:
            r = results[f["name"]]
            g = r.get("gates") or {}
            ov = r.get("overlap") or {}
            pn = r.get("period_n") or {}
            w.writerow([
                f["name"], f["family"], f["carrier"], f["window_field"],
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
