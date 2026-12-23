#!/usr/bin/env python
"""SL-DEV-058 · M-5 改造预注册试验 T1（rzrq_ratio 20 日平滑）· IS 六门诊断。

预注册（派单 §一，写死；本脚本只实现 1 个变体，禁窗口搜索）：
    m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日)
    rzrq_ratio = rzrqye / daily_market_cap.circulating_mv（code+trade_date join，与 SL-DEV-057 M-5 逐字相同）
其余口径全部不变（PIT 全名册 / 5 个可交易日 HFQ forward / 199 期入评+5 期剔除 / G1–G7 原值 / G5 近似 / G7 对三因子）。

复用 `scripts/sldev057_pead_margin_is.py`（import，不修改其文件；其 MD5 476cd4f0… 为 #5042 R11 对象）。

只读：主库 mode=ro&query_only=ON；两融库以 ATTACH 只读挂载（mode=ro&immutable=1）。
零写库、零快照、零回补、禁 --official、R3 未消耗（路径 b，未经新样本外验证）。

用法：
    .venv/bin/python scripts/sldev058_m5_ma20_is.py --out-dir data/sldev058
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

# 复用 057 代码（不修改该文件）
_spec = importlib.util.spec_from_file_location(
    "sldev057", os.path.join(_SCRIPTS, "sldev057_pead_margin_is.py"))
s57 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s57)

MAIN_DB = s57.MAIN_DB
MARGIN_DB = s57.MARGIN_DB
HORIZON = s57.HORIZON
MIN_N = s57.MIN_N

PREREG = {
    "task": "SL-DEV-058",
    "trial_no": "事件族线第 10 次试验（SL-DEV-057 批次 9 + 本单 1）；R6 分母由守门人裁定，本单只登记计数",
    "variant": "m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日)",
    "base_definition": "rzrq_ratio = rzrqye / daily_market_cap.circulating_mv（code+trade_date join，与 SL-DEV-057 M-5 逐字相同）",
    "invariants": "PIT 全名册 / 5 个可交易日 forward（HFQ）/ 两融 199 期入评+5 期剔除 / G1–G7 原值 / G5 近似换手 / G7 对既有三因子",
    "forbidden": "禁 ma5/ma10/ma40/ma60 等窗口变体；禁换 forward 期限；禁 2020+ 单独重算当主口径（分段只作预声明诊断）；禁多阈值择优",
    "decision_tree": [
        "①T1 过 G1+G2+G3+G7 全过 → 候选保留进池（等新样本外段，R3 路径 (a) 请示；本轮不得宣称 OOS 证据）",
        "②T1 G2 仍 <0.5 或 G6 decay 仍 <0.5 而核心门过 → M-5 线终止（信号随时间衰减/平滑不解决问题）",
        "③T1 G1/G3 任一未过 → M-5 线终止",
    ],
    "diagnostics_declared": "pre-2020/2020+ 分段、与原 M-5 对照、20 日期数不足跳过计数、G6 pending 照旧标 pending",
    "r3": "路径 (b) 预注册试验；未跑 --official、未消耗 R3、未经新样本外验证",
}


def connect_main():
    con = s57.connect_main()
    # 只读挂载两融库（immutable=1），跨库同连接联查
    con.execute(f"ATTACH DATABASE 'file:{MARGIN_DB}?mode=ro&immutable=1' AS fm")
    return con


def build_ma20_cross_sections(con, roster, rbs):
    """对每个 reb 取最近 20 个两融交易日，算 mean(rzrqye/circulating_mv)；不足 20 日跳过并计数。"""
    mdates = [r[0] for r in con.execute(
        "SELECT DISTINCT trade_date FROM fm.sys_margin_stock_daily_hist ORDER BY trade_date")]
    stats = defaultdict(int)
    cand = defaultdict(dict)      # reb -> code -> ma20
    per_period_n = {}
    insufficient = defaultdict(int)  # reb -> 计数（roster 内、有数据但<20日）
    for reb in rbs:
        if reb < mdates[0] or reb > mdates[-1]:
            stats["period_excluded_outside_margin_range"] += 1
            continue
        i = bisect.bisect_right(mdates, reb) - 1
        if i < 0 or mdates[i] != reb:
            stats["period_excluded_reb_not_margin_date"] += 1
            continue
        if i < 19:
            stats["period_excluded_no_20_margin_dates"] += 1
            continue
        win = mdates[i - 19: i + 1]
        ph = ",".join("?" * len(win))
        rows = con.execute(
            f"""SELECT fm.code, COUNT(*) AS n, AVG(fm.rzrqye * 1.0 / cap.circulating_mv) AS ma20
                FROM fm.sys_margin_stock_daily_hist fm
                JOIN daily_market_cap cap
                  ON cap.code = fm.code AND cap.trade_date = fm.trade_date
                WHERE fm.trade_date IN ({ph})
                  AND fm.rzrqye IS NOT NULL AND cap.circulating_mv > 0
                GROUP BY fm.code""",
            win,
        ).fetchall()
        universe = roster[reb]
        got = {}
        for code, n, ma20 in rows:
            if code not in universe:
                continue
            if n == 20 and ma20 is not None and math.isfinite(float(ma20)):
                got[code] = float(ma20)
            else:
                insufficient[reb] += 1
                stats["stock_insufficient_20_days"] += 1
        cand[reb] = got
        per_period_n[reb] = len(got)
        stats["periods_evaluated"] += 1
    stats["periods_total"] = len(rbs)
    stats["margin_dates"] = len(mdates)
    stats["margin_start"] = mdates[0]
    stats["margin_end"] = mdates[-1]
    return cand, per_period_n, dict(insufficient), dict(stats)


def segment_diagnostics(pmeta_orig, seg):
    """pre-2020 / 2020+ 分段（预声明诊断）。"""
    out = {}
    for name in ("pre2020", "2020plus"):
        sub = [(reb, s, r) for (reb, s, r) in pmeta_orig if seg.get(reb) == name]
        if len(sub) < 2:
            out[name] = {"periods": len(sub), "note": "insufficient periods"}
            continue
        try:
            ex = s57.build_existing(sub)
            sr = s57.validation.validate_factor_cross_sectional(
                f"m5b_ma20::{name}", [(s, r) for _, s, r in sub], existing_factors=ex)
            out[name] = {
                "periods": len(sub), "ic": sr.get("ic"), "rankic": sr.get("rankic"),
                "icir": sr.get("icir"), "t_value": sr.get("t_value"),
                "gates": sr.get("gates"),
            }
        except Exception as exc:  # noqa: BLE001
            out[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def decide(res):
    """预声明判定树（派单 §一，顺序即 ①②③）：
    ① G1+G2+G3+G7 全过 → 候选保留进池；② G1/G3/G7 过但 G2<0.5 或 G6 decay<0.5 → M-5 线终止；
    ③ G1/G3 任一未过 → M-5 线终止。
    注意 G6 为 'pending'（不可判）时不等于 False，不触发 ②。"""
    g = res.get("gates") or {}
    g1, g2, g3 = g.get("G1_IC_RankIC"), g.get("G2_ICIR"), g.get("G3_t")
    g6, g7 = g.get("G6_IC_decay"), g.get("G7_corr_neutral")
    core = (g1 is True and g3 is True and g7 is True)
    if core and g2 is True:
        return "① 候选保留进池：G1+G2+G3+G7 全过（等新样本外段，R3 路径 (a) 请示；本轮不称 OOS 证据）"
    if core and (g2 is not True or g6 is False):
        return "② M-5 线终止：G1/G3/G7 过但 G2<0.5 或 G6 decay<0.5（预声明判定树 ②）"
    if g1 is not True or g3 is not True:
        return "③ M-5 线终止：G1/G3 任一未过（预声明判定树 ③）"
    return "其他：G1/G3 过但 G7_corr_neutral≠True，按预声明 M-5 线终止"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(_ROOT, "data", "sldev058"))
    ap.add_argument("--compare-json", default="", help="默认自动取 data/sldev057/is_matrix_*.json 最新一份")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    t0 = time.time()
    print("[SL-DEV-058] T1 ma20 预注册试验启动", flush=True)
    con = connect_main()
    roster, rbs = s57.load_universe(con)
    roster_incl = s57.load_universe_included(con)
    s57.rbs_global = rbs
    print(f"[universe] {len(rbs)} 期 / 名册行 {sum(len(v) for v in roster.values())}", flush=True)

    cand, per_period_n, insufficient, mstats = build_ma20_cross_sections(con, roster, rbs)
    print(f"[ma20] {mstats}", flush=True)
    print(f"[ma20] 期 n 中位={np.median(list(per_period_n.values())) if per_period_n else None}", flush=True)

    all_codes = sorted(set().union(*roster.values()))
    print(f"[hfq] codes={len(all_codes)} ...", flush=True)
    hp = s57.build_hfq_panel(all_codes, roster, rbs)
    s57._pidx, s57._cidx = hp["pidx"], hp["cidx"]
    s57._ex171, s57._ex144, s57._v040 = hp["ex171"], hp["ex144"], hp["v040"]
    s57._fwd, s57._anom = hp["fwd"], hp["anom"]
    s57.roster_global, s57.roster_incl_global = roster, roster_incl
    print(f"[hfq] stats={hp['stats']} bad={len(hp['bad'])}", flush=True)

    defn = "m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日)；rzrq_ratio=rzrqye/circulating_mv"
    res, periods, pmeta = s57.evaluate_factor("m5b_rzrq_ratio_ma20", defn, cand)
    res["family"] = "MARGIN_T1"
    inc, _i, _m = s57.evaluate_factor("m5b_rzrq_ratio_ma20", defn, cand, scope="included")
    exa, _e, _x = s57.evaluate_factor("m5b_rzrq_ratio_ma20", defn, cand, exclude_anom=True)

    def compact(r):
        return {"ic": r.get("ic"), "rankic": r.get("rankic"), "icir": r.get("icir"),
                "t_value": r.get("t_value"), "valid_periods": r.get("valid_periods"),
                "periods": r.get("periods"), "gates": r.get("gates"),
                "sample_median_n": r.get("sample_median_n")}

    # 原 M-5 对照（读 057 运行 JSON；不修改、不重算）
    cmp_json = args.compare_json
    if not cmp_json:
        import glob
        hits = sorted(glob.glob(os.path.join(_ROOT, "data", "sldev057", "is_matrix_*.json")))
        cmp_json = hits[-1] if hits else ""
    original = None
    if cmp_json and os.path.isfile(cmp_json):
        d57 = json.load(open(cmp_json, encoding="utf-8"))
        original = d57.get("factors", {}).get("M-5_rzrq_ratio")
    # 分段诊断（预声明）
    segments = segment_diagnostics(pmeta, {reb: ("2020plus" if reb >= "2020-01-01" else "pre2020") for reb, _s, _r in pmeta})

    verdict = decide(res)
    payload = {
        "meta": {
            "task": "SL-DEV-058",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "baseline_commit_dispatch": "16f8049",
            "head_commit_at_run": os.popen(f"cd {_ROOT} && git rev-parse --short HEAD").read().strip(),
            "reused_script": "scripts/sldev057_pead_margin_is.py (import only; MD5 expected 476cd4f0c650d5ecf3496fb3bd2c7e33)",
            "main_db": "data/fusiontrader.db", "margin_db": "data/store_sys_margin.db",
            "uris": "main mode=ro&query_only=ON; margin ATTACH mode=ro&immutable=1",
            "horizon": HORIZON, "min_cross_section_n": MIN_N,
            "r3": PREREG["r3"], "elapsed_s": round(time.time() - t0, 1),
        },
        "prereg": PREREG,
        "ma20_construction": {
            "stats": mstats,
            "period_n": per_period_n,
            "period_n_median": float(np.median(list(per_period_n.values()))) if per_period_n else None,
            "insufficient_20d_by_period": insufficient,
        },
        "hfq_panel": {k: v for k, v in hp["stats"].items() if k != "elapsed_s"},
        "result": res,
        "sensitivity_included": compact(inc),
        "sensitivity_ex_adj_jump": compact(exa),
        "segments": segments,
        "original_m5": original,
        "original_m5_source": cmp_json,
        "verdict": verdict,
    }
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    jpath = os.path.join(args.out_dir, f"is_matrix_{ts}.json")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(s57.clean_json(payload), fh, ensure_ascii=False, indent=2)

    cpath = os.path.join(args.out_dir, f"is_matrix_{ts}.csv")
    with open(cpath, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["factor", "valid_periods", "periods", "ic", "rankic", "icir", "t",
                    "G1", "G2", "G3", "G4", "G5", "G6", "G7", "net", "ic_recent", "ic_6m", "decay",
                    "min_period_n", "sample_median_n"])
        r = res
        g = r.get("gates") or {}
        w.writerow(["m5b_rzrq_ratio_ma20", r.get("valid_periods"), r.get("periods"), r.get("ic"),
                    r.get("rankic"), r.get("icir"), r.get("t_value"), g.get("G1_IC_RankIC"),
                    g.get("G2_ICIR"), g.get("G3_t"), g.get("G6_valid_periods"), g.get("G5_turnover"),
                    g.get("G6_IC_decay"), g.get("G7_corr_neutral"), r.get("net"),
                    r.get("ic_recent"), r.get("ic_6m"), r.get("ic_decay"),
                    r.get("min_period_n"), r.get("sample_median_n")])
        if original:
            og = original.get("gates") or {}
            w.writerow(["M-5_rzrq_ratio(原)", original.get("valid_periods"), original.get("periods"),
                        original.get("ic"), original.get("rankic"), original.get("icir"),
                        original.get("t_value"), og.get("G1_IC_RankIC"), og.get("G2_ICIR"),
                        og.get("G3_t"), og.get("G6_valid_periods"), og.get("G5_turnover"),
                        og.get("G6_IC_decay"), og.get("G7_corr_neutral"), original.get("net"),
                        original.get("ic_recent"), original.get("ic_6m"), original.get("ic_decay"),
                        original.get("min_period_n"), original.get("sample_median_n")])

    print("\n================ SL-DEV-058 T1 ma20 结果 ================")
    print(f"m5b_rzrq_ratio_ma20: valid={res.get('valid_periods')}/{res.get('periods')} "
          f"IC={res.get('ic')} RankIC={res.get('rankic')} ICIR={res.get('icir')} t={res.get('t_value')}")
    print(f"gates={res.get('gates')}")
    print(f"decay={res.get('ic_decay')} (recent={res.get('ic_recent')} / 6m={res.get('ic_6m')})")
    print(f"原 M-5: IC={original.get('ic') if original else None} ICIR={original.get('icir') if original else None} t={original.get('t_value') if original else None}")
    print(f"判定树：{verdict}")
    print(f"JSON: {jpath}\nCSV : {cpath}\n耗时: {payload['meta']['elapsed_s']}s")
    con.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
