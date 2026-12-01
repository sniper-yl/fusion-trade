#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094-D · DA-STR-08 东财资金流日更链路 + 历史回补（DS-DE-218，写库单）

数据源：东财个股资金流日kline 端点 push2his.eastmoney.com（= akshare
        stock_individual_fund_flow 底层同一 URL，PM-459/DS-DE-215 已证可达）。
        东财单源，source=eastmoney，vendor=eastmoney；缺值置 NULL 不填充（R1）；
        禁写「双源交叉验证通过」（PM-088）。
标的池：全市场沪深 A 股（stock_meta status=1 + exchange in (sh,sz) + A 股前缀，
        含沪深主板/科创/创业，不含北交所 P1-3）。DS-DE-218 口径：全 A 补齐。
采集：subprocess curl --noproxy '*' 直连（绕 Python requests 间歇断连，SL-DE-094-R 教训）；
      单票一次拉 120 日 kline，提取目标交易日集合中的行（单票多日，一轮采集覆盖多日）。
限流：3s 间隔 + 指数退避 2/4/8s + 断点续跑（checkpoint，失败票不重复拉）。
写库：DS-DE-008 六步（①备份→②副本验证→③主库幂等 upsert→④前后指纹→⑤diff→⑥回写说明），
      主键 (code, trade_date) 幂等；回补单日整日替换（同事务 DELETE+INSERT）。
半截日防护：当日取回行数 < 90%×标的池 → 中止写入，DB 保持原样（R2 反例）。
非交易日：日更模式（默认取最新交易日）遇非交易日 → SKIP 退出（R4 反例）。

用法:
  python scripts/slde094_daily_ingest.py                    # 日更：采最新1个交易日（非交易日 SKIP）
  python scripts/slde094_daily_ingest.py --backfill         # 回补：11-23~11-27 共5日（DS-DE-218 §2.3）
  python scripts/slde094_daily_ingest.py --target-dates 2026-11-23,2026-11-24  # 指定回补日
  python scripts/slde094_daily_ingest.py --dry-run          # 只采集不写库（取证）
  python scripts/slde094_daily_ingest.py --limit 20         # 抽样（测试）
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

# —— 清代理，强制直连（必须在任何网络调用前）——
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
# 取证目录可用环境变量覆盖（DS-DE-244：默认仍为 dsde218；本单执行时指向 data/dsde244）
EVID = Path(os.environ.get("FUNDFLOW_EVID", str(ROOT / "data" / "dsde218")))
RAW_DIR = EVID / "raw"
CHECKPOINT = EVID / "checkpoint.json"
BACKUP_DIR = EVID.parent / ("backup_" + EVID.name)

TABLE = "stock_l4_fund_flow_eastmoney"
SOURCE = "eastmoney"
VENDOR = "eastmoney"

# 沪深 A 股前缀（不含北交所 8xx/4xx、不含退市）
A_PREFIX = ("600", "601", "603", "605", "688", "689",
            "000", "001", "002", "003", "300", "301", "302")
MARKET_MAP = {"sh": "1", "sz": "0"}  # 东财 secid 市场前缀（深市/创业板/科创→0，沪市→1）

# 限流参数（DS-DE-244 R-2 硬化）
BATCH_DELAY = 6.0         # 批间基础间隔（秒），取值 5~8s；每批实际 sleep = BATCH_DELAY × (1 ± JITTER_RATIO)
JITTER_RATIO = 0.40       # 随机抖动 ±40%
BACKOFF_SEQ = [2, 4, 8]   # 指数退避基序列（每项再 × jitter）
MAX_RETRY = 3
REQ_TIMEOUT = 15
BATCH_SIZE = 20           # 批间 sleep（对齐 slde094r）
CIRCUIT_BREAK_AFTER = 40  # 连续失败 N 票（空响应/限流）即熔断，避免封禁期空转加剧限流

# 东财个股资金流日kline 端点
URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
# DS-DE-244：daykline 路径被源端 WAF 返回空响应时，降级到同源同数据族的 kline 端点
# （同 host、同发布方、同一套净额口径；kline 只返回 5 个净额列，pct/close 留 NULL，不造数）
URL_FALLBACK = "https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get"
ENDPOINT_MODE = "daykline"   # 运行期探测后可能切为 "kline"
UT = "b2884a393a59ad64002292a3e90d46a5"
FIELDS1 = "f1,f2,f3,f7"
FIELDS2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"

# 半截日阈值（R2 反例）：当日行数 < 90% × 标的池 → 中止
HALF_DAY_RATIO = 0.90

# 回补目标日（DS-DE-218 §2.3）
BACKFILL_DATES = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]

# 13 个数据字段 → 表列
DATA_COLS = [
    "trade_date", "close", "pct_chg",
    "main_net_inflow", "main_net_inflow_pct",
    "super_large_net_inflow", "super_large_net_inflow_pct",
    "large_net_inflow", "large_net_inflow_pct",
    "medium_net_inflow", "medium_net_inflow_pct",
    "small_net_inflow", "small_net_inflow_pct",
]
NUMERIC_COLS = [c for c in DATA_COLS if c != "trade_date"]

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    close REAL,
    pct_chg REAL,
    main_net_inflow REAL,
    main_net_inflow_pct REAL,
    super_large_net_inflow REAL,
    super_large_net_inflow_pct REAL,
    large_net_inflow REAL,
    large_net_inflow_pct REAL,
    medium_net_inflow REAL,
    medium_net_inflow_pct REAL,
    small_net_inflow REAL,
    small_net_inflow_pct REAL,
    source TEXT NOT NULL DEFAULT '{SOURCE}',
    vendor TEXT NOT NULL DEFAULT '{VENDOR}',
    as_of TEXT,
    ingested_at TEXT,
    PRIMARY KEY (code, trade_date)
)"""
IDX_SQL = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_code ON {TABLE}(code)"


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg: str):
    print("[%s] %s" % (_now(), msg), flush=True)


def _num(v):
    """转数值，缺值/非法置 None（R1：不填充、不插值、不倒推）。"""
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s == "-" or s.lower() == "nan":
        return None
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def _connect_ro(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)


# ---------------- 标的池 / 交易日 ----------------

def load_universe() -> list:
    """全市场沪深 A 股（status=1 + exchange in sh/sz + A 股前缀）。"""
    con = _connect_ro(PROD_DB)
    con.execute("PRAGMA query_only=1")
    rows = con.execute(
        "SELECT code, exchange FROM stock_meta "
        "WHERE status='1' AND exchange IN ('sh','sz')"
    ).fetchall()
    con.close()
    universe = []
    for code, exch in rows:
        num = code.split(".")[-1] if "." in code else code
        if num.startswith(A_PREFIX):
            universe.append((code, exch))
    universe.sort()
    return universe


def get_latest_trade_date() -> str | None:
    """从 stock_daily 获取最新已入库交易日（仅用于日志/参考，不作交易日判定）。"""
    con = _connect_ro(PROD_DB)
    con.execute("PRAGMA query_only=1")
    r = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    con.close()
    return r[0] if r and r[0] else None


# 【续令① P-1 修 F1】交易日判定改读交易日历，不再依赖 stock_daily 当日行是否存在。
#   原实现「stock_daily 有今日行即交易日」在 16:30 必然为假（当日行 20:00 后才入库）→ 每日 SKIP。
CAL_HIST_JSON = ROOT / "data" / "de030" / "trade_calendar_hist.json"


def _calendar_open_days() -> set:
    """库表 trade_calendar(is_open=1) 开市日集合；库表不可用时回退 JSON。"""
    try:
        con = _connect_ro(PROD_DB)
        con.execute("PRAGMA query_only=1")
        rows = con.execute(
            "SELECT trade_date FROM trade_calendar WHERE is_open=1").fetchall()
        con.close()
        if rows:
            return {r[0] for r in rows}
    except sqlite3.Error as e:
        _log(f"trade_calendar 读取失败({e})，回退 JSON 日历")
    try:
        data = json.loads(CAL_HIST_JSON.read_text(encoding="utf-8"))
        days = data.get("trade_dates") or data.get("dates") or []
        return {str(d) for d in days}
    except Exception as e:  # noqa: BLE001
        _log(f"交易日历兜底 JSON 读取失败: {e}")
        return set()


def is_trading_day(date_str: str) -> bool:
    """判断某日期是否交易日：查交易日历（不依赖 stock_daily）。"""
    return date_str in _calendar_open_days()


def last_closed_trading_day(today: str, now_hm: str = "", close_ready: str = "15:00") -> str | None:
    """最近一个已收盘交易日。
    交易日且当前已过收盘就绪时刻 → 当日；否则 → 日历上早于今日的最近开市日。"""
    days = sorted(_calendar_open_days())
    if not days:
        return None
    if today in days and (not now_hm or now_hm >= close_ready):
        return today
    prev = [d for d in days if d < today]
    return prev[-1] if prev else None


def prev_trading_day(date_str: str) -> str | None:
    """日历上早于 date_str 的最近开市日（P-1 回退用）。"""
    days = sorted(d for d in _calendar_open_days() if d < date_str)
    return days[-1] if days else None


# ---------------- 采集 ----------------

def secid_for(code: str) -> str:
    mkt, num = code.split(".", 1)
    return f"{MARKET_MAP.get(mkt, '0')}.{num}"


def curl_fetch(secid: str, url: str = None) -> tuple:
    """subprocess curl 直连拉单票历史资金流（绕 Python requests 间歇断连）。"""
    base = url or URL
    url_full = (f"{base}?lmt=0&klt=101&secid={secid}"
                f"&fields1={FIELDS1}&fields2={FIELDS2}&ut={UT}")
    try:
        r = subprocess.run(
            ["curl", "-s", "--noproxy", "*", "-m", str(REQ_TIMEOUT), url_full],
            capture_output=True, text=True, timeout=REQ_TIMEOUT + 5,
        )
        if r.returncode != 0 or not r.stdout:
            return [], f"curl returncode={r.returncode}, stdout_empty={not r.stdout}"
        data = json.loads(r.stdout)
        d = data.get("data") or {}
        klines = d.get("klines") or []
        name = d.get("name") or ""
        return klines, name
    except json.JSONDecodeError as e:
        return [], f"JSONDecodeError: {e}"
    except Exception as e:
        return [], f"{type(e).__name__}: {e}"


def _jitter(secs: float) -> float:
    """对给定秒数施加 ±JITTER_RATIO 随机抖动，下限 0。"""
    return max(0.0, secs * (1 + random.uniform(-JITTER_RATIO, JITTER_RATIO)))


def probe_endpoint(secid: str) -> str:
    """启动时探测一次端点可用性：daykline 优先，空响应则切同源 kline（DS-DE-244）。"""
    global ENDPOINT_MODE
    k, _ = curl_fetch(secid, URL)
    if k:
        ENDPOINT_MODE = "daykline"
        return ENDPOINT_MODE
    k2, _ = curl_fetch(secid, URL_FALLBACK)
    ENDPOINT_MODE = "kline" if k2 else "daykline"
    return ENDPOINT_MODE


def fetch_with_retry(secid: str, code: str) -> tuple:
    """带指数退避 + 抖动的 curl fetch。返回 (klines, name, error)。"""
    name_or_err = ""
    base = URL_FALLBACK if ENDPOINT_MODE == "kline" else URL
    for attempt in range(MAX_RETRY + 1):
        klines, name_or_err = curl_fetch(secid, base)
        if klines:
            return klines, name_or_err, None
        if attempt < MAX_RETRY:
            wait = _jitter(BACKOFF_SEQ[attempt])
            _log(f"  重试 {attempt+1}/{MAX_RETRY} {code} secid={secid} 等 {wait:.1f}s: {name_or_err[:80]}")
            time.sleep(wait)
    return [], "", f"retry_exhausted: {name_or_err}"


def extract_dates(klines: list, target_dates: set) -> list:
    """从 kline 行中提取目标交易日的记录（单票多日）。

    兼容两种端点：
    - daykline：13+ 列（date + 5 净额 + 5 占比 + close + pct_chg）
    - kline 降级：6 列（date + 5 净额；占比/close/pct_chg 留 NULL，不造数）
    """
    out = []
    for line in klines:
        p = line.split(",")
        if len(p) >= 13 and p[0] in target_dates:
            rec = {"code": None, "source": SOURCE, "vendor": VENDOR,
                   "trade_date": p[0] or None,
                   "main_net_inflow": _num(p[1]),
                   "small_net_inflow": _num(p[2]),
                   "medium_net_inflow": _num(p[3]),
                   "large_net_inflow": _num(p[4]),
                   "super_large_net_inflow": _num(p[5]),
                   "main_net_inflow_pct": _num(p[6]),
                   "small_net_inflow_pct": _num(p[7]),
                   "medium_net_inflow_pct": _num(p[8]),
                   "large_net_inflow_pct": _num(p[9]),
                   "super_large_net_inflow_pct": _num(p[10]),
                   "close": _num(p[11]),
                   "pct_chg": _num(p[12]),
                   "as_of": _now()}
            out.append(rec)
        elif len(p) >= 6 and p[0] in target_dates:
            rec = {"code": None, "source": SOURCE, "vendor": VENDOR,
                   "trade_date": p[0] or None,
                   "main_net_inflow": _num(p[1]),
                   "small_net_inflow": _num(p[2]),
                   "medium_net_inflow": _num(p[3]),
                   "large_net_inflow": _num(p[4]),
                   "super_large_net_inflow": _num(p[5]),
                   "main_net_inflow_pct": None,
                   "small_net_inflow_pct": None,
                   "medium_net_inflow_pct": None,
                   "large_net_inflow_pct": None,
                   "super_large_net_inflow_pct": None,
                   "close": None,
                   "pct_chg": None,
                   "as_of": _now()}
            out.append(rec)
    return out


def collect(target_dates: list, limit: int = 0, resume: bool = False) -> dict:
    """采集全 A 股池在目标交易日的记录。返回统计。"""
    EVID.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tgt = set(target_dates)

    universe = load_universe()
    if limit > 0:
        universe = universe[:limit]
    total = len(universe)
    _log(f"标的池: {total} 票，目标日: {sorted(tgt)}")

    # 端点探测：daykline 被 WAF 空响应时降级同源 kline
    mode = probe_endpoint(secid_for(universe[0][0])) if universe else "daykline"
    _log(f"取数端点: {mode}（daykline=全字段；kline=同源降级，pct/close 留 NULL 不造数）")

    # 断点续跑
    done = {}
    if resume and CHECKPOINT.exists():
        done = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
        _log(f"续跑: 已完成 {len(done)} 票")

    run_ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_fp = open(EVID / f"run_{run_ts}.txt", "a", encoding="utf-8")
    rate_fp = open(EVID / "rate_limit_log.txt", "a", encoding="utf-8")

    ok_n = fail_n = 0
    consecutive_fail = 0
    aborted = None
    rate_limit_hits = 0
    all_records = []
    failed_codes = {}

    t0 = time.time()
    for i, (code, exch) in enumerate(universe, 1):
        if resume and code in done and done[code].get("status") == "ok":
            all_records.extend(done[code].get("records", []))
            ok_n += 1
            continue

        secid = secid_for(code)
        klines, name, err = fetch_with_retry(secid, code)

        if err:
            fail_n += 1
            consecutive_fail += 1
            if "retry_exhausted" in err:
                rate_limit_hits += 1
                rate_fp.write(f"[{_now()}] RATE_LIMIT {code} secid={secid} after {MAX_RETRY} retries\n")
                rate_fp.flush()
            done[code] = {"status": "failed", "records": [], "error": err[:200], "as_of": _now()}
            failed_codes[code] = err[:200]
        else:
            recs = extract_dates(klines, tgt)
            for r in recs:
                r["code"] = code
            all_records.extend(recs)
            ok_n += 1
            consecutive_fail = 0
            done[code] = {"status": "ok", "records": recs, "as_of": _now(),
                          "name": name}

        # 熔断（DS-DE-244 R-2）：连续失败过多说明源端在封禁期，提前停并保留 checkpoint
        if consecutive_fail >= CIRCUIT_BREAK_AFTER:
            _log(f"⛔ 熔断：连续失败 {consecutive_fail} 票（源端疑似 IP 级封禁），中止本轮采集，"
                 f"已采 {ok_n} 票入 checkpoint，待恢复后 --resume 续跑")
            aborted = f"circuit_breaker: {consecutive_fail} consecutive failures"
            break

        if i % 25 == 0 or i == total:
            _log(f"进度 {i}/{total} ok={ok_n} fail={fail_n} rate_limit={rate_limit_hits} rows={len(all_records)}")
            CHECKPOINT.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")

        # 批间限流（DS-DE-244 R-2：BATCH_DELAY 基础值 × (1 ± 40%) 抖动，非每票 3s 固定间隔）
        if i % BATCH_SIZE == 0 and i != total:
            time.sleep(_jitter(BATCH_DELAY))

    CHECKPOINT.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
    log_fp.close()
    rate_fp.close()

    # 按日期统计
    by_date = {}
    for r in all_records:
        by_date.setdefault(r["trade_date"], []).append(r)
    date_stats = {d: {"rows": len(by_date.get(d, [])),
                      "distinct_code": len({r["code"] for r in by_date.get(d, [])})}
                  for d in sorted(tgt)}

    stat = {
        "universe": total, "ok": ok_n, "fail": fail_n,
        "rate_limit_hits": rate_limit_hits,
        "endpoint_mode": ENDPOINT_MODE,
        "aborted": aborted,
        "total_records": len(all_records),
        "by_date": date_stats,
        "failed_codes": failed_codes,
        "elapsed_sec": round(time.time() - t0, 1),
        "as_of": _now(),
    }
    return stat


# ---------------- 写库（DS-DE-008 六步） ----------------

def _range_fingerprint(db_path: Path, table: str, dates: list) -> dict:
    """按日期范围指纹（避免全表扫描 4GB 库）。"""
    con = _connect_ro(db_path)
    con.execute("PRAGMA query_only=1")
    total_in_range = 0
    by_date = {}
    for d in sorted(set(dates)):
        n = con.execute(f"SELECT COUNT(*) FROM {table} WHERE trade_date=?", (d,)).fetchone()[0]
        by_date[d] = n
        total_in_range += n
    con.close()
    return {"dates": by_date, "total_in_range": total_in_range}


def stage_backup() -> Path:
    """① 备份：SQLite backup API 一致性快照（不整库复制进仓库）。"""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bk = BACKUP_DIR / f"fusiontrader_before_{ts}.db"
    src = _connect_ro(PROD_DB)
    dst = sqlite3.connect(str(bk))
    src.backup(dst)
    dst.close()
    src.close()
    size = bk.stat().st_size
    h = hashlib.md5()
    with open(bk, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    (BACKUP_DIR / "BACKUP_PATH.txt").write_text(str(bk), encoding="utf-8")
    (BACKUP_DIR / "BACKUP_MD5.txt").write_text(
        f"{h.hexdigest()}  {bk.name}\nsize={size}\n", encoding="utf-8")
    _log(f"① 备份完成: {bk.name} size={size} md5={h.hexdigest()}")
    return bk


def stage_replica(records: list, dates: list) -> dict:
    """② 副本验证：在备份快照的副本上重放写入（DELETE 目标日 + INSERT），
    校验目标日期范围行数 == 输入行数、distinct code > 0、主力勾稽成立。
    只统计目标日期范围，不扫描全表。未过即 sys.exit(2)，不动主库。"""
    rep = BACKUP_DIR / "replica_verify.db"
    src = Path((BACKUP_DIR / "BACKUP_PATH.txt").read_text(encoding="utf-8").strip())
    shutil.copy2(src, rep)
    _log(f"② 副本验证: {rep.name}")
    con = sqlite3.connect(rep)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = [[r["code"]] + [r.get(c) for c in DATA_COLS] +
               [SOURCE, VENDOR, r.get("as_of"), ing] for r in records]
    try:
        for d in sorted(set(dates)):
            con.execute(f"DELETE FROM {TABLE} WHERE trade_date=?", (d,))
        con.executemany(
            f"INSERT OR REPLACE INTO {TABLE}({','.join(cols)}) VALUES({ph})", payload)
        con.commit()
    except Exception as e:
        con.rollback()
        con.close()
        _log(f"② 副本写入异常: {type(e).__name__}: {e} -> 中止，不动主库")
        sys.exit(2)

    fp = _range_fingerprint(rep, TABLE, dates)
    nonnull_main = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE main_net_inflow IS NOT NULL "
        f"AND trade_date IN ({','.join('?' * len(dates))})",
        tuple(sorted(set(dates)))).fetchone()[0]
    bad_ident = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE main_net_inflow IS NOT NULL "
        f"AND super_large_net_inflow IS NOT NULL AND large_net_inflow IS NOT NULL "
        f"AND ABS(main_net_inflow - (super_large_net_inflow + large_net_inflow)) > 1 "
        f"AND trade_date IN ({','.join('?' * len(dates))})",
        tuple(sorted(set(dates)))).fetchone()[0]
    ncode = con.execute(
        f"SELECT COUNT(DISTINCT code) FROM {TABLE} "
        f"WHERE trade_date IN ({','.join('?' * len(dates))})",
        tuple(sorted(set(dates)))).fetchone()[0]
    con.close()

    checks = {
        "range_rowcount==input": fp["total_in_range"] == len(records),
        "distinct_code>0": ncode > 0,
        "main_nonnull>0": nonnull_main > 0,
        "identity_main==super+large_violations": bad_ident,
    }
    _log(f"② 副本验证: {json.dumps(checks, ensure_ascii=False)}")
    if not (checks["range_rowcount==input"] and checks["distinct_code>0"]
            and checks["main_nonnull>0"]) or bad_ident > 0:
        _log(f"② 副本验证未过 range_rows={fp['total_in_range']} input={len(records)} "
             f"violations={bad_ident} -> 中止，不动主库")
        sys.exit(2)
    _log(f"② 副本验证全过（范围 {fp['total_in_range']} 行 / {ncode} 票 / 主力勾稽成立）")
    return fp


def stage_main(records: list, dates: list) -> dict:
    """③④⑤ 主库写入 + 前后指纹 + diff。
    整日替换（同事务 DELETE + INSERT OR REPLACE，幂等，纠正半截日）；
    仅按 trade_date 范围访问，不做全表扫描；异常即 rollback，不留半截批次（R5）。"""
    dates_sorted = sorted(set(dates))
    ph_d = ",".join("?" * len(dates_sorted))

    fp_before = _range_fingerprint(PROD_DB, TABLE, dates_sorted)
    (EVID / "fingerprint_before.json").write_text(
        json.dumps({"as_of": _now(), "range": fp_before}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    _log(f"③ 写前指纹(日期范围): {fp_before['total_in_range']} 行")

    con = sqlite3.connect(PROD_DB)
    con.isolation_level = None          # 自动提交模式，显式管理事务边界
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = [[r["code"]] + [r.get(c) for c in DATA_COLS] +
               [SOURCE, VENDOR, r.get("as_of"), ing] for r in records]
    try:
        # 整日替换：同事务内 DELETE + INSERT，幂等且纠正半截日
        con.execute("BEGIN IMMEDIATE")
        for d in dates_sorted:
            con.execute(f"DELETE FROM {TABLE} WHERE trade_date=?", (d,))
        con.executemany(
            f"INSERT OR REPLACE INTO {TABLE}({','.join(cols)}) VALUES({ph})", payload)
        n_in_range = con.execute(
            f"SELECT COUNT(*) FROM {TABLE} WHERE trade_date IN ({ph_d})",
            dates_sorted).fetchone()[0]
        # 【续令① P-4 修 F7】短写断言：提交前校验范围行数 == 输入行数，不等即抛错回滚。
        if n_in_range != len(records):
            raise RuntimeError(
                f"短写：范围行数 {n_in_range} != 输入 {len(records)}")
        con.execute("COMMIT")
    except Exception as e:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        _log(f"③ 主库写入异常已回滚: {type(e).__name__}: {e}（DB 保持原样，见备份快照）")
        (EVID / "main_write_error.json").write_text(
            json.dumps({"as_of": _now(), "error": f"{type(e).__name__}: {e}",
                        "action": "rollback", "dates": dates_sorted},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        return {"rolled_back": True, "range": {d: fp_before["dates"].get(d, 0)
                                                for d in dates_sorted}}
    con.close()
    _log(f"③ 主库写入完成，目标日期范围 rows={n_in_range}")

    fp_after = _range_fingerprint(PROD_DB, TABLE, dates_sorted)
    (EVID / "fingerprint_after.json").write_text(
        json.dumps({"as_of": _now(), "range": fp_after}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    # ⑤ diff：只比对目标日期范围，不扫描全表
    diff = {"range": {}, "target_dates": dates_sorted}
    for d in dates_sorted:
        diff["range"][d] = {"before": fp_before["dates"].get(d, 0),
                            "after": fp_after["dates"].get(d, 0)}
    (EVID / "diff.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    _log(f"⑤ diff(日期范围): {json.dumps(diff['range'], ensure_ascii=False)}")
    return diff


def half_day_check(records: list, date: str, pool_size: int) -> bool:
    """半截日防护：当日行数 < 90% × 池 → True(半截)。"""
    rows = sum(1 for r in records if r["trade_date"] == date)
    threshold = int(pool_size * HALF_DAY_RATIO)
    return rows < threshold


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", action="store_true",
                    help="回补：11-23~11-27 共5个交易日")
    ap.add_argument("--target-dates", type=str, default=None,
                    help="指定回补日 YYYY-MM-DD,YYYY-MM-DD（优先于 --backfill）")
    ap.add_argument("--dry-run", action="store_true", help="只采集不写库（取证）")
    ap.add_argument("--limit", type=int, default=0, help="抽样（测试用）")
    ap.add_argument("--resume", action="store_true", help="断点续跑（跳过已 ok 票）")
    ap.add_argument("--skip-halfcheck", action="store_true", help="跳过半截日防护（测试用）")
    args = ap.parse_args()

    # 抽样模式（--limit）只用于采集测试：整日替换语义下写库会把该日截断成样本量，
    # 故强制降级为 --dry-run，禁止抽样写库。
    if args.limit > 0 and not args.dry_run:
        _log(f"--limit={args.limit} 为抽样模式，强制只采集不写库（避免整日被截断）")
        args.dry_run = True

    EVID.mkdir(parents=True, exist_ok=True)

    # 确定目标日期
    fallback_used = False
    if args.target_dates:
        dates = [d.strip() for d in args.target_dates.split(",") if d.strip()]
        # 【DS-DE-244 R-1 反例】非交易日目标日 SKIP：零读零写，不入库
        non_trading = [d for d in dates if not is_trading_day(d)]
        if non_trading:
            _log(f"非交易日目标日 {non_trading} -> SKIP（零抓取零写入）")
            (EVID / "skip_non_trading_day.json").write_text(
                json.dumps({"as_of": _now(), "dates": non_trading,
                            "reason": "non_trading_day", "action": "SKIP"},
                           ensure_ascii=False, indent=2), encoding="utf-8")
            return 0
    elif args.backfill:
        dates = BACKFILL_DATES
    else:
        # 【续令① P-1 修 F1】目标日 = 最近一个已收盘交易日（读交易日历，非 stock_daily）
        today = datetime.date.today().isoformat()
        now_hm = datetime.datetime.now().strftime("%H:%M")
        if not is_trading_day(today):
            _log(f"非交易日 {today} -> SKIP（零抓取零写入）")
            (EVID / "skip_non_trading_day.json").write_text(
                json.dumps({"as_of": _now(), "date": today, "now": now_hm,
                            "reason": "non_trading_day", "action": "SKIP"},
                           ensure_ascii=False, indent=2), encoding="utf-8")
            return 0
        target = last_closed_trading_day(today, now_hm)
        if not target:
            _log("交易日历不可用，无法确定目标交易日，退出")
            return 1
        dates = [target]

    # 【续令① P-2 修 F2】checkpoint 按目标日分文件，避免跨运行残留污染次日
    global CHECKPOINT
    CHECKPOINT = EVID / f"checkpoint_{'_'.join(sorted(dates)).replace('-', '')}.json"
    _log(f"checkpoint 文件: {CHECKPOINT.name}")

    _log(f"=== SL-DE-094-D 日更/回补 启动 ===")
    _log(f"目标交易日: {dates}")

    # 采集
    stat = collect(dates, limit=args.limit, resume=args.resume)
    if stat.get("aborted"):
        (EVID / "aborted_circuit_breaker.json").write_text(
            json.dumps({"as_of": _now(), "aborted": stat["aborted"],
                        "collect": stat, "target_dates": dates},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        _log("熔断中止：DB 保持原样，不写库（可 --resume 续跑）")
        return 3

    # 半截日防护（逐日）
    pool = stat["universe"]

    def _check_half(ds, st):
        bad = {}
        for d in ds:
            if half_day_check(_flatten_records(st), d, pool):
                bad[d] = True
                _log(f"⚠️ 半截日检测: {d} 行数 {st['by_date'].get(d, {}).get('rows', 0)} < "
                     f"{int(pool*HALF_DAY_RATIO)} (90%×{pool}) -> 中止写入")
        return bad

    half = {} if args.skip_halfcheck else _check_half(dates, stat)

    # 【续令① P-1 兜底】日更模式下目标日半截（16:30 源端当日 kline 往往尚未出全）
    #   → 显式回退到日历上一交易日，落盘留痕；禁止静默回退。
    if half and not (args.target_dates or args.backfill):
        prev_d = prev_trading_day(dates[0])
        if prev_d:
            _log(f"⚠️ 目标日 {dates[0]} 源端未出全 → 回退到上一交易日 {prev_d}（显式记录，非静默）")
            (EVID / "fallback_target.json").write_text(
                json.dumps({"as_of": _now(), "original_target": dates[0],
                            "fallback_target": prev_d,
                            "by_date": stat["by_date"], "pool": pool,
                            "reason": "source_incomplete_at_schedule_time"},
                           ensure_ascii=False, indent=2), encoding="utf-8")
            fallback_used = True
            dates = [prev_d]
            CHECKPOINT = EVID / f"checkpoint_{prev_d.replace('-', '')}.json"
            stat = collect(dates, limit=args.limit, resume=False)
            pool = stat["universe"]
            half = _check_half(dates, stat)

    if half and not args.skip_halfcheck:
        (EVID / "half_day_error.json").write_text(
            json.dumps({"as_of": _now(), "half_days": half,
                        "by_date": stat["by_date"], "pool": pool},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        _log("半截日 -> DB 保持原样，不写库（R2 反例）。")
        return 2

    if args.dry_run:
        (EVID / "collect_only.json").write_text(
            json.dumps(stat, ensure_ascii=False, indent=2), encoding="utf-8")
        _log("--dry-run: 仅采集不写库。取证已落盘。")
        return 0

    # 六步写库
    records = _flatten_records(stat)
    _log(f"待写库 {len(records)} 行")
    stage_backup()
    stage_replica(records, dates)
    diff = stage_main(records, dates)

    # ⑥ 回写说明（不动 registry / 资产台账——超出本单"只补数据"最小范围）
    _log("⑥ 回写：仅数据行写入；registry 与资产台账**未动**（见交付说明）")

    # 汇总
    summary = {
        "as_of": _now(), "mode": "backfill" if args.backfill or args.target_dates else "daily",
        "target_dates": dates, "universe": pool,
        "collect": stat, "diff": diff,
        "note": "registry/资产台账未动；半截日防护已生效(未触发中止)；幂等 upsert",
    }
    (EVID / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    _log(f"=== 完成: rows_written={len(records)} dates={dates} fallback={fallback_used} ===")
    return 0


def _flatten_records(stat: dict) -> list:
    """从 checkpoint 重建 records（采集已落盘 checkpoint）。"""
    if "all_records" in stat:
        return stat["all_records"]
    # 从 checkpoint 重建（断点续跑后）
    if CHECKPOINT.exists():
        done = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
        recs = []
        for code, v in done.items():
            if v.get("status") == "ok":
                for r in v.get("records", []):
                    recs.append(r)
        return recs
    return []


if __name__ == "__main__":
    sys.exit(main())
