# -*- coding: utf-8 -*-
"""DS-DE-020 S2 · 按 DS-AR-015 口径清单补源取数（只读取数，不写库）。

五源顺序（用户/派单 §3.1）：CNINFO -> 新浪 -> 东财 -> 同花顺 -> 交易所公告
- CNINFO 必须 sdate/edate；主脊公告正文（PDF）载明「实施/撤销起始日」为第一手证据。
- 新浪曾用名：只有名称序列、无日期，仅用于状态类型旁证。
- 东财：当前风险警示板快照，仅证当前态，不回填历史。
- 同花顺：SL-009 既有渠道中无对应接口，按「禁另开调研」不自行造接口，如实登记。
- 交易所公告：深交所证券简称变更表（AR-011/S4 已实测既有渠道）提供确切变更日期，作交叉印证。

只写 data/cninfo_st/backfill_de020/ 新产物，绝不改 DS-DE-019 已有产物。
"""
import argparse
import datetime
import json
import pathlib
import re
import socket
import sys
import time
import urllib.parse

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/cninfo_st/backfill_de020"
CNINFO_URL = "https://www.cninfo.com.cn/new/fulltextSearch/full"
PDF_BASE = "https://static.cninfo.com.cn/"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cninfo.com.cn/"}
socket.setdefaulttimeout(20)


def log(*a):
    print(*a, flush=True)


def load_json(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def save_json(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def cninfo_probe(ann_date, title_key):
    """CNINFO 主脊窗口检索。参数必须 sdate/edate（AR-011 G1 判错处）。"""
    params = {
        "searchkey": "风险警示",
        "sdate": ann_date,
        "edate": ann_date,
        "isTitle": "true",
        "isfulltext": "false",
        "pageSize": 30,
        "pageNum": 1,
    }
    try:
        r = requests.get(CNINFO_URL, params=params, headers=HEADERS, timeout=20)
        d = r.json()
        anns = d.get("announcements") or []
        matched = [a for a in anns if title_key and title_key in (a.get("announcementTitle") or "")]
        return {"http": r.status_code, "params": params,
                "totalAnnouncement": d.get("totalAnnouncement"),
                "returned": len(anns), "matched": len(matched),
                "matched_items": [{"announcementId": a.get("announcementId"),
                                   "announcementTitle": a.get("announcementTitle"),
                                   "secCode": a.get("secCode"),
                                   "adjunctUrl": a.get("adjunctUrl")} for a in matched[:3]]}
    except Exception as e:
        return {"http": None, "params": params, "error": repr(e)}


DATE_RE = r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"


def to_iso(m):
    return f"{int(m[0]):04d}-{int(m[1]):02d}-{int(m[2]):02d}"


START_PATTERNS = [
    r"(?:撤销|取消)[^。；\n]{0,18}(?:风险警示|特别处理)[^。；\n]{0,12}起始日\s*[:：]\s*" + DATE_RE,
    r"(?:实施|实行|被实施|被实行)[^。；\n]{0,18}(?:风险警示|特别处理)[^。；\n]{0,12}起始日\s*[:：]\s*" + DATE_RE,
    r"起始日\s*[:：]\s*" + DATE_RE,
    r"自\s*" + DATE_RE + r"[^。；\n]{0,40}(?:开市起)?\s*(?:被实行|被实施|实行|实施|撤销|复牌并撤销)",
    r"(?:于|自)\s*" + DATE_RE + r"[^。；\n]{0,20}起\s*(?:被实行|被实施|实行|实施)[^。；\n]{0,10}(?:风险警示|特别处理)",
]
PRIOR_PATTERNS = [
    r"(?:公司)?股票于\s*" + DATE_RE + r"[^。；\n]{0,30}起被(?:实行|实施)[^。；\n]{0,12}(?:风险警示|特别处理)",
    r"(?:于|自)\s*" + DATE_RE + r"[^。；\n]{0,20}起(?:被|已)?(?:实行|实施)[^。；\n]{0,10}(?:风险警示|特别处理)",
]


def extract_effective_dates(text, ann_date):
    """只抽带明确语义的生效日；抽不到返回 None，绝不猜。

    客观判据（防误抽）：实际实施/撤销生效日必落在公告日之后 0~15 天内；
    早于公告日的日期只可能是公告回溯的「在先戴帽日」，归入 prior_implementation，
    绝不拿来当本次生效日（探针实测：宽泛正则会把 2011 年历史戴帽日误当 2012 年撤销生效日）。
    """
    t = re.sub(r"\s+", " ", text)
    ann = datetime.date.fromisoformat(ann_date)
    hi = ann + datetime.timedelta(days=15)

    def rel_of(iso):
        d = datetime.date.fromisoformat(iso)
        if d < ann:
            return "before_ann"
        return "after_ann" if d <= hi else "out_of_window"

    def frag(m):
        return t[max(0, m.start() - 30):m.end() + 30]

    explicit, semantic, priors, evidence = [], [], [], []

    # ① 最高可信：显式「…风险警示/特别处理…起始日：DATE」
    p1 = (r"(?:撤销|取消|实施|实行|被实施|被实行|叠加)?[^。；]{0,30}"
          r"(?:风险警示|特别处理)[^。；]{0,18}起始日\s*[:：]\s*" + DATE_RE)
    for m in re.finditer(p1, t):
        iso, rel = to_iso(m.groups()[-3:]), rel_of(to_iso(m.groups()[-3:]))
        if rel == "after_ann" and iso not in explicit:
            explicit.append(iso)
        evidence.append({"kind": "explicit_start", "date": iso, "relation": rel, "snippet": frag(m)})

    # ② 语义：「自/于 DATE …起 …撤销/被实施/实行…」（允许引号、逗号等公文修饰）
    #    已有 15 天窗口兜底，可放宽语义；但语义候选必须严格晚于公告日
    #    （排除「将于 ann_date 停牌 1 天，次日起实施」里被误当生效日的停牌日）。
    p2 = (r"(?:自|于)\s*" + DATE_RE +
          r"[^。；]{0,60}?起[^。；]{0,12}?(?:撤销|取消|被实行|被实施|实行|实施|复牌并撤销)"
          r"[^。；]{0,25}(?:风险警示|特别处理|警示)")
    for m in re.finditer(p2, t):
        iso, rel = to_iso(m.groups()[-3:]), rel_of(to_iso(m.groups()[-3:]))
        same_day = datetime.date.fromisoformat(iso) == ann
        if rel == "after_ann" and not same_day and iso not in semantic:
            semantic.append(iso)
        evidence.append({"kind": "semantic_start", "date": iso, "relation": rel,
                         "same_day_excluded": same_day, "snippet": frag(m)})

    # ③ 回溯：「股票于/自 DATE 起被实施…」→ 在先段起点（§2.2 用；PDF 抽取可能在词中插空格）
    p3 = (r"(?:公司)?股票(?:交易)?(?:于|自)\s*" + DATE_RE +
          r"[^。；]{0,40}起\s*被\s*(?:实行|实施)[^。；]{0,18}(?:风险警示|特别处理)")
    p3b = (r"(?:于|自)\s*" + DATE_RE +
           r"[^。；]{0,30}起\s*(?:实行|实施)[^。；]{0,18}(?:风险警示|特别处理)")
    for pat in (p3, p3b):
        for m in re.finditer(pat, t):
            iso, rel = to_iso(m.groups()[-3:]), rel_of(to_iso(m.groups()[-3:]))
            if rel == "before_ann" and iso not in priors:
                priors.append(iso)
            evidence.append({"kind": "prior_implementation", "date": iso, "relation": rel, "snippet": frag(m)})

    # ④ 沪市老公告写法：「停牌一天，DATE 复牌，简称由 ST… 变更为正常名」
    #    复牌日即摘帽/戴帽生效日；要求日期严格晚于公告日且上下文同时含复牌与简称变更。
    resumption = []
    for m in re.finditer(DATE_RE, t):
        iso = to_iso(m.groups()[-3:])
        d = datetime.date.fromisoformat(iso)
        if not (ann < d <= hi):
            continue
        ctx = t[max(0, m.start() - 70):m.end() + 130]
        if (any(k in ctx for k in ("复牌", "恢复交易", "开市起"))
                and any(k in ctx for k in ("简称", "变更为", "变成"))
                and any(k in ctx for k in ("ST", "风险警示", "特别处理"))):
            if iso not in resumption:
                resumption.append(iso)
            evidence.append({"kind": "resumption_date", "date": iso,
                             "relation": "after_ann", "snippet": ctx[:190]})

    # 优先级：显式「起始日」> 语义动词 > 复牌日（后者需上下文同时命中）
    if explicit:
        effective, kind = explicit, "explicit_start"
    elif semantic:
        effective, kind = semantic, "semantic_start"
    else:
        effective, kind = sorted(resumption), ("resumption_date" if resumption else None)
    return {"effective_start_date": effective[0] if effective else None,
            "effective_candidates": effective, "evidence_kind": kind,
            "prior_implementation_date": max(priors) if priors else None,
            "prior_candidates": priors,
            "filter_rule": "effective ∈ (ann_date, ann_date+15d]; prior < ann_date",
            "evidence": evidence[:16]}


def fetch_pdf_text(adjunct_url, cache_dir):
    if not adjunct_url:
        return {"ok": False, "reason": "no_adjunctUrl"}
    fn = re.sub(r"[^A-Za-z0-9._-]", "_", adjunct_url.split("/")[-1])
    p = cache_dir / fn
    try:
        if not p.exists():
            r = requests.get(PDF_BASE + adjunct_url, headers=HEADERS, timeout=25)
            if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                return {"ok": False, "reason": f"http={r.status_code} magic={r.content[:8]!r}"}
            p.write_bytes(r.content)
        from pypdf import PdfReader
        rd = PdfReader(str(p))
        text = "\n".join((pg.extract_text() or "") for pg in rd.pages)
        return {"ok": True, "pdf": fn, "bytes": p.stat().st_size,
                "pages": len(rd.pages), "chars": len(text), "text": text[:20000]}
    except Exception as e:
        return {"ok": False, "reason": repr(e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="0=全量；>0 只跑前 N 条（探针）")
    ap.add_argument("--skip-cninfo", action="store_true", help="跳过 CNINFO 在线检索（仅用基线+PDF）")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    pdf_dir = OUT / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    check = load_json(OUT / "checklist_parsed.json")
    baseline = load_json(ROOT / "data/cninfo_st/announcements_all.json")

    items = []
    for sid in ["2.1", "2.2"]:
        for r in check["sections"][sid]["rows"]:
            items.append({"section": sid, **r})
    items.append({"section": "2.3", "idx": 1, "code": "sz.000525",
                  "ann_date": "2024-12-17",
                  "title": "关于撤销退市风险警示及部分其他风险警示情形暨继续被实施其他风险警示暨停复牌安排的公告",
                  "note": "红阳在先段专项：允许五源补 2022-05-05 前 *ST 段起点；无源则维持 ST 并注明"})
    if args.limit:
        items = items[:args.limit]
    log(f"待补源条目: {len(items)}（§2.1 43 + §2.2 101 + §2.3 1 的全量/探针子集）")

    # 五源 · 新浪（按票去重，仅状态类型旁证）
    log("=== 五源 2/5 新浪曾用名（序列，无日期）===")
    import akshare as ak
    sina = {}
    codes = sorted({i["code"] for i in items})
    for code in codes:
        sym = code.split(".")[1]
        try:
            df = ak.stock_info_change_name(symbol=sym)
            names = [str(x) for x in df["name"].tolist()]
            sina[code] = {"status": "OK", "rows": len(names), "names": names,
                          "has_star_st": any("*" in n for n in names),
                          "has_st": any("ST" in n.upper() for n in names)}
        except Exception as e:
            sina[code] = {"status": "FAIL", "error": repr(e)}
    save_json("source_sina.json", {"probed_at": datetime.datetime.now().isoformat(timespec="seconds"),
                                   "coverage_note": "仅名称序列无日期；只证『曾戴帽/状态类型』，不能定生效日",
                                   "codes": sina})
    log(f"  新浪探测 {len(sina)} 票，全部有序列={sum(1 for v in sina.values() if v['status']=='OK')}")

    # 五源 · 东财（当前快照）
    log("=== 五源 3/5 东财当前风险警示板 ===")
    try:
        em = ak.stock_zh_a_st_em()
        em_set = set(em["代码"].astype(str).str.zfill(6))
        em_res = {"status": "OK", "rows": len(em),
                  "matched_codes": [c for c in codes if c.split(".")[1] in em_set],
                  "coverage_note": "当前快照，无历史日期；仅证目前是否 ST，不回填历史区间"}
    except Exception as e:
        em_res = {"status": "FAIL", "error": repr(e)}
    save_json("source_eastmoney.json", {"probed_at": datetime.datetime.now().isoformat(timespec="seconds"), **em_res})
    log("  东财:", em_res.get("status"), "rows", em_res.get("rows"))

    # 五源 · 同花顺（既有渠道登记）
    save_json("source_ths.json", {
        "probed_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "NO_EXISTING_CHANNEL",
        "note": "SL-009 既有渠道/AR-011 五源表中无同花顺独立接口；按派单 §3.1『禁另开调研』不自行造接口，如实登记，不据此判源不可用",
    })
    log("=== 五源 4/5 同花顺：无既有渠道，登记不造接口 ===")

    # 五源 · 交易所公告（深交所简称变更表）
    log("=== 五源 5/5 交易所公告（深交所简称变更表）===")
    try:
        sz = ak.stock_info_sz_change_name(symbol="简称变更")
        sz_res = {"status": "OK", "rows": len(sz), "columns": list(map(str, sz.columns)),
                  "coverage_note": "深交所证券简称变更（含确切变更日期）；沪市无对应既有渠道"}
        by_code = {}
        for c in codes:
            sym = c.split(".")[1]
            sub = sz[sz["证券代码"].astype(str).str.zfill(6) == sym]
            by_code[c] = sub.astype(str).to_dict("records")
        sz_res["by_code"] = by_code
    except Exception as e:
        sz_res = {"status": "FAIL", "error": repr(e)}
    save_json("source_exchange.json", {"probed_at": datetime.datetime.now().isoformat(timespec="seconds"), **sz_res})
    log("  交易所:", sz_res.get("status"), "rows", sz_res.get("rows"))

    # 五源 1/5 CNINFO 主脊：逐条 sdate/edate 检索 + 公告 PDF 正文
    log("=== 五源 1/5 CNINFO 主脊（sdate/edate + PDF 正文）===")
    records = []
    for n, it in enumerate(items, 1):
        code6 = it["code"].split(".")[1]
        ann = it["ann_date"]
        # 基线定位（DS-DE-019 已有产物，只读）
        key = re.sub(r"^[*A-Za-z]*", "", it["title"].split("：", 1)[0])[:8]
        base_hits = [b for b in baseline
                     if code6 in (b.get("secCode") or "").split(",") and b["ann_date"] == ann]
        if len(base_hits) > 1 and key:
            k2 = [b for b in base_hits if key in (b.get("announcementTitle") or "")]
            base_hits = k2 or base_hits
        base = base_hits[0] if base_hits else None
        rec = {"section": it["section"], "idx": it["idx"], "code": it["code"],
               "ann_date": ann, "title": it["title"],
               "six_values": it.get("six_values", ""), "verdict": it.get("verdict", ""),
               "baseline": ({"announcementId": base.get("announcementId"),
                             "announcementTitle": base.get("announcementTitle"),
                             "adjunctUrl": base.get("adjunctUrl"),
                             "secName": base.get("secName")} if base else None)}
        if not args.skip_cninfo:
            rec["cninfo_probe"] = cninfo_probe(ann, key or None)
            time.sleep(0.25)
        if base and base.get("adjunctUrl"):
            pdf = fetch_pdf_text(base["adjunctUrl"], pdf_dir)
            rec["pdf"] = {k: v for k, v in pdf.items() if k != "text"}
            if pdf.get("ok"):
                rec["pdf_evidence"] = extract_effective_dates(pdf["text"], ann)
                rec["raw_snippet"] = pdf["text"][:600]
        records.append(rec)
        if n % 10 == 0 or n == len(items):
            log(f"  进度 {n}/{len(items)}  有PDF证据={sum(1 for r in records if r.get('pdf_evidence',{}).get('evidence'))}")

    effective_n = sum(1 for r in records if r.get("pdf_evidence", {}).get("effective_start_date"))
    prior_n = sum(1 for r in records if r.get("pdf_evidence", {}).get("prior_implementation_date"))
    out = {"probed_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "source_order": ["CNINFO(sdate/edate)+公告正文", "新浪曾用名", "东财当前快照", "同花顺(无既有渠道)", "交易所公告(深交所简称变更表)"],
           "items": len(records), "with_effective_start": effective_n,
           "with_prior_implementation": prior_n, "records": records}
    save_json("source_evidence.json", out)
    log(f"DONE items={len(records)} 生效日证据={effective_n} 在先实施日证据={prior_n}")


if __name__ == "__main__":
    main()
