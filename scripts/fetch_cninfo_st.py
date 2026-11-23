"""DS-DE-019 S2 · 巨潮 CNINFO ST 公告主脊逐年取数（只读外部源，不写库）。

口径来源: 交付-DS-AR-012（G1 重裁，参数必须为 sdate/edate）+ 派单-DS-DE-019 S2。
用法: python scripts/fetch_cninfo_st.py
产物: data/cninfo_st/raw_<year>.json（逐年原始返回合并）
      data/cninfo_st/fetch_log.json（逐年 total/页数/HTTP 码/重试/首条原始片段）
      data/cninfo_st/announcements_all.json（全量合并去重，剥离 <em>，派生 ann_date）
"""
import datetime as dt
import json
import math
import pathlib
import re
import time

import requests

URL = "https://www.cninfo.com.cn/new/fulltextSearch/full"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://www.cninfo.com.cn/",
}
OUT = pathlib.Path("data/cninfo_st")
YEARS = list(range(2010, 2027))
PAGE_SIZE = 100
MAX_TRIES = 2  # 闸 2: 不第 3 次重试同一参数
CN_TZ = dt.timezone(dt.timedelta(hours=8))
EM = re.compile(r"</?em>")


def call(params):
    """返回 (http_code, parsed_dict_or_None, tries_used, err_text)。"""
    last = ("", None, 0, "")
    for i in range(1, MAX_TRIES + 1):
        try:
            r = requests.get(URL, params=params, headers=HEADERS, timeout=25)
            if r.status_code == 200:
                d = r.json()
                if isinstance(d, dict) and "announcements" in d:
                    return (r.status_code, d, i, "")
                last = (r.status_code, None, i, "JSON 缺 announcements 字段")
            else:
                last = (r.status_code, None, i, r.text[:200])
        except Exception as exc:  # noqa: BLE001 - 需如实登记失败原因
            last = ("EXC", None, i, repr(exc))
        time.sleep(1.0)
    return last


def ann_date(ms):
    if ms is None:
        return None
    return dt.datetime.fromtimestamp(float(ms) / 1000, CN_TZ).date().isoformat()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log = {"fetch_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
           "endpoint": URL, "searchkey": "风险警示", "page_size": PAGE_SIZE,
           "param_names": ["sdate", "edate", "isTitle", "isfulltext", "pageNum", "pageSize"],
           "years": []}
    all_rows = {}
    for year in YEARS:
        base = {"searchkey": "风险警示", "sdate": f"{year}-01-01",
                "edate": f"{year}-12-31", "isTitle": "true",
                "isfulltext": "false", "pageSize": PAGE_SIZE}
        code, d, tries, err = call({**base, "pageNum": 1})
        rec = {"year": year, "sdate": base["sdate"], "edate": base["edate"],
               "first_page_http": code, "first_page_tries": tries, "error": err,
               "http_codes": [code], "retries": tries - 1}
        if d is None:
            rec.update({"status": "FAILED", "total": None, "pages": 0,
                        "fetched_rows": 0, "first_sample": None})
            log["years"].append(rec)
            print(f"[{year}] FAILED http={code} tries={tries} err={err}", flush=True)
            continue
        total = d.get("totalAnnouncement")
        pages = math.ceil(total / PAGE_SIZE) if total else 1
        rows = list(d.get("announcements") or [])
        rec["total"] = total
        rec["pages"] = pages
        rec["first_sample_raw"] = rows[0] if rows else None
        rec["first_sample"] = ({"secCode": rows[0].get("secCode"),
                                "secName": rows[0].get("secName"),
                                "announcementTitle": EM.sub("", rows[0].get("announcementTitle") or ""),
                                "ann_date": ann_date(rows[0].get("announcementTime")),
                                "announcementTime": rows[0].get("announcementTime"),
                                "adjunctUrl": rows[0].get("adjunctUrl")} if rows else None)
        for pn in range(2, pages + 1):
            c2, d2, t2, e2 = call({**base, "pageNum": pn})
            rec["http_codes"].append(c2)
            rec["retries"] += t2 - 1
            if d2 is None:
                rec.setdefault("page_errors", []).append(
                    {"pageNum": pn, "http": c2, "tries": t2, "error": e2})
                print(f"[{year}] page {pn} FAILED http={c2} err={e2}", flush=True)
                continue
            rows.extend(d2.get("announcements") or [])
            time.sleep(0.15)
        rec["fetched_rows"] = len(rows)
        rec["status"] = "OK" if not rec.get("page_errors") and len(rows) >= (total or 0) else "PARTIAL"
        for a in rows:
            aid = a.get("announcementId") or a.get("id")
            if aid and aid not in all_rows:
                all_rows[aid] = a
        (OUT / f"raw_{year}.json").write_text(
            json.dumps({"year": year, "total": total, "pages": pages,
                        "fetched_rows": len(rows), "announcements": rows},
                       ensure_ascii=False, indent=1), encoding="utf-8")
        s = rec["first_sample"]
        print(f"[{year}] total={total} pages={pages} rows={len(rows)} status={rec['status']} "
              f"first={s['secCode'] if s else None}/{s['ann_date'] if s else None}", flush=True)
        log["years"].append(rec)

    # 全量合并：剥离高亮标签 + 派生公告日
    merged = []
    for a in all_rows.values():
        title = EM.sub("", a.get("announcementTitle") or "")
        merged.append({
            "announcementId": a.get("announcementId") or a.get("id"),
            "secCode": a.get("secCode"), "secName": a.get("secName"),
            "announcementTitle": title,
            "announcementTime": a.get("announcementTime"),
            "ann_date": ann_date(a.get("announcementTime")),
            "adjunctUrl": a.get("adjunctUrl"),
            "orgId": a.get("orgId"),
        })
    merged.sort(key=lambda x: (x["ann_date"] or "", x["secCode"] or "", x["announcementId"] or ""))
    (OUT / "announcements_all.json").write_text(
        json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
    log["unique_announcements"] = len(merged)
    log["sum_year_totals"] = sum((r.get("total") or 0) for r in log["years"])
    log["failed_years"] = [r["year"] for r in log["years"] if r["status"] == "FAILED"]
    (OUT / "fetch_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DONE unique={len(merged)} sum_totals={log['sum_year_totals']} "
          f"failed_years={log['failed_years']}", flush=True)


if __name__ == "__main__":
    main()
