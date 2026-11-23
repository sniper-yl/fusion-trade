"""只读：导出 universe_snapshot 的逐期 included / reason 分布 / 52 只明细，供 B-1 返修前后比对。"""
import os
import sqlite3
import tempfile
from collections import Counter

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  "data", "fusiontrader.db")

c = sqlite3.connect(DB, timeout=30)
out = []
out.append("=== 逐期 included ===")
tot = 0
for reb, n in c.execute(
        "SELECT rebalance_date, SUM(included) FROM universe_snapshot "
        "GROUP BY rebalance_date ORDER BY rebalance_date"):
    out.append("%s %d" % (reb, n))
    tot += n
out.append("TOTAL %d" % tot)
out.append("ROWS %d" % c.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0])
out.append("=== reason 分布 ===")
for r, n in c.execute(
        "SELECT exclude_reason, COUNT(*) FROM universe_snapshot "
        "GROUP BY exclude_reason ORDER BY 2 DESC"):
    out.append("%s %d" % (r, n))

share = {x[0] for x in c.execute("SELECT DISTINCT code FROM share_capital")}
daily = {x[0] for x in c.execute("SELECT DISTINCT code FROM stock_daily")}
miss = sorted(daily - share)
out.append("=== 52 只无股本票 reason 分布 ===")
cnt = Counter()
for code in miss:
    for (rs,) in c.execute(
            "SELECT exclude_reason FROM universe_snapshot WHERE code=?", (code,)):
        cnt[rs] += 1
for k, v in cnt.items():
    out.append("%s %d" % (k, v))
out.append("=== 52 只逐期 reason 明细 ===")
for code in miss:
    rows = list(c.execute(
        "SELECT rebalance_date, exclude_reason FROM universe_snapshot "
        "WHERE code=? ORDER BY rebalance_date", (code,)))
    out.append("%s %s" % (code, " ".join("%s:%s" % r for r in rows)))

path = os.path.join(tempfile.gettempdir(), "snapshot_state.txt")
with open(path, "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print(path)
print("\n".join(out[:40]))
