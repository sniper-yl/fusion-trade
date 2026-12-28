#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · S2 失败码重试（新浪日线降级源，带退避重试）

腾讯主源在 380 码串行采集到第 180 码后被限流（fail 从 2 跳到 201）。
本脚本只处理 s2_vendor.json 中 error/last_traded 为空的码，改用新浪
`CN_MarketData.getKLineData`（datalen=1023，覆盖退市前 4 年，足够尾部对拍），
逐码退避重试 3 次，used_source 标记 tencent/sina/fail。
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0",
     "Referer": "https://finance.sina.com.cn"}


def d(s: str) -> date:
    return date(*map(int, s.split("-")))


def sina(sym: str, start: str) -> list[list[str]]:
    r = requests.get("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                     "CN_MarketData.getKLineData",
                     params={"symbol": sym, "scale": 240, "ma": "no", "datalen": 1023},
                     headers=H, timeout=20)
    data = json.loads(r.text)
    return [[x["day"], x["open"], x["high"], x["low"], x["close"], str(int(float(x["volume"])))]
            for x in data if x["day"] >= start]


def main() -> int:
    fp = OUT / "s2_vendor.json"
    data = json.loads(fp.read_text(encoding="utf-8"))
    todo = [c for c, v in data.items() if v.get("last_traded") is None or v.get("error")]
    print(f"[retry] 待重试 {len(todo)} / {len(data)}")
    (OUT / "s2_vendor_tencent.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    fixed = fail = 0
    for i, code in enumerate(todo, 1):
        sym = code.replace(".", "")
        start = data[code].get("window", ["2010-01-04", "2026-12-28"])[0]
        rows = None
        for attempt, wait in enumerate((1.5, 4, 9), 1):
            try:
                rows = sina(sym, start)
                break
            except Exception as e:  # noqa: BLE001
                data[code]["error"] = f"sina#{attempt} {type(e).__name__}: {e}"[:160]
                time.sleep(wait)
        if rows is not None:
            traded = [r for r in rows if float(r[5]) > 0]
            data[code] = {"last_traded": traded[-1][0] if traded else None,
                          "n_traded": len(traded), "window": data[code].get("window"),
                          "used_source": "sina", "n_rows": len(rows)}
            fixed += 1
        else:
            data[code]["used_source"] = "fail"
            fail += 1
        if i % 20 == 0:
            print(f"[retry] {i}/{len(todo)} fixed={fixed} fail={fail}", flush=True)
        time.sleep(0.9)

    fp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print("[retry] 源分布", Counter(v.get("used_source") for v in data.values()))
    print(f"[retry] 完成 fixed={fixed} fail={fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
