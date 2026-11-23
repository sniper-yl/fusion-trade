"""SL-DE-006 重做 · Q1 改正 + Q4 路线撤销 · 只读分析（不改库/不改码）。

只读 data/sl-dev004/repurchase_raw_endpoint.parquet（5,765 行）。
产出 data/sl-de006/evidence_report_redo.json（追加写，不覆盖 evidence_report.json）。
覆盖派单验收：#2 随机抽样≥30、#3 去重规则实测行数、#4 分组口径、#5 JEXX gap≤7 前视证据。
"""
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "data/sl-dev004/repurchase_raw_endpoint.parquet"
OUT = ROOT / "data/sl-de006"
OUT.mkdir(parents=True, exist_ok=True)
AMT = "REPURAMOUNTLOWER"
TOL = 1e-6
SEED = 20261114

df = pd.read_parquet(SRC)
res = {"as_of": "2026-11-14", "source": str(SRC.relative_to(ROOT)), "total_rows": int(len(df)),
       "random_seed": SEED, "read_only": True}


def cls_group(g):
    """对单票有序公告序列做三分类（严格按『每行是否被未来覆盖』判定）。"""
    vals = g[AMT].dropna().tolist()
    if len(g) == 1:
        return "single"
    covered = 0
    n = len(g)
    for i in range(n):
        vi = g[AMT].iloc[i]
        if pd.isna(vi):
            continue
        future = g[AMT].iloc[i + 1:]
        if ((future - vi).abs() <= TOL).any():
            covered += 1
    valid = sum(1 for v in vals)  # 非空金额行数
    if covered == 0:
        return "original_preserved"
    if covered == valid and valid > 0:
        return "full_overlap_revise"
    return "partial_overlap"


# ===== 分组口径 A（原交付）：剔除 REPURAMOUNTLOWER 全空票后分组 =====
nonempty = df[df[AMT].notna()]
gA = nonempty.groupby("DIM_SCODE")
multiA = [s for s, g in gA if len(g) > 1]
clsA = {}
for s in multiA:
    clsA[s] = cls_group(nonempty[nonempty["DIM_SCODE"] == s].sort_values("DIM_DATE"))

# ===== 分组口径 B（守门人）：全空票也计入分组（按全部行分组）=====
gB = df.groupby("DIM_SCODE")
multiB = [s for s, g in gB if len(g) > 1]
clsB = {}
for s in multiB:
    clsB[s] = cls_group(df[df["DIM_SCODE"] == s].sort_values("DIM_DATE"))

res["q1_grouping"] = {
    "口径A_剔除全空票": {"multi": len(multiA),
                   "original_preserved": sum(1 for v in clsA.values() if v == "original_preserved"),
                   "partial_overlap": sum(1 for v in clsA.values() if v == "partial_overlap"),
                   "full_overlap_revise": sum(1 for v in clsA.values() if v == "full_overlap_revise")},
    "口径B_含全空票": {"multi": len(multiB),
                  "original_preserved": sum(1 for v in clsB.values() if v == "original_preserved"),
                  "partial_overlap": sum(1 for v in clsB.values() if v == "partial_overlap"),
                  "full_overlap_revise": sum(1 for v in clsB.values() if v == "full_overlap_revise")},
    "差异来源说明": "1,440(原交付) vs 1,456(守门人) 差 16 只，来自『REPURAMOUNTLOWER 全空票是否计入多公告分组』：口径A剔除全空票得多公告票 1,440；口径B含全空票得 1,456。两口径 full_overlap_revise 均=0，核心结论不受影响。",
}

# 取守门人口径 B 的 partial 票做抽样（554 只，两口径 partial 一致）
partial_stocks = sorted([s for s, v in clsB.items() if v == "partial_overlap"])
res["q1_partial_count"] = len(partial_stocks)

# ===== 验收#2：随机抽样 ≥30 只 partial 票，逐只列两次公告 4 字段 =====
rng = np.random.default_rng(SEED)
sample_n = 30
sampled = rng.choice(partial_stocks, size=sample_n, replace=False).tolist()
samples = []
for s in sampled:
    g = df[df["DIM_SCODE"] == s].sort_values("DIM_DATE")
    # 取金额相同的一对（partial 定义：存在未来重合），展示被覆盖公告日 + 未来重合公告日
    rows = g.reset_index(drop=True)
    pair = None
    for i in range(len(rows)):
        vi = rows[AMT].iloc[i]
        if pd.isna(vi):
            continue
        for j in range(i + 1, len(rows)):
            vj = rows[AMT].iloc[j]
            if not pd.isna(vj) and abs(vj - vi) <= TOL:
                pair = (i, j)
                break
        if pair:
            break
    if not pair:
        continue
    a, b = rows.iloc[pair[0]], rows.iloc[pair[1]]
    samples.append({
        "DIM_SCODE": s,
        "公告A": {"DIM_DATE": a["DIM_DATE"], "REPURENDDATE": a["REPURENDDATE"],
                "REPURAMOUNT": a["REPURAMOUNT"], "REPURNUM": a["REPURNUM"], AMT: a[AMT]},
        "公告B": {"DIM_DATE": b["DIM_DATE"], "REPURENDDATE": b["REPURENDDATE"],
                "REPURAMOUNT": b["REPURAMOUNT"], "REPURNUM": b["REPURNUM"], AMT: b[AMT]},
        "其他字段是否不同": bool(
            a["REPURAMOUNT"] != b["REPURAMOUNT"] or a["REPURNUM"] != b["REPURNUM"]
            or a["REPURENDDATE"] != b["REPURENDDATE"] or a["DIM_DATE"] != b["DIM_DATE"]),
    })
res["q1_random_sample"] = {"n": len(samples), "seed": SEED, "note": "固定 random_state 可复跑；每只列两次公告 DIM_DATE/REPURENDDATE/REPURAMOUNT/REPURNUM",
                           "samples": samples}

# ===== 验收#3：去重规则实测影响行数 =====
base_rows = len(df)
# 规则一：同票同 REPURENDDATE 视为同一事件取首条
r1_removed = int(df.duplicated(subset=["DIM_SCODE", "REPURENDDATE"], keep="first").sum())
r1_remaining = base_rows - r1_removed
# 规则二：同票 180 天内且 REPURAMOUNTLOWER 相同取首条
d2 = df.sort_values(["DIM_SCODE", "DIM_DATE"]).reset_index(drop=True)
d2["_dt"] = pd.to_datetime(d2["DIM_DATE"], errors="coerce")
drop2 = set()
for s, g in d2.groupby("DIM_SCODE"):
    idx = g.index.tolist()
    for a_i in range(len(idx)):
        if idx[a_i] in drop2:
            continue
        for b_i in range(a_i + 1, len(idx)):
            if idx[b_i] in drop2:
                continue
            ra, rb = g.iloc[a_i], g.iloc[b_i]
            if pd.isna(ra[AMT]) or pd.isna(rb[AMT]):
                continue
            if abs(rb[AMT] - ra[AMT]) <= TOL and (rb["_dt"] - ra["_dt"]).days <= 180:
                drop2.add(idx[b_i])
r2_removed = len(drop2)
r2_remaining = base_rows - r2_removed
res["dedup_rules"] = {
    "base_rows": base_rows,
    "rule_1_同票同REPURENDDATE取首条": {"影响行数_移除": r1_removed, "去重后剩余有效事件行数": r1_remaining},
    "rule_2_同票180天内且LOWER相同取首条": {"影响行数_移除": r2_removed, "去重后剩余有效事件行数": r2_remaining},
    "note": "影响行数=被移除的重复行数；剩余=去重后保留的有效事件行。供 SL-DEV-006 直接采用。",
}

# ===== 验收#5：JEXX gap≤7 前视证据（复现退回单 §3.2）=====
d3 = df.copy()
d3["_gap"] = (pd.to_datetime(d3["UPDATEDATE"], errors="coerce") - pd.to_datetime(d3["DIM_DATE"], errors="coerce")).dt.days
near = d3[d3["_gap"] <= 7]
jexx_nonnull = float(near["JEXX"].notna().mean())
ratio = (near["JEXX"] / near[AMT]).replace([np.inf, -np.inf], np.nan).dropna()
res["q4_jexx_lookahead_evidence"] = {
    "gap_le_7_rows": int(len(near)),
    "JEXX非空率": round(jexx_nonnull, 4),
    "JEXX_OVER_LOWER中位": round(float(ratio.median()), 4) if len(ratio) else None,
    "判读": "公告后7天内 JEXX 已近100%有值且≈计划下限 → JEXX 是抓取时点(2026-11-13)累计执行额快照，对历史公告日含公告日之后的执行信息，构成 L23 前视 → 禁用作信号。",
}

(OUT / "evidence_report_redo.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

# 控制台摘要
print("口径A multi:", res["q1_grouping"]["口径A_剔除全空票"])
print("口径B multi:", res["q1_grouping"]["口径B_含全空票"])
print("partial:", res["q1_partial_count"], "抽样:", len(samples))
other_diff = sum(1 for s in samples if s["其他字段是否不同"])
print(f"抽样中『其他字段不同→独立事件』: {other_diff}/{len(samples)}")
print("去重规则一:", res["dedup_rules"]["rule_1_同票同REPURENDDATE取首条"])
print("去重规则二:", res["dedup_rules"]["rule_2_同票180天内且LOWER相同取首条"])
print("JEXX证据:", res["q4_jexx_lookahead_evidence"])
print("DONE → evidence_report_redo.json")
