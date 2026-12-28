import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")
H = "stock_lhb_seat_history"

out = {}

# --- 判据1: per_year / year_zero_gap ---
per_year = {str(y): n for y, n in con.execute(f"SELECT substr(trade_date,1,4), count(*) FROM {H} GROUP BY 1")}
out["per_year"] = dict(sorted(per_year.items()))
out["year_count"] = len(per_year)
out["year_zero_gap"] = [y for y, n in per_year.items() if n == 0]

# --- 判据3: 非伪码非空 uid 行数 ---
out["non_null_uid_rows"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''").fetchone()[0]
out["total_rows"] = con.execute(f"SELECT COUNT(*) FROM {H}").fetchone()[0]
out["pseudo_null_uid_rows"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE seat_uid IS NULL OR seat_uid=''").fetchone()[0]

# 伪码定义：operate_dept_code IN ('10000128629','99999')
out["pseudo_by_deptcode"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code IN ('10000128629','99999')").fetchone()[0]
out["null_uid_not_pseudo"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE (seat_uid IS NULL OR seat_uid='') "
    f"AND (operate_dept_code IS NULL OR operate_dept_code NOT IN ('10000128629','99999'))").fetchone()[0]
# 空 operate_dept_code 且 uid 非空
out["null_dept_with_uid"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE (operate_dept_code IS NULL OR operate_dept_code='') "
    f"AND seat_uid IS NOT NULL AND seat_uid<>''").fetchone()[0]

# non_pseudo_cross_code: 同一 (code, trade_date, seat_name) 下跨 operate_dept_code -> 多 uid
out["non_pseudo_cross_code"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT code, trade_date, seat_name FROM {H}
  WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1,2,3 HAVING COUNT(DISTINCT operate_dept_code)>1)
""").fetchone()[0]

# same_code_multi_uid: 同一 (code, trade_date, seat_name) 下多 uid
out["same_code_multi_uid"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT code, trade_date, seat_name FROM {H}
  WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1,2,3 HAVING COUNT(DISTINCT seat_uid)>1)
""").fetchone()[0]
out["same_code_multi_uid_detail"] = con.execute(f"""
SELECT code, trade_date, seat_name, COUNT(DISTINCT seat_uid) n,
       GROUP_CONCAT(DISTINCT seat_uid), GROUP_CONCAT(DISTINCT operate_dept_code)
FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
GROUP BY 1,2,3 HAVING n>1 LIMIT 10
""").fetchall()

# 同一 operate_dept_code 跨多 uid（应恒为 1：uid='S'+code）
out["same_dept_multi_uid"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT operate_dept_code FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1 HAVING COUNT(DISTINCT seat_uid)>1)
""").fetchone()[0]
# uid 与 'S'+operate_dept_code 不一致的行
out["uid_not_S_plus_dept"] = con.execute(f"""
SELECT COUNT(*) FROM {H}
WHERE seat_uid IS NOT NULL AND seat_uid<>'' AND seat_uid <> 'S'||COALESCE(operate_dept_code,'')
""").fetchone()[0]

# --- 判据3 续: groups / multi_day_seats / total_days ---
out["groups_code_tradedate_seatname"] = con.execute(f"""
SELECT COUNT(*) FROM (SELECT code, trade_date, seat_name FROM {H} GROUP BY 1,2,3)
""").fetchone()[0]
out["multi_day_seats"] = con.execute(f"""
SELECT COUNT(*) FROM (SELECT code, seat_name FROM {H} GROUP BY 1,2 HAVING COUNT(DISTINCT trade_date)>1)
""").fetchone()[0]
out["total_days_distinct"] = con.execute(f"SELECT COUNT(DISTINCT trade_date) FROM {H}").fetchone()[0]

# zero_multi_code_names: 同名 seat_name 跨多个 operate_dept_code
out["zero_multi_code_names"] = con.execute(f"""
SELECT COUNT(*) FROM (
  SELECT seat_name FROM {H} WHERE seat_uid IS NOT NULL AND seat_uid<>''
  GROUP BY 1 HAVING COUNT(DISTINCT operate_dept_code)>1)
""").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
