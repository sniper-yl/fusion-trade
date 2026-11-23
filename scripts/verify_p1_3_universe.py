"""P1-3 universe 装载 · §三 8 项验收脚本（只读，不改库）。

用法：
  python scripts/verify_p1_3_universe.py

输出：§三 验收 1-6 的实测数字（可复跑）。
验收 4（无前视）/7（R4/R5 grep）见交付报告中的 grep 命令；验收 8（12 表零污染）用
  python scripts/verify_p1_3_universe.py --dump-tables > /tmp/before.txt
  pytest -q
  python scripts/verify_p1_3_universe.py --dump-tables > /tmp/after.txt
  diff /tmp/before.txt /tmp/after.txt
"""
import os
import sys
import sqlite3
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DB = os.path.join(ROOT, "data", "fusiontrader.db")
CACHE = os.path.join(ROOT, "data", ".a_list_cache.txt")
START, END = "2024-11-04", "2026-10-30"


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def auth_list():
    out = []
    with open(CACHE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(line.split("\t")[0])
    return out


# ---------------- 验收 8 辅助：全表计数 ----------------
def dump_tables():
    c = conn()
    tables = [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    for t in tables:
        n = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t}\t{n}")
    c.close()


# ---------------- 验收 1：股票池正确性 ----------------
def v1_pool():
    auth = auth_list()
    c = conn()
    db_codes = {r[0] for r in c.execute("SELECT DISTINCT code FROM stock_daily")}
    n_auth, n_db = len(auth), len(db_codes)
    missing = sorted(set(auth) - db_codes)
    extra = sorted(db_codes - set(auth))
    ratio = n_db / n_auth if n_auth else 0
    print("== 验收1 股票池正确性 ==")
    print(f"【全历史口径】akshare 东财全 A 列表（含已退市）={n_auth}  落库 distinct code={n_db}  比值={ratio:.4f}")
    # 差额归因：权威列表里的「窗口前已退市」代码本就无窗口内行情
    logged = {r[0] for r in c.execute(
        "SELECT code FROM dirty_data_ledger WHERE issue='NO_DATA'")}
    unlogged = [x for x in missing if x not in logged]
    print(f"  权威列表有而库中无({len(missing)})：其中 {len(missing) - len(unlogged)} 只已登 NO_DATA 台账"
          f"（窗口前已退市，无窗口内行情），未登记 {len(unlogged)} 只 {unlogged[:10]}")
    print(f"  库中有而权威列表无({len(extra)}): {extra[:20]}")
    print("  说明：±2% 判据应对「时点权威列表」判定（回测窗口会纳入期间退市的股票）。")
    print("        时点口径核对见 scripts/crosscheck_universe_pool.py（Baostock query_all_stock）")
    # 抽样 20 个代码（人工核验为股票非基金）
    sample = [r for r in c.execute(
        "SELECT DISTINCT d.code, m.name FROM stock_daily d LEFT JOIN stock_meta m ON d.code=m.code "
        "ORDER BY d.code LIMIT 20")]
    print("抽样 20 代码（核验：应为股票，非基金/债券/权证）:")
    for r in sample:
        print(f"  {r[0]}\t{r[1]}")
    c.close()
    return n_auth, n_db, missing


# ---------------- 验收 2：覆盖度 ----------------
def v2_coverage():
    c = conn()
    cal = [r[0] for r in c.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? AND trade_date<=? ORDER BY trade_date",
        (START, END))]
    n_cal = len(cal)
    ipo = {r[0]: r[1] for r in c.execute("SELECT code, ipo_date FROM stock_meta")}
    counts = {r[0]: r[1] for r in c.execute(
        "SELECT code, COUNT(*) FROM stock_daily WHERE trade_date>=? AND trade_date<=? GROUP BY code",
        (START, END))}
    import bisect
    low, new_listings = [], []
    for code, cnt in counts.items():
        ip = ipo.get(code)
        if ip and ip > START:
            exp = len(cal) - bisect.bisect_left(cal, ip)
            new_listings.append((code, ip, cnt, exp))
        else:
            exp = n_cal
        cov = cnt / exp if exp else 0
        if cov < 0.95:
            low.append((code, cnt, exp, round(cov, 3)))
    print("== 验收2 覆盖度 ==")
    print(f"日历交易日数={n_cal}  有行情代码数={len(counts)}")
    print(f"覆盖率<95% 的代码数={len(low)}（次新股除外判据）")
    for x in sorted(low, key=lambda t: t[3])[:30]:
        print(f"  LOW {x[0]} rows={x[1]}/{x[2]} cov={x[3]}")
    print(f"次新股（ipo_date > {START}，覆盖率分母按上市日起算）共 {len(new_listings)} 只:")
    for x in new_listings[:30]:
        print(f"  NEW {x[0]} ipo={x[1]} rows={x[2]}/{x[3]}")
    c.close()
    return low, new_listings


# ---------------- 验收 3：circulating_mv 正确性 ----------------
def v3_market_cap(sample_codes=None, sample_dates=None):
    c = conn()
    if sample_codes is None:
        sample_codes = ["sh.600000", "sz.000001", "sz.000002", "sh.600519", "sz.300750"]
    if sample_dates is None:
        sample_dates = [START, "2025-06-30", END]
    print("== 验收3 circulating_mv 正确性（5 票 × 3 日，复算偏差 <0.5%）==")
    worst = 0.0
    for code in sample_codes:
        for d in sample_dates:
            row = c.execute(
                "SELECT d.close, m.circulating_mv FROM stock_daily d "
                "LEFT JOIN daily_market_cap m ON d.code=m.code AND d.trade_date=m.trade_date "
                "WHERE d.code=? AND d.trade_date=?", (code, d)).fetchone()
            if not row or row[0] is None or row[1] is None:
                print(f"  {code} {d}: 缺数据 close={row[0] if row else None} mv={row[1] if row else None}")
                continue
            close, mv_db = row[0], row[1]
            sc = c.execute(
                "SELECT circulating_shares FROM share_capital WHERE code=? AND change_date<=? "
                "ORDER BY change_date DESC LIMIT 1", (code, d)).fetchone()
            if not sc or sc[0] is None:
                print(f"  {code} {d}: 无股本历史，mv 应为 NULL 而实际={mv_db}")
                continue
            mv_calc = sc[0] * close
            dev = abs(mv_calc - mv_db) / mv_db if mv_db else 0
            worst = max(worst, dev)
            print(f"  {code} {d}: shares={sc[0]:.0f} close={close} mv_db={mv_db:.4e} "
                  f"mv_calc={mv_calc:.4e} dev={dev:.2e} {'OK' if dev < 0.005 else 'FAIL'}")
    print(f"最大偏差={worst:.2e}  判据(<0.5%): {'PASS' if worst < 0.005 else 'FAIL'}")
    c.close()
    return worst


# ---------------- 验收 5：各期截面数 ----------------
def v5_periods():
    c = conn()
    rows = c.execute(
        "SELECT rebalance_date, SUM(included) n, COUNT(*) total FROM universe_snapshot "
        "GROUP BY rebalance_date ORDER BY rebalance_date").fetchall()
    print("== 验收5 各期截面数（月度）==")
    print(f"期数={len(rows)}")
    low = []
    for r in rows:
        flag = "  <30 样本不足·未验证" if r[1] < 30 else ""
        if r[1] < 30:
            low.append(r[0])
        print(f"  {r[0]}  included={r[1]:5d}  全池={r[2]}{flag}")
    print(f"<30 的期: {low if low else '无'}")
    c.close()
    return rows, low


# ---------------- 验收 6：R1 缺失留 NULL 统计 ----------------
def v6_r1():
    c = conn()
    print("== 验收6 R1 缺失留 NULL 统计 ==")
    q = lambda sql: c.execute(sql).fetchone()[0]
    stats = {
        "stock_daily 总行数": q("SELECT COUNT(*) FROM stock_daily"),
        "close IS NULL 行数": q("SELECT COUNT(*) FROM stock_daily WHERE close IS NULL"),
        "volume IS NULL 行数": q("SELECT COUNT(*) FROM stock_daily WHERE volume IS NULL"),
        "adj_factor IS NULL 行数": q("SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL"),
        "filled=1 行数": q("SELECT COUNT(*) FROM stock_daily WHERE filled=1"),
        "daily_market_cap 行数": q("SELECT COUNT(*) FROM daily_market_cap"),
        "circulating_mv IS NULL 行数": q("SELECT COUNT(*) FROM daily_market_cap WHERE circulating_mv IS NULL"),
        "有行情但无股本(致 mv 缺失)代码数": q(
            "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE code NOT IN (SELECT DISTINCT code FROM share_capital)"),
        "share_capital 代码数": q("SELECT COUNT(DISTINCT code) FROM share_capital"),
        "stock_meta ipo_date IS NULL 代码数": q("SELECT COUNT(*) FROM stock_meta WHERE ipo_date IS NULL"),
        "stock_meta out_date 非空(退市)代码数": q("SELECT COUNT(*) FROM stock_meta WHERE out_date IS NOT NULL AND out_date<>''"),
        "stock_st_history 代码数": q("SELECT COUNT(DISTINCT code) FROM stock_st_history"),
        "stock_st_history 行数": q("SELECT COUNT(*) FROM stock_st_history"),
    }
    for k, v in stats.items():
        print(f"  {k}: {v}")
    c.close()
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump-tables", action="store_true", help="只打印全表计数（用于 12 表零污染 diff）")
    args = ap.parse_args()
    if args.dump_tables:
        dump_tables()
        sys.exit(0)
    print(f"DB={DB}")
    v1_pool()
    print()
    v2_coverage()
    print()
    v3_market_cap()
    print()
    v5_periods()
    print()
    v6_r1()
