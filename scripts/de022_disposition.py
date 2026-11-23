# -*- coding: utf-8 -*-
"""DS-DE-022 · 78 条逐条结论归集（只读）。

把 per_item_evidence / write_plan_final / prewrite_audit / lday / cninfo_wide_recheck
归集成一张可独立复核的结论表，供交付报告 §二 逐条引用。
产出 data/de022/disposition_78.json
"""
import collections
import datetime
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "de022"

ev = json.loads((D / "per_item_evidence.json").read_text(encoding="utf-8"))
items = ev.get("items", ev.get("evidence", []))
final = json.loads((D / "write_plan_final.json").read_text(encoding="utf-8"))
execp = json.loads((D / "write_plan_exec.json").read_text(encoding="utf-8"))
audit = json.loads((D / "prewrite_audit.json").read_text(encoding="utf-8"))
lday = json.loads((D / "lday_corroboration.json").read_text(encoding="utf-8"))
wide = json.loads((D / "cninfo_wide_recheck.json").read_text(encoding="utf-8"))
wk = json.loads((D / "westock_probe.json").read_text(encoding="utf-8"))

final_by_n = {r.get("evidence_item"): r for r in final["inserts"]}
exec_by_n = {r.get("evidence_item"): r for r in execp["inserts"]}
audit_by_n = {x["n"]: x for x in audit["rows"]}

conn = sqlite3.connect(f"file:{(ROOT/'data/fusiontrader.db').as_posix()}?mode=ro", uri=True)
cur = conn.cursor()

out = []
for it in items:
    n = it["n"]
    res = it.get("result", {})
    s1 = it.get("source_1_local_tdx", {})
    s2 = it.get("source_2_westock", {})
    s3 = it.get("source_3_cninfo", {})
    s3b = it.get("source_3b_szse", {})
    is_exec = n in exec_by_n
    in_final = n in final_by_n
    a = audit_by_n.get(n, {})

    # 分类
    if is_exec:
        cat = "补入"
        conclusion = (f"补入区间 [{exec_by_n[n]['start_date']}, "
                      f"{exec_by_n[n]['end_date'] or 'OPEN'}) status={exec_by_n[n]['status']}")
    elif in_final and a.get("block_reasons"):
        cat = "已取证·交 PM 复核"
        conclusion = "已取证但与既有段重叠或涉及窗口口径，未写库；" + ",".join(a["block_reasons"])
    elif it.get("decision_de020") == "no_row_by_rule":
        cat = "实证不成立·交 PM 复核"
        conclusion = "红阳 2022-05-05 前 *ST 段：三源均未检得戴帽日，实证不成立（非不可补）"
    else:
        cat = "未取得足以入库的双独立事实·交 PM 复核"
        conclusion = res.get("unresolved_reason") or "单一事实源或已被既有段覆盖，按 §3.3 不入库"

    # 可证伪证据
    falsifiable = []
    if s1.get("capability"):
        falsifiable.append(f"源1 本地 tdx profile.dat：records_for_code={s1.get('records_for_code')}, "
                           f"ST 记录={s1.get('st_records_for_code')}, 时间 {s1.get('probed_at')}")
    if s2.get("conclusion"):
        falsifiable.append(f"源2 westock：{s2.get('conclusion')}（证据 {s2.get('evidence_file')}, "
                           f"时间 {s2.get('probed_at')}）")
    if s3.get("cache_rows"):
        falsifiable.append(f"源3 CNINFO：缓存 {s3.get('cache_rows')} 条 / "
                           f"公告 {s3.get('own_ann_rows', 0)} 条 / 实施候选 "
                           f"{len(s3.get('impl_ann_candidates', []))} 条 / PDF 宽候选 "
                           f"{len(s3.get('own_pdf_wide_candidates', []))} 条，时间 {s3.get('probed_at')}")
    if s3b.get("source_rows"):
        falsifiable.append(f"源3b 深交所简称变更表：{s3b.get('source_rows')} 行，"
                           f"戴帽前变更 {len(s3b.get('st_changes_before', []))} 条，时间 {s3b.get('probed_at')}")
    if not falsifiable:
        falsifiable.append("见 per_item_evidence.json 对应 n 条目")

    # 细分结论：区分「无需补（已覆盖/无状态变更）」与「待复核（证据不足/冲突/窗口）」
    u = res.get("unresolved_reason") or ""
    if cat == "补入":
        fine = "补入"
    elif "触发情形公告未产生新的状态变更" in u:
        fine = "无需补：公告未产生新状态变更（既有段内情形叠加）"
    elif res.get("covered_by_existing"):
        fine = "无需补：生效日已被库内既有区间覆盖"
    elif "三源均无在先戴帽日" in u:
        fine = "待复核：三源均无在先戴帽日（已给宽窗口可证伪证据）"
    elif cat == "已取证·交 PM 复核":
        fine = "待复核：已取证但与既有段重叠/涉窗口口径"
    elif cat == "实证不成立·交 PM 复核":
        fine = "待复核：红阳专项实证不成立"
    else:
        fine = "待复核：仅单一事实源（§3.3 未达双独立事实）"

    rec = {
        "n": n, "code": it.get("code"), "ann_date": it.get("ann_date"),
        "fine_category": fine,
        "class_de020": it.get("decision_de020"),
        "probed_at": it.get("probed_at"),
        "source_1_local_tdx": {"file": s1.get("file"), "probed_at": s1.get("probed_at"),
                               "records_for_code": s1.get("records_for_code")},
        "source_2_westock": {"evidence_file": s2.get("evidence_file"),
                             "probed_at": s2.get("probed_at"),
                             "capability_verdict": wk.get("capability_verdict")},
        "source_3_cninfo": {"cache_file": s3.get("cache_file"), "cache_rows": s3.get("cache_rows"),
                            "probed_at": s3.get("probed_at")},
        "source_3b_szse": {"evidence_file": s3b.get("evidence_file"),
                           "source_rows": s3b.get("source_rows"), "probed_at": s3b.get("probed_at")},
        "candidate_dates": res.get("candidate_dates"),
        "final_date": res.get("final_date"),
        "independent_sources_agree": res.get("independent_sources_agree"),
        "agree_sources": res.get("agree_sources"),
        "covered_by_existing": res.get("covered_by_existing"),
        "category": cat, "conclusion": conclusion,
        "falsifiable_evidence": falsifiable,
        "inserted_row": exec_by_n.get(n),
        "prewrite_flags": a.get("flags", []),
    }
    # 在库复核
    if is_exec:
        r = exec_by_n[n]
        row = cur.execute(
            "SELECT COUNT(*) FROM stock_st_period WHERE code=? AND start_date=? AND status=?",
            (r["code"], r["start_date"], r["status"])).fetchone()[0]
        rec["in_db"] = bool(row)
    out.append(rec)
conn.close()

by_cat = dict(collections.Counter(x["category"] for x in out))
by_fine = dict(collections.Counter(x["fine_category"] for x in out))
by_class = dict(collections.Counter(x["class_de020"] for x in out))
summary = {
    "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
    "total": len(out), "by_category": by_cat, "by_fine_category": by_fine,
    "by_class_de020": by_class,
    "inserted": sum(1 for x in out if x["category"] == "补入"),
    "in_db_verified": sum(1 for x in out if x.get("in_db")),
    "wide_recheck_items": len(wide.get("items", {})),
    "lday_status_counts": lday.get("status_counts"),
}
payload = {"summary": summary, "items": out,
           "wide_recheck": wide.get("items", {}),
           "lday_items": lday.get("items", {})}
(D / "disposition_78.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
