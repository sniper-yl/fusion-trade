import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")
out = {}

out["alias_type_conf"] = con.execute(
    "SELECT alias_type, confidence, COUNT(*) FROM stock_lhb_seat_alias GROUP BY 1,2").fetchall()
out["alias_evidence_null"] = con.execute(
    "SELECT COUNT(*) FROM stock_lhb_seat_alias WHERE evidence IS NULL OR evidence=''").fetchone()[0]
out["alias_high_without_evidence"] = con.execute(
    "SELECT COUNT(*) FROM stock_lhb_seat_alias WHERE confidence='high' AND (evidence IS NULL OR evidence='')").fetchone()[0]
out["alias_note_dist"] = con.execute(
    "SELECT note, COUNT(*) FROM stock_lhb_seat_alias GROUP BY 1").fetchall()
out["alias_level_tag_dist"] = con.execute(
    "SELECT level_tag, COUNT(*) FROM stock_lhb_seat_alias GROUP BY 1").fetchall()
out["alias_sample"] = con.execute(
    "SELECT * FROM stock_lhb_seat_alias LIMIT 2").fetchall()

# 判据8: high 置信均挂证据 —— verify.json 的 hm_match 含义
# hm_match: rows=151351, hm_map_rows=127 -> 用 hm_map 展开后的行数？
out["hm_map_sample"] = con.execute("SELECT * FROM stock_lhb_hm_map LIMIT 2").fetchall()
# history 中 seat_name 命中 hm_map 的行数
out["history_rows_matching_hm_name"] = con.execute(
    """SELECT COUNT(*) FROM stock_lhb_seat_history h
       WHERE EXISTS (SELECT 1 FROM stock_lhb_hm_map m WHERE m.seat_name=h.seat_name)""").fetchone()[0]
out["history_rows_matching_hm_uid"] = con.execute(
    """SELECT COUNT(*) FROM stock_lhb_seat_history h
       WHERE EXISTS (SELECT 1 FROM stock_lhb_hm_map m WHERE m.seat_uid=h.seat_uid)""").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
