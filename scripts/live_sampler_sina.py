#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-211 · sina 源 live 采样器（替代 dsde116 neodata 采样器，接管 de152 L2）

设计来源：虚拟团队/流转/派单-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md
          + 派单-DS-DE-211-续令sample_ts接收时刻修正与旧oneshot心跳R7留痕-数据工程.md
          + 派单-DS-DE-211-续令2-交付物整体重交与交付即入库-数据工程.md

职责边界（R1/R7）：
  * 只读复用 config/proxy_pool.yaml 的 hq.sinajs.cn 域配置（headers/trust_env/min_interval_ms），
    **不 import、不修改** src/data/realtime/service.py（避免采样器与生产实时链耦合）。
  * 解析口径与 src/parsers/ws_parsers.SinaQuoteParser 同源（字段下标 30/31 = date/time）；
    该解析器只保留 date 丢 time，故本脚本最小复制字段拆分并额外取 quote_time 供
    market_status 推导。**同步责任**：若新浪字段布局变更，两处须同步修改（单独立单）。
  * 不写生产库；样本只追加到 data/dsde116/samples_<YYYY-MM-DD>_<code>.jsonl（沿用 de152 L2 契约）。
  * 不伪造 query_time / market_status / counted；selftest 样本一律 counted=false。

字段口径（14 必备字段 + attempts 诊断）：
  source_tag='sina_hq'、code、trade_date、sample_ts（**本地接收时刻**）、request_ts（请求开始，仅供诊断）、
  host、ok、rtt_ms（本地往返）、cost_ms（本地解析）、caliber='sina_local_rtt'、
  market_status（trading/closed/unknown，仅由行情时间戳+本地时钟推导）、quote_ts（行情自带时间戳）、
  query_time（恒为 null，新浪无平台打点字段，禁止冒充）、counted（selftest=false）

交易日（续令② §三 判据 4；DS-DE-300 方案 A 口径）：
  **动态读 data/fusiontrader.db 的 trade_calendar**；不保留任何硬编码交易日白名单。
  表口径：trade_calendar 只存交易日（日期存在=开市，现行全表 is_open=1）。
  四态：表内 is_open=1 → open（采集）；
        is_open=0 行，或日期落在 [min,max] 覆盖区间内但表内无行（覆盖内休市日/周末）→ closed
        （记 NOT_TRADING_DAY、exit 0 不产样本）；
        日期 > max（超出日历覆盖）→ beyond → CALENDAR_BEYOND、exit 3（fail-closed）；
        库缺失/不可读/空表，或日期 < min → missing → CALENDAR_MISSING、exit 3（fail-closed）。

用法：
  python scripts/live_sampler_sina.py             # 计划任务：按当前时刻判 AM/PM 窗口，每 120s 一轮，到点自退
  python scripts/live_sampler_sina.py --once      # 单轮（盘后 → OUT_OF_WINDOW，exit 0）
  python scripts/live_sampler_sina.py --selftest  # 3 只票各真实请求 1 次，写 data/dsde211/selftest_<ts>.json，counted=false
  python scripts/live_sampler_sina.py --force     # 非交易日强制采一轮（仍诚实标 market_status，仅诊断用）
  python scripts/live_sampler_sina.py --date 2027-01-04  # 只读诊断：仅判日历并退出（open/closed→0，beyond/missing→3），不采样、不落盘
"""
from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# [DE-275 磁盘层] 写库/落盘前空间门槛（本脚本 requests timeout=5 与专用 flock 已合规）
sys.path.insert(0, str(ROOT / "scripts"))
import _disk_guard  # noqa: E402
sys.path.insert(0, str(ROOT))          # 计划任务以脚本路径启动时 sys.path[0]=scripts/

DB_PATH = ROOT / "data" / "fusiontrader.db"
SAMPLES_DIR = ROOT / "data" / "dsde116"      # 契约目录：de152 L2 直接读这里
EVID_DIR = ROOT / "data" / "dsde211"         # 本单证据目录（data/ 永不入 git）
EVID_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR = EVID_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOCK_PATH = EVID_DIR / ".live_sampler_sina.lock"

# 采样池：与原 dsde116 采样池一致（大/中/小盘各 1 只）
SYMBOLS = [
    ("600519", "sh600519"),
    ("000933", "sz000933"),
    ("603235", "sh603235"),
]
INTERVAL = 120                    # 采样间隔（秒），沿 DS-DE-116 设计
AM_START, AM_STOP = "09:30", "11:30"
PM_START, PM_STOP = "13:00", "15:00"

DEFAULT_HEADERS = {
    "Referer": "https://finance.sina.com.cn",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"),
}
REQUIRED_FIELDS = (
    "source_tag", "code", "trade_date", "sample_ts", "request_ts", "host", "ok",
    "rtt_ms", "cost_ms", "caliber", "market_status", "quote_ts", "query_time", "counted",
)


# ----------------------------------------------------------------------
# 配置 / 日志
# ----------------------------------------------------------------------
def load_sina_domain_cfg() -> dict:
    """只读 lb proxy_pool.yaml 的 hq.sinajs.cn 域配置；缺失则用内置默认值（不静默改口径）。"""
    cfg = {"host": "hq.sinajs.cn", "trust_env": False,
           "headers": dict(DEFAULT_HEADERS), "min_interval_ms": 3000}
    try:
        from src.proxy.config_loader import load_pool
        pool = load_pool(ROOT / "config" / "proxy_pool.yaml")
        d = pool.domain_by_host("hq.sinajs.cn")
        if d is not None:
            cfg["trust_env"] = bool(d.trust_env)
            cfg["min_interval_ms"] = int(d.min_interval_ms)
            cfg["headers"] = {**DEFAULT_HEADERS, **(d.headers or {})}
    except Exception as e:  # noqa: BLE001 — 配置不可读时用默认值，日志留痕
        log_line(f"WARN proxy_pool.yaml 读取失败（用内置默认域配置）: {type(e).__name__}: {e}")
    return cfg


_CURRENT_LOG = None


def log_line(msg: str, log_path: Path = None) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    p = log_path or _CURRENT_LOG
    if p is not None:
        with open(p, "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ----------------------------------------------------------------------
# 交易日历（动态读库，四态；DS-DE-300 方案 A 口径）
# ----------------------------------------------------------------------
def trading_calendar_state(today_str: str, db_path: Path = DB_PATH) -> str:
    """返回 'open' / 'closed' / 'beyond' / 'missing'（fail-closed 由调用方处理）。

    口径（DS-DE-300 方案 A）：trade_calendar 只存交易日（日期存在=开市，现行全表 is_open=1）。
      * 日期在表内：is_open=1 → open；is_open=0 行 → closed（兼容旧口径行）
      * 日期不在表内，但落在 [min,max] 覆盖区间内 → closed（覆盖内休市日/周末）
      * 日期 > max → beyond（fail-closed，续期后重跑）
      * 库缺失/不可读/空表，或日期 < min → missing（fail-closed，不得判 closed）
    """
    if not Path(db_path).exists():
        return "missing"
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        con.execute("PRAGMA query_only=ON")
        try:
            rows = {r[0][:10]: int(r[1]) for r in con.execute(
                "SELECT trade_date, is_open FROM trade_calendar")}
        finally:
            con.close()
    except Exception:  # noqa: BLE001 — 库不可读按 missing（fail-closed，不猜）
        return "missing"
    if not rows:
        return "missing"
    if today_str in rows:
        return "open" if rows[today_str] else "closed"
    if today_str > max(rows):
        return "beyond"
    if today_str < min(rows):
        return "missing"
    return "closed"


# ----------------------------------------------------------------------
# 采集：host 池 → direct 回退
# ----------------------------------------------------------------------
def _fetch_once(host: str, codes: list, headers: dict, trust_env: bool):
    """单次真实请求；返回 (text, rtt_ms)。不做任何重试（重试由 attempt 层负责留痕）。

    DS-DE-211 续令③ R-3：`host` 参与 URL 拼接（不再是从未使用的死参）。
    """
    import requests
    url = f"http://{host}/list=" + ",".join(codes)
    sess = requests.Session()
    sess.trust_env = bool(trust_env)      # DS-AR-006 §1.3 写法铁律
    t0 = time.perf_counter()
    resp = sess.get(url, timeout=5, headers=headers)
    resp.raise_for_status()
    resp.encoding = "gbk"                 # 新浪返回 GBK
    text = resp.text
    return text, (time.perf_counter() - t0) * 1000.0


def fetch_round(codes: list) -> tuple:
    """一轮批量请求（3 只票 1 个 URL）。

    容错顺序（§三 判据 6）：① 按 proxy_pool.yaml 域配置（pool）→ ② 直连（direct, trust_env=False）。
    每次尝试都写入 attempts；全部失败返回 (None, meta)，**不抛未捕获异常**。
    """
    cfg = load_sina_domain_cfg()
    attempts = []
    for mode, trust_env in (("pool", cfg["trust_env"]), ("direct", False)):
        try:
            text, rtt_ms = _fetch_once(cfg["host"], codes, cfg["headers"], trust_env)
            parsed = parse_sina(text)
            ok = bool(parsed)
            attempts.append({"mode": mode, "trust_env": bool(trust_env),
                             "rtt_ms": round(rtt_ms, 1), "ok": ok,
                             "error": None if ok else "解析为空"})
            if ok:
                return parsed, {"host": cfg["host"], "rtt_ms": round(rtt_ms, 1),
                                "attempts": attempts}
            # 解析为空 → 继续下一 attempt（保留空心响应的留痕）
        except Exception as e:  # noqa: BLE001 — 逐 attempt 容错
            attempts.append({"mode": mode, "trust_env": bool(trust_env),
                             "rtt_ms": None, "ok": False,
                             "error": f"{type(e).__name__}: {e}"})
    return None, {"host": cfg["host"], "rtt_ms": None, "attempts": attempts}


def parse_sina(text: str) -> dict:
    """新浪行情解析（与 src/parsers/ws_parsers.SinaQuoteParser 同源布局）。

    返回 {6位code: {...}}；字段下标：0 名称、1 开、2 昨收、3 现价、4 高、5 低、
    8 成交量、9 成交额、30 日期、31 时间。缺字段/异常行跳过，不臆测补全（R1）。
    """
    import re
    out = {}
    for raw_code, data in re.findall(r'var\s+hq_str_(\w+)="([^"]+)"', text):
        f = data.split(",")
        if len(f) < 32:
            continue
        try:
            code = raw_code[2:] if raw_code[:2].isalpha() else raw_code
            out[code] = {
                "code": code,
                "name": f[0],
                "open": float(f[1]) if f[1] else 0.0,
                "prev_close": float(f[2]) if f[2] else 0.0,
                "price": float(f[3]) if f[3] else 0.0,
                "high": float(f[4]) if f[4] else 0.0,
                "low": float(f[5]) if f[5] else 0.0,
                "volume": int(float(f[8])) if f[8] else 0,
                "amount": float(f[9]) if f[9] else 0.0,
                "quote_date": f[30],
                "quote_time": f[31],
            }
        except (ValueError, IndexError):
            continue
    return out


# ----------------------------------------------------------------------
# market_status 推导（禁止硬编码/猜测）
# ----------------------------------------------------------------------
def derive_market_status(quote_date: str, quote_time: str, today_str: str,
                         now_hm: str, price: float) -> str:
    """仅凭「行情自带时间戳 + 本地时钟窗口」推导，无法可靠推导时返回 unknown。

    规则（逐条可核）：
      1) 无行情日期/时间，或价格为 0（停牌/无成交）→ unknown
      2) 行情日期 ≠ 今天 → closed（拿到的是非当日行情，无盘中状态可言）
      3) 行情时间落在 AM[09:30,11:30] / PM[13:00,15:00]，且本地时钟也在同一窗口 → trading
      4) 行情时间 >= 15:00 → closed（收盘定格）
      5) 其余（如上下午之间/开盘前/跨窗口）→ unknown
    """
    if not quote_date or not quote_time or not price:
        return "unknown"
    if quote_date != today_str:
        return "closed"
    t = quote_time
    in_am = AM_START + ":00" <= t <= AM_STOP + ":00"
    in_pm = PM_START + ":00" <= t <= PM_STOP + ":00"
    local_am = AM_START <= now_hm <= AM_STOP
    local_pm = PM_START <= now_hm <= PM_STOP
    if (in_am and local_am) or (in_pm and local_pm):
        return "trading"
    if t >= "15:00:00":
        return "closed"
    return "unknown"


# ----------------------------------------------------------------------
# 样本构造（sample_ts = 本地接收时刻）
# ----------------------------------------------------------------------
def build_samples(parsed: dict, received_at: datetime, request_ts: datetime,
                  meta: dict, counted: bool) -> list:
    """用接收时刻生成 sample_ts / trade_date；request_ts 只作诊断，不冒充 sample_ts。"""
    today = received_at.strftime("%Y-%m-%d")
    now_hm = received_at.strftime("%H:%M")
    host = meta.get("host", "")
    rtt = meta.get("rtt_ms")
    out = []
    for code, _sina in SYMBOLS:
        price = parsed.get(code)
        if price is None:
            out.append({
                "source_tag": "sina_hq", "code": code, "trade_date": today,
                "sample_ts": received_at.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "request_ts": request_ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "host": host, "ok": False,
                "rtt_ms": rtt, "cost_ms": None,
                "caliber": "sina_local_rtt", "market_status": "unknown",
                "quote_ts": None, "query_time": None, "counted": bool(counted),
                "attempts": meta.get("attempts", []),
                # 续令③ R-1：失败原因随行留痕，写入 failures_*.jsonl（不进 L2 契约）
                "reason": ("no_price_in_response" if parsed else "fetch_failed_all_attempts"),
            })
            continue
        t_parse0 = time.perf_counter()
        quote_ts = f"{price['quote_date']} {price['quote_time']}"
        ms = derive_market_status(price["quote_date"], price["quote_time"],
                                  today, now_hm, price["price"])
        cost_ms = round((time.perf_counter() - t_parse0) * 1000.0, 2)
        rec = {
            "source_tag": "sina_hq",
            "code": code,
            "trade_date": today,
            "sample_ts": received_at.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "request_ts": request_ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "host": host,
            "ok": True,
            "rtt_ms": rtt,
            "cost_ms": cost_ms,
            "caliber": "sina_local_rtt",
            "market_status": ms,
            "quote_ts": quote_ts,
            "query_time": None,
            "counted": bool(counted),
            "attempts": meta.get("attempts", []),
            # 行情数值（非 14 必备字段，供人工核对，不参与口径判定）
            "name": price["name"],
            "price": price["price"],
            "open": price["open"],
            "high": price["high"],
            "low": price["low"],
            "prev_close": price["prev_close"],
            "volume": price["volume"],
            "amount": price["amount"],
        }
        out.append(rec)
    return out


def sample_once(counted: bool = True, fetch_fn=None) -> list:
    """一轮采样：请求前取 request_ts，fetch 返回后取 received_at 作为 sample_ts 来源。"""
    fetch = fetch_fn or fetch_round
    request_ts = datetime.now()
    parsed, meta = fetch([c for _, c in SYMBOLS])
    received_at = datetime.now()
    if not parsed:
        log_line(f"ROUND_FAIL attempts={json.dumps(meta.get('attempts', []), ensure_ascii=False)}")
        parsed = {}
    return build_samples(parsed, received_at, request_ts, meta, counted)


# ----------------------------------------------------------------------
# 落盘（契约路径 + 文件锁防并发写坏行）
# ----------------------------------------------------------------------
def split_samples(samples: list) -> tuple:
    """按 ok 拆成 (成功行, 失败行)。续令③ R-1：只有成功行可以进 L2 契约文件。"""
    ok_rows = [s for s in samples if s.get("ok") is True]
    fail_rows = [s for s in samples if s.get("ok") is not True]
    return ok_rows, fail_rows


def append_samples(ok_rows: list) -> list:
    """按 code 分组追加到 samples_<YYYY-MM-DD>_<code>.jsonl；**仅接受 ok=true 行**。

    续令③ R-1：失败/缺票不得写契约文件（也不写空文件/占位行走后门）。
    """
    if not ok_rows:
        return []                       # 全失败：零文件（监控才能看到「无样本」）
    bad = [s for s in ok_rows if s.get("ok") is not True]
    if bad:                             # 防御：调用方绕过 split 时直接拒绝
        raise ValueError(f"append_samples 拒绝非成功行 {len(bad)} 条（应走 append_failures）")
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    by_file = {}
    for s in ok_rows:
        f = SAMPLES_DIR / f"samples_{s['trade_date']}_{s['code']}.jsonl"
        by_file.setdefault(f, []).append(s)
    written = []
    for f, rows in by_file.items():
        with open(f, "a", encoding="utf-8") as fp:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX)
            try:
                for r in rows:
                    fp.write(json.dumps(r, ensure_ascii=False) + "\n")
                fp.flush()
                os.fsync(fp.fileno())   # 续令③ R-3：断电不丢尾行
            finally:
                fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
        try:
            written.append(str(f.relative_to(ROOT)))
        except ValueError:            # 测试注入的临时目录不在仓库根之下
            written.append(str(f))
    return written


def append_failures(fail_rows: list, ts: str = None) -> list:
    """失败/缺票改写 data/dsde211/failures_<ts>.jsonl（续令③ R-1，data/ 永不入 git）。"""
    if not fail_rows:
        return []
    ts = ts or datetime.now().strftime("%Y%m%d_%H%M%S")
    EVID_DIR.mkdir(parents=True, exist_ok=True)
    path = EVID_DIR / f"failures_{ts}.jsonl"
    with open(path, "a", encoding="utf-8") as fp:
        fcntl.flock(fp.fileno(), fcntl.LOCK_EX)
        try:
            for r in fail_rows:
                fp.write(json.dumps({
                    "code": r.get("code"),
                    "trade_date": r.get("trade_date"),
                    "sample_ts": r.get("sample_ts"),
                    "reason": r.get("reason") or "not_ok",
                    "attempts": r.get("attempts", []),
                }, ensure_ascii=False) + "\n")
            fp.flush()
            os.fsync(fp.fileno())
        finally:
            fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
    return [str(path)]


def acquire_singleton_lock():
    """进程级单实例锁（同一时刻只允许一个采样器写 samples_*）。返回文件句柄或 None。"""
    fh = open(LOCK_PATH, "w")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fh
    except OSError:
        fh.close()
        return None


# ----------------------------------------------------------------------
# main
# ----------------------------------------------------------------------
def wait_next_tick(next_due: float, sleep_fn=None, clock=None) -> float:
    """按 monotonic 绝对时刻等待下一 tick，返回再下一 tick 的时刻。

    续令③ R-2：原实现 `INTERVAL - now().second % INTERVAL` 得 61–120s（均值≈90s）。
    改为「上一 tick 到期时刻 + INTERVAL」累加，间隔恒为 INTERVAL，不受本轮耗时影响。
    """
    sleep_fn = sleep_fn or time.sleep
    clock = clock or time.monotonic
    delay = next_due - clock()
    if delay > 0:
        sleep_fn(delay)
        return next_due + INTERVAL
    log_line(f"PACING_OVERRUN: 本轮耗时超出节拍 {-delay:.1f}s，节拍重置")
    return clock() + INTERVAL


def _window(hhmm: str):
    if AM_START <= hhmm < AM_STOP:
        return AM_START, AM_STOP
    if PM_START <= hhmm < PM_STOP:
        return PM_START, PM_STOP
    return None


def _arg_value(argv: list, flag: str):
    """取 `--flag VALUE` 或 `--flag=VALUE` 的值；未给返回 None（只读诊断参数解析）。"""
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return None


def main() -> int:
    global _CURRENT_LOG
    # [DE-275 磁盘层] 样本落盘前空间门槛（requests timeout=5 与专用 flock 已合规，不重复加锁）
    _disk_guard.abort_if_low_space("live_sampler_sina 落盘前")
    selftest = "--selftest" in sys.argv
    once = "--once" in sys.argv or selftest
    force = "--force" in sys.argv
    date_arg = _arg_value(sys.argv, "--date")
    db_arg = _arg_value(sys.argv, "--db")

    if date_arg is not None:
        # DS-DE-300 只读诊断入口：仅判日历并退出（不采样、不建锁、不落样本），默认行为不变
        try:
            datetime.strptime(date_arg, "%Y-%m-%d")
        except ValueError:
            log_line(f"BAD_DATE: --date 需 YYYY-MM-DD，收到 {date_arg!r}")
            return 2
        state = trading_calendar_state(date_arg, db_path=Path(db_arg) if db_arg else DB_PATH)
        log_line(f"CALENDAR_STATE: {date_arg} {state}")
        if state in ("open", "closed"):
            return 0
        log_line(f"CALENDAR_{state.upper()}: {date_arg} 无法由 trade_calendar 判定（库缺失/早于覆盖/超出覆盖），"
                 f"fail-closed 退出（续期后重跑）")
        return 3

    today = datetime.now().strftime("%Y-%m-%d")
    tag = "selftest" if selftest else datetime.now().strftime("%H%M")
    _CURRENT_LOG = LOG_DIR / f"sampler_{today}_{tag}.log"
    log_line(f"启动 selftest={selftest} once={once} force={force}")

    if not selftest and not force:
        state = trading_calendar_state(today, db_path=Path(db_arg) if db_arg else DB_PATH)
        if state == "closed":
            log_line(f"NOT_TRADING_DAY: {today} 不在 trade_calendar 交易日集合（覆盖内休市日），正确退出、不产样本")
            return 0
        if state in ("beyond", "missing"):
            log_line(f"CALENDAR_{state.upper()}: {today} 无法由 trade_calendar 判定（库缺失/早于覆盖/超出覆盖），"
                     f"fail-closed 退出（续期后重跑）")
            return 3

    now_hm = datetime.now().strftime("%H:%M")
    if selftest or force:
        win = (now_hm, now_hm)
    else:
        win = _window(now_hm)
        if win is None:
            log_line(f"OUT_OF_WINDOW: {now_hm} 不在 AM/PM 窗口，退出")
            return 0

    lock = None
    if not selftest:
        lock = acquire_singleton_lock()
        if lock is None:
            log_line("ALREADY_RUNNING: 已有采样器实例持有锁，本实例退出（防并发写坏行）")
            return 0

    try:
        n = 0
        next_due = time.monotonic() + INTERVAL
        prev_tick = None
        while True:
            tick_start = time.monotonic()
            samples = sample_once(counted=not selftest)
            n += 1
            ok_rows, fail_rows = split_samples(samples)
            ok_n = len(ok_rows)
            gap = f"{tick_start - prev_tick:.1f}s" if prev_tick is not None else "-"
            prev_tick = tick_start
            if selftest:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                ev = EVID_DIR / f"selftest_{ts}.json"
                ev.write_text(json.dumps({
                    "selftest_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "ok_count": ok_n,
                    "total": len(samples),
                    "note": "盘后真实请求证据；counted=false，不写 data/dsde116/samples_*",
                    "samples": samples,
                }, ensure_ascii=False, indent=2), encoding="utf-8")
                log_line(f"selftest ok={ok_n}/{len(samples)} 证据 -> {ev.relative_to(ROOT)}")
                return 0 if ok_n == len(samples) else 1
            written = append_samples(ok_rows)
            fail_paths = append_failures(fail_rows)
            log_line(f"tick#{n} interval={gap} ok={ok_n}/{len(samples)} "
                     f"mkt={samples[0]['market_status']} quote_ts={samples[0]['quote_ts']} "
                     f"-> samples={written} failures={fail_paths}")
            hm = datetime.now().strftime("%H:%M")
            if once or hm >= win[1]:
                break
            next_due = wait_next_tick(next_due)
        log_line(f"done ticks={n}")
        return 0
    finally:
        if lock is not None:
            lock.close()


if __name__ == "__main__":
    sys.exit(main())
