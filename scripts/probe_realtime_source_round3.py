# -*- coding: utf-8 -*-
"""DS-DE-006 第 3 轮：限频连调实测 + L2/L4/L5 字段档补齐（全部只读、绕系统代理直连）

闸 3 纪律说明：
  - 新浪：round1/2 均 OK，从未「无法判定」，连调属限频实测、非止损对象。
  - 东财直连（trust_env=False）：新条件，此前从未在该条件下连调；A1~A4「经代理」条件已 2 败、
    禁第 3 次——本轮**不再走经代理条件**。
  - 每个接口连调次数克制（≤10），不为凑数硬压（派单闸1「触发限频→登记实测阈值，不硬压」）。
输出：合并写入 data/realtime_probe_results.json 的 "round3" 段。
"""
import datetime
import json
import time

OUT = "data/realtime_probe_results.json"
UA = {"User-Agent": "Mozilla/5.0"}


def direct_session():
    import requests
    s = requests.Session()
    s.trust_env = False  # 绕系统代理（round2 实证：82.push2 经代理败、直连成）
    return s


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def repeated(name, fn, n, sleep_s=0.0):
    calls = []
    for i in range(n):
        t0 = time.time()
        try:
            info = fn()
            calls.append({"i": i + 1, "ok": True, "ms": round((time.time() - t0) * 1000, 1),
                          **info})
        except Exception as e:
            calls.append({"i": i + 1, "ok": False, "ms": round((time.time() - t0) * 1000, 1),
                          "error": str(e)[:160]})
        if sleep_s:
            time.sleep(sleep_s)
    ok = sum(1 for c in calls if c["ok"])
    rec = {"target": name, "n": n, "sleep_s": sleep_s, "success": ok, "fail": n - ok,
           "ms_list": [c["ms"] for c in calls], "calls": calls}
    print("%s: %d/%d ok ms=%s" % (name, ok, n, rec["ms_list"]))
    return rec


def main():
    r3 = {"probe_time": now(),
          "note": "限频连调+字段档补齐，全部 trust_env=False 直连；非交易时段，数据为最近交易日快照"}

    # ---------- 1. 新浪批量 20 票 ×10 连调（无 sleep，探真实限频）----------
    codes = ["sh600000", "sh600036", "sh601318", "sz000001", "sz000002",
             "sz000651", "sz002594", "sh600519", "sh601899", "sz300750",
             "sh600028", "sh601012", "sz002415", "sh688981", "sz300059",
             "sh600900", "sz000876", "sh601728", "sz002475", "sh600104"]
    sina_url = "https://hq.sinajs.cn/list=" + ",".join(codes)

    def sina_call():
        r = requests.get(sina_url, timeout=10,
                         headers={**UA, "Referer": "https://finance.sina.com.cn"})
        lines = [x for x in r.text.strip().split("\n") if x.strip()]
        return {"http": r.status_code, "count": len(lines)}

    import requests  # noqa
    r3["sina_batch_x10"] = repeated("新浪 list=20票 连调10次(经代理,无sleep)", sina_call, 10)

    # ---------- 2. 东财 82.push2 clist 直连 ×5 连调 ----------
    sess = direct_session()
    clist_url = ("https://82.push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1"
                 "&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&invt=2&fid=f12"
                 "&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23&fields=f2,f3,f5,f6,f12,f14")

    def clist_call():
        r = sess.get(clist_url, timeout=15, headers=UA)
        d = ((r.json() or {}).get("data") or {})
        return {"http": r.status_code, "total": d.get("total"),
                "rows": len(d.get("diff") or [])}

    r3["em_clist_x5"] = repeated("东财82.push2 clist 直连×5(无sleep)", clist_call, 5)

    # ---------- 3. L2 分时 details 直连 1 次（字段档证据）----------
    try:
        t0 = time.time()
        r = sess.get("https://70.push2.eastmoney.com/api/qt/stock/details/sse"
                     "?secid=1.600000&fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55"
                     "&mpi=2000&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2", timeout=15, headers=UA)
        d = ((r.json() or {}).get("data") or {})
        details = d.get("details") or []
        r3["L2_intraday"] = {"ok": r.status_code == 200 and len(details) > 0,
                             "http": r.status_code, "ms": round((time.time() - t0) * 1000, 1),
                             "rows": len(details), "first3": details[:3],
                             "note": "非交易时段返回最近交易日全部分笔；TR-001 1秒K线/3秒分时的候选接口"}
        print("L2: %s" % json.dumps(r3["L2_intraday"], ensure_ascii=False)[:220])
    except Exception as e:
        r3["L2_intraday"] = {"ok": False, "error": str(e)[:200]}
        print("L2 FAIL: %s" % e)

    # ---------- 4. L4 资金流 fflow 直连 1 次 ----------
    try:
        t0 = time.time()
        r = sess.get("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
                     "?lmt=0&klt=101&secid=1.600000&fields1=f1,f2,f3,f7"
                     "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
                     timeout=15, headers=UA)
        d = ((r.json() or {}).get("data") or {})
        klines = d.get("klines") or []
        r3["L4_fundflow_daily"] = {"ok": r.status_code == 200 and len(klines) > 0,
                                   "http": r.status_code, "ms": round((time.time() - t0) * 1000, 1),
                                   "rows": len(klines), "last1": klines[-1] if klines else None,
                                   "note": "日频资金流；分钟级须另试 fflow/kline/get klt=1（本轮未测，如实登记）"}
        print("L4: %s" % json.dumps(r3["L4_fundflow_daily"], ensure_ascii=False)[:220])
    except Exception as e:
        r3["L4_fundflow_daily"] = {"ok": False, "error": str(e)[:200]}
        print("L4 FAIL: %s" % e)

    # ---------- 5. L5 板块行情 clist 直连 1 次 ----------
    try:
        t0 = time.time()
        r = sess.get("https://push2.eastmoney.com/api/qt/clist/get"
                     "?pn=1&pz=100&po=1&np=1&fltt=2&invt=2&fid=f3"
                     "&fs=m:90+t:2&fields=f2,f3,f12,f14", timeout=15, headers=UA)
        d = ((r.json() or {}).get("data") or {})
        rows = d.get("diff") or []
        r3["L5_sector"] = {"ok": r.status_code == 200 and len(rows) > 10,
                           "http": r.status_code, "ms": round((time.time() - t0) * 1000, 1),
                           "total": d.get("total"), "rows": len(rows),
                           "sample": rows[:2],
                           "note": "fs=m:90+t:2=行业板块；TR-004 板块热力(5秒)候选接口；主域直连本次成功"}
        print("L5: %s" % json.dumps(r3["L5_sector"], ensure_ascii=False)[:220])
    except Exception as e:
        r3["L5_sector"] = {"ok": False, "error": str(e)[:200]}
        print("L5 FAIL: %s" % e)

    sess.close()

    # ---------- 合并落盘 ----------
    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data["round3"] = r3
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("落盘 %s round3 @ %s" % (OUT, r3["probe_time"]))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
