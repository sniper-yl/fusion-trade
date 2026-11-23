# -*- coding: utf-8 -*-
"""DS-DE-115 自检4补充：数值口径实核——A 侧 factor_json 到底是用 raw 未复权价还是 hfq 复权价算的？
方法：取 A 侧 11-20 某票 factor_json，本地分别用 raw 历史路径与 hfq 历史路径重算末值，看哪条与 A 侧吻合。
全程 mode=ro 零写。"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.data.adjust import apply_hfq
from src.factors.pipeline import compute_factors

DB = ROOT / "data" / "fusiontrader.db"
RT = ROOT / "data" / "store_sys_realtime.db"

rc = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# 选 A 侧 11-20 有 factor_json 且生产库历史充足的票（code 格式对齐检查）
samples = rc.execute(
    "SELECT code, factor_json FROM realtime_daily_snapshot "
    "WHERE trade_date='2026-11-20' AND factor_json IS NOT NULL LIMIT 300").fetchall()
tested = []
for code, fj in samples:
    n = c.execute("SELECT COUNT(*) FROM stock_daily WHERE code=?", (code,)).fetchone()[0]
    if n >= 300:
        tested.append((code, json.loads(fj), n))
    if len(tested) >= 3:
        break

# A 侧当日行（快照作业合并进 hist 的当日 bar），重算必须等价拼入
rc2 = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)
day = {r[0]: r for r in rc2.execute(
    "SELECT code, open, high, low, close, volume, amount FROM realtime_daily_snapshot "
    "WHERE trade_date='2026-11-20'").fetchall()}
rc2.close()

out = {"codes": [], "details": []}
for code, afj, n in tested:
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount,adj_factor FROM stock_daily "
        "WHERE code=? ORDER BY trade_date", c, params=(code,))
    res = {"code": code, "hist_rows": int(n)}
    # 路径1：raw + A侧当日bar（与快照作业 get_hist→merge_bar 完全同路径）
    raw = df[["trade_date", "open", "high", "low", "close", "volume", "amount"]].copy()
    if raw["trade_date"].iloc[-1] >= "2026-11-20":
        res["skip"] = "生产库已有当日行，非同构场景"
        out["details"].append(res); continue
    d = day.get(code)
    add = pd.DataFrame([{"trade_date": "2026-11-20", "open": d[1], "high": d[2], "low": d[3],
                         "close": d[4], "volume": d[5], "amount": d[6]}])
    raw2 = pd.concat([raw, add], ignore_index=True)
    f_raw, _ = compute_factors(raw2)
    # 路径2：hfq（pipeline.load_hfq 等价）
    if df["adj_factor"].notna().all():
        base = df["adj_factor"].iloc[-1]
        hfq = apply_hfq(df, base_factor=base)
        f_hfq, _ = compute_factors(hfq[["trade_date", "open", "high", "low", "close", "volume", "amount"]].join(df["adj_factor"]))
    else:
        f_hfq = None
        res["hfq_note"] = "adj_factor 有 NULL，hfq 路径不可算（近 10 日全 NULL 属预期）"
    for tag, fdict in (("raw", f_raw), ("hfq", f_hfq)):
        if not fdict:
            continue
        rels = []
        nan_agree = both_num = 0
        for k, av in afj.items():
            s = fdict.get(k)
            sv = None
            if s is not None:
                v = s.iloc[-1] if hasattr(s, "iloc") else s
                sv = None if v is None or (isinstance(v, float) and pd.isna(v)) else float(v)
            if av is None and sv is None:
                nan_agree += 1
            elif av is None or sv is None:
                continue
            else:
                both_num += 1
                rels.append(abs(av - sv) / max(abs(av), 1e-12))
        res[f"{tag}_max_rel"] = round(max(rels), 12) if rels else None
        res[f"{tag}_both_num"] = both_num
        res[f"{tag}_nan_agree"] = nan_agree
    out["details"].append(res)
    out["codes"].append(code)

rc.close(); c.close()
print(json.dumps(out, ensure_ascii=False, indent=1))
