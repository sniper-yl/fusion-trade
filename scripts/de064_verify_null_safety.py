#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-064 · 下游代码 SSE 段 rqye NULL 安全处理验证（只读，可复跑）

验证内容：
  1. scripts/de060_fetch_15days.py SSE 路径：rqye 置 None、rzrqye 取 rzye（NULL 安全）
  2. 东财段恒等式不变：de036/de033/de043 等灌库脚本无改动（本单未碰）
  3. src/factors/margin.py safe_div 已 NaN 安全（np.isfinite 检查，NULL 传播为 NaN，不产假值）
  4. 生产库数据未动：exchange_sse 段 rqye IS NULL=7,865、rzrqye=rzye 全等
  5. registry 未动：data_source_registry 无变化

运行：python scripts/de064_verify_null_safety.py
"""

import json
import sqlite3
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")

RESULTS = {"as_of": now_ts(), "checks": {}, "all_pass": None}


def chk(name, actual, expect, note=""):
    ok = actual == expect
    RESULTS["checks"][name] = {"actual": actual, "expect": expect, "PASS": ok, "note": note}
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}: actual={actual} expect={expect} {note}")
    return ok


def main():
    print("=" * 60)
    print("DS-DE-064 · 下游代码 SSE 段 rqye NULL 安全处理验证")
    print("=" * 60)

    # ---- 检查 1：de060 SSE 路径源码含 NULL 安全逻辑 ----
    print("\n[1] de060_fetch_15days.py SSE 路径源码检查")
    src = open("scripts/de060_fetch_15days.py", encoding="utf-8").read()
    chk("de060_rqye_none", "rqye = None" in src, True, "SSE 段 rqye 置 NULL")
    chk("de060_null_safe_rzrqye",
        "rzrqye = rzye if rqye is None else rzye + rqye" in src, True,
        "rqye IS NULL 时 rzrqye 取 rzye；否则恒等式保持")

    # ---- 检查 2：东财段恒等式未碰（本单未改 de036/de033/de043）----
    print("\n[2] 东财段灌库脚本未改动（本单只改 de060 SSE 路径）")
    for f in ["scripts/de036_margin_hist_ingest.py", "scripts/de033_ingest.py",
              "scripts/de043_load.py", "scripts/de043_fetch.py"]:
        s = open(f, encoding="utf-8").read()
        # 这些脚本不含恒等式计算（只是列名映射/INSERT），确认无 "rzye + rqye" 计算即可
        chk(f"{f.split('/')[-1]}_no_identity_calc", "rzye + rqye" in s, False,
            "东财灌库脚本不含恒等式计算（直取接口列）")

    # ---- 检查 3：src/factors/margin.py safe_div NaN 安全 ----
    print("\n[3] src/factors/margin.py safe_div NaN 安全检查")
    import numpy as np
    import pandas as pd
    import sys
    sys.path.insert(0, ".")
    from src.factors.margin import safe_div, short_ratio
    # NaN 传播测试：rqye=NaN（NULL 在 pandas 中为 NaN）→ 结果应为 NaN 而非假值
    df_test = pd.DataFrame({
        "rqye": [np.nan, 100.0, 200.0],
        "rzrqye": [1000.0, 1000.0, np.nan],
    })
    sr = short_ratio(df_test)
    chk("safe_div_nan_numerator", bool(pd.isna(sr.iloc[0])), True,
        "rqye=NaN → 因子值 NaN（非假值）")
    chk("safe_div_nan_denominator", bool(pd.isna(sr.iloc[2])), True,
        "rzrqye=NaN → 因子值 NaN（非假值）")
    chk("safe_div_normal", bool(abs(sr.iloc[1] - 0.1) < 1e-12), True,
        "正常值 100/1000=0.1 不受影响")

    # ---- 检查 4：生产库 store_sys_margin.db 数据状态（只读）----
    print("\n[4] 生产库 store_sys_margin.db 只读核验")
    conn = sqlite3.connect("file:data/store_sys_margin.db?mode=ro", uri=True)
    n_sse_null = conn.execute(
        "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye IS NULL"
    ).fetchone()[0]
    chk("db_exchange_sse_rqye_null", n_sse_null, 7865, "DS-DE-062 已置 NULL")
    n_sse_zero = conn.execute(
        "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye = 0"
    ).fetchone()[0]
    chk("db_exchange_sse_rqye_zero", n_sse_zero, 0, "无残留假 0")
    n_eq = conn.execute(
        "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rzrqye = rzye"
    ).fetchone()[0]
    chk("db_exchange_sse_rzrqye_eq_rzye", n_eq, 7865,
        "NULL 安全口径（rzrqye 取 rzye）与库数值全等")
    conn.close()

    # ---- 检查 5：生产库 fusiontrader.db registry 未动（只读，行数）----
    print("\n[5] 生产库 fusiontrader.db registry 未动")
    conn2 = sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)
    n_reg = conn2.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
    conn2.close()
    # 19 = PM-054 实测 16 行 + DS-DE-059 三族新增 3 行（DA-CMN-09/DA-CMN-12/DATA-048，2026-11-15 入库）；
    # 本单（DS-DE-064）不碰 registry，若行数偏离 19 则异常
    chk("registry_rows_unchanged", n_reg, 19,
        "19 行（de059 三族入库后现行口径；本单未碰 registry）")

    # ---- 汇总 ----
    RESULTS["all_pass"] = all(c["PASS"] for c in RESULTS["checks"].values())
    print("\n" + "=" * 60)
    print(f"总结论: {'ALL PASS' if RESULTS['all_pass'] else 'HAS FAIL'} "
          f"({sum(c['PASS'] for c in RESULTS['checks'].values())}/{len(RESULTS['checks'])})")

    out = "data/de064/verify_result_de064.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=2)
    print(f"验证结果已落盘: {out}")
    return 0 if RESULTS["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
