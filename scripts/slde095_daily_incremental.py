#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-095 · DA-STR-08 东财日增量试跑验证限流阈值（策略线·数据工程）。

数据源：东财个股资金流日kline 端点 push2his.eastmoney.com（= akshare
        stock_individual_fund_flow 底层同一 URL，PM-459 已证可达）。
        东财单源，source=eastmoney，vendor=eastmoney。
覆盖：全市场沪深 A 股（stock_meta status=1 + exchange in (sh,sz) + A 股前缀，不含北交所 P1-3）。
时间窗口：最近 1 个交易日（T 日收盘后跑 T 日数据，默认 stock_daily 最新 trade_date）。
字段：接口返回的全部有效字段，如实采集不裁剪；缺值置 NULL 不填充（R1）。
输出：data/slde095/ 下只读产物，**不写生产库**，不改 stock_l4_fund_flow_eastmoney，
      不改 data_source_registry。

用法:
  python scripts/slde095_daily_incremental.py              # 全市场跑一天
  python scripts/slde095_daily_incremental.py --limit 10   # 抽样试跑（前 10 票）
  python scripts/slde095_daily_incremental.py --resume     # 断点续跑（同一 run_id）
  python scripts/slde095_daily_incremental.py --target-date 2026-11-20  # 指定日期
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

ROOT = Path(__file__).resolve().parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
OUT_DIR = ROOT / "data" / "slde095"
RAW_DIR = OUT_DIR / "raw"

# 沪深 A 股前缀（不含北交所 8xx/4xx、不含退市）
A_PREFIX = ("600", "601", "603", "605", "688", "689",
            "000", "001", "002", "003", "300", "301", "302")
MARKET_MAP = {"sh": "1", "sz": "0"}  # 东财 secid 市场前缀

SLEEP_SEC = 1.0    # 限速：1.0s/票
MAX_RETRY = 3      # 单票失败重试上限（指数退避：2s, 4s, 8s）
REQ_TIMEOUT = 15   # 显式请求超时（秒）

# 东财个股资金流日kline 端点
URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36"}
UT = "b2884a393a59ad64002292a3e90d46a5"

# 12 个核心字段（验收指标用）
CORE_FIELDS = [
    "main_net_inflow", "super_large_net_inflow", "large_net_inflow",
    "medium_net_inflow", "small_net_inflow", "main_net_inflow_pct",
    "trade_amount", "close", "pct_chg", "trade_date", "as_of", "code"
]


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg):
    line = "[%s] %s" % (_now(), msg)
    print(line, flush=True)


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


def get_latest_trade_date():
    """从 stock_daily 获取最新交易日。"""
    con = sqlite3.connect("file:%s?mode=ro" % PROD_DB.as_posix(), uri=True)
    con.execute("PRAGMA query_only=1")
    r = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    con.close()
    return r[0] if r and r[0] else None


def fetch_one(code, exch, target_date):
    """采集单票单日数据，返回 (record_dict, error)。直连 requests 调东财端点（显式 timeout）。"""
    num = code.split(".")[-1] if "." in code else code
    mkt = MARKET_MAP.get(exch)
    if mkt is None:
        return None, "unsupported_exchange:%s" % exch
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
            for line in klines:
                p = line.split(",")
                if len(p) < 13:
                    continue
                if p[0] == target_date:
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
                    return rec, None
            return None, "no_data_for_target_date:%s" % target_date
        except Exception as e:  # noqa: BLE001
            last_err = "%s: %s" % (type(e).__name__, str(e)[:120])
            time.sleep(2 * attempt)  # 指数退避：2s, 4s, 8s
    return None, "retry_exhausted(%d): %s" % (MAX_RETRY, last_err)


def write_jsonl(run_id, records):
    """写入 raw jsonl（按 run_id 分文件）。"""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fn = RAW_DIR / ("daily_%s_%s.jsonl" % (run_id, datetime.date.today().isoformat()))
    with open(fn, "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return fn


def quality_check(records, target_date):
    """数据质量自检，返回 dict 结果。"""
    if not records:
        return {"pass": False, "reason": "no records"}
    total = len(records)
    # 1. 主力净流入恒等式：主力 ≈ 超大 + 大（误差 ≤ 1 元）
    ident_ok = 0
    for r in records:
        m = r.get("main_net_inflow")
        sl = r.get("super_large_net_inflow")
        l = r.get("large_net_inflow")
        if m is not None and sl is not None and l is not None:
            if abs(m - (sl + l)) <= 1.0:
                ident_ok += 1
    ident_rate = ident_ok / total if total else 0

    # 2. 字段完整性（12 核心字段非空率 ≥ 99.5%）
    field_ok = {}
    for f in CORE_FIELDS:
        non_null = sum(1 for r in records if r.get(f) is not None)
        field_ok[f] = non_null / total if total else 0

    # 3. as_of 准确性（落在合理时段 09:30~16:00 或收盘后 15:00~17:00）
    as_of_ok = 0
    for r in records:
        as_of = r.get("as_of")
        if as_of:
            try:
                dt = datetime.datetime.fromisoformat(as_of)
                h = dt.hour
                if 9 <= h <= 16:  # 交易时段或收盘后1小时内
                    as_of_ok += 1
            except Exception:
                pass
    as_of_rate = as_of_ok / total if total else 0

    return {
        "total_records": total,
        "identity_check_pass_rate": round(ident_rate, 4),
        "field_completeness": {k: round(v, 4) for k, v in field_ok.items()},
        "as_of_valid_rate": round(as_of_rate, 4),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="抽样试跑：只跑前 N 票")
    ap.add_argument("--resume", action="store_true", help="断点续跑（同一 run_id）")
    ap.add_argument("--run-id", type=str, default=None, help="指定 run_id（续跑时必需）")
    ap.add_argument("--target-date", type=str, default=None, help="目标交易日 YYYY-MM-DD（默认 stock_daily 最新）")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    target_date = args.target_date or get_latest_trade_date()
    if not target_date:
        _log("无法获取最新交易日，退出")
        return 1
    _log("=== SL-DE-095 日增量试跑 ===")
    _log("目标日期: %s" % target_date)

    universe = load_universe()
    if args.limit > 0:
        universe = universe[:args.limit]
    total = len(universe)
    _log("标的池: %d 票" % total)

    # run_id: 用于断点续跑
    run_id = args.run_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    progress_file = OUT_DIR / ("progress_%s.json" % run_id)
    failed_file = OUT_DIR / ("failed_codes_%s.json" % run_id)

    # 读取进度
    done = {}
    if args.resume and progress_file.exists():
        done = json.loads(progress_file.read_text(encoding="utf-8"))
        _log("续跑: 已完成 %d 票" % len(done))

    ok_records = []
    failed_codes = {}
    rate_limit_hits = 0
    latencies = []

    t0 = time.time()
    for i, (code, exch) in enumerate(universe, 1):
        if args.resume and code in done:
            ok_records.append(done[code])
            continue

        t1 = time.time()
        rec, err = fetch_one(code, exch, target_date)
        latency_ms = int((time.time() - t1) * 1000)
        latencies.append(latency_ms)

        if err:
            if "429" in err or "rate limit" in err.lower() or "too many" in err.lower():
                rate_limit_hits += 1
            failed_codes[code] = {"error": err, "as_of": _now()}
            if i % 100 == 0:
                _log("进度 %d/%d ok=%d fail=%d rate_limit=%d" % (i, total, len(ok_records), len(failed_codes), rate_limit_hits))
        else:
            ok_records.append(rec)
            done[code] = rec
            if i % 100 == 0:
                _log("进度 %d/%d ok=%d fail=%d rate_limit=%d avg_lat=%dms" %
                     (i, total, len(ok_records), len(failed_codes), rate_limit_hits,
                      sum(latencies) // len(latencies)))

        # 每 100 票落盘进度
        if i % 100 == 0 or i == total:
            progress_file.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
            failed_file.write_text(json.dumps(failed_codes, ensure_ascii=False, indent=0), encoding="utf-8")

        time.sleep(SLEEP_SEC)

    # 最终落盘
    progress_file.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
    failed_file.write_text(json.dumps(failed_codes, ensure_ascii=False, indent=0), encoding="utf-8")

    # 质量自检
    qc = quality_check(ok_records, target_date)

    # 汇总报告
    total_duration = int(time.time() - t0)
    avg_lat = sum(latencies) // len(latencies) if latencies else 0
    latencies.sort()
    p95_lat = latencies[int(len(latencies) * 0.95)] if latencies else 0

    as_of_list = [r.get("as_of") for r in ok_records if r.get("as_of")]
    as_of_min = min(as_of_list) if as_of_list else None
    as_of_max = max(as_of_list) if as_of_list else None

    report = {
        "run_id": run_id,
        "run_date": datetime.date.today().isoformat(),
        "target_date": target_date,
        "universe_count": total,
        "attempted": total,
        "success_count": len(ok_records),
        "failed_count": len(failed_codes),
        "failed_codes": list(failed_codes.keys())[:50],  # 只存前 50 个
        "rate_limit_hits": rate_limit_hits,
        "total_duration_sec": total_duration,
        "avg_latency_ms": avg_lat,
        "p95_latency_ms": p95_lat,
        "field_completeness": qc.get("field_completeness", {}),
        "identity_check_pass_rate": qc.get("identity_check_pass_rate", 0),
        "as_of_valid_rate": qc.get("as_of_valid_rate", 0),
        "as_of_range": {"min": as_of_min, "max": as_of_max},
    }

    # 判定
    verdict = "PASS"
    reasons = []
    if len(ok_records) / total < 0.90:
        verdict = "FAIL"
        reasons.append("成功率 < 90%")
    if rate_limit_hits > 500:
        verdict = "CONDITIONAL" if verdict == "PASS" else verdict
        reasons.append("限流触发 > 500 次")
    if avg_lat > 500:
        verdict = "CONDITIONAL" if verdict == "PASS" else verdict
        reasons.append("平均延迟 > 500ms")
    if p95_lat > 2000:
        reasons.append("P95 延迟 > 2000ms")
    for f, rate in qc.get("field_completeness", {}).items():
        if rate < 0.995:
            verdict = "CONDITIONAL" if verdict == "PASS" else verdict
            reasons.append("字段 %s 非空率 < 99.5%%" % f)
    if qc.get("identity_check_pass_rate", 0) < 0.995:
        verdict = "CONDITIONAL" if verdict == "PASS" else verdict
        reasons.append("主力净流入恒等式通过率 < 99.5%")
    if qc.get("as_of_valid_rate", 0) < 1.0:
        verdict = "CONDITIONAL" if verdict == "PASS" else verdict
        reasons.append("as_of 有异常值")

    report["verdict"] = verdict
    report["verdict_reason"] = "; ".join(reasons) if reasons else "全部指标达标"

    # 输出报告
    report_file = OUT_DIR / ("daily_incremental_report_%s.json" % run_id)
    report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 产出 verdict.md
    verdict_md = OUT_DIR / ("verdict_%s.md" % run_id)
    with open(verdict_md, "w", encoding="utf-8") as f:
        f.write("# SL-DE-095 日增量试跑结论\n\n")
        f.write("**Run ID**: %s  \n" % run_id)
        f.write("**目标日期**: %s  \n" % target_date)
        f.write("**执行时间**: %s  \n" % datetime.datetime.now().isoformat(timespec="seconds"))
        f.write("**结论**: **%s**  \n\n" % verdict)
        f.write("## 关键指标\n\n")
        f.write("| 指标 | 值 | 阈值 | 结果 |\n")
        f.write("|------|-----|------|------|\n")
        f.write("| 全市场成功率 | %.1f%% | ≥ 90%% | %s |\n" %
                (len(ok_records)/total*100, "✅" if len(ok_records)/total >= 0.9 else "❌"))
        f.write("| 限流触发次数 | %d | 记录/≤500 | %s |\n" %
                (rate_limit_hits, "✅" if rate_limit_hits <= 500 else "⚠️"))
        f.write("| 单票平均延迟 | %dms | ≤ 500ms | %s |\n" %
                (avg_lat, "✅" if avg_lat <= 500 else "⚠️"))
        f.write("| P95 延迟 | %dms | ≤ 2000ms | %s |\n" %
                (p95_lat, "✅" if p95_lat <= 2000 else "⚠️"))
        f.write("| 主力净流入恒等式通过率 | %.2f%% | ≥ 99.5%% | %s |\n" %
                (qc.get("identity_check_pass_rate", 0)*100,
                 "✅" if qc.get("identity_check_pass_rate", 0) >= 0.995 else "⚠️"))
        f.write("| as_of 有效率 | %.2f%% | 100%% | %s |\n" %
                (qc.get("as_of_valid_rate", 0)*100,
                 "✅" if qc.get("as_of_valid_rate", 0) >= 1.0 else "⚠️"))
        f.write("\n## 字段完整性（12 核心字段）\n\n")
        for f, rate in qc.get("field_completeness", {}).items():
            status = "✅" if rate >= 0.995 else "⚠️"
            f.write("| %s | %.2f%% | ≥ 99.5%% | %s |\n" % (f, rate*100, status))
        f.write("\n## 判定依据\n\n%s\n" % ("; ".join(reasons) if reasons else "全部指标达标，日增量可行，建议作为 DA-STR-08 主线推进"))
        if verdict == "FAIL":
            f.write("\n⚠️ **FAIL**: 日增量不可行，需重评数据管道方案\n")
        elif verdict == "CONDITIONAL":
            f.write("\n⚠️ **CONDITIONAL**: 可推进但需记录风险、后续跟踪\n")
        else:
            f.write("\n✅ **PASS**: 日增量可行，建议作为 DA-STR-08 主线推进依据\n")

    _log("=== 完成 ===")
    _log("成功=%d 失败=%d 限流=%d 耗时=%ds 平均延迟=%dms P95=%dms" %
         (len(ok_records), len(failed_codes), rate_limit_hits, total_duration, avg_lat, p95_lat))
    _log("结论: %s (%s)" % (verdict, "; ".join(reasons) if reasons else "全部达标"))
    _log("报告: %s" % report_file.name)
    _log("结论页: %s" % verdict_md.name)

    return 0 if verdict != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())