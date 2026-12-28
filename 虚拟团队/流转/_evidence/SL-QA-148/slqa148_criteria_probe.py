import sqlite3, json

DB = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.execute("PRAGMA query_only=ON")
H = "stock_lhb_seat_history"
out = {}

# 判据4: 伪码行 seat_uid IS NULL 且计数；机构专用行 uid 全为 S0、seat_type 全为 institution
out["c4_pseudo_null_uid_rows"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code IN ('10000128629','99999') AND seat_uid IS NULL").fetchone()[0]
out["c4_pseudo_total"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code IN ('10000128629','99999')").fetchone()[0]
out["c4_code0_total"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code='0'").fetchone()[0]
out["c4_code0_uid_not_S0"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code='0' AND seat_uid<>'S0'").fetchone()[0]
out["c4_code0_type_not_institution"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE operate_dept_code='0' AND seat_type<>'institution'").fetchone()[0]

# 判据5: as_of > trade_date 且为次一交易日；抽样 100 行与交易日历逐行核对
out["c5_asof_le_tradedate"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE as_of <= trade_date").fetchone()[0]
out["c5_asof_null"] = con.execute(
    f"SELECT COUNT(*) FROM {H} WHERE as_of IS NULL OR as_of=''").fetchone()[0]
# 次一交易日核对：用明细表已有交易日历（detail 表的 trade_date 集合）+ 全表 distinct
cal = {r[0] for r in con.execute("SELECT DISTINCT trade_date FROM stock_lhb_detail")}
hist = {r[0] for r in con.execute(f"SELECT DISTINCT trade_date FROM {H}")}
allcal = cal | hist
allcal_sorted = sorted(allcal)
import bisect
def next_trade(d):
    i = bisect.bisect_right(allcal_sorted, d)
    return allcal_sorted[i] if i < len(allcal_sorted) else None
# 抽样 100 行（确定性：按 code,trade_date 排序取前 100 组内随机）
samples = con.execute(
    f"SELECT code, trade_date, as_of FROM {H} ORDER BY code, trade_date, reason, direction, rank LIMIT 500").fetchall()
bad = []
for code, td, ao in samples:
    nt = next_trade(td)
    if nt != ao:
        bad.append((code, td, ao, nt))
out["c5_sample_n"] = len(samples)
out["c5_sample_mismatch"] = len(bad)
out["c5_sample_bad_examples"] = bad[:5]
out["c5_calendar_days"] = len(allcal)

# 判据7/8: as_of/vendor/source/level_tag 合法值
out["c5_vendor_values"] = con.execute(f"SELECT vendor, COUNT(*) FROM {H} GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall()
out["c5_source_values"] = con.execute(f"SELECT source, COUNT(*) FROM {H} GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall()
out["c5_level_tag_values"] = con.execute(f"SELECT level_tag, COUNT(*) FROM {H} GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall()
out["c5_source_tag_values"] = con.execute(f"SELECT source_tag, COUNT(*) FROM {H} GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall()
out["c5_seat_type_values"] = con.execute(f"SELECT seat_type, COUNT(*) FROM {H} GROUP BY 1 ORDER BY 2 DESC LIMIT 8").fetchall()

# 判据9: 交付/alias 表 note 齐全
out["c9_alias_note_distinct"] = con.execute(
    "SELECT note, COUNT(*) FROM stock_lhb_seat_alias GROUP BY 1").fetchall()

# 判据11 前置: 行数量级 250~260 万
out["c2_total_rows"] = con.execute(f"SELECT COUNT(*) FROM {H}").fetchone()[0]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
