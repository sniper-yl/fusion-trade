import sqlite3
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)

print('=== SL-DE-105 验证 stock_disclosure_schedule ===')
r = con.execute('SELECT code, actual_disclosure_date, source_tag, change_count, as_of FROM stock_disclosure_schedule WHERE code="sh.600519" AND report_period="20260630"').fetchone()
print('600519/20260630:', r)

print()
print('=== SL-DE-106 验证 stock_yjyg_report ===')
total = con.execute('SELECT COUNT(*) FROM stock_yjyg_report').fetchone()[0]
print(f'stock_yjyg_report 总行数: {total}')

r = con.execute('SELECT COUNT(*) FROM stock_yjyg_report WHERE report_period="20261231"').fetchone()[0]
print(f'20261231 行数: {r}')

r = con.execute('SELECT COUNT(*) FROM stock_yjyg_report WHERE report_period="20260930"').fetchone()[0]
print(f'20260930 行数: {r}')

r = con.execute('SELECT source_tag, as_of, level_tag, announce_date FROM stock_yjyg_report WHERE report_period="20261231" LIMIT 3').fetchall()
for r in r:
    print('  ', r)

src = con.execute('SELECT source_tag, COUNT(*) FROM stock_yjyg_report GROUP BY source_tag').fetchall()
print('source_tag 分布:', src)

asof_null = con.execute('SELECT COUNT(*) FROM stock_yjyg_report WHERE as_of IS NULL').fetchone()[0]
print(f'as_of NULL: {asof_null}')

src_null = con.execute('SELECT COUNT(*) FROM stock_yjyg_report WHERE source_tag IS NULL').fetchone()[0]
print(f'source_tag NULL: {src_null}')

lt_null = con.execute('SELECT COUNT(*) FROM stock_yjyg_report WHERE level_tag IS NULL').fetchone()[0]
print(f'level_tag NULL: {lt_null}')

fa = con.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE announce_date > '2026-11-20'").fetchone()[0]
print(f"forward announce (announce > 2026-11-20): {fa}")