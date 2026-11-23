# -*- coding: utf-8 -*-
"""DS-DE-115 自检4补充B：口径敏感度地图——对 adj_factor 完整的票，
分别用 raw 与 hfq 两条价格路径 compute_factors，逐因子给出两路径末值的相对差。
目的：给架构裁定提供「哪些因子价格口径敏感、哪些不敏感」的实测依据。
全程 mode=ro 零写。"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.data.adjust import apply_hfq
from src.factors.pipeline import compute_factors

DB = ROOT / "data" / "fusiontrader.db"
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# 选 adj_factor 完整 + 近一年有除权（adj 非常数）的票 5 只
cands = c.execute("""
    SELECT code, COUNT(*) n, COUNT(DISTINCT adj_factor) nd
    FROM stock_daily GROUP BY code HAVING zn IS NULL AND n > 2000 AND nd > 3
    ORDER BY RANDOM() LIMIT 5""").fetchall() if False else c.execute("""
    SELECT code, COUNT(*) n, COUNT(DISTINCT adj_factor) nd, SUM(adj_factor IS NULL) zn
    FROM stock_daily GROUP BY code HAVING zn = 0 AND n > 2000 AND nd > 3 LIMIT 5""").fetchall()

out = {}
for code, n, nd, _ in cands:
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount,adj_factor FROM stock_daily "
        "WHERE code=? ORDER BY trade_date", c, params=(code,))
    raw = df[["trade_date", "open", "high", "low", "close", "volume", "amount"]].copy()
    f_raw, _ = compute_factors(raw)
    base = df["adj_factor"].iloc[-1]
    hfq = apply_hfq(df.copy(), base_factor=base)
    f_hfq, _ = compute_factors(hfq[["trade_date", "open", "high", "low", "close", "volume", "amount"]])
    row = {}
    for k in f_raw:
        v1 = f_raw[k]; v2 = f_hfq.get(k)
        x = v1.iloc[-1] if hasattr(v1, "iloc") else v1
        y = (v2.iloc[-1] if hasattr(v2, "iloc") else v2) if v2 is not None else None
        if x is None or y is None or pd.isna(x) or pd.isna(y):
            row[k] = None
        elif abs(x) < 1e-12:
            row[k] = 0.0 if abs(y) < 1e-12 else float("inf")
        else:
            row[k] = round(abs(float(x) - float(y)) / abs(float(x)), 8)
    out[code] = {"rows": int(n), "distinct_adj": int(nd), "rel_raw_vs_hfq": row}

c.close()
# 汇总：按因子取各票最大相对差
keys = sorted(next(iter(out.values()))["rel_raw_vs_hfq"].keys())
summary = {}
for k in keys:
    vals = [v["rel_raw_vs_hfq"].get(k) for v in out.values()]
    vals = [x for x in vals if x is not None]
    summary[k] = max(vals) if vals else None
print(pd.io.json.dumps if False else __import__("json").dumps(
    {"per_stock": out, "summary_max_rel": summary}, ensure_ascii=False, indent=1, default=str))
