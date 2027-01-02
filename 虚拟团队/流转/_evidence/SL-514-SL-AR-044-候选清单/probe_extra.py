"""SL-AR-044 extra bounded read-only sample probes for F2/F6/F7/F8 candidates."""
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

c = sqlite3.connect("file:data/fusiontrader.db?mode=ro&immutable=1", uri=True)
c.execute("PRAGMA query_only=ON")


def q(label, sql, *args):
    print(f"[{label}] {c.execute(sql, args).fetchall()}", flush=True)


q("limit_down_all", "SELECT COUNT(*), COUNT(DISTINCT code), MIN(trade_date), MAX(trade_date) FROM stock_tradability WHERE is_limit_down=1")
q("limit_down_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date) FROM stock_tradability WHERE is_limit_down=1 AND trade_date BETWEEN '2024-11-01' AND '2026-11-20'")
q("limit_up_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date) FROM stock_tradability WHERE is_limit_up=1 AND trade_date BETWEEN '2024-11-01' AND '2026-11-20'")
q("share_capital_change_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT change_date), MIN(change_date), MAX(change_date) FROM share_capital WHERE change_date BETWEEN '2024-11-01' AND '2026-11-20'")
q("share_capital_reason", "SELECT change_reason, COUNT(*) FROM share_capital GROUP BY change_reason ORDER BY 2 DESC LIMIT 6")
q("stock_suspend", "SELECT COUNT(*), COUNT(DISTINCT code), MIN(suspend_date), MAX(suspend_date), AVG(julianday(resume_date)-julianday(suspend_date)) FROM stock_suspend")

# 30-day window stats for limit_down, limit_up and 90-day for share_capital
pit = defaultdict(set)
for rd, code in c.execute("SELECT rebalance_date, code FROM universe_snapshot_pit"):
    pit[rd].add(code)
dates = sorted(pit)


def win_stats(label, rows, window):
    by_day = defaultdict(set)
    for d, code in rows:
        if d:
            by_day[d].add(code)
    res = []
    for rb in dates:
        rd = date.fromisoformat(rb)
        s = set()
        for k in range(window):
            d = (rd - timedelta(days=k)).isoformat()
            if d in by_day:
                s |= by_day[d]
        res.append(len(s & pit[rb]))
    a30 = sum(n >= 30 for n in res)
    a50 = sum(n >= 50 for n in res)
    r20 = res[len(res) - 84:]
    print(f"[{label}] >=30:{a30}/204 >=50:{a50}/204 2020+>=50:{sum(n>=50 for n in r20)}/84 median={sorted(res)[102]}", flush=True)


win_stats("limit_down_30d", c.execute("SELECT trade_date, code FROM stock_tradability WHERE is_limit_down=1"), 30)
win_stats("limit_up_30d", c.execute("SELECT trade_date, code FROM stock_tradability WHERE is_limit_up=1"), 30)
win_stats("share_capital_90d", c.execute("SELECT change_date, code FROM share_capital"), 90)

# limit-down next-day open events in IS window (bounded by trading calendar)
q("limit_down_open_events_IS", """
WITH td AS (SELECT trade_date, LEAD(trade_date) OVER (ORDER BY trade_date) nxt FROM trade_calendar WHERE is_open=1),
ld AS (SELECT DISTINCT code, trade_date FROM stock_tradability WHERE is_limit_down=1 AND trade_date BETWEEN '2024-11-01' AND '2026-11-20')
SELECT COUNT(*), COUNT(DISTINCT ld.code)
FROM ld JOIN td ON ld.trade_date=td.trade_date
JOIN stock_tradability s ON s.code=ld.code AND s.trade_date=td.nxt AND s.is_limit_down=0
""")
c.close()
