# -*- coding: utf-8 -*-
"""全表新鲜度审计：各表 MAX(trade_date) vs 最近交易日 2026-12-04。"""
import sqlite3

db = sqlite3.connect("data/fusiontrader.db")
c = db.cursor()

# 最近交易日
last_td = c.execute(
    "SELECT MAX(trade_date) FROM stock_daily WHERE trade_date <= '2026-12-05'"
).fetchone()[0]
print(f"最近交易日(基准): {last_td}")
print()

tables = [
    "stock_daily", "stock_adjust_factor", "stock_l4_fund_flow_eastmoney",
    "min_bar_1m", "market_snapshot", "market_judgement",
    "stock_limit_up", "stock_lianban", "stock_zhaaban",
    "stock_yjyg_report", "stock_yjkb_report", "stock_st_period",
    "universe_snapshot", "share_capital", "stock_lhb_detail",
    "stock_dzjy", "stock_macro_indicator",
]
for t in tables:
    try:
        mx = c.execute(f"SELECT MAX(trade_date) FROM {t}").fetchone()[0]
        cnt = c.execute(
            f"SELECT COUNT(*) FROM {t} WHERE trade_date=?", (last_td,)
        ).fetchone()[0]
        flag = "OK " if mx == last_td else "LAG"
        print(f"{flag} {t:38s} max={mx} 当日行数={cnt}")
    except Exception as e:
        print(f"ERR {t}: {e}")

db.close()
