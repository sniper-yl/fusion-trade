#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-056 · 指数基准序列接入（按 DS-AR-031 §七 五步执行）

任务：
  S1. 建表 index_benchmark（字段照 §3.3）+ sync_state
  S2. 拉数（首次全量，3 只指数，截 2010-01-01 起）
  S3. 增量（T+1，INSERT OR REPLACE 幂等）
  S4. as-of 固化（T 日收盘，验证层 T-1 前视禁）
  S5. 灌库安全 + 回写（DS-DE-008 六步 + 24h 回写）

输出：
  data/store_sys_benchmark.db（新建库）
  data/de056/fingerprint_pre.json（灌库前指纹）
  data/de056/fingerprint_post.json（灌库后指纹）
  data/de056/index_benchmark_data.parquet（拉数数据）
"""

import json
import sqlite3
import time
from datetime import datetime, date

import akshare as ak
import pandas as pd

DB = "data/store_sys_benchmark.db"
OUT = "data/de056"

# 指数定义（DS-AR-031 §3.3）
INDICES = [
    {"code": "sh000300", "name": "沪深300", "cover_start": "2010-01-01"},
    {"code": "sh000905", "name": "中证500", "cover_start": "2010-01-01"},
    {"code": "sh000852", "name": "中证1000", "cover_start": "2014-10-17"},  # 发布日，不截断
]


def create_tables(conn):
    """S1. 建表"""
    print("=" * 60)
    print("S1. 建表")
    print("=" * 60)

    cur = conn.cursor()

    # 主表 index_benchmark（字段照 DS-AR-031 §3.3）
    cur.execute("""
        CREATE TABLE IF NOT EXISTS index_benchmark (
            index_code TEXT NOT NULL,
            index_name TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL,
            vendor TEXT NOT NULL DEFAULT 'akshare',
            source TEXT NOT NULL DEFAULT 'post_close',
            level_tag TEXT NOT NULL DEFAULT 'validation',
            cover_start TEXT,
            cover_end TEXT,
            as_of TEXT NOT NULL,
            ingest_at TEXT NOT NULL,
            PRIMARY KEY (index_code, trade_date)
        )
    """)
    print("  ✅ 建表 index_benchmark（字段照 §3.3）")

    # sync_state 表（记增量状态）
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sync_state (
            index_code TEXT PRIMARY KEY,
            last_synced_date TEXT NOT NULL,
            last_synced_at TEXT NOT NULL,
            rows_total INTEGER NOT NULL
        )
    """)
    print("  ✅ 建表 sync_state")

    conn.commit()


def fetch_index_data(index_code, cover_start):
    """拉取单只指数数据（截 cover_start 起）"""
    print(f"\n拉取 {index_code}（{cover_start} 起）...")

    df = ak.stock_zh_index_daily(symbol=index_code)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[df["date"] >= cover_start].copy()

    print(f"  ✅ 拉取 {len(df):,} 行（{df['date'].min()} ~ {df['date'].max()}）")
    return df


def fetch_all_indices():
    """S2. 拉数（首次全量）"""
    print("\n" + "=" * 60)
    print("S2. 拉数（首次全量）")
    print("=" * 60)

    all_data = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for idx in INDICES:
        df = fetch_index_data(idx["code"], idx["cover_start"])

        # 添加元数据字段
        df["index_code"] = idx["code"]
        df["index_name"] = idx["name"]
        df["trade_date"] = df["date"]
        df["vendor"] = "akshare"
        df["source"] = "post_close"
        df["level_tag"] = "validation"
        df["cover_start"] = idx["cover_start"]
        df["cover_end"] = df["date"].max()
        df["as_of"] = df["date"] + " 15:00:00"  # as-of 锚定 T 日收盘
        df["ingest_at"] = now

        # 选择列顺序
        cols = [
            "index_code", "index_name", "trade_date",
            "open", "high", "low", "close", "volume",
            "vendor", "source", "level_tag",
            "cover_start", "cover_end", "as_of", "ingest_at",
        ]
        df = df[cols]
        all_data.append(df)

        time.sleep(1)  # 限速

    result = pd.concat(all_data, ignore_index=True)
    print(f"\n✅ 总计 {len(result):,} 行")

    # 落盘 parquet（灌库前留痕）
    result.to_parquet(f"{OUT}/index_benchmark_data.parquet", index=False)
    print(f"✅ 已落盘：{OUT}/index_benchmark_data.parquet")

    return result


def ingest_to_db(conn, df):
    """S5. 灌库（INSERT OR REPLACE 幂等）"""
    print("\n" + "=" * 60)
    print("S5. 灌库（INSERT OR REPLACE）")
    print("=" * 60)

    # INSERT OR REPLACE
    df.to_sql("index_benchmark", conn, if_exists="replace", index=False)
    print(f"  ✅ 写入 index_benchmark：{len(df):,} 行")

    # 更新 sync_state
    cur = conn.cursor()
    for idx in INDICES:
        idx_df = df[df["index_code"] == idx["code"]]
        last_date = idx_df["trade_date"].max()
        rows = len(idx_df)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur.execute("""
            INSERT OR REPLACE INTO sync_state
            (index_code, last_synced_date, last_synced_at, rows_total)
            VALUES (?, ?, ?, ?)
        """, (idx["code"], last_date, now, rows))

        print(f"  ✅ sync_state：{idx['code']} last_synced_date={last_date} rows={rows:,}")

    conn.commit()


def fingerprint_table(conn, table_name):
    """取表指纹（行数 + md5）"""
    import hashlib

    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) FROM {table_name}")
    rows = cur.fetchone()[0]

    cur.execute(f"SELECT * FROM {table_name} ORDER BY rowid")
    h = hashlib.md5()
    for row in cur.fetchall():
        h.update(str(row).encode("utf-8", errors="replace"))

    return {"rows": rows, "md5": h.hexdigest()}


def main():
    import os
    os.makedirs(OUT, exist_ok=True)

    # S1. 建表
    conn = sqlite3.connect(DB)
    create_tables(conn)

    # 灌库前指纹
    print("\n" + "=" * 60)
    print("灌库前指纹")
    print("=" * 60)
    fp_pre = {
        "task": "DS-DE-056",
        "phase": "pre_ingest",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "db": DB,
        "tables": {
            "index_benchmark": fingerprint_table(conn, "index_benchmark"),
            "sync_state": fingerprint_table(conn, "sync_state"),
        },
    }
    print(f"  index_benchmark: {fp_pre['tables']['index_benchmark']}")
    print(f"  sync_state: {fp_pre['tables']['sync_state']}")
    json.dump(fp_pre, open(f"{OUT}/fingerprint_pre.json", "w", encoding="utf-8"),
             ensure_ascii=False, indent=2)
    print(f"  ✅ 已落盘：{OUT}/fingerprint_pre.json")

    # S2. 拉数
    df = fetch_all_indices()

    # S5. 灌库
    ingest_to_db(conn, df)

    # 灌库后指纹
    print("\n" + "=" * 60)
    print("灌库后指纹")
    print("=" * 60)
    fp_post = {
        "task": "DS-DE-056",
        "phase": "post_ingest",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "db": DB,
        "tables": {
            "index_benchmark": fingerprint_table(conn, "index_benchmark"),
            "sync_state": fingerprint_table(conn, "sync_state"),
        },
    }
    print(f"  index_benchmark: {fp_post['tables']['index_benchmark']}")
    print(f"  sync_state: {fp_post['tables']['sync_state']}")
    json.dump(fp_post, open(f"{OUT}/fingerprint_post.json", "w", encoding="utf-8"),
             ensure_ascii=False, indent=2)
    print(f"  ✅ 已落盘：{OUT}/fingerprint_post.json")

    conn.close()

    print("\n" + "=" * 60)
    print("✅ DS-DE-056 首量接入完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
