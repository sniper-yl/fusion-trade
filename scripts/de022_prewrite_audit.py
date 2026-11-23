# -*- coding: utf-8 -*-
"""DS-DE-022 写库前独立闸：逐条核对「≥2 独立事实」「起点非造数」「不与既有段冲突」。

只读。输出 data/de022/prewrite_audit.json 与 data/de022/write_plan_exec.json。
不写生产库、不改历史证据文件。
"""
import datetime
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "de022"
DB = ROOT / "data" / "fusiontrader.db"
MIN_DATE = "2010-01-04"

plan = json.loads((D / "write_plan_final.json").read_text(encoding="utf-8"))
ev = json.loads((D / "per_item_evidence.json").read_text(encoding="utf-8"))
items = ev.get("items", ev.get("evidence", []))
by_n = {it["n"]: it for it in items}

conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
cur = conn.cursor()


def overlaps(r):
    e = r["end_date"] or "9999-12-31"
    return cur.execute(
        "SELECT start_date,end_date,status FROM stock_st_period WHERE code=? "
        "AND start_date<=? AND (end_date IS NULL OR end_date>=?)",
        (r["code"], e, r["start_date"])).fetchall()


def indep_facts(r):
    """解析 note 的 独立印证= 列表，返回事实名清单。"""
    m = re.search(r"独立印证=([^；;]*)", r["note"])
    if not m:
        return []
    return [x.strip() for x in re.split(r"[,，]", m.group(1)) if x.strip()]


rows = []
for r in plan["inserts"]:
    n = r.get("evidence_item")
    it = by_n.get(n, {})
    res = it.get("result", {})
    facts = indep_facts(r)
    ov = overlaps(r)
    flags = []
    if r["start_date"] == MIN_DATE:
        flags.append("start_is_window_boundary")
    if r.get("requires_pm_confirm"):
        flags.append("requires_pm_confirm")
    if len(facts) < 2:
        flags.append("lt2_independent_facts")
    if ov:
        flags.append("overlap_existing")
    # 起点是否等于证据给出的最终日期
    fd = res.get("final_date")
    if fd and fd != r["start_date"]:
        flags.append("start_ne_evidence_final_date")
    if fd is None and n != 21:
        flags.append("no_evidence_final_date")
    rows.append({
        "n": n, "code": r["code"], "start": r["start_date"], "end": r["end_date"],
        "status": r["status"], "basis": r["basis"], "ann": r["ann_date"],
        "evidence_final_date": fd,
        "verified_in_evidence": res.get("verified"),
        "independent_facts": facts, "n_facts": len(facts),
        "overlap_existing": ov[:4], "flags": flags,
        "decision_de020": it.get("decision_de020"),
        "probed_at": it.get("probed_at"),
        "row": r,
    })
conn.close()

# 可写 = 无任何阻断 flag（起点非窗口边界、非待 PM 裁定、≥2 独立事实、不与既有段冲突）
BLOCK = {"start_is_window_boundary", "requires_pm_confirm",
         "lt2_independent_facts", "overlap_existing", "start_ne_evidence_final_date"}
for x in rows:
    x["exec_decision"] = "insert" if not (set(x["flags"]) & BLOCK) else "hold_for_pm"
    x["block_reasons"] = sorted(set(x["flags"]) & BLOCK)

exec_rows = [x["row"] for x in rows if x["exec_decision"] == "insert"]
import collections
summary = {
    "audited_at": datetime.datetime.now().isoformat(timespec="seconds"),
    "plan_rows": len(rows),
    "exec_decision": dict(collections.Counter(x["exec_decision"] for x in rows)),
    "flag_counts": dict(collections.Counter(f for x in rows for f in x["flags"])),
    "by_target_class": dict(collections.Counter(x["decision_de020"] for x in rows)),
    "exec_by_target_class": dict(collections.Counter(
        x["decision_de020"] for x in rows if x["exec_decision"] == "insert")),
    "n_facts_distribution": dict(collections.Counter(x["n_facts"] for x in rows)),
    "db": "read-only; no write performed",
}
(D / "prewrite_audit.json").write_text(
    json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
    encoding="utf-8")

exec_plan = {
    "generated_at": summary["audited_at"],
    "source": "write_plan_final.json -> scripts/de022_prewrite_audit.py (red-line gate)",
    "basis_for_exclusion": "R1 禁造数 / DS-DE-022 派单 §3.3 至少两个独立事实 / §二 口径铁律 数据工程无权自行定性 / DS-DE-020 P-5 越窗条须 PM 裁定",
    "dry_run": True,
    "formal_db_written": False,
    "insert_rows": len(exec_rows),
    "held_rows": len(rows) - len(exec_rows),
    "inserts": exec_rows,
}
(D / "write_plan_exec.json").write_text(
    json.dumps(exec_plan, ensure_ascii=False, indent=2), encoding="utf-8")

print(json.dumps(summary, ensure_ascii=False, indent=2))
print("\n=== HOLD FOR PM ===")
for x in rows:
    if x["exec_decision"] == "hold_for_pm":
        print(f"  n={x['n']:3} {x['code']:11} {x['start']}~{str(x['end']):11} "
              f"facts={x['n_facts']} flags={','.join(x['block_reasons'])}")
