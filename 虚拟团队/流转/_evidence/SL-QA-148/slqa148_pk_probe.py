import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")

ddl = con.execute("SELECT sql FROM sqlite_master WHERE name='stock_lhb_seat_history'").fetchone()[0]
# print only the PK tail
i = ddl.find("PRIMARY KEY")
print("=== DDL tail ===")
print(ddl[i:i+200])

out = {}
out["non_null_uid_rows"] = con.execute(
    "SELECT COUNT(*) FROM stock_lhb_seat_history WHERE seat_uid IS NOT NULL AND seat_uid<>''").fetchone()[0]
out["total_rows"] = con.execute("SELECT COUNT(*) FROM stock_lhb_seat_history").fetchone()[0]

# duplicate groups excluding NULL uid
out["dup_nonnull_uid_on_3col"] = con.execute("""
SELECT COUNT(*) FROM (SELECT code, trade_date, seat_uid FROM stock_lhb_seat_history
WHERE seat_uid IS NOT NULL AND seat_uid<>'' GROUP BY 1,2,3 HAVING COUNT(*)>1)
""").fetchone()[0]

# how many rows are in dup groups where seat_uid IS NULL
out["dup_null_uid_rows"] = con.execute("""
SELECT COUNT(*) FROM stock_lhb_seat_history WHERE seat_uid IS NULL OR seat_uid=''
""").fetchone()[0]

# cross-code conflict: same seat_name/code across different operate_dept_code
out["same_code_multi_uid"] = con.execute("""
SELECT COUNT(*) FROM (SELECT code, trade_date, seat_name FROM stock_lhb_seat_history
WHERE seat_uid IS NOT NULL AND seat_uid<>'' GROUP BY 1,2,3 HAVING COUNT(DISTINCT seat_uid)>1)
""").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=2))
