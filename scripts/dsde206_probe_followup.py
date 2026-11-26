#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-206 跟进探针（限频友好版）：mode ∈ {pytdx, sina, em}。

背景：初轮 dsde206_source_probe.py 发现东财 push2 对本 IP 开盘窗内即限流
（akshare 报 Push2RateLimitError），60s 轮询过密。本脚本按单发节奏补充实测：
  pytdx —— 拓宽经典 HQ 服务器列表，TCP 预筛 + get_security_quotes 逐节点诊断；
  sina  —— 追加样本轮次（凑满 3-5 次开盘时段实测）；
  em    —— 冷却后单发最小面：push2 stock/get ×1 票 + akshare spot_em ×1 次。
结果续写同一 probe_raw.jsonl。
"""
import json
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "dsde206" / "probe_raw.jsonl"
SYMBOLS = [("600519.SH", 1, "sh600519", "1.600519"),
           ("000933.SZ", 0, "sz000933", "0.000933"),
           ("603235.SH", 1, "sh603235", "1.603235")]

# 经典 TDX HQ 节点（pytdx 自带 hosts 偏旧，混入历年华东/华北电信联通节点）
TDX_SERVERS = [
    ("115.238.56.198", 7709), ("180.153.18.170", 7709), ("202.108.253.130", 7709),
    ("60.28.23.80", 7709), ("218.108.47.69", 7709), ("14.215.128.18", 7709),
    ("124.71.85.91", 7709), ("119.147.212.81", 7709),
]


def rec(candidate, rnd, ok, latency_ms=None, rows=None, detail=None, err=None):
    line = {"candidate": candidate, "round": rnd, "wallclock":
            datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "ok": ok, "latency_ms": latency_ms, "rows": rows, "detail": detail, "err": err}
    with open(RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps({k: line[k] for k in ("candidate", "round", "ok", "latency_ms", "err")},
                     ensure_ascii=False)[:400], flush=True)


def probe_sina(rnd):
    import requests
    codes = ",".join(s[2] for s in SYMBOLS)
    t0 = time.perf_counter()
    try:
        r = requests.get(f"http://hq.sinajs.cn/list={codes}",
                         headers={"Referer": "https://finance.sina.com.cn",
                                  "User-Agent": "Mozilla/5.0"}, timeout=10)
        r.encoding = "gbk"
        lat = (time.perf_counter() - t0) * 1000
        lines = [ln for ln in r.text.strip().split("\n") if '="' in ln]
        parsed = {}
        for ln in lines:
            name, payload = ln.split('="', 1)
            p = payload.rstrip('";').split(",")
            parsed[name.split("_")[-1]] = {"price": p[3], "quote_date": p[30], "quote_time": p[31],
                                           "bid1": p[11] + "/" + p[10], "ask1": p[21] + "/" + p[20],
                                           "vol": p[8], "amount": p[9]}
        rec("D_sina_rt", rnd, len(parsed) == 3, round(lat), len(parsed), {"parsed": parsed})
    except Exception as e:  # noqa: BLE001
        rec("D_sina_rt", rnd, False, err=f"{type(e).__name__}: {str(e)[:200]}")


def probe_pytdx(rnd):
    from pytdx.hq import TdxHq_API
    stocks = [(m, c.split(".")[0]) for c, m, _, _ in SYMBOLS]
    diag = []
    for ip, port in TDX_SERVERS:
        try:
            s = socket.create_connection((ip, port), timeout=4); s.close()
        except Exception as e:  # noqa: BLE001
            diag.append(f"{ip} tcp_fail {type(e).__name__}"); continue
        api = TdxHq_API()
        t0 = time.perf_counter()
        try:
            with api.connect(ip, port, time_out=6):
                cnt = api.get_security_count(1)          # 连通性 sanity
                data = api.get_security_quotes(stocks)
            lat = (time.perf_counter() - t0) * 1000
            if data and len(data) == 3:
                d0 = data[-1]
                rec("C_pytdx_hq", rnd, True, round(lat), len(data),
                    {"server": f"{ip}:{port}", "sh_count": cnt,
                     "keys": sorted(d0.keys()),
                     "sample_603235": d0,
                     "has_server_ts": any(k in d0 for k in ("utime", "time", "last_updated_time"))})
                return
            diag.append(f"{ip} tcp_ok conn_ok count={cnt} quotes_empty={not data}")
        except Exception as e:  # noqa: BLE001
            diag.append(f"{ip} api_fail {type(e).__name__}: {str(e)[:100]}")
        finally:
            try:
                api.disconnect()
            except Exception:  # noqa: BLE001
                pass
    rec("C_pytdx_hq", rnd, False, err="; ".join(diag))


def probe_em(rnd):
    import requests
    hdr = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}
    sess = requests.Session(); sess.trust_env = False
    t0 = time.perf_counter()
    try:
        u = ("https://push2.eastmoney.com/api/qt/stock/get?secid=1.603235"
             "&fields=f43,f44,f45,f46,f47,f48,f57,f58,f60,f86,f107,f168,f170")
        j = sess.get(u, headers=hdr, timeout=10).json()
        lat = (time.perf_counter() - t0) * 1000
        d = j.get("data")
        rec("B_push2_stock_get", rnd, bool(d), round(lat), 1 if d else 0,
            {"mode": "冷却后单发(1票)", "sample_603235": d})
    except Exception as e:  # noqa: BLE001
        rec("B_push2_stock_get", rnd, False, err=f"冷却后复测 {type(e).__name__}: {str(e)[:200]}")
    t0 = time.perf_counter()
    try:
        import akshare as ak
        df = ak.stock_zh_a_spot_em()
        lat = (time.perf_counter() - t0) * 1000
        sub = df[df["代码"].astype(str) == "603235"]
        rec("A_akshare_spot_em", rnd, True, round(lat), len(df),
            {"mode": "冷却后单发", "n_cols": len(df.columns), "columns": list(df.columns),
             "sample_603235": sub.to_dict("records")})
    except Exception as e:  # noqa: BLE001
        rec("A_akshare_spot_em", rnd, False, err=f"冷却后复测 {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "sina"
    rnd = sys.argv[2] if len(sys.argv) > 2 else "F"
    {"sina": probe_sina, "pytdx": probe_pytdx, "em": probe_em}[mode](
        rnd if str(rnd).isdigit() else 90 + len(mode))
