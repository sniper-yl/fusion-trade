import sqlite3, json, hashlib

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")

out = {}

# DDL of new table
ddl = con.execute("SELECT sql FROM sqlite_master WHERE name='stock_lhb_seat_history'").fetchone()
out["ddl"] = ddl[0] if ddl else None

# What dup groups look like on (code, trade_date, seat_uid)
rows = con.execute("""
SELECT code, trade_date, seat_uid, COUNT(*) c
FROM stock_lhb_seat_history GROUP BY 1,2,3 HAVING c>1 LIMIT 5
""").fetchall()
out["dup_samples"] = rows

# Full row content for one dup group
if rows:
    code, td, uid, c = rows[0]
    out["dup_group_rows"] = con.execute(
        "SELECT * FROM stock_lhb_seat_history WHERE code=? AND trade_date=? AND seat_uid=?",
        (code, td, uid)).fetchall()

# Candidate narrower unique keys
for cols in (("code","trade_date","reason","rank","seat_uid"),
             ("code","trade_date","seat_uid","reason","direction")):
    q = f"SELECT COUNT(*) FROM (SELECT {','.join(cols)} FROM stock_lhb_seat_history GROUP BY 1 HAVING COUNT(*)>1)"
    out["dup_on_" + "_".join(cols)] = con.execute(q).fetchone()[0]

# Non-null uid distinct count
out["distinct_nonnull_uid"] = con.execute(
    "SELECT COUNT(DISTINCT seat_uid) FROM stock_lhb_seat_history WHERE seat_uid IS NOT NULL AND seat_uid<>''").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
