#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PM-392 测试版：仅跑前 5 只标的，验证逻辑与报告格式"""
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "pm392"
WORK.mkdir(parents=True, exist_ok=True)

THRESHOLD = 0.001
MAX_SAMPLES = 100
MAX_CODES = 5  # 仅测试前 5 只


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"=== PM-392 复权因子双源校验 (TEST 5只) {ts} ===")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    codes = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NOT NULL ORDER BY code LIMIT ?",
        (MAX_CODES,)).fetchall()]
    print(f"[1] 测试标的: {codes}")

    import akshare as ak
    report = {"ts": ts, "threshold": THRESHOLD, "mode": "TEST",
              "total_codes": len(codes), "per_code": [], "summary": {"compared": 0, "flagged": 0, "not_run": 0, "errors": 0}}

    for ci, code in enumerate(codes):
        print(f"  [{ci+1}/{len(codes)}] {code}...")
        try:
            rows = conn.execute(
                "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
                (code,)).fetchall()
            if not rows:
                report["per_code"].append({"code": code, "status": "NOT_RUN", "reason": "local_tdx 无 adj_factor"})
                report["summary"]["not_run"] += 1
                continue
            tdx_af = {d: af for d, af in rows}
            tdx_dates = set(tdx_af.keys())

            plain = code.split(".")[-1]
            raw = ak.stock_zh_a_hist(symbol=plain, period='daily', start_date='20100101', end_date=datetime.now().strftime('%Y%m%d'), adjust='')
            hfq = ak.stock_zh_a_hist(symbol=plain, period='daily', start_date='20100101', end_date=datetime.now().strftime('%Y%m%d'), adjust='hfq')

            raw = raw[['日期','收盘']].rename(columns={'日期':'trade_date','收盘':'raw_close'})
            hfq = hfq[['日期','收盘']].rename(columns={'日期':'trade_date','收盘':'hfq_close'})
            raw['trade_date'] = raw['trade_date'].astype(str)
            hfq['trade_date'] = hfq['trade_date'].astype(str)
            merged = raw.merge(hfq, on='trade_date')
            merged['adj_factor_ak'] = merged['hfq_close'] / merged['raw_close']

            diffs = []
            details = []
            for _, r in merged.iterrows():
                d = r['trade_date']
                if d in tdx_dates:
                    ak_af = r['adj_factor_ak']
                    tdx_af = tdx_af[d]
                    if tdx_af != 0:
                        rel = abs(ak_af - tdx_af) / tdx_af
                        diffs.append(rel)
                        details.append({"trade_date": d, "tdx_adj_factor": tdx_af, "akshare_adj_factor": round(ak_af, 6), "rel_diff": round(rel, 6), "flagged": rel > THRESHOLD})
                        if len(details) >= MAX_SAMPLES:
                            break

            if not diffs:
                report["per_code"].append({"code": code, "status": "NOT_RUN", "reason": "无共同日可比对"})
                report["summary"]["not_run"] += 1
                continue

            flagged = sum(1 for x in diffs if x > THRESHOLD)
            max_diff = max(diffs)
            avg_diff = sum(diffs) / len(diffs)
            report["per_code"].append({
                "code": code,
                "status": "COMPARED",
                "compared_days": len(diffs),
                "max_rel_diff": round(max_diff, 6),
                "avg_rel_diff": round(avg_diff, 6),
                "flagged_days": flagged,
                "details": details[:MAX_SAMPLES]
            })
            report["summary"]["compared"] += 1
            if flagged > 0:
                report["summary"]["flagged"] += 1

        except Exception as e:
            report["per_code"].append({"code": code, "status": "ERROR", "reason": str(e)})
            report["summary"]["errors"] += 1

        time.sleep(0.3)

    s = report["summary"]
    print(f"\n[SUMMARY] compared={s['compared']} flagged={s['flagged']} not_run={s['not_run']} errors={s['errors']}")

    rpt_path = WORK / f"adj_factor_crosscheck_TEST_{ts}.json"
    rpt_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 报告: {rpt_path.name}")

    conn.close()
    return report


if __name__ == "__main__":
    main()