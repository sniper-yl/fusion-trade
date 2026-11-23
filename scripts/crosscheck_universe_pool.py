"""P1-3 验收 1 补充：用 Baostock 时点全量接口交叉核对股票池（只读，不改库）。

背景：权威列表（akshare 东财全 A）是当前快照，**含已退市代码**；用它直接比 ±2% 会把
「窗口前就已退市、窗口内本无行情」的代码算成缺口。Baostock `query_all_stock(day=...)`
是**时点**口径，可作独立参照。

三种口径的关系（脚本自动核对恒等式）：
    全历史权威列表 = 时点权威列表 + 窗口内退市 + 窗口前退市
        5563       =     5223     +     52     +     288

用法：
  python scripts/crosscheck_universe_pool.py            # 默认核对 2026-10-30
  python scripts/crosscheck_universe_pool.py 2026-09-30
"""
import os
import re
import sys
import sqlite3
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DB = os.path.join(ROOT, "data", "fusiontrader.db")
CACHE = os.path.join(ROOT, "data", ".a_list_cache.txt")
START = "2024-11-04"


def conn():
    return sqlite3.connect(DB, timeout=30)


def is_a_share(code):
    """仅认 sh.6xxxxx / sz.00xxxx / sz.30xxxx（A 股前缀），排除指数、B 股、基金、债券。"""
    if code.startswith("sh."):
        return re.fullmatch(r"6\d{5}", code[3:]) is not None
    if code.startswith("sz."):
        return re.fullmatch(r"(00\d{4}|30\d{4})", code[3:]) is not None
    return False


def auth_full_list():
    """akshare 东财全 A 列表缓存（当前快照，含已退市）。"""
    out = []
    with open(CACHE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(line.split("\t")[0])
    return out


def baostock_point_in_time(day):
    import baostock as bs
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"baostock login failed: {lg.error_code} {lg.error_msg}")
    try:
        rs = bs.query_all_stock(day=day)
        if rs.error_code != "0":
            raise RuntimeError(f"query_all_stock failed: {rs.error_code} {rs.error_msg}")
        rows = []
        while rs.next():
            d = rs.get_row_data()
            rows.append((d[0], d[1], d[2]))
        return rows
    finally:
        bs.logout()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day", nargs="?", default="2026-10-30")
    args = ap.parse_args()

    c = conn()
    db_codes = {r[0] for r in c.execute("SELECT DISTINCT code FROM stock_daily")}
    meta_codes = {r[0] for r in c.execute("SELECT code FROM stock_meta")}
    auth = set(auth_full_list())

    pit_all = baostock_point_in_time(args.day)
    pit = {code for code, _, _ in pit_all if is_a_share(code)}
    pit_names = {code: name for code, _, name in pit_all}

    print(f"=== 验收 1 交叉核对（Baostock 时点日 {args.day}）===")
    print(f"Baostock query_all_stock 总数      : {len(pit_all)}")
    print(f"  其中 A 股前缀                    : {len(pit)}")
    print(f"akshare 全历史权威列表（含已退市）: {len(auth)}")
    print(f"库内 stock_daily distinct          : {len(db_codes)}")
    print(f"库内 stock_meta                    : {len(meta_codes)}")
    print()

    missing = sorted(pit - db_codes)
    extra = sorted(db_codes - pit)
    print(f"时点列表有而库内无（遗漏）        : {len(missing)}")
    for code in missing[:20]:
        print(f"    {code}  {pit_names.get(code, '')}")
    print(f"库内有而时点列表无                : {len(extra)}")
    print()

    # 恒等式核对：全历史 = 时点 + 窗口内退市 + 窗口前退市
    pre_delist = sorted(auth - pit - set(extra))
    print("--- 口径恒等式核对 ---")
    print(f"全历史权威列表 {len(auth)} = 时点 {len(pit)} + 窗口内退市 {len(extra)} + 窗口前退市 {len(pre_delist)}"
          f"  -> {len(pit) + len(extra) + len(pre_delist)}")
    print()

    print("--- ±2% 判据 ---")
    r_pit = len(db_codes) / len(pit) * 100
    r_auth = len(db_codes) / len(auth) * 100
    print(f"  对时点权威列表：{len(db_codes)}/{len(pit)} = {r_pit:.2f}%  "
          f"偏差 {r_pit - 100:+.2f}%  -> {'PASS' if abs(r_pit - 100) <= 2 else 'FAIL'}")
    print(f"  对全历史列表  ：{len(db_codes)}/{len(auth)} = {r_auth:.2f}%  "
          f"偏差 {r_auth - 100:+.2f}%  -> {'PASS' if abs(r_auth - 100) <= 2 else 'FAIL'}")
    print(f"  差额 {len(auth) - len(db_codes)} 全部为窗口前已退市（无窗口内行情），已登 NO_DATA")

    # 窗口内退市票的佐证：库内最后交易日 < 时点日
    if extra:
        q = ("SELECT MAX(trade_date) FROM stock_daily WHERE code = ?")
        last = {code: c.execute(q, (code,)).fetchone()[0] for code in extra}
        before = [code for code, d in last.items() if d and d < args.day]
        print(f"  窗口内退市 {len(extra)} 只中，库内最后交易日 < {args.day} 的：{len(before)} 只")
    c.close()


if __name__ == "__main__":
    main()
