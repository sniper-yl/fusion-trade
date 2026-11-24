#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094 旁路 · 东财资金流排名接口每日快照采集（low-freq / no-proxy）。

基于 InStock 思路：用「全市场排名接口」替代「逐票历史接口」。
- 端点：push2.eastmoney.com/api/qt/clist/get（= akshare stock_individual_fund_flow_rank 底层）
- 指标：今日/3日/5日/10日 → 各 1 次请求，单次返回全市场快照
- 频次：每天 4 次请求，**低频到封禁阈值以下，单 IP 直连即可**
- 存储：独立表 `stock_l4_fund_flow_eastmoney_rank`，source=eastmoney_rank
  与逐票历史表 `stock_l4_fund_flow_eastmoney`(source=eastmoney) 完全隔离
- 口径：每日快照（今日/3日/5日/10日累计），**非逐日明细**；从部署日起每天攒一行，时间长了自然有历史

字段映射（clist 接口返回字段，以今日 indicator 为例）：
  f12 代码  f14 名称  f2 最新价  f3 涨跌幅
  f62 主力净额  f184 主力占比
  f66 超大单净额  f69 超大单占比
  f72 大单净额    f75 大单占比
  f78 中单净额    f81 中单占比
  f84 小单净额    f87 小单占比
3日/5日/10日对应 fid：f164/f166/f168/f170（净额）与 f165/f167/f169/f171（占比）

用法：
  python scripts/slde094_rank_fundflow.py                # 全指标跑一次（今日/3/5/10日）
  python scripts/slde094_rank_fundflow.py --indicators today,3day  # 只跑指定指标
  python scripts/slde094_rank_fundflow.py --stage ingest            # 落库（需先跑采集）
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

# —— 关键：清空代理，强制直连（必须在 import requests 之前）——
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

import requests  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "slde094_rank"
RAW_DIR = OUT_DIR / "raw"
PROD_DB = ROOT / "data" / "fusiontrader.db"

# 指标 → (fid净额, fid占比, 窗口标签, 存储前缀)
INDICATORS = {
    "today":  ("f62",  "f184", "today",  ""),      # 今日
    "3day":   ("f164", "f165", "3day",   "d3_"),   # 3日
    "5day":   ("f166", "f167", "5day",   "d5_"),   # 5日
    "10day":  ("f168", "f169", "10day",  "d10_"),  # 10日
}
TABLE = "stock_l4_fund_flow_eastmoney_rank"
SOURCE = "eastmoney_rank"
VENDOR = "eastmoney"

URL = "https://push2.eastmoney.com/api/qt/clist/get"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36"}

# 东财市场分组：沪主板+科创板+深主板+创业板
FS = "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23"
# 字段：代码 名称 最新价 涨跌幅 + 各指标净额/占比
BASE_FIELDS = "f12,f14,f2,f3"
# 所有可能用到的 fid
ALL_FIDS = "f62,f184,f66,f69,f72,f75,f78,f81,f84,f87," \
           "f164,f165,f166,f167,f168,f169,f170,f171"

REQ_TIMEOUT = 20
SLEEP_BETWEEN = 3.0  # 指标间隔 3s，避免连续触发限流


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    print("[%s] %s" % (_now(), msg), flush=True)


def _num(v):
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s == "-" or s.lower() == "nan":
        return None
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def fetch_rank(indicator, pz=6000):
    """抓取单个指标全市场快照，返回 list[dict]（含 code/name/price/pct_chg + 各档净额占比）。"""
    fid_amt, fid_pct, win, prefix = INDICATORS[indicator]
    fields = BASE_FIELDS + "," + ALL_FIDS
    params = {
        "pn": "1", "pz": str(pz), "po": "1", "np": "1",
        "fltt": "2", "invt": "2", "fid": fid_amt, "fs": FS,
        "fields": fields,
    }
    _log("抓取 %s (indicator=%s fid_amt=%s fid_pct=%s)..." % (win, indicator, fid_amt, fid_pct))
    r = requests.get(URL, params=params, headers=HEADERS, timeout=REQ_TIMEOUT)
    r.raise_for_status()
    data = r.json().get("data") or {}
    total = data.get("total", 0)
    rows = data.get("diff") or []
    _log("  总股数=%d 本次返回=%d 行" % (total, len(rows)))
    out = []
    for s in rows:
        code = s.get("f12")
        if not code:
            continue
        exch = "sh" if code.startswith("6") or code.startswith("688") else "sz"
        full = "%s.%s" % (exch, code)
        rec = {
            "code": full,
            "source": SOURCE,
            "vendor": VENDOR,
            "indicator": indicator,
            "trade_date": datetime.date.today().isoformat(),  # 快照日期
            "name": s.get("f14"),
            "close": _num(s.get("f2")),
            "pct_chg": _num(s.get("f3")),
            "as_of": _now(),
        }
        # 通用字段（今日指标也在 ALL_FIDS 里）
        for f in ("f62","f184","f66","f69","f72","f75","f78","f81","f84","f87",
                  "f164","f165","f166","f167","f168","f169","f170","f171"):
            rec[prefix + f] = _num(s.get(f))
        out.append(rec)
    return out


def write_raw_csv(indicator, rows):
    """写原始 CSV 留痕。"""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fn = RAW_DIR / ("rank_%s_%s.csv" % (indicator, datetime.date.today().isoformat()))
    if not rows:
        return fn
    cols = list(rows[0].keys())
    with open(fn, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    _log("  原始写入 %s (%d 行)" % (fn.name, len(rows)))
    return fn


def build_table_sql():
    """建表 SQL：PK(code, trade_date, indicator) 存多指标快照。"""
    cols = [
        "code TEXT NOT NULL",
        "trade_date TEXT NOT NULL",
        "indicator TEXT NOT NULL",  # today/3day/5day/10day
        "name TEXT",
        "close REAL",
        "pct_chg REAL",
        # 今日
        "main_net_inflow REAL", "main_net_inflow_pct REAL",
        "super_large_net_inflow REAL", "super_large_net_inflow_pct REAL",
        "large_net_inflow REAL", "large_net_inflow_pct REAL",
        "medium_net_inflow REAL", "medium_net_inflow_pct REAL",
        "small_net_inflow REAL", "small_net_inflow_pct REAL",
        # 3日
        "d3_main_net_inflow REAL", "d3_main_net_inflow_pct REAL",
        "d3_super_large_net_inflow REAL", "d3_super_large_net_inflow_pct REAL",
        "d3_large_net_inflow REAL", "d3_large_net_inflow_pct REAL",
        "d3_medium_net_inflow REAL", "d3_medium_net_inflow_pct REAL",
        "d3_small_net_inflow REAL", "d3_small_net_inflow_pct REAL",
        # 5日
        "d5_main_net_inflow REAL", "d5_main_net_inflow_pct REAL",
        "d5_super_large_net_inflow REAL", "d5_super_large_net_inflow_pct REAL",
        "d5_large_net_inflow REAL", "d5_large_net_inflow_pct REAL",
        "d5_medium_net_inflow REAL", "d5_medium_net_inflow_pct REAL",
        "d5_small_net_inflow REAL", "d5_small_net_inflow_pct REAL",
        # 10日
        "d10_main_net_inflow REAL", "d10_main_net_inflow_pct REAL",
        "d10_super_large_net_inflow REAL", "d10_super_large_net_inflow_pct REAL",
        "d10_large_net_inflow REAL", "d10_large_net_inflow_pct REAL",
        "d10_medium_net_inflow REAL", "d10_medium_net_inflow_pct REAL",
        "d10_small_net_inflow REAL", "d10_small_net_inflow_pct REAL",
        "source TEXT NOT NULL DEFAULT '%s'" % SOURCE,
        "vendor TEXT NOT NULL DEFAULT '%s'" % VENDOR,
        "as_of TEXT",
        "ingested_at TEXT",
        "PRIMARY KEY (code, trade_date, indicator)"
    ]
    return "CREATE TABLE IF NOT EXISTS %s (\n    %s\n)" % (TABLE, ",\n    ".join(cols))


def ingest_raw():
    """读 raw CSV 全部写入主库（INSERT OR REPLACE，幂等可重跑）。"""
    csvs = sorted(RAW_DIR.glob("rank_*.csv"))
    if not csvs:
        _log("无 raw CSV，请先跑采集")
        return
    all_rows = []
    for fp in csvs:
        with open(fp, "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                all_rows.append(r)
    if not all_rows:
        _log("raw 为空")
        return
    _log("入库 %d 行（来自 %d 个 CSV）" % (len(all_rows), len(csvs)))
    con = sqlite3.connect(PROD_DB)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(build_table_sql())
    con.execute("CREATE INDEX IF NOT EXISTS ix_%s_code ON %s(code)" % (TABLE, TABLE))
    con.execute("CREATE INDEX IF NOT EXISTS ix_%s_date ON %s(trade_date)" % (TABLE, TABLE))
    # 取列名（去掉非列字段）
    ignore = {"source", "vendor", "as_of", "ingested_at"}
    cols = [c for c in all_rows[0].keys() if c not in ignore]
    ph = ",".join("?" * len(cols))
    ingested = _now()
    payload = []
    for r in all_rows:
        row = [r.get(c) for c in cols]
        row += [SOURCE, VENDOR, r.get("as_of"), ingested]
        payload.append(row)
    all_cols = cols + ["source", "vendor", "as_of", "ingested_at"]
    con.executemany("INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (TABLE, ",".join(all_cols), ph), payload)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0]
    con.close()
    _log("入库完成，表总行数=%d" % n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indicators", default="today,3day,5day,10day",
                    help="逗号分隔：today,3day,5day,10day")
    ap.add_argument("--stage", choices=["fetch", "ingest", "all"], default="all",
                    help="fetch=只采集写raw, ingest=只入库, all=两步连跑")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    inds = [i.strip() for i in args.indicators.split(",") if i.strip()]
    for ind in inds:
        if ind not in INDICATORS:
            _log("未知指标 %s，跳过" % ind)

    if args.stage in ("fetch", "all"):
        _log("=== 采集阶段 ===")
        for ind in inds:
            if ind not in INDICATORS:
                continue
            rows = fetch_rank(ind)
            write_raw_csv(ind, rows)
            if ind != inds[-1]:
                time.sleep(SLEEP_BETWEEN)
        _log("=== 采集完成 ===")

    if args.stage in ("ingest", "all"):
        _log("=== 入库阶段 ===")
        ingest_raw()
        _log("=== 全部完成 ===")


if __name__ == "__main__":
    sys.exit(main())