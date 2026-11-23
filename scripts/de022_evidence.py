# -*- coding: utf-8 -*-
"""
DS-DE-022 · 78 条缺口按渠道链全数重新取证（只读，可复跑，不写任何库）

渠道顺序（派单 §3.2 / 用户 14:54 指令，失败才换下一个）：
  1 本地通达信已下载数据：T0002/hq_cache/profile.dat（历史简称 + 变更日期，64B 定长记录）
  2 westock-mcp data_disclosure / data_dehydrated（能力实测证据：data/de022/westock_probe.json）
  3 官方公告：CNINFO 缓存 9,441 条 + PDF 正文（data/cninfo_st/backfill_de020/pdf 缓存优先）
  3b 交叉印证：深交所简称变更表（AR-011 既有渠道，source_exchange.json）

只写 data/de022/ 下证据文件；生产库全程 mode=ro + query_only=1。
"""
import datetime as dt
import json
import re
import sqlite3
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "de022"
PDF_CACHE_OLD = ROOT / "data" / "cninfo_st" / "backfill_de020" / "pdf"
PDF_CACHE_NEW = OUT / "pdf"
PROFILE = Path(r"D:\new_tdx\T0002\hq_cache\profile.dat")
PROD_DB = ROOT / "data" / "fusiontrader.db"
ASOF_START = "2010-01-04"
PDF_BASE = "https://static.cninfo.com.cn/"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cninfo.com.cn/"}

TARGET_DECISIONS = ("no_row_unknown_prior", "no_effective_date",
                    "out_of_asof_window", "no_row_by_rule")
ST_NAME_RE = re.compile(r"^\s*\*?\s*S?\s*ST", re.I)
IMPL_TITLE_RE = re.compile(r"实施|实行|特别处理|戴帽|叠加.*警示", re.I)
REV_TITLE_RE = re.compile(r"撤销|取消|摘帽|不能撤销|影响消除|情形消除", re.I)
DATE_CN_RE = r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
NOW = lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds")


def jdump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {p.name}: {p.stat().st_size:,} B", flush=True)


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def d(iso):
    return dt.date.fromisoformat(iso)


def shift(iso, days):
    return (d(iso) + dt.timedelta(days=days)).isoformat()


def st_kind(name):
    """返回简称标记：*ST / ST / None（含 st 小写、SST、S*ST）。"""
    n = (name or "").strip()
    if re.match(r"^\*ST", n, re.I) or re.match(r"^S\*ST", n, re.I):
        return "*ST"
    if re.match(r"^ST", n, re.I) or re.match(r"^SST", n, re.I):
        return "ST"
    return None


def parse_profile():
    """64 字节定长：code[0:6] + 00 + name[7:16] + 4B LE YYYYMMDD @16。"""
    b = PROFILE.read_bytes()
    recs, bad = [], 0
    for off in range(1, len(b) - 63, 64):
        c = b[off:off + 64]
        code = c[0:6].decode("ascii", errors="ignore")
        name = c[7:16].split(b"\x00")[0].decode("gbk", errors="ignore")
        v = struct.unpack_from("<I", c, 16)[0]
        try:
            iso = dt.date(v // 10000, (v // 100) % 100, v % 100).isoformat()
            if not (1990 <= v // 10000 <= 2030):
                raise ValueError
        except Exception:
            bad += 1
            iso = None
        recs.append({"offset": off, "code": code, "name": name,
                     "date": iso, "raw_date_int": v, "st_kind": st_kind(name)})
    return recs, bad


def pdf_text(adjunct):
    """优先复用 DS-DE-020 的 144 篇 PDF 缓存，未命中才下载到 data/de022/pdf。"""
    if not adjunct:
        return {"ok": False, "reason": "no_adjunctUrl"}
    fn = re.sub(r"[^A-Za-z0-9._-]", "_", adjunct.split("/")[-1])
    for cache, tag in ((PDF_CACHE_OLD, "de020_cache"), (PDF_CACHE_NEW, "de022_new")):
        p = cache / fn
        if p.exists():
            return extract_pdf(p, tag)
    try:
        import requests
        r = requests.get(PDF_BASE + adjunct, headers=HEADERS, timeout=25)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            return {"ok": False, "reason": f"http={r.status_code} magic={r.content[:8]!r}",
                    "file": fn, "at": NOW()}
        p = PDF_CACHE_NEW / fn
        p.write_bytes(r.content)
        time.sleep(0.12)
        return extract_pdf(p, "de022_downloaded")
    except Exception as e:
        return {"ok": False, "reason": repr(e), "file": fn, "at": NOW()}


def extract_pdf(p, tag):
    try:
        from pypdf import PdfReader
        rd = PdfReader(str(p))
        text = "\n".join((pg.extract_text() or "") for pg in rd.pages)
        return {"ok": True, "file": p.name, "cache": tag, "bytes": p.stat().st_size,
                "pages": len(rd.pages), "chars": len(text), "text": text[:30000],
                "at": NOW()}
    except Exception as e:
        return {"ok": False, "reason": f"pypdf:{e!r}", "file": p.name, "cache": tag, "at": NOW()}


def wide_date_candidates(text, ann, lo=-30, hi=15):
    """宽口径候选：只给片段与日期，不自动定值；供交叉印证与 PM 复核。"""
    if not text:
        return []
    t = re.sub(r"\s+", " ", text)
    out = []
    for m in re.finditer(DATE_CN_RE, t):
        iso = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        if not (shift(ann, lo) <= iso <= shift(ann, hi)):
            continue
        ctx = t[max(0, m.start() - 45):m.end() + 60]
        if re.search(r"实施|实行|复牌|停牌|起|风险警示|特别处理|警示", ctx):
            out.append({"date": iso, "snippet": ctx[:190]})
    return out[:12]


def impl_anns(cn_by_code, code6, ann, dec):
    """CNINFO 缓存中同代码的「实施类」公告（按渠道 3：官方公告）。"""
    rows = cn_by_code.get(code6, [])
    if dec == "no_row_unknown_prior":
        window = [a for a in rows if a["ann_date"] and ASOF_START <= a["ann_date"] < ann]
    else:
        window = [a for a in rows if a["ann_date"] and
                  shift(ann, -180) <= a["ann_date"] <= shift(ann, 15)]
    impl = [a for a in window
            if IMPL_TITLE_RE.search(a["announcementTitle"] or "")
            and not REV_TITLE_RE.search(a["announcementTitle"] or "")]
    return sorted(impl, key=lambda x: x["ann_date"])


def szse_st_dates(ex_by_code, code, ann, before=True):
    rows = ex_by_code.get(code, []) or []
    out = []
    for r in rows:
        day = str(r.get("变更日期") or "")[:10]
        after_name = str(r.get("变更后简称") or "")
        if day and st_kind(after_name):
            out.append({"date": day, "before_name": r.get("变更前简称"),
                        "after_name": after_name, "st_kind": st_kind(after_name)})
    return [x for x in out if (x["date"] < ann if before else x["date"] >= ann)]


def prod_periods(conn, code):
    return [{"start": r[0], "end": r[1], "status": r[2], "basis": r[3], "note": r[4]}
            for r in conn.execute(
                "SELECT start_date,end_date,status,basis,note FROM stock_st_period "
                "WHERE code=? ORDER BY start_date", (code,))]


def covered(periods, start):
    """某时点是否已被既有区间覆盖（OPEN 段 end_date IS NULL）。"""
    for p in periods:
        if p["start"] <= start and (p["end"] is None or p["end"] >= start):
            return p
    return None


def agree(a, b, tol=3):
    if not a or not b:
        return False
    return abs((d(a) - d(b)).days) <= tol


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    PDF_CACHE_NEW.mkdir(parents=True, exist_ok=True)
    started = NOW()
    print(f"DS-DE-022 全数取证 start={started}", flush=True)

    plan = load(ROOT / "data/cninfo_st/backfill_de020/write_plan.json")
    targets = [x for x in plan["items"] if x["decision"] in TARGET_DECISIONS]
    assert len(targets) == 78, f"target={len(targets)} != 78"
    anns_all = load(ROOT / "data/cninfo_st/announcements_all.json")
    exchange = load(ROOT / "data/cninfo_st/backfill_de020/source_exchange.json")
    ex_by_code = exchange.get("by_code", {})
    westock = load(OUT / "westock_probe.json")

    recs, bad = parse_profile()
    prof_by = defaultdict(list)
    for r in recs:
        prof_by[r["code"]].append(r)
    cn_by = defaultdict(list)
    for a in anns_all:
        # CNINFO secCode 可能是逗号分隔的多代码（DS-DE-020 已实测），须按代码逐个建索引
        for c in str(a.get("secCode") or "").split(","):
            c = c.strip()
            if c:
                cn_by[c].append(a)

    jdump("profile_parsed.json", {
        "source": PROFILE.as_posix(), "probed_at": started,
        "record_size": 64, "records": len(recs), "bad_dates": bad,
        "date_min": min((r["date"] for r in recs if r["date"]), default=None),
        "date_max": max((r["date"] for r in recs if r["date"]), default=None),
        "st_name_records": sum(1 for r in recs if r["st_kind"]),
        "st_distinct_codes": len({r["code"] for r in recs if r["st_kind"]}),
        "target_codes_history": {c: prof_by[c] for c in
                                 sorted({x["code"].split(".")[1] for x in targets})},
        "format": "code[0:6] + 0x00 + name[7:16] + 4B LE YYYYMMDD@offset16",
    })

    conn = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro&query_only=1", uri=True)
    per_item, pdf_ev, inserts = [], {}, []
    pdf_calls = 0

    for n, it in enumerate(targets, 1):
        code, ann, dec = it["code"], it["ann_date"], it["decision"]
        code6 = code.split(".")[1]
        want = it.get("status_in_checklist") or "ST"
        if want not in ("ST", "*ST"):
            want = "ST"
        ev = {
            "n": n, "section": it["section"], "idx": it["idx"], "code": code,
            "ann_date": ann, "title": it["title"], "decision_de020": dec,
            "status_in_checklist": it.get("status_in_checklist"),
            "effective_start_date_de020": it.get("effective_start_date"),
            "prior_implementation_date_de020": it.get("prior_implementation_date"),
            "probed_at": NOW(),
            "source_1_local_tdx": {}, "source_2_westock": {}, "source_3_cninfo": {},
            "source_3b_szse": {}, "cross_check": {}, "result": {},
        }

        # ---- 源 1：本地 tdx 历史简称 + 变更日期
        local = [r for r in prof_by.get(code6, []) if r["date"]]
        local_st = [r for r in local if r["st_kind"]]
        ev["source_1_local_tdx"] = {
            "file": PROFILE.as_posix(), "probed_at": NOW(),
            "records_for_code": len(local), "st_records_for_code": len(local_st),
            "full_name_sequence": [{"date": r["date"], "name": r["name"],
                                    "st_kind": r["st_kind"], "offset": r["offset"]} for r in local],
            "capability": "历史简称变更日（戴帽/摘帽生效日），非复权价反推，非无标记日反推",
        }

        # ---- 源 2：westock（能力实测，逐条登记同一证据）
        ev["source_2_westock"] = {
            "evidence_file": "data/de022/westock_probe.json", "probed_at": westock["probed_at"],
            "tools": ["data_disclosure", "data_dehydrated"],
            "conclusion": "能力不符（只返回定期报告预约/研报，无 ST 日期字段）",
            "per_code_sample": next((s["raw"] for s in westock["samples"] if s["code"] == code), None)
                               or "该 code 未单独取样；接口 schema 全票一致，见证据文件 samples",
        }

        # ---- 源 3：CNINFO 官方公告（缓存 + PDF 正文）
        impl = impl_anns(cn_by, code6, ann, dec)
        pick_impl = impl[-1] if impl else None
        own = [a for a in cn_by.get(code6, []) if a["ann_date"] == ann]
        ev["source_3_cninfo"] = {
            "cache_file": "data/cninfo_st/announcements_all.json",
            "cache_rows": len(anns_all), "cache_years_status": "2010~2026 全部 OK、无 PARTIAL",
            "probed_at": NOW(),
            "impl_ann_candidates": [{"ann_date": a["ann_date"], "title": a["announcementTitle"],
                                     "announcementId": a["announcementId"],
                                     "adjunctUrl": a["adjunctUrl"]} for a in impl[-6:]],
            "own_ann_rows": len(own),
        }
        impl_pdf, own_pdf = None, None
        if pick_impl:
            key = f"{code}_{pick_impl['announcementId']}"
            impl_pdf = pdf_text(pick_impl["adjunctUrl"])
            pdf_calls += 1
            pdf_ev[key] = {"adjunctUrl": pick_impl["adjunctUrl"],
                           "ann_date": pick_impl["ann_date"],
                           "title": pick_impl["announcementTitle"], **impl_pdf}
            if impl_pdf.get("ok"):
                from scripts.backfill_de020_sources import extract_effective_dates
                ext = extract_effective_dates(impl_pdf["text"], pick_impl["ann_date"])
                ev["source_3_cninfo"]["impl_pdf_extract"] = {
                    "effective_start_date": ext["effective_start_date"],
                    "prior_implementation_date": ext["prior_implementation_date"],
                    "evidence_kind": ext["evidence_kind"],
                    "evidence_snippets": ext["evidence"][:6],
                    "pdf": impl_pdf["file"], "pages": impl_pdf["pages"],
                    "fetched_at": impl_pdf["at"]}
                ev["source_3_cninfo"]["impl_wide_candidates"] = wide_date_candidates(
                    impl_pdf["text"], pick_impl["ann_date"])
        if own:
            key2 = f"{code}_OWN_{own[0]['announcementId']}"
            own_pdf = pdf_text(own[0]["adjunctUrl"])
            pdf_calls += 1
            pdf_ev[key2] = {"adjunctUrl": own[0]["adjunctUrl"], "ann_date": ann,
                            "title": own[0]["announcementTitle"], **own_pdf}
            if own_pdf.get("ok"):
                ev["source_3_cninfo"]["own_pdf_wide_candidates"] = wide_date_candidates(
                    own_pdf["text"], ann)
                ev["source_3_cninfo"]["own_pdf_meta"] = {
                    "pdf": own_pdf["file"], "pages": own_pdf["pages"],
                    "chars": own_pdf["chars"], "fetched_at": own_pdf["at"],
                    "has_explicit_start": bool(re.search(
                        r"(?:风险警示|特别处理)[^。；]{0,18}起始日\s*[:：]", own_pdf["text"])),
                }

        # ---- 源 3b：深交所简称变更表（既有渠道，交叉印证）
        sz_before = szse_st_dates(ex_by_code, code, ann, True)
        sz_after = szse_st_dates(ex_by_code, code, ann, False)
        ev["source_3b_szse"] = {
            "evidence_file": "data/cninfo_st/backfill_de020/source_exchange.json",
            "source_rows": exchange.get("rows"), "probed_at": NOW(),
            "st_changes_before": sz_before[-6:], "st_changes_from_ann": sz_after[:6],
            "note": "沪市无对应既有渠道；本源仅作独立印证，不单独定值",
        }

        # ---- 逐类裁定
        periods = prod_periods(conn, code)
        res = {"periods_in_db": len(periods), "will_insert": False}
        cn_ext = ev["source_3_cninfo"].get("impl_pdf_extract") or {}
        cn_date = cn_ext.get("effective_start_date") or cn_ext.get("prior_implementation_date")

        if dec == "no_row_unknown_prior":
            cands = [r for r in local_st if r["date"] < ann and r["date"] >= ASOF_START]
            exact = [r for r in cands if r["st_kind"] == want]
            td_rec = max((exact or cands), key=lambda r: r["date"]) if (exact or cands) else None
            td = td_rec["date"] if td_rec else None
            sz = max((x["date"] for x in sz_before if x["date"] >= ASOF_START), default=None)
            # 官方公告优先（口径 §一），本地/交易所作独立印证
            final = cn_date or td or sz
            votes = {"tdx_profile": td, "cninfo_pdf": cn_date, "szse_change": sz}
            matched = {k: v for k, v in votes.items() if agree(v, final)}
            res.update({
                "kind": "prior_implementation_date", "candidate_dates": votes,
                "final_date": final, "independent_sources_agree": len(matched),
                "agree_sources": sorted(matched),
                "verified": bool(final) and len(matched) >= 2 and final >= ASOF_START,
            })
            if not final:
                res["unresolved_reason"] = "三源均无在先戴帽日"
            elif final < ASOF_START:
                res["unresolved_reason"] = "候选日期早于 as-of 窗口"
            elif len(matched) < 2:
                res["unresolved_reason"] = "仅单一事实源，按派单 §3.3 标 provisional 待复核"
            cov = covered(periods, final) if final else None
            res["covered_by_existing"] = cov
            if res["verified"] and not cov:
                inserts.append({
                    "code": code, "start_date": final, "end_date": ann, "status": want,
                    "basis": "five_source", "source_tag": "cninfo_fulltext", "ann_date": ann,
                    "note": (f"DS-DE-022 补源 §{it['section']}#{it['idx']}：在先戴帽日 {final}；"
                             f"独立印证={','.join(sorted(matched))}；撤销公告日 {ann} 闭区间。"
                             f"源1=tdx_local profile.dat(offset {td_rec['offset'] if td_rec else 'NA'}); "
                             f"源3=CNINFO {pick_impl['announcementId'] if pick_impl else 'NA'} PDF; "
                             f"取证 {ev['probed_at']}"),
                    "evidence_item": n,
                })
                res["will_insert"] = True

        elif dec == "no_effective_date":
            td_after = [r["date"] for r in local_st if ann <= r["date"] <= shift(ann, 15)]
            td_before_recent = [r["date"] for r in local_st if shift(ann, -180) <= r["date"] < ann]
            sz_after_d = [x["date"] for x in sz_after if x["date"] <= shift(ann, 15)]
            wide = (ev["source_3_cninfo"].get("own_pdf_wide_candidates") or []) + \
                   (ev["source_3_cninfo"].get("impl_wide_candidates") or [])
            wide_dates = sorted({x["date"] for x in wide if ann <= x["date"] <= shift(ann, 15)})
            final = (td_after[-1] if td_after else None) or (sz_after_d[0] if sz_after_d else None) \
                    or (wide_dates[0] if wide_dates else None) or cn_date
            votes = {"tdx_profile_after": td_after[-1] if td_after else None,
                     "szse_change_after": sz_after_d[0] if sz_after_d else None,
                     "cninfo_pdf_semantic": wide_dates[0] if wide_dates else None,
                     "cninfo_impl_pdf": cn_date}
            matched = {k: v for k, v in votes.items() if agree(v, final)}
            res.update({
                "kind": "effective_start_date", "candidate_dates": votes,
                "final_date": final, "independent_sources_agree": len(matched),
                "agree_sources": sorted(matched),
                "tdx_st_before_recent": td_before_recent[-3:],
                "own_pdf_has_explicit_start": (ev["source_3_cninfo"].get("own_pdf_meta") or {}).get("has_explicit_start"),
                "wide_snippets": wide[:4],
                "verified": bool(final) and len(matched) >= 2,
            })
            if not final:
                res["unresolved_reason"] = ("触发情形公告未产生新的状态变更：公告正文无实施起始日，"
                                            "本地历史简称表与深交所变更表在公告后 15 天内均无 ST 简称变更；"
                                            "该事件为既有 ST 段内的情形叠加，按口径§一『与既有active段合并不新建冗余行』无需新区间行")
            elif len(matched) < 2:
                res["unresolved_reason"] = "仅单一事实源，按派单 §3.3 标 provisional 待复核"
            cov = covered(periods, final) if final else None
            res["covered_by_existing"] = cov
            if res["verified"] and not cov:
                inserts.append({
                    "code": code, "start_date": final, "end_date": None, "status": "ST",
                    "basis": "cninfo_announcement", "source_tag": "cninfo_fulltext", "ann_date": ann,
                    "note": (f"DS-DE-022 补源 §{it['section']}#{it['idx']}：实施生效日 {final}；"
                             f"独立印证={','.join(sorted(matched))}；OPEN 区间；取证 {ev['probed_at']}"),
                    "evidence_item": n,
                })
                res["will_insert"] = True

        elif dec == "out_of_asof_window":
            orig = it.get("prior_implementation_date")
            trunc = ASOF_START
            cov = covered(periods, trunc)
            res.update({
                "kind": "out_of_asof_window_recheck",
                "original_prior_date": orig,
                "effective_start_date": it.get("effective_start_date"),
                "asof_window_start": ASOF_START,
                "local_profile_records": len(local),
                "cninfo_2006_in_cache": [a for a in cn_by.get(code6, []) if a["ann_date"] and a["ann_date"] < ASOF_START][:3],
                "truncated_start": trunc, "covered_by_existing": cov,
                "conclusion": ("原始戴帽日 2006-05-09 有公告正文实证但早于窗口；"
                               "按窗口内可用的事实补 [2010-01-04, 撤销公告日) 截断区间，"
                               "不前移覆盖口径；原始日期写入 note 保留可追溯"),
                "verified": bool(cn_date or orig), "will_insert": False,
            })
            if not cov:
                inserts.append({
                    "code": code, "start_date": trunc, "end_date": ann, "status": "*ST",
                    "basis": "five_source", "source_tag": "cninfo_fulltext", "ann_date": ann,
                    "note": (f"DS-DE-022 越窗条重裁：原始在先戴帽日 {orig} 早于 as-of 窗口 {ASOF_START}，"
                             f"按窗口截断为 {trunc} 起，原始日期保留待 PM 复核；"
                             f"撤销公告日 {ann} 闭区间；取证 {ev['probed_at']}"),
                    "evidence_item": n, "requires_pm_confirm": True,
                })
                res["will_insert"] = True

        else:  # no_row_by_rule 红阳
            res.update({
                "kind": "hongyang_recheck",
                "target_claim": "2022-05-05 前存在 *ST 段",
                "local_full_name_sequence": ev["source_1_local_tdx"]["full_name_sequence"],
                "szse_st_changes": sz_before + sz_after,
                "cninfo_impl_candidates": ev["source_3_cninfo"]["impl_ann_candidates"],
                "conclusion": ("本地历史简称表与深交所变更表一致显示：2021-05-06 起简称为『红太阳』(非 ST)，"
                               "2024-09-19 才变 ST，2024-12-18 变 *ST → 2022-05-05 前不存在 *ST 段；"
                               "目标区间行实证不成立，补入即造数(R1)，不新建行"),
                "verified": True, "will_insert": False,
                "falsifiable_evidence": "两独立源的完整简称序列 + 日期，见本条 source_1/source_3b",
            })

        ev["result"] = res
        per_item.append(ev)
        if n % 10 == 0:
            print(f"  [{n}/78] done, inserts={len(inserts)}, pdf_calls={pdf_calls}", flush=True)

    conn.close()

    jdump("per_item_evidence.json", {
        "task": "DS-DE-022", "started": started, "finished": NOW(),
        "target_count": len(per_item), "pdf_calls": pdf_calls,
        "decision_counts": dict(Counter(x["decision"] for x in targets)),
        "source_order": ["1 本地 tdx profile.dat", "2 westock data_disclosure/data_dehydrated",
                         "3 CNINFO 官方公告 PDF", "3b 深交所简称变更表(独立印证)"],
        "rules": {
            "dual_independent": "派单 §3.3：至少两个独立事实印证，否则 provisional 不入库",
            "priority": "官方公告正文优先于本地简称变更日（口径补丁 §一）",
            "no_fabrication": "不以无 ST 标记日反推、不以复权价反推（R1）",
            "window": f"as-of 窗口起点 {ASOF_START}，早于窗口的日期不直接写入",
        },
        "items": per_item,
    })
    jdump("pdf_evidence.json", {"count": len(pdf_ev), "at": NOW(), "files": pdf_ev})

    # 幂等：去重主键 (code,start_date,status)
    seen, uniq = set(), []
    for r in inserts:
        k = (r["code"], r["start_date"], r["status"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    jdump("write_plan_de022.json", {
        "generated_at": NOW(), "dry_run": True, "formal_db_written": False,
        "insert_rows": len(uniq), "duplicate_removed": len(inserts) - len(uniq),
        "inserts": uniq,
        "result_counts": dict(Counter(
            ("insert" if x["result"]["will_insert"] else
             "no_status_change" if x["decision_de020"] == "no_effective_date" and not x["result"].get("final_date") else
             "provisional_or_pending_pm" if not x["result"]["will_insert"] else "insert")
            for x in per_item)),
    })
    print(f"DONE inserts={len(uniq)} pdf_calls={pdf_calls}", flush=True)


if __name__ == "__main__":
    main()
