#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · 退市清单三源采集 + 北交所文件盘点（只读采集，写缓存）

三源（派单 §一.1 / §三.1）：
  S1 交易所公告：上交所终止上市公司（akshare stock_info_sh_delist）+
                 深交所终止上市公司（akshare stock_info_sz_delist）
  S2 东财行情：逐码历史日线（push2his kline；限流时降级 baostock 并逐码标记 used_source）
  S3 通达信退市板块：本地 vipdoc 日线文件最后bar（停更=退市/长停）

北交所（派单 §一.3）：本地 /home/super/tdx_data/new_tdx/vipdoc/bj/lday/*.day 盘点，
  代码段 920xxx=股票（价格 ~元），899xxx/810xxx=指数段（价格 ~1000/10000，排除并记录）。

产物（缓存，均在 data/slde148/ 下，data 域不进 git）：
  s1_exchange.json   交易所两表原始记录
  s3_tdx.json        通达信本地最后 bar / 记录数 / 文件 mtime
  bj_inventory.json  北交所文件盘点（含排除段）
  hist/<code>.json   S2 逐码历史（baostock 或 eastmoney 原始行）
  s2_last.json       S2 逐码最后交易日 + 使用源 + 失败原因
"""
from __future__ import annotations

import json
import os
import struct
import sys
import time
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
TDX = Path("/home/super/tdx_data/new_tdx")
LATEST = "2026-12-25"  # stock_daily 当前最大交易日（2026-12-28 只读实测）


def iso_day(v: int) -> str:
    s = str(v)
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def day_num(s: str) -> int:
    return int(s.replace("-", ""))


# ---------------- S1 交易所 ----------------
def fetch_s1() -> list[dict]:
    import akshare as ak
    rows: list[dict] = []
    sse = ak.stock_info_sh_delist()
    for _, r in sse.iterrows():
        rows.append({
            "code": f"sh.{r['公司代码']}", "name": r["公司简称"],
            "ipo_date": str(r["上市日期"]), "delist_date": str(r["暂停上市日期"]),
            "delist_date_field": "暂停上市日期", "source": "sse",
        })
    szse = ak.stock_info_sz_delist()
    for _, r in szse.iterrows():
        rows.append({
            "code": f"sz.{r['证券代码']}", "name": r["证券简称"],
            "ipo_date": str(r["上市日期"]), "delist_date": str(r["终止上市日期"]),
            "delist_date_field": "终止上市日期", "source": "szse",
        })
    return rows


# ---------------- S3 通达信本地 ----------------
def tdx_inventory() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for market in ("sh", "sz"):
        d = TDX / "vipdoc" / market / "lday"
        for f in sorted(d.glob("*.day")):
            code = f"{market}.{f.stem[2:]}"
            size = f.stat().st_size
            n = size // 32
            if n == 0:
                continue
            with open(f, "rb") as fh:
                fh.seek((n - 1) * 32)
                b = fh.read(32)
            last = struct.unpack("<I", b[:4])[0]
            out[code] = {"last": iso_day(last), "recs": n,
                         "mtime": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")}
    return out


# ---------------- 北交所盘点 ----------------
def bj_inventory() -> dict:
    d = TDX / "vipdoc" / "bj" / "lday"
    stocks, excluded = [], []
    for f in sorted(d.glob("*.day")):
        raw = f.stem[2:]
        size = f.stat().st_size
        n = size // 32
        if n == 0:
            continue
        with open(f, "rb") as fh:
            b0 = fh.read(32)
            fh.seek((n - 1) * 32)
            b1 = fh.read(32)
        rec0 = struct.unpack("<IIIIIfII", b0)
        rec1 = struct.unpack("<IIIIIfII", b1)
        item = {"code": f"bj.{raw}", "recs": n, "first": iso_day(rec0[0]), "last": iso_day(rec1[0]),
                "last_close": rec1[4] / 100.0, "mtime": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")}
        if raw.startswith("920"):
            stocks.append(item)
        else:
            excluded.append({**item, "reason": "非 920xxx 股票段（指数/板块段）"})
    return {"stocks": stocks, "excluded": excluded,
            "file_count": len(stocks) + len(excluded),
            "rows_total": sum(i["recs"] for i in stocks)}


# ---------------- S2 逐码历史 ----------------
def fetch_baostock(code: str, start: str = "2010-01-01", end: str = "2026-12-28") -> list[list[str]]:
    import baostock as bs
    rs = bs.query_history_k_data_plus(code, "date,open,high,low,close,volume,amount",
                                      start_date=start, end_date=end, frequency="d", adjustflag="3")
    if rs.error_code != "0":
        raise RuntimeError(f"baostock {code}: {rs.error_code} {rs.error_msg}")
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    return rows


def fetch_eastmoney(code: str) -> list[list[str]]:
    import requests
    secid = ("1." if code.startswith("sh.") else "0.") + code.split(".")[1]
    h = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}
    r = requests.get("https://push2his.eastmoney.com/api/qt/stock/kline/get",
                     params={"secid": secid, "fields1": "f1,f2,f3,f4,f5,f6",
                             "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                             "klt": "101", "fqt": "0", "beg": "19900101", "end": "20261228"},
                     headers=h, timeout=20)
    kl = (r.json().get("data") or {}).get("klines") or []
    # date,open,close,high,low,volume(手),amount(元) -> 统一成 date,open,high,low,close,volume(股),amount(元)
    out = []
    for k in kl:
        p = k.split(",")
        out.append([p[0], p[1], p[3], p[4], p[2], str(int(float(p[5]) * 100)), p[6]])
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "hist").mkdir(exist_ok=True)
    t0 = time.time()

    # S1
    s1 = fetch_s1()
    (OUT / "s1_exchange.json").write_text(json.dumps(s1, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[S1] {len(s1)} 条（sse={sum(1 for r in s1 if r['source']=='sse')}, szse={sum(1 for r in s1 if r['source']=='szse')}）")

    # S3
    s3 = tdx_inventory()
    (OUT / "s3_tdx.json").write_text(json.dumps(s3, ensure_ascii=False, indent=1), encoding="utf-8")
    stale = [c for c, v in s3.items() if v["last"] < LATEST]
    print(f"[S3] {len(s3)} 个本地日线文件，停更(<{LATEST}) {len(stale)} 个")

    # BJ
    bj = bj_inventory()
    (OUT / "bj_inventory.json").write_text(json.dumps(bj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[BJ] 文件 {bj['file_count']}，股票 {len(bj['stocks'])}（行 {bj['rows_total']}），排除 {len(bj['excluded'])}")

    # S2：候选 = S1 ∪ S3 停更（sh/sz）
    cand = sorted({r["code"] for r in s1} | set(stale))
    print(f"[S2] 候选 {len(cand)} 码")
    try:
        import baostock as bs
        lg = bs.login()
        print("[S2] baostock login", lg.error_code)
        bs_ok = lg.error_code == "0"
    except Exception as e:  # noqa: BLE001
        print("[S2] baostock login 失败", e)
        bs_ok = False

    last_out: dict[str, dict] = {}
    ok = fail = 0
    for i, code in enumerate(cand, 1):
        fp = OUT / "hist" / f"{code}.json"
        try:
            if fp.exists():
                rows = json.loads(fp.read_text(encoding="utf-8"))
                used = "cache"
            elif bs_ok:
                rows = fetch_baostock(code)
                fp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                used = "baostock"
            else:
                rows = fetch_eastmoney(code)
                fp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                used = "eastmoney"
            traded = [r for r in rows if r[5] not in ("", "0")]
            last_out[code] = {"last_traded": traded[-1][0] if traded else None,
                              "n_traded": len(traded), "n_rows": len(rows), "used_source": used}
            ok += 1
        except Exception as e:  # noqa: BLE001
            last_out[code] = {"last_traded": None, "n_traded": 0, "n_rows": 0, "used_source": "fail",
                              "error": f"{type(e).__name__}: {e}"[:200]}
            fail += 1
        if i % 20 == 0:
            print(f"[S2] {i}/{len(cand)} ok={ok} fail={fail} {time.time()-t0:.0f}s", flush=True)
        time.sleep(0.6)

    (OUT / "s2_last.json").write_text(json.dumps(last_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[S2] 完成 ok={ok} fail={fail} 用时 {time.time()-t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
