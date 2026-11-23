# -*- coding: utf-8 -*-
"""
DS-DE-022 · 二级取证：本地日线行情异动印证 + CNINFO 官方公告宽窗口补检 + 生成最终写入计划

用途：
  1) 派单 §3.3 允许「公告日 + 行情异动日 / 本地 lday + 外部披露」作为两个独立事实。
     本脚本用本地 tdx lday 的涨跌停限制切换（10% -> 5%）印证候选日期，仅作印证，
     绝不从无 ST 标记日反推日期（R1）。
  2) 对三源均无日期的条目，按官方公告层做宽窗口、多关键词检索补检，留可证伪记录。
  3) 合并出最终 write_plan_final.json（供写库脚本使用）。

只读生产库；只写 data/de022/ 下证据。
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
TDX = Path(r"D:\new_tdx\vipdoc")
PROD_DB = ROOT / "data" / "fusiontrader.db"
CNINFO_URL = "https://www.cninfo.com.cn/new/fulltextSearch/full"
PDF_BASE = "https://static.cninfo.com.cn/"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cninfo.com.cn/"}
ASOF_START = "2010-01-04"
DAY_FMT = "<IIIIIfII"
NOW = lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds")


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def jdump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {p.name}: {p.stat().st_size:,} B", flush=True)


def d(iso):
    return dt.date.fromisoformat(iso)


def shift(iso, days):
    return (d(iso) + dt.timedelta(days=days)).isoformat()


def board(code6):
    if code6.startswith(("300", "301", "688")):
        return "20pct_board"   # 创业板/科创板 ST 仍为 20%，涨跌幅判据不适用
    return "main_board"


def parse_day(path):
    b = path.read_bytes()
    out = []
    for off in range(0, len(b) - 31, 32):
        date_i, o, h, l, c, amt, vol, _ = struct.unpack_from(DAY_FMT, b, off)
        s = str(date_i)
        if len(s) != 8:
            continue
        iso = f"{s[:4]}-{s[4:6]}-{s[6:]}"
        out.append({"date": iso, "open": o / 100, "high": h / 100,
                    "low": l / 100, "close": c / 100, "amount": amt, "volume": vol})
    return out


def lday_check(code, target_date):
    """检查候选日期附近的涨跌停限制切换；只作印证，不反推日期。"""
    m, code6 = code.split(".")
    p = TDX / m / "lday" / f"{m}{code6}.day"
    res = {"file": p.as_posix(), "probed_at": NOW(), "board": board(code6),
           "target_date": target_date}
    if not p.exists():
        res["status"] = "no_lday_file"
        return res
    rows = parse_day(p)
    res["records"] = len(rows)
    if len(rows) < 10:
        res["status"] = "too_few_bars"
        return res
    if board(code6) == "20pct_board":
        res["status"] = "board_not_applicable"
        res["note"] = "创业板/科创板 ST 涨跌幅仍 20%，5%/10% 限制切换判据不适用"
        return res
    idx = next((i for i, r in enumerate(rows) if r["date"] >= target_date), len(rows))
    if idx < 5 or idx >= len(rows) - 5:
        res["status"] = "target_out_of_file_range"
        res["file_range"] = [rows[0]["date"], rows[-1]["date"]]
        return res

    def stats(a, b):
        n5 = n10 = 0
        samples = []
        for i in range(max(1, a), min(b, len(rows))):
            r, prev = rows[i], rows[i - 1]
            if prev["close"] <= 0:
                continue
            up, dn = r["high"] / prev["close"] - 1, r["low"] / prev["close"] - 1
            if 0.047 <= up <= 0.053 or -0.053 <= dn <= -0.047:
                n5 += 1
            if 0.095 <= up <= 0.105 or -0.105 <= dn <= -0.095:
                n10 += 1
            if abs(up) > 0.045 or abs(dn) > 0.045:
                samples.append({"date": r["date"], "up_pct": round(up * 100, 2),
                                "dn_pct": round(dn * 100, 2)})
        return {"n_5pct_limit": n5, "n_10pct_limit": n10, "samples": samples[:6]}

    pre, post = stats(idx - 30, idx), stats(idx, idx + 30)
    res["pre_window"], res["post_window"] = pre, post
    res["window_note"] = "候选日期前 30 个交易日 / 后 30 个交易日；触及 ±5% 或 ±10% 价格边界计一次"
    if post["n_5pct_limit"] >= 1 and pre["n_10pct_limit"] >= 1 and post["n_10pct_limit"] == 0:
        res["status"] = "corroborated"
        res["meaning"] = "候选日期后涨跌停边界由 ±10% 收窄为 ±5%，与 ST 实施一致"
    elif post["n_5pct_limit"] >= 1 and post["n_10pct_limit"] == 0:
        res["status"] = "partially_corroborated"
        res["meaning"] = "候选日期后仅见 ±5% 边界，但此前窗口未见 ±10% 边界（可能无触及）"
    elif post["n_10pct_limit"] >= 1:
        res["status"] = "contradicted"
        res["meaning"] = "候选日期后仍触及 ±10% 边界，与该日实施 ST 的假设不符"
    else:
        res["status"] = "indeterminate"
        res["meaning"] = "窗口内无触及涨跌停边界，无法据此印证或否定"
    return res


def cninfo_wide(code6, ann, keywords):
    """官方公告层宽窗口补检：按关键词 + 2010~公告日窗口检索，再按 secCode 过滤。"""
    import requests
    out = []
    for kw in keywords:
        params = {"searchkey": kw, "sdate": ASOF_START, "edate": ann,
                  "isTitle": "true", "isfulltext": "false",
                  "pageSize": 100, "pageNum": 1}
        rec = {"keyword": kw, "params": params, "at": NOW()}
        try:
            r = requests.get(CNINFO_URL, params=params, headers=HEADERS, timeout=25)
            rec["http"] = r.status_code
            data = r.json()
            anns = data.get("announcements") or []
            rec["total"] = data.get("totalAnnouncement")
            rec["returned"] = len(anns)
            rec["code_hits"] = [
                {"ann_date": a.get("announcementTime"),
                 "date": dt.datetime.fromtimestamp(
                     float(a.get("announcementTime") or 0) / 1000,
                     dt.timezone(dt.timedelta(hours=8))).date().isoformat(),
                 "title": re.sub(r"</?em>", "", a.get("announcementTitle") or ""),
                 "secCode": a.get("secCode"), "announcementId": a.get("announcementId"),
                 "adjunctUrl": a.get("adjunctUrl")}
                for a in anns if code6 in str(a.get("secCode") or "").split(",")][:10]
            rec["code_hit_count"] = len(rec["code_hits"])
        except Exception as e:
            rec["error"] = repr(e)
        out.append(rec)
        time.sleep(0.2)
    return out


def pdf_text(adjunct):
    if not adjunct:
        return {"ok": False, "reason": "no_adjunctUrl"}
    fn = re.sub(r"[^A-Za-z0-9._-]", "_", adjunct.split("/")[-1])
    for cache in (ROOT / "data" / "cninfo_st" / "backfill_de020" / "pdf", OUT / "pdf"):
        p = cache / fn
        if p.exists():
            return read_pdf(p)
    try:
        import requests
        r = requests.get(PDF_BASE + adjunct, headers=HEADERS, timeout=25)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            return {"ok": False, "reason": f"http={r.status_code}"}
        p = OUT / "pdf" / fn
        p.write_bytes(r.content)
        return read_pdf(p)
    except Exception as e:
        return {"ok": False, "reason": repr(e)}


def read_pdf(p):
    try:
        from pypdf import PdfReader
        rd = PdfReader(str(p))
        text = "\n".join((pg.extract_text() or "") for pg in rd.pages)
        return {"ok": True, "file": p.name, "pages": len(rd.pages),
                "text": text[:30000], "at": NOW()}
    except Exception as e:
        return {"ok": False, "reason": repr(e)}


def main():
    ev = load("per_item_evidence.json")
    items = ev["items"]
    lday_ev, wide_ev = {}, {}
    keywords = ["实行退市风险警示", "实施其他风险警示", "特别处理", "风险警示", "退市风险警示"]

    for x in items:
        r = x["result"]
        final = r.get("final_date")
        key = f"n{x['n']}_{x['code']}_{x['ann_date']}"
        if final:
            lday_ev[key] = lday_check(x["code"], final)
        # 三源均无日期 / 触发情形无候选 → 官方公告宽窗口补检
        if x["decision_de020"] == "no_row_unknown_prior" and not final:
            wide_ev[key] = {
                "code": x["code"], "ann_date": x["ann_date"],
                "title": x["title"], "probed_at": NOW(),
                "window": [ASOF_START, x["ann_date"]],
                "keywords": keywords,
                "probes": cninfo_wide(x["code"].split(".")[1], x["ann_date"], keywords),
            }
            hits = [h for p in wide_ev[key]["probes"] for h in p.get("code_hits", [])]
            wide_ev[key]["total_code_hits"] = len(hits)
            wide_ev[key]["pdf_checks"] = []
            for h in hits[:4]:
                pdf = pdf_text(h["adjunctUrl"])
                rec = {"announcementId": h["announcementId"], "title": h["title"],
                       "pdf_ok": pdf.get("ok"), "pdf_file": pdf.get("file")}
                if pdf.get("ok"):
                    from scripts.backfill_de020_sources import extract_effective_dates
                    ext = extract_effective_dates(pdf["text"], h["date"])
                    rec["effective_start_date"] = ext["effective_start_date"]
                    rec["prior_implementation_date"] = ext["prior_implementation_date"]
                    rec["evidence_kind"] = ext["evidence_kind"]
                    rec["snippets"] = ext["evidence"][:4]
                wide_ev[key]["pdf_checks"].append(rec)
            print(f"  wide {x['code']} {x['ann_date']}: code_hits={len(hits)}", flush=True)

    jdump("lday_corroboration.json", {
        "probed_at": NOW(), "source": "D:/new_tdx/vipdoc/{sh,sz}/lday/*.day",
        "rule": "仅印证候选日期，不从无 ST 标记日反推（R1）；±5%/±10% 价格边界计数",
        "status_counts": dict(Counter(v["status"] for v in lday_ev.values())),
        "items": lday_ev,
    })
    jdump("cninfo_wide_recheck.json", {
        "probed_at": NOW(), "endpoint": CNINFO_URL,
        "note": "对三源均无日期的条目按官方公告层宽窗口检索；无命中即为可证伪证据之一",
        "items": wide_ev,
    })

    # ---- 生成最终写入计划（合并二级取证）
    conn = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro&query_only=1", uri=True)

    def covered(code, start):
        return conn.execute(
            "SELECT start_date,end_date,status FROM stock_st_period WHERE code=? "
            "AND start_date<=? AND (end_date IS NULL OR end_date>=?) LIMIT 1",
            (code, start, start)).fetchone()

    inserts, upgrades = [], []
    for x in items:
        r = x["result"]
        final = r.get("final_date")
        key = f"n{x['n']}_{x['code']}_{x['ann_date']}"
        if not final:
            continue
        lc = lday_ev.get(key, {})
        if lc.get("status") in ("corroborated", "partially_corroborated"):
            r.setdefault("agree_sources", []).append("tdx_lday_price_limit")
            r["independent_sources_agree"] = len(set(r["agree_sources"]))
            r["lday_corroboration"] = lc["status"]
            upgrades.append({"n": x["n"], "code": x["code"], "ann_date": x["ann_date"],
                             "final_date": final, "status": lc["status"]})
        verified = r["independent_sources_agree"] >= 2
        r["verified_after_corroboration"] = verified
        if not verified or r.get("covered_by_existing") or final < ASOF_START:
            continue
        if x["decision_de020"] == "no_row_unknown_prior":
            want = x["status_in_checklist"] if x["status_in_checklist"] in ("ST", "*ST") else "ST"
            inserts.append({
                "code": x["code"], "start_date": final, "end_date": x["ann_date"],
                "status": want, "basis": "five_source", "source_tag": "cninfo_fulltext",
                "ann_date": x["ann_date"],
                "note": (f"DS-DE-022 补源 §{x['section']}#{x['idx']}：在先戴帽日 {final}；"
                         f"独立印证={','.join(sorted(set(r['agree_sources'])))}；"
                         f"撤销公告日 {x['ann_date']} 闭区间；取证 {x['probed_at']}"),
                "evidence_item": x["n"],
            })
        elif x["decision_de020"] == "no_effective_date":
            inserts.append({
                "code": x["code"], "start_date": final, "end_date": None,
                "status": "ST", "basis": "cninfo_announcement",
                "source_tag": "cninfo_fulltext", "ann_date": x["ann_date"],
                "note": (f"DS-DE-022 补源 §{x['section']}#{x['idx']}：实施生效日 {final}；"
                         f"独立印证={','.join(sorted(set(r['agree_sources'])))}；"
                         f"OPEN 区间；取证 {x['probed_at']}"),
                "evidence_item": x["n"],
            })
    conn.close()

    # 越窗截断行（单独保留，标 requires_pm_confirm）
    for x in items:
        if x["decision_de020"] == "out_of_asof_window" and x["result"].get("will_insert"):
            inserts.append({
                "code": x["code"], "start_date": ASOF_START, "end_date": x["ann_date"],
                "status": "*ST", "basis": "five_source", "source_tag": "cninfo_fulltext",
                "ann_date": x["ann_date"],
                "note": (f"DS-DE-022 越窗条重裁：原始在先戴帽日 {x['result']['original_prior_date']} "
                         f"早于 as-of 窗口 {ASOF_START}，按窗口截断为 {ASOF_START} 起，"
                         f"原始日期保留待 PM 复核；撤销公告日 {x['ann_date']} 闭区间；取证 {x['probed_at']}"),
                "evidence_item": x["n"], "requires_pm_confirm": True,
            })

    seen, uniq = set(), []
    for row in inserts:
        k = (row["code"], row["start_date"], row["status"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(row)
    jdump("write_plan_final.json", {
        "generated_at": NOW(), "dry_run": True, "formal_db_written": False,
        "insert_rows": len(uniq), "upgraded_by_lday": len(upgrades),
        "upgrades": upgrades,
        "source": "per_item_evidence.json + lday_corroboration.json + cninfo_wide_recheck.json",
        "inserts": uniq,
    })
    print(f"DONE final_inserts={len(uniq)} lday_upgrades={len(upgrades)}", flush=True)


if __name__ == "__main__":
    main()
