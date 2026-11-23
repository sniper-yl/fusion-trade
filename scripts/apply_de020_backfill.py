# -*- coding: utf-8 -*-
"""DS-DE-020 S3 · 按口径清单 + 五源证据合成补入区间，只碰 stock_st_period。

写入规则（严格、可机械验收）：
1. 只新增「库中原先没有覆盖」的区间行；不修改、不拆分任何既有行（零重叠、零破坏已验收数据）。
2. §2.1 真变更：仅当 status 为单一确定值(ST/*ST/normal) 且架构六值写 end=OPEN 且有客观生效日 → 新增 OPEN 行；
   其余（撤销/维持现状/继续实施/取决于既有段/叠加取最强）按架构「与既有 active 段合并、不新建冗余行」不新增，逐条登记。
3. §2.2 无起点：仅当公告正文载明「在先戴帽日」→ 新增闭区间 (prior, ann_date, ST)；无源可溯者不写行，按口径登记「此前状态未知」。
4. §2.3 红阳 / §2.4 非A股码 / §3 关闭 405 条：一律不写库。
5. 幂等：INSERT OR REPLACE，同 PK 且内容相同则跳过；重复执行不产生重复行。
6. 所有 source_tag 非空；status 限于既有七值枚举中的 ST/*ST/normal。

用法： --dry-run（只出 write_plan.json） / --db <path>（副本或生产）
"""
import argparse
import datetime
import json
import pathlib
import re
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/cninfo_st/backfill_de020"
DEFAULT_DB = ROOT / "data/fusiontrader.db"
VALID_STATUS = {"ST", "*ST", "normal"}
# SL-009：canonical ST 区间表须 2010 起逐日 as-of；交易日历起点 2010-01-04。
# 公告正文偶尔会回溯到 2006 年的戴帽日，写入会把 as-of 窗口向前扩展，属口径变更，本单不授权。
MIN_DATE = "2010-01-04"


def load(p):
    return json.loads((OUT / p).read_text(encoding="utf-8"))


def parse_status(six):
    m = re.search(r"status\s*=\s*([^;|]+)", six or "")
    return m.group(1).strip() if m else ""


def day_before(iso):
    return (datetime.date.fromisoformat(iso) - datetime.timedelta(days=1)).isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    args = ap.parse_args()

    ev = load("source_evidence.json")
    check = load("checklist_parsed.json")
    conn = sqlite3.connect(args.db)
    cur = conn.cursor()

    def overlaps(code, start, end):
        """既有段是否与 [start,end] 有交集（end=None 视为 OPEN）。"""
        sql = ("SELECT start_date,end_date,status FROM stock_st_period WHERE code=? "
               "AND start_date<=? AND (end_date IS NULL OR end_date>=?)")
        return cur.execute(sql, (code, end or "9999-12-31", start)).fetchall()

    def exact_exists(row):
        sql = ("SELECT end_date,basis,source_tag,ann_date,note FROM stock_st_period "
               "WHERE code=? AND start_date=? AND status=?")
        r = cur.execute(sql, (row["code"], row["start_date"], row["status"])).fetchone()
        if not r:
            return False
        return (r[0] == row["end_date"] and r[1] == row["basis"]
                and r[2] == row["source_tag"] and r[4] == row["note"])

    plan, inserts = [], []
    for rec in ev["records"]:
        sec, idx, code, ann = rec["section"], rec["idx"], rec["code"], rec["ann_date"]
        pe = rec.get("pdf_evidence") or {}
        eff = pe.get("effective_start_date")
        prior = pe.get("prior_implementation_date")
        six = rec.get("six_values", "")
        status_raw = parse_status(six)
        base = rec.get("baseline") or {}
        probe = rec.get("cninfo_probe") or {}
        evidence_kind = pe.get("evidence_kind")
        item = {"section": sec, "idx": idx, "code": code, "ann_date": ann,
                "title": rec["title"], "status_in_checklist": status_raw,
                "effective_start_date": eff, "prior_implementation_date": prior,
                "evidence_kind": evidence_kind,
                "cninfo_http": probe.get("http"), "cninfo_matched": probe.get("matched"),
                "cninfo_params": probe.get("params"),
                "announcementId": base.get("announcementId"),
                "adjunctUrl": base.get("adjunctUrl"),
                "evidence_snippets": [x["snippet"] for x in (pe.get("evidence") or [])[:3]]}

        row = None
        if sec == "2.2":
            if prior and status_raw in VALID_STATUS:
                row = {"code": code, "start_date": prior, "end_date": ann,
                       "status": status_raw, "basis": "five_source",
                       "source_tag": "cninfo_fulltext", "ann_date": ann,
                       "note": f"DS-DE-020 补源 §2.2：公告正文载明在先戴帽日 {prior}（{evidence_kind or 'cninfo_fulltext'}）；"
                               f"撤销公告 {ann} 闭区间；证据见 backfill_de020/source_evidence.json §2.2#{idx}"}
                item["reason"] = "公告正文载明在先戴帽日 → 补在先段闭区间"
            else:
                item["decision"] = "no_row_unknown_prior"
                item["reason"] = "五源未取得客观在先戴帽日 → 按口径 note『此前状态未知』，不伪造区间（不入库）"
        elif sec == "2.1":
            if (eff and status_raw in VALID_STATUS and "end=OPEN" in six):
                row = {"code": code, "start_date": eff, "end_date": None,
                       "status": status_raw, "basis": "cninfo_announcement",
                       "source_tag": "cninfo_fulltext", "ann_date": ann,
                       "note": f"DS-DE-020 补源 §2.1：公告载明生效日 {eff}（{evidence_kind}）；"
                               f"触发公告 {ann}；证据见 backfill_de020/source_evidence.json §2.1#{idx}"}
                item["reason"] = "明确实施/新增状态 + 客观生效日 → 补 OPEN 区间"
            elif status_raw not in VALID_STATUS:
                item["decision"] = "no_row_merge_with_existing"
                item["reason"] = (f"架构口径 status=『{status_raw}』（维持现状/取决于既有段/取最强/撤销类）"
                                  "→ 按『与既有 active 段合并、不新建冗余行』不新增；生效日证据已留痕")
            else:
                item["decision"] = "no_effective_date"
                item["reason"] = (f"status={status_raw} 明确，但公告属触发情形/事项类，正文未载明实施起始日，"
                                  "五源亦无历史日期能力 → 按口径不伪造区间（禁插值、禁当前 ST 回填）")
        else:  # 2.3
            item["decision"] = "no_row_by_rule"
            item["reason"] = "红阳专项：交易所简称变更表显示 2021-05-06 起为 ST、2024-09-19 才为 *ST → 无 2022-05-05 前 *ST 段证据，维持既有 ST 段不伪造"

        if row:
            if row["start_date"] < MIN_DATE:
                item["decision"] = "out_of_asof_window"
                item["reason"] = (f"公告回溯的在先戴帽日 {row['start_date']} 早于本库 as-of 窗口 {MIN_DATE}；"
                                  "写入会向前扩展覆盖口径，本单未获授权 → 不写，提请 PM 裁定")
            else:
                ov = overlaps(code, row["start_date"], row["end_date"])
                if ov:
                    item["decision"] = "already_covered"
                    item["reason"] = f"库中已有覆盖区间 {ov[:3]} → 按『不新建冗余行』不补"
                elif exact_exists(row):
                    item["decision"] = "idempotent_skip"
                    item["reason"] = "同 PK 且内容全等 → 幂等跳过"
                else:
                    item["decision"] = "insert"
                    item["row"] = row
                    inserts.append(row)
        plan.append(item)

    # 关闭类 / 剔除类：仅登记，不写库
    closed = {sid: check["sections"][sid]["parsed"] for sid in ["3.1", "3.2", "3.3", "3.4"]}
    excluded = [r["raw_code"] for r in check["sections"]["2.4"]["rows"]]
    conn_read = sqlite3.connect("file:" + DEFAULT_DB.as_posix() + "?mode=ro", uri=True)
    excl_in_db = conn_read.execute(
        "SELECT COUNT(*) FROM stock_st_period WHERE substr(code,4) IN (%s)" % ",".join("?" * len(excluded)),
        excluded).fetchone()[0]
    conn_read.close()

    summary = {
        "planned_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "db": args.db, "dry_run": args.dry_run,
        "items_total": len(plan),
        "decisions": {d: sum(1 for p in plan if p["decision"] == d)
                      for d in sorted({p["decision"] for p in plan})},
        "insert_rows": len(inserts),
        "closed_groups": closed, "closed_total": sum(closed.values()),
        "excluded_non_a_share": len(excluded), "excluded_codes_in_db": excl_in_db,
        "write_scope": "only stock_st_period; no UPDATE/DELETE on existing rows",
    }
    (OUT / "write_plan.json").write_text(
        json.dumps({"summary": summary, "items": plan, "inserts": inserts},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)

    if args.dry_run:
        print("DRY-RUN：未写库，仅生成 write_plan.json", flush=True)
        conn.close()
        return

    for r in inserts:
        cur.execute(
            "INSERT OR REPLACE INTO stock_st_period"
            "(code,start_date,end_date,status,basis,source_tag,ann_date,note) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
             r["source_tag"], r["ann_date"], r["note"]))
    conn.commit()
    n = cur.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    print(f"WROTE {len(inserts)} rows; stock_st_period now {n} rows", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
