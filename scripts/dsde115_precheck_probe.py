# -*- coding: utf-8 -*-
"""DS-DE-115 §四 安全阀只读探测（任何写库/改脚本之前）。
探测五项：1 表落点 / 2 B侧写入源(adj_factor 覆盖) / 3 成本参数 / 4 R4 同源键集 / 5 写入时机事实。
全程 mode=ro，零写。输出打印 JSON 供 precheck.json 引用。"""
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))

DB = ROOT / "data" / "fusiontrader.db"
RT = ROOT / "data" / "store_sys_realtime.db"

out = {}

# ---- 1) 表落点探测：生产库/实时库现有表清单，确认 post_close_daily_factors 不存在 ----
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
prod_tables = sorted(r[0] for r in c.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"))
c.close()
rc = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)
rt_tables = sorted(r[0] for r in rc.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"))
out["1_landing"] = {
    "prod_table_count": len(prod_tables),
    "prod_tables": prod_tables,
    "rt_tables": rt_tables,
    "target_name_exists_prod": "post_close_daily_factors" in prod_tables,
    "target_name_exists_rt": "post_close_daily_factors" in rt_tables,
}

# ---- 2) B 侧写入源硬前提：stock_daily adj_factor 覆盖（load_hfq 对 NULL 直接 R1 reject）----
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
q = lambda s, p=(): c.execute(s, p).fetchall()
tot, nulls, mind, maxd = q("SELECT COUNT(*), SUM(adj_factor IS NULL), MIN(trade_date), MAX(trade_date) FROM stock_daily")[0]
# 最近 10 个交易日的 NULL 分布
recent = q("""SELECT trade_date, COUNT(*), SUM(adj_factor IS NULL)
              FROM stock_daily WHERE trade_date >=
              (SELECT MIN(trade_date) FROM (SELECT DISTINCT trade_date FROM stock_daily ORDER BY trade_date DESC LIMIT 10))
              GROUP BY trade_date ORDER BY trade_date""")
# 每票 adj_factor 非空的最大日期分布（按 code 聚合再按日期计数）
adj_tail = q("""SELECT maxd, COUNT(*) FROM (
                  SELECT code, MAX(trade_date) maxd FROM stock_daily
                  WHERE adj_factor IS NOT NULL GROUP BY code)
                GROUP BY maxd ORDER BY maxd DESC LIMIT 5""")
out["2_write_source"] = {
    "stock_daily_total": tot, "adj_factor_null": nulls,
    "date_range": [mind, maxd],
    "recent10_days": [{"d": d, "rows": n, "adj_null": an} for d, n, an in recent],
    "adj_percode_maxdate": [{"d": d, "codes": n} for d, n in adj_tail],
}
c.close()

# ---- 3) 成本参数：单票全历史 compute_factors 实测耗时（ro 连接手工等价 load_hfq，不用其内部可写 get_conn）----
import pandas as pd
from src.data.adjust import apply_hfq
from src.factors.pipeline import compute_factors

c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
q = lambda s, p=(): c.execute(s, p).fetchall()
# 找一只 adj_factor 完整、历史最长的票做耗时样本
row = q("SELECT code, COUNT(*) n, SUM(adj_factor IS NULL) zn FROM stock_daily GROUP BY code HAVING zn=0 ORDER BY n DESC LIMIT 1")
t0 = time.perf_counter()
if row:
    sym, nrows, _zn = row[0]
    df = pd.read_sql_query("SELECT trade_date,open,high,low,close,volume,amount,adj_factor FROM stock_daily WHERE code=? ORDER BY trade_date", c, params=(sym,))
    base = q("SELECT adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date DESC LIMIT 1", (sym,))[0][0]
    hfq = apply_hfq(df, base_factor=base)
    factors, _ = compute_factors(hfq)
    dt = time.perf_counter() - t0
    out["3_cost"] = {
        "sample_code": sym, "sample_rows": int(nrows),
        "single_stock_seconds": round(dt, 3),
        "factor_count": len(factors),
        "factor_keys": sorted(factors.keys()),
    }
else:
    out["3_cost"] = {"error": "no code with full adj_factor"}
c.close()

# ---- 4) R4 同源：A 侧 factor_json 键集 vs compute_factors 键集 ----
rc = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)
rjs = rc.execute("SELECT code, factor_json FROM realtime_daily_snapshot WHERE factor_json IS NOT NULL LIMIT 3").fetchall()
rc.close()
a_keys = None
for code, s in rjs:
    try:
        k = set(json.loads(s).keys())
    except Exception:
        k = set()
    if a_keys is None:
        a_keys = k
    elif k != a_keys:
        a_keys = k  # 如实取最后差异，键集不稳也会暴露
b_keys = set(out["3_cost"].get("factor_keys", []))
out["4_r4_same_source"] = {
    "a_side_keys": sorted(a_keys or []), "a_count": len(a_keys or []),
    "b_side_keys": sorted(b_keys), "b_count": len(b_keys),
    "identical": (a_keys == b_keys) and bool(a_keys),
    "a_minus_b": sorted((a_keys or []) - b_keys), "b_minus_a": sorted(b_keys - (a_keys or [])),
}

# ---- 5) 写入时机事实：universe 当期规模、A 侧快照保留期 ----
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
uni = c.execute("SELECT COUNT(*) FROM universe_snapshot WHERE rebalance_date=(SELECT MAX(rebalance_date) FROM universe_snapshot) AND included=1").fetchone()[0]
c.close()
rc = sqlite3.connect(f"file:{RT}?mode=ro", uri=True)
snap_days = rc.execute("SELECT COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date), COUNT(*) FROM realtime_daily_snapshot").fetchone()
rc.close()
out["5_timing_facts"] = {
    "universe_included_latest": uni,
    "snapshot_days": snap_days[0], "snapshot_min": snap_days[1],
    "snapshot_max": snap_days[2], "snapshot_rows": snap_days[3],
    "note": "对账只需 A 侧快照覆盖窗口（30 自然日保留）内日期，历史回填非本单范围",
}

print(json.dumps(out, ensure_ascii=False, indent=1))
