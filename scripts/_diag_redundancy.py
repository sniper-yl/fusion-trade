"""阶段1 逐因子诊断（守门人研究脚本，只读，不写库）。

产出两项诊断证据：
1) 方向诊断：翻转(f->-f)后能否过 G1/G2/G3 —— 数学确证：翻转只变号，
   |IC|/|RankIC|/|ICIR|/|t| 强度不变，故翻转后过门槛 <=> 原因子
   |IC|>=0.03 & |RankIC|>=0.03 & |ICIR|>0.5 & |t|>=2.0。
2) 去冗余：末 4 期 × 前 400 票采样，因子截面值展平求 Pearson（与 G5 口径一致），
   |corr|>=0.7 连通分量划簇，N_eff=簇数。代表=簇内 |ICIR| 最高（诊断用，正式规则待预注册锁定）。

采样局限（诊断估计，非正式 N_eff）：末4期×前400票，存在时点/票池偏差；
正式 N_eff 口径须在新预注册事前锁定后全量精算。
"""
import sys, os, json, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np
import pandas as pd
import sqlite3
from src.data import universe_store
from src.factors.cross_section import collect_periods, _flatten_periods

DB = os.path.join(ROOT, "data", "fusiontrader.db")

# ---------- 1) 读库中 23 截面因子指标（is_latest=1） ----------
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = conn.execute(
    """SELECT factor, ic, rankic, icir, t_value, cross_section_periods, corr_ok
       FROM factor_validation_results
       WHERE evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND is_latest=1 ORDER BY factor"""
).fetchall()
conn.close()
metrics = {r[0]: {"ic": r[1], "rankic": r[2], "icir": r[3], "t": r[4],
                  "cs_p": r[5], "corr_ok": bool(r[6])} for r in rows}

# 方向诊断：翻转后能否过 G1/G2/G3
diag = {}
for f, m in metrics.items():
    ic, ric, icir, t = m["ic"], m["rankic"], m["icir"], m["t"]
    g1f = (abs(ic) >= 0.03) and (abs(ric) >= 0.03)
    g2f = abs(icir) > 0.5
    g3f = abs(t) >= 2.0
    diag[f] = {"abs_ic": round(abs(ic), 4), "abs_rankic": round(abs(ric), 4),
               "abs_icir": round(abs(icir), 4), "abs_t": round(abs(t), 4),
               "flip_G1": bool(g1f), "flip_G2": bool(g2f), "flip_G3": bool(g3f),
               "flip_pass_G123": bool(g1f and g2f and g3f)}
n_flip_pass = sum(1 for v in diag.values() if v["flip_pass_G123"])

# ---------- 2) 去冗余：采样相关矩阵 ----------
rds = universe_store.get_rebalance_dates(db_path=DB)
sample_rebs = rds[-4:]
print(f"[采样] 末4期 = {sample_rebs}, max_codes=400 ...", flush=True)
per = collect_periods(DB, reb_dates=sample_rebs, max_codes=400)
names = sorted(per.keys())
print(f"[采样] 得到因子数 = {len(names)}", flush=True)
flat = {n: _flatten_periods(per[n]) for n in names}
minlen = min(len(v) for v in flat.values())
mat = pd.DataFrame({n: flat[n].iloc[:minlen].reset_index(drop=True) for n in names})
corr = mat.corr(method="pearson")

THR = 0.7
adj = collections.defaultdict(set)
pairs_high = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        c = corr.loc[a, b]
        if pd.notna(c) and abs(c) >= THR:
            adj[a].add(b); adj[b].add(a)
            pairs_high.append((a, b, round(float(c), 4)))

# 连通分量 = 冗余簇
seen, clusters = set(), []
for n in names:
    if n in seen:
        continue
    stack, comp = [n], []
    seen.add(n)
    while stack:
        x = stack.pop(); comp.append(x)
        for y in adj[x]:
            if y not in seen:
                seen.add(y); stack.append(y)
    clusters.append(sorted(comp))

# 代表 = 簇内 |ICIR| 最高（诊断用）
def rep_of(comp):
    return max(comp, key=lambda f: abs(metrics[f]["icir"]))

clusters_sorted = sorted(clusters, key=len, reverse=True)
cluster_info = [{"cluster": c, "rep_by_abs_icir": rep_of(c),
                 "members_icir": {f: round(abs(metrics[f]["icir"]), 4) for f in c}}
                for c in clusters_sorted]
n_eff = len(clusters)

# ---------- 3) 输出 ----------
out = {
    "sample": {"rebs": [str(x) for x in sample_rebs], "max_codes": 400,
               "n_factors": len(names), "flat_len_each": minlen,
               "note": "诊断采样估计，非正式 N_eff；正式口径待新预注册锁定"},
    "flip_threshold": "翻转后过G123 <=> |IC|>=0.03 & |RankIC|>=0.03 & |ICIR|>0.5 & |t|>=2.0",
    "n_flip_pass_G123": n_flip_pass,
    "direction_diagnosis": diag,
    "redundancy": {"thr": THR, "n_eff_clusters": n_eff,
                   "clusters": cluster_info,
                   "high_corr_pairs": pairs_high},
}
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
with open(os.path.join(ROOT, "data", "diag_redundancy_sample.json"), "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=2, default=str)

print("\n=== 方向诊断：翻转后能过 G1+G2+G3 的因子数 =", n_flip_pass, "===")
for f in sorted(diag, key=lambda x: -diag[x]["abs_icir"]):
    d = diag[f]
    print(f"  {f:20s} |rankIC|={d['abs_rankic']:.4f} |ICIR|={d['abs_icir']:.4f} "
          f"|t|={d['abs_t']:.4f} -> 翻转过G123={d['flip_pass_G123']}")
print("\n=== 去冗余：|corr|>=0.7 簇数 N_eff =", n_eff, "===")
for ci in cluster_info:
    print(f"  簇({len(ci['cluster'])}): rep={ci['rep_by_abs_icir']}  成员={ci['cluster']}")
print("\n证据已存 data/diag_redundancy_sample.json")
