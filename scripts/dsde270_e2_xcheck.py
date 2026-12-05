#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-270 · 任务 B：E2 对拍补做（库内 11-27 东财 vs 新浪 11-27，净额符号+量级，不混比档位）

【输入】
  - 库内 11-27 东财 source='eastmoney' 行（main_net_inflow，5218）
  - 新浪 11-27 全量：逐票拉 MoneyFlow.ssl_qsfx_lscjfb（netamount=主力净流入=四档和）
【输出】data/dsde270/e2_xcheck_1127.json
  - 符号一致率（两源 main 同号占比，分母=同日交集且两源均非 NULL）
  - 量级比值分布：|sina_main|/|em_main| 中位/p10/p90（口径不同源，仅登记观察，不作升源判据）
  - 口径边界声明：新浪 main=四档和、东财 main=超大+大（060），档位禁混比
【R1】NULL 不计入分母，如实登记跳过数。
"""
from __future__ import annotations

import datetime
import json
import os
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slde094_daily_ingest as sl  # 复用 load_universe / fetch_sina_moneyflow / URL_SINA_MONEYFLOW
import requests

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
DAY = "2026-11-27"
OUT = ROOT / "data" / "dsde270"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    # 库内 11-27 东财
    em = {r[0]: r[1] for r in con.execute(
        f"SELECT code, main_net_inflow FROM stock_l4_fund_flow_eastmoney "
        f"WHERE trade_date=? AND source='eastmoney'", (DAY,))}
    con.close()
    print(f"库内 11-27 东财 {len(em)} 行")

    # 只拉交集 code（东财有的）
    codes = sorted(em.keys())
    print(f"逐票拉新浪 11-27：{len(codes)} 票（东财交集，1.2s/票）")
    t0 = time.time()
    same = diff = total = skip_null = 0
    ratios = []
    for i, code in enumerate(codes, 1):
        recs, err = sl.fetch_sina_moneyflow(code, {DAY})
        s_main = None
        for r in recs:
            if r.get("trade_date") == DAY:
                s_main = r.get("main_net_inflow")
                break
        e_main = em.get(code)
        if s_main is None or e_main is None:
            skip_null += 1
            continue
        total += 1
        sgn_s = (s_main > 0) - (s_main < 0)
        sgn_e = (e_main > 0) - (e_main < 0)
        if sgn_s == sgn_e:
            same += 1
        else:
            diff += 1
        if e_main != 0:
            ratios.append(abs(s_main) / abs(e_main))
        if i % 500 == 0:
            print(f"  {i}/{len(codes)} ok={total} skip_null={skip_null} "
                  f"({time.time()-t0:.0f}s)", flush=True)

    agree = (same / total * 100) if total else 0.0
    res = {
        "day": DAY,
        "em_rows": len(em),
        "total_pairs": total,
        "skip_null": skip_null,
        "same_sign": same, "diff_sign": diff,
        "sign_agree_pct": round(agree, 2),
        "median_abs_ratio": round(statistics.median(ratios), 4) if ratios else None,
        "ratio_p10_p90": ([round(statistics.quantiles(ratios, n=10)[0], 3),
                           round(statistics.quantiles(ratios, n=10)[8], 3)]
                          if len(ratios) >= 10 else None),
        "口径边界": ("新浪 main_net_inflow=四档和(netamount)；东财 main=超大+大(060)；"
                     "档位口径不同源，本对拍只比净额符号与量级，不混比档位数值（派单 §三.4）。"
                     "量级比值仅登记观察，非升源判据。"),
        "as_of": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    (OUT / "e2_xcheck_1127.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    # 同步证据到流转目录
    import shutil
    flow_evid = ROOT / "虚拟团队" / "流转" / "证据-DS-DE-270"
    flow_evid.mkdir(parents=True, exist_ok=True)
    shutil.copy(str(OUT / "e2_xcheck_1127.json"), str(flow_evid / "e2_xcheck_1127.json"))

    print(f"\n=== E2 对拍 11-27（{OUT/'e2_xcheck_1127.json'}）===")
    print(f"有效对 {total} / NULL 跳过 {skip_null}；符号一致 {same}（{agree:.1f}%）；"
          f"中位|比值| {res['median_abs_ratio']}")
    print("（档位口径不同源不混比；量级比仅登记观察，升/不升由 PM 裁定）")


if __name__ == "__main__":
    main()
