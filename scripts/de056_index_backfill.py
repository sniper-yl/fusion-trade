#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-275 · index_benchmark 增量回补（东财降级后多源路由）— 数据工程

派单 DS-DE-275 §一.5：index_benchmark 缺口原因定位 + 补齐至最新。
派单 §三-A：index_benchmark 缺口原因定位（采集链断点/数据源/视图）+ 补齐至最新。

缺口根因（本单只读实测）：
  1. 采集链断点：scripts/de056_index_benchmark_ingest.py 无任何调度挂载
     （systemd/cron/orchestrator 全 0 命中），末次手动跑 2026-11-29（周日）→ 拿到 11-27
  2. 数据源失效：该脚本调 ak.stock_zh_index_daily，akshare 1.20.45 已移除
     （stock_zh_index* 全族不存在）→ 重跑即 AttributeError
  3. 东财端点限流：替代接口 index_zh_daily_em 走 push2 行情端点，当前 IP 限流
     （Push2RateLimitError）

按用户 2026-12-06 指令（东财降级 + 主源/备份源），取数改走
scripts/de056_index_sources.py：主源新浪 / 备份腾讯 / 中证2000 走中证官网。

写库纪律（派单 §五 + DS-DE-256 R-8）：
  - 只允许 INSERT OR REPLACE 增量；**禁 DELETE / DROP / to_sql(if_exists="replace")**
  - de056 原脚本的 df.to_sql(..., if_exists="replace") 会 DROP 重建全表，本脚本不复用
  - 默认 dry-run（只读 + 落盘载荷），显式 --apply 才写库
  - 复权口径：指数点位不做复权变换，level_tag 沿用既有 'validation'；禁第三套口径
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.de056_index_sources import fetch_all, SOURCE_SINA  # noqa: E402

DB = ROOT / "data" / "store_sys_benchmark.db"
EVID = ROOT / "data" / "dsde275"

# index_benchmark 表内 7 只指数（与 sync_state 一致）
TABLE_CODES = ["sh000001", "sz399001", "bj899050",
               "sh000300", "sh000905", "sh000852", "csi932000"]

INSERT_SQL = """
INSERT OR REPLACE INTO index_benchmark
    (index_code, index_name, trade_date, open, high, low, close, volume,
     vendor, source, level_tag, cover_start, cover_end, as_of, ingest_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

INDEX_NAME = {
    "sh000300": "沪深300", "sh000905": "中证500", "sh000852": "中证1000",
    "sh000001": "上证综指", "sz399001": "深证成指", "bj899050": "北证50",
    "csi932000": "中证2000",
}
COVER_START = {"sh000852": "2014-10-17"}  # 中证1000 发布日（de056 原口径）
DEFAULT_COVER_START = "2010-01-01"


def conn_ro() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)


def conn_rw() -> sqlite3.Connection:
    con = sqlite3.connect(str(DB), timeout=15)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def db_max_date() -> str | None:
    with conn_ro() as con:
        r = con.execute("SELECT MAX(trade_date) FROM index_benchmark").fetchone()
    return r[0] if r and r[0] else None


def build_payload(window_start: str) -> tuple[list[tuple], dict]:
    """按窗口起点取数并构造待写行；只补缺口日，不重灌全历史（禁全表重建）。"""
    print(f"[1] 库内现状: index_benchmark MAX(trade_date)={db_max_date()}")
    print("[2] 多源取数（主源新浪/备份腾讯/中证2000 中证官网）...")
    results = fetch_all(verbose=True)

    rows: list[tuple] = []
    meta: dict[str, dict] = {}
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for code in TABLE_CODES:
        res = results.get(code)
        if res is None or not res.ok:
            meta[code] = {"ok": False, "rows": 0, "reason": "全源不可达(RED)"}
            continue
        # 复用取数结果自带的 DataFrame（禁二次取数，避免重复网络开销与限流）
        primary = res.source
        df = res.df.copy()
        df["trade_date"] = df["trade_date"].astype(str)
        df = df[df["trade_date"] >= window_start]
        n = int(len(df))
        meta[code] = {"ok": True, "rows": n, "source": primary,
                      "last_date": str(df["trade_date"].max()) if n else None,
                      "cross_ok": bool(res.cross_check.get("ok", True))}
        for _, r in df.iterrows():
            cs = COVER_START.get(code, DEFAULT_COVER_START)
            rows.append((code, INDEX_NAME.get(code, ""), str(r["trade_date"]),
                         float(r["open"]), float(r["high"]), float(r["low"]),
                         float(r["close"]), int(r["volume"]) if r["volume"] == r["volume"] else None,
                         primary, "post_close", "validation", cs,
                         str(r["trade_date"]),
                         str(r["trade_date"]) + " 15:00:00", now))
    return rows, meta


def apply_rows(rows: list[tuple], meta: dict) -> dict:
    con = conn_rw()
    try:
        con.executemany(INSERT_SQL, rows)
        # sync_state.rows_total 必须写「库内该指数的累计总数」，不能写窗口行数
        # （窗口仅 5 行，若误写 5 会把 de056 历史累计 8,773/4,104 等真实水位抹掉）
        for code, m in meta.items():
            if not m.get("ok"):
                continue
            total = con.execute(
                "SELECT COUNT(*) FROM index_benchmark WHERE index_code=?", (code,)
            ).fetchone()[0]
            con.execute("""
                INSERT OR REPLACE INTO sync_state
                    (index_code, last_synced_date, last_synced_at, rows_total)
                VALUES (?, ?, ?, ?)
            """, (code, m["last_date"],
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  int(total)))
        con.commit()
    finally:
        con.close()
    return {"written": len(rows)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-start", default="2026-11-30",
                    help="缺口窗口起点（库内 MAX=2026-11-27 → 下一交易日）")
    ap.add_argument("--apply", action="store_true",
                    help="实际写库（默认 dry-run，仅落盘载荷）")
    a = ap.parse_args()

    rows, meta = build_payload(a.window_start)
    EVID.mkdir(parents=True, exist_ok=True)

    payload = {"task": "DS-DE-275", "db": str(DB),
               "db_max_before": db_max_date(),
               "window_start": a.window_start,
               "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "row_count": len(rows), "applied": bool(a.apply),
               "per_index": meta,
               "rows": [list(r) for r in rows]}
    out = EVID / f"index_benchmark_payload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")

    print(f"\n[3] {'写库' if a.apply else 'dry-run 未写库'}：{len(rows)} 行待写")
    print("    逐指数:", {k: v.get("rows") for k, v in meta.items()})
    print(f"    载荷落盘: {out}")

    if a.apply:
        r = apply_rows(rows, meta)
        print(f"    写入完成: {r['written']} 行; 库内 MAX 现在={db_max_date()}")
    return 0 if len(rows) > 0 and all(m.get("ok") for m in meta.values()) else 3


if __name__ == "__main__":
    raise SystemExit(main())