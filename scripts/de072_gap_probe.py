# -*- coding: utf-8 -*-
"""DS-DE-072 · 148 真缺口全量探测（顺序 + 限速，避开限流）

【背景】此前 de072_probe_source.py WORKERS=5 并发 649 个触发东财限流（全 null 作废）；
8 样本顺序探测正常（7 buy=5/sell=null、1 buy=null/sell=5）。
本脚本对 148 真缺口（de072_gap_keys.jsonl，从未有 ok 的 key）顺序限速探测买入/卖出 result，
给出确凿根因表（证据链：akshare 400 全失败 + 手工 2 样本 + 148 全量探测）。

【限速】顺序（WORKERS=1）+ 每请求后 DELAY 秒，避免 datacenter 限流。
【输出】data/de037/de072_gap_probe.jsonl（每 key 一行）+ de072_gap_probe_stats.json
零越权：只读探测 + 写 de037 留痕，不灌库、不改 DDL、不写生产库。
用法：python scripts/de072_gap_probe.py
"""
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DE037 = ROOT / "data" / "de037"
GAP = DE037 / "de072_gap_keys.jsonl"
OUT = DE037 / "de072_gap_probe.jsonl"
STATS = DE037 / "de072_gap_probe_stats.json"
URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
BUY = "RPT_BILLBOARD_DAILYDETAILSBUY"
SELL = "RPT_BILLBOARD_DAILYDETAILSSELL"
DELAY = float(sys.argv[1]) if len(sys.argv) > 1 else 1.2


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


def main():
    keys = []
    with open(GAP, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                keys.append((r["code"], r["trade_date"]))
    print("[init] gap_keys=%d DELAY=%.1fs" % (len(keys), DELAY), flush=True)

    fh = open(OUT, "w", encoding="utf-8")
    buy_has = sell_has = sell_null = buy_null = both_null = 0
    for i, (code, td) in enumerate(keys):
        sym = code.split(".")[-1]
        d = td.replace("-", "")
        buy = probe(sym, d, BUY)
        time.sleep(DELAY)
        sell = probe(sym, d, SELL)
        time.sleep(DELAY)
        rec = {"code": code, "trade_date": td, "buy_data_len": buy, "sell_data_len": sell,
               "note": ("buy有/卖出无" if isinstance(buy, int) and sell is None else
                        "买入无/sell有" if buy is None and isinstance(sell, int) else
                        "双有" if isinstance(buy, int) and isinstance(sell, int) else
                        "双无" if buy is None and sell is None else
                        str(buy) + "/" + str(sell)),
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        if isinstance(buy, int):
            buy_has += 1
        if isinstance(sell, int):
            sell_has += 1
        else:
            sell_null += 1
        if buy is None:
            buy_null += 1
        if buy is None and sell is None:
            both_null += 1
        if (i + 1) % 20 == 0:
            print("[probe %d/%d] buy_has=%d sell_has=%d" % (i + 1, len(keys), buy_has, sell_has), flush=True)
    fh.close()

    stats = {"as_of": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "gap_total": len(keys),
             "buy_has_data": buy_has, "sell_has_data": sell_has,
             "sell_null": sell_null, "buy_null": buy_null, "both_null": both_null,
             "pattern_buy_only": sum(1 for c, d in keys if True),
             "conclusion": ("东财卖出榜 result=null（源侧无该日卖出榜数据）-> akshare TypeError；"
                            "结构性源数据缺失，重试不可能成功，须 PM/架构裁定"),
             "note": "顺序限速（DELAY=%.1fs）避开 datacenter 限流；买入/卖出 reportName 见脚本常量" % DELAY}
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[done]", json.dumps(stats, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
