#!/usr/bin/env python3
"""SL-DEV-064 / DEV-123：A-4（ax_gap_extend）合规口径独立重算。

错误根因（R11 SL-QA-144 §五.7）：原实现 prev_t = HFQ前收(t-1) × adj_t/adj_{t-1}
= 原始前收 × adj_t/adj_latest，即被基准日 adj_latest 缩放过；与未复权的原始分钟
open0935/close1000 不同尺度 → 数据不合格。

合规口径（063 §一/§十一 A-4/§五 节点 3）：
  prev_raw_t = 原始前收(t-1) × adj_t / adj_{t-1}     （与当日原始分钟价同尺度）
  gap = open0935 / prev_raw_t - 1
  A4  = (close1000 - open0935) / (|open0935 - prev_raw_t| + eps) * sign(gap)  (|gap|>=0.2%)
两基准不变性自检：把前收与当日分钟价同时乘 adj_t/base_b（base_b 取两个不同基准日），
构造值应与基准日无关（浮点末位一致）。

只重算 A-4；其余 6 构造不重算、不改动。分钟库只读 URI + 按 code 分块。
"""
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = "/home/super/workbuddy/fusion-trade"
OUT = "/tmp/sl64a4"
os.makedirs(OUT, exist_ok=True)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s64 = load_mod(os.path.join(ROOT, "scripts", "sldev064_event_axis_p0_is.py"), "s64a4")
s61, s57 = s64.s61, s64.s57
validation, pipeline = s64.validation, s64.pipeline
MAIN_DB, MIN_DB = s64.MAIN_DB, s64.MIN_DB
EPS_PRICE, GAP_MIN, WINSOR = s64.EPS_PRICE, s64.GAP_MIN, s64.WINSOR
EVAL_START, EVAL_END = s64.EVAL_START, s64.EVAL_END

A4_INFO = {"a": "prev_t = raw_prev_close * adj_t/adj_{t-1}  (R11 A-4x)",
           "b": "same, evaluated in two distinct normalization bases (invariance check)"}


def log(msg):
    print(msg, flush=True)


def main():
    t_start = time.time()
    con_main = s61.connect_main()
    con_min = s61.connect_min()
    codes = s61.list_stock_codes(con_main)
    lim = int(os.environ.get("LIMIT_CODES", "0") or 0)
    if lim:
        codes = codes[:lim]
    cal = s64.load_calendar(con_main)
    pit = s64.load_pit(con_main)
    snap_dates = sorted(pit)
    cal_pos = {d: i for i, d in enumerate(cal)}

    # 期次集合与交付件严格一致：取交付 per_period_ic CSV 的 rb 并集
    rbs = sorted({r["rb"] for r in
                  pd.read_csv(os.path.join(ROOT, "data/sldev064/per_period_ic_20261225_165930.csv"),
                              dtype=str).to_dict("records")})
    P, C = len(rbs), len(codes)
    log(f"[init] codes={C} periods={P} [{rbs[0]}..{rbs[-1]}] cal={len(cal)} "
        f"snap={len(snap_dates)}")

    # ---------------- 1) 分钟：每票 5m → 064 日频（只读、按 code 分块） ----------------
    d64_cache = {}
    t0 = time.time()
    for j, code in enumerate(codes):
        d = s64.load_minute_daily64(con_min, s61.minute_code(code))
        if d is not None:
            d64_cache[code] = d
        if j and j % 500 == 0:
            log(f"  [minute] {j}/{C} ok={len(d64_cache)} {time.time()-t0:.0f}s")
    log(f"[minute] done ok={len(d64_cache)}/{C} {time.time()-t0:.0f}s")

    # ---------------- 2) 前向收益：复用原脚本原函数（保证与原交付同一实现） ----------
    cidx = {c: j for j, c in enumerate(codes)}
    A4_dummy = np.full((P, C), np.nan)
    t0 = time.time()
    fw = s64.build_forward_and_a4(con_main, codes, rbs, cal, d64_cache, cidx, A4_dummy)
    Rb, Rc = fw["Rb"], fw["Rc"]
    log(f"[fwd] build_forward_and_a4 done {time.time()-t0:.0f}s")

    # ---------------- 3) A-4 合规口径（两基准） ----------------
    rb_pos = {d: p for p, d in enumerate(rbs)}
    A4_a = np.full((P, C), np.nan)   # 基准=库内最新可用日
    A4_b = np.full((P, C), np.nan)   # 基准=该票最早可用日
    base_n = 0        # 合规口径下「输入齐全且收益可用」的样本（gap 过滤前）
    n_gap_keep = 0    # gap 过滤后
    n_base_a_ok = 0
    reasons = {"no_adj_prev": 0, "prev_nonpos": 0, "price_bad": 0}

    t0 = time.time()
    for j, code in enumerate(codes):
        d = d64_cache.get(code)
        if d is None:
            continue
        try:
            hfq = pipeline.load_hfq(code, MAIN_DB)
        except Exception:  # noqa: BLE001
            continue
        if len(hfq) < 2 or "adj_factor" not in hfq.columns:
            continue
        hfq = hfq.sort_values("trade_date").reset_index(drop=True)
        adj = hfq["adj_factor"].to_numpy(dtype=float)
        clo = hfq["close"].to_numpy(dtype=float)
        fin = np.isfinite(adj) & np.isfinite(clo) & (adj > 0) & (clo > 0)
        if not fin.any():
            continue
        i_first = int(np.argmax(fin))
        i_last = int(len(fin) - 1 - np.argmax(fin[::-1]))
        a_latest = adj[i_last]      # 库内最新日基准（原实现的隐含基准）
        a_first = adj[i_first]      # 最早可用日基准（第二基准）

        # 与原实现同法：用 HFQ 自身日期定位 cal 位置，再按 (t, t-1) 取前收/复权因子
        dut_h = pd.to_datetime(hfq["trade_date"].astype(str)).dt.strftime("%Y-%m-%d").to_numpy()
        pos_h = np.array([cal_pos.get(x, -1) for x in dut_h], dtype=int)
        okh = pos_h >= 0
        if not okh.any():
            continue
        ncal = len(cal)
        full_c = np.full(ncal, np.nan)
        full_a = np.full(ncal, np.nan)
        full_c[pos_h[okh]] = clo[okh]
        full_a[pos_h[okh]] = adj[okh]

        dmap = {str(x): i for i, x in enumerate(np.asarray(d["dates"]).astype(str))}
        o935_arr = np.asarray(d["open0935"], dtype=float)
        c1000_arr = np.asarray(d["close1000"], dtype=float)

        for p in range(P):
            i = dmap.get(rbs[p])
            if i is None:
                continue
            base = cal_pos.get(rbs[p], -1)
            if base < 1 or base >= ncal:
                continue
            a_t = full_a[base]
            a_p = full_a[base - 1]
            pc_hfq = full_c[base - 1]
            if not (np.isfinite(a_t) and np.isfinite(a_p) and a_p > 0
                    and np.isfinite(pc_hfq) and pc_hfq > 0):
                continue
            o935 = o935_arr[i]
            c1000 = c1000_arr[i]
            if not (np.isfinite(o935) and np.isfinite(c1000) and o935 > 0 and c1000 > 0):
                continue
            # 原始前收（反归一化回原始尺度）
            raw_prev = pc_hfq * a_latest / a_p
            if not (np.isfinite(raw_prev) and raw_prev > 0):
                reasons["prev_nonpos"] += 1
                continue
            if not np.isfinite(Rb[5][p, j]):
                continue
            base_n += 1

            for tag, a_b, mat in (("a", a_latest, A4_a), ("b", a_first, A4_b)):
                s = a_t / a_b                       # 当日价 → base_b 尺度
                prev_b = raw_prev * (a_p / a_b)     # 前收 → base_b 尺度
                o_b = o935 * s
                c_b = c1000 * s
                gap = o_b / prev_b - 1.0
                if not np.isfinite(gap) or abs(gap) < GAP_MIN:
                    continue
                denom = abs(o_b - prev_b) + EPS_PRICE * s
                val = (c_b - o_b) / denom * np.sign(o_b - prev_b)
                mat[p, j] = float(np.clip(val, -WINSOR, WINSOR))
                if tag == "a":
                    n_gap_keep += 1

        if j and j % 500 == 0:
            log(f"  [A4] {j}/{C} base_n={base_n} {time.time()-t0:.0f}s")

    log(f"[A4] done base_n={base_n} gap_keep={n_gap_keep} "
        f"drop={1 - n_gap_keep / max(base_n, 1):.4%} {time.time()-t0:.0f}s")

    # 两基准不变性（只在两者皆有限处比）
    both = np.isfinite(A4_a) & np.isfinite(A4_b)
    diff = np.abs(A4_a[both] - A4_b[both]) if both.any() else np.array([np.nan])
    max_abs = float(np.nanmax(diff)) if diff.size else float("nan")
    denom_rel = np.maximum(np.abs(A4_a[both]), 1e-12) if both.any() else np.array([np.nan])
    max_rel = float(np.nanmax(diff / denom_rel)) if diff.size else float("nan")
    same_bits = bool(both.sum() > 0 and np.array_equal(A4_a[both], A4_b[both]))
    log(f"[invariance] n={int(both.sum())} max_abs_diff={max_abs!r} "
        f"max_rel_diff={max_rel!r} bit_equal={same_bits}")

    np.savez_compressed(os.path.join(OUT, "a4_compliant.npz"), A4_a=A4_a, A4_b=A4_b,
                        rbs=np.array(rbs), codes=np.array(codes))

    # ---------------- 4) G7 池因子面板（主库，与原实现同源） ----------------
    roster_idx = []
    for t in rbs:
        mem = s64.roster_asof(snap_dates, pit, t)
        roster_idx.append(np.array([cidx[c] for c in mem if c in cidx], dtype=int))
    roster_dict = {rbs[p]: set(codes[j] for j in roster_idx[p]) for p in range(P)}
    t0 = time.time()
    hp = s57.build_hfq_panel(codes, roster_dict, rbs)
    EX_MAT = {"gtja191_171": hp["ex171"], "gtja191_144": hp["ex144"],
              "alpha101_040": hp["v040"]}
    log(f"[g7] panel done {time.time()-t0:.0f}s")

    # ---------------- 5) 指标（与主脚本同一评估实现） ----------------
    R_main = Rb[5]
    R_close_child = Rc[5]
    dsign = -1
    Fm = A4_a * dsign
    raw_periods = s64.make_periods(Fm, R_main, roster_idx, rbs, codes)
    existing = {}
    for en in s64.EXISTING_FACTORS:
        parts = [EX_MAT[en][p, idx] for (p, idx, f, r, ck) in raw_periods]
        existing[en] = np.concatenate(parts) if parts else np.array([])

    out = {"meta": {"note": "DEV-123 A-4 compliant recompute only",
                    "formula_a": A4_INFO["a"],
                    "n_base_samples_pre_gap": int(base_n),
                    "n_gap_kept": int(n_gap_keep),
                    "gap_drop_rate": (1 - n_gap_keep / max(base_n, 1)),
                    "invariance": {"n": int(both.sum()), "max_abs_diff": max_abs,
                                   "max_rel_diff": max_rel,
                                   "bit_equal": same_bits},
                    "periods": P, "codes": C,
                    "elapsed_s": time.time() - t_start}}

    if not raw_periods:
        out["error"] = "no valid periods"
    else:
        res, per = s64.eval_metrics(raw_periods, existing=existing, name="A-4")
        g = s64.gate_eval(res, corr_pairs=res.get("corr_pairs"))
        # k=2,3 窗口 + R_close 对照
        windows = {}
        for k in s64.WINDOWS:
            if k == 5:
                continue
            pk = s64.make_periods(Fm, Rb[k], roster_idx, rbs, codes)
            evk = s64.eval_metrics(pk, existing=None, name=f"A-4_k{k}") if pk else None
            if evk:
                rk, _ = evk
                windows[f"k{k}"] = {"ic": rk.get("ic"), "rankic": rk.get("rankic"),
                                    "icir": rk.get("icir"), "t": rk.get("t_value"),
                                    "valid_periods": rk.get("valid_periods")}
        pc = s64.make_periods(Fm, R_close_child, roster_idx, rbs, codes)
        evc = s64.eval_metrics(pc, existing=None, name="A-4_Rclose5") if pc else None
        rclose = None
        if evc:
            rc, _ = evc
            rclose = {"ic": rc.get("ic"), "rankic": rc.get("rankic"),
                      "icir": rc.get("icir"), "t": rc.get("t_value"),
                      "valid_periods": rc.get("valid_periods")}
        out.update({
            "ic": res.get("ic"), "rankic": res.get("rankic"), "icir": res.get("icir"),
            "t": res.get("t_value"), "ic_win_rate": res.get("ic_win_rate"),
            "n_samples": res.get("n_samples"), "valid_periods": res.get("valid_periods"),
            "turnover": res.get("turnover_value"), "net": res.get("net"),
            "turnover_ok": res.get("turnover_ok"),
            "ic_recent": res.get("ic_recent"), "ic_6m": res.get("ic_6m"),
            "decay": res.get("ic_decay"), "gates_raw": res.get("gates"),
            "gate_eval": g, "windows": windows, "rclose5": rclose,
            "corr_pairs": res.get("corr_pairs"),
            "per_period_ic": {str(rbs[p]): rec["ic"] for rec, (p, *_x) in
                              zip(per, raw_periods)},
        })

        # 两基准下游指标一致性（用基准 b 重算一遍主窗 IC/IR/t）
        Fmb = A4_b * dsign
        pkb = s64.make_periods(Fmb, R_main, roster_idx, rbs, codes)
        evb = s64.eval_metrics(pkb, existing=existing, name="A-4_b") if pkb else None
        if evb:
            rb_, _ = evb
            out["base_b_metrics"] = {"ic": rb_.get("ic"), "rankic": rb_.get("rankic"),
                                     "icir": rb_.get("icir"), "t": rb_.get("t_value"),
                                     "n_samples": rb_.get("n_samples")}
            out["invariance_metrics_equal"] = all(
                (out.get(k) == out["base_b_metrics"].get(k)) or
                (isinstance(out.get(k), float) and isinstance(out["base_b_metrics"].get(k), float)
                 and out[k] == out["base_b_metrics"][k])
                for k in ("ic", "rankic", "icir", "t", "n_samples"))
        # 逐期 IC 与基准 b 的逐期差异
        if evb:
            _, per_b = evb
            ib = {str(rbs[p]): rec["ic"] for rec, (p, *_x) in zip(per_b, pkb)}
            mx = 0.0
            for k, v in out["per_period_ic"].items():
                if k in ib and v is not None and ib[k] is not None:
                    mx = max(mx, abs(v - ib[k]))
            out["per_period_ic_max_abs_diff_base_a_vs_b"] = mx

    with open(os.path.join(OUT, "a4_compliant.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    log("[done] " + json.dumps({k: out.get(k) for k in
                                ("ic", "rankic", "icir", "t", "n_samples", "turnover",
                                 "net", "decay", "gate_eval", "invariance_metrics_equal",
                                 "per_period_ic_max_abs_diff_base_a_vs_b", "base_b_metrics")},
                               ensure_ascii=False))
    log(f"[total] {time.time()-t_start:.0f}s")


if __name__ == "__main__":
    main()
