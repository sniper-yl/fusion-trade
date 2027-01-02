"""SL-AR-044 read-only included-universe window stats for selected candidate subsets."""
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

c = sqlite3.connect("file:data/fusiontrader.db?mode=ro&immutable=1", uri=True)
c.execute("PRAGMA query_only=ON")
pit = defaultdict(set)
inc = defaultdict(set)
for rd, code, i in c.execute("SELECT rebalance_date, code, included FROM universe_snapshot_pit"):
    pit[rd].add(code)
    if i == 1:
        inc[rd].add(code)
dates = sorted(pit)


def stat(label, rows, w=30):
    bd = defaultdict(set)
    for d, code in rows:
        if d:
            bd[d].add(code)
    res = []
    for rb in dates:
        rd = date.fromisoformat(rb)
        s = set()
        for k in range(w):
            d = (rd - timedelta(days=k)).isoformat()
            if d in bd:
                s |= bd[d]
        res.append((len(s & pit[rb]), len(s & inc[rb])))
    print(f"[{label}] all>=50={sum(a>=50 for a,_ in res)}/204 "
          f"inc>=50={sum(b>=50 for _,b in res)}/204 "
          f"2020+all={sum(a>=50 for a,_ in res[-84:])}/84 "
          f"2020+inc={sum(b>=50 for _,b in res[-84:])}/84 "
          f"med_all={sorted(a for a,_ in res)[102]} med_inc={sorted(b for _,b in res)[102]}",
          flush=True)


stat("limit_down_30d", c.execute("SELECT trade_date,code FROM stock_tradability WHERE is_limit_down=1"))
stat("dzjy_factor_asof_30d", c.execute("SELECT as_of,code FROM stock_dzjy_factor"))
stat("gdhq_incentive_30d", c.execute("SELECT filing_date,code FROM stock_gdhq_change WHERE change_reason='股权激励实施'"))
stat("yjyg_preinc_30d", c.execute("SELECT announce_date,code FROM stock_yjyg_report WHERE forecast_type IN ('预增','略增','扭亏')"))
c.close()
