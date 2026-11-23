# -*- coding: utf-8 -*-
"""DS-DE-006 第 2 轮补测（只读，绕代理假说验证 + 新浪时间戳修正）

背景（第 1 轮 + 盘中 ad-hoc 观察，详见评估报告）：
  - akshare 东财封装接口经**系统代理**连 82.push2/70.push2/push2his 全部 FAIL（第 1、2 次均败，
    闸 3 禁止同条件下第 3 次重试）；但 DNS+TCP 443 层全部可达 → 假说：代理在 HTTP/TLS 层拦截。
  - 东财直连 push2 主域经代理第 1 次 OK(127ms)、第 3 次 ProxyError → 间歇。
  - 新浪稳定，但第 2 轮 ad-hoc 时间戳误用 seg[-2]/seg[-1]（串尾部含扩展字段）→ 改固定位置 seg[30]/seg[31]。

本轮每条件**单次探测、失败即登记、不重试**（闸 3 纪律）：
  R2-B1  东财 push2 主域 qt/stock/get 全字段 —— requests.Session(trust_env=False) 绕系统代理直连
  R2-B2  82.push2.eastmoney.com clist 全市场快照 —— 同样 trust_env=False 直连 1 次（验证 akshare 失败根因是否在代理层）
  R2-C1  新浪批量 20 票（list= 逗号拼接）+ seg[30]/seg[31] 固定位置解析日期/时间
  R2-H   5 个 eastmoney host 的 DNS+TCP443 矩阵复测（网络层，非 HTTP 层，不受闸 3 约束）
输出：合并写入 data/realtime_probe_results.json 的 "round2" 段（保留 round1 原样）。
"""
import datetime
import json
import socket
import sys
import time

OUT = "data/realtime_probe_results.json"


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    import requests  # noqa

    r2 = {"probe_time": now(), "note": "每条件单次探测不重试（闸3纪律）；trust_env=False=绕系统代理"}

    # ---------- R2-H host DNS+TCP 矩阵 ----------
    hosts = ["push2.eastmoney.com", "82.push2.eastmoney.com",
             "70.push2.eastmoney.com", "push2his.eastmoney.com",
             "hq.sinajs.cn"]
    matrix = []
    for h in hosts:
        row = {"host": h}
        t0 = time.time()
        try:
            ip = socket.gethostbyname(h)
            row["dns"] = ip
            row["dns_ms"] = round((time.time() - t0) * 1000, 1)
            t1 = time.time()
            s = socket.create_connection((h, 443), timeout=8)
            s.close()
            row["tcp443"] = "OK"
            row["tcp_ms"] = round((time.time() - t1) * 1000, 1)
        except Exception as e:
            row["error"] = str(e)[:160]
        matrix.append(row)
        print("H %-28s %s" % (h, json.dumps(row, ensure_ascii=False)))
    r2["host_matrix"] = matrix

    # ---------- R2-B1 东财 push2 主域直连（绕代理）全字段 ----------
    try:
        sess = requests.Session()
        sess.trust_env = False  # 关键：不吃系统代理
        url = ("https://push2.eastmoney.com/api/qt/stock/get?secid=1.600000"
               "&ut=fa5fd1943c7b386f172d6893dbfba10b&invt=2&fltt=2"
               "&fields=f43,f44,f45,f46,f47,f48,f57,f58,f60,f86,"
               "f19,f20,f18,f15,f16,f17,f11,f12,f13,f107,f116,f117")
        t0 = time.time()
        r = sess.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        j = (r.json() or {}).get("data") or {}
        r2["B1_direct"] = {
            "ok": r.status_code == 200 and j.get("f43") is not None,
            "http": r.status_code, "ms": round((time.time() - t0) * 1000, 1),
            "fields": sorted(j.keys()),
            "sample": {"f43最新价": j.get("f43"), "f57代码": j.get("f57"),
                       "f58名称": j.get("f58"), "f86行情时间戳": j.get("f86"),
                       "f19买一量": j.get("f19"), "f20买一价": j.get("f20"),
                       "f11卖一量": j.get("f11"), "f12卖一价": j.get("f12"),
                       "f47成交量": j.get("f47"), "f48成交额": j.get("f48")},
        }
        f86 = j.get("f86")
        if f86:
            qt = datetime.datetime.fromtimestamp(int(f86))
            r2["B1_direct"]["quote_time"] = str(qt)
            r2["B1_direct"]["delta_seconds"] = round(
                (datetime.datetime.now() - qt).total_seconds(), 1)
        print("B1_direct: %s" % json.dumps(r2["B1_direct"], ensure_ascii=False)[:400])
        sess.close()
    except Exception as e:
        r2["B1_direct"] = {"ok": False, "error": str(e)[:220]}
        print("B1_direct FAIL: %s" % e)

    # ---------- R2-B2 82.push2 clist 直连（akshare A1 的同上游、经代理失败的接口）----------
    try:
        sess = requests.Session()
        sess.trust_env = False
        url = ("https://82.push2.eastmoney.com/api/qt/clist/get?pn=1&pz=6000&po=1&np=1"
               "&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&invt=2&fid=f12"
               "&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23&fields=f2,f3,f5,f6,f12,f14")
        t0 = time.time()
        r = sess.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        d = ((r.json() or {}).get("data") or {})
        diff = d.get("diff") or []
        r2["B2_clist_direct"] = {
            "ok": r.status_code == 200 and len(diff) > 100,
            "http": r.status_code, "ms": round((time.time() - t0) * 1000, 1),
            "total": d.get("total"), "rows_returned": len(diff),
            "sample": diff[0] if diff else None,
            "note": "与 akshare A1 同一上游接口，本轮唯一差异=绕系统代理直连"
                    + ("；成功→根因在代理层" if len(diff) > 100 else "；仍失败→根因不在代理"),
        }
        print("B2_clist_direct: %s" % json.dumps(r2["B2_clist_direct"], ensure_ascii=False)[:400])
        sess.close()
    except Exception as e:
        r2["B2_clist_direct"] = {"ok": False, "error": str(e)[:220]}
        print("B2_clist_direct FAIL: %s" % e)

    # ---------- R2-C1 新浪批量 20 票 + 固定位置时间戳 ----------
    try:
        codes = ["sh600000", "sh600036", "sh601318", "sz000001", "sz000002",
                 "sz000651", "sz002594", "sh600519", "sh601899", "sz300750",
                 "sh600028", "sh601012", "sz002415", "sh688981", "sz300059",
                 "sh600900", "sz000876", "sh601728", "sz002475", "sh600104"]
        t0 = time.time()
        r = requests.get("https://hq.sinajs.cn/list=" + ",".join(codes),
                         timeout=10, headers={"User-Agent": "Mozilla/5.0",
                                              "Referer": "https://finance.sina.com.cn"})
        ms = round((time.time() - t0) * 1000, 1)
        lines = [ln for ln in r.text.strip().split("\n") if ln.strip()]
        parsed = []
        for ln in lines:
            var, _, rest = ln.partition("=")
            seg = rest.strip().strip('";').split(",")
            code = var.replace("var hq_str_", "").strip()
            item = {"code": code, "name": seg[0] if seg else None}
            if len(seg) >= 32:
                item.update({"今开": seg[1], "昨收": seg[2], "最新": seg[3],
                             "高": seg[4], "低": seg[5],
                             "成交量": seg[8], "买一": seg[9], "卖一": seg[19],
                             "行情日期": seg[30], "行情时间": seg[31]})
            parsed.append(item)
        r2["C1_batch"] = {
            "ok": r.status_code == 200 and len(parsed) == 20,
            "http": r.status_code, "ms": ms, "count": len(parsed),
            "complete": sum(1 for p in parsed if "行情时间" in p),
            "samples": parsed[:3],
            "note": "时间戳取固定位置 seg[30]=日期 seg[31]=时间（第2轮ad-hoc误用seg[-2/-1]已纠正）",
        }
        print("C1_batch: %s" % json.dumps(r2["C1_batch"], ensure_ascii=False)[:400])
    except Exception as e:
        r2["C1_batch"] = {"ok": False, "error": str(e)[:220]}
        print("C1_batch FAIL: %s" % e)

    # ---------- 合并落盘（把第 1 轮扁平字段移入 round1，保留原值）----------
    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    if "round1" not in data and "items" in data:
        data["round1"] = {k: data.pop(k) for k in
                          ("probe_start", "probe_end", "is_trading_session_note",
                           "items", "rate_limit", "latency") if k in data}
    data["round2"] = r2
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("落盘 %s round2 probe_time=%s" % (OUT, r2["probe_time"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
