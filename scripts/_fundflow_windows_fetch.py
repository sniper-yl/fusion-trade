# -*- coding: utf-8 -*-
"""Windows 端 fundflow 回补抓取脚本（换 IP 抓东财 daykline）。

⚠️ 已废弃（DEPRECATED，2026-12-05 · DS-DE-267 R7-3）：
    新浪历史端点 MoneyFlow.ssl_qsfx_lscjfb 在 80 本机直连可用，无需跨机抓取东财。
    本脚本与 universe CSV 留档不删（R7-3），仅作历史参考，勿再执行。

用法：
  python _fundflow_windows_fetch.py --universe universe_20261204.csv \
      --start 2026-11-30 --end 2026-12-02 --out fundflow_1130_1202.csv

依赖：Python 3.10+ 标准库（urllib），无需 pip install。
输出：CSV，列 = code,trade_date,main_net_inflow,...,pct_chg（13 列，同东财 klines 顺序）。
"""
import argparse
import csv
import json
import random
import sys
import time
import urllib.request
import urllib.error

URL = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
       "?lmt=0&klt=101&secid={secid}"
       "&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"
       "&ut=b2884a393a59ad64002292a3e90d46a5")
MARKET_MAP = {"sh": "1", "sz": "0"}
REQ_TIMEOUT = 30
SLEEP_BASE = 6.0  # 东财限流 6s±40% batch


def secid_for(code: str) -> str:
    mkt, num = code.split(".", 1)
    return f"{MARKET_MAP.get(mkt, '0')}.{num}"


def fetch_one(code: str) -> list:
    """返回该 code 的 klines 列表（每行逗号分隔 13 字段）。"""
    url = URL.format(secid=secid_for(code))
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://data.eastmoney.com/",
    })
    try:
        with urllib.request.urlopen(req, timeout=REQ_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return (data.get("data") or {}).get("klines") or []
    except Exception as e:
        print(f"  [ERR] {code}: {type(e).__name__}: {e}", file=sys.stderr)
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", required=True, help="股票代码清单 CSV（首列 code）")
    ap.add_argument("--start", required=True, help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="结束日 YYYY-MM-DD")
    ap.add_argument("--out", required=True, help="输出 CSV 路径")
    args = ap.parse_args()

    codes = []
    with open(args.universe, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            codes.append(row["code"].strip())
    print(f"宇宙 {len(codes)} 只，目标区间 {args.start} ~ {args.end}")

    tgt = {args.start, args.end}
    # 逐日补：start~end 之间的交易日由东财 klines 一次全返回，按日期过滤
    rows = []
    ok = fail = 0
    for i, code in enumerate(codes, 1):
        klines = fetch_one(code)
        if klines:
            for line in klines:
                p = line.split(",")
                if len(p) >= 13 and p[0] in tgt:
                    rows.append([code, p[0], p[1], p[2], p[3], p[4], p[5],
                                p[6], p[7], p[8], p[9], p[10], p[11], p[12]])
            ok += 1
        else:
            fail += 1
        if i % 100 == 0:
            print(f"  进度 {i}/{len(codes)} ok={ok} fail={fail} rows={len(rows)}")
        time.sleep(SLEEP_BASE * (1 + random.uniform(-0.4, 0.4)))

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "trade_date", "main_net_inflow", "small_net_inflow",
                    "medium_net_inflow", "large_net_inflow", "super_large_net_inflow",
                    "main_net_inflow_pct", "small_net_inflow_pct", "medium_net_inflow_pct",
                    "large_net_inflow_pct", "super_large_net_inflow_pct", "close", "pct_chg"])
        w.writerows(rows)
    print(f"完成：ok={ok} fail={fail} rows={len(rows)} → {args.out}")
    if fail > len(codes) * 0.1:
        print("⚠️ 失败率 >10%，检查网络/WAF 是否仍封", file=sys.stderr)


if __name__ == "__main__":
    main()
