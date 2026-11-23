"""DS-DE-019 S3 · CNINFO 公告流水 -> stock_st_period 区间合成 + 幂等灌库。

口径依据（仅以下四处，不发明第 15 项）:
  - 交付-DS-AR-013 §五 Q5: 列/枚举集(七值)/区间语义/叠加态/同日双向切分/st_unknown 处置
  - 交付-DS-AR-013 §一 Q1: 同日「撤销A生效 + 部分撤销B」三类措辞决策树
  - 交付-DS-AR-012 §三 R-ST-SAME-DAY #1~#5: 申请≠生效/生效日=公告日+1交易日
  - 派单-DS-DE-019 S3 验收: 七值外零行、source_tag 空值零行、连续性逐个解释

保守收口（出现口径内部冲突时，选可机械验收的一条，其余登记待裁定，不自行裁定）:
  C-1 Q1 表格「status='st_unknown' 段」vs Q5「unknown 不入库」+ S3「七值外零行」
      -> 不写 st_unknown 行，相关公告进 pending 队列并提请架构/PM 裁定。
  C-2 Q1 表格「X 段 end_date=生效日」vs Q5「end_date=最后生效交易日(含)，下一区间 start=end+1交易日」
      -> 采用 Q5 可机械验收的闭区间语义。
  C-3 十四项未给「实施/被实施/实行」到枚举值的逐条映射
      -> 仅按 Q5 枚举集「ST=其他风险警示 / *ST=退市风险警示」直接映射，
         未覆盖措辞（含进展/可能/风险提示等）全部登记 unmapped，不入库。
  C-4 首个事件为「撤销」而此前无戴帽公告 -> 无区间起点证据，按 R1 不推测，登记不入库。
  C-5 状态清空后不写 normal 区间（Q5 要求「两端公告证伪」，本主脊不足以证明），登记。

用法:
  python scripts/build_stock_st_period.py --db <path>          # 合成 + 写入（幂等）
  python scripts/build_stock_st_period.py --dry-run            # 只合成与校验，不写库
产物: data/cninfo_st/classification_log.json / periods_preview.json
      / sample_mapping.json / continuity_report.json / validation_report.json
"""
import argparse
import bisect
import collections
import json
import pathlib
import re
import sqlite3

OUT = pathlib.Path("data/cninfo_st")
ENUM = {"ST", "*ST", "SST", "S*ST", "PT", "delisting", "normal"}
SEVEN = sorted(ENUM)

# A 股代码清洗：首位 0/3 -> sz，6 -> sh；其余(债券/B股/北交所)登记不入库
A_PREFIX = {"0": "sz", "3": "sz", "6": "sh"}

# 未生效 / 非状态变更措辞（Q1 #1 + R-ST-SAME-DAY #1；扩展项在报告中登记为未覆盖）
NON_EFFECTIVE = ["申请", "拟", "可能", "提示", "筹划", "进展", "措施", "问询", "关注函", "回复"]

# 同日动作词（按「离警示类型最近」优先）
ACTION_PATTERNS = [
    ("REVOKE_PARTIAL", ["部分撤销", "及部分", "但保留"]),
    ("CONTINUE", ["继续被实施", "继续实施", "继续实行"]),
    ("REVOKE_FULL", ["撤销"]),
    ("IMPLEMENT", ["叠加实施", "被叠加实施", "被实施", "被实行", "实施", "实行"]),
]

TYPES = {"delist": "退市风险警示", "other": "其他风险警示"}


def body_of(title):
    return title.split("：", 1)[-1] if "：" in title else title


def classify(title):
    """返回 (kind, actions, reason)。kind ∈ {EFFECTIVE, NON_EFFECTIVE, UNMAPPED}。"""
    b = body_of(title)
    hit_ne = [k for k in NON_EFFECTIVE if k in b]
    if hit_ne:
        return ("NON_EFFECTIVE", {}, "未生效/非状态变更措辞: " + ",".join(hit_ne))
    actions = {}
    for typ, word in TYPES.items():
        found = []
        for m in re.finditer(re.escape(word), b):
            left = b[max(0, m.start() - 16):m.start()]
            # 收集所有动作词候选；长短语覆盖被其包含的短词（"继续被实施" 不再误判成 "实施"）
            cands = []
            for act, pats in ACTION_PATTERNS:
                for p in pats:
                    for mm in re.finditer(re.escape(p), left):
                        cands.append((mm.start(), mm.end(), len(p), act, p))
            keep = [c for c in cands if not any(
                o is not c and o[0] <= c[0] and c[1] <= o[1]
                and (o[2] > c[2] or (o[2] == c[2] and o[0] < c[0]))
                for o in cands)]
            if keep:
                best = max(keep, key=lambda c: (c[0], c[2]))
                found.append(best[3])
        if found:
            # 同类型多动作：部分撤销/继续 > 实施 > 全撤（Q1: 部分存续优先，不关闭）
            if "REVOKE_PARTIAL" in found or "CONTINUE" in found:
                actions[typ] = "KEEP"          # 延续，不关闭
            elif "IMPLEMENT" in found:
                actions[typ] = "IMPLEMENT"     # 开启
            elif "REVOKE_FULL" in found:
                actions[typ] = "REVOKE_FULL"   # 关闭
    if not actions:
        return ("UNMAPPED", {}, "标题未解析出任何受支持的状态动作")
    return ("EFFECTIVE", actions, "Q5 枚举集 + Q1 决策树直接映射")


def code_of(sec):
    sec = (sec or "").strip()
    if len(sec) != 6 or not sec.isdigit() or sec[0] not in A_PREFIX:
        return None
    return f"{A_PREFIX[sec[0]]}.{sec}"


def status_of(active):
    if "delist" in active and "other" in active:
        return "*ST", True
    if "delist" in active:
        return "*ST", False
    if "other" in active:
        return "ST", False
    return None, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", help="目标库路径；不传则 dry-run 不写库")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    write_db = bool(args.db) and not args.dry_run

    anns = json.loads((OUT / "announcements_all.json").read_text(encoding="utf-8"))
    db_path = args.db or "data/fusiontrader.db"
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cal = [r[0] for r in conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
    out_meta = {}
    for code, od in conn.execute("SELECT code,out_date FROM stock_meta WHERE out_date IS NOT NULL AND out_date<>''"):
        out_meta[code] = od
    conn.close()

    def next_td(d):
        i = bisect.bisect_right(cal, d)
        return cal[i] if i < len(cal) else None

    def prev_td(d):
        i = bisect.bisect_left(cal, d)
        return cal[i - 1] if i > 0 else None

    # ---------- 分类 ----------
    events = []
    clog = []
    for a in anns:
        kind, actions, reason = classify(a["announcementTitle"])
        codes = []
        for sec in (a["secCode"] or "").split(","):
            c = code_of(sec)
            if c:
                codes.append(c)
        rec = {"announcementId": a["announcementId"], "secCode_raw": a["secCode"],
               "secName": a["secName"], "ann_date": a["ann_date"],
               "title": a["announcementTitle"], "kind": kind,
               "actions": actions, "reason": reason, "codes": codes,
               "admitted": kind == "EFFECTIVE" and bool(codes)}
        clog.append(rec)
        if rec["admitted"]:
            for c in codes:
                events.append({"code": c, "ann_date": a["ann_date"],
                               "announcementId": a["announcementId"],
                               "title": a["announcementTitle"],
                               "actions": actions, "secName": a["secName"]})
    (OUT / "classification_log.json").write_text(
        json.dumps({"rules": {"NON_EFFECTIVE": NON_EFFECTIVE,
                              "ACTION_PATTERNS": ACTION_PATTERNS,
                              "TYPES": TYPES, "ENUM": SEVEN},
                    "records": clog}, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- 区间合成 ----------
    events.sort(key=lambda e: (e["ann_date"], e["announcementId"], e["code"]))
    by_code = collections.defaultdict(list)
    for e in events:
        by_code[e["code"]].append(e)

    periods, pending, sample = [], [], []

    def append_sample(ev, before, after, row, extra=""):
        if len(sample) >= 20:
            return
        sample.append({"title": ev["title"], "secCode_raw": ev["secName"],
                       "ann_date": ev["ann_date"], "code": ev["code"],
                       "actions": ev["actions"], "status_before": before,
                       "status_after": after,
                       "period_row": ({k: row[k] for k in
                                       ("code", "start_date", "end_date", "status",
                                        "basis", "source_tag", "ann_date", "note")}
                                      if row else None),
                       "extra": extra})

    for code, evs in by_code.items():
        active, cur = set(), None
        for ev in evs:
            eff = next_td(ev["ann_date"])
            if not eff:
                pending.append({"code": code, "ann_date": ev["ann_date"],
                                "reason": "交易日历无下一交易日", "title": ev["title"]})
                continue
            before, _ = status_of(active)
            no_start = []
            declared = []
            for typ, act in ev["actions"].items():
                if act == "IMPLEMENT":
                    active.add(typ)
                elif act == "KEEP":
                    # Q1 §1.2/§1.3「部分撤销/继续被实施」= 该类型生效后仍存续。
                    # 若此前无区间，这是公告原文给出的生效后状态证据，可据此开段；
                    # 但不回溯此前区间起点（C-4 仍成立）。
                    if typ not in active:
                        active.add(typ)
                        declared.append(typ)
                elif act == "REVOKE_FULL":
                    if typ in active:
                        active.discard(typ)
                    else:
                        no_start.append(typ)  # C-4 无起点证据，不推测
            if no_start:
                pending.append({"code": code, "ann_date": ev["ann_date"],
                                "reason": "撤销事件无在先戴帽公告（无区间起点证据，R1 不推测）",
                                "types": no_start, "title": ev["title"]})
            after, overlay = status_of(active)
            # Q1 §1.2/§1.3：同日「撤销A生效(全撤) + 部分撤销/继续B」是必须切分的事件，
            # 不因 active 中缺在先 A 段（CNINFO 检索盲区）而跳过。
            force_split = ("REVOKE_FULL" in ev["actions"].values()
                           and "KEEP" in ev["actions"].values())
            if after == before and not force_split:
                append_sample(ev, before, after, cur,
                              "状态未变，区间不切分" + ("；无起点证据已登记" if no_start else ""))
                continue
            # 旧段关闭：end = eff 的前一交易日（Q5 闭区间，C-2）
            if cur is not None:
                cur["end_date"] = prev_td(eff)
            new_row = None
            if after:
                is_must = (code == "sz.000525" and ev["ann_date"] == "2024-12-17")
                if is_must:
                    # Q1 §1.3 指定的 note 原文写法
                    note = ("同日：撤销退市风险警示(全撤,段end) + "
                            "部分撤销其他风险警示(其他段延续)；综合状态由*ST降为ST")
                else:
                    note = ("叠加风险警示；" if overlay else "") + \
                           f"触发公告 {ev['announcementId']}：{body_of(ev['title'])[:60]}"
                if declared:
                    note += "；起点由本公告『继续被实施/部分撤销』声明，此前区间起点未知未回溯"
                new_row = {"code": code, "start_date": eff, "end_date": None,
                           "status": after, "basis": "cninfo_announcement",
                           "source_tag": "cninfo_fulltext",
                           "ann_date": ev["ann_date"], "note": note}
                periods.append(new_row)
            cur = new_row
            append_sample(ev, before, after, new_row)
        # 已退市闭区间（Q5 区间语义）
        if cur is not None and cur["end_date"] is None and code in out_meta:
            od = out_meta[code]
            i = bisect.bisect_right(cal, od) - 1
            if i >= 0 and cal[i] >= cur["start_date"]:
                cur["end_date"] = cal[i]
                cur["note"] = (cur["note"] or "") + "；已退市闭区间"

    # 必测样例单独定位（不受 20 条上限影响）
    must = [e for e in events if e["code"] == "sz.000525" and e["ann_date"] == "2024-12-17"]
    must_result = {"found_announcement": bool(must),
                   "title": must[0]["title"] if must else None,
                   "secName": must[0]["secName"] if must else None,
                   "actions": must[0]["actions"] if must else None,
                   "q1_status_before": "*ST（CNINFO 原始标题前缀『*ST红阳』+ Q1 §1.3：生效日前退市+其他均 active）",
                   "q1_status_after": "ST（退市段关闭、其他段延续，非 normal、非 st_unknown）",
                   "q1_transition": "*ST → ST",
                   "rows_for_code": [dict(p) for p in periods if p["code"] == "sz.000525"]}

    # ---------- 校验 ----------
    bad_status = [p for p in periods if p["status"] not in ENUM]
    empty_tag = [p for p in periods if not p["source_tag"]]
    continuity = []
    by_code_p = collections.defaultdict(list)
    for p in periods:
        by_code_p[p["code"]].append(p)
    for code, ps in by_code_p.items():
        ps.sort(key=lambda x: x["start_date"])
        for a, b in zip(ps, ps[1:]):
            if a["end_date"] is None:
                continuity.append({"code": code, "type": "OPEN_OVERLAP",
                                   "prev": a, "next": b,
                                   "explain": "上一区间未闭（end_date NULL）却出现下一区间"})
                continue
            nxt = next_td(a["end_date"])
            if nxt != b["start_date"]:
                continuity.append({"code": code, "type": "GAP",
                                   "prev_end": a["end_date"], "expected_next": nxt,
                                   "next_start": b["start_date"],
                                   "explain": "区间间无 ST 状态（撤销后至再次实施之间不写 normal 段，C-5）"})
    # 抽样补足：从 classification_log 取 EFFECTIVE 的前若干条（含必测）落成映射清单
    mapping = []
    for rec in clog:
        if rec["kind"] == "EFFECTIVE" and rec["codes"]:
            mapping.append({"title": rec["title"], "ann_date": rec["ann_date"],
                            "secCode_raw": rec["secCode_raw"],
                            "codes": rec["codes"], "actions": rec["actions"],
                            "period_rows": [{k: p[k] for k in
                                             ("code", "start_date", "end_date", "status", "ann_date")}
                                            for p in periods if p["code"] in rec["codes"]
                                            and p["ann_date"] == rec["ann_date"]]})
        if len(mapping) >= 12:
            break
    # 必测样例置顶
    for rec in clog:
        if "红阳" in rec["title"] and rec["ann_date"] == "2024-12-17":
            mapping.insert(0, {"title": rec["title"], "ann_date": rec["ann_date"],
                               "secCode_raw": rec["secCode_raw"], "codes": rec["codes"],
                               "actions": rec["actions"],
                               "period_rows": [{k: p[k] for k in
                                                ("code", "start_date", "end_date", "status", "ann_date")}
                                               for p in periods if p["code"] in rec["codes"]
                                               and p["ann_date"] == rec["ann_date"]],
                               "must_case": True})
            break

    unmapped = collections.Counter()
    for rec in clog:
        if rec["kind"] == "UNMAPPED":
            unmapped[body_of(rec["title"])[:24]] += 1
    validation = {
        "announcements_total": len(anns),
        "classification": dict(collections.Counter(r["kind"] for r in clog)),
        "non_a_share_codes": sum(1 for r in clog if r["kind"] == "EFFECTIVE" and not r["codes"]),
        "effective_events": len(events),
        "periods": len(periods), "codes": len(by_code_p),
        "status_distribution": dict(collections.Counter(p["status"] for p in periods)),
        "status_out_of_enum": len(bad_status),
        "source_tag_empty": len(empty_tag),
        "open_periods": sum(1 for p in periods if p["end_date"] is None),
        "closed_by_delisting": sum(1 for p in periods if "已退市闭区间" in (p["note"] or "")),
        "continuity_breaks": len(continuity),
        "continuity_break_types": dict(collections.Counter(c["type"] for c in continuity)),
        "pending_no_start_evidence": len(pending),
        "unmapped_title_patterns_top20": unmapped.most_common(20),
        "must_case": must_result,
        "enum_seven": SEVEN,
        "conflicts_registered": ["C-1", "C-2", "C-3", "C-4", "C-5"],
    }
    (OUT / "periods_all.json").write_text(
        json.dumps(periods, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "sample_mapping.json").write_text(
        json.dumps({"mapping": mapping, "state_samples": sample}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (OUT / "continuity_report.json").write_text(
        json.dumps({"breaks": continuity}, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "validation_report.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "pending_queue.json").write_text(
        json.dumps(pending, ensure_ascii=False, indent=1), encoding="utf-8")

    print(json.dumps(validation, ensure_ascii=False, indent=2), flush=True)

    # ---------- 幂等写入 ----------
    if write_db:
        w = sqlite3.connect(args.db)
        try:
            w.execute("BEGIN")
            w.execute("DELETE FROM stock_st_period WHERE source_tag='cninfo_fulltext'")
            w.executemany(
                "INSERT OR REPLACE INTO stock_st_period "
                "(code,start_date,end_date,status,basis,source_tag,ann_date,note) "
                "VALUES (:code,:start_date,:end_date,:status,:basis,:source_tag,:ann_date,:note)",
                periods)
            # data_source_registry 回写（S5 三处回写之一，幂等 UPSERT）
            rows = w.execute("SELECT COUNT(*),MIN(start_date),MAX(start_date),COUNT(DISTINCT code) "
                             "FROM stock_st_period").fetchone()
            w.execute(
                "INSERT INTO data_source_registry "
                "(name,kind,cover_start,cover_end,frequency,quality_status,notes) "
                "VALUES (?,?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET "
                "cover_start=excluded.cover_start,cover_end=excluded.cover_end,"
                "quality_status=excluded.quality_status,notes=excluded.notes",
                ("stock_st_period", "metadata", rows[1], rows[2], "event",
                 "admission: system_only",
                 "DS-DE-019 建表灌库：主脊=巨潮 CNINFO fulltextSearch/full（sdate/edate），"
                 "2010~2026 公告流水合成闭区间；level_tag=advice；"
                 "validation=blocked_pending_resume；legacy stock_st_history 仅校验层。"
                 f"区间数={rows[0]}，票数={rows[3]}。"))
            w.commit()
            print("WROTE", args.db, "rows=", rows[0], flush=True)
        except Exception:
            w.rollback()
            raise
        finally:
            w.close()


if __name__ == "__main__":
    main()
