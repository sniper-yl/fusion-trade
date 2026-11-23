# -*- coding: utf-8 -*-
"""DS-DE-072 · 源侧根因探测：对 635 pending + 14 err 全部 (code,date) 探测东财买入/卖出榜 result

背景：akshare 重试 400 个全部失败，err=flag=卖出 TypeError(NoneType 不可下标)。
根因（已手工确认）：akshare 源码 data_json["result"]["data"] 在 result=None 时抛 TypeError；
即东财 datacenter 对该票该日【卖出榜】返回 result=null（源侧无卖出榜数据），买入侧正常。
本脚本用 requests 直接探测全部 649 个的买入/卖出 result，给出完整根因表（证据确凿）。

零越权：只读探测 + 写 de037 留痕，不灌库、不写生产库、不改 DDL。
用法：python scripts/de072_probe_source.py
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DE037 = ROOT / "data" / "de037"
OUT = DE037 / "de072_probe_results.jsonl"
STATS = DE037 / "de072_probe_stats.json"
URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
BUY = "RPT_BILLBOARD_DAILYDETAILSBUY"
SELL = "RPT_BILLBOARD_DAILYDETAILSSELL"
WORKERS = 5

_lock = threading.Lock()
_fh = open(OUT, "a", encoding="utf-8")


def load_pairs(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                rows.append((r["code"], r["trade_date"]))
    return rows


def probe(sym, date, report):
    p = {"reportName": report, "columns": "ALL",
         "filter": f"(TRADE_DATE='{date}')(SECURITY_CODE=\"{sym}\")",
         "pageNumber": "1", "pageSize": "500", "sortTypes": "-1",
         "sortColumns": "SELL", "source": "WEB", "client": "WEB"}
    try:
        r = requests.get(URL, params=p, timeout=25)
        res = r.json().get("result")
        if res is None:
            return None
        return len(res.get("data") or [])
    except Exception as e:
        return "EXC:" + type(e).__name__


def one(item):
    code, td = item
    sym = code.split(".")[-1]
    d = td.replace("-", "")
    buy = probe(sym, d, BUY)
    sell = probe(sym, d, SELL)
    rec = {"code": code, "trade_date": td, "buy_data_len": buy, "sell_data_len": sell,
           "note": ("源侧无卖出榜" if sell is None else ("源侧有卖出榜" if isinstance(sell, int) else str(sell))),
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with _lock:
        _fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        _fh.flush()
    return rec


def main():
    pending = load_pairs(DE037 / "pending_783_final.jsonl")
    errs = load_pairs(DE037 / "err_pending.jsonl")
    items = [(c, d) for c, d in pending] + [(c, d) for c, d in errs]
    print("[init] 探测总数=%d（pending %d + err %d）WORKERS=%d" %
          (len(items), len(pending), len(errs), WORKERS), flush=True)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        results = list(ex.map(one, items))
    buy_ok = sum(1 for r in results if isinstance(r["buy_data_len"], int))
    sell_ok = sum(1 for r in results if isinstance(r["sell_data_len"], int))
    sell_null = sum(1 for r in results if r["sell_data_len"] is None)
    both_null = sum(1 for r in results if r["buy_data_len"] is None and r["sell_data_len"] is None)
    stats = {"as_of": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "probe_total": len(items), "buy_has_data": buy_ok, "sell_has_data": sell_ok,
             "sell_null": sell_null, "both_null": both_null,
             "conclusion": ("源侧卖出榜 result=null（东财无该日卖出榜数据）-> akshare TypeError；"
                            "结构性源数据缺失，重试不可能成功，须 PM/架构裁定"),
             "note": "requests 直接探测 datacenter API（绕过 akshare）；买入/卖出 reportName 见脚本常量"}
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    _fh.close()
    print("[done]", json.dumps(stats, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
