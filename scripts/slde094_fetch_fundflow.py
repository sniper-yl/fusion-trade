#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094 · DA-STR-08 东财历史资金流采集（策略线·数据工程）。

数据源：东财个股资金流日kline 端点 push2his.eastmoney.com（= akshare
        stock_individual_fund_flow 底层同一 URL，PM-459 已证可达）。
        东财单源，source=eastmoney，vendor=eastmoney。
覆盖：全市场沪深 A 股（stock_meta status=1 + exchange in (sh,sz) + A 股前缀，不含北交所 P1-3）。
历史段：逐票采集接口返回的全部历史（接口上限，实测约 120 交易日，如实登记）。
字段：接口返回的全部 13 个有效字段（日期/收盘价/涨跌幅 + 主力/超大/大/中/小 净额与净占比），
      如实采集不裁剪；缺值置 NULL 不填充（R1）。

⚠️ 网络关键（两次实测卡死教训）：
  1) 东财 push2his.eastmoney.com 必须直连。本环境 HTTP_PROXY/HTTPS_PROXY 走本地代理会使
     requests 失败（http=000），故 import 前清空全部代理环境变量 + NO_PROXY='*'。
  2) akshare 高层函数 stock_individual_fund_flow 内部 requests.get **无 timeout**，单票连接
     挂起会无限等待、卡死整个采集（socket.setdefaulttimeout 不足以可靠中断）。故本脚本
     **绕过 akshare 高层函数、直接 requests 调同一端点并强制 timeout=REQ_TIMEOUT**。

用法:
  python scripts/slde094_fetch_fundflow.py                # 全量采集（断点续跑）
  python scripts/slde094_fetch_fundflow.py --resume       # 显式续跑
  python scripts/slde094_fetch_fundflow.py --limit 5      # 抽样试跑（前 5 票）
"""
import argparse
import datetime
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

# —— 关键：清空代理，强制直连（必须在 import requests 之前）——
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

import requests  # noqa: E402

# [DE-275 三层防护] 网络/磁盘/锁公共模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net_guard   # noqa: E402
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
OUT_DIR = ROOT / "data" / "slde094"
RAW_DIR = OUT_DIR / "raw"
CHECKPOINT = OUT_DIR / "checkpoint.json"
RUN_LOG = OUT_DIR / "run_log.txt"

# 沪深 A 股前缀（不含北交所 8xx/4xx、不含退市）
A_PREFIX = ("600", "601", "603", "605", "688", "689",
            "000", "001", "002", "003", "300", "301", "302")
MARKET_MAP = {"sh": "1", "sz": "0"}  # 东财 secid 市场前缀

SLEEP_SEC = 1.0    # 限速：东财接口频率限制如实遵守、不暴力请求。1.0s/票（首轮 0.15s 跑 1.2h
                   # 后触发限流封禁，连续 29/30 票 RemoteDisconnected，故大幅降速）。
MAX_RETRY = 4      # 单票失败重试上限
REQ_TIMEOUT = (10, 15)  # [DE-275] 元组形态：连接 10s / 读取 15s（沿用本脚本更严读取帽）。
                        # akshare 内部 requests.get 无 timeout 会无限挂起，故绕过高层、
                        # 直连 requests 并强制显式超时。

# —— 限流熔断（降低封禁风险核心）——
CONSEC_FAIL_LIMIT = 8    # 连续失败达此数 → 判定限流/封禁，进入长冷却
COOLDOWN_BASE_S = 600.0  # 冷却基数 10 分钟
COOLDOWN_MAX_S = 3600.0  # 冷却上限 60 分钟
COOLDOWN_ROUNDS = 3      # 最多连续冷却 3 轮；仍大面积失败则停，如实登记覆盖率

# 东财个股资金流日kline 端点（= akshare stock_individual_fund_flow 底层同一 URL，PM-459 已证可达）
URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36"}
UT = "b2884a393a59ad64002292a3e90d46a5"


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    line = "[%s] %s" % (_now(), msg)
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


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


def load_universe():
    """从 stock_meta 取全市场沪深 A 股（status=1 + exchange in sh/sz + A 股前缀）。"""
    con = sqlite3.connect("file:%s?mode=ro" % PROD_DB.as_posix(), uri=True)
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


def fetch_one(code, exch):
    """采集单票，返回 (rows, error)。直连 requests 调东财端点（显式 timeout，防挂起）。

    klines 每行 15 个逗号分隔值（已从 akshare 源码 + 600000/600004 数据双重验证）：
      0日期 1主力净额 2小单净额 3中单净额 4大单净额 5超大单净额
      6主力占比 7小单占比 8中单占比 9大单占比 10超大单占比 11收盘价 12涨跌幅 13/14占位
    勾稽：主力=超大+大；主力+中+小≈0（净额）。
    """
    num = code.split(".")[-1] if "." in code else code
    mkt = MARKET_MAP.get(exch)
    if mkt is None:
        return [], "unsupported_exchange:%s" % exch
    # [DE-275 网络层] 端点级熔断冷却期 → 不再请求主源（本脚本东财单源无备源，记 failed 不造数）
    ep = "push2his.eastmoney.com:daykline_fetch"
    if _net_guard.breaker_open(ep):
        return [], "circuit_open:%s" % ep
    params = {
        "lmt": "0", "klt": "101", "secid": "%s.%s" % (mkt, num),
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
        "ut": UT, "_": str(int(time.time() * 1000)),
    }
    last_err = None
    for attempt in range(1, MAX_RETRY + 1):
        try:
            r = requests.get(URL, params=params, headers=HEADERS,
                             timeout=REQ_TIMEOUT)
            r.raise_for_status()
            data = r.json().get("data") or {}
            klines = data.get("klines") or []
            rows = []
            for line in klines:
                p = line.split(",")
                if len(p) < 13:
                    continue
                rec = {"code": code, "source": "eastmoney", "vendor": "eastmoney",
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
                rows.append(rec)
            _net_guard.record_ok(ep)
            return rows, None
        except Exception as e:  # noqa: BLE001
            last_err = "%s: %s" % (type(e).__name__, str(e)[:120])
            _net_guard.record_fail(ep)  # [DE-275] 逐请求失败入熔断窗口
            time.sleep(min(1.5 * attempt, 6.0))  # 指数退避后重试
    return [], "retry_exhausted(%d): %s" % (MAX_RETRY, last_err)


def write_jsonl(code, rows):
    safe = code.replace(".", "_")
    path = RAW_DIR / ("%s.jsonl" % safe)
    # [DE-275 磁盘层] 原子写：临时文件完整 → fsync → rename 覆盖（不写残数）
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    _disk_guard.atomic_write_text(path, body)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true", help="断点续跑（跳过已成功票）")
    ap.add_argument("--limit", type=int, default=0, help="抽样试跑：只跑前 N 票")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    # [DE-275 锁层+磁盘层] 进程锁 + 落盘前空间门槛（不足 abort，不写残数）
    _proc_lock.startup_guard("slde094_fetch_fundflow")
    _disk_guard.abort_if_low_space("slde094_fetch 落盘前")

    universe = load_universe()
    if args.limit > 0:
        universe = universe[:args.limit]
    total = len(universe)
    _log("=== SL-DE-094 采集启动 ===")
    _log("universe 沪深 A 股=%d 票（直连模式 NO_PROXY=*，限速 %.2fs/票）"
         % (total, SLEEP_SEC))

    # checkpoint：code -> status(ok/failed) + rows + error
    done = {}
    if args.resume and CHECKPOINT.exists():
        done = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
        _log("续跑：已 checkpoint %d 票" % len(done))

    ok_n = fail_n = 0
    row_total = 0
    t0 = time.time()
    consec_fail = 0        # 连续失败计数（成功清零）
    cooldown_round = 0     # 已连续冷却轮数
    for i, (code, exch) in enumerate(universe, 1):
        if args.resume and code in done and done[code].get("status") == "ok":
            row_total += done[code].get("rows", 0)
            ok_n += 1
            continue
        rows, err = fetch_one(code, exch)
        if err is None:
            write_jsonl(code, rows)
            done[code] = {"status": "ok", "rows": len(rows), "as_of": _now()}
            ok_n += 1
            row_total += len(rows)
            consec_fail = 0
            cooldown_round = 0
        else:
            done[code] = {"status": "failed", "rows": 0, "error": err,
                          "as_of": _now()}
            fail_n += 1
            # [DE-275 网络层] 端点熔断冷却中：继续逐票空转无意义，停轮如实登记覆盖率
            if err.startswith("circuit_open"):
                _log("端点熔断冷却中（%s），停止本轮采集（ok=%d fail=%d，"
                     "剩余票未请求，可 --resume 于熔断解除后续跑）" % (err, ok_n, fail_n))
                break
            consec_fail += 1
            # —— 限流熔断：连续失败达阈值 → 判定限流/封禁 → 长冷却（指数退避）——
            if consec_fail >= CONSEC_FAIL_LIMIT:
                cooldown_round += 1
                if cooldown_round > COOLDOWN_ROUNDS:
                    _log("限流熔断：连续 %d 轮冷却后仍大面积失败，判定接口限制未解除，"
                         "停止采集（已采 ok=%d fail=%d）。如实登记覆盖率，勿暴力重试。"
                         % (COOLDOWN_ROUNDS, ok_n, fail_n))
                    break
                cd = min(COOLDOWN_BASE_S * (2 ** (cooldown_round - 1)),
                         COOLDOWN_MAX_S)
                _log("限流熔断：连续 %d 票失败，判定限流/封禁 → 冷却 %.0fs（第 %d/%d 轮），"
                     "冷却后续跑当前票。"
                     % (consec_fail, cd, cooldown_round, COOLDOWN_ROUNDS))
                time.sleep(cd)
                consec_fail = 0
        if i % 25 == 0 or i == total:
            el = time.time() - t0
            rate = i / el if el > 0 else 0
            eta = (total - i) / rate if rate > 0 else 0
            _log("进度 %d/%d ok=%d fail=%d rows=%d (%.2f 票/s, ETA %.0fs)"
                 % (i, total, ok_n, fail_n, row_total, rate, eta))
            _disk_guard.atomic_write_json(CHECKPOINT, done)  # [DE-275] 原子写防半截 checkpoint
        time.sleep(SLEEP_SEC)

    _disk_guard.atomic_write_json(CHECKPOINT, done)  # [DE-275] 原子写防半截 checkpoint
    _log("=== 采集结束 ok=%d fail=%d 总行=%d 耗时=%.0fs ==="
         % (ok_n, fail_n, row_total, time.time() - t0))


if __name__ == "__main__":
    sys.exit(main())
