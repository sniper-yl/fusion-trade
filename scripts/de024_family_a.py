# -*- coding: utf-8 -*-
"""DS-DE-024 · A 族 · 退市票历史股本 + 重建历史流通市值（P0）

源（PM-082 实测）：东财 RPT_F10_EH_EQUITY（按 SECUCODE 查，退市票可查）
产物（只到暂存，不写生产库）：
- data/de024/share_em_delisted.parquet      退市票历史股本（东财）
- data/de024/market_cap_delisted.parquet    重建历史流通市值（close × as-of 流通股本）
- data/de024/a_acceptance.json              验收样例 + 对拍

对拍：东财 vs 现有 share_capital（source_tag=akshare）同日股本比对，差异率归因。
市值算法：原始不复权收盘价(stock_daily.close) × as-of 流通股本(merge_asof backward)。
"""
from __future__ import annotations
import json
import time
import sqlite3
from pathlib import Path
import requests
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "de024"
OUT.mkdir(parents=True, exist_ok=True)
EM_URL = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
COLS = "SECUCODE,SECURITY_CODE,END_DATE,TOTAL_SHARES,LISTED_A_SHARES,FREE_SHARES,CHANGE_REASON"


def to_secucode(code: str) -> str:
    ex, num = code.split(".")
    return f"{num}.{ex.upper()}"


def fetch_em_equity(secucode: str, retries=3):
    params = {
        "reportName": "RPT_F10_EH_EQUITY", "columns": COLS,
        "filter": f'(SECUCODE="{secucode}")', "pageNumber": "1",
        "pageSize": "500", "sortTypes": "-1", "sortColumns": "END_DATE",
        "source": "HSF10", "client": "PC",
    }
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(EM_URL, params=params, timeout=25)
            j = r.json()
            data = (j.get("result") or {}).get("data") or []
            pages = (j.get("result") or {}).get("pages") or 1
            return data, pages
        except Exception as e:  # noqa
            if attempt < retries:
                time.sleep(1.0)
                continue
            return [], 0
    return [], 0


def fetch_all_pages(secucode: str):
    rows, pages = fetch_em_equity(secucode)
    out = list(rows)
    p = 2
    while p <= pages:
        params = {
            "reportName": "RPT_F10_EH_EQUITY", "columns": COLS,
            "filter": f'(SECUCODE="{secucode}")', "pageNumber": str(p),
            "pageSize": "500", "sortTypes": "-1", "sortColumns": "END_DATE",
            "source": "HSF10", "client": "PC",
        }
        try:
            r = requests.get(EM_URL, params=params, timeout=25)
            d = (r.json().get("result") or {}).get("data") or []
            out.extend(d)
        except Exception:
            break
        p += 1
    return out


def norm_equity(code, data):
    recs = []
    for d in data:
        ed = (d.get("END_DATE") or "")[:10]
        if not ed:
            continue
        try:
            ts = float(d.get("TOTAL_SHARES") or 0)
            fs = float(d.get("FREE_SHARES") or 0)
            las = float(d.get("LISTED_A_SHARES") or 0)
        except (TypeError, ValueError):
            continue
        recs.append({
            "code": code, "change_date": ed, "total_shares": ts,
            "free_shares": fs, "listed_a_shares": las,
            "change_reason": d.get("CHANGE_REASON"), "source_tag": "em_gbjg",
        })
    return recs


def main():
    c = sqlite3.connect(str(DB))
    # 待补清单（有日线无股本 = 退市票）
    todo = [r[0] for r in c.execute(
        "SELECT DISTINCT code FROM stock_daily EXCEPT SELECT DISTINCT code FROM share_capital")]
    print(f"[A] 待补清单(退市票): {len(todo)}")

    all_eq = []
    for i, code in enumerate(todo, 1):
        sc = to_secucode(code)
        data = fetch_all_pages(sc)
        recs = norm_equity(code, data)
        all_eq.extend(recs)
        if i % 50 == 0 or i == len(todo):
            print(f"  [A] fetched {i}/{len(todo)} 累计股本记录 {len(all_eq)}")
        time.sleep(0.3)
    c.close()

    eq_tbl = pa.table({
        "code": [r["code"] for r in all_eq],
        "change_date": [r["change_date"] for r in all_eq],
        "total_shares": [r["total_shares"] for r in all_eq],
        "free_shares": [r["free_shares"] for r in all_eq],
        "listed_a_shares": [r["listed_a_shares"] for r in all_eq],
        "change_reason": [r["change_reason"] for r in all_eq],
        "source_tag": [r["source_tag"] for r in all_eq],
    })
    pq.write_table(eq_tbl, OUT / "share_em_delisted.parquet")
    eq_stocks = len(set(r["code"] for r in all_eq))
    print(f"[A] share_em_delisted.parquet rows={len(all_eq)} stocks={eq_stocks}")

    # ---- 对拍：东财 vs 现有 share_capital（akshare 源）----
    c = sqlite3.connect(str(DB))
    sc = pd.read_sql(
        "SELECT code,change_date,total_shares,circulating_shares FROM share_capital", c)
    c.close()
    sc["change_date"] = sc["change_date"].astype(str).str[:10]
    # 抽 20 只在 share_capital 且能取东财的在市票
    import random
    random.seed(42)
    cand = sorted(sc["code"].unique().tolist())
    sample_codes = random.sample(cand, min(20, len(cand)))
    diffs = []
    for code in sample_codes:
        sc_code = to_secucode(code)
        data = fetch_all_pages(sc_code)
        recs = norm_equity(code, data)
        em = {(r["change_date"]): r for r in recs}
        sub = sc[sc["code"] == code]
        for _, row in sub.iterrows():
            er = em.get(row["change_date"])
            if not er:
                continue
            for col, emv, scv in [("total", er["total_shares"], row["total_shares"]),
                                   ("circ", er["free_shares"], row["circulating_shares"])]:
                if scv and emv:
                    rel = abs(emv - scv) / abs(scv)
                    diffs.append({"code": code, "date": row["change_date"], "metric": col,
                                  "em": emv, "sc": scv, "rel_diff": rel})
        time.sleep(0.3)
    diff_df = pd.DataFrame(diffs)
    if len(diff_df):
        over1 = int((diff_df["rel_diff"] > 0.01).sum())
        report = {
            "sample_stocks": len(sample_codes),
            "matched_records": len(diff_df),
            "diff_over_1pct": over1,
            "max_rel_diff": round(float(diff_df["rel_diff"].max()), 6),
            "mean_rel_diff": round(float(diff_df["rel_diff"].mean()), 6),
            "note": "现有 share_capital.source_tag=akshare（非派单所写'巨潮'）；对拍为东财 vs akshare(现有)。",
        }
    else:
        report = {"sample_stocks": len(sample_codes), "matched_records": 0, "note": "无同日可比对记录"}
    (OUT / "a_compare_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print("[A] 对拍:", report)

    # ---- 市值重建：close × as-of 流通股本（merge_asof backward）----
    c = sqlite3.connect(str(DB))
    daily = pd.read_sql(
        "SELECT code,trade_date,close FROM stock_daily WHERE code IN "
        f"({','.join(chr(39)+t+chr(39) for t in todo)})", c)
    c.close()
    daily["trade_date"] = pd.to_datetime(daily["trade_date"])
    eq_df = eq_tbl.to_pandas()
    eq_df["change_date"] = pd.to_datetime(eq_df["change_date"])
    eq_df = eq_df.sort_values("change_date")
    daily = daily.sort_values("trade_date")
    merged = pd.merge_asof(
        daily, eq_df[["code", "change_date", "free_shares", "total_shares"]],
        left_on="trade_date", right_on="change_date", by="code", direction="backward")
    merged = merged.dropna(subset=["free_shares"])
    merged["circulating_mv"] = merged["close"] * merged["free_shares"]
    merged["source_tag"] = "em_gbjg_rebuilt"
    mv = merged[["code", "trade_date", "close", "free_shares", "circulating_mv", "source_tag"]].copy()
    mv["trade_date"] = mv["trade_date"].dt.strftime("%Y-%m-%d")
    pq.write_table(pa.Table.from_pandas(mv), OUT / "market_cap_delisted.parquet")
    print(f"[A] market_cap_delisted.parquet rows={len(mv)} stocks={mv['code'].nunique()}")

    # ---- 验收样例：3 期 × 5 只退市票 ----
    sample_codes_5 = todo[:5]
    dates = ["2010-06-30", "2015-12-31", "2020-06-30"]
    acc = []
    for code in sample_codes_5:
        sub = mv[mv["code"] == code]
        for dt in dates:
            row = sub[sub["trade_date"] == dt]
            if len(row):
                r = row.iloc[0]
                band = "30~200亿" if 3e9 <= r["circulating_mv"] <= 2e10 else ("<30亿" if r["circulating_mv"] < 3e9 else ">200亿")
                acc.append({"code": code, "date": dt, "close": r["close"],
                            "asof_free_shares": int(r["free_shares"]),
                            "circulating_mv": r["circulating_mv"], "band": band})
            else:
                acc.append({"code": code, "date": dt, "note": "无 as-of 股本/无日线"})
    (OUT / "a_acceptance.json").write_text(json.dumps({
        "share_em_delisted_rows": len(all_eq),
        "share_em_delisted_stocks": eq_stocks,
        "market_cap_rows": len(mv), "market_cap_stocks": int(mv["code"].nunique()),
        "compare": report, "acceptance_samples": acc,
    }, ensure_ascii=False, indent=2, default=str))
    print("[A] done; acceptance samples:", len(acc))


if __name__ == "__main__":
    main()
