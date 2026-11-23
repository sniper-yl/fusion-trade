#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-024 · B 族：财报真实公告日 + 季频股本
源：baostock query_profit_data(code, year, quarter)
  返回列：code, pubDate(实际公布日), statDate(报告期), roeAvg, npMargin,
          gpMargin, netProfit, epsTTM, MBRevenue, totalShare, liqaShare

产物（仅暂存，admission: pending，不写生产库）：
  data/de024/fin_pubdate.parquet      — code/report_date/pub_date/total_shares/liqa_shares/source_tag
  data/de024/fin_pubdate_missing.csv  — pub_date 为空的行（单列，不静默丢弃）
  data/de024/progress_b.json          — 断点续跑进度
  data/de024/family_b_err_pending.json— 重试仍失败的 (code,y,q,last_err) 清单（供补漏单重跑）

用法：
  # 全量优先级子集（5563->5100 带内票，2010~2026）：
  python scripts/de024_family_b.py
  # 试点（前 40 只票，2020~2026，验证源 + 验收样例）：
  python scripts/de024_family_b.py --limit 40 --years-start 2020
  # 续跑：直接重跑同一条命令，自动从 progress_b.json 跳过已完成

约束：限速 >=0.3s/次（默认 1.0，抗限流）；失败自动重试+退避；连续失败定期重连会话；
      重试仍失败 → 记入 family_b_err_pending.json（不进 done 之外，本轮尽力，留待补漏）。
      2026-11-11 23:5x PM-122 改造（用户拍板「改脚本重启」；原 0.35s 无重试 19 天/漏 24.5%）。
"""
import argparse
import json
import os
import sys
import time

import pandas as pd
import baostock as bs

# DS-DE-044 旁路守卫：期望产出下限 + 退出断言 + 失败告警（崩溃路径由 atexit 兜底）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from task_guard import guard_start, guard_snapshot  # noqa: E402

OUT = "data/de024"
UNIVERSE = os.path.join(OUT, "b_priority_universe.json")
PROGRESS = os.path.join(OUT, "progress_b.json")
FIN = os.path.join(OUT, "fin_pubdate.parquet")
MISSING = os.path.join(OUT, "fin_pubdate_missing.csv")
ERRPENDING = os.path.join(OUT, "family_b_err_pending.json")

# query_profit_data 返回列顺序
COL_CODE, COL_PUB, COL_STAT, COL_ROE, COL_NPM, COL_GPM, COL_NP, COL_EPS, COL_MBR, COL_TS, COL_LQ = range(11)


def load_universe(path):
    d = json.load(open(path, encoding="utf-8"))
    return d["priority_universe"], d


def build_jobs(universe, years, quarters, limit):
    codes = universe[:limit] if limit and limit > 0 else universe
    jobs = [(c, y, q) for c in codes for y in years for q in quarters]
    return jobs


def load_state():
    """返回 (done_set, rows, missing, stats, err_pending)。支持断点续跑。"""
    done = set()
    stats = {"calls": 0, "rows": 0, "missing": 0, "err": 0}
    rows, missing = [], []
    err_pending = []
    if os.path.exists(PROGRESS):
        prog = json.load(open(PROGRESS, encoding="utf-8"))
        done = set((r[0], r[1], r[2]) for r in prog.get("done", []))
        stats = prog.get("stats", stats)
    if os.path.exists(FIN):
        rows = pd.read_parquet(FIN).to_dict("records")
    if os.path.exists(MISSING):
        missing = pd.read_csv(MISSING).to_dict("records")
    if os.path.exists(ERRPENDING):
        err_pending = json.load(open(ERRPENDING, encoding="utf-8"))
    return done, rows, missing, stats, err_pending


def main():
    ap = argparse.ArgumentParser(description="DS-DE-024 B族: baostock 财报公告日")
    ap.add_argument("--universe", default=UNIVERSE)
    ap.add_argument("--years-start", type=int, default=2010)
    ap.add_argument("--years-end", type=int, default=2026)
    ap.add_argument("--limit", type=int, default=0, help="只取优先级并集前 N 只（试点用）")
    ap.add_argument("--rate", type=float, default=1.0, help="接口限速（秒/次），默认 1.0 抗限流")
    ap.add_argument("--retry", type=int, default=3, help="失败重试次数")
    ap.add_argument("--backoff", type=float, default=2.0, help="退避基数秒，按 2^(attempt-1) 递增")
    ap.add_argument("--reconnect-every", type=int, default=15, help="连续失败 N 次后重连会话")
    ap.add_argument("--checkpoint", type=int, default=200, help="每 N 次调用落盘一次")
    args = ap.parse_args()

    universe, _ = load_universe(args.universe)
    years = list(range(args.years_start, args.years_end + 1))
    quarters = [1, 2, 3, 4]
    jobs = build_jobs(universe, years, quarters, args.limit)
    done, rows, missing, stats, err_pending = load_state()
    todo = [j for j in jobs if j not in done]

    # DS-DE-044 守卫：本次运行期望产出下限（stats.rows 增量）。下限=启动基线 + 待跑量一半，
    # 崩溃/零产出时实际 < 下限 -> 告警 + 非零退出（atexit 兜底）。不改抓取主流程/ckpt 机制。
    _base_rows = stats.get("rows", 0)
    _expected_min = _base_rows + max(1, len(todo) // 2)
    guard_start("DE024_FamilyB", progress_json=PROGRESS,
                metric="stats.rows", expected_min=_expected_min)

    print(f"[B] universe={len(universe)} jobs={len(jobs)} done={len(done)} todo={len(todo)} "
          f"years={args.years_start}-{args.years_end} rate={args.rate}s retry={args.retry} "
          f"backoff={args.backoff} reconnect_every={args.reconnect_every} "
          f"err_pending={len(err_pending)}")

    def _login():
        lg = bs.login()
        print(f"[B] login error_code={lg.error_code} msg={lg.error_msg}")
        return lg.error_code == "0"

    if not _login():
        raise SystemExit("baostock login failed")

    consec_fail = 0

    def _reconnect():
        nonlocal consec_fail
        try:
            bs.logout()
        except Exception:
            pass
        time.sleep(1.0)
        for _ in range(3):
            if _login():
                break
            time.sleep(2.0)
        consec_fail = 0

    try:
        for i, (code, y, q) in enumerate(todo):
            attempt = 0
            last_err = ""
            rs = None
            while True:
                try:
                    rs = bs.query_profit_data(code=code, year=y, quarter=q)
                    if rs.error_code == "0":
                        consec_fail = 0
                        break
                    last_err = f"error_code={rs.error_code}"
                    consec_fail += 1
                except Exception as e:
                    last_err = f"{type(e).__name__}: {e}"
                    consec_fail += 1
                    rs = None
                attempt += 1
                if attempt > args.retry:
                    break
                time.sleep(args.backoff * (2 ** (attempt - 1)))
                if consec_fail >= args.reconnect_every:
                    _reconnect()

            stats["calls"] += 1
            if rs is not None and rs.error_code == "0":
                while rs.next():
                    row = rs.get_row_data()
                    pub = (row[COL_PUB] or "").strip()
                    stat = (row[COL_STAT] or "").strip()
                    ts = row[COL_TS]
                    lq = row[COL_LQ]
                    if pub:
                        rows.append({
                            "code": code,
                            "report_date": stat,
                            "pub_date": pub,
                            "total_shares": float(ts) if ts not in (None, "") else None,
                            "liqa_shares": float(lq) if lq not in (None, "") else None,
                            "source_tag": "baostock_profit",
                        })
                        stats["rows"] += 1
                    else:
                        missing.append({
                            "code": code, "report_date": stat,
                            "pub_date": None, "reason": "pubDate empty",
                        })
                        stats["missing"] += 1
            else:
                stats["err"] += 1
                err_pending.append([code, y, q, last_err])
            done.add((code, y, q))
            time.sleep(args.rate)

            if (i + 1) % args.checkpoint == 0:
                _flush(done, rows, missing, stats, err_pending)
                guard_snapshot("DE024_FamilyB")  # DS-DE-044：刷新实际产出缓存
                print(f"  ckpt {i + 1}/{len(todo)} rows={stats['rows']} "
                      f"missing={stats['missing']} err={stats['err']} "
                      f"err_pending={len(err_pending)}")
    finally:
        try:
            bs.logout()
        except Exception:
            pass
        _flush(done, rows, missing, stats, err_pending)

    # 验收：pub_date 须恒 > report_date
    if rows:
        df = pd.DataFrame(rows)
        rd = pd.to_datetime(df["report_date"], errors="coerce")
        pd_ = pd.to_datetime(df["pub_date"], errors="coerce")
        bad = df[pd_ <= rd]
        rate = 1.0 - (len(bad) / len(df)) if len(df) else 1.0
        print(f"[B] 验收 pub_date>report_date 成立率={rate:.4f} bad={len(bad)}")
        if len(bad):
            print("  bad samples:", bad.head(3).to_dict("records"))
    print(f"[B] done calls={stats['calls']} rows={stats['rows']} "
          f"missing={stats['missing']} err={stats['err']} err_pending={len(err_pending)}")


def _flush(done, rows, missing, stats, err_pending):
    json.dump({"done": [list(x) for x in done], "stats": stats},
              open(PROGRESS, "w", encoding="utf-8"))
    if rows:
        pd.DataFrame(rows).to_parquet(FIN, index=False)
    if missing:
        pd.DataFrame(missing).to_csv(MISSING, index=False)
    json.dump(err_pending, open(ERRPENDING, "w", encoding="utf-8"))


if __name__ == "__main__":
    main()
