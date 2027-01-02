"""SL-AR-044 read-only 30-day as-of window sample feasibility across 204 PIT dates."""
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

DB = "file:data/fusiontrader.db?mode=ro&immutable=1"
c = sqlite3.connect(DB, uri=True)
c.execute("PRAGMA query_only=ON")

pit = defaultdict(set)
pit_inc = defaultdict(set)
for rd, code, inc in c.execute("SELECT rebalance_date, code, included FROM universe_snapshot_pit"):
    pit[rd].add(code)
    if inc == 1:
        pit_inc[rd].add(code)
dates = sorted(pit)
print(f"PIT dates={len(dates)} [{dates[0]}..{dates[-1]}] 2020+={sum(d>='2020-01-01' for d in dates)}", flush=True)


def window_stats(label, rows, window=30):
    """rows: iterable of (anchor_date_str, code). Count distinct PIT-eligible codes with >=1 row in [rb-29,rb]."""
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
        res.append((rb, len(s & pit[rb]), len(s & pit_inc[rb])))
    def cnt(sub, thr):
        return sum(n >= thr for _, n, _ in sub), sum(ni >= thr for _, _, ni in sub)
    a30, i30 = cnt(res, 30)
    a50, i50 = cnt(res, 50)
    r20 = [r for r in res if r[0] >= "2020-01-01"]
    a50_20, i50_20 = cnt(r20, 50)
    med = sorted(n for _, n, _ in res)[len(res) // 2]
    med_i = sorted(ni for _, _, ni in res)[len(res) // 2]
    print(f"[{label}] all>=30:{a30}/204 >=50:{a50}/204 inc>=30:{i30} inc>=50:{i50} | "
          f"2020+ >=50:{a50_20}/84 inc>=50:{i50_20}/84 | median all={med} inc={med_i}", flush=True)


FAMILIES = [
    ("lhb_seat_all(as_of)", "SELECT as_of, code FROM stock_lhb_seat_history"),
    ("lhb_seat_inst(as_of)", "SELECT as_of, code FROM stock_lhb_seat_history WHERE seat_type='institution'"),
    ("lhb_seat_brokerage(as_of)", "SELECT as_of, code FROM stock_lhb_seat_history WHERE seat_type='brokerage'"),
    ("lhb_seat_northbound(as_of)", "SELECT as_of, code FROM stock_lhb_seat_history WHERE seat_type='northbound'"),
    ("lhb_detail(as_of)", "SELECT as_of, code FROM stock_lhb_detail"),
    ("board_history_all(trade_date)", "SELECT trade_date, code FROM board_history"),
    ("board_history_lianban>=2", "SELECT trade_date, code FROM board_history WHERE lianban>=2"),
    ("board_history_lianban>=3", "SELECT trade_date, code FROM board_history WHERE lianban>=3"),
    ("zhaaban(trade_date)", "SELECT trade_date, code FROM stock_zhaaban"),
    ("dzjy_all(trade_date)", "SELECT trade_date, code FROM stock_dzjy_detail"),
    ("dzjy_inst_any_dept", "SELECT trade_date, code FROM stock_dzjy_detail WHERE buyer_dept LIKE '%机构专用%' OR seller_dept LIKE '%机构专用%'"),
    ("gdhq_change(filing_date)", "SELECT filing_date, code FROM stock_gdhq_change"),
    ("yjyg(announce_date)", "SELECT announce_date, code FROM stock_yjyg_report"),
    ("yjkb(announce_date)", "SELECT announce_date, code FROM stock_yjkb_report"),
    ("xdxr(ex_date)", "SELECT ex_date, code FROM stock_xdxr_event"),
    ("unlock(trade_date)", "SELECT trade_date, code FROM stock_unlock"),
    ("l4_fund_flow(trade_date)", "SELECT trade_date, code FROM stock_l4_fund_flow_eastmoney"),
    ("st_period(ann_date)", "SELECT ann_date, code FROM stock_st_period"),
]
for label, sql in FAMILIES:
    window_stats(label, c.execute(sql))
c.close()
