# -*- coding: utf-8 -*-
"""DS-DE-012 补测③修正重跑：新浪票数上限（20→30→50→80 真实梯度）。

原因：round5_afternoon 首跑中 base20[:n] 池仅 20 票，30/50/80 档实际请求 20 票，
梯度无效（测试方缺陷，非源侧无法判定）→ 修正为独立 80 票池后重跑一次。
纪律：一旦触发限频立即停止；克制梯度、档间 ≥1s；产物追加 realtime_probe_results.json。
"""
import json
import time
from datetime import datetime

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
SINA_REF = {"Referer": "https://finance.sina.com.cn"}
SINA_BASE = "https://hq.sinajs.cn/list="

# 80 票独立池：沪深主板/创业板/科创板混合，真实不同代码
POOL80 = [
    "sh600000", "sh600036", "sh601318", "sz000001", "sz000002",
    "sz000651", "sz002594", "sh600519", "sh601899", "sz300750",
    "sh600028", "sh601012", "sz002415", "sh688981", "sz300059",
    "sh600900", "sz000876", "sh601728", "sz002475", "sh600104",
    "sh600009", "sh600011", "sh600016", "sh600019", "sh600023",
    "sh600025", "sh600029", "sh600030", "sh600031", "sh600048",
    "sh600050", "sh600053", "sh600061", "sh600066", "sh600085",
    "sh600089", "sh600109", "sh600111", "sh600115", "sh600150",
    "sh600160", "sh600161", "sh600170", "sh600176", "sh600183",
    "sh600188", "sh600196", "sh600219", "sh600233", "sh600258",
    "sz000021", "sz000027", "sz000032", "sz000039", "sz000060",
    "sz000063", "sz000066", "sz000069", "sz000100", "sz000157",
    "sz000166", "sz000301", "sz000333", "sz000338", "sz000401",
    "sz000408", "sz000425", "sz000538", "sz000568", "sz000581",
    "sz000596", "sz000617", "sz000625", "sz000630", "sz000661",
    "sz000703", "sz000708", "sz000709", "sz000723", "sz000725",
    "sz000733", "sz000738",
]
assert len(POOL80) >= 80 and len(set(POOL80)) == len(POOL80)
POOL80 = POOL80[:80]

LOG = []


def log(msg):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    LOG.append(line)


def sina_batch(codes):
    t0 = time.time()
    try:
        r = requests.get(SINA_BASE + ",".join(codes), timeout=10, headers={**UA, **SINA_REF})
        ms = round((time.time() - t0) * 1000, 1)
        lines = [ln for ln in r.text.strip().split("\n") if ln.strip()]
        parsed = sum(1 for ln in lines if "var hq_str_" in ln and "=" in ln)
        limited = ("403" in str(r.status_code) or "limit" in r.text.lower()
                   or "too many" in r.text.lower() or r.status_code == 429)
        return {"ok": r.status_code == 200 and parsed > 0 and not limited,
                "http": r.status_code, "ms": ms, "codes": len(codes),
                "requested": len(codes), "parsed": parsed, "limited": limited,
                "sample": lines[:2] if lines else None}
    except Exception as e:
        ms = round((time.time() - t0) * 1000, 1)
        return {"ok": False, "error": str(e)[:220], "ms": ms,
                "requested": len(codes), "limited": False}


def main():
    out = {"fixed_at": datetime.now().isoformat(),
           "reason": "首跑梯度池仅20票缺陷修正，真实80票独立池重测",
           "attempts": []}
    max_tier_ok = 0
    for n in (20, 30, 50, 80):
        codes = POOL80[:n]
        info = sina_batch(codes)
        info["tier"] = n
        out["attempts"].append(info)
        log("修正梯度 %d 票(实请求%d): HTTP=%s parsed=%s limited=%s ms=%s"
            % (n, info.get("requested", 0), info.get("http"), info.get("parsed"),
               info.get("limited"), info.get("ms")))
        if info.get("ok"):
            max_tier_ok = max(max_tier_ok, n)
        if info.get("limited"):
            out["limited_at_tier"] = n
            log("触发限频（%d 票档），停止" % n)
            break
        time.sleep(1)

    # 20 票轮询 12 次（间隔 1s）
    poll_ok = poll_fail = 0
    out["polling"] = []
    base20 = POOL80[:20]
    for i in range(1, 13):
        info = sina_batch(base20)
        out["polling"].append({"i": i, **info})
        if info.get("ok"):
            poll_ok += 1
        else:
            poll_fail += 1
        log("轮询 #%d: ok=%s http=%s parsed=%s limited=%s"
            % (i, info.get("ok"), info.get("http"), info.get("parsed"), info.get("limited")))
        if info.get("limited"):
            out["limited_at_poll"] = i
            break
        if i < 12:
            time.sleep(1)
    out["polling_ok"] = poll_ok
    out["polling_fail"] = poll_fail

    if max_tier_ok >= 80:
        out["verdict"] = ("修正后实测：单 URL 票数上限 ≥80 票未触发限频；"
                          "20 票轮询 %d/%d 成功" % (poll_ok, poll_ok + poll_fail))
    elif max_tier_ok >= 20:
        out["verdict"] = ("修正后实测：票数上限落在 (%d, 下一档]，梯度最高成功档=%d；"
                          "20 票轮询 %d/%d 成功" % (max_tier_ok, max_tier_ok, poll_ok, poll_ok + poll_fail))
    else:
        out["verdict"] = "修正后仍未取得有效响应，票数上限无法判定（闸3 计 2/2，禁止第 3 次）"
    log("修正结论: " + out["verdict"])

    # 追加写入主结果 json 的 round5_afternoon.sina_fixed 子段
    p = "data/realtime_probe_results.json"
    with open(p, encoding="utf-8") as f:
        doc = json.load(f)
    doc.setdefault("round5_afternoon", {})["sina_fixed"] = out
    with open(p, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    log("已追加 %s [round5_afternoon.sina_fixed]" % p)
    with open("data/round5_afternoon.log", "a", encoding="utf-8") as f:
        f.write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
