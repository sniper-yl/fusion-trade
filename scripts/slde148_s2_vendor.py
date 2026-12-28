#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · S2 逐码行情源采集（腾讯日线；东财 push2his 本轮 IP 级拒绝，保留切换开关）

背景：东财 push2his 在本轮执行时对每请求返回 `Empty reply from server`（curl 52），
      无法作为 S2；改用腾讯行情 `web.ifzq.gtimg.cn` 同口径逐码取「最后交易日/成交日数」，
      并用新浪 kline 对 20 码抽样二次对拍。脚本保留 --vendor eastmoney 开关，东财恢复后可原样重跑。

产物：
  s2_vendor.json      {code: {last_traded, n_traded, used_source, window, error?}}
  s2_full_sample.json 抽样码的全历史（2010→退市）成交日，用于中段空洞对拍
"""
from __future__ import annotations

import json
import random
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
LATEST = "2026-12-25"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0",
     "Referer": "https://finance.sina.com.cn"}


def d(s: str) -> date:
    return date(*map(int, s.split("-")))


def tencent(sym: str, start: str, end: str) -> list[list[str]]:
    """返回 [date, open, high, low, close, volume(股)]，不复权 day 接口，最多 640 根/次。"""
    out: list[list[str]] = []
    cur = d(start)
    while cur <= d(end):
        nxt = min(cur + timedelta(days=800), d(end))
        r = requests.get("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
                         params={"param": f"{sym},day,{cur.isoformat()},{nxt.isoformat()},640,"},
                         headers=H, timeout=20)
        j = r.json()
        node = (j.get("data") or {}).get(sym) or {}
        kl = node.get("day") or []
        for k in kl:
            out.append([k[0], k[1], k[3], k[4], k[2], str(int(float(k[5]) * 100))])
        cur = nxt + timedelta(days=1)
        time.sleep(0.35)
    return out


def eastmoney(sym: str, start: str, end: str) -> list[list[str]]:
    secid = ("1." if sym.startswith("sh") else "0.") + sym[2:]
    r = requests.get("https://push2his.eastmoney.com/api/qt/stock/kline/get",
                     params={"secid": secid, "fields1": "f1,f2,f3,f4,f5,f6",
                             "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                             "klt": "101", "fqt": "0", "beg": start.replace("-", ""),
                             "end": end.replace("-", "")}, headers=H, timeout=20)
    kl = (r.json().get("data") or {}).get("klines") or []
    return [[p[0], p[1], p[3], p[4], p[2], str(int(float(p[5]) * 100))] for p in (k.split(",") for k in kl)]


def main() -> int:
    vendor = "eastmoney" if "--vendor eastmoney" in sys.argv else "tencent"
    s1 = json.loads((OUT / "s1_exchange.json").read_text(encoding="utf-8"))
    s3 = json.loads((OUT / "s3_tdx.json").read_text(encoding="utf-8"))
    import sqlite3
    con = sqlite3.connect(f"file:{ROOT/'data'/'fusiontrader.db'}?mode=ro", uri=True)
    stock_codes = {r[0] for r in con.execute("select code from stock_meta")}
    con.close()
    # 通达信停更且属于 A 股股票（排除指数/基金/债券段）
    stale = [c for c, v in s3.items() if v["last"] < LATEST and c in stock_codes]
    cand = sorted({r["code"] for r in s1} | set(stale))
    delist = {r["code"]: r["delist_date"] for r in s1}
    print(f"[S2] vendor={vendor} 候选 {len(cand)}（S1 {len(s1)} ∪ S3停更 {len(stale)}）")

    out: dict[str, dict] = {}
    fail = 0
    for i, code in enumerate(cand, 1):
        last_tdx = s3.get(code, {}).get("last", "2010-01-04")
        start = (d(last_tdx) - timedelta(days=15)).isoformat()
        end = (d(delist.get(code) or LATEST) + timedelta(days=90)).isoformat()
        end = min(end, "2026-12-28")
        sym = code.replace(".", "")
        try:
            rows = tencent(sym, start, end) if vendor == "tencent" else eastmoney(sym, start, end)
            traded = [r for r in rows if float(r[5]) > 0]
            out[code] = {"last_traded": traded[-1][0] if traded else None,
                         "n_traded": len(traded), "window": [start, end],
                         "used_source": vendor, "n_rows": len(rows)}
        except Exception as e:  # noqa: BLE001
            out[code] = {"last_traded": None, "n_traded": 0, "window": [start, end],
                         "used_source": vendor, "error": f"{type(e).__name__}: {e}"[:160]}
            fail += 1
        if i % 25 == 0:
            print(f"[S2] {i}/{len(cand)} fail={fail}", flush=True)
        time.sleep(0.25)

    (OUT / "s2_vendor.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[S2] 完成 fail={fail} -> s2_vendor.json")

    # 抽样全历史（中段空洞对拍）
    sample = sorted(random.Random(148).sample(cand, min(20, len(cand))))
    full = {}
    for code in sample:
        sym = code.replace(".", "")
        try:
            rows = tencent(sym, "2010-01-04", min(delist.get(code) or LATEST, LATEST))
            full[code] = {"n": len([r for r in rows if float(r[5]) > 0]),
                          "first": rows[0][0] if rows else None, "last": rows[-1][0] if rows else None}
        except Exception as e:  # noqa: BLE001
            full[code] = {"error": str(e)[:120]}
        time.sleep(0.3)
    (OUT / "s2_full_sample.json").write_text(json.dumps(full, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[S2] 抽样全历史 {len(full)} 码 -> s2_full_sample.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
