import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")

out = {}
# hm_map 表规模
out["hm_map_rows"] = con.execute("SELECT COUNT(*) FROM stock_lhb_hm_map").fetchone()[0]
out["hm_map_cols"] = [r[1] for r in con.execute("PRAGMA table_info(stock_lhb_hm_map)")]

# alias 表结构
out["alias_cols"] = [r[1] for r in con.execute("PRAGMA table_info(stock_lhb_seat_alias)")]

# alias 行的 confidence / alias_type 分布
out["alias_dist"] = con.execute(
    "SELECT alias_type, confidence, source, COUNT(*) FROM stock_lhb_seat_alias GROUP BY 1,2,3").fetchall()

# alias 行的 uid 是否都能在 hm_map / history 找到
out["alias_uid_null"] = con.execute(
    "SELECT COUNT(*) FROM stock_lhb_seat_alias WHERE seat_uid IS NULL OR seat_uid=''").fetchone()[0]

# hm_match 151351 是什么？
try:
    out["hm_map_join_history"] = con.execute(
        """SELECT COUNT(*) FROM stock_lhb_hm_map m JOIN stock_lhb_seat_history h
           ON m.seat_name=h.seat_name""").fetchone()[0]
except Exception as e:
    out["hm_map_join_history"] = repr(e)

# alias join hm_map on seat_name
try:
    out["alias_in_hm_map"] = con.execute(
        """SELECT COUNT(*) FROM stock_lhb_seat_alias a JOIN stock_lhb_hm_map m
           ON a.seat_name=m.seat_name""").fetchone()[0]
except Exception as e:
    out["alias_in_hm_map"] = repr(e)

# 判据8: high confidence 均挂证据 —— alias 表有没有证据字段
try:
    out["alias_high_without_evidence"] = con.execute(
        "SELECT COUNT(*) FROM stock_lhb_seat_alias WHERE confidence='high' AND (evidence IS NULL OR evidence='')").fetchone()[0]
except Exception as e:
    out["alias_high_without_evidence"] = repr(e)

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
