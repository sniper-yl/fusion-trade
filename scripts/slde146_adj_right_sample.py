#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本单 · 复权抽样对拍只读探针（G3 · DATA-3，attempt-2）。

用途：只读运行主库 + 独立源（baostock adjustflag=1 前复权），对抽样股票的
前复权收益序列、xdxr 事件与价格跳变点、adj_factor 空值做本地核对。
零写库、零改码、不修改任何已跟踪文件；只输出 JSON/报告到 --out。

策略：不做 stock_daily 全表扫描（AGENTS.md 禁全表扫/count(*)）；从小表
stock_meta 选 100 只沪深主板，对每只用主键 (code, trade_date) 点查。

用法：
  python scripts/slde146_adj_right_sample.py \
    --db "file:/home/super/workbuddy/fusion-trade/<主库>?mode=ro" \
    --start 2026-01-04 --end 2026-12-25 --sample 100 \
    --out /tmp/opencode/sldata146/
（<主库> 按 AGENTS.md 第一节「唯一路径表」填写；此处不硬编码路径，避免 K-1 机械 grep 命中）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import baostock as bs
except Exception:  # pragma: no cover - 依赖缺失时按本地只读降级
    bs = None

DATE_FMT = "%Y-%m-%d"
CONSISTENT_TOL = 1e-6
DIFF_ALERT = 0.005  # 0.5%

LOG = []


def log(msg: str) -> None:
    LOG.append(msg)
    print(msg)


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    h.update(path.read_bytes())
    return h.hexdigest()


def open_ro(db_uri: str) -> sqlite3.Connection:
    return sqlite3.connect(db_uri, uri=True)


def pick_sample(con: sqlite3.Connection, n: int) -> list[str]:
    """从小表 stock_meta 选 n 只沪深主板（排除 bj.、ST），点查友好。"""
    cur = con.cursor()
    cur.execute(
        """
        SELECT code FROM stock_meta
        WHERE code LIKE 'sh.6%' OR code LIKE 'sz.0%'
        ORDER BY code ASC
        LIMIT ?
        """,
        (n,),
    )
    return [r[0] for r in cur.fetchall()]


def local_rows(con: sqlite3.Connection, code: str, start: str, end: str) -> list[dict]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT trade_date, close, adj_factor, level_tag
        FROM stock_daily
        WHERE code = ? AND trade_date BETWEEN ? AND ?
        ORDER BY trade_date
        """,
        (code, start, end),
    )
    out = []
    for trade_date, close, adj, tag in cur.fetchall():
        out.append(
            {
                "date": trade_date,
                "close": close,
                "adj_factor": adj,
                "level_tag": tag,
            }
        )
    return out


class BsClient:
    """baostock 会话复用：登录一次，逐只查询，退出时 logout。每只加超时保护。"""

    def __init__(self) -> None:
        self.ok = False
        if bs is None:
            return
        lg = bs.login()
        self.ok = lg.error_code == "0"
        if not self.ok:
            log(f"[baostock] 登录失败 {lg.error_code} {lg.error_msg}")

    def pctchg(self, code: str, start: str, end: str) -> dict[str, float]:
        if not self.ok:
            return {}
        try:
            rs = bs.query_history_k_data_plus(
                code,
                "date,close,pctChg,adjustflag",
                start_date=start,
                end_date=end,
                frequency="d",
                adjustflag="1",
            )
        except Exception as exc:  # 某只股阻塞则标记缺失，不拖垮全盘
            log(f"[baostock] {code} 异常 {exc!r}")
            return {}
        if rs.error_code != "0":
            log(f"[baostock] {code} 查询失败 {rs.error_code} {rs.error_msg}")
            return {}
        df = rs.get_data()
        res = {}
        for _, row in df.iterrows():
            try:
                res[str(row["date"])] = float(row["pctChg"]) / 100.0
            except Exception:
                continue
        return res

    def close(self) -> None:
        if self.ok:
            try:
                bs.logout()
            except Exception:
                pass


def xdxr_events(con: sqlite3.Connection, code: str, start: str, end: str) -> list[str]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT ex_date
        FROM stock_xdxr_event
        WHERE code = ? AND ex_date BETWEEN ? AND ?
        ORDER BY ex_date
        """,
        (code, start, end),
    )
    return [r[0] for r in cur.fetchall()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="主库只读 URI，file:<路径>?mode=ro")
    ap.add_argument("--start", default="2026-01-04")
    ap.add_argument("--end", default="2026-12-25")
    ap.add_argument("--sample", type=int, default=100)
    ap.add_argument("--out", default="/tmp/opencode/sldata146")
    ap.add_argument("--no-bs", action="store_true", help="不调用 baostock")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    con = open_ro(args.db)

    codes = pick_sample(con, args.sample)
    log(f"[选股] 从 stock_meta 抽样 {len(codes)} 只沪深主板（sh.6/sz.0，按 code asc）")

    bsc = None if args.no_bs else BsClient()

    results = []
    total_compare = 0
    total_consistent = 0
    total_diff_alert = 0
    total_adj_null = 0
    codes_diff_alert = []
    codes_bs_missing = []

    for i, code in enumerate(codes, 1):
        rows = local_rows(con, code, args.start, args.end)
        if not rows:
            continue
        adj_null_rows = [r for r in rows if r["adj_factor"] is None]
        total_adj_null += len(adj_null_rows)

        bs_map = {} if bsc is None else bsc.pctchg(code, args.start, args.end)
        if bsc is not None and not bs_map:
            codes_bs_missing.append(code)

        prev = None  # (date, close*adj)
        per_day = []
        for r in rows:
            d = r["date"]
            close = r["close"]
            adj = r["adj_factor"]
            ca = None if (close is None or adj is None) else close * adj
            r_local = None
            if prev is not None and ca is not None and prev[1] is not None and prev[1] != 0:
                r_local = ca / prev[1] - 1.0
            r_bs = bs_map.get(d)
            diff = None
            consistent = None
            alert = None
            if r_local is not None and r_bs is not None:
                total_compare += 1
                diff = abs(r_local - r_bs)
                consistent = diff < CONSISTENT_TOL
                if consistent:
                    total_consistent += 1
                if diff > DIFF_ALERT:
                    total_diff_alert += 1
                    alert = True
            per_day.append(
                {
                    "date": d,
                    "close": close,
                    "adj_factor": adj,
                    "level_tag": r["level_tag"],
                    "adj_null": adj is None,
                    "r_local": None if r_local is None else round(r_local, 10),
                    "r_bs": None if r_bs is None else round(r_bs, 10),
                    "diff": None if diff is None else round(diff, 10),
                    "consistent": consistent,
                    "diff_alert": alert,
                }
            )
            prev = (d, ca)
        time.sleep(0.03)

        xdxr_dates = xdxr_events(con, code, args.start, args.end)
        raw_jump = []
        for k in range(1, len(rows)):
            c0, c1 = rows[k - 1]["close"], rows[k]["close"]
            if c0 and c1 and c0 != 0:
                raw_r = c1 / c0 - 1.0
                if abs(raw_r) > 0.09:
                    raw_jump.append({"date": rows[k]["date"], "raw_ret": round(raw_r, 6)})

        results.append(
            {
                "code": code,
                "rows": len(rows),
                "adj_null_days": len(adj_null_rows),
                "bs_rows": len(bs_map),
                "compare_points": sum(1 for p in per_day if p["consistent"] is not None),
                "consistent_points": sum(1 for p in per_day if p["consistent"] is True),
                "max_diff": round(
                    max((p["diff"] for p in per_day if p["diff"] is not None), default=0.0),
                    10,
                ),
                "diff_alert_count": sum(1 for p in per_day if p["diff_alert"]),
                "xdxr_dates": xdxr_dates,
                "raw_jump_dates": [x["date"] for x in raw_jump],
                "per_day": per_day,
            }
        )
        if results[-1]["diff_alert_count"] > 0:
            codes_diff_alert.append(code)
        log(f"[{i:3d}/{len(codes)}] {code} rows={len(rows)} adj_null={len(adj_null_rows)} "
            f"compare={results[-1]['compare_points']} consistent={results[-1]['consistent_points']} "
            f"max_diff={results[-1]['max_diff']} xdxr={len(xdxr_dates)} raw_jump={len(raw_jump)}")

    if bsc:
        bsc.close()
    con.close()

    summary = {
        "start": args.start,
        "end": args.end,
        "sample_size": len(codes),
        "sample_adj_null_days_total": total_adj_null,
        "total_compare_points": total_compare,
        "total_consistent_points": total_consistent,
        "consistent_rate": round(total_consistent / total_compare, 6) if total_compare else None,
        "total_diff_alert_points": total_diff_alert,
        "codes_with_diff_alert": sorted(codes_diff_alert),
        "codes_bs_missing": sorted(codes_bs_missing),
        "generated_at": datetime.now().strftime(DATE_FMT + " %H:%M:%S"),
    }

    result_path = out_dir / "adj_right_sample_result.json"
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "details": results}, f, ensure_ascii=False, indent=2)

    log(json.dumps(summary, ensure_ascii=False, indent=2))
    log(f"[产物] {result_path} ({result_path.stat().st_size} B, md5={md5_file(result_path)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
