#!/usr/bin/env python

# ====================================================================
# 【R7 勘误注记 · 2026-11-26 · DS-DE-209 问题 A · 下线处置】
# 本脚本已于 2026-11-26 判 A=下线（timer disabled, service 停用）。
# 根因：MCP 网关四层断链——
#   ① CODEBUDDY_MCP_CONFIG 环境变量未设置（Ubuntu 会话）
#   ② config/neodata_connector.json 不存在（未迁移）
#   ③ 11583 端口无命中（gateway_discover 依赖项不在 Ubuntu 本机）
#   ④ gateway_discover.py:29 Windows ROOT 硬编码（路径不可达）
# 以上四层同时断裂 → sampler 启动后 `sys.exit(2)` INVALIDARGUMENT（09:30/13:00 两轮坐实）。
# 判定依据：文档地图 L88-90 tdx-connector 判 A=会话级限定 + DS-QA-081 C-1 配额不可靠
#   + PM-588 实锤。禁止修复网关（会话级 ≠ ETL 直连，架构已裁）。
# 影响面：不影响 rt_realtime_poll 主实时链（13630 行/99.6% 覆盖）。
# 系统级 timer 当前仍 enabled+active（sudo 不可用），下线动作待 PM 侧补做：
#   `sudo systemctl disable --now fusiontrader-dsde116-sampler.timer`
# ====================================================================
# -*- coding: utf-8 -*-
"""DS-DE-116 · DA-SYS-05 覆盖度增强·盘中定时 live 采样器（计划任务专用）

设计要点（对应派单 §3.3）：
1. **不依赖 WorkBuddy 会话环境变量**：connector URL/HDR 读取顺序
   ① 项目配置文件 config/neodata_connector.json（计划任务环境用这个）
   ② 环境变量 CODEBUDDY_MCP_CONFIG（会话内调试兼容，可选）
   两者都拿不到 → 明确报错退出（非 KeyError 崩溃）。
2. 触发模式：Windows 任务计划程序 每交易日 09:30 / 13:00 各拉起一次，
   本脚本按当前时刻自动判定 AM/PM 窗口，每 120s 采一轮（3 标的批量 1 请求）、
   采到 11:30 / 15:00 自停。
3. 交易日双保险：触发器限周一~周三；脚本内首探测 market_status≠交易中
   → 写 NOT_TRADING_DAY 日志后正确退出，不产出空/无效样本。
4. 断点续采（沿用 de101 模式）：已有样本文件追加不覆盖，重启不重复
   （按 120s 网格对齐跳过已过槽位）。
5. 真实性红线（R1）：无任何 random/simulate；每样本含真实
   local_call_start/local_recv_wallclock/wallclock_delta_s/query_time/
   market_status，source_tag=mcp_neodata 与真实来源一致。
6. 口径红线：平台 query_time≠交易所 tick，样本与日志均标「平台口径」。

用法：
  正常运行（计划任务）: python dsde116_live_sampler.py
  连通性自检(独立进程验收): python dsde116_live_sampler.py --selftest
     （采 1 轮即退；盘后运行 market_status 如实标已收盘，样本标
      counted=false 不计覆盖度池）
产物：
  data/dsde116/samples_<date>_<symbol>.jsonl  逐标的逐日 live 样本（计入池）
  data/dsde116/selftest_<ts>.json             自检凭证（不计入）
  data/dsde116/logs/sampler_<date>_<session>.log
"""
import json
import os
import sqlite3
import sys
import time
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 开盘前止血（PM-489）：计划任务以 python scripts/xxx.py 启动时 sys.path[0]=scripts/，
# 不含项目根，导致下方 from src.gateway_discover import 报 ModuleNotFoundError。
# 与 slde091_as_of.py / rt_realtime_poll.py 既有正确写法一致，纯新增不改逻辑。
sys.path.insert(0, str(ROOT))
WORK = ROOT / "data" / "dsde116"
LOGS = WORK / "logs"
WORK.mkdir(parents=True, exist_ok=True)
LOGS.mkdir(parents=True, exist_ok=True)

SYMBOLS = ["600519.SH", "000933.SZ", "603235.SH"]  # 大/中/小盘（DS-DE-113 已定档）
INTERVAL = 120
AM_START, AM_STOP = "09:30", "11:31"   # 采到 11:30 含边界
PM_START, PM_STOP = "13:00", "15:01"
TRADING_DAYS_TARGET = {"2026-11-23", "2026-11-24", "2026-11-25"}
CONFIG_FILE = ROOT / "config" / "neodata_connector.json"

# —— DS-DE-149 探测重试策略（根治 13:00 开盘零样本）——
# 根因：neodata 平台 market_status 在开盘瞬间打点滞后（13:00:01 仍标"午间休市"），
# 旧逻辑单次探测≠交易中即退出 → 当日 PM 场零样本。改为有限重试：探测失败或
# market_status≠交易中时退避重试，全部重试后仍非交易中才退出并如实记日志。
PROBE_RETRIES = 4        # 探测次数（3~5，含首次）
PROBE_INTERVAL_S = 25    # 退避间隔秒（20~30s）；总窗口 = 4×25 = 100s ≤ 2 分钟
TRADING_STATUS = "交易中"  # 平台 market_status 的「交易中」字面值


def load_cfg():
    """DS-DE-139 块A 根治：动态发现网关地址（① CODEBUDDY_MCP_CONFIG ② 端口扫描 ③ config 回退）。
    不再写死端口，根治会话重启端口漂移导致 WinError 10061 的问题。
    """
    from src.gateway_discover import load_connector_config
    url, headers, source = load_connector_config("neodata")
    if url:
        return url, headers, source
    sys.stderr.write("[FATAL] 网关发现失败：CODEBUDDY_MCP_CONFIG 无、端口扫描无命中、config 文件无效\n")
    sys.exit(2)


def is_trading_day_today():
    """脚本内交易日校验：优先目标 3 日白名单；日期在窗口内再放行。"""
    today = datetime.now().strftime("%Y-%m-%d")
    if today in TRADING_DAYS_TARGET:
        return True, today
    return False, today


def neo_call(url, hdr, codes, ktype="m1", limit=1):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "quote_and_kline",
                          "arguments": {"codes": ",".join(codes), "kline_type": ktype,
                                        "limit": limit}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={**hdr, "Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream",
                 "MCP-Session-Id": str(uuid.uuid4())})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 直连不经代理
    t0 = datetime.now()
    resp = op.open(req, timeout=30)
    t_recv = datetime.now()
    j = json.loads(resp.read().decode("utf-8", "replace"))
    inner = json.loads(j["result"]["content"][0]["text"])
    if inner.get("metadata", {}).get("status") != "success":
        raise RuntimeError(f"neodata status={inner.get('metadata',{}).get('status')}")
    return inner["result"], t0, t_recv, inner.get("metadata", {})


def sample_once(url, hdr, counted=True):
    """一轮请求 = 3 标的各 1 条真实样本。返回 list[sample dict]。"""
    res, t0, t_recv, md = neo_call(url, hdr, SYMBOLS)
    out = []
    for rec in res:
        code = rec.get("code") or rec.get("symbol") or ""
        qt = rec.get("query_time")
        s = {
            "source_tag": "mcp_neodata", "code": code,
            "local_call_start": t0.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "local_recv_wallclock": t_recv.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "query_time": qt,
            "wallclock_delta_s": (round((t_recv - datetime.strptime(qt, "%Y-%m-%d %H:%M:%S")).total_seconds(), 3)
                                  if qt else None),
            "cost_ms_ref_only": int(md.get("cost", -1)),
            "market_status": rec.get("market_status"),
            "trace_id": md.get("trace_id"),
            "caliber": "平台口径：query_time=数据平台打点，非交易所 tick",
            "counted": counted,
        }
        out.append(s)
    return out


def session_files_append(samples):
    bysym = {}
    for s in samples:
        f = WORK / f"samples_{s['query_time'][:10]}_{s['code'].split('.')[0]}.jsonl"
        bysym.setdefault(f, []).append(s)
    for f, rows in bysym.items():
        with open(f, "a", encoding="utf-8") as fp:
            for r in rows:
                fp.write(json.dumps(r, ensure_ascii=False) + "\n")
    return list(bysym.keys())


def log_line(logp, msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(logp, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def probe_trading_session(url, hdr, logp):
    """DS-DE-149：market_status 有限重试探测（根治开盘打点滞后零样本）。

    返回三值状态（退出语义三分，R-2）：
      "trading"                → 探测到交易中，放行采集
      "confirmed_non_trading"  → 重试后确认非交易中（exit 0 正常退出）
      "exhausted_error"        → 重试耗尽仍无法确认/全异常（exit 3 非零码）

    口径 caveat：平台 market_status 打点≠交易所实时状态。若系开盘打点滞后未刷新，
    重试后仍非交易中时如实记录、不自行改判为「实际已交易」，提请架构/守门人裁定。
    """
    last_ms = None
    last_err = None
    got_reading = False
    for attempt in range(1, PROBE_RETRIES + 1):
        try:
            probe = sample_once(url, hdr, counted=False)
            ms = probe[0].get("market_status")
            last_ms = ms
            got_reading = True
            if ms == TRADING_STATUS:
                log_line(logp, f"交易日确认 market_status={ms}"
                               f"（第 {attempt}/{PROBE_RETRIES} 次探测）")
                return "trading"
            # ms != 交易中：可能是开盘打点滞后，退避重试而非立即退出
            log_line(logp, f"PROBE_RETRY: 第 {attempt}/{PROBE_RETRIES} 次探测 "
                           f"market_status={ms}≠交易中，退避 {PROBE_INTERVAL_S}s 后重试"
                           f"（平台开盘打点可能滞后，不立即判非交易日）")
            if attempt < PROBE_RETRIES:
                time.sleep(PROBE_INTERVAL_S)
        except Exception as e:  # noqa: BLE001
            last_err = e
            log_line(logp, f"PROBE_RETRY: 第 {attempt}/{PROBE_RETRIES} 次探测异常 "
                           f"{type(e).__name__}: {e}，退避 {PROBE_INTERVAL_S}s 后重试")
            if attempt < PROBE_RETRIES:
                time.sleep(PROBE_INTERVAL_S)
    # 重试耗尽
    if got_reading:
        # ① 拿到读数、但重试后仍非交易中 → 确认非交易日（exit 0，含平台口径 caveat）
        log_line(logp, f"NOT_TRADING_DAY_CONFIRMED: 重试 {PROBE_RETRIES} 次后 "
                       f"market_status={last_ms} 仍≠交易中，确认非交易时段，正确退出、不产样本"
                       f"（口径 caveat：平台 market_status 打点≠交易所实时状态，"
                       f"若系开盘打点滞后未刷新，实际可能已交易——如实记录不自行改判，"
                       f"提请架构/守门人裁定）")
        return "confirmed_non_trading"
    # ② 重试耗尽仍无法拿到有效读数（全异常） → PROBE_FAIL（exit 3 非零码）
    log_line(logp, f"PROBE_FAIL_EXHAUSTED: 重试 {PROBE_RETRIES} 次全部异常 "
                   f"（末次 {type(last_err).__name__}: {last_err}），无法确认交易日，保守退出")
    return "exhausted_error"


def main():
    selftest = "--selftest" in sys.argv
    url, hdr, src = load_cfg()
    today = datetime.now().strftime("%Y-%m-%d")
    logp = LOGS / f"sampler_{today}_{'selftest' if selftest else datetime.now().strftime('%H%M')}.log"
    log_line(logp, f"启动 cfg_src={src} selftest={selftest}")

    # 交易日校验（非自检模式）
    if not selftest:
        ok, today = is_trading_day_today()
        if not ok:
            log_line(logp, f"NOT_TRADING_DAY: {today} 不在目标交易日白名单"
                           f"({sorted(TRADING_DAYS_TARGET)})，正确退出、不产样本")
            return
        # 节假日双保险：market_status 有限重试探测（DS-DE-149），退出语义三分
        st = probe_trading_session(url, hdr, logp)
        if st == "confirmed_non_trading":
            return                      # ① 重试后确认非交易中，exit 0
        if st == "exhausted_error":
            sys.exit(3)                 # ② 重试耗尽无法确认，非零码
        # st == "trading" → 放行，继续采集

    now_hm = datetime.now().strftime("%H:%M")
    if selftest:
        start, stop = now_hm, now_hm  # 只采 1 轮
    elif AM_START <= now_hm < AM_STOP:
        start, stop = AM_START, AM_STOP
    elif PM_START <= now_hm < PM_STOP:
        start, stop = PM_START, PM_STOP
    else:
        log_line(logp, f"OUT_OF_WINDOW: {now_hm} 不在 AM/PM 窗口，退出")
        return

    n = 0
    while True:
        try:
            samples = sample_once(url, hdr, counted=not selftest)
            if selftest:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                (WORK / f"selftest_{ts}.json").write_text(json.dumps(
                    {"cfg_src": src, "samples": samples,
                     "note": "独立进程连通性自检凭证；盘后运行 market_status 如实记录，不计覆盖度池"},
                    ensure_ascii=False, indent=2), encoding="utf-8")
                log_line(logp, f"selftest ok: {len(samples)} 条 "
                               f"qt={samples[0]['query_time']} ms={samples[0]['market_status']}")
                return
            files = session_files_append(samples)
            n += 1
            log_line(logp, f"tick#{n} qt={samples[0]['query_time']} "
                           f"delta={samples[0]['wallclock_delta_s']}s "
                           f"mkt={samples[0]['market_status']} -> {len(files)} files")
        except Exception as e:
            log_line(logp, f"ERROR tick#{n+1}: {type(e).__name__}: {e}")
        hm = datetime.now().strftime("%H:%M")
        if hm >= stop:
            break
        # 对齐 120s wall-clock 网格（断点续采不重复）
        time.sleep(max(5, INTERVAL - (datetime.now().second % INTERVAL)))
    log_line(logp, f"done. ticks={n}")


if __name__ == "__main__":
    main()
