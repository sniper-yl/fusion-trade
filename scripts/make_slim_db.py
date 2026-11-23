"""从生产库抽取精简测试库。"""
import os, sys, sqlite3, shutil

SRC = os.environ.get("SRC_DB", "data/fusiontrader.db")
DST = os.environ.get("DST_DB", "data/fusiontrader_slim.db")
CODES = ["sh.600000", "sz.000001"]

if os.path.exists(DST):
    os.remove(DST)

src = sqlite3.connect(SRC)
dst = sqlite3.connect(DST)

# copy schema
schema = src.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
for (name, sql) in schema:
    if sql:
        dst.execute(sql)
dst.commit()

# copy rows for selected tables (filtered where applicable)
def copy_table(name, where=None, params=()):
    cols = [r[1] for r in src.execute(f"PRAGMA table_info({name})").fetchall()]
    if not cols:
        return
    q = f"SELECT {','.join(cols)} FROM {name}"
    if where:
        q += " WHERE " + where
    rows = src.execute(q, params).fetchall()
    placeholders = ",".join("?" * len(cols))
    dst.executemany(f"INSERT INTO {name} ({','.join(cols)}) VALUES ({placeholders})", rows)
    dst.commit()

copy_table("stock_meta", "code IN (?,?)", CODES)
copy_table("stock_daily", "code IN (?,?)", CODES)
copy_table("trade_calendar")
copy_table("factor_validation_results", "code IN (?,?)", CODES)
copy_table("factor_pool_scale")
# universe_snapshot: 最近 2 期
rds = [r[0] for r in src.execute("SELECT DISTINCT rebalance_date FROM universe_snapshot ORDER BY rebalance_date DESC LIMIT 2").fetchall()]
for rd in rds:
    copy_table("universe_snapshot", "rebalance_date=?", (rd,))

src.close()
dst.close()

# 让精简库 schema 与当前代码一致（补 cross_section_periods / min_period_n 等增量列）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from src.data import storage
    storage.init_schema(DST)
except Exception as e:
    print("[warn] init_schema skipped:", e)

print("slim db:", DST, os.path.getsize(DST), "bytes")