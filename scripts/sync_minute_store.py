# -*- coding: utf-8 -*-
"""
DS-DE-058 · 实时库当日分时/快照增量同步（store_sys_realtime.db）

口径依据：DS-AR-030 系统线实时库定位口径定稿（§二/§三/§六）
  - 实时库只灌当日实时分时/快照，不灌历史（R6 实时不回填历史）
  - 实时源：东财 push2（A3 当日分时 + B1 快照 + f86 时间戳）
  - 归档：收盘后当日数据归 store_str_minute_history.db（source=post_close, level_tag=validation）
  - 标记：source=realtime, level_tag=advice, quote_ts 必填, ingested_at 必填

用法:
    python scripts/sync_minute_store.py            # 增量同步（盘中/收盘后均可）
    python scripts/sync_minute_store.py --dry-run   # 只统计不写库
    python scripts/sync_minute_store.py --archive    # 收盘后归档当日数据到历史库

处理逻辑（DS-AR-030 定稿 §4.2）：
  1. 检查 sync_state 基准（首次运行须先建基准，定稿 §六.5）
  2. 取当日日期（trade_date = 今天）
  3. 从实时源获取当日分时/快照：
     - A3: ak.stock_intraday_em(symbol) — 当日 1m 分时（东财）
     - B1: 东财直连 qt/stock/get — 单票快照（f43 最新价, f86 时间戳）
  4. INSERT OR REPLACE 入 min_bar（PK 幂等，不重复插）
  5. 更新 sync_state（last_synced_date=今天, rows=COUNT）
  6. 失败登记 note 不中断（R7 追加写，幂等可重跑）

边界：
  - 本脚本只灌当日增量，不灌历史（R6）
  - 历史长周期归 store_str_minute_history.db，不在本脚本
  - 收盘后归档动作（--archive）把当日数据送历史库，本脚本只做实时侧
"""
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from datetime import datetime, date

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

DB_PATH = PROJECT_ROOT / "data" / "store_sys_realtime.db"
HISTORY_DB = PROJECT_ROOT / "data" / "store_str_minute_history.db"

# 实时源配置（DS-AR-030 §4.2 来源=东财分时/快照，非通达信本地缓存）
REALTIME_SOURCE = "eastmoney_push2"  # vendor 标记
SOURCE_TAG = "realtime"              # source 标记
LEVEL_TAG = "advice"                # level_tag 标记

# 交易时段判断
def is_trading_time() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.strftime("%H:%M")
    return "09:30" <= t <= "11:30" or "13:00" <= t <= "15:00"

def today_str() -> str:
    return date.today().isoformat()


def get_sync_state(conn, freq):
    row = conn.execute(
        "SELECT last_synced_date FROM sync_state WHERE freq=?", (freq,)
    ).fetchone()
    return row[0] if row else None


def build_sync_state_baseline(conn, dry_run=False):
    """定稿 §六.5：首次灌数前须建 sync_state 基准（当前 0 行 → 首次建基准）"""
    existing = conn.execute("SELECT COUNT(*) FROM sync_state").fetchone()[0]
    if existing > 0:
        return False, f"sync_state 已有 {existing} 行基准，无需重建"
    if dry_run:
        return True, "DRY-RUN：应建基准 5m/1m 各 1 行（last_synced_date=NULL, rows=0）"
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """INSERT INTO sync_state (freq, last_synced_date, rows, note, updated_at, vendor, source, level_tag)
           VALUES (?, NULL, 0, 'DS-DE-058 首次建基准（DS-AR-030 §六.5）', ?, ?, ?, ?)""",
        ("5m", now, REALTIME_SOURCE, SOURCE_TAG, LEVEL_TAG),
    )
    conn.execute(
        """INSERT INTO sync_state (freq, last_synced_date, rows, note, updated_at, vendor, source, level_tag)
           VALUES (?, NULL, 0, 'DS-DE-058 首次建基准（DS-AR-030 §六.5）', ?, ?, ?, ?)""",
        ("1m", now, REALTIME_SOURCE, SOURCE_TAG, LEVEL_TAG),
    )
    conn.commit()
    return True, "已建 sync_state 基准（5m/1m 各 1 行，last_synced_date=NULL）"


def fetch_today_intraday_1m(codes, market):
    """
    A3：东财当日分时（ak.stock_intraday_em）
    返回 {code: [(bar_time, open, high, low, close, amount, volume, quote_ts), ...]}
    """
    import akshare as ak
    result = {}
    for code in codes:
        try:
            df = ak.stock_intraday_em(symbol=code)
            if df is None or len(df) == 0:
                result[code] = []
                continue
            rows = []
            now_ts = datetime.now().isoformat(timespec="seconds")
            for _, row in df.iterrows():
                # 东财 intraday 返回列：时间/开盘/收盘/最高/最低/成交量/成交额
                # 格式依 akshare 版本可能不同，这里做防御性解析
                try:
                    t_str = str(row.iloc[0])  # 时间列
                    # 可能是 "HH:MM:SS" 或 "HHMMSS" 或 timestamp
                    if len(t_str) >= 8:
                        bar_time = t_str[-5:-3] + t_str[-3:]  # HH:MM
                    else:
                        bar_time = t_str
                    o = float(row.iloc[1])
                    h = float(row.iloc[3])
                    l = float(row.iloc[4])
                    c = float(row.iloc[2])
                    amt = float(row.iloc[6]) if len(row) > 6 else 0
                    vol = int(row.iloc[5]) if len(row) > 5 else 0
                    if o > 0:
                        rows.append((bar_time, round(o, 4), round(h, 4), round(l, 4),
                                     round(c, 4), round(amt, 4), vol, now_ts))
                except (ValueError, IndexError, TypeError):
                    continue
            result[code] = rows
            time.sleep(0.5)  # 克制不硬压
        except Exception as e:
            result[code] = []
            print(f"  [A3] {code} 获取失败: {str(e)[:100]}")
    return result


def fetch_today_snapshot(codes, market):
    """
    B1：东财直连 qt/stock/get 单票快照（f43 最新价, f86 时间戳）
    返回 {code: (price, volume, quote_ts, ...)}
    """
    import requests
    result = {}
    secid_prefix = "1." if market == "sh" else "0."
    for code in codes:
        try:
            url = (f"https://push2.eastmoney.com/api/qt/stock/get?secid={secid_prefix}{code}"
                   f"&fields=f43,f44,f45,f46,f47,f48,f57,f58,f60,f86&invt=2&fltt=1")
            r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            j = r.json().get("data") or {}
            if j.get("f43") is not None:
                result[code] = {
                    "price": j.get("f43"),
                    "volume": j.get("f47"),
                    "quote_ts": j.get("f86"),
                    "name": j.get("f58", ""),
                }
            time.sleep(0.3)
        except Exception as e:
            result[code] = None
            print(f"  [B1] {code} 快照获取失败: {str(e)[:100]}")
    return result


def sync_intraday_realtime(conn, codes, market, dry_run=False):
    """
    当日实时分时增量同步（DS-AR-030 §4.1/§4.2）
    只灌当日（trade_date=today），不灌历史（R6）
    """
    td = today_str()
    ingested_at = datetime.now().isoformat(timespec="seconds")
    now_ts = datetime.now().isoformat(timespec="seconds")

    # 1. 获取当日 1m 分时
    intraday = fetch_today_intraday_1m(codes, market)
    total_rows = 0
    success_codes = 0

    for code in codes:
        rows = intraday.get(code, [])
        if not rows:
            continue
        success_codes += 1
        if not dry_run:
            for bar_time, o, h, l, c, amt, vol, quote_ts in rows:
                conn.execute(
                    """INSERT OR REPLACE INTO min_bar
                       (code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume,
                        ingested_at, source_file, source, level_tag, quote_ts)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (code, market, "1m", td, bar_time, o, h, l, c, amt, vol,
                     ingested_at, REALTIME_SOURCE, SOURCE_TAG, LEVEL_TAG, quote_ts),
                )
            total_rows += len(rows)

    # 2. 更新 sync_state
    if not dry_run:
        count = conn.execute("SELECT COUNT(*) FROM min_bar WHERE freq='1m' AND trade_date=?", (td,)).fetchone()[0]
        now = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            """INSERT OR REPLACE INTO sync_state (freq, last_synced_date, rows, note, updated_at, vendor, source, level_tag)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("1m", td, count, f"DS-DE-058 当日实时增量: {success_codes}/{len(codes)} 票, {count} 行", now, REALTIME_SOURCE, SOURCE_TAG, LEVEL_TAG),
        )
        conn.commit()

    return {
        "status": "ok",
        "trade_date": td,
        "codes_attempted": len(codes),
        "codes_success": success_codes,
        "rows_ingested": total_rows,
        "dry_run": dry_run,
    }


def archive_to_history(conn_realtime, dry_run=False):
    """
    收盘后归档：把实时库当日 min_bar 数据归入历史库（DS-AR-030 §3.2/§六.3）
    历史库 source=post_close, level_tag=validation
    实时库保留盘中/短窗口数据（不删除）
    """
    td = today_str()
    rows = conn_realtime.execute(
        "SELECT code, market, freq, bar_time, open, high, low, close, amount, volume, ingested_at, quote_ts FROM min_bar WHERE trade_date=? AND freq='1m'", (td,)
    ).fetchall()
    if not rows:
        return {"status": "no_data", "archived": 0}

    if dry_run:
        return {"status": "dry_run", "would_archive": len(rows)}

    # 归档到历史库
    conn_hist = sqlite3.connect(str(HISTORY_DB))
    ingested_at = datetime.now().isoformat(timespec="seconds")
    for r in rows:
        code, market, freq, bar_time, o, h, l, c, amt, vol, ia, qt = r
        conn_hist.execute(
            """INSERT OR REPLACE INTO min_bar
               (code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume,
                ingested_at, source_file, source, level_tag, quote_ts)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (code, market, freq, td, bar_time, o, h, l, c, amt, vol,
             ingested_at, "archived_from_realtime", "post_close", "validation", qt),
        )
    conn_hist.commit()
    conn_hist.close()
    return {"status": "ok", "archived": len(rows), "trade_date": td}


def main():
    dry_run = "--dry-run" in sys.argv
    archive = "--archive" in sys.argv

    conn = sqlite3.connect(str(DB_PATH))

    print("=" * 60)
    mode = "ARCHIVE" if archive else ("DRY-RUN" if dry_run else "SYNC")
    print(f"DS-DE-058 · 实时库当日增量同步（{mode}）")
    print(f"  日期: {today_str()}")
    print(f"  交易时段: {'是' if is_trading_time() else '否'}（{'盘中可灌' if is_trading_time() else '收盘后/非交易时段，灌的是最近交易日数据'}）")
    print("=" * 60)

    # 任务 4：检查 sync_state 基准
    baseline_ok, baseline_msg = build_sync_state_baseline(conn, dry_run=dry_run)
    print(f"[sync_state 基准] {baseline_msg}")

    if archive:
        # 归档模式：收盘后把当日数据归历史库
        result = archive_to_history(conn, dry_run=dry_run)
        print(f"[归档] {result}")
        conn.close()
        return

    # 正常同步模式
    # 获取待灌股票代码：从 TDX 本地 .day 文件取 SH/SZ 活跃代码（只读）
    tdx_sh_dir = Path(r"D:\new_tdx\vipdoc\sh\lday")
    tdx_sz_dir = Path(r"D:\new_tdx\vipdoc\sz\lday")

    def extract_codes(dir_path, prefix):
        if not dir_path.exists():
            return []
        # 只取 6 位纯数字代码的 .day 文件（排除 888/880 等指数）
        codes = []
        for f in dir_path.glob("*.day"):
            stem = f.stem  # e.g. "sh600000"
            if stem.startswith(prefix):
                num = stem[len(prefix):]
                if num.isdigit() and len(num) == 6:
                    codes.append(num)
        return codes

    sh_codes = extract_codes(tdx_sh_dir, "sh")[:10]
    sz_codes = extract_codes(tdx_sz_dir, "sz")[:10]
    print(f"[代码源] SH 取 {len(sh_codes)} 只: {sh_codes[:5]}...")
    print(f"[代码源] SZ 取 {len(sz_codes)} 只: {sz_codes[:5]}...")

    # SH 增量
    if sh_codes:
        result_sh = sync_intraday_realtime(conn, sh_codes, "sh", dry_run=dry_run)
        print(f"[SH 结果] {result_sh}")
    else:
        print("[SH] 无代码可取")

    # SZ 增量
    if sz_codes:
        result_sz = sync_intraday_realtime(conn, sz_codes, "sz", dry_run=dry_run)
        print(f"[SZ 结果] {result_sz}")
    else:
        print("[SZ] 无代码可取")

    conn.close()
    print("完成。")


if __name__ == "__main__":
    main()
