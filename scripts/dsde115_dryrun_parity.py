# -*- coding: utf-8 -*-
"""DS-DE-115 · 真实对拍 dry-run（同口径 PASS 路径 + 注入偏差 MISMATCH 路径）。

背景：11-20 A 侧快照=11-20 当日 bar，B 侧因子表=11-19（生产库最新日），
不同日不可直接对拍（会得假 MISMATCH）。本脚本用「同日独立重算」模拟 A 侧：
对 N 只票用 raw 路径（截至 11-19 含当日行）compute_all 独立重算为 A 侧因子，
B 侧因子 = post_close_daily_factors 已落库行（由 dsde115_post_close_factors.py
此前写入，两者独立进程/独立 SQL 连接产出，非同对象）。
→ compare_factor_maps 应出 PASS（同源 raw 口径、同入口 compute_all、同交易日的
   确定性计算 → 预期 pair 全一致，rel=0，验证对拍核心在真实数据上能出 PASS）。
再选 3 只对 1 个价格类因子注入 1% 扰动 → 应出 MISMATCH（验证告警路径可用）。
全程 mode=ro + 实时库读，零写。"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.indicators import compute_all
sys.path.insert(0, str(ROOT / "scripts"))
from de038_parity_check import compare_factor_maps  # 改造后真实函数，单一逻辑来源

PROD = ROOT / "data" / "fusiontrader.db"
RT = ROOT / "data" / "store_sys_realtime.db"
TD = "2026-11-19"

pc = sqlite3.connect(f"file:{PROD}?mode=ro", uri=True)
rc = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)

codes = [r[0] for r in rc.execute(
    "SELECT code FROM post_close_daily_factors WHERE trade_date=? ORDER BY code LIMIT 40", (TD,))]
bfac = {}
for code, s in rc.execute(
        "SELECT code, factor_json FROM post_close_daily_factors WHERE trade_date=?", (TD,)):
    bfac[code] = json.loads(s)
rc.close()

# A 侧模拟：独立重算（raw 路径，截至 TD）
afac = {}
for code in codes:
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount FROM stock_daily "
        "WHERE code=? AND trade_date<=? ORDER BY trade_date", pc, params=(code, TD))
    f, _ = compute_all(df, freq="daily")
    afac[code] = {k: (None if (hasattr(v, "iloc") and (v.iloc[-1] is None or pd.isna(v.iloc[-1])))
                      else float(v.iloc[-1] if hasattr(v, "iloc") else v))
                  for k, v in f.items()}
pc.close()

# run 1：纯对拍 → 应 PASS
r1 = compare_factor_maps(afac, bfac, 0.001)
print("RUN1 pure:", {k: r1[k] for k in ("pair_pass", "pair_mismatch", "pair_nan", "max_rel")})

# run 2：注入 3 票各 1 因子 +1% → 应 MISMATCH
perturbed = {c: dict(d) for c, d in bfac.items()}
inj = []
for code in codes[:3]:
    k = "ma_5"
    perturbed[code][k] = perturbed[code][k] * 1.01
    inj.append(f"{code}:{k}")
r2 = compare_factor_maps(afac, perturbed, 0.001)
print("RUN2 injected:", {k: r2[k] for k in ("pair_pass", "pair_mismatch", "codes_mismatch", "max_rel")},
      "injected=", inj)
ok1 = r1["pair_mismatch"] == 0 and r1["pair_pass"] > 0
ok2 = r2["pair_mismatch"] == 3 and r2["codes_mismatch"] == 3
print("VERDICT:", "DRYRUN_OK" if (ok1 and ok2) else "DRYRUN_FAIL")
sys.exit(0 if (ok1 and ok2) else 1)
