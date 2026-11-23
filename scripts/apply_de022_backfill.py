# -*- coding: utf-8 -*-
"""DS-DE-022 S3 · 按最终取证计划补入 stock_st_period（只碰该表，不改/不删既有行）。

规则（可机械验收）：
  1. 默认只读 data/de022/write_plan_exec.json（经 de022_prewrite_audit.py 红线闸过滤后的计划）；
     每行校验 as-of 窗口、status 枚举、source_tag 非空、日期先后。
  2. 与既有区间重叠 → 跳过（不新建冗余行，口径补丁 §一）。
  3. 同主键已存在 → 跳过（幂等，不覆盖既有行）；使用 INSERT 而非 REPLACE。
  4. 只 INSERT，不 UPDATE / DELETE / ALTER。
  5. 二次红线闸：起点恰为窗口边界 MIN_DATE 或带 requires_pm_confirm 的行一律拒绝写入
     （R1 禁造数 / 数据工程无权自行定性，须 PM 裁定）。

用法: python scripts/apply_de022_backfill.py --db <path> [--dry-run] [--tag <name>] [--plan <path>]
"""
import argparse
import datetime
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PLAN = ROOT / "data" / "de022" / "write_plan_exec.json"
OUT = ROOT / "data" / "de022"
DEFAULT_DB = ROOT / "data" / "fusiontrader.db"
MIN_DATE = "2010-01-04"
VALID_STATUS = {"ST", "*ST"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--tag", default="apply")
    ap.add_argument("--plan", default=str(DEFAULT_PLAN))
    args = ap.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    rows = plan["inserts"]
    conn = sqlite3.connect(args.db)
    cur = conn.cursor()
    before = cur.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]

    decisions, inserts = [], []
    for r in rows:
        item = {"code": r["code"], "start_date": r["start_date"], "status": r["status"]}
        # 校验
        if r["start_date"] < MIN_DATE:
            item["decision"] = "reject_before_asof_window"
        elif r["start_date"] == MIN_DATE or r.get("requires_pm_confirm"):
            # 红线闸：窗口边界不是真实戴帽日，写入即造数；待 PM 裁定的行不得自行入库
            item["decision"] = "reject_window_boundary_or_pending_pm"
        elif r["status"] not in VALID_STATUS:
            item["decision"] = "reject_bad_status"
        elif not r.get("source_tag"):
            item["decision"] = "reject_empty_source_tag"
        elif r["end_date"] and r["end_date"] < r["start_date"]:
            item["decision"] = "reject_bad_date_order"
        else:
            ov = cur.execute(
                "SELECT start_date,end_date,status FROM stock_st_period WHERE code=? "
                "AND start_date<=? AND (end_date IS NULL OR end_date>=?)",
                (r["code"], r["end_date"] or "9999-12-31", r["start_date"])).fetchall()
            pk = cur.execute(
                "SELECT 1 FROM stock_st_period WHERE code=? AND start_date=? AND status=?",
                (r["code"], r["start_date"], r["status"])).fetchone()
            if pk:
                item["decision"] = "idempotent_skip_pk_exists"
            elif ov:
                item["decision"] = "skip_overlap_with_existing"
                item["overlap"] = ov[:3]
            else:
                item["decision"] = "insert"
                inserts.append(r)
        decisions.append(item)

    if args.dry_run:
        after = before
    else:
        for r in inserts:
            cur.execute(
                "INSERT INTO stock_st_period"
                "(code,start_date,end_date,status,basis,source_tag,ann_date,note) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
                 r["source_tag"], r["ann_date"], r["note"]))
        conn.commit()
        after = cur.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    conn.close()

    result = {
        "at": datetime.datetime.now().isoformat(timespec="seconds"),
        "db": args.db, "dry_run": args.dry_run, "plan": args.plan,
        "plan_rows": len(rows), "insert_rows": len(inserts),
        "rows_before": before, "rows_after": after,
        "decisions": {k: sum(1 for x in decisions if x["decision"] == k)
                      for k in sorted({x["decision"] for x in decisions})},
        "decision_detail": decisions,
        "write_scope": "only INSERT on stock_st_period; no UPDATE/DELETE/ALTER",
    }
    (OUT / f"apply_result_{args.tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("db", "dry_run", "plan", "plan_rows", "insert_rows", "rows_before",
                       "rows_after", "decisions")}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
