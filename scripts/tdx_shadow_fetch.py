#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-269 · 通达信分笔自算影子链 · Windows 端抓取脚本（方案 A 绕行）

【用途】在 Windows 出口机器上：pytdx 拉全市场历史分笔 → 按固定档位阈值自算四档资金流
        → 产出 CSV（13 列同口径，source 标记 tdx_self）回传 80 → DE 入影子表。
【背景】80 机房出口对 pytdx/mootdx 老版协议「握手通、业务拒答」（DE-278 四组证据），
        转 Windows 不同出口绕行（同 fundflow 换 IP 逻辑，_fundflow_windows_fetch.py 先例）。

【依赖】pip install pytdx   （纯 Python，mootdx 非必需；pytdx 1.72 已在 80 验证接口）
【调用】
  python tdx_shadow_fetch.py \
      --universe universe_YYYYMMDD.csv \
      --dates 20261130,20261201,20261202,...（连续 10 交易日，YYYYMMDD） \
      --out tdx_l4_self_YYYYMMDD.csv
  可选：--host-file newhost.lst（TDX 客户端地址簿，自动解析多服务器轮换）
        --sample N（对拍抽样 N 票，0=全市场；对拍只需 ≥50 票）

【四档自算口径（派单要求「显式声明」，本脚本内置，待 PM 终审）】
  单笔成交额 amount = tick.price × tick.vol
  主动性：buyorsell=1(主动买→流入) / 0(主动卖→流出) / 2(中性→不计)
  档位阈值（单笔成交额，元）：
    超大单  amount ≥ 1_000_000（100 万）
    大单    200_000 ≤ amount < 1_000_000（20 万~100 万）
    中单    40_000  ≤ amount < 200_000（4 万~20 万）
    小单    amount < 40_000（4 万以下）
  各档净额 = Σ(主动买成交额) − Σ(主动卖成交额)
  主力净额 main_net_inflow = 超大单净额 + 大单净额（060 裁定恒等式）
  各档占比 = 各档净额 / 当日总成交额 × 100

【R1 纪律】
  - 拉不到分笔的 (code,date) 如实写一行全 NULL（close/pct_chg 也 NULL，不造数）
  - 单票失败记 error 不中断；失败率 >10% 整体告警（回传前判据，DE 入库前校验）
  - 只写 CSV，不写任何库；正式表零改动。
"""
from __future__ import annotations

import argparse
import csv
import datetime
import os
import re
import sys
import time

# 清代理强制直连
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

# ---------- 四档阈值（显式声明，待 PM 终审）----------
TIER_SUPER = 1_000_000   # 超大单下限
TIER_LARGE = 200_000     # 大单下限
TIER_MEDIUM = 40_000     # 中单下限
# 小单 < 40_000

CSV_FIELDS = [
    "code", "trade_date",
    "main_net_inflow", "main_net_inflow_pct",
    "super_large_net_inflow", "super_large_net_inflow_pct",
    "large_net_inflow", "large_net_inflow_pct",
    "medium_net_inflow", "medium_net_inflow_pct",
    "small_net_inflow", "small_net_inflow_pct",
    "close", "pct_chg",
]

MARKET_MAP = {"sh": "1", "sz": "0"}


def market_of(code: str) -> int:
    """code 形如 sh.600000 / sz.000001 → pytdx market (1=sh, 0=sz)。"""
    mkt = code.split(".")[0].lower()
    return int(MARKET_MAP.get(mkt, "0"))


def num_of(code: str) -> str:
    return code.split(".")[1] if "." in code else code


def parse_newhost(path: str) -> list:
    """解析 TDX newhost.lst → [(ip, port)]；无文件返回内置兜底。"""
    BUILTIN = [
        ("110.41.147.114", 7709), ("110.41.2.72", 7709), ("101.33.225.16", 7709),
        ("175.178.112.197", 7709), ("175.178.128.227", 7709), ("43.139.95.83", 7709),
        ("124.223.163.242", 7709), ("122.51.120.217", 7709), ("150.158.160.2", 7709),
    ]
    if not path or not os.path.exists(path):
        return BUILTIN
    text = open(path, encoding="utf-8", errors="ignore").read()
    seen, out = set(), []
    for m in re.finditer(r"IPAddress(\d+)=([\d.]+)\s*\nPort\1=(\d+)", text):
        ip, port = m.group(2), int(m.group(3))
        if (ip, port) not in seen:
            seen.add((ip, port))
            out.append((ip, port))
    return out or BUILTIN


class TdxPool:
    """pytdx 多服务器轮换池：单台连续失败切下一台，避免单点拒答/限流。"""

    def __init__(self, hosts: list):
        from pytdx.hq import TdxHq_API
        self._API = TdxHq_API
        self.hosts = hosts
        self.idx = 0
        self._api = None
        self._fails = 0
        self._connect()

    def _connect(self):
        for attempt in range(len(self.hosts)):
            self.idx = (self.idx + attempt) % len(self.hosts)
            ip, port = self.hosts[self.idx]
            api = self._API()
            try:
                if api.connect(ip, port, time_out=5):
                    self._api = api
                    self._fails = 0
                    return
            except Exception:
                pass
        raise RuntimeError(f"所有 {len(self.hosts)} 台 TDX 服务器均连接失败，出口可能仍被拒")

    def switch(self):
        try:
            self._api.disconnect()
        except Exception:
            pass
        self._fails += 1
        if self._fails >= 3:
            self._connect()
        else:
            self._connect()


def fetch_hist_ticks(pool: TdxPool, mkt: int, num: str, date_int: int,
                     chunks: int = 8000) -> list:
    """拉某票某日全部历史分笔（分块，单块 ~1800 笔上限）。返回 ticks 列表或抛错。"""
    ticks = []
    start = 0
    while True:
        got = None
        for _retry in range(4):
            try:
                got = pool._api.get_history_transaction_data(mkt, num, start, chunks, date_int)
                break
            except Exception:
                pool.switch()
        if got is None:
            raise RuntimeError("连续 4 台服务器取分笔均失败")
        if not got:
            break
        ticks.extend(got)
        if len(got) < chunks:
            break
        start += len(got)
    return ticks


def compute_four_tier(ticks: list) -> dict:
    """分笔 → 四档净额 + 主力净额 + 总成交额 + close/pct_chg（R1：空分笔返回全 NULL）。"""
    if not ticks:
        return {
            "main_net_inflow": None, "main_net_inflow_pct": None,
            "super_large_net_inflow": None, "super_large_net_inflow_pct": None,
            "large_net_inflow": None, "large_net_inflow_pct": None,
            "medium_net_inflow": None, "medium_net_inflow_pct": None,
            "small_net_inflow": None, "small_net_inflow_pct": None,
            "close": None, "pct_chg": None,
        }
    bucket = {"super": 0.0, "large": 0.0, "med": 0.0, "small": 0.0}
    total_amt = 0.0
    first_price = last_price = None
    for t in ticks:
        price = t.get("price") or 0.0
        vol = t.get("vol") or 0
        bos = t.get("buyorsell")
        if first_price is None:
            first_price = price
        last_price = price
        amount = price * vol
        total_amt += amount
        # 档位归属（按单笔成交额）
        if amount >= TIER_SUPER:
            key = "super"
        elif amount >= TIER_LARGE:
            key = "large"
        elif amount >= TIER_MEDIUM:
            key = "med"
        else:
            key = "small"
        # 主动性净额：主动买(1)加、主动卖(0)减、中性(2)不计（R1 不臆测方向）
        if bos == 1:
            bucket[key] += amount
        elif bos == 0:
            bucket[key] -= amount

    close = last_price if last_price else None
    # 涨跌：通达信分笔无昨收字段 → pct_chg 置 NULL（不造数；close 实证）
    pct_chg = None

    def pct(v):
        return (v / total_amt * 100) if total_amt else None

    main = bucket["super"] + bucket["large"]
    return {
        "main_net_inflow": round(main, 2), "main_net_inflow_pct": round(pct(main), 4),
        "super_large_net_inflow": round(bucket["super"], 2),
        "super_large_net_inflow_pct": round(pct(bucket["super"]), 4),
        "large_net_inflow": round(bucket["large"], 2),
        "large_net_inflow_pct": round(pct(bucket["large"]), 4),
        "medium_net_inflow": round(bucket["med"], 2),
        "medium_net_inflow_pct": round(pct(bucket["med"]), 4),
        "small_net_inflow": round(bucket["small"], 2),
        "small_net_inflow_pct": round(pct(bucket["small"]), 4),
        "close": close, "pct_chg": pct_chg,
    }


def main():
    ap = argparse.ArgumentParser(description="DS-DE-269 通达信分笔四档自算 · Windows 端抓取")
    ap.add_argument("--universe", required=True, help="标的池 CSV（含 code 列，sh.600000 格式）")
    ap.add_argument("--dates", required=True, help="交易日逗号分隔，YYYYMMDD，连续 10 日")
    ap.add_argument("--out", required=True, help="输出 CSV 路径（回传 80 data/dsde269/）")
    ap.add_argument("--host-file", default="", help="TDX newhost.lst 路径（可选）")
    ap.add_argument("--sample", type=int, default=0, help="对拍抽样票数（0=全市场）")
    ap.add_argument("--dry-run", action="store_true", help="只采 1 票×1 日验证通道，不产全量")
    args = ap.parse_args()

    dates = [int(d) for d in args.dates.split(",") if d.strip()]
    # 读标的池
    codes = []
    with open(args.universe, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            c = (row.get("code") or "").strip()
            if c:
                codes.append(c)
    if args.sample and args.sample > 0:
        codes = codes[:args.sample]
    if args.dry_run:
        codes, dates = codes[:1], dates[:1]
        print(f"[dry-run] 只采 {codes} × {dates} 验证通道")

    hosts = parse_newhost(args.host_file)
    print(f"标的 {len(codes)} × 日 {len(dates)}，TDX 服务器 {len(hosts)} 台轮换")

    pool = TdxPool(hosts)
    out_rows = []
    total_pairs = len(codes) * len(dates)
    ok_pairs = fail_pairs = 0
    t0 = time.time()
    for code in codes:
        mkt, num = market_of(code), num_of(code)
        for d in dates:
            try:
                ticks = fetch_hist_ticks(pool, mkt, num, d)
                rec = compute_four_tier(ticks)
                rec.update({"code": code, "trade_date": f"{d//10000:04d}-{d//100%100:02d}-{d%100:02d}"})
                out_rows.append(rec)
                ok_pairs += 1
            except Exception as e:
                # R1：拉失败如实写全 NULL 行（close 也 NULL），不中断
                out_rows.append({"code": code,
                                 "trade_date": f"{d//10000:04d}-{d//100%100:02d}-{d%100:02d}",
                                 **{f: None for f in CSV_FIELDS[2:]}})
                fail_pairs += 1
                print(f"  [FAIL] {code} {d}: {type(e).__name__}", file=sys.stderr)
            if (ok_pairs + fail_pairs) % 50 == 0:
                print(f"  进度 {ok_pairs+fail_pairs}/{total_pairs} ok={ok_pairs} fail={fail_pairs} "
                      f"({time.time()-t0:.0f}s)", flush=True)
        # 每票采完小憩（软限流）
        time.sleep(0.5)

    # 写 CSV
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(out_rows)

    fail_rate = (fail_pairs / total_pairs) if total_pairs else 0
    print(f"\n=== 完成：{args.out} ===")
    print(f"对 {total_pairs} 组 (code,date)：成功 {ok_pairs}，失败 {fail_pairs}（失败率 {fail_rate:.1%}）")
    print(f"四档阈值：超大≥{TIER_SUPER:,} / 大[{TIER_LARGE:,}~{TIER_SUPER:,}) / "
          f"中[{TIER_MEDIUM:,}~{TIER_LARGE:,}) / 小<{TIER_MEDIUM:,}；主力=超大+大")
    print(f"NULL 口径：失败组全 NULL（含 close/pct_chg，不造数）")
    if fail_rate > 0.10:
        print(f"⚠️ 失败率 {fail_rate:.1%} > 10%：整体告警，DE 入库前须校验，勿入库残数（R1）。")
    else:
        print(f"✅ 失败率 {fail_rate:.1%} ≤ 10%：可回传。")
    print("回传：将本 CSV 拷入 80 的 data/dsde269/，DE 跑 tdx_shadow_ingest.py 入影子表。")


if __name__ == "__main__":
    main()
