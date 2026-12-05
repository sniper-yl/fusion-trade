#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-269 · 通达信自算影子链 vs 新浪 · 对拍验证脚本（80 执行，证据级 2）

【用途】影子表 stock_l4_fund_flow_tdx_self（source=tdx_self，DE 入库）与
       新浪 MoneyFlow.ssl_qsfx_lscjfb（80 直连可用，DE-277 已验证）逐票逐日对拍。
【对拍范围】≥50 票 × 连续 10 交易日（派单 §一 阶段二）。
【三指标】
  ① 净额符号一致率：tdx_self.main_net_inflow 与 新浪 netamount 同号占比（派单通过判据 ≥90%）
  ② 量级中位比值：|tdx_main|/|sina_main| 中位数（派单判据落 0.7~1.4 区间）
  ③ 分档误差：各档（超大/大/中/小）tdx vs 新浪档位字段（新浪档位 r0~r3 口径异构，
     060 裁定「档位禁跨源对拍」——此指标仅作登记观察，不作升源判据；判据以 ①② 为准）
【R1】NULL 行（tdx 失败）跳过不计入一致率分母，如实登记跳过数。
【调用】
  .venv/bin/python scripts/tdx_shadow_xcheck.py \
      --codes 600000,000001,...（≥50 票，sh.600000 格式或纯 6 位） \
      --dates 2026-11-30,2026-12-01,...（连续 10 交易日） \
      --out data/dsde269/xcheck_sina.json
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import statistics
import sqlite3
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
SHADOW = "stock_l4_fund_flow_tdx_self"

URL_SINA = ("https://vip.stock.finance.sina.com.cn/quotes_service/"
            "api/json_v2.php/MoneyFlow.ssl_qsfx_lscjfb")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
REFERER = "https://finance.sina.com.cn"

for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"


def norm_code(c: str) -> str:
    """600000 → sh.600000；000001 → sz.000001（东财/库格式）。"""
    c = c.strip()
    if "." in c:
        return c
    return ("sh." if c.startswith(("6", "9", "5")) else "sz.") + c


def fetch_sina_day(code: str, day: str) -> dict:
    """拉新浪某票某日（netamount=主力净流入，yesterday_trade=昨收，close=trade）。"""
    mkt, num = code.split(".", 1)
    sess = requests.Session()
    sess.trust_env = False
    r = sess.get(URL_SINA, params={
        "page": 1, "num": 5, "sort": "opendate", "asc": 0,
        "daima": mkt + num,  # sh600000 去点
    }, headers={"User-Agent": UA, "Referer": REFERER}, timeout=15)
    data = r.json()
    if not isinstance(data, list) or not data:
        return {}
    for it in data:
        if it.get("opendate") == day:
            def f(k):
                v = it.get(k)
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return None
            return {"main": f("netamount"), "close": f("trade"),
                    "chg": f("changeratio"), "yest": f("yesterday_trade")}
    return {}


def main():
    ap = argparse.ArgumentParser(description="DS-DE-269 影子链 vs 新浪 对拍")
    ap.add_argument("--codes", required=True, help="≥50 票，sh.600000/纯6位逗号分隔")
    ap.add_argument("--dates", required=True, help="连续 10 交易日，YYYY-MM-DD 逗号分隔")
    ap.add_argument("--out", default=str(ROOT / "data" / "dsde269" / "xcheck_sina.json"))
    args = ap.parse_args()

    codes = [norm_code(c) for c in args.codes.split(",") if c.strip()]
    dates = [d.strip() for d in args.dates.split(",") if d.strip()]
    if len(codes) < 50:
        print(f"⚠️ 对拍票 {len(codes)} < 50（派单要求 ≥50），如实登记不足")
    print(f"对拍范围：{len(codes)} 票 × {len(dates)} 日，新浪 {len(dates)} 日逐票拉取")

    # 影子表读入（code,date → 各档）
    con = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    qmark = ",".join("?" * len(dates))
    shadow = {}
    for cd in codes:
        for dt in dates:
            row = con.execute(
                f"SELECT main_net_inflow,super_large_net_inflow,large_net_inflow,"
                f"medium_net_inflow,small_net_inflow,close FROM {SHADOW} "
                f"WHERE code=? AND trade_date=? AND source='tdx_self'",
                (cd, dt)).fetchone()
            shadow[(cd, dt)] = row
    con.close()

    same = diff = total = skipped = 0
    ratios = []
    tier_obs = {"super": [], "large": [], "med": [], "small": []}  # 仅登记观察
    per_day = {}
    for cd in codes:
        for dt in dates:
            s = shadow.get((cd, dt))
            t_main = s[0] if s else None
            if t_main is None:
                skipped += 1
                continue
            sn = fetch_sina_day(cd, dt)
            n_main = sn.get("main")
            if n_main is None:
                skipped += 1
                continue
            total += 1
            per_day.setdefault(dt, {"n": 0, "same": 0, "ratios": []})
            per_day[dt]["n"] += 1
            tsign = (t_main > 0) - (t_main < 0)
            nsign = (n_main > 0) - (n_main < 0)
            if tsign == nsign:
                same += 1
                per_day[dt]["same"] += 1
            else:
                diff += 1
            denom = abs(n_main)
            if denom > 0:
                ratios.append(abs(t_main) / denom)
                per_day[dt]["ratios"].append(abs(t_main) / denom)

    agree = (same / total * 100) if total else 0.0
    med_ratio = statistics.median(ratios) if ratios else None
    out = {
        "scope": {"codes": len(codes), "dates": len(dates),
                  "pass_criteria": {"agree_pct_min": 90, "ratio_band": [0.7, 1.4]}},
        "total_pairs": total, "skipped_null": skipped,
        "same_sign": same, "diff_sign": diff,
        "sign_agree_pct": round(agree, 2),
        "median_abs_ratio": round(med_ratio, 4) if med_ratio else None,
        "ratio_p10_p90": [round(statistics.quantiles(ratios, n=10)[0], 3),
                          round(statistics.quantiles(ratios, n=10)[8], 3)] if len(ratios) >= 10 else None,
        "per_day": {d: {"n": v["n"], "same": v["same"],
                        "agree_pct": round(v["same"] / v["n"] * 100, 1) if v["n"] else None,
                        "median_ratio": round(statistics.median(v["ratios"]), 3) if v["ratios"] else None}
                    for d, v in per_day.items()},
        "tier_observation": "档位字段口径异构（060 裁定禁跨源对拍档位），仅登记不作升源判据",
        "conclusion": None,  # 下面填
    }
    # 升源判据（派单 §一 阶段二）：符号 ≥90% 且 中位比值 0.7~1.4 且 10 日无中断
    band_ok = med_ratio is not None and 0.7 <= med_ratio <= 1.4
    agree_ok = agree >= 90
    days_covered = len([d for d, v in per_day.items() if v["n"] > 0])
    no_break = days_covered == len(dates)
    out["conclusion"] = {
        "sign_agree_ok": agree_ok, "ratio_band_ok": band_ok, "no_break_10d": no_break,
        "pass_all": (agree_ok and band_ok and no_break and skipped <= total * 0.1),
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n=== 对拍结果（{args.out}）===")
    print(f"有效对 {total} / 跳过 NULL {skipped}；符号一致 {same}（{agree:.1f}%）；"
          f"中位|比值| {out['median_abs_ratio']}")
    print(f"判据：符号≥90%={agree_ok}，中位比值0.7~1.4={band_ok}，10日无中断={no_break} "
          f"→ 升源通过={out['conclusion']['pass_all']}")
    print("（档位字段口径异构，仅登记观察；升源以 ①② 判据为准，不达标如实不升，R1）")


if __name__ == "__main__":
    main()
