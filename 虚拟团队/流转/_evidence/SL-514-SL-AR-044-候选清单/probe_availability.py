"""SL-AR-044 read-only availability probe (mode=ro&immutable=1, PRAGMA query_only=ON)."""
import sqlite3
import sys

DB = "file:data/fusiontrader.db?mode=ro&immutable=1"
TABLES = [
    "stock_daily", "stock_tradability", "universe_snapshot_pit", "universe_tradable_pit",
    "trade_calendar", "board_history", "board_calendar", "stock_limit_up", "stock_lianban",
    "stock_zhaaban", "stock_lhb_seat_history", "stock_lhb_hm_map", "stock_lhb_seat_label_dict",
    "stock_lhb_seat_alias", "stock_lhb_detail", "stock_lhb_seat", "stock_lhb_inst_portrait_daily",
    "stock_dzjy_detail", "stock_dzjy_factor", "stock_l4_fund_flow_eastmoney", "moneyflow_sector",
    "sector_heat_calendar", "concept_membership", "concept_block", "stock_industry", "industry_tree",
    "stock_gdhq_change", "stock_gdhq_factor", "stock_yjyg_report", "stock_yjkb_report",
    "stock_pead_factor", "stock_consensus_eps", "announcement_raw", "stock_disclosure_schedule",
    "daily_market_cap", "share_capital", "stock_st_history", "stock_st_period", "stock_suspend",
    "stock_unlock", "stock_xdxr_event", "stock_meta", "zs_index", "custom_factor_registry",
    "factor_validation_results", "macro_indicator", "market_snapshot", "market_judgement",
]

DATE_COL_CANDIDATES = ["trade_date", "as_of", "filing_date", "announce_date", "change_date",
                       "rebalance_date", "snapshot_date", "date", "event_date", "first_scheduled_date",
                       "report_period", "valid_from", "cal_date", "end_date", "start_date", "day"]

conn = sqlite3.connect(DB, uri=True)
conn.execute("PRAGMA query_only=ON")
print("db=file:data/fusiontrader.db?mode=ro&immutable=1 query_only=ON", flush=True)
for t in TABLES:
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    if not row:
        print(f"\n[{t}] MISSING")
        continue
    cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")')]
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    dcols = [c for c in DATE_COL_CANDIDATES if c in cols]
    info = []
    for d in dcols[:2]:
        mn, mx, nd = conn.execute(f'SELECT MIN("{d}"), MAX("{d}"), COUNT(DISTINCT "{d}") FROM "{t}"').fetchone()
        info.append(f"{d}:[{mn}..{mx}] distinct={nd}")
    code_col = next((c for c in ["code", "stock_code", "sector_code", "block_code", "index_code"] if c in cols), None)
    nc = ""
    if code_col:
        nc = f" {code_col}_distinct={conn.execute(f'SELECT COUNT(DISTINCT \"{code_col}\") FROM \"{t}\"').fetchone()[0]}"
    print(f"\n[{t}] rows={n}{nc}")
    print("  cols=" + ",".join(cols))
    if info:
        print("  dates=" + " | ".join(info), flush=True)
    else:
        print("", flush=True)
conn.close()
