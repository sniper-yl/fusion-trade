# -*- coding: utf-8 -*-
"""
DS-DE-023 阶段2 · 5 分钟线 baostock 回填（34 交易日，沪深，未复权）

设计（对齐派单核心口径③与硬约束）：
- 源：baostock.query_history_k_data_plus(frequency='5', adjustflag='3') 未复权，与 tdx .lc5 同口径。
- 范围：2024-11-12 ~ 2025-01-02（34 交易日）；沪深 sh/sz；北交所不纳入（P1-3）。
- 批量 + 断点续跑：进度落 data/tdx_parsed/baostock_5m_progress.json，
  已完成（ok/empty）跳过重试，失败计 error 不静默跳过。
- 每票重试 2 次（防 baostock 间歇不稳）；断线自动重登录；socket 默认超时 30s 防无限挂起。
- 暂存 data/tdx_parsed/baostock_5m_staging.db（16 列，与 new lib 同构），**不直接入新库**（派单：勿直入库）。
- 六条契约：open<=0 过滤（与 tdx 同口径）。

用法（必须用 3.14 python，含 baostock）：
  python scripts/backfill_baostock_5m.py                 # 全量
  python scripts/backfill_baostock_5m.py --limit 5       # 冒烟测试
  python scripts/backfill_baostock_5m.py --rerun-errors  # 仅重跑失败票
"""
import sqlite3
import sys
import json
import time
import socket
import argparse
from pathlib import Path

# 关键：baostock 自建 socket 未设超时，此处设默认超时防无限挂起
socket.setdefaulttimeout(30.0)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

NEW = PROJECT_ROOT / "data" / "store_str_minute_history.db"
PARSED = PROJECT_ROOT / "data" / "tdx_parsed"
PARSED.mkdir(parents=True, exist_ok=True)
STAGE = PARSED / "baostock_5m_staging.db"
PROGRESS = PARSED / "baostock_5m_progress.json"

START = "2024-11-12"
END = "2025-01-02"
VENDOR = "baostock"
SOURCE = "baostock_5m_20241112_20250102"
LEVEL_TAG = "fact_retention"
FIELDS = "date,time,open,high,low,close,volume,amount"
MAX_RETRY = 2
SLEEP_BETWEEN = 0.2  # 防 baostock 频繁查询限流


UNIV = PARSED / "universe_sh_sz.json"
TDX_ROOT = Path(r"D:\new_tdx\vipdoc")


def get_universe():
    # 等价且瞬时：1m 库本就由 tdx 的 .lc1 文件灌入，universe 与文件清单一致。
    # 直接列 D:\new_tdx\vipdoc\{sh,sz}\minline\*.lc1 文件名（避免对 1.79 亿行 DISTINCT 全表扫描）。
    if UNIV.exists():
        return [(r[0], r[1]) for r in json.loads(UNIV.read_text(encoding="utf-8"))]
    rows = []
    for market in ("sh", "sz"):
        d = TDX_ROOT / market / "minline"
        if d.exists():
            for p in d.glob("*.lc1"):
                stem = p.stem  # e.g. sh600000
                if stem[:2] in ("sh", "sz"):
                    rows.append((stem, stem[:2]))
    UNIV.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return rows  # list of (code, market), code like 'sh600000'


def to_bs_code(code: str) -> str:
    return code[:2] + "." + code[2:]


def bar_time_of(time_str: str) -> str:
    # baostock 返回 '20241112093500000'（无分隔 17 位 datetime）或 '09:35:00'
    digits = "".join(ch for ch in time_str if ch.isdigit())
    if len(digits) >= 12:
        return digits[8:12]          # yyyymmddHHMMssmmm -> HHMM
    if ":" in time_str:
        parts = time_str.split(":")
        return (parts[0][-2:] + parts[1][:2])[-4:]
    return digits[:4]


def ensure_stage():
    c = sqlite3.connect(str(STAGE))
    c.executescript("""
        CREATE TABLE IF NOT EXISTS min_bar (
            code TEXT NOT NULL, market TEXT NOT NULL, freq TEXT NOT NULL CHECK (freq IN ('5m','1m')),
            trade_date TEXT NOT NULL, bar_time TEXT NOT NULL,
            open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
            amount REAL NOT NULL, volume INTEGER NOT NULL,
            ingested_at TEXT NOT NULL, source_file TEXT NOT NULL,
            vendor TEXT, source TEXT, level_tag TEXT,
            PRIMARY KEY (code, freq, trade_date, bar_time)
        );
        CREATE INDEX IF NOT EXISTS idx_stage_trade_date ON min_bar(trade_date);
    """)
    c.commit()
    c.close()


def load_progress():
    if PROGRESS.exists():
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    return {}


def save_progress(p):
    PROGRESS.write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")


def safe_login(bs):
    for attempt in range(1, 4):
        try:
            lg = bs.login()
            if lg.error_code == "0":
                return True
            print(f"  [login] 返回 {lg.error_code}/{lg.error_msg}，重试 {attempt}", flush=True)
        except Exception as e:
            print(f"  [login] 异常 {type(e).__name__}: {e}，重试 {attempt}", flush=True)
        time.sleep(2.0)
    return False


def fetch_one(bs, bs_code, start, end):
    """返回 (rows, open_zero)。rows: 13 元组（不含三新列）。遇异常上抛由上层重试。"""
    rs = bs.query_history_k_data_plus(
        bs_code, FIELDS, start_date=start, end_date=end,
        frequency="5", adjustflag="3",
    )
    rows = []
    open_zero = 0
    while rs.error_code == "0" and rs.next():
        d = rs.get_row_data()
        trade_date = d[0]
        bar_time = bar_time_of(d[1])
        try:
            o = float(d[2]); h = float(d[3]); l = float(d[4]); c = float(d[5])
            vol = int(float(d[6])); amt = float(d[7])
        except (ValueError, TypeError):
            continue
        if o <= 0:
            open_zero += 1
            continue
        rows.append((
            None, None, "5m", trade_date, bar_time,
            round(o, 4), round(h, 4), round(l, 4), round(c, 4),
            round(amt, 4), vol,
        ))
    if rs.error_code == "0":
        return rows, open_zero
    raise RuntimeError(f"baostock error_code={rs.error_code}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rerun-errors", action="store_true")
    args = ap.parse_args()

    ensure_stage()
    universe = get_universe()
    if args.limit:
        universe = universe[: args.limit]
    prog = load_progress()

    if args.rerun_errors:
        universe = [u for u in universe if prog.get(u[0], {}).get("status") == "error"]
        if not universe:
            print("无 error 票，无需重跑", flush=True)
            return

    import baostock as bs
    if not safe_login(bs):
        print("BAOSTOCK LOGIN FAILED after retries", flush=True)
        return
    print(f"baostock login OK；宇宙 {len(universe)} 票；范围 {START}~{END}", flush=True)

    total_rows = 0
    done = skipped = empty = errors = 0
    err_list = []

    try:
        for i, (code, market) in enumerate(universe, 1):
            st = prog.get(code, {}).get("status")
            if st in ("ok", "empty") and not args.rerun_errors:
                skipped += 1
                continue
            bs_code = to_bs_code(code)
            rows = None
            last_err = None
            for attempt in range(1, MAX_RETRY + 1):
                try:
                    rows, open_zero = fetch_one(bs, bs_code, START, END)
                    break
                except Exception as e:
                    last_err = e
                    if attempt < MAX_RETRY:
                        # 断线重登录后重试
                        time.sleep(1.5)
                        safe_login(bs)
                        continue
                    prog[code] = {"status": "error", "error": str(e)[:200], "attempts": attempt}
                    errors += 1
                    err_list.append({"code": code, "error": str(e)[:200]})
                    print(f"  [{i}/{len(universe)}] {code} 失败(重试{attempt}次): {e}", flush=True)
                    rows = None
                    break
            if rows is None and prog.get(code, {}).get("status") == "error":
                save_progress(prog)
                continue

            if rows:
                ingested = __import__("datetime").datetime.now().isoformat(timespec="seconds")
                payload = [
                    (code, market, r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10],
                     ingested, f"baostock:{bs_code}", VENDOR, SOURCE, LEVEL_TAG)
                    for r in rows
                ]
                c = sqlite3.connect(str(STAGE))
                c.executemany(
                    """INSERT OR REPLACE INTO min_bar
                       (code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,ingested_at,source_file,vendor,source,level_tag)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    payload,
                )
                c.commit(); c.close()
                total_rows += len(payload)
                prog[code] = {"status": "ok", "rows": len(payload)}
                done += 1
                if i % 50 == 0 or i == len(universe):
                    print(f"  [{i}/{len(universe)}] {code} +{len(payload)} 行；累计 {total_rows:,}", flush=True)
            else:
                prog[code] = {"status": "empty", "rows": 0}
                empty += 1
            save_progress(prog)
            time.sleep(SLEEP_BETWEEN)
    finally:
        save_progress(prog)
        try:
            bs.logout()
        except Exception:
            pass

    summary = {
        "ok": True,
        "universe_total": len(get_universe()),
        "processed_this_run": done,
        "empty_this_run": empty,
        "skipped_already_done": skipped,
        "errors": errors,
        "error_list": err_list,
        "staged_rows_total": total_rows,
        "staging_db": str(STAGE),
        "progress_db": str(PROGRESS),
    }
    (PARSED / "baostock_5m_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
