import sqlite3, json, hashlib, sys

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
URI = f"file:{DB}?mode=ro&immutable=1"
con = sqlite3.connect(URI, uri=True)
con.execute("PRAGMA query_only=ON")

out = {}

# 1. 新表 stock_lhb_seat_history
try:
    r = con.execute("""SELECT COUNT(*), COUNT(DISTINCT trade_date),
                       MIN(trade_date), MAX(trade_date)
                       FROM stock_lhb_seat_history""").fetchone()
    out["history"] = {"rows": r[0], "days": r[1], "min": r[2], "max": r[3]}
    out["history"]["uid_null"] = con.execute(
        "SELECT COUNT(*) FROM stock_lhb_seat_history WHERE seat_uid IS NULL OR seat_uid=''").fetchone()[0]
    out["history"]["uid_prefix_bad"] = con.execute(
        "SELECT COUNT(*) FROM stock_lhb_seat_history WHERE seat_uid NOT LIKE 'S%'").fetchone()[0]
    out["history"]["dept_null"] = con.execute(
        "SELECT COUNT(*) FROM stock_lhb_seat_history WHERE operate_dept_code IS NULL OR operate_dept_code=''").fetchone()[0]
    out["history"]["dup_key"] = con.execute(
        """SELECT COUNT(*) FROM (SELECT code, trade_date, seat_uid, COUNT(*) c
           FROM stock_lhb_seat_history GROUP BY 1,2,3 HAVING c>1)""").fetchone()[0]
except Exception as e:
    out["history"] = {"error": repr(e)}

# 2. alias 表
try:
    r = con.execute("""SELECT COUNT(*), COUNT(DISTINCT note),
                       SUM(note='SL-DE-145 machine identity')
                       FROM stock_lhb_seat_alias""").fetchone()
    out["alias"] = {"rows": r[0], "distinct_note": r[1], "machine_identity": r[2]}
except Exception as e:
    out["alias"] = {"error": repr(e)}

# 3. 现役三表
for t in ("stock_lhb_seat", "stock_lhb_seat_alias", "stock_lhb_detail"):
    try:
        cols = con.execute(f"PRAGMA table_info({t})").fetchall()
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        h = hashlib.md5()
        for row in con.execute(f"SELECT * FROM {t}"):
            h.update(repr(row).encode())
        out[t] = {"cols": len(cols), "rows": n, "shape": list(h.digest())[:0] or None,
                  "sample_md5": h.hexdigest()}
    except Exception as e:
        out[t] = {"error": repr(e)}

print(json.dumps(out, ensure_ascii=False, indent=2))
