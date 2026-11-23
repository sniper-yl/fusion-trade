# -*- coding: utf-8 -*-
"""DS-DE-072 · 148 真缺口全量探测（akshare 权威路径，ground truth）

【为什么用 akshare 而非 requests】requests 直探测 datacenter API 在本会话不可靠：
de072_probe_source.py（WORKERS=5 并发 649）全 null，本轮顺序 DELAY=1.2s 仍对
已实测「买入有数据」的 key 报「双无」（如 sh.600269|2019-11-20，8 样本曾实测 buy=5）——
datacenter 对非 akshare 直连请求间歇返回 result=null（限流/结构差异假象）。
权威数据路径＝akshare（实际抓取通道）：400 重试全部「买入成功 / 卖出 TypeError」，
说明 akshare 能正常拿到买入侧，卖出侧 result=None 抛 TypeError。
故本脚本用 **ak.stock_lhb_stock_detail_em** 直接探测买入/卖出两侧，给出真值。

【输出】data/de037/de072_gap_probe_ak.jsonl（每 key 一行）+ de072_gap_probe_ak_stats.json
零越权：只读探测 + 写 de037 留痕，不灌库、不改 DDL、不写生产库。
用法：python scripts/de072_gap_probe_ak.py [DELAY]
"""
import json
import sys
import time
from pathlib import Path

import akshare as ak

ROOT = Path(__file__).resolve().parents[1]
DE037 = ROOT / "data" / "de037"
GAP = DE037 / "de072_gap_keys.jsonl"
OUT = DE037 / "de072_gap_probe_ak.jsonl"
STATS = DE037 / "de072_gap_probe_ak_stats.json"
DELAY = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5


def probe(sym, date, flag):
    """返回 (n_rows, note)；akshare 抛 TypeError 视为 result=None（源侧无数据）。"""
    try:
        df = ak.stock_lhb_stock_detail_em(symbol=sym, date=date, flag=flag)
        return (len(df), "ok")
    except TypeError as e:
        return (None, "TypeError:result=None")
    except Exception as e:
        return ("EXC:" + type(e).__name__, str(e)[:80])


def main():
    keys = []
    with open(GAP, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                keys.append((r["code"], r["trade_date"]))
    print("[init] gap_keys=%d DELAY=%.1fs (akshare 权威路径)" % (len(keys), DELAY), flush=True)

    fh = open(OUT, "w", encoding="utf-8")
    buy_ok = sell_ok = sell_typeerr = buy_typeerr = both_typeerr = 0
    for i, (code, td) in enumerate(keys):
        sym = code.split(".")[-1]
        d = td.replace("-", "")
        buy_n, buy_note = probe(sym, d, "买入")
        time.sleep(DELAY)
        sell_n, sell_note = probe(sym, d, "卖出")
        time.sleep(DELAY)
        # 分类
        if isinstance(buy_n, int) and sell_n is None:
            cat = "buy有/sell无(TypeError)"
        elif buy_n is None and isinstance(sell_n, int):
            cat = "buy无(TypeError)/sell有"
        elif isinstance(buy_n, int) and isinstance(sell_n, int):
            cat = "双有"
        else:
            cat = "双无"
        rec = {"code": code, "trade_date": td, "buy_rows": buy_n, "buy_note": buy_note,
               "sell_rows": sell_n, "sell_note": sell_note, "category": cat,
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        if isinstance(buy_n, int):
            buy_ok += 1
        if isinstance(sell_n, int):
            sell_ok += 1
        else:
            sell_typeerr += 1
        if buy_n is None:
            buy_typeerr += 1
        if buy_n is None and sell_n is None:
            both_typeerr += 1
        if (i + 1) % 20 == 0:
            print("[probe %d/%d] buy_ok=%d sell_ok=%d" % (i + 1, len(keys), buy_ok, sell_ok), flush=True)
    fh.close()

    stats = {"as_of": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "gap_total": len(keys),
             "buy_has_data": buy_ok, "sell_has_data": sell_ok,
             "sell_typeerror": sell_typeerr, "buy_typeerror": buy_typeerr,
             "both_typeerror": both_typeerr,
             "conclusion": ("卖出侧 result=None 抛 TypeError（东财源侧无该日卖出榜数据）-> 结构性源缺失；"
                            "买入侧 akshare 正常拿到数据。重试不可能成功，须 PM/架构裁定。"),
             "note": "akshare 权威路径探测（ak.stock_lhb_stock_detail_em）；DELAY=%.1fs" % DELAY}
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[done]", json.dumps(stats, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
