#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094 旁路 · 本地通达信分钟线近似资金流估算器（derived / approximate）。

⚠️ 口径声明（重要，勿误用）：
  本脚本从【本地通达信分钟线】估算一个"近似资金流"，是 **derived/approximate（派生估算）**，
  与东财 stock_l4_fund_flow_eastmoney（真实逐笔按单笔金额分档）是 **两种不同性质的数据**：
    1) 东财：逐笔成交按【单笔金额】分超大/大/中/小单 → 真实 L2 口径；
    2) 本估算：分钟 K 线按【分钟成交额】分档 + tick-rule 方向近似 → 无逐笔、无单笔金额、无真实买卖方向。
  两者数值不可比、不可混算。本产物：
    - ✅ 可用作研究层近似信号（排序/探索"哪些票主力资金在流入"）；
    - ❌ 不可入 stock_l4_fund_flow_eastmoney 表；
    - ❌ 不可作为 DA-STR-08 admission 依据；
    - ❌ 不可声称东财单源/双源（PM-088）。
  用途：东财网络源限流期间的本地替代研究信号，无网络依赖。

方法：
  逐分钟 bar：收>开 → 全额记主买(+amount)；收<开 → 主卖(-amount)；收=开 → 平分(0)。
  按【分钟成交额】分档：超大≥100万 / 大 20~100万 / 中 4~20万 / 小<4万。
  各档净流入 = Σ(方向符号 × amount)。

数据源：本地 D:/new_tdx/vipdoc/{sh,sz}/minline/*.lc1（1分钟线，32B/记录：
        date(I) + O/H/L/C(f) + amount(f成交额) + vol(I成交量)，按时间升序）。

输出：data/slde094_approx/fundflow_approx_<ts>.csv（每票每日各档净流入，含 derived 标注列）。

用法：
  python scripts/slde094_approx_fundflow.py                # 全部有分钟线的票
  python scripts/slde094_approx_fundflow.py --limit 5      # 抽样试跑
  python scripts/slde094_approx_fundflow.py --codes sh.600000,sz.000001
"""
import argparse
import csv
import datetime
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TDX = Path(r"D:\new_tdx\vipdoc")
OUT_DIR = ROOT / "data" / "slde094_approx"

# 分钟成交额分档阈值（元）——近似东财单笔金额分档，口径不同仅近似
BUCKETS = [("super_large", 1_000_000), ("large", 200_000),
           ("medium", 40_000), ("small", 0)]


def bucket_of(amount):
    for name, thr in BUCKETS:
        if amount >= thr:
            return name
    return "small"


def parse_lc1(path):
    """解析 .lc1，返回 list[(date_raw, o, h, l, c, amount, vol)]。"""
    recs = []
    sz = os.path.getsize(path)
    n = sz // 32
    if n == 0:
        return recs
    with open(path, "rb") as f:
        for _ in range(n):
            b = f.read(32)
            if len(b) < 32:
                break
            dt, o, h, l, c, amt, vol = struct.unpack("<IfffffI", b[:28])
            recs.append((dt, o, h, l, c, amt, vol))
    return recs


def assign_trading_dates(n_days, last_date_iso="2026-11-23"):
    """按交易日历回推：最后一个交易日=last_date_iso，向前按工作日回推 n_days 天。

    通达信分钟文件只含交易日、按时间升序，末根=最近交易日。近似：跳过周末。
    （法定节假日未排除，日期为近似；不影响净流入数值，仅影响输出可读性。）
    """
    import datetime
    d = datetime.date.fromisoformat(last_date_iso)
    out = []
    cur = d
    while len(out) < n_days:
        if cur.weekday() < 5:  # 周一~周五
            out.append(cur.isoformat())
        cur -= datetime.timedelta(days=1)
    out.reverse()
    return out


BARS_PER_DAY = 240  # 通达信分钟线每交易日固定240根（09:30-11:30 + 13:00-15:00）


def estimate_stock(code, exch):
    """估算单票，返回 list[dict]（每交易日各档净流入）。

    日切分：文件按时间升序，每 BARS_PER_DAY(240) 根=1 个交易日（末块可不足240=当日未完）。
    彻底绕开通达信非公开的日期位编码。
    """
    num = code.split(".")[-1]
    p = TDX / exch / "minline" / ("%s%s.lc1" % (exch, num))
    if not p.exists():
        return None
    recs = parse_lc1(p)
    if not recs:
        return None
    days = []
    cur = None
    count = 0
    for dt, o, h, l, c, amt, vol in recs:
        if count % BARS_PER_DAY == 0:
            cur = {"super_large": 0.0, "large": 0.0, "medium": 0.0,
                   "small": 0.0, "total": 0.0, "n_bars": 0}
            days.append(cur)
        count += 1
        if amt <= 0 or o <= 0:
            continue
        if c > o:
            sign = 1.0
        elif c < o:
            sign = -1.0
        else:
            sign = 0.0
        bk = bucket_of(amt)
        cur[bk] += sign * amt
        cur["total"] += sign * amt
        cur["n_bars"] += 1
    days = [d for d in days if d["n_bars"] > 0]
    dates = assign_trading_dates(len(days))
    out = []
    for i, d in enumerate(days):
        out.append({"code": code, "trade_date": dates[i] if i < len(dates) else "?",
                    **{k: round(d[k], 2) for k in
                       ("super_large", "large", "medium", "small", "total")},
                    "n_bars": d["n_bars"]})
    return out


def load_universe():
    """扫描本地 minline 目录，返回 [(code, exch)]。"""
    uni = []
    for exch in ("sh", "sz"):
        d = TDX / exch / "minline"
        if not d.exists():
            continue
        for fp in sorted(d.glob("*.lc1")):
            num = fp.stem[len(exch):]
            uni.append(("%s.%s" % (exch, num), exch))
    return uni


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--codes", type=str, default="")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_csv = OUT_DIR / ("fundflow_approx_%s.csv" % ts)

    if args.codes:
        uni = [(c.strip(), c.strip().split(".")[0]) for c in args.codes.split(",")]
    else:
        uni = load_universe()
    if args.limit > 0:
        uni = uni[:args.limit]

    print("[approx] universe=%d 票（本地分钟线，无网络）" % len(uni))
    cols = ["code", "trade_date", "super_large", "large", "medium", "small",
            "total", "n_bars",
            "data_class", "method", "caveat"]
    nstock = nrow = 0
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for i, (code, exch) in enumerate(uni, 1):
            rows = estimate_stock(code, exch)
            if not rows:
                continue
            nstock += 1
            for r in rows:
                r["data_class"] = "derived_approximate"
                r["method"] = "tdx_minute_tickrule_amountbucket"
                r["caveat"] = ("近似估算非真实L2资金流；分钟成交额分档≠东财单笔分档；"
                               "禁入eastmoney表/禁作admission依据/禁称双源(PM-088)")
                w.writerow(r)
                nrow += 1
            if i % 500 == 0:
                print("  进度 %d/%d 已估 %d 票" % (i, len(uni), nstock))
    print("[approx] 完成 票=%d 行=%d -> %s" % (nstock, nrow, out_csv.name))
    print("[approx] ⚠️ 产物为 derived/approximate，仅研究用，禁入eastmoney表/禁作admission")


if __name__ == "__main__":
    sys.exit(main())