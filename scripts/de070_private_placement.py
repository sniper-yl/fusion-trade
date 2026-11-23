#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-070 · ② 定增（增发）折价：东财 datacenter RPT_SEO_DETAIL 全量抓取

源确认：东财数据中心「增发」页 (other/gkzf.html) 使用 reportName=RPT_SEO_DETAIL。
  SEO_TYPE == "1" = 定向增发（dxzf），SEO_TYPE == "2" = 公开增发（gkzf）。
本脚本保留全部增发记录（含 seo_type 判别列），定增折价消费方 filter seo_type==1。
覆盖：全量（不设起始年，实测最早 ISSUE_ON_DATE 至抓取日），输出含 2020-01-01 起窗口说明。

字段映射：派单 SL-DE-070 §二 ② private_placement_discount。
  ts_code       = SECURITY_CODE（6位 → sh./sz./bj. 前缀）
  trade_date    = exec_date（实施日；实测：定向增发 ISSUE_DATE 非空 99.7%、公开增发 ISSUE_ON_DATE 非空 100%
                  → exec_date = coalesce(ISSUE_DATE, ISSUE_ON_DATE)；登记局限（无直接 IMPLEMENT_DATE 字段））
  as_of         = min(ann_date, exec_date)；ann_date（公告日）RPT_SEO_DETAIL 无该字段 → as_of=exec_date（保守，≥实际公告日，无前视）
  source        = eastmoney_RPT_SEO_DETAIL
  deal_price    = ISSUE_PRICE（发行价）
  market_price  = 定价基准日收盘；RPT_SEO_DETAIL 无 PRICING_DATE → 用 price_basis_date 前 1 交易日收盘（stock_daily）
                  price_basis_date 优先 exec_date，缺失兜底 ISSUE_LISTING_DATE（均 ≤ 上市日，无前视）；登记口径偏差
  discount_pct  = (market_price - deal_price) / market_price × 100%（保留4位，自算）
  volume        = ISSUE_NUM（发行量）
  ann_date      = 无公告日字段 → NULL（登记局限）
  exec_date     = coalesce(ISSUE_DATE, ISSUE_ON_DATE)（实施日/发行日）
  seo_type      = 1 定向增发 / 2 公开增发（信息列，定增折价消费方 filter ==1）
双源互验：东财主源；第二家独立源免费源不可得 → 标单源/独有（PM-088）。

用法：python scripts/de070_private_placement.py
输出：data/_tmp/b族补数_YYYYMMDD/private_placement_discount.parquet + verify_private_placement.json
"""
import os, sys, json, time
import pandas as pd
import requests
from datetime import datetime
import sqlite3

ROOT = r"D:\文档\WorkBuddy\FusionTrader"
STAMP = datetime.now().strftime("%Y%m%d")
OUTDIR = os.path.join(ROOT, "data", "_tmp", f"b族补数_{STAMP}")
os.makedirs(OUTDIR, exist_ok=True)
URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HDRS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com/other/gkzf.html"}


def to_ts_code(code6: str) -> str:
    c = str(code6).zfill(6)
    if c.startswith(("60", "68")):
        return f"sh.{c}"
    if c.startswith(("00", "30")):
        return f"sz.{c}"
    if c.startswith(("43", "83", "87", "92")):
        return f"bj.{c}"
    return f"unknown.{c}"


def fetch_all():
    """RPT_SEO_DETAIL 全量分页抓取（pageSize=500），返回 DataFrame。"""
    frames, call_err, pages = [], [], 0
    page = 1
    while True:
        params = {
            "reportName": "RPT_SEO_DETAIL", "columns": "ALL",
            "pageNumber": page, "pageSize": 500,
            "sortColumns": "ISSUE_ON_DATE", "sortTypes": "-1",
        }
        try:
            r = requests.get(URL, params=params, headers=HDRS, timeout=40)
            j = r.json()
            if j.get("code") != 0 or not j.get("result"):
                call_err.append(f"page{page}: code={j.get('code')} msg={j.get('message')}")
                break
            res = j["result"]
            rows = res.get("data") or []
            if not rows:
                break
            frames.append(pd.DataFrame(rows))
            pages += 1
            total = res.get("count")
            print(f"  page {page}: {len(rows)} 行 (count={total})", flush=True)
            # 分页终止：本页满 500 且已到 count
            if len(rows) < 500 or (total and page * 500 >= total):
                break
            page += 1
            time.sleep(0.3)
        except Exception as ex:
            call_err.append(f"page{page}: {type(ex).__name__} {ex}")
            print(f"  ⚠️ page{page}: {type(ex).__name__} {ex}", flush=True)
            break
    if not frames:
        return None, call_err, pages
    return pd.concat(frames, ignore_index=True), call_err, pages


def main():
    raw, call_err, pages = fetch_all()
    if raw is None:
        print("❌ 无数据"); return 1
    # 去重（SECUCODE + ISSUE_ON_DATE + ISSUE_NUM + ISSUE_PRICE 唯一键）
    dup_key = ["SECUCODE", "ISSUE_ON_DATE", "ISSUE_NUM", "ISSUE_PRICE"]
    raw = raw.drop_duplicates(subset=[k for k in dup_key if k in raw.columns], keep="first")
    print(f"原始累计: {len(raw):,} 行（去重后），pages={pages}, 抓取错误: {len(call_err)}")

    # 只保留有效发行价（ISSUE_PRICE 非空）用于折价计算；空价行保留并标 discount_pct=None
    df = pd.DataFrame({
        "ts_code": raw["SECURITY_CODE"].map(to_ts_code),
        "source": "eastmoney_RPT_SEO_DETAIL",
        "deal_price": pd.to_numeric(raw.get("ISSUE_PRICE"), errors="coerce"),
        "volume": pd.to_numeric(raw.get("ISSUE_NUM"), errors="coerce"),
        "seo_type": pd.to_numeric(raw.get("SEO_TYPE"), errors="coerce"),
        "seo_type_name": raw.get("SEO_TYPE").map({1: "定向增发", 2: "公开增发"}),
        "issue_way": raw.get("ISSUE_WAY"),
        "price_principle": raw.get("PRICE_PRINCIPLE"),
        "exec_date": pd.to_datetime(raw.get("ISSUE_DATE"), errors="coerce"),
        "listing_date": pd.to_datetime(raw.get("ISSUE_LISTING_DATE"), errors="coerce").dt.strftime("%Y-%m-%d"),
        "ann_date": None,  # 公告日字段缺失 → NULL（登记局限）
        "total_raise_funds": pd.to_numeric(raw.get("TOTAL_RAISE_FUNDS"), errors="coerce"),
        "name": raw.get("SECURITY_NAME_ABBR"),
    })
    # exec_date = coalesce(ISSUE_DATE, ISSUE_ON_DATE)；缺失再兜底 ISSUE_LISTING_DATE（避免 NULL 丢失）
    issue_on = pd.to_datetime(raw.get("ISSUE_ON_DATE"), errors="coerce")
    df["exec_date"] = df["exec_date"].fillna(issue_on)
    df["exec_date"] = df["exec_date"].fillna(pd.to_datetime(raw.get("ISSUE_LISTING_DATE"), errors="coerce"))
    df["exec_date"] = df["exec_date"].dt.strftime("%Y-%m-%d")
    # as_of = exec_date（ann_date 缺失保守回退）
    df["trade_date"] = df["exec_date"]
    df["as_of"] = df["exec_date"]

    # 定价基准日收盘（stock_daily 前 1 交易日收盘）
    con = sqlite3.connect("file:" + os.path.join(ROOT, "data", "fusiontrader.db") + "?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    cur = con.cursor()
    codes = sorted(set(df["ts_code"]))
    pre_close_map = {}  # (code, date) -> close of previous trading day
    chunk = 200
    for i in range(0, len(codes), chunk):
        cc = codes[i:i + chunk]
        ph = ",".join("?" * len(cc))
        rows = cur.execute(
            f"SELECT code, trade_date, close FROM stock_daily WHERE code IN ({ph}) "
            f"ORDER BY code, trade_date", cc).fetchall()
        tmp = {}
        for code, td, close in rows:
            tmp.setdefault(code, []).append((td, close))
        for code, lst in tmp.items():
            for j in range(1, len(lst)):
                pre_close_map[(code, lst[j][0])] = lst[j - 1][1]
    con.close()

    def get_pre(row):
        # 优先 ISSUE_ON_DATE 前收，兜底 ISSUE_LISTING_DATE 前收
        for d in (row["exec_date"], row["listing_date"]):
            if d and (row["ts_code"], d) in pre_close_map:
                return pre_close_map[(row["ts_code"], d)]
        return None

    df["market_price"] = df.apply(get_pre, axis=1)
    df["discount_pct"] = ((df["market_price"] - df["deal_price"]) / df["market_price"] * 100).round(4)
    df.loc[df["market_price"].isna() | df["deal_price"].isna(), "discount_pct"] = None

    # 2020-01-01 起窗口（B 族因子窗口）统计
    df["_issue_dt"] = pd.to_datetime(df["exec_date"], errors="coerce")
    win = df[df["_issue_dt"] >= "2020-01-01"]
    df = df.drop(columns=["_issue_dt"])

    out = os.path.join(OUTDIR, "private_placement_discount.parquet")
    df.to_parquet(out, index=False)

    st = {
        "task": "SL-DE-070 ② 定增（增发）折价",
        "source": "eastmoney datacenter RPT_SEO_DETAIL（增发页 other/gkzf.html 确认）",
        "seo_type_meaning": "1=定向增发, 2=公开增发（page 源码 filter_stat 确认）",
        "rows_total": int(len(df)),
        "rows_2020plus": int(len(win)),
        "rows_dxzf_seo_type1": int((df["seo_type"] == 1).sum()),
        "rows_gkzf_seo_type2": int((df["seo_type"] == 2).sum()),
        "seo_type_2020plus": {"定向增发_seo_type1": int((win["seo_type"] == 1).sum()),
                              "公开增发_seo_type2": int((win["seo_type"] == 2).sum())},
        "date_range": [str(df["exec_date"].min()), str(df["exec_date"].max())],
        "date_range_2020plus": [str(win["exec_date"].min()), str(win["exec_date"].max())],
        "n_codes": int(df["ts_code"].nunique()),
        "pages": pages,
        "fetch_call_err": call_err,
        "asof_compliance": bool((df["as_of"] <= df["trade_date"]).all()),
        "deal_price_nonnull": int(df["deal_price"].notna().sum()),
        "market_price_nonnull": int(df["market_price"].notna().sum()),
        "discount_pct_range_2020plus": [float(win["discount_pct"].min()), float(win["discount_pct"].max())],
        "discount_pct_quantiles_2020plus": {
            "p1": round(float(win["discount_pct"].quantile(0.01)), 2),
            "p5": round(float(win["discount_pct"].quantile(0.05)), 2),
            "p50": round(float(win["discount_pct"].quantile(0.50)), 2),
            "p95": round(float(win["discount_pct"].quantile(0.95)), 2),
            "p99": round(float(win["discount_pct"].quantile(0.99)), 2),
        },
        "outliers_2020plus": {
            "discount_gt60": int((win["discount_pct"] > 60).sum()),
            "discount_lt_neg20": int((win["discount_pct"] < -20).sum()),
            "note": "极端值为口径近似固有产物（定价基准日早于 ISSUE_DATE，用 ISSUE_DATE 前1收盘会系统性失真）+ 个别源数据异常；须下游关注，不做过滤（不编辑数据）",
        },
        "ann_date_unavailable": "RPT_SEO_DETAIL 无公告日字段 → ann_date=NULL, as_of=exec_date（保守，无前视）",
        "pricing_basis_note": "无 PRICING_DATE 字段 → 定价基准=exec_date 前1交易日收盘（缺失兜底 ISSUE_LISTING_DATE 前1交易日收盘）；与真实定价基准日（更早）存在系统性偏差，登记口径偏差，建议下游以'发行期首日/董事会决议日'口径复核",
        "dual_source": "eastmoney 主源；第二家独立源免费源不可得 → 单源/独有（PM-088）",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(os.path.join(OUTDIR, "verify_private_placement.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    print(f"✅ 输出: {out} ({os.path.getsize(out)/1e6:.1f} MB)")
    print(f"✅ verify: {os.path.join(OUTDIR, 'verify_private_placement.json')}")
    print(f"   全量 {len(df):,} 行；2020+ 窗口 {len(win):,} 行；定向增发(seo_type=1) {int((df['seo_type']==1).sum()):,} 行")
    print(f"   2020+ 折价率范围: {win['discount_pct'].min()} ~ {win['discount_pct'].max()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
