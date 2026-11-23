# -*- coding: utf-8 -*-
"""DS-DE-014 六项登记单 · 候选接口小量探测（第1轮，每接口≤1次，累计≤3次）。
只读探测，不拉数入库，记录返回列与可得性，为登记单第④⑤⑥项留痕。
"""
import json
import time
from datetime import datetime

import akshare as ak

RESULTS = {}
LOG = []


def probe(name, fn, *args, **kwargs):
    t0 = time.time()
    try:
        df = fn(*args, **kwargs)
        ms = round((time.time() - t0) * 1000, 1)
        cols = list(df.columns) if hasattr(df, "columns") else None
        rows = len(df) if hasattr(df, "__len__") else None
        sample = df.head(2).to_dict("records") if hasattr(df, "to_dict") else None
        RESULTS[name] = {"ok": True, "http": 200, "ms": ms, "rows": rows,
                         "cols": cols, "sample": sample[:1] if sample else None}
        LOG.append(f"[{name}] OK rows={rows} ms={ms} cols={cols[:8] if cols else None}")
    except Exception as e:
        ms = round((time.time() - t0) * 1000, 1)
        RESULTS[name] = {"ok": False, "error": str(e)[:200], "ms": ms}
        LOG.append(f"[{name}] FAIL {str(e)[:120]} ms={ms}")


def safe_attr(attr):
    return getattr(ak, attr, None)


now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print(f"=== DS-DE-014 探测第1轮 @ {now} ===", flush=True)

calls = [
    ("DATA-033/037-stock_zh_a_spot_em", safe_attr("stock_zh_a_spot_em")),
    ("DATA-033-stock_zt_pool_em", safe_attr("stock_zt_pool_em")),
    ("DATA-036-stock_zh_a_margin_em", safe_attr("stock_zh_a_margin_em")),
    ("DATA-036-stock_zh_a_margin_daily", safe_attr("stock_zh_a_margin_daily")),
    ("DATA-035-stock_zh_a_chips", safe_attr("stock_zh_a_chips")),
    ("DATA-038-stock_fund_stock_holder", safe_attr("stock_fund_stock_holder")),
    ("DATA-038-stock_zh_a_gdhs", safe_attr("stock_zh_a_gdhs")),
    ("DATA-034-stock_zh_a_zdt_pool", safe_attr("stock_zh_a_zdt_pool")),
]
for name, fn in calls:
    if fn is None:
        RESULTS[name] = {"ok": False, "error": "接口不存在（akshare无此属性）", "ms": 0}
        LOG.append(f"[{name}] FAIL 接口不存在（akshare无此属性） ms=0")
    else:
        probe(name, fn)
    time.sleep(0.5)

print("\n=== 汇总 ===", flush=True)
for k, v in RESULTS.items():
    status = "OK" if v.get("ok") else "FAIL"
    cols = v.get("cols")
    print(f"{status:4} {k:38} rows={v.get('rows')} cols={cols[:6] if cols else None} err={v.get('error','')[:60]}", flush=True)

out = {"probe_at": now, "round": 1, "results": RESULTS, "log": LOG}
with open("data/data_completion/de014_probe_round1.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print("\n已写入 data/data_completion/de014_probe_round1.json", flush=True)
