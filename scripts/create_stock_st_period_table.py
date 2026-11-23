"""DS-DE-019 S1 · 建 stock_st_period 表（幂等，可指定目标库，先在副本验证）。

口径来源: 交付-DS-AR-013 §五 Q5 十四项（列 / 主键）。
用法: python scripts/create_stock_st_period_table.py --db <path> [--check]
"""
import argparse
import sqlite3

DDL = """
CREATE TABLE IF NOT EXISTS stock_st_period (
    code        TEXT NOT NULL,
    start_date  TEXT NOT NULL,
    end_date    TEXT,
    status      TEXT NOT NULL,
    basis       TEXT NOT NULL,
    source_tag  TEXT NOT NULL,
    ann_date    TEXT,
    note        TEXT,
    PRIMARY KEY (code, start_date, status)
)
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="目标 sqlite 库路径")
    ap.add_argument("--check", action="store_true", help="只打印结构与主键，不建表")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    if not args.check:
        conn.execute(DDL)
        conn.commit()
    cols = list(conn.execute("PRAGMA table_info(stock_st_period)"))
    idx = list(conn.execute("PRAGMA index_list(stock_st_period)"))
    rows = conn.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    print("table_info:")
    for c in cols:
        print("  ", c)
    print("index_list:")
    for i in idx:
        print("  ", i)
    print("rows:", rows)
    conn.close()


if __name__ == "__main__":
    main()
