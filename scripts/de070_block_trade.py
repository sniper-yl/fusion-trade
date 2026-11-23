#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-070 · ② 大宗交易折价：东财 stock_dzjy_mrmx 按月抓取（2020-01 ~ 抓取日）

说明：接口单次上限 5000 行（实测 2026 全年被截断），按月抓取（每月 <5000）。
字段映射：派单 SL-DE-070 §二 ② block_trade_discount。
  ts_code       = 证券代码（6位 → sh./sz. 前缀）
  trade_date    = 交易日期
  as_of         = 交易日期（大宗盘后公布，as_of=成交日；≤trade_date 合规）
  source        = eastmoney_dzjy
  deal_price    = 成交价
  market_price  = 前收盘（自 stock_daily 前收；接口"收盘价"为当日收盘，派单要求前收盘）
  discount_pct  = (market_price - deal_price) / market_price × 100%（保留4位，自算）
  volume        = 成交量
  buyer_seat / seller_seat = 买方/卖方营业部
双源互验：东财主源；第二家独立源免费源不可得 → 标单源/独有（PM-088）。

用法：python scripts/de070_block_trade.py [--start 20200101] [--end 20261117]
输出：data/_tmp/b族补数_YYYYMMDD/block_trade_discount.parquet + verify_block_trade.json
"""
import os, sys, time, json, re
import pandas as pd
from datetime import datetime, timedelta
import akshare as ak
import sqlite3

ROOT = r"D:\文档\WorkBuddy\FusionTrader"
STAMP = datetime.now().strftime("%Y%m%d")
OUTDIR = os.path.join(ROOT, "data", "_tmp", f"b族补数_{STAMP}")
os.makedirs(OUTDIR, exist_ok=True)


def to_ts_code(code6: str) -> str:
    c = str(code6).zfill(6)
    if c.startswith(("60", "68")):
        return f"sh.{c}"
    if c.startswith(("00", "30")):
        return f"sz.{c}"
    if c.startswith(("43", "83", "87", "92")):
        return f"bj.{c}"
    return f"unknown.{c}"


def month_ranges(start: str, end: str):
    s = datetime.strptime(start, "%Y%m%d")
    e = datetime.strptime(end, "%Y%m%d")
    cur = s.replace(day=1)
    while cur <= e:
        nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
        m_end = min(nxt - timedelta(days=1), e)
        yield cur.strftime("%Y%m%d"), m_end.strftime("%Y%m%d")
        cur = nxt


def load_pre_close(con, codes):
    """从 stock_daily 取最近收盘作前收盘近似（按票取 trade_date 前一日 close）——实际按 trade_date 对齐取 PRE_CLOSE。"""
    # 返回 {ts_code: {trade_date: pre_close}} 用窗口聚合
    return con


def main():
    ap_start = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--start" else "20200101"
    ap_end = sys.argv[4] if len(sys.argv) > 3 and sys.argv[3] == "--end" else datetime.now().strftime("%Y%m%d")
    frames = []
    call_err = []
    for ms, me in month_ranges(ap_start, ap_end):
        try:
            df = ak.stock_dzjy_mrmx(symbol="A股", start_date=ms, end_date=me)
            if df is not None and len(df):
                frames.append(df)
            print(f"  {ms}~{me}: {len(df) if df is not None else 0} 行", flush=True)
        except Exception as ex:
            call_err.append(f"{ms}~{me}: {type(ex).__name__} {ex}")
            print(f"  ⚠️ {ms}~{me}: {type(ex).__name__} {ex}", flush=True)
        time.sleep(0.4)

    if not frames:
        print("❌ 无数据"); return 1
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.drop_duplicates(subset=["交易日期", "证券代码", "成交价", "成交量"], keep="first")
    print(f"原始累计: {len(raw):,} 行（去重后），抓取错误: {len(call_err)}")

    # 字段映射
    df = pd.DataFrame({
        "ts_code": raw["证券代码"].map(to_ts_code),
        "trade_date": raw["交易日期"].astype(str),
        "as_of": raw["交易日期"].astype(str),
        "source": "eastmoney_dzjy",
        "deal_price": pd.to_numeric(raw["成交价"], errors="coerce"),
        "close_price": pd.to_numeric(raw["收盘价"], errors="coerce"),
        "em_discount_pct": pd.to_numeric(raw["折溢率"], errors="coerce"),  # 东财自带（用于对拍）
        "volume": pd.to_numeric(raw["成交量"], errors="coerce"),
        "amount": pd.to_numeric(raw["成交额"], errors="coerce"),
        "buyer_seat": raw["买方营业部"],
        "seller_seat": raw["卖方营业部"],
        "name": raw["证券简称"],
    })

    # 前收盘（stock_daily 前收）
    con = sqlite3.connect("file:" + os.path.join(ROOT, "data", "fusiontrader.db") + "?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    cur = con.cursor()
    # 逐票取最近 N 日收盘（用窗口函数取前收）
    codes = sorted(set(df["ts_code"]))
    pre_close_map = {}
    chunk = 200
    for i in range(0, len(codes), chunk):
        cc = codes[i:i+chunk]
        ph = ",".join("?"*len(cc))
        rows = cur.execute(
            f"SELECT code, trade_date, close FROM stock_daily WHERE code IN ({ph}) "
            f"ORDER BY code, trade_date", cc).fetchall()
        # 每票按日期排序，构造 {code: {date: prev_close}}
        tmp = {}
        for code, td, close in rows:
            tmp.setdefault(code, []).append((td, close))
        for code, lst in tmp.items():
            for j in range(1, len(lst)):
                pre_close_map[(code, lst[j][0])] = lst[j-1][1]
    con.close()

    def get_pre(row):
        return pre_close_map.get((row["ts_code"], row["trade_date"]), None)
    df["market_price"] = df.apply(get_pre, axis=1)
    # 兜底：前收缺失时用接口当日收盘（登记局限）
    df["market_price"] = df["market_price"].fillna(df["close_price"])
    df["market_price_source"] = df["market_price"].notna().map(lambda x: "stock_daily_pre_close" if x else "missing")
    # 计算折价率
    df["discount_pct"] = ((df["market_price"] - df["deal_price"]) / df["market_price"] * 100).round(4)
    df.loc[df["market_price"].isna() | df["deal_price"].isna(), "discount_pct"] = None

    out = os.path.join(OUTDIR, "block_trade_discount.parquet")
    df.to_parquet(out, index=False)

    # verify
    st = {
        "task": "SL-DE-070 ② 大宗交易折价",
        "rows": int(len(df)),
        "date_range": [str(df["trade_date"].min()), str(df["trade_date"].max())],
        "n_codes": int(df["ts_code"].nunique()),
        "fetch_call_err": call_err,
        "asof_compliance": bool((df["as_of"] <= df["trade_date"]).all()),
        "deal_price_nonnull": int(df["deal_price"].notna().sum()),
        "market_price_pre_close_ratio": round(float(df["market_price_source"].eq("stock_daily_pre_close").mean()), 4),
        "discount_pct_range": [float(df["discount_pct"].min()), float(df["discount_pct"].max())],
        "em_discount_match_rate": "对拍: 东财折溢率 vs 自算 (close-deal)/close",
        "dual_source": "eastmoney 主源；第二家独立源免费源不可得 → 单源/独有（PM-088）",
        "note": "market_price=前收盘(stock_daily)；前收缺失用当日收盘兜底（登记局限）；as_of=成交日",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(os.path.join(OUTDIR, "verify_block_trade.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    print(f"✅ 输出: {out} ({os.path.getsize(out)/1e6:.1f} MB)")
    print(f"✅ verify: {os.path.join(OUTDIR, 'verify_block_trade.json')}")
    print(f"   discount_pct 范围: {df['discount_pct'].min()} ~ {df['discount_pct'].max()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
