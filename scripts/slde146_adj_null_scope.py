#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本单 · 判据 3 辅助：adj_factor 空值全市场范围统计（只读，逐只主键点查，不全表扫描）。"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

LOG = []


def log(msg: str) -> None:
    LOG.append(msg)
    print(msg)


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="主库只读 URI，file:<路径>?mode=ro")
    ap.add_argument("--start", default="2026-01-04")
    ap.add_argument("--end", default="2026-12-25")
    ap.add_argument("--out", default="/tmp/opencode/sldata146")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(args.db, uri=True)
    cur = con.cursor()

    cur.execute("SELECT code FROM stock_meta ORDER BY code ASC")
    codes = [r[0] for r in cur.fetchall()]
    log(f"[元数据] stock_meta 共 {len(codes)} 只")

    total_null = 0
    null_by_code = []
    null_dates = {}
    null_tags = {}
    for i, code in enumerate(codes, 1):
        cur.execute(
            """
            SELECT trade_date, level_tag FROM stock_daily
            WHERE code = ? AND trade_date BETWEEN ? AND ? AND adj_factor IS NULL
            ORDER BY trade_date
            """,
            (code, args.start, args.end),
        )
        rows = cur.fetchall()
        if rows:
            total_null += len(rows)
            null_by_code.append({"code": code, "cnt": len(rows)})
            for d, tag in rows:
                null_dates[d] = null_dates.get(d, 0) + 1
                null_tags[str(tag)] = null_tags.get(str(tag), 0) + 1
        if i % 1000 == 0:
            log(f"[进度] {i}/{len(codes)} 已累计空值 {total_null} 行")

    con.close()

    by_date_top = sorted(null_dates.items(), key=lambda x: -x[1])[:10]
    by_tag = sorted(null_tags.items(), key=lambda x: -x[1])
    null_by_code.sort(key=lambda x: -x["cnt"])

    summary = {
        "start": args.start,
        "end": args.end,
        "meta_codes": len(codes),
        "total_null_rows_in_range": total_null,
        "null_by_code_top20": null_by_code[:20],
        "null_by_date_top10": [{"date": d, "cnt": c} for d, c in by_date_top],
        "null_by_level_tag": [{"level_tag": t, "cnt": n} for t, n in by_tag],
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    log(json.dumps(summary, ensure_ascii=False, indent=2))
    p = out_dir / "adj_null_scope.json"
    with open(p, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    log(f"[产物] {p} ({p.stat().st_size} B, md5={md5_file(p)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
