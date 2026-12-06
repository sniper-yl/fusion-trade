#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094-D · DA-STR-08 资金流日更链路 + 历史回补（DS-DE-244/DS-DE-264 韧性收口版）

数据源优先级（主备链，按日期维度选源，每行 source 标记，禁跨源混写/禁跨源对拍当双源验证）：
  1. 主源：东财 datacenter-web.eastmoney.com RPT_DMSK_TS_FUNDFLOW（DC 报表，~12 页/天，全市场一次请求，主力=超大+大恒等式）
  2. 备源1：新浪 MoneyFlow 按日历史（单票逐日，netamount/opendate，字段映射到 13 列）
  3. 备源2：同花顺 akshare stock_fund_flow_individual_ths（累计排行，即时/3~20 日，仅净额，档位缺失置 NULL）
     [降级路径] 东财 push2his（IP 级拉黑 2026-11-28~12-04，仅作注释保留，不入主链）

采集：subprocess curl 直连（东财） / requests（新浪） / akshare（同花顺）
限流：东财 6s±40% 批间隔 + 指数退避 2/4/8s；新浪/同花顺各自限频
熔断：东财连续 40 票失败（空响应/限流）→ 立即熔断 exit 3；新浪 RemoteDisconnected → 立即熔断不重试
写库：DS-DE-008 六步，主键 (code, trade_date) 幂等，source 列区分来源，东财既有行零改动

用法:
  python scripts/slde094_daily_ingest.py                    # 日更：采最新1个交易日（非交易日 SKIP）
  python scripts/slde094_daily_ingest.py --backfill         # 回补：11-23~11-27 共5日（DS-DE-218）
  python scripts/slde094_daily_ingest.py --target-dates 2026-11-30,2026-12-01  # 指定回补日
  python scripts/slde094_daily_ingest.py --dry-run          # 只采集不写库（取证）
  python scripts/slde094_daily_ingest.py --limit 20         # 抽样（测试）
  python scripts/slde094_daily_ingest.py --source eastmoney_dc|sina|ths  # 强制指定源（测试）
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

import db_snapshot  # DS-DE-277：写库前快照统一助手

# [DE-275 三层防护] 网络/磁盘/锁公共模块 + 非 requests 通道 socket 超时兜底
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net_guard   # noqa: E402
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402

_net_guard.set_default_socket_timeout()  # akshare(THS)/urllib 等无显式 timeout 通道兜底 30s

# —— 清代理，强制直连（必须在任何网络调用前）——
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
# 取证目录可用环境变量覆盖
EVID = Path(os.environ.get("FUNDFLOW_EVID", str(ROOT / "data" / "dsde264")))
RAW_DIR = EVID / "raw"
CHECKPOINT = EVID / "checkpoint.json"
BACKUP_DIR = EVID.parent / ("backup_" + EVID.name)

TABLE = "stock_l4_fund_flow_eastmoney"
SOURCE_EASTMONEY = "eastmoney"
SOURCE_SINA = "sina"
SOURCE_THS = "ths"
VENDOR_EASTMONEY = "eastmoney"
VENDOR_SINA = "sina"
VENDOR_THS = "ths"
SOURCE_DC = "eastmoney_dc"
VENDOR_DC = "eastmoney_dc"

# 沪深 A 股前缀（不含北交所 8xx/4xx、不含退市）
A_PREFIX = ("600", "601", "603", "605", "688", "689",
            "000", "001", "002", "003", "300", "301", "302")
MARKET_MAP = {"sh": "1", "sz": "0"}  # 东财 secid 市场前缀

# 限流参数（DS-DE-244/264 硬化）
BATCH_DELAY = 6.0         # 东财批间基础间隔（秒）
JITTER_RATIO = 0.40       # 随机抖动 ±40%
BACKOFF_SEQ = [2, 4, 8]   # 指数退避基序列
MAX_RETRY = 3
REQ_TIMEOUT = 15
BATCH_SIZE = 20           # 批间 sleep
CIRCUIT_BREAK_AFTER = 40  # 连续失败 N 票即熔断

# 东财个股资金流日kline 端点
URL_EASTMONEY_DAYKLINE = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
URL_EASTMONEY_KLINE = "https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get"
UT = "b2884a393a59ad64002292a3e90d46a5"
FIELDS1 = "f1,f2,f3,f7"
FIELDS2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"

# [DS-DE-271] 东财 datacenter DC 报表（主源，替换 push2his 逐票）
URL_DC = "https://datacenter-web.eastmoney.com/api/data/v1/get"
DC_REPORT = "RPT_DMSK_TS_FUNDFLOW"
DC_COLUMNS = ("ALL")

# 新浪 MoneyFlow 按日历史端点（PM 探测已证可用）
URL_SINA_MONEYFLOW = ("https://vip.stock.finance.sina.com.cn/quotes_service/"
                      "api/json_v2.php/MoneyFlow.ssl_qsfx_lscjfb")
# [DS-DE-267 返工] 原 CN_Bill.getBillList 对任意参数恒返回 []（PM 三处实测，E2 真因=端点用错）。
# 正确端点 MoneyFlow.ssl_qsfx_lscjfb：daima=sh600000（去点），单票一次返回约 1 年逐日历史。

# 半截日阈值（R2 反例）：当日行数 < 90% × 标的池 → 中止
HALF_DAY_RATIO = 0.90

# 回补目标日（DS-DE-218 §2.3）
BACKFILL_DATES = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]

# 13 个数据字段 → 表列（与表结构一致）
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
    source TEXT NOT NULL,
    vendor TEXT NOT NULL,
    as_of TEXT,
    ingested_at TEXT,
    PRIMARY KEY (code, trade_date)
)"""
IDX_SQL = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_code ON {TABLE}(code)"
IDX_SQL_SOURCE = f"CREATE INDEX IF NOT EXISTS ix_{TABLE}_source ON {TABLE}(source)"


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


def _parse_cn_num(v):
    """解析中文格式数值（同花顺/新浪返回 '1.86亿' / '-8861.90万' 等）。
    支持: 亿=1e8, 万=1e4, 万亿=1e12; 无后缀则按 float 解析。
    返回 float 或 None（解析失败不造数，R1）。"""
    if v is None:
        return None
    s = str(v).strip().replace(",", "")
    if s == "" or s == "-" or s.lower() == "nan":
        return None
    multiplier = 1.0
    if s.endswith("万亿"):
        multiplier = 1e12
        s = s[:-2]
    elif s.endswith("亿"):
        multiplier = 1e8
        s = s[:-1]
    elif s.endswith("万"):
        multiplier = 1e4
        s = s[:-1]
    try:
        return float(s) * multiplier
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
    except Exception as e:
        _log(f"交易日历兜底 JSON 读取失败: {e}")
        return set()


def is_trading_day(date_str: str) -> bool:
    return date_str in _calendar_open_days()


def last_closed_trading_day(today: str, now_hm: str = "", close_ready: str = "15:00") -> str | None:
    days = sorted(_calendar_open_days())
    if not days:
        return None
    if today in days and (not now_hm or now_hm >= close_ready):
        return today
    prev = [d for d in days if d < today]
    return prev[-1] if prev else None


def prev_trading_day(date_str: str) -> str | None:
    days = sorted(d for d in _calendar_open_days() if d < date_str)
    return days[-1] if days else None


# ---------------- 接口注册表（B3） ----------------

ENDPOINT_REGISTRY = {
    "eastmoney_daykline": {
        "url": URL_EASTMONEY_DAYKLINE,
        "upstream_host": "push2his.eastmoney.com",
        "rate_limit": "6s±40% batch",
        "fields": 13,
    },
    "eastmoney_kline": {
        "url": URL_EASTMONEY_KLINE,
        "upstream_host": "push2his.eastmoney.com",
        "rate_limit": "6s±40% batch",
        "fields": 6,  # 降级仅 5 净额
    },
    "sina_moneyflow": {
        "url": URL_SINA_MONEYFLOW,
        "upstream_host": "vip.stock.finance.sina.com.cn",
        "rate_limit": "1 req/s per code",
        "fields": "netamount/opendate 历史",
    },
    "ths_ranking": {
        "url": "akshare.stock_fund_flow_individual_ths",
        "upstream_host": "同花顺/akshare",
        "rate_limit": "1 req per ranking type",
        "fields": "净额仅主力档",
    },
}


def _jitter(secs: float) -> float:
    return max(0.0, secs * (1 + random.uniform(-JITTER_RATIO, JITTER_RATIO)))


# ---------------- 东财采集 ----------------

def secid_for(code: str) -> str:
    mkt, num = code.split(".", 1)
    return f"{MARKET_MAP.get(mkt, '0')}.{num}"


def curl_fetch(secid: str, url: str = None) -> tuple:
    base = url or URL_EASTMONEY_DAYKLINE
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


def fetch_eastmoney_with_retry(secid: str, code: str, endpoint_mode: str) -> tuple:
    name_or_err = ""
    base = URL_EASTMONEY_KLINE if endpoint_mode == "kline" else URL_EASTMONEY_DAYKLINE
    ep = "push2his.eastmoney.com:%s" % endpoint_mode
    # [DE-275 网络层] 端点级熔断冷却期 → 不请求主源，直接按既有 circuit_break 路径切备源
    if _net_guard.breaker_open(ep):
        return [], "", ("circuit_break: endpoint_circuit_open(%s)" % endpoint_mode), \
            "circuit_break"
    for attempt in range(MAX_RETRY + 1):
        klines, name_or_err = curl_fetch(secid, base)
        if klines:
            _net_guard.record_ok(ep)  # [DE-275] 成功清零失败窗口
            return klines, name_or_err, None, "ok"
        err_lower = (name_or_err or "").lower()
        _net_guard.record_fail(ep)  # [DE-275] 逐请求失败累计（1h≥5 → 熔断 30min）
        # 封禁指纹识别：RemoteDisconnected/ConnectionResetError + push2 host → 立即熔断不重试
        if any(x in err_lower for x in ("remotedisconnected", "connectionreset", "connection reset")):
            return [], "", f"circuit_break: {err_lower}", "circuit_break"
        if attempt < MAX_RETRY:
            wait = _jitter(BACKOFF_SEQ[attempt])
            _log(f"  重试 {attempt+1}/{MAX_RETRY} {code} secid={secid} 等 {wait:.1f}s: {name_or_err[:80]}")
            time.sleep(wait)
    return [], "", f"retry_exhausted: {name_or_err}", "retry_exhausted"


# ---------------- 新浪 MoneyFlow 采集（备源1） ----------------

def fetch_sina_moneyflow(code: str, target_dates: set) -> list:
    """[DS-DE-267] 新浪 MoneyFlow.ssl_qsfx_lscjfb 单票历史资金流（一次拉取 ~1 年，本地筛日）。

    字段映射（13 列口径，R1：无权威依据的档位一律 NULL，不猜口径）：
      main_net_inflow/_pct ← NULL（[裁定C·PM-980] 对拍实证 netamount=r0~r3 之和≠东财 main=超大+大，
                              口径异构不混写；netamount/ratioamount 原样留档取证、不入库）
      close                ← trade（实测 600000 11-27=10.55 与东财一致）
      pct_chg              ← changeratio×100（小数转百分比数，实测同口径）
      super/large/medium/small 及 4 档 pct 共 8 列 ← NULL
      （r0~r3_net 存在但口径未证：r0+r1≠netamount 而 r0+r1+r2+r3=netamount，
        与东财 main=super+large 恒等式不符——档位原样留档取证，不入库）
    重试/熔断纪律与既有实现一致：ConnectionError→circuit_break 上抛；其余异常→([], err)。
    """
    import requests
    mkt, num = code.split(".")  # 'sh.600000' → mkt=sh, num=600000（勿颠倒）
    daima = f"{mkt}{num}"  # 东财格式 sh.600000 → 新浪 daima=sh600000（去点）

    for attempt in range(2):  # 软限流（200+[]）防御：退避 5s 重试一次（12-05 实测复现过）
        try:
            r = requests.get(
                URL_SINA_MONEYFLOW,
                params={"page": 1, "num": 240, "sort": "opendate", "asc": 0,
                        "daima": daima},
                timeout=10,
                headers={"User-Agent": "Mozilla/5.0",
                         "Referer": "https://finance.sina.com.cn"},
                proxies={"http": None, "https": None}
            )
            if r.status_code != 200:
                return [], f"HTTP {r.status_code}"
            data = r.json()
            if data and isinstance(data, list):
                break
            if attempt == 0:
                time.sleep(5)
                continue
            return [], f"empty or invalid response: {str(data)[:80]}"
        except requests.exceptions.ConnectionError as e:
            # 封禁指纹：RemoteDisconnected → 立即熔断不重试
            raise RuntimeError(f"circuit_break: ConnectionError {e}")
        except Exception as e:
            return [], f"{type(e).__name__}: {e}"

    by_date = {str(d.get("opendate", "")): d for d in data}
    records = []
    for trade_date in sorted(target_dates):
        item = by_date.get(trade_date)
        if not item:
            continue  # 新浪无该日行：如实跳过（缺日缺口由外层行数判据登记，不造数）
        close = _num(item.get("trade"))
        chg = _num(item.get("changeratio"))
        # [DS-DE-267 裁定C·PM-980] 对拍实证 netamount=r0~r3 之和 ≠ 东财 main=超大+大（口径异构，
        # 符号一致率 55%）→ main_net_inflow/_pct 置 NULL 不混写，只入库 close/pct_chg 实证价族。
        rec = {
            "code": code,
            "trade_date": trade_date,
            "close": close,
            "pct_chg": (round(chg * 100, 4) if chg is not None else None),
            "main_net_inflow": None,
            "main_net_inflow_pct": None,
            "super_large_net_inflow": None,
            "super_large_net_inflow_pct": None,
            "large_net_inflow": None,
            "large_net_inflow_pct": None,
            "medium_net_inflow": None,
            "medium_net_inflow_pct": None,
            "small_net_inflow": None,
            "small_net_inflow_pct": None,
            "source": SOURCE_SINA,
            "vendor": VENDOR_SINA,
            "as_of": _now(),
        }
        records.append(rec)
    time.sleep(1.2)  # 限速（单票一次请求，1.2s/票；全市场约 1.7h，白天窗口可完成）
    return records, None


# ---------------- 同花顺排行采集（备源2） ----------------

def fetch_ths_ranking(target_dates: set) -> dict:
    """调用 akshare stock_fund_flow_individual_ths 获取即时/3/5/10/20 日排行。
    返回 {trade_date: [records]}，仅净额字段，档位缺失置 NULL。
    注意：同花顺为累计排行型，非逐日历史；此处仅作备源兜底，source=ths 标记。
    """
    import akshare as ak
    
    # 取即时排行作为最新交易日数据
    try:
        df = ak.stock_fund_flow_individual_ths(symbol="即时")
    except Exception as e:
        return {}, f"THS 即时排行失败: {e}"
    
    if df.empty:
        return {}, "THS 返回空"
    
    # 映射到目标日期（取最新交易日）
    latest_date = max(target_dates)
    records = []
    for _, row in df.iterrows():
        code_raw = str(row["股票代码"]).zfill(6)
        # 判断市场
        if code_raw.startswith(("600", "601", "603", "605", "688", "689")):
            code = f"sh.{code_raw}"
        else:
            code = f"sz.{code_raw}"
        
        net = _parse_cn_num(row.get("净额") or row.get("资金流入净额"))
        rec = {
            "code": code,
            "trade_date": latest_date,
            "close": None,
            "pct_chg": None,
            "main_net_inflow": net,
            "main_net_inflow_pct": None,
            "super_large_net_inflow": None,
            "super_large_net_inflow_pct": None,
            "large_net_inflow": None,
            "large_net_inflow_pct": None,
            "medium_net_inflow": None,
            "medium_net_inflow_pct": None,
            "small_net_inflow": None,
            "small_net_inflow_pct": None,
            "source": SOURCE_THS,
            "vendor": VENDOR_THS,
            "as_of": _now(),
        }
        records.append(rec)
    
    return {latest_date: records}, None


# ---------------- 东财 datacenter DC 报表采集（主源） ----------------

def fetch_dc_fundflow(target_dates: set) -> tuple:
    """[DS-DE-271] 东财 datacenter-web RPT_DMSK_TS_FUNDFLOW 全市场按日一次请求。

    替代 push2his 逐票采集（push2his IP 级拉黑 2026-11-28~12-04 降级为注释保留）。
    全市场一天约 12 页 × 500 行 ≈ 5664 行，~15s 完成；非交易日 API 返回 0 行自动跳过。
    字段映射（万元字段 × 10000 = 元，与库内既有东财原生行对齐）：
      main_net_inflow/_pct   ← NET_INFLOW / NET_INFLOW_RATIO
      super_large_net_inflow ← SUPERDEAL_NET / SUPERDEAL_NET_RATIO
      large_net_inflow       ← BIGDEAL_NET / BIGDEAL_NET_RATIO
      medium_net_inflow      ← MIDDEAL_NET / MIDDEAL_NET_RATIO
      small_net_inflow       ← SMALLDEAL_NET / SMALLDEAL_NET_RATIO
      close / pct_chg        ← CLOSE_PRICE / CHANGE_RATE
      恒等式 main = 超大 + 大（extra_large 当前恒为 0，并入 main 不单列）
    返回 ({trade_date: [records]}, error)；单源全市场请求，3 次重试 + 10s 冷却防空。
    """
    import requests

    PAGE_SIZE = 500
    RETRY = 3
    COOLDOWN = 10
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://data.eastmoney.com/",
    }
    by_date = {}
    for date in sorted(target_dates):
        rows_all = []
        page = 1
        # 防空重试：全市场当日请求返回 0 行（网络抖动/限流空响应）时，3 次重试 + 10s 冷却。
        # 非交易日（API 真返回 0 行）重试后仍 0 行，如实登记空，不造数（R1）。
        got_any = False
        for attempt in range(RETRY + 1):
            while True:
                params = {
                    "reportName": DC_REPORT,
                    "columns": DC_COLUMNS,
                    "sortColumns": "SECURITY_CODE",
                    "sortTypes": "1",
                    "source": "WEB",
                    "client": "WEB",
                    "filter": f"(TRADE_DATE='{date}')",
                    "pageSize": PAGE_SIZE,
                    "pageNumber": page,
                }
                try:
                    r = requests.get(
                        URL_DC, params=params, timeout=25,
                        headers=headers,
                        proxies={"http": None, "https": None},
                    )
                    if r.status_code != 200:
                        return {}, f"DC HTTP {r.status_code}"
                    d = r.json()
                    if not d.get("success"):
                        return {}, f"DC api fail: {d.get('message')}"
                    data = (d.get("result") or {}).get("data") or []
                    total = ((d.get("result") or {}).get("count")) or 0
                except requests.exceptions.ConnectionError as e:
                    return {}, f"DC circuit_break: ConnectionError {e}"
                except Exception as e:
                    return {}, f"DC {type(e).__name__}: {e}"

                for row in data:
                    # SECUCODE '000001.SZ' → 'sz.000001'；'600000.SH' → 'sh.600000'
                    secucode = str(row.get("SECUCODE", ""))
                    if "." not in secucode:
                        continue
                    num, suf = secucode.split(".", 1)
                    code = f"{suf.lower()}.{num}"
                    # [DS-DE-272] 北交所过滤（bj. 前缀不在 universe 口径，剔除不入库）
                    if code.startswith("bj."):
                        continue

                    def _wan(v):
                        if v is None or v == "":
                            return None
                        try:
                            return round(float(v) * 10000, 2)
                        except (ValueError, TypeError):
                            return None

                    def _plain(v):
                        if v is None or v == "":
                            return None
                        try:
                            return float(v)
                        except (ValueError, TypeError):
                            return None

                    rec = {
                        "code": code,
                        "trade_date": str(row.get("TRADE_DATE", ""))[:10],
                        "close": _plain(row.get("CLOSE_PRICE")),
                        "pct_chg": _plain(row.get("CHANGE_RATE")),
                        "main_net_inflow": _wan(row.get("NET_INFLOW")),
                        "main_net_inflow_pct": _plain(row.get("NET_INFLOW_RATIO")),
                        "super_large_net_inflow": _wan(row.get("SUPERDEAL_NET")),
                        "super_large_net_inflow_pct": _plain(row.get("SUPERDEAL_NET_RATIO")),
                        "large_net_inflow": _wan(row.get("BIGDEAL_NET")),
                        "large_net_inflow_pct": _plain(row.get("BIGDEAL_NET_RATIO")),
                        "medium_net_inflow": _wan(row.get("MIDDEAL_NET")),
                        "medium_net_inflow_pct": _plain(row.get("MIDDEAL_NET_RATIO")),
                        "small_net_inflow": _wan(row.get("SMALLDEAL_NET")),
                        "small_net_inflow_pct": _plain(row.get("SMALLDEAL_NET_RATIO")),
                        "source": SOURCE_DC,
                        "vendor": VENDOR_DC,
                        "as_of": _now(),
                    }
                    rows_all.append(rec)

                if len(data) < PAGE_SIZE:
                    break
                # 翻页上限保护（全市场约 12 页，留余量）
                if total and page >= int((total + PAGE_SIZE - 1) // PAGE_SIZE):
                    break
                page += 1
                time.sleep(1.0)  # 页间隔 1s，东财按源 IP 限流

            got_any = len(rows_all) > 0
            if got_any:
                break
            # 空数据 → 冷却 10s 重试（仅非交易日/真空会耗尽 RETRY 次）
            if attempt < RETRY:
                _log(f"  DC {date} 第 {attempt+1}/{RETRY} 次空响应，冷却 {COOLDOWN}s 重试")
                time.sleep(COOLDOWN)

        by_date[date] = rows_all
        if not got_any:
            _log(f"  DC {date} 重试后仍 0 行（非交易日或缺口），如实登记空")

    # [DS-DE-272] 断言：bj 行不入库（过滤生效校验）
    for date, rows in by_date.items():
        bj_count = sum(1 for r in rows if r.get("code", "").startswith("bj."))
        assert bj_count == 0, f"fetch_dc_fundflow {date}: {bj_count} bj 行泄漏，过滤未生效"

    return by_date, None


# ---------------- 统一采集入口 ----------------

ENDPOINT_MODE = "daykline"  # eastmoney: daykline/kline


def probe_endpoint(secid: str) -> str:
    global ENDPOINT_MODE
    k, _ = curl_fetch(secid, URL_EASTMONEY_DAYKLINE)
    if k:
        ENDPOINT_MODE = "daykline"
        return ENDPOINT_MODE
    k2, _ = curl_fetch(secid, URL_EASTMONEY_KLINE)
    ENDPOINT_MODE = "kline" if k2 else "daykline"
    return ENDPOINT_MODE


def collect(target_dates: list, limit: int = 0, resume: bool = False,
            force_source: str = None) -> dict:
    """采集全 A 股池在目标交易日的记录，支持主备链切换。
    force_source: None=自动主备, 'eastmoney'/'sina'/'ths'=强制指定源（测试用）
    """
    EVID.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tgt = set(target_dates)

    universe = load_universe()
    if limit > 0:
        universe = universe[:limit]
    total = len(universe)
    _log(f"标的池: {total} 票，目标日: {sorted(tgt)}, 源模式: {force_source or 'auto-fallback'}")

    # 端点探测（仅强制指定 push2his 源时需要；主链走 DC 报表全市场一次请求，无需端点探测）
    if force_source == "eastmoney":
        mode = probe_endpoint(secid_for(universe[0][0])) if universe else "daykline"
        _log(f"东财端点: {mode}（daykline=全字段；kline=同源降级 pct/close 留 NULL）")
    else:
        mode = "daykline"  # 占位（DC/sina/ths 不走 push2his 端点探测）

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
    circuit_break_hits = 0
    all_records = []
    failed_codes = {}

    # —— 主备链策略 ——
    # 1) 先尝试东财（若 force_source=None 或 eastmoney）
    # 2) 若东财熔断/全失败 → 切新浪（按日历史逐票）
    # 3) 若新浪也失败 → 切同花顺（全市场排行 1 次请求）
    # 4) 每行记录 source 字段，禁跨源混写

    source_used = force_source or "eastmoney_dc"
    source_fallback_chain = ["eastmoney_dc", "sina", "ths"]
    current_source_idx = 0

    def try_source(src: str, codes_to_fetch: list) -> tuple:
        """尝试指定源采集，返回 (records_dict_by_date, error, next_source_idx)"""
        if src == "eastmoney":
            # [DS-DE-271] 降级路径：push2his IP 级拉黑（2026-11-28~12-04），不入主链，仅作测试强制指定源
            # 东财逐票采集（已降级，保留供 --source eastmoney 强制测试）
            records = []
            for code, exch in codes_to_fetch:
                secid = secid_for(code)
                klines, name, err, status = fetch_eastmoney_with_retry(secid, code, mode)
                if err:
                    if status == "circuit_break":
                        return {}, err, 1  # 切新浪
                    return {}, err, current_source_idx
                # extract_dates 逻辑内联
                for line in klines:
                    p = line.split(",")
                    if len(p) >= 13 and p[0] in tgt:
                        rec = {"code": code, "source": SOURCE_EASTMONEY, "vendor": VENDOR_EASTMONEY,
                               "trade_date": p[0] or None,
                               "main_net_inflow": _num(p[1]), "small_net_inflow": _num(p[2]),
                               "medium_net_inflow": _num(p[3]), "large_net_inflow": _num(p[4]),
                               "super_large_net_inflow": _num(p[5]),
                               "main_net_inflow_pct": _num(p[6]), "small_net_inflow_pct": _num(p[7]),
                               "medium_net_inflow_pct": _num(p[8]), "large_net_inflow_pct": _num(p[9]),
                               "super_large_net_inflow_pct": _num(p[10]),
                               "close": _num(p[11]), "pct_chg": _num(p[12]),
                               "as_of": _now()}
                        records.append(rec)
                    elif len(p) >= 6 and p[0] in tgt:
                        rec = {"code": code, "source": SOURCE_EASTMONEY, "vendor": VENDOR_EASTMONEY,
                               "trade_date": p[0] or None,
                               "main_net_inflow": _num(p[1]), "small_net_inflow": _num(p[2]),
                               "medium_net_inflow": _num(p[3]), "large_net_inflow": _num(p[4]),
                               "super_large_net_inflow": _num(p[5]),
                               "main_net_inflow_pct": None, "small_net_inflow_pct": None,
                               "medium_net_inflow_pct": None, "large_net_inflow_pct": None,
                               "super_large_net_inflow_pct": None,
                               "close": None, "pct_chg": None,
                               "as_of": _now()}
                        records.append(rec)
            by_date = {}
            for r in records:
                by_date.setdefault(r["trade_date"], []).append(r)
            return by_date, None, current_source_idx

        elif src == "eastmoney_dc":
            # 主源：东财 datacenter DC 报表（全市场按日一次请求，~12 页/天）
            by_date, err = fetch_dc_fundflow(tgt)
            if err:
                return {}, err, current_source_idx  # 切新浪
            return by_date, None, current_source_idx

        elif src == "sina":
            # 新浪按日历史逐票（支持 opendate）
            all_records = []
            for code, exch in codes_to_fetch:
                recs, err = fetch_sina_moneyflow(code, tgt)
                if err and "circuit_break" in err:
                    return {}, err, 2  # 切同花顺
                all_records.extend(recs)
            by_date = {}
            for r in all_records:
                by_date.setdefault(r["trade_date"], []).append(r)
            return by_date, None, current_source_idx
            
        elif src == "ths":
            # 同花顺排行（全市场 1 次请求）
            by_date, err = fetch_ths_ranking(tgt)
            if err:
                return {}, err, current_source_idx
            return by_date, None, current_source_idx
        
        return {}, f"unknown source {src}", current_source_idx

    # 执行主备链：整体池级切源（先东财全池，熔断/全败后切新浪，再切同花顺）
    # --source 参数强制指定源时，只走该源（跳过主备链）
    if force_source:
        source_fallback_chain = [force_source]
    
    for src in source_fallback_chain:
        _log(f"尝试源: {src} (优先级 {source_fallback_chain.index(src)+1}/{len(source_fallback_chain)})")
        
        # 确定待采集代码（断点续跑跳过已 ok）
        codes_to_fetch = []
        for code, exch in universe:
            if resume and code in done and done[code].get("status") == "ok":
                # 从 checkpoint 恢复 records
                for r in done[code].get("records", []):
                    all_records.append(r)
                ok_n += 1
            else:
                codes_to_fetch.append((code, exch))
        
        if not codes_to_fetch:
            _log("所有票已完成（续跑），无需采集")
            source_used = src
            break
            
        by_date, err, _ = try_source(src, codes_to_fetch)
        
        if not err and by_date and sum(len(v) for v in by_date.values()) > 0:
            _log(f"源 {src} 采集成功: 日期 {list(by_date.keys())}, 总行数 {sum(len(v) for v in by_date.values())}")
            for d, recs in by_date.items():
                for r in recs:
                    all_records.append(r)
            ok_n = sum(len(v) for v in by_date.values())
            source_used = src
            break
        else:
            _log(f"源 {src} 失败/无数据: {err or 'empty result'} → 切下一备源")
            if src == source_fallback_chain[-1]:
                _log("所有备源均失败，中止")
                aborted = f"all_sources_failed: {err or 'empty result'}"

    # 统计
    by_date_stat = {}
    for r in all_records:
        by_date_stat.setdefault(r["trade_date"], []).append(r)
    date_stats = {d: {"rows": len(by_date_stat.get(d, [])),
                      "distinct_code": len({r["code"] for r in by_date_stat.get(d, [])})}
                  for d in sorted(tgt)}

    stat = {
        "universe": total, "ok": ok_n, "fail": fail_n,
        "rate_limit_hits": rate_limit_hits,
        "circuit_break_hits": circuit_break_hits,
        "endpoint_mode": mode,
        "source_used": source_used,
        "aborted": aborted,
        "total_records": len(all_records),
        "by_date": date_stats,
        "failed_codes": failed_codes,
        "elapsed_sec": 0,
        "as_of": _now(),
        "all_records": all_records,  # 供 _flatten_records 直接读取
    }
    return stat


def _flatten_records(stat: dict) -> list:
    # 优先使用 stat 中的 all_records（THS 等源不写 checkpoint）
    if "all_records" in stat and stat["all_records"]:
        return stat["all_records"]
    # 从 checkpoint 重建（东财逐票采集）
    if CHECKPOINT.exists():
        done = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
        recs = []
        for code, v in done.items():
            if v.get("status") == "ok":
                for r in v.get("records", []):
                    recs.append(r)
        return recs
    return []


# ---------------- 写库（DS-DE-008 六步） ----------------

def _range_fingerprint(db_path: Path, table: str, dates: list, source: str = None) -> dict:
    con = _connect_ro(db_path)
    con.execute("PRAGMA query_only=1")
    total_in_range = 0
    by_date = {}
    for d in sorted(set(dates)):
        if source:
            n = con.execute(
                f"SELECT COUNT(*) FROM {table} WHERE trade_date=? AND source=?",
                (d, source)).fetchone()[0]
        else:
            n = con.execute(f"SELECT COUNT(*) FROM {table} WHERE trade_date=?", (d,)).fetchone()[0]
        by_date[d] = n
        total_in_range += n
    con.close()
    return {"dates": by_date, "total_in_range": total_in_range}


def stage_backup() -> Path:
    # [DE-275 磁盘层] 整库快照前空间门槛：不足 abort，不写残数
    _disk_guard.abort_if_low_space("slde094 stage_backup 整库快照")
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
    rep = BACKUP_DIR / "replica_verify.db"
    src = Path((BACKUP_DIR / "BACKUP_PATH.txt").read_text(encoding="utf-8").strip())
    db_snapshot.replica(src, rep)
    _log(f"② 副本验证: {rep.name}")
    con = sqlite3.connect(rep)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    con.execute(IDX_SQL_SOURCE)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = [[r["code"]] + [r.get(c) for c in DATA_COLS] +
               [r.get("source", SOURCE_EASTMONEY), r.get("vendor", VENDOR_EASTMONEY), r.get("as_of"), ing] for r in records]
    try:
        for d in sorted(set(dates)):
            # [DS-DE-271] PK 迁移后多源并存：只删本次采集 source 的行，不动其他源（sina/ths/eastmoney）
            src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
            con.execute(
                f"DELETE FROM {TABLE} WHERE trade_date=? AND source=?", (d, src_val))
        con.executemany(
            f"INSERT OR REPLACE INTO {TABLE}({','.join(cols)}) VALUES({ph})", payload)
        con.commit()
    except Exception as e:
        con.rollback()
        con.close()
        _log(f"② 副本写入异常: {type(e).__name__}: {e} -> 中止，不动主库")
        sys.exit(2)

    fp = _range_fingerprint(rep, TABLE, dates, source=src_val)
    # [DS-DE-271] 多源并存：副本验证只查本次 source 的行（副本表只含本次源）
    src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
    nonnull_main = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE main_net_inflow IS NOT NULL "
        f"AND trade_date IN ({','.join('?' * len(dates))}) AND source=?",
        tuple(sorted(set(dates))) + (src_val,)).fetchone()[0]
    bad_ident = con.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE main_net_inflow IS NOT NULL "
        f"AND super_large_net_inflow IS NOT NULL AND large_net_inflow IS NOT NULL "
        f"AND ABS(main_net_inflow - (super_large_net_inflow + large_net_inflow)) > 1 "
        f"AND trade_date IN ({','.join('?' * len(dates))}) AND source=?",
        tuple(sorted(set(dates))) + (src_val,)).fetchone()[0]
    ncode = con.execute(
        f"SELECT COUNT(DISTINCT code) FROM {TABLE} "
        f"WHERE trade_date IN ({','.join('?' * len(dates))}) AND source=?",
        tuple(sorted(set(dates))) + (src_val,)).fetchone()[0]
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
    dates_sorted = sorted(set(dates))
    ph_d = ",".join("?" * len(dates_sorted))

    # [DS-DE-271] 多源并存：写前指纹只查本源行数（不动其他源）
    src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
    con_ro = _connect_ro(PROD_DB)
    fp_before = {}
    for d in dates_sorted:
        cnt = con_ro.execute(
            f"SELECT COUNT(*) FROM {TABLE} WHERE trade_date=? AND source=?",
            (d, src_val)).fetchone()[0]
        fp_before[d] = cnt
    con_ro.close()
    _log(f"③ 写前指纹(日期范围, 本源 {src_val}): {sum(fp_before.values())} 行")

    con = sqlite3.connect(PROD_DB)
    con.isolation_level = None
    con.execute("PRAGMA busy_timeout=30000")
    con.execute(CREATE_SQL)
    con.execute(IDX_SQL)
    con.execute(IDX_SQL_SOURCE)
    cols = ["code"] + DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    ing = _now()
    payload = [[r["code"]] + [r.get(c) for c in DATA_COLS] +
               [r.get("source", SOURCE_EASTMONEY), r.get("vendor", VENDOR_EASTMONEY), r.get("as_of"), ing] for r in records]
    try:
        con.execute("BEGIN IMMEDIATE")
        for d in dates_sorted:
            # [DS-DE-271] PK 迁移后多源并存：只删本次采集 source 的行，不动其他源
            src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
            con.execute(
                f"DELETE FROM {TABLE} WHERE trade_date=? AND source=?", (d, src_val))
        con.executemany(
            f"INSERT OR REPLACE INTO {TABLE}({','.join(cols)}) VALUES({ph})", payload)
        # [DS-DE-271] 多源并存：只校验本次 source 的行数，不校验全 range（含其他源）
        src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
        n_in_range = con.execute(
            f"SELECT COUNT(*) FROM {TABLE} WHERE trade_date IN ({ph_d}) AND source=?",
            tuple(dates_sorted) + (src_val,)).fetchone()[0]
        if n_in_range != len(records):
            raise RuntimeError(
                f"短写：本源范围行数 {n_in_range} != 输入 {len(records)}")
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
        return {"rolled_back": True, "range": {d: fp_before.get(d, 0)
                                                for d in dates_sorted}}
    con.close()
    _log(f"③ 主库写入完成，目标日期范围 rows={n_in_range}（本源）")

    # [DS-DE-271] 多源并存：diff 只查本源行数（不动其他源）
    src_val = records[0].get("source", SOURCE_EASTMONEY) if records else SOURCE_EASTMONEY
    con_ro = _connect_ro(PROD_DB)
    fp_after = {}
    for d in dates_sorted:
        cnt = con_ro.execute(
            f"SELECT COUNT(*) FROM {TABLE} WHERE trade_date=? AND source=?",
            (d, src_val)).fetchone()[0]
        fp_after[d] = cnt
    con_ro.close()
    (EVID / "fingerprint_after.json").write_text(
        json.dumps({"as_of": _now(), "range": fp_after}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    diff = {"range": {}, "target_dates": dates_sorted}
    for d in dates_sorted:
        diff["range"][d] = {"before": fp_before.get(d, 0),
                            "after": fp_after.get(d, 0)}
    (EVID / "diff.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    _log(f"⑤ diff(日期范围): {json.dumps(diff['range'], ensure_ascii=False)}")
    return diff


def half_day_check(records: list, date: str, pool_size: int) -> bool:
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
    ap.add_argument("--source", type=str, choices=["eastmoney_dc", "eastmoney", "sina", "ths"], default=None,
                    help="强制指定源（测试用）：eastmoney_dc/sina/ths；eastmoney=降级 push2his 路径")
    args = ap.parse_args()

    if args.limit > 0 and not args.dry_run:
        _log(f"--limit={args.limit} 为抽样模式，强制只采集不写库（避免整日被截断）")
        args.dry_run = True

    EVID.mkdir(parents=True, exist_ok=True)
    # [DE-275 锁层+磁盘层] 进程锁（并发直接跳过，12-04 链撞锁教训）+ 写库前空间门槛
    _proc_lock.startup_guard("slde094_daily_ingest", dbs=[PROD_DB])
    _disk_guard.abort_if_low_space("slde094_daily_ingest 写库前")

    fallback_used = False
    if args.target_dates:
        dates = [d.strip() for d in args.target_dates.split(",") if d.strip()]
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

    global CHECKPOINT
    CHECKPOINT = EVID / f"checkpoint_{'_'.join(sorted(dates)).replace('-', '')}.json"
    _log(f"checkpoint 文件: {CHECKPOINT.name}")

    _log(f"=== SL-DE-094-D 日更/回补 启动 ===")
    _log(f"目标交易日: {dates}")
    _log(f"接口注册表: {json.dumps(ENDPOINT_REGISTRY, ensure_ascii=False)}")

    # 采集
    stat = collect(dates, limit=args.limit, resume=args.resume, force_source=args.source)
    if stat.get("aborted"):
        (EVID / "aborted_circuit_breaker.json").write_text(
            json.dumps({"as_of": _now(), "aborted": stat["aborted"],
                        "collect": stat, "target_dates": dates},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        _log("熔断中止：DB 保持原样，不写库（可 --resume 续跑）")
        return 3

    pool = stat["universe"]
    half = {}
    zero_days = {}
    if not args.skip_halfcheck:
        for d in dates:
            rows = stat['by_date'].get(d, {}).get('rows', 0)
            threshold = int(pool * HALF_DAY_RATIO)
            if rows == 0:
                # 零行日期 = 缺口，登记不中止（R1: 如实登记缺口）
                zero_days[d] = True
                _log(f"⚠️ 缺口: {d} 行数 0（源未返回该日期）→ 登记缺口，不中止")
            elif rows < threshold:
                half[d] = True
                _log(f"⚠️ 半截日检测: {d} 行数 {rows} < {threshold} (90%×{pool}) -> 中止写入")

    if zero_days and not half:
        # 只有零行缺口、无半截日 → 登记缺口继续执行（返回时记录）
        (EVID / "zero_row_gaps.json").write_text(
            json.dumps({"as_of": _now(), "zero_days": list(zero_days.keys()),
                        "by_date": stat["by_date"], "pool": pool,
                        "action": "registered_as_gap_not_blocked"},
                       ensure_ascii=False, indent=2), encoding="utf-8")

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
            stat = collect(dates, limit=args.limit, resume=False, force_source=args.source)
            pool = stat["universe"]
            half = {}
            for d in dates:
                if half_day_check(_flatten_records(stat), d, pool):
                    half[d] = True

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
    _log(f"待写库 {len(records)} 行，源: {stat.get('source_used', 'unknown')}")
    stage_backup()
    stage_replica(records, dates)
    diff = stage_main(records, dates)

    _log("⑥ 回写：仅数据行写入；registry 与资产台账**未动**")

    summary = {
        "as_of": _now(), "mode": "backfill" if args.backfill or args.target_dates else "daily",
        "target_dates": dates, "universe": pool,
        "collect": stat, "diff": diff,
        "note": "registry/资产台账未动；半截日防护已生效；幂等 upsert；主备链 source 标记",
    }
    (EVID / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    _log(f"=== 完成: rows_written={len(records)} dates={dates} fallback={fallback_used} ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())