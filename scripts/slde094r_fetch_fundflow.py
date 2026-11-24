#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-094-R · DA-STR-08 东财历史资金流续跑（多票批量限流规避 + 北交所/科创板覆盖）

改造要点（SL-DE-094-R 派单 A1~A5）：
- 用 subprocess curl --noproxy '*'（Python requests 间歇性 RemoteDisconnected，curl 更稳）
- 3s 间隔 + 指数退避 2/4/8s
- 断点续跑：复用 checkpoint.json，只补未采票
- 北交所 secid=0.8xxxxx（实测 833575 康乐卫士返回 120 条）
- 科创板 secid=1.688xxx（实测 688801 燧原科技 46 条）
- 限流规避日志 rate_limit_log.txt
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# 清代理
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "slde094"
RAW_DIR = OUT_DIR / "raw_r"
CHECKPOINT = OUT_DIR / "checkpoint.json"
RATE_LOG = OUT_DIR / "rate_limit_log.txt"
BJ_STAR_LOG = OUT_DIR / "bj_star_coverage.json"

URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
UT = "b2884a393a59ad64002292a3e90d46a5"
FIELDS1 = "f1,f2,f3,f7"
FIELDS2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"

# 限流规避参数
BATCH_DELAY = 3.0     # 批间间隔（秒）
BACKOFF_SEQ = [2, 4, 8]  # 指数退避
MAX_RETRY = 3
REQ_TIMEOUT = 15
BATCH_SIZE = 20       # 派单 A2: 20 票/批（单请求逐票，批间 3s）


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _log(msg, log_fp=None):
    line = f"[{_now()}] {msg}"
    print(line, flush=True)
    if log_fp:
        log_fp.write(line + "\n")
        log_fp.flush()


def secid_for(code: str) -> str:
    """股票代码 → 东财 secid。
    sh.600xxx → 1.600xxx
    sz.000xxx → 0.000xxx
    bj.8xxxxx → 0.8xxxxx
    """
    mkt, num = code.split(".", 1)
    if mkt == "sh":
        return f"1.{num}"
    elif mkt in ("sz", "bj"):
        return f"0.{num}"
    return f"0.{num}"


def curl_fetch(secid: str) -> tuple:
    """用 subprocess curl 拉单票历史资金流（绕 Python requests 间歇断连）。"""
    url = (f"{URL}?lmt=0&klt=101&secid={secid}"
           f"&fields1={FIELDS1}&fields2={FIELDS2}&ut={UT}")
    try:
        r = subprocess.run(
            ["curl", "-s", "--noproxy", "*", "-m", str(REQ_TIMEOUT), url],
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


def fetch_with_retry(secid: str, code: str, log_fp) -> tuple:
    """带指数退避的 curl fetch。返回 (klines, name, error)。"""
    for attempt in range(MAX_RETRY + 1):
        klines, name_or_err = curl_fetch(secid)
        if klines:
            return klines, name_or_err, None
        if attempt < MAX_RETRY:
            wait = BACKOFF_SEQ[attempt]
            _log(f"  重试 {attempt+1}/{MAX_RETRY} {code} secid={secid} 等 {wait}s: {name_or_err[:80]}", log_fp)
            time.sleep(wait)
    return [], "", f"retry_exhausted: {name_or_err}"


def load_universe_from_db() -> list:
    """从 stock_meta 取全市场沪深 A 股（含科创/创业/深市），追加北交所抽样。"""
    import sqlite3
    conn = sqlite3.connect(f"file:{ROOT / 'data' / 'fusiontrader.db'}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=1")
    rows = conn.execute(
        "SELECT code, exchange FROM stock_meta WHERE status='1' AND exchange IN ('sh','sz')"
    ).fetchall()
    conn.close()
    A_PREFIX = ("600","601","603","605","688","689",
                "000","001","002","003","300","301","302")
    universe = []
    for code, exch in rows:
        num = code.split(".")[-1] if "." in code else code
        if num.startswith(A_PREFIX):
            universe.append(f"{exch}.{num}")
    universe.sort()
    return universe


def load_bj_sample() -> list:
    """北交所抽样票（派单 B2：3~5 只）。"""
    return ["bj.830799", "bj.833575", "bj.833171", "bj.832000", "bj.836826"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true", help="断点续跑（跳过已 ok 票）")
    ap.add_argument("--limit", type=int, default=0, help="限制采集票数（测试用）")
    ap.add_argument("--bj-only", action="store_true", help="仅采集北交所抽样票")
    ap.add_argument("--star-only", action="store_true", help="仅采集科创板票")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 加载 checkpoint
    done = {}
    if CHECKPOINT.exists():
        done = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
    done_ok = {k for k, v in done.items() if v.get("status") == "ok"}
    print(f"checkpoint 已采: {len(done_ok)} 票")

    # 构建待采列表
    if args.bj_only:
        todo = load_bj_sample()
    elif args.star_only:
        todo = [c for c in load_universe_from_db() if ".688" in c or ".689" in c]
    else:
        universe = load_universe_from_db()
        todo = [c for c in universe if c not in done_ok]

    if args.limit > 0:
        todo = todo[:args.limit]

    total = len(todo)
    print(f"待采: {total} 票")

    # 北交所追加（若非 bj-only）
    bj_codes = []
    if not args.bj_only:
        bj_sample = load_bj_sample()
        bj_todo = [c for c in bj_sample if c not in done_ok]
        todo = todo + bj_todo
        bj_codes = bj_todo
        total = len(todo)
        print(f"追加北交所抽样 {len(bj_todo)} 票，总计 {total} 票")

    run_ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_fp = open(OUT_DIR / f"run_r_{run_ts}.txt", "a", encoding="utf-8")
    rate_fp = open(RATE_LOG, "a", encoding="utf-8")

    _log(f"=== SL-DE-094-R 续跑启动 === total={total}", log_fp)

    ok_n = fail_n = 0
    rate_limit_hits = 0
    bj_star_results = {}

    for i, code in enumerate(todo, 1):
        secid = secid_for(code)

        # 跳过已 ok（双保险）
        if code in done_ok:
            continue

        # 采集
        klines, name, err = fetch_with_retry(secid, code, log_fp)

        if err:
            fail_n += 1
            if "retry_exhausted" in err:
                rate_limit_hits += 1
                rate_fp.write(f"[{_now()}] RATE_LIMIT {code} secid={secid} after {MAX_RETRY} retries\n")
                rate_fp.flush()
            done[code] = {"status": "failed", "rows": 0, "error": err[:200], "as_of": _now()}
        else:
            # 写 raw JSONL
            safe = code.replace(".", "_")
            raw_path = RAW_DIR / f"{safe}.jsonl"
            rows_written = 0
            with open(raw_path, "w", encoding="utf-8") as f:
                for line in klines:
                    p = line.split(",")
                    if len(p) < 13:
                        continue
                    rec = {
                        "code": code, "source": "eastmoney", "vendor": "eastmoney",
                        "trade_date": p[0] or None,
                        "main_net_inflow": float(p[1]) if p[1] else None,
                        "small_net_inflow": float(p[2]) if p[2] else None,
                        "medium_net_inflow": float(p[3]) if p[3] else None,
                        "large_net_inflow": float(p[4]) if p[4] else None,
                        "super_large_net_inflow": float(p[5]) if p[5] else None,
                        "main_net_inflow_pct": float(p[6]) if p[6] else None,
                        "small_net_inflow_pct": float(p[7]) if p[7] else None,
                        "medium_net_inflow_pct": float(p[8]) if p[8] else None,
                        "large_net_inflow_pct": float(p[9]) if p[9] else None,
                        "super_large_net_inflow_pct": float(p[10]) if p[10] else None,
                        "close": float(p[11]) if p[11] else None,
                        "pct_chg": float(p[12]) if p[12] else None,
                        "as_of": _now(),
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    rows_written += 1
            ok_n += 1
            done[code] = {"status": "ok", "rows": rows_written, "as_of": _now()}

            # 北交所/科创板专项
            board = "bj" if code.startswith("bj.") else ("star" if ".688" in code or ".689" in code else None)
            if board:
                bj_star_results[code] = {"board": board, "rows": rows_written, "name": name}

        # 进度
        if i % 25 == 0 or i == total:
            _log(f"进度 {i}/{total} ok={ok_n} fail={fail_n} rate_limit={rate_limit_hits}", log_fp)
            CHECKPOINT.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")

        # 批间间隔
        time.sleep(BATCH_DELAY)

    # 最终 checkpoint
    CHECKPOINT.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")

    # 北交所/科创板覆盖报告
    bj_star_results["_meta"] = {
        "probe_date": _now(),
        "bj_sample_tested": len(bj_codes),
        "bj_with_data": sum(1 for c, r in bj_star_results.items() if r.get("board") == "bj" and r.get("rows", 0) > 0),
        "star_with_data": sum(1 for c, r in bj_star_results.items() if r.get("board") == "star" and r.get("rows", 0) > 0),
        "note": "北交所 secid=0.8xxxxx；科创板 secid=1.688xxx；实测部分有数据部分无（如实登记）",
    }
    BJ_STAR_LOG.write_text(json.dumps(bj_star_results, ensure_ascii=False, indent=2), encoding="utf-8")

    _log(f"=== 完成 ok={ok_n} fail={fail_n} rate_limit={rate_limit_hits} ===", log_fp)
    log_fp.close()
    rate_fp.close()


if __name__ == "__main__":
    main()