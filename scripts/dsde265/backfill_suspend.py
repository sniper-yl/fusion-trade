#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-265 · stock_suspend 停牌回补（近 12 月逐日）

源序动态：健康探测 baidu_calendar_suspend（唯一停牌源，东财/新浪/腾讯 PM 目录枚举无接口）
  → 可用即取；不通登记缺口（R1 禁造数，不填充）。
akshare 官方封装白名单：stock_calendar_suspend_baidu；禁裸 URL 拼接（派单 §二）。
过滤：市场类型=='ab' 且 交易所代码∈{SH,SZ}（HK/NQ/BJ 跳过登记）；
逐日节流 akshare 内建 sleep 保留 + ≥0.3s/日。
"""
from __future__ import annotations
import argparse
import datetime
import sqlite3
import time
import akshare as ak

from common import (PROD_DB, EVID, map_code, log, db_md5,
                    insert_first_wins, count_rows, write_json)

TABLE = "stock_suspend"
SUSPEND_COLS = ["code", "suspend_date", "resume_date", "suspend_reason", "suspend_type",
                "source_tag", "level_tag", "validation", "ingest_ts"]
SRC_BAIDU = "baidu_calendar_akshare"

DAYS_BACK = 365  # 近 12 月


def past_trading_days() -> list:
    """交易日历近 12 月（含当日），YYYYMMDD。"""
    con = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=?",
        ((datetime.date.today() - datetime.timedelta(days=DAYS_BACK)).isoformat(),)
    ).fetchall()
    con.close()
    return sorted(r[0].replace("-", "") for r in rows)


def probe_baidu() -> dict:
    t0 = time.time()
    try:
        df = ak.stock_calendar_suspend_baidu(
            date=datetime.date.today().strftime("%Y%m%d"))
        return {"source": SRC_BAIDU, "ok": df is not None,
                "ms": round((time.time() - t0) * 1000, 1),
                "probe_rows": int(len(df)) if df is not None else 0}
    except Exception as e:
        return {"source": SRC_BAIDU, "ok": False,
                "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {e}"[:200]}


def collect(days: list, limit: int = 0) -> tuple:
    target = days[:limit] if limit else days
    recs, day_stats, errors = [], {}, []
    for i, d in enumerate(target, 1):
        t0 = time.time()
        try:
            df = ak.stock_calendar_suspend_baidu(date=d)
        except Exception as e:
            errors.append({"date": d, "error": f"{type(e).__name__}: {e}"[:200]})
            log(f"[{i}/{len(target)}] {d} 源错误: {errors[-1]['error']}")
            time.sleep(0.3)
            continue
        n_ok = n_skip = 0
        if df is not None and len(df):
            for _, r in df.iterrows():
                # 过滤：市场类型=='ab' 且 交易所代码 SH/SZ
                mkt = str(r.get("市场类型", ""))
                exch = str(r.get("交易所代码", ""))
                if mkt != "ab" or exch not in ("SH", "SZ"):
                    n_skip += 1
                    continue
                code = map_code(r.get("股票代码"), exchange=exch)
                if not code:
                    n_skip += 1
                    continue
                suspend_date = str(r.get("停牌时间", ""))[:10]
                if not suspend_date:
                    n_skip += 1
                    continue
                resume = str(r.get("复牌时间", "") or "")[:10]
                if resume in ("", "nan", "NaN", "None", "--"):
                    resume = None
                recs.append({
                    "code": code, "suspend_date": suspend_date,
                    "resume_date": resume,
                    "suspend_reason": r.get("停牌事项说明") or None,
                    "suspend_type": None,  # 源无该字段，如实 NULL（R1）
                    "source_tag": SRC_BAIDU, "level_tag": "advice",
                    "validation": "blocked_pending_resume",
                    "ingest_ts": datetime.datetime.now().isoformat(timespec="seconds"),
                })
                n_ok += 1
        day_stats[d] = {"raw": int(len(df)) if df is not None else 0,
                        "mapped": n_ok, "skip": n_skip,
                        "ms": round((time.time() - t0) * 1000, 1)}
        if i % 30 == 0 or i == len(target):
            log(f"[{i}/{len(target)}] {d}: raw={day_stats[d]['raw']} "
                f"mapped={n_ok} skip={n_skip}")
        time.sleep(0.3)  # 逐日节流（akshare 内建 sleep 保留）
    return recs, {"days": len(target), "by_day": day_stats, "errors": errors}, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="抽样前 N 日（测试）")
    args = ap.parse_args()

    EVID.mkdir(parents=True, exist_ok=True)
    days = past_trading_days()
    log(f"=== DS-DE-265 stock_suspend 回补启动 ===")
    log(f"近 12 月交易日 {len(days)} 天（{days[0]}~{days[-1]}）")

    probe = probe_baidu()
    log(f"健康探测 baidu: {probe}")
    write_json("suspend_probe.json", probe)
    if not probe.get("ok"):
        log("唯一停牌源不可达 → 登记缺口停手（R1/派单 §一）")
        write_json("suspend_gap.json", {"probe": probe, "gap": "sole_source_down",
                                        "days_planned": len(days)})
        return 3

    recs, stats, errors = collect(days, limit=args.limit)
    write_json("suspend_collect.json", {"probe": probe, "stats": stats,
                                        "collected": len(recs)})
    log(f"采集完成: {len(recs)} 行, 源错误日 {len(errors)}")

    if args.dry_run:
        log("--dry-run 仅采集不写库")
        return 0

    md5_before = db_md5()
    n_before = count_rows(TABLE)
    result = insert_first_wins(
        TABLE, ["code", "suspend_date"], recs, SRC_BAIDU, SUSPEND_COLS)
    md5_after = db_md5()
    n_after = count_rows(TABLE)
    write_json("suspend_write.json", {
        "md5_before": md5_before, "md5_after": md5_after,
        "rows_before": n_before, "rows_after": n_after, "write_result": result})
    log(f"落库: {result} 行数 {n_before}→{n_after}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
