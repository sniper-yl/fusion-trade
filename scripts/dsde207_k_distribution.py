#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-207 · AR-063 Q3 先决证据：跨基准票 k 分布直方图 + 聚簇度（纯只读）

k = routeA 修后绝对值 f(11-20) / TDX 锚点 adj_factor(11-20)
候选集：11-20 有 TDX 锚点 ∧ 11-23 有 routeA 值 的全市场窗口票（≈5190）。

判读意义（用户明示）：
  - 聚簇 ≈1.3661 → 坐实 routeA 系统性单位缺陷假说（联 DS-DE-114 旧案 1.36），AR-063 前须先修公式；
  - 散布 → 基准日差异成立，裁定可直进 Q1。

硬边界：全程 mode=ro + gbbq/.day 只读，**不写任何库**。产出仅 data/dsde207/k_distribution.json。
用法： .venv/bin/python scripts/dsde207_k_distribution.py [--limit N]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsde200_backfill_adjfactor_routeA import (  # noqa: E402
    load_gbbq_events, load_day_closes, compute_factor_series, MAIN_DB, DATA_DIR,
)

WORK = DATA_DIR / "dsde207"
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "k_distribution.json"

# 分箱（右开），[1.36,1.37] 单列以测系统性单位缺陷假说的目标聚簇
BINS = [0, 0.5, 0.8, 0.9, 0.95, 0.999, 1.001, 1.05, 1.1, 1.2, 1.3, 1.36, 1.37,
        1.38, 1.4, 1.45, 1.5, 1.75, 2.0, 3.0, 1e9]


def bin_label(i):
    lo, hi = BINS[i], BINS[i + 1]
    hi_s = "inf" if hi >= 1e8 else f"{hi:g}"
    return f"[{lo:g},{hi_s})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="仅前 N 只（调试）")
    args = ap.parse_args()

    print("[k-dist] 加载 gbbq 事件…", flush=True)
    events = load_gbbq_events()

    conn = sqlite3.connect(f"file:{MAIN_DB}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("""
        SELECT code, adj_factor FROM stock_daily
        WHERE trade_date='2026-11-20' AND adj_factor IS NOT NULL
          AND code IN (SELECT DISTINCT code FROM stock_daily
                       WHERE trade_date='2026-11-23' AND adj_factor IS NOT NULL)
    """)
    anchors = {code: float(f) for code, f in cur.fetchall() if f}
    codes = sorted(anchors)
    if args.limit:
        codes = codes[:args.limit]
    print(f"[k-dist] 候选票 {len(codes)}，逐票算 k（只读 .day+routeA）…", flush=True)

    records = []       # {code, tdx_anchor, routeA_f20, k}
    skip_no_day = 0
    skip_routeA_none = 0
    skip_anchor0 = 0
    for i, code in enumerate(codes):
        dc = load_day_closes(code)
        if dc is None:
            skip_no_day += 1
            continue
        dates, closes = dc
        ev = events.get(code, [])
        fs = compute_factor_series(code, dates, closes, ev)
        f20 = fs.get(20261120)
        if f20 is None:
            skip_routeA_none += 1
            continue
        tdx = anchors[code]
        if abs(tdx) < 1e-12:
            skip_anchor0 += 1
            continue
        k = f20 / tdx
        records.append({"code": code, "tdx_anchor": tdx, "routeA_f20": f20,
                        "k": k, "crossbase": abs(k - 1) > 0.01})
        if (i + 1) % 500 == 0:
            print(f"[k-dist]  {i+1}/{len(codes)}", flush=True)

    conn.close()

    ks = [r["k"] for r in records]
    n = len(ks)

    # 全量直方图
    hist = {}
    for x in ks:
        for bi in range(len(BINS) - 1):
            if BINS[bi] <= x < BINS[bi + 1]:
                hist[bin_label(bi)] = hist.get(bin_label(bi), 0) + 1
                break

    # 跨基准票子集（排除 k≈1 主峰）
    cross = [r for r in records if r["crossbase"]]
    cks = sorted(r["k"] for r in cross)
    import statistics
    if cks:
        def q(p):
            return cks[min(int(p * len(cks)), len(cks) - 1)]
        cstats = {
            "n_crossbase": len(cks),
            "min": cks[0], "max": cks[-1],
            "mean": statistics.mean(cks), "median": statistics.median(cks),
            "std": statistics.pstdev(cks) if len(cks) > 1 else 0.0,
            "p25": q(0.25), "p75": q(0.75), "IQR": q(0.75) - q(0.25),
        }
    else:
        cstats = {"n_crossbase": 0}

    # 关键聚簇箱（跨基准票中）
    cross_hist = {}
    for x in cks:
        for bi in range(len(BINS) - 1):
            if BINS[bi] <= x < BINS[bi + 1]:
                lbl = bin_label(bi)
                cross_hist[lbl] = cross_hist.get(lbl, 0) + 1
                break
    n_cross = len(cks)
    top_bin = max(cross_hist.items(), key=lambda kv: kv[1]) if cross_hist else ("-", 0)
    k136_137 = sum(1 for x in cks if 1.36 <= x < 1.37)
    k135_138 = sum(1 for x in cks if 1.35 <= x < 1.38)
    near_cluster = sum(1 for x in cks if 0.9995 <= x <= 1.0005)  # 极窄1的残留

    # 判读
    cluster_share = top_bin[1] / n_cross if n_cross else 0
    band136_share = k136_137 / n_cross if n_cross else 0
    cv = (cstats["std"] / cstats["mean"]) if cstats.get("mean") else 0
    if n_cross and (cluster_share >= 0.5 or band136_share >= 0.4):
        verdict = ("CLUSTERED → 跨基准票 k 高度聚簇，坐实 routeA 系统性单位缺陷假说"
                   "（联 DS-DE-114 旧案 1.36）。AR-063 裁定前须先修公式/单位。")
    elif n_cross and cv >= 0.08 and cluster_share < 0.3:
        verdict = ("DISPERSED → 跨基准票 k 散布（无单一主峰、CV 大），"
                   "票内恒定但票间各异 = 基准日差异特征成立，裁定可直进 Q1。")
    else:
        verdict = "MIXED/WEAK → 需人工看直方图分箱明细判定。"

    out = {
        "meta": {
            "task": "AR-063 Q3 先决证据 k 分布",
            "single": "k = routeA 修后 f(11-20) / TDX 锚点(11-20)",
            "read_only": True,
            "candidate_total": len(codes),
            "computed": n,
            "skip_no_day": skip_no_day,
            "skip_routeA_none": skip_routeA_none,
            "skip_anchor0": skip_anchor0,
            "target_cluster_for_unit_defect_hypothesis": "k≈1.3661 (联 DS-DE-114 1.36)",
        },
        "k_all_histogram": hist,
        "crossbase_subset_stats": cstats,
        "crossbase_histogram": cross_hist,
        "cluster_metrics": {
            "top_bin": top_bin,
            "top_bin_share_of_crossbase": round(cluster_share, 4),
            "k_in_[1.36,1.37)_count": k136_137,
            "k_in_[1.36,1.37)_share_of_crossbase": round(band136_share, 4),
            "k_in_[1.35,1.38)_count": k135_138,
            "coeff_of_variation_crossbase": round(cv, 4),
            "k_approximately_1_count": sum(1 for r in records if not r["crossbase"]),
            "crossbase_count": n_cross,
            "crossbase_share_of_all": round(n_cross / n, 4) if n else 0,
        },
        "verdict": verdict,
        "crossbase_top_examples": sorted(
            [{"code": r["code"], "k": round(r["k"], 4)} for r in cross],
            key=lambda d: d["k"])[:60],
    }
    # 全量 per-code k（精简）单独存，便于二次核验
    Path(WORK / "k_per_stock.json").write_text(
        json.dumps([{"code": r["code"], "k": round(r["k"], 6)} for r in records],
                   ensure_ascii=False))

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("\n=== 判读 ===\n", verdict)
    print(f"全量票={n} 同基准={out['cluster_metrics']['k_approximately_1_count']} "
          f"跨基准={n_cross}({out['cluster_metrics']['crossbase_share_of_all']*100:.1f}%)")
    print(f"跨基准 std={cstats.get('std',0):.4f} CV={cv:.3f} "
          f"top箱={top_bin} 占跨基准{cluster_share*100:.1f}%")
    print(f"k∈[1.36,1.37)={k136_137}({band136_share*100:.1f}%)  "
          f"k∈[1.35,1.38)={k135_138}")
    print("跨基准直方图:", dict(sorted(cross_hist.items())))
    print(f"\n产物: {OUT}")


if __name__ == "__main__":
    main()
