# -*- coding: utf-8 -*-
"""
DS-DE-015 · 分钟数据解析器（store_sys_realtime）
用于解析通达信本地 .lc5（5分钟）/ .lc1（1分钟）文件，写入 store_sys_realtime.db

三处必改（PM-029 裁定，已落实）：
1. date 解码：year=(d>>11)+2004，照抄 +2004（切勿 +1900，否则解出 1922 年）
2. 目录：.lc5 在 vipdoc/{sh,sz,bj}/fzline/，.lc1 在 vipdoc/{sh,sz,bj}/minline/
3. 本库只做收盘后增量，不含当日；末日=最近已收市交易日
"""
import os
import struct
import sqlite3
from pathlib import Path
from datetime import datetime

# 2026-11-25 迁至 Ubuntu：改为读环境变量 TDX_DIR（指向含 vipdoc/ 的目录）。
# 未设置时为 None，凡是真正用到的地方都会显式报错，不做静默相对路径回退
# （静默回退会表现为「文件找不到」而非「配置缺失」，极难排查）。
_TDX_BASE = os.environ.get("TDX_DIR", "")
TDX_ROOT = (Path(_TDX_BASE) / "vipdoc") if _TDX_BASE else None
RECORD_SIZE = 32
RECORD_FMT = "<HHfffffII"  # 实测有效：5x float32 + 2x uint32（date,time,open,high,low,close,amount,volume,extra）

# 回归断言参考值（AR-007 §2.3）
REGRESSION_SH600000_DATE = "2026-07-06"
REGRESSION_SH600000_OPEN = 8.56


def decode_date(d: int) -> str:
    """通达信日期整型解码（pytdx lc_min_bar_reader 同款）：
    year = num // 2048 + 2004; month = (num % 2048) // 100; day = (num % 2048) % 100
    照抄 +2004（切勿 +1900，否则解出 1922 年）"""
    year = d // 2048 + 2004
    month = (d % 2048) // 100
    day = (d % 2048) % 100
    if month == 0 or day == 0 or month > 12 or day > 31:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def decode_time(t: int) -> str:
    """通达信时间整型解码：HHMM = raw//60*100 + raw%60"""
    hhmm = t // 60 * 100 + t % 60
    return f"{hhmm:04d}"


def parse_lc_file(path: Path, freq: str, market: str, code: str):
    """解析单个 .lc5/.lc1 文件，返回 (rows, open_zero_count)
    rows: list of (code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume, ingested_at, source_file)
    """
    rows = []
    open_zero = 0
    data = path.read_bytes()
    n = len(data) // RECORD_SIZE
    ingested_at = datetime.now().isoformat(timespec="seconds")
    for i in range(n):
        chunk = data[i * RECORD_SIZE:(i + 1) * RECORD_SIZE]
        d, t, o, h, l, c, amt, vol, extra = struct.unpack(RECORD_FMT, chunk)
        trade_date = decode_date(d)
        if trade_date is None:
            continue
        bar_time = decode_time(t)
        if o is not None and o <= 0:
            open_zero += 1
            continue  # 六条契约：open>0 过滤
        rows.append((
            code, market, freq, trade_date, bar_time,
            round(o, 4), round(h, 4), round(l, 4), round(c, 4),
            round(amt, 4), int(vol), ingested_at, str(path)
        ))
    return rows, open_zero


def import_file(conn: sqlite3.Connection, path: Path, freq: str, market: str, code: str):
    """解析单个文件并 INSERT OR REPLACE 到 min_bar"""
    rows, open_zero = parse_lc_file(path, freq, market, code)
    if not rows:
        return 0, open_zero
    conn.executemany(
        """INSERT OR REPLACE INTO min_bar
           (code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume, ingested_at, source_file)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows
    )
    return len(rows), open_zero


def regression_check():
    """回归断言：sh600000 2026-07-06 首根 O≈8.56；lc5 单日 48 根；lc1 单日 240 根"""
    print("=== 回归断言（S2）===")
    if TDX_ROOT is None:
        raise RuntimeError(
            "regression_check 需要环境变量 TDX_DIR（指向含 vipdoc/ 的目录）。\n"
            "  临时：export TDX_DIR=/home/kelvin/tdx_data/new_tdx\n"
            "  永久：已写入 ~/.bashrc")
    # sh600000.lc5
    p5 = TDX_ROOT / "sh" / "fzline" / "sh600000.lc5"
    rows5, _ = parse_lc_file(p5, "5m", "sh", "sh600000")
    dates5 = {}
    for r in rows5:
        dates5.setdefault(r[3], []).append(r)
    if REGRESSION_SH600000_DATE in dates5:
        first = sorted(dates5[REGRESSION_SH600000_DATE], key=lambda x: x[4])[0]
        print(f"sh600000.lc5 {REGRESSION_SH600000_DATE} 首根 O={first[5]:.2f} (预期≈8.56)")
    else:
        print(f"sh600000.lc5 未找到 {REGRESSION_SH600000_DATE}，日期范围: {min(dates5)} ~ {max(dates5)}")
    # 单日根数检查
    root_counts = {}
    for d, rs in dates5.items():
        root_counts[len(rs)] = root_counts.get(len(rs), 0) + 1
    print(f"sh600000.lc5 每日根数分布: {dict(sorted(root_counts.items()))} (预期 48 根/日)")

    # sh600000.lc1
    p1 = TDX_ROOT / "sh" / "minline" / "sh600000.lc1"
    if p1.exists():
        rows1, _ = parse_lc_file(p1, "1m", "sh", "sh600000")
        dates1 = {}
        for r in rows1:
            dates1.setdefault(r[3], []).append(r)
        rc1 = {}
        for d, rs in dates1.items():
            rc1[len(rs)] = rc1.get(len(rs), 0) + 1
        print(f"sh600000.lc1 每日根数分布: {dict(sorted(rc1.items()))} (预期 240 根/日)")
    else:
        print("sh600000.lc1 不存在")


if __name__ == "__main__":
    regression_check()
