import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")
H = "stock_lhb_seat_history"

out = {}
# 同名多码组（复刻 attempt-6「同名多码 82 组」）
out["same_name_multi_code_groups"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT seat_name FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1 HAVING COUNT(DISTINCT operate_dept_code)>1)
""").fetchone()[0]

# 同码异名组（复刻 attempt-6「同码异名 7,530 组」）
out["same_code_multi_name_groups"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT code FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1 HAVING COUNT(DISTINCT seat_name)>1)
""").fetchone()[0]

# 判据3 主约束：同一 operate_dept_code 只对应一个 uid（uid = 'S'+dept_code）
out["same_dept_multi_uid"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT operate_dept_code FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1 HAVING COUNT(DISTINCT seat_uid)>1)
""").fetchone()[0]

# 全部 82 个同名多码组的明细（登记清单证据）
rows = con.execute(f"""
SELECT seat_name, COUNT(DISTINCT operate_dept_code) ncodes,
       GROUP_CONCAT(DISTINCT operate_dept_code) codes
FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
GROUP BY 1 HAVING ncodes>1 ORDER BY ncodes DESC, seat_name
""").fetchall()
out["detail_82_groups"] = [{"seat_name": r[0], "n_codes": r[1], "codes": r[2]} for r in rows]
out["detail_82_total_rows"] = con.execute(f"""
SELECT COUNT(*) FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  AND seat_name IN (SELECT seat_name FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
    GROUP BY 1 HAVING COUNT(DISTINCT operate_dept_code)>1)
""").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
