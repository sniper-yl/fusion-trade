# -*- coding: utf-8 -*-
"""
DS-DE-021 阶段一 · 历史分钟线（DA-STR-06）准入取证脚本（只读、可复跑）

边界（严格执行）：
  - 只读 D:/new_tdx/vipdoc/{sh,sz,bj}/minline/*.lc1；不纳入 ds 扩展市场。
  - 只读生产库 data/fusiontrader.db（mode=ro + query_only=1）。
  - 只读已有系统线库 data/store_sys_realtime.db（mode=ro + query_only=1）。
  - 唯一写入物 = data/de021_admission/ 下的证据 JSON 与体积探测库 sizing_probe.db。
  - 不写任何正式库、不改数据源文件、不改台账正文。

用法：
  python scripts/verify_de021_minline.py
  python scripts/verify_de021_minline.py --skip-slow   # 跳过 43G 库的重查询

输出（data/de021_admission/）：
  scan_all_files.json        全量 9,599 文件的文件级扫描清单与汇总
  coverage_statement.json    真实覆盖声明（全量首尾日期 + 交易日集合）
  sample_detail.json         分层抽样逐条记录校验明细
  daily_crosscheck.json      分钟线合成日线 vs 生产库 stock_daily
  existing_db_crosscheck.json 物理文件 vs store_sys_realtime.db（证明已入库）
  sizing_perf.json           体积外推 + 查询性能实测
  admission_evidence.json    汇总入口
"""
import argparse
import json
import math
import os
import sqlite3
import struct
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "de021_admission"
TDX = Path(r"D:\new_tdx\vipdoc")
PROD_DB = ROOT / "data" / "fusiontrader.db"
SYS_DB = ROOT / "data" / "store_sys_realtime.db"

RECORD_FMT = "<HHfffffII"
RECORD_SIZE = 32
MARKETS = ("sh", "sz", "bj")
FREQ = "1m"
EXPECTED_RECORDS = 19200          # 派单 §2.2 的 PM 样本值：240 根/日 × 80 日
EXPECTED_BARS_PER_DAY = 240

# 强制对拍票（覆盖主板/科创板/深主板/创业板）
FORCED = ["sh600000", "sh600519", "sh688012", "sz000001", "sz300750"]

CREATE_MIN_BAR = """
CREATE TABLE IF NOT EXISTS min_bar (
    code TEXT NOT NULL, market TEXT NOT NULL, freq TEXT NOT NULL,
    trade_date TEXT NOT NULL, bar_time TEXT NOT NULL,
    open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
    amount REAL NOT NULL, volume INTEGER NOT NULL,
    ingested_at TEXT NOT NULL, source_file TEXT NOT NULL,
    PRIMARY KEY (code, freq, trade_date, bar_time)
);
CREATE INDEX IF NOT EXISTS idx_min_bar_trade_date ON min_bar(trade_date);
"""


def jdump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {p.name}: {p.stat().st_size:,} B")
    return p


def decode_date(d):
    year = d // 2048 + 2004
    month = (d % 2048) // 100
    day = (d % 2048) % 100
    if month == 0 or day == 0 or month > 12 or day > 31:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def decode_time(t):
    return f"{t // 60 * 100 + t % 60:04d}"


def connect_ro(p, query_only=True):
    uri = f"file:{p.as_posix()}?mode=ro" + ("&query_only=1" if query_only else "")
    return sqlite3.connect(uri, uri=True, timeout=60)


# ---------------------------------------------------------------- 阶段 A：全量文件级扫描
def scan_all():
    print("[A] 全量文件级扫描 ...")
    files = []
    for m in MARKETS:
        d = TDX / m / "minline"
        for p in sorted(d.glob("*.lc1")):
            st = p.stat()
            n = st.st_size // RECORD_SIZE
            rem = st.st_size % RECORD_SIZE
            rec = {
                "market": m, "code": p.stem, "file": p.as_posix(),
                "size_bytes": st.st_size, "records": n, "remainder_bytes": rem,
                "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                "head_date": None, "head_time": None,
                "tail_date": None, "tail_time": None,
                "error": None,
            }
            if n < 1 or rem != 0:
                rec["error"] = "empty_or_unaligned"
            else:
                try:
                    with p.open("rb") as fh:
                        head = fh.read(RECORD_SIZE)
                        fh.seek((n - 1) * RECORD_SIZE)
                        tail = fh.read(RECORD_SIZE)
                    a = struct.unpack(RECORD_FMT, head)
                    b = struct.unpack(RECORD_FMT, tail)
                    rec["head_date"] = decode_date(a[0])
                    rec["head_time"] = decode_time(a[1])
                    rec["tail_date"] = decode_date(b[0])
                    rec["tail_time"] = decode_time(b[1])
                    if rec["head_date"] is None or rec["tail_date"] is None:
                        rec["error"] = "bad_date_decode"
                except Exception as e:
                    rec["error"] = f"read_error:{type(e).__name__}:{e}"
            files.append(rec)

    by_market = Counter(f["market"] for f in files)
    rec_cnt = Counter(f["records"] for f in files)
    head_cnt = Counter(f["head_date"] for f in files)
    tail_cnt = Counter(f["tail_date"] for f in files)
    errors = [f for f in files if f["error"]]
    total_records = sum(f["records"] for f in files)
    total_bytes = sum(f["size_bytes"] for f in files)
    not_19200 = [f for f in files if f["records"] != EXPECTED_RECORDS]
    valid_dates = [f for f in files if f["head_date"] and f["tail_date"]]

    summary = {
        "scan_time": datetime.now().isoformat(timespec="seconds"),
        "source_root": TDX.as_posix(),
        "scope": "D:/new_tdx/vipdoc/{sh,sz,bj}/minline/*.lc1（不含 ds 扩展市场）",
        "file_count": len(files),
        "by_market": dict(by_market),
        "total_records_from_size": total_records,
        "total_bytes": total_bytes,
        "theory_records_9599x19200": len(files) * EXPECTED_RECORDS,
        "delta_vs_theory": len(files) * EXPECTED_RECORDS - total_records,
        "records_distribution_top20": dict(rec_cnt.most_common(20)),
        "records_exact_19200": rec_cnt.get(EXPECTED_RECORDS, 0),
        "records_not_19200": len(not_19200),
        "remainder_nonzero_files": len([f for f in files if f["remainder_bytes"] != 0]),
        "error_files": len(errors),
        "error_detail": errors[:50],
        "not_19200_by_market": dict(Counter(f["market"] for f in not_19200)),
        "not_19200_top_codes": [
            {"market": f["market"], "code": f["code"], "records": f["records"],
             "head_date": f["head_date"], "tail_date": f["tail_date"]}
            for f in sorted(not_19200, key=lambda x: x["records"])[:30]
        ],
        "head_date_distribution_top10": dict(head_cnt.most_common(10)),
        "tail_date_distribution_top10": dict(tail_cnt.most_common(10)),
        "global_min_date": min((f["head_date"] for f in valid_dates), default=None),
        "global_max_date": max((f["tail_date"] for f in valid_dates), default=None),
        "mtime_min": min((f["mtime"] for f in files), default=None),
        "mtime_max": max((f["mtime"] for f in files), default=None),
        "ds_market_excluded": True,
    }
    return files, summary


# ---------------------------------------------------------------- 阶段 B：分层抽样
def board_of(code):
    c = code[2:]
    if code.startswith("sh"):
        if c.startswith("688"): return "sh_star_688"
        if c.startswith(("600", "601", "603", "605")): return "sh_main"
        if c.startswith("000"): return "sh_index"
        return "sh_other"
    if code.startswith("sz"):
        if c.startswith(("300", "301")): return "sz_gem"
        if c.startswith(("000", "001", "002", "003")): return "sz_main"
        if c.startswith("399"): return "sz_index"
        return "sz_other"
    if code.startswith("bj"):
        return "bj_all"
    return "unknown"


def choose_sample(files):
    groups = defaultdict(list)
    for f in files:
        groups[board_of(f["code"])].append(f)
    picked, by_board = {}, {}
    for b, fs in sorted(groups.items()):
        fs.sort(key=lambda x: x["code"])
        k = 3 if b not in ("bj_all",) else 5
        idx = sorted({round(i * (len(fs) - 1) / max(k - 1, 1)) for i in range(k)}) if len(fs) >= k else list(range(len(fs)))
        sel = [fs[i] for i in idx]
        by_board[b] = {"population": len(fs), "picked": [x["code"] for x in sel]}
        for f in sel:
            picked[f["code"]] = f
    for code in FORCED:
        hit = next((f for f in files if f["code"] == code), None)
        if hit:
            picked[code] = hit
    return list(picked.values()), by_board


def deep_check(samples):
    print(f"[B] 分层抽样逐条校验（{len(samples)} 票）...")
    details, all_rows = [], {}
    for f in samples:
        p = Path(f["file"])
        st = {
            "market": f["market"], "code": f["code"], "board": board_of(f["code"]),
            "file": f["file"], "size_bytes": f["size_bytes"], "records_from_size": f["records"],
            "mtime": f["mtime"], "parsed": 0, "open_nonpositive": 0,
            "nan_or_inf": 0, "high_lt_max_oc": 0, "low_gt_min_oc": 0,
            "high_lt_low": 0, "time_out_of_session": 0, "bad_date": 0,
            "bar_time_out_of_order": 0, "extra_nonzero": 0,
            "time_out_examples": [], "weekend_dates": 0,
        }
        rows, by_day, day_times = [], defaultdict(list), defaultdict(list)
        ingested_at = datetime.now().isoformat(timespec="seconds")
        try:
            data = p.read_bytes()
        except Exception as e:
            st["error"] = f"read_error:{e}"
            details.append(st)
            continue
        n = len(data) // RECORD_SIZE
        for i in range(n):
            d, t, o, h, l, c, amt, vol, extra = struct.unpack(
                RECORD_FMT, data[i * RECORD_SIZE:(i + 1) * RECORD_SIZE])
            trade_date = decode_date(d)
            bar_time = decode_time(t)
            st["parsed"] += 1
            if trade_date is None:
                st["bad_date"] += 1
                continue
            if extra != 0:
                st["extra_nonzero"] += 1
            if o <= 0 or not math.isfinite(o):
                st["open_nonpositive"] += 1
            vals = (o, h, l, c, amt)
            if any((not math.isfinite(x)) for x in vals):
                st["nan_or_inf"] += 1
            eps = 1e-4
            if h + eps < max(o, c): st["high_lt_max_oc"] += 1
            if l - eps > min(o, c): st["low_gt_min_oc"] += 1
            if h + eps < l: st["high_lt_low"] += 1
            hhmm = int(bar_time)
            if not ((930 <= hhmm <= 1130) or (1300 <= hhmm <= 1500)):
                st["time_out_of_session"] += 1
                if len(st["time_out_examples"]) < 5:
                    st["time_out_examples"].append(f"{trade_date} {bar_time}")
            try:
                if datetime.strptime(trade_date, "%Y-%m-%d").weekday() >= 5:
                    st["weekend_dates"] += 1
            except ValueError:
                pass
            by_day[trade_date].append((bar_time, o, h, l, c, amt, int(vol)))
            day_times[trade_date].append(hhmm)
            rows.append((f["code"], f["market"], FREQ, trade_date, bar_time,
                         round(o, 4), round(h, 4), round(l, 4), round(c, 4),
                         round(amt, 4), int(vol), ingested_at, f["file"]))
        for dt, ts in day_times.items():
            if ts != sorted(ts):
                st["bar_time_out_of_order"] += 1
        st["distinct_dates"] = len(by_day)
        st["first_date"] = min(by_day) if by_day else None
        st["last_date"] = max(by_day) if by_day else None
        st["bars_per_day_distribution"] = dict(sorted(Counter(len(v) for v in by_day.values()).items()))
        st["days_not_240"] = [d for d, v in by_day.items() if len(v) != EXPECTED_BARS_PER_DAY][:10]
        st["first_bar_time"] = min((v[0][0] for v in by_day.values()), default=None)
        st["last_bar_time"] = max((v[-1][0] for v in by_day.values()), default=None)
        st["trading_dates"] = sorted(by_day.keys())
        details.append(st)
        all_rows[f["code"]] = {"rows": rows, "by_day": by_day}

    agg = {
        "sample_count": len(details),
        "boards": dict(Counter(d["board"] for d in details)),
        "markets": dict(Counter(d["market"] for d in details)),
        "total_parsed_records": sum(d["parsed"] for d in details),
        "sum_open_nonpositive": sum(d["open_nonpositive"] for d in details),
        "sum_high_lt_max_oc": sum(d["high_lt_max_oc"] for d in details),
        "sum_low_gt_min_oc": sum(d["low_gt_min_oc"] for d in details),
        "sum_high_lt_low": sum(d["high_lt_low"] for d in details),
        "sum_time_out_of_session": sum(d["time_out_of_session"] for d in details),
        "sum_nan_or_inf": sum(d["nan_or_inf"] for d in details),
        "sum_bad_date": sum(d["bad_date"] for d in details),
        "sum_extra_nonzero": sum(d["extra_nonzero"] for d in details),
        "sum_weekend_dates": sum(d["weekend_dates"] for d in details),
        "sum_bar_time_out_of_order": sum(d["bar_time_out_of_order"] for d in details),
        "truncated_or_damaged": [
            {"code": d["code"], "parsed": d["parsed"], "records_from_size": d["records_from_size"]}
            for d in details if d["parsed"] != d["records_from_size"] or "error" in d
        ],
        "date_range_union": {
            "min": min((d["first_date"] for d in details if d["first_date"]), default=None),
            "max": max((d["last_date"] for d in details if d["last_date"]), default=None),
        },
    }
    return details, agg, all_rows


# ---------------------------------------------------------------- 阶段 C：与已有系统线库对拍
def crosscheck_existing(all_rows, codes):
    print("[C] 物理文件 vs store_sys_realtime.db 对拍 ...")
    result = {"db": SYS_DB.as_posix(), "db_size_bytes": SYS_DB.stat().st_size,
              "mode": "ro + query_only=1", "per_code": []}
    conn = connect_ro(SYS_DB)
    for code in codes:
        if code not in all_rows:
            continue
        src = {(r[3], r[4]): r for r in all_rows[code]["rows"]}
        q = """SELECT trade_date,bar_time,open,high,low,close,amount,volume
               FROM min_bar WHERE code=? AND freq='1m'"""
        db = {(r[0], r[1]): r for r in conn.execute(q, (code,))}
        only_src = sorted(set(src) - set(db))[:5]
        only_db = sorted(set(db) - set(src))[:5]
        diffs = {k: 0.0 for k in ("open", "high", "low", "close", "amount", "volume")}
        for k in set(src) & set(db):
            s, d = src[k], db[k]
            for i, f in enumerate(("open", "high", "low", "close", "amount", "volume"), start=5):
                diffs[f] = max(diffs[f], abs(float(s[i]) - float(d[2 + i - 5])))
        result["per_code"].append({
            "code": code, "parsed_rows": len(src), "db_rows": len(db),
            "common": len(set(src) & set(db)),
            "only_in_file": len(set(src) - set(db)), "only_in_db": len(set(db) - set(src)),
            "only_in_file_examples": only_src, "only_in_db_examples": only_db,
            "max_abs_diff": diffs,
        })
    conn.close()
    result["verdict"] = "identical" if all(
        x["only_in_file"] == 0 and x["only_in_db"] == 0 and all(v == 0 for v in x["max_abs_diff"].values())
        for x in result["per_code"]) else "diff_found"
    return result


# ---------------------------------------------------------------- 阶段 D：合成日线对拍
def crosscheck_daily(all_rows, codes):
    print("[D] 分钟线合成日线 vs 生产库 stock_daily 对拍 ...")
    conn = connect_ro(PROD_DB)
    out = {"db": PROD_DB.as_posix(), "mode": "ro + query_only=1",
           "code_mapping": "minline file stem sh600000 -> stock_daily code sh.600000",
           "per_code": []}
    for code in codes:
        if code not in all_rows:
            continue
        dbcode = f"{code[:2]}.{code[2:]}"
        q = """SELECT trade_date,open,high,low,close,volume,amount FROM stock_daily
               WHERE code=? AND trade_date BETWEEN ? AND ?"""
        first = min(all_rows[code]["by_day"])
        last = max(all_rows[code]["by_day"])
        daily = {r[0]: r for r in conn.execute(q, (dbcode, first, last))}
        synth = {}
        for dt, bars in all_rows[code]["by_day"].items():
            bars_sorted = sorted(bars, key=lambda x: x[0])
            synth[dt] = {
                "open": bars_sorted[0][1], "close": bars_sorted[-1][4],
                "high": max(b[2] for b in bars_sorted), "low": min(b[3] for b in bars_sorted),
                "volume": sum(b[6] for b in bars_sorted), "amount": sum(b[5] for b in bars_sorted),
            }
        common = sorted(set(synth) & set(daily))
        diffs = {k: 0.0 for k in ("open", "high", "low", "close", "volume", "amount")}
        rel = {k: 0.0 for k in ("volume", "amount")}
        mismatch_days = []
        for dt in common:
            s, d = synth[dt], daily[dt]
            for i, k in enumerate(("open", "high", "low", "close", "volume", "amount"), start=1):
                dv = abs(float(s[k]) - float(d[i] or 0))
                diffs[k] = max(diffs[k], dv)
                if k in rel and float(s[k]) > 0:
                    rel[k] = max(rel[k], dv / float(s[k]))
            if abs(float(s["close"]) - float(d[4] or 0)) > 0.011:
                mismatch_days.append(dt)
        out["per_code"].append({
            "code": code, "db_code": dbcode,
            "minute_dates": len(synth), "daily_rows": len(daily), "common_dates": len(common),
            "only_in_minute": len(set(synth) - set(daily)), "only_in_daily": len(set(daily) - set(synth)),
            "max_abs_diff": diffs, "max_rel_diff_volume_amount": rel,
            "close_mismatch_days_gt_0.011": len(mismatch_days),
            "close_mismatch_examples": mismatch_days[:5],
        })
    conn.close()
    return out


# ---------------------------------------------------------------- 阶段 E：体积外推 + 查询性能
def sizing_and_perf(all_rows, total_records, skip_slow=False):
    print("[E] 体积探测与查询性能 ...")
    probe = OUT / "sizing_probe.db"
    if probe.exists():
        probe.unlink()
    conn = sqlite3.connect(str(probe))
    conn.executescript(CREATE_MIN_BAR)
    conn.commit()
    t0 = time.perf_counter()
    inserted = 0
    for code, obj in all_rows.items():
        conn.executemany(
            """INSERT OR REPLACE INTO min_bar
               (code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,ingested_at,source_file)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", obj["rows"])
        inserted += len(obj["rows"])
    conn.commit()
    t_ins = time.perf_counter() - t0
    size = probe.stat().st_size
    bpr = size / inserted if inserted else 0

    def timed(c, sql, args=()):
        t = time.perf_counter()
        rows = list(c.execute(sql, args))
        return round(time.perf_counter() - t, 4), len(rows), rows[:1]

    probe_q = {}
    for label, sql, args in [
        ("single_code_single_day",
         "SELECT COUNT(*) FROM min_bar WHERE code=? AND freq='1m' AND trade_date=?",
         (FORCED[0], "2026-11-06")),
        ("single_code_full_range",
         "SELECT open,high,low,close,amount,volume FROM min_bar WHERE code=? AND freq='1m' AND trade_date BETWEEN ? AND ?",
         (FORCED[0], "2026-10-01", "2026-11-09")),
        ("single_day_all_codes",
         "SELECT COUNT(*) FROM min_bar WHERE freq='1m' AND trade_date=?",
         ("2026-11-06",)),
    ]:
        s, n, sample = timed(conn, sql, args)
        probe_q[label] = {"seconds": s, "rows": n}
    conn.close()

    sys_q, sys_meta = {}, {}
    c2 = connect_ro(SYS_DB)
    sys_meta["db_size_bytes"] = SYS_DB.stat().st_size
    sys_meta["page_size"], sys_meta["page_count"] = c2.execute(
        "PRAGMA page_size").fetchone()[0], c2.execute("PRAGMA page_count").fetchone()[0]
    try:
        sys_meta["sync_state"] = [list(r) for r in c2.execute("SELECT * FROM sync_state")]
    except Exception as e:
        sys_meta["sync_state_error"] = str(e)
    for label, sql, args in [
        ("single_code_single_day",
         "SELECT COUNT(*) FROM min_bar WHERE code=? AND freq='1m' AND trade_date=?",
         (FORCED[0], "2026-11-06")),
        ("single_code_full_range",
         "SELECT open,high,low,close,amount,volume FROM min_bar WHERE code=? AND freq='1m' AND trade_date BETWEEN ? AND ?",
         (FORCED[0], "2026-10-01", "2026-11-09")),
    ]:
        s, n, _ = timed(c2, sql, args)
        sys_q[label] = {"seconds": s, "rows": n}
    if not skip_slow:
        s, n, _ = timed(c2, "SELECT COUNT(*) FROM min_bar WHERE freq='1m' AND trade_date=?", ("2026-11-06",))
        sys_q["single_day_all_codes"] = {"seconds": s, "rows": n}
    c2.close()

    est_total = bpr * total_records
    return {
        "probe_db": probe.as_posix(),
        "probe_rows": inserted,
        "probe_size_bytes": size,
        "bytes_per_row_measured": round(bpr, 2),
        "insert_seconds": round(t_ins, 3),
        "extrapolation": {
            "method": "抽样探测库实测 bytes/row × 全量 records（线性外推，非全量实测）",
            "full_records": total_records,
            "estimated_bytes": int(est_total),
            "estimated_GiB": round(est_total / 1024 ** 3, 2),
            "caveat": "索引与页填充随数据分布变化；此为量级估算，拍板前不得当作精确体积",
        },
        "existing_sys_db": sys_meta,
        "probe_queries": probe_q,
        "existing_sys_db_queries": sys_q,
        "note": "现有 43GiB 库含 5m+1m 两频率；方案 B 只复制 1m 时按上述外推计",
    }


# ---------------------------------------------------------------- 覆盖声明
def coverage(files, details, daily_crosscheck):
    idxlike = next((d for d in details if d["code"] == "sh000001"), None)
    trading_dates = idxlike["trading_dates"] if idxlike else []
    conn = connect_ro(PROD_DB)
    prod = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date BETWEEN ? AND ? ORDER BY trade_date",
        ("2026-07-13", "2026-11-09"))]
    conn.close()
    lo = min((f["head_date"] for f in files if f["head_date"]), default=None)
    hi = max((f["tail_date"] for f in files if f["tail_date"]), default=None)
    return {
        "statement": "本地 tdx minline 1分钟线只覆盖约 4 个月，不满足 DA-STR-06 的 >=2 年口径",
        "coverage_start": lo, "coverage_end": hi,
        "trading_days_from_index_sh000001": len(trading_dates),
        "trading_dates_first_last": [trading_dates[0], trading_dates[-1]] if trading_dates else [],
        "stock_daily_distinct_dates_in_window": len(prod),
        "stock_daily_window": ["2026-07-13", "2026-11-09"],
        "stock_daily_max_date_note": "生产库 stock_daily 实际 MAX(trade_date)=2026-11-06，11-09 分钟线无日线可比",
        "required": ">=2 年 / 约 480 交易日（现行 23 期框架）",
        "shortfall_trading_days": max(0, 480 - len(trading_dates)),
        "shortfall_calendar_years_approx": round(max(0, 24 - 4) / 12, 2),
        "meets_2y": False,
        "must_not_write": ["已达标", "已就绪", "2 年已补齐", "DA-STR-06 已消除"],
        "source_marks": {
            "vendor": "tdx_local", "source": "post_close",
            "as_of": "文件 mtime（客户端下载/补齐时点，非各 bar 的当时可见时点）",
            "level_tag": "advice / 事实留存（不得写成验证库可用）",
            "admission": "system_only / 策略线暂停期准入栏冻结",
        },
        "bj_note": "bj 360 文件可入库作事实留存，但按 P1-3 不得进入策略选股 universe",
        "ds_market_excluded": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-slow", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    started = datetime.now().isoformat(timespec="seconds")
    print(f"DS-DE-021 阶段一取证 start={started}  out={OUT}")

    files, scan = scan_all()
    jdump("scan_all_files.json", {"summary": scan, "files": files})

    samples, by_board = choose_sample(files)
    print(f"  抽样 {len(samples)} 票，分层：{json.dumps(by_board, ensure_ascii=False)}")
    details, agg, all_rows = deep_check(samples)
    jdump("sample_detail.json", {"stratification": by_board, "aggregate": agg, "per_file": details})

    codes = [c for c in FORCED if c in all_rows]
    existing = crosscheck_existing(all_rows, codes)
    jdump("existing_db_crosscheck.json", existing)

    daily = crosscheck_daily(all_rows, codes)
    jdump("daily_crosscheck.json", daily)

    cov = coverage(files, details, daily)
    jdump("coverage_statement.json", cov)

    perf = sizing_and_perf(all_rows, scan["total_records_from_size"], args.skip_slow)
    jdump("sizing_perf.json", perf)

    ev = {
        "task": "DS-DE-021",
        "phase": "阶段一 · 准入判定与表方案报批（未写库）",
        "started": started, "finished": datetime.now().isoformat(timespec="seconds"),
        "script": "scripts/verify_de021_minline.py",
        "read_only": True,
        "formal_db_written": False,
        "evidence_files": ["scan_all_files.json", "sample_detail.json", "existing_db_crosscheck.json",
                           "daily_crosscheck.json", "coverage_statement.json", "sizing_perf.json"],
        "scan_summary": scan,
        "sample_aggregate": agg,
        "existing_db_crosscheck_verdict": existing["verdict"],
        "coverage": cov,
        "sizing": perf["extrapolation"],
    }
    jdump("admission_evidence.json", ev)
    print("[DONE] 阶段一取证完成，正式库零写入。")


if __name__ == "__main__":
    main()
