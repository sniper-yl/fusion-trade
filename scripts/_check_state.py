import sqlite3
db = sqlite3.connect("data/fusiontrader.db")
c = db.cursor()
print("== stock_daily recent ==")
for r in c.execute("SELECT trade_date, COUNT(*) FROM stock_daily WHERE trade_date >= '2026-11-27' GROUP BY trade_date ORDER BY trade_date"):
    print(r)
print("== adj 12-04 ==")
print(c.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date='2026-12-04' AND adj_factor IS NOT NULL").fetchone())
print("== derived tables max date ==")
for t in ["stock_limit_up", "stock_lianban", "stock_zhaaban", "universe_snapshot", "market_judgement"]:
    try:
        print(t, c.execute(f"SELECT MAX(trade_date) FROM {t}").fetchone()[0])
    except Exception as e:
        print(t, "ERR", e)
db.close()
