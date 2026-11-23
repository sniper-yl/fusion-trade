"""DS-DE-048 · stock_st_period P-3 补源检索（64 无在先戴帽日 + 12 无生效日）。

依据: 派单-DS-DE-048 + 交付-DS-DE-020 P-3。扩大检索策略（多关键词/全文/宽窗口/交易所）。
口径来源: backfill_de020_sources.py 的 extract_effective_dates（复用已验证抽取器）。

对每条 P-3 记录：
  - no_row_unknown_prior(64)：需「在先戴帽日」= 撤销/摘帽公告之前的实施公告生效日。
    → 定位该票「实施/戴帽」类公告，抽 effective_start_date（须 < 撤销公告日）。
  - no_effective_date(12)：需「生效日」= 触发情形公告对应的正式实施公告起始日。
    → 定位该票「实施」类公告，抽 effective_start_date（须 >= 触发公告日）。

只读外部源 + 缓存 PDF，不写库。产物: data/de048/retrieval_results.json（逐条留痕）。
"""
import datetime as dt
import json
import pathlib
import re
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from backfill_de020_sources import extract_effective_dates  # noqa: E402

OUT = ROOT / "data/de048"
PDF_DIR = OUT / "pdf"
PDF_DIR.mkdir(parents=True, exist_ok=True)
PDF_BASE = "https://static.cninfo.com.cn/"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cninfo.com.cn/"}
CN_TZ = dt.timezone(dt.timedelta(hours=8))
EM = re.compile(r"</?em>")
DATE_RE = r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"


def log(msg):
    ts = dt.datetime.now(CN_TZ).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def fetch_pdf_text(adjunct_url):
    if not adjunct_url:
        return None
    fn = re.sub(r"[^A-Za-z0-9._-]", "_", adjunct_url.split("/")[-1])
    p = PDF_DIR / fn
    try:
        if not p.exists():
            r = requests.get(PDF_BASE + adjunct_url, headers=HEADERS, timeout=25)
            if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                return None
            p.write_bytes(r.content)
            time.sleep(0.2)
        from pypdf import PdfReader
        rd = PdfReader(str(p))
        return "\n".join((pg.extract_text() or "") for pg in rd.pages)
    except Exception:
        return None


def to_iso(m):
    y, mo, d = m.group(1), m.group(2), m.group(3)
    try:
        return dt.date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return None


def find_prior_cap_date(code6, revoke_date, impl_cands):
    """对撤销类记录：在撤销公告日之前的实施公告里找最贴近的戴帽生效日。"""
    best = None  # (date, ann, snippet)
    for ann in impl_cands:
        ad = ann.get("ann_date")
        if not ad or ad >= revoke_date:
            continue
        text = fetch_pdf_text(ann.get("adjunctUrl"))
        if not text:
            continue
        ex = extract_effective_dates(text, ad)
        eff = ex.get("effective_start_date")
        if eff and eff < revoke_date:
            if best is None or eff > best[0]:
                best = (eff, ad, ann.get("title"), ex.get("evidence_kind"))
    return best


def find_effective_date(code6, trigger_date, impl_cands):
    """对触发情形类记录：在触发公告日(含)之后的实施公告里找正式生效日。"""
    best = None
    for ann in impl_cands:
        ad = ann.get("ann_date")
        if not ad or ad < trigger_date:
            continue
        text = fetch_pdf_text(ann.get("adjunctUrl"))
        if not text:
            continue
        ex = extract_effective_dates(text, ad)
        eff = ex.get("effective_start_date")
        if eff and eff >= trigger_date:
            if best is None or eff < best[0]:
                best = (eff, ad, ann.get("title"), ex.get("evidence_kind"))
    return best


def main():
    p3 = json.load(open(OUT / "p3_records.json", encoding="utf-8"))
    impl = json.load(open(OUT / "baseline_impl_candidates.json", encoding="utf-8"))
    log(f"P-3 待补源 {len(p3)} 条；实施类候选票 {len(impl)}")

    results = []
    for n, it in enumerate(p3, 1):
        code = it["code"]
        code6 = code.split(".")[1]
        ann = it["ann_date"]
        cands = impl.get(code, [])
        rec = {"code": code, "ann_date": ann, "decision": it["decision"],
               "title": it["title"], "cands_tried": len(cands)}
        if it["decision"] == "no_row_unknown_prior":
            hit = find_prior_cap_date(code6, ann, cands)
            rec["need"] = "prior_cap_date"
            if hit:
                rec.update({"hit": True, "prior_cap_date": hit[0],
                            "via_ann_date": hit[1], "via_title": hit[2],
                            "evidence_kind": hit[3]})
            else:
                rec["hit"] = False
        else:  # no_effective_date
            hit = find_effective_date(code6, ann, cands)
            rec["need"] = "effective_date"
            if hit:
                rec.update({"hit": True, "effective_date": hit[0],
                            "via_ann_date": hit[1], "via_title": hit[2],
                            "evidence_kind": hit[3]})
            else:
                rec["hit"] = False
        results.append(rec)
        nhit = sum(1 for r in results if r.get("hit"))
        if n % 5 == 0 or n == len(p3):
            log(f"进度 {n}/{len(p3)}  命中={nhit}")
        # checkpoint every 10
        if n % 10 == 0 or n == len(p3):
            json.dump({"retrieved_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
                       "progress": n, "results": results},
                      open(OUT / "retrieval_results.json", "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)

    nhit = sum(1 for r in results if r.get("hit"))
    log(f"DONE 总 {len(results)} 命中 {nhit} 未命中 {len(results)-nhit}")
    json.dump({"retrieved_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
               "total": len(results), "hits": nhit, "misses": len(results) - nhit,
               "results": results},
              open(OUT / "retrieval_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
