import sqlite3
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)

# Check stock_daily date range
r = con.execute('SELECT MIN(trade_date), MAX(trade_date), COUNT(*) FROM stock_daily').fetchone()
print(f'stock_daily: {r[0]} ~ {r[1]}, 共 {r[2]:,} 行')

# Check 2026-11 dates
for d in con.execute("SELECT trade_date, COUNT(*) FROM stock_daily WHERE trade_date >= '2026-11-01' GROUP BY trade_date ORDER BY trade_date").fetchall():
    print(f'  {d[0]}: {d[1]} 只')