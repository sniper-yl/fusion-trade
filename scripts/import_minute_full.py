# -*- coding: utf-8 -*-
"""
DS-DE-015 S3 · 全量灌入 .lc5/.lc1 存量到 store_sys_realtime.db

用法:
    python scripts/import_minute_full.py

处理:
  1. 扫描 D:\new_tdx\vipdoc/{sh,sz,bj}/fzline/*.lc5 和 minline/*.lc1
  2. 逐文件解析，open>0 过滤，INSERT OR REPLACE 入 min_bar
  3. 批量事务提交（每 2000 文件或每 500 万行）
  4. 写入 sync_state 记录每频率的行数和过滤数
"""
import sqlite3
import struct
import sys
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.parse_minute_store import (
    TDX_ROOT, RECORD_SIZE, RECORD_FMT, decode_date, decode_time, parse_lc_file
)

DB_PATH = PROJECT_ROOT / "data" / "store_sys_realtime.db"
BATCH_FILES = 2000   # 每 N 个文件提交一次事务
BATCH_ROWS = 5_000_000  # 每 N 行提交一次事务


def init_db(conn: sqlite3.Connection):
    """确保表结构存在（幂等）"""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS min_bar (
            code TEXT NOT NULL,
            market TEXT NOT NULL,
            freq TEXT NOT NULL CHECK (freq IN ('5m','1m')),
            trade_date TEXT NOT NULL,
            bar_time TEXT NOT NULL,
            open REAL NOT NULL,
            high REAL NOT NULL,
            low REAL NOT NULL,
            close REAL NOT NULL,
            amount REAL NOT NULL,
            volume INTEGER NOT NULL,
            ingested_at TEXT NOT NULL,
            source_file TEXT NOT NULL,
            PRIMARY KEY (code, freq, trade_date, bar_time)
        );
        CREATE INDEX IF NOT EXISTS idx_min_bar_trade_date ON min_bar(trade_date);
        CREATE TABLE IF NOT EXISTS sync_state (
            freq TEXT PRIMARY KEY,
            last_synced_date TEXT,
            rows INTEGER DEFAULT 0,
            note TEXT,
            updated_at TEXT
        );
    """)
    conn.commit()


def import_market_files(conn, market: str, freq: str, subdir: str, ext: str):
    """导入某市场某频率的全部文件"""
    src_dir = TDX_ROOT / market / subdir
    files = sorted(src_dir.glob(f"*{ext}"))
    total_files = len(files)
    print(f"[{freq}/{market}] 找到 {total_files} 个文件，目录: {src_dir}")

    inserted_total = 0
    open_zero_total = 0
    file_count = 0
    rows_since_commit = 0

    for idx, path in enumerate(files, 1):
        # 提取代码：sh600000.lc5 -> sh600000
        code = path.stem
        if not code:
            continue

        try:
            rows, open_zero = parse_lc_file(path, freq, market, code)
        except Exception as e:
            print(f"  [!] 解析失败 {path}: {e}", file=sys.stderr)
            continue

        if rows:
            conn.executemany(
                """INSERT OR REPLACE INTO min_bar
                   (code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume, ingested_at, source_file)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                rows,
            )
            inserted_total += len(rows)
            rows_since_commit += len(rows)

        open_zero_total += open_zero
        file_count += 1

        # 批量提交
        if file_count % BATCH_FILES == 0 or rows_since_commit >= BATCH_ROWS:
            conn.commit()
            print(f"  [{file_count}/{total_files}] 已插入 {inserted_total:,} 行，"
                  f"过滤 open<=0 {open_zero_total:,} 行，已提交事务")
            rows_since_commit = 0

    # 最后提交
    conn.commit()
    print(f"[{freq}/{market}] 完成：{file_count} 文件，插入 {inserted_total:,} 行，"
          f"过滤 open<=0 {open_zero_total:,} 行")
    return inserted_total, open_zero_total, file_count


def main():
    print("=" * 60)
    print("DS-DE-015 S3 · 全量灌入分钟数据到 store_sys_realtime.db")
    print("=" * 60)

    conn = sqlite3.connect(str(DB_PATH))
    init_db(conn)

    # 检查是否已有数据（幂等：若已有数据先提示）
    existing = conn.execute("SELECT COUNT(*) FROM min_bar").fetchone()[0]
    if existing > 0:
        print(f"注意：min_bar 已有 {existing:,} 行，将执行 INSERT OR REPLACE（覆盖同主键记录）")

    results = {}

    # S3: 先 lc5 (5分钟)
    ins, oz, fc = import_market_files(conn, "sh", "5m", "fzline", ".lc5")
    results[("5m", "sh")] = (ins, oz, fc)
    ins, oz, fc = import_market_files(conn, "sz", "5m", "fzline", ".lc5")
    results[("5m", "sz")] = (ins, oz, fc)
    ins, oz, fc = import_market_files(conn, "bj", "5m", "fzline", ".lc5")
    results[("5m", "bj")] = (ins, oz, fc)

    # 再 lc1 (1分钟)
    ins, oz, fc = import_market_files(conn, "sh", "1m", "minline", ".lc1")
    results[("1m", "sh")] = (ins, oz, fc)
    ins, oz, fc = import_market_files(conn, "sz", "1m", "minline", ".lc1")
    results[("1m", "sz")] = (ins, oz, fc)
    ins, oz, fc = import_market_files(conn, "bj", "1m", "minline", ".lc1")
    results[("1m", "bj")] = (ins, oz, fc)

    # 汇总写入 sync_state
    now = datetime.now().isoformat(timespec="seconds")
    for (freq, market), (inserted, open_zero, file_count) in results.items():
        total_rows = conn.execute(
            "SELECT COUNT(*) FROM min_bar WHERE freq=?", (freq,)
        ).fetchone()[0]
        max_date = conn.execute(
            "SELECT MAX(trade_date) FROM min_bar WHERE freq=?", (freq,)
        ).fetchone()[0]
        note = (f"full_import files={file_count} open>0_filtered={open_zero} "
                f"max_date={max_date}")
        conn.execute(
            """INSERT OR REPLACE INTO sync_state (freq, last_synced_date, rows, note, updated_at)
               VALUES (?,?,?,?,?)""",
            (freq, max_date, total_rows, note, now),
        )
    conn.commit()

    # 最终汇总
    print("\n" + "=" * 60)
    print("全量灌入汇总：")
    total_rows = 0
    total_filtered = 0
    for (freq, market), (inserted, open_zero, file_count) in results.items():
        print(f"  {freq}/{market}: {file_count} 文件, 插入 {inserted:,} 行, "
              f"过滤 open<=0 {open_zero:,} 行")
        total_rows += inserted
        total_filtered += open_zero
    final_rows = conn.execute("SELECT COUNT(*) FROM min_bar").fetchone()[0]
    print(f"  合计：插入 {total_rows:,} 行（含重复覆盖），去重后 min_bar 总计 {final_rows:,} 行")
    print(f"  过滤 open<=0 共 {total_filtered:,} 行")

    # V5 预检：末日语义
    for freq in ("5m", "1m"):
        max_date = conn.execute(
            "SELECT MAX(trade_date) FROM min_bar WHERE freq=?", (freq,)
        ).fetchone()[0]
        print(f"  {freq} 末日 = {max_date}")

    conn.close()
    print("=" * 60)
    print("S3 全量灌入完成。")


if __name__ == "__main__":
    main()
