#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PM-392 · DA-CMN-02 复权因子双源校验（local_tdx vs 东财 akshare）

Nyquist 原则：复权因子错 → 污染回测 5 年。
机制：逐标的逐日对拍 local_tdx (stock_daily.adj_factor) vs 东财 akshare (stock_zh_a_hist hfq/raw 推导)
阈值：相对差异 >0.1% 触发人工审核
产出：校验报告 JSON（含逐票差异明细、NOT_RUN/FAIL 如实标注）
禁补默认值（R1）、禁写生产库业务表、不判 gate、不触 OOS、不起子代理

用法：python scripts/pm392_adj_factor_crosscheck.py [--apply]
  默认 dry-run：全量扫描并产出报告，不写库
  --apply：同 dry-run（本单不写生产库业务表，仅产出报告 + 留痕）
"""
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

APPLY = "--apply" in sys.argv
THRESHOLD = 0.001  # 0.1%
MAX_SAMPLES = 1000  # 每标的最多对比多少日（防报告过大）


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== PM-392 复权因子双源校验 ({mode}) {ts} ===")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    # 取全部有 adj_factor 的标的（stock_daily source=post_close 即 local_tdx）
    codes = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NOT NULL ORDER BY code").fetchall()]
    print(f"[1] 待校验标的: {len(codes)} 只（stock_daily 有 adj_factor）")

    # 逐标的对拍
    import akshare as ak
    from collections import defaultdict

    report = {
        "ts": ts,
        "threshold": THRESHOLD,
        "mode": mode,
        "total_codes": len(codes),
        "per_code": [],
        "summary": {"compared": 0, "flagged": 0, "not_run": 0, "errors": 0}
    }

    for ci, code in enumerate(codes):
        if ci % 200 == 0:
            print(f"  [{ci}/{len(codes)}] {code}...")
        try:
            # 从 stock_daily 取 local_tdx adj_factor
            rows = conn.execute(
                "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
                (code,)).fetchall()
            if not rows:
                report["per_code"].append({"code": code, "status": "NOT_RUN", "reason": "local_tdx 无 adj_factor"})
                report["summary"]["not_run"] += 1
                continue
            tdx_af = {d: af for d, af in rows}
            tdx_dates = set(tdx_af.keys())

            # akshare 推导：raw + hfq -> adj_factor
            plain = code.split(".")[-1]
            try:
                raw = ak.stock_zh_a_hist(symbol=plain, period='daily', start_date='20100101', end_date=datetime.now().strftime('%Y%m%d'), adjust='')
                hfq = ak.stock_zh_a_hist(symbol=plain, period='daily', start_date='20100101', end_date=datetime.now().strftime('%Y%m%d'), adjust='hfq')
            except Exception as e:
                report["per_code"].append({"code": code, "status": "ERROR", "reason": f"akshare 获取失败: {e}"})
                report["summary"]["errors"] += 1
                continue

            raw = raw[['日期','收盘']].rename(columns={'日期':'trade_date','收盘':'raw_close'})
            hfq = hfq[['日期','收盘']].rename(columns={'日期':'trade_date','收盘':'hfq_close'})
            raw['trade_date'] = raw['trade_date'].astype(str)
            hfq['trade_date'] = hfq['trade_date'].astype(str)
            merged = raw.merge(hfq, on='trade_date')
            merged['adj_factor_ak'] = merged['hfq_close'] / merged['raw_close']

            # 交集对拍
            diffs = []
            details = []
            for _, r in merged.iterrows():
                d = r['trade_date']
                if d in tdx_dates:
                    ak_af = r['adj_factor_ak']
                    tdx_af_val = tdx_af[d]
                    if tdx_af_val != 0:
                        rel = abs(ak_af - tdx_af_val) / tdx_af_val
                        diffs.append(rel)
                        details.append({"trade_date": d, "tdx_adj_factor": tdx_af_val, "akshare_adj_factor": round(ak_af, 6), "rel_diff": round(rel, 6), "flagged": rel > THRESHOLD})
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

        # 礼让限流
        time.sleep(0.05)

    # 汇总打印
    s = report["summary"]
    print(f"\n[SUMMARY] compared={s['compared']} flagged={s['flagged']} not_run={s['not_run']} errors={s['errors']}")

    # 写报告
    rpt_path = WORK / f"adj_factor_crosscheck_{ts}.json"
    rpt_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 报告: {rpt_path.name} (md5={md5(rpt_path)})")

    # 留痕脚本自身
    script_path = Path(__file__)
    (WORK / f"script_{ts}.py").write_bytes(script_path.read_bytes())
    print(f"[留痕] script_{ts}.py")

    conn.close()
    return report


if __name__ == "__main__":
    main()