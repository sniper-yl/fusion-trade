# -*- coding: utf-8 -*-
"""SL-DE-118 全量验证（分块 by code，避免全表逐行/相关子查询超时）"""
import sqlite3, json, os, bisect, sys, time

DB = "file:data/fusiontrader.db?mode=ro"
FLAG = 0.001

def main():
    con = sqlite3.connect(DB, uri=True)
    cur = con.cursor()
    codes = [r[0] for r in cur.execute(
        "SELECT DISTINCT m.code FROM daily_market_cap m JOIN stock_daily d ON d.code=m.code AND d.trade_date=m.trade_date")]
    t0 = time.time()
    tot_days = tot_flag = tot_noshare = 0
    rels = []
    for idx, code in enumerate(codes):
        sc = cur.execute("SELECT change_date,circulating_shares FROM share_capital "
                         "WHERE code=? AND circulating_shares>0 ORDER BY change_date", (code,)).fetchall()
        rows = cur.execute("SELECT d.trade_date,d.close,m.circulating_mv FROM stock_daily d "
                           "JOIN daily_market_cap m ON m.code=d.code AND m.trade_date=d.trade_date "
                           "WHERE d.code=? AND d.close>0 AND m.circulating_mv>0 ORDER BY d.trade_date", (code,)).fetchall()
        if sc and rows:
            sd = [d for d, _ in sc]; ss = [s for _, s in sc]
            for td, close, mv in rows:
                i = bisect.bisect_right(sd, td) - 1
                if i < 0:
                    tot_noshare += 1; continue
                rel = abs(ss[i] * close - mv) / mv
                rels.append(rel); tot_days += 1
                if rel > FLAG: tot_flag += 1
        elif rows:
            tot_noshare += len(rows)
        if (idx + 1) % 500 == 0:
            print(f"  ..{idx+1}/{len(codes)} codes, days={tot_days}, {time.time()-t0:.0f}s", flush=True)
    rels.sort(); n = len(rels)
    out = {"n_codes": len(codes), "n_days": n, "n_flag": tot_flag, "n_noshare": tot_noshare,
           "flag_pct": tot_flag / n if n else None,
           "rel_median": rels[n // 2] if n else None, "rel_p999": rels[int(n * 0.999)] if n else None,
           "rel_max": rels[-1] if n else None, "elapsed_s": round(time.time() - t0, 1)}
    os.makedirs("data/slde118", exist_ok=True)
    json.dump(out, open("data/slde118/full_verify.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("RESULT:", json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
