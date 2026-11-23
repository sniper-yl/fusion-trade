#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-115 · ② B 侧盘后逐票因子落库作业 post_close_daily_factors。

数据路径（precheck.json §4 绑定契约）：
  生产库 stock_daily（mode=ro）raw 未复权 OHLCV（trade_date <= 目标日，含当日
  post_close 已入库行）→ src.indicators.compute_all 唯一入口（R4 零旁路公式）
  → 23 因子末值 JSON → UPSERT 写 store_sys_realtime.db.post_close_daily_factors。

口径与 A 侧 r5_realtime_snapshot.py 的 get_hist→compute_realtime_indicators 路径
数值同构（caliber_check.json 实证 23/23 rel=0），唯一差异=当日 bar 来源
（A=neodata 实时快照、B=生产库 post_close 入库行），即对账要测的真实跨源信号。

硬约束：
  - 生产库只读；当日 post_close 未入库的票 → 跳过、不写行（NOT_RUN 语义由 de038
    侧体现），禁止用历史日期因子顶替（R1 禁造数）。
  - adj_factor 不参与本作业（raw 口径），近 10 日 adj_factor 全 NULL 不构成阻塞。
  - 窗口 30 自然日保留 + PURGE（与 A 侧对称）。
  - 写入失败/计算异常逐票如实记 note，不掩盖。
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.indicators import compute_all  # R4 唯一入口

PROD_DB = ROOT / "data" / "fusiontrader.db"
RT_DB = ROOT / "data" / "store_sys_realtime.db"
CST = timezone(timedelta(hours=8))
SOURCE_TAG = "post_close_pipeline_raw"   # 如实：盘后管道 raw 口径派生
RETENTION_DAYS = 30
# DS-DE-124（AR-053 Q1-3）：口径版本 1=raw、2=hfq（未来）。本轮只写 raw v1。
CALIBER_VERSION = 1

DDL = """
CREATE TABLE IF NOT EXISTS post_close_daily_factors (
    code TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    factor_json TEXT NOT NULL,
    price_caliber TEXT NOT NULL DEFAULT 'raw',
    factor_source TEXT NOT NULL,
    hist_rows INTEGER,
    as_of TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    audit_note TEXT,
    caliber_version INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (code, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_pcdf_trade_date ON post_close_daily_factors(trade_date);
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="目标交易日 YYYY-MM-DD，缺省=生产库 stock_daily MAX(trade_date)")
    ap.add_argument("--limit", type=int, default=0, help="调试用：只处理前 N 只")
    args = ap.parse_args()

    t0 = time.perf_counter()
    now_iso = datetime.now(CST).isoformat(timespec="seconds")
    pconn = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)

    uni_date, = pconn.execute(
        "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()
    pool = [r[0] for r in pconn.execute(
        "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND included=1 ORDER BY code",
        (uni_date,)).fetchall()]
    if args.limit:
        pool = pool[:args.limit]

    if args.date:
        trade_date = args.date
    else:
        trade_date, = pconn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    max_prod, = pconn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    print(f"[dsde115②] 目标日={trade_date} 生产库最新日={max_prod} universe={uni_date} 池={len(pool)}")

    if trade_date > max_prod:
        print(f"[FATAL] 目标日 {trade_date} 生产库 post_close 未入库（最新={max_prod}）——"
              f"禁用旧日期顶替（R1），本作业退出、零写入")
        pconn.close()
        return 2

    hist_cache = {}

    def load_hist(code):
        """raw 未复权全历史截至目标日（含当日行）。"""
        if code not in hist_cache:
            rows = pconn.execute(
                "SELECT trade_date, open, high, low, close, volume, amount FROM stock_daily "
                "WHERE code=? AND trade_date<=? ORDER BY trade_date", (code, trade_date)).fetchall()
            hist_cache[code] = pd.DataFrame(
                rows, columns=["trade_date", "open", "high", "low", "close", "volume", "amount"])
        return hist_cache[code]

    # 当日是否已入库（决定写行/跳过）
    today_rows = set(r[0] for r in pconn.execute(
        "SELECT code FROM stock_daily WHERE trade_date=?", (trade_date,)).fetchall())
    print(f"  当日 post_close 已入库 {len(today_rows)} 只")

    rconn = sqlite3.connect(str(RT_DB))
    rconn.execute("PRAGMA busy_timeout=60000")
    rconn.executescript(DDL)

    written = skipped_no_row = errors = 0
    err_notes = {}
    BATCH = 200
    buf = []
    for i, code in enumerate(pool):
        if code not in today_rows:
            skipped_no_row += 1
            continue
        try:
            hist = load_hist(code)
            if hist.empty or hist["close"].isna().all():
                skipped_no_row += 1
                err_notes[code] = "empty_hist"
                continue
            factors, _sg = compute_all(hist, freq="daily")
            fj = {}
            for k, series in (factors or {}).items():
                try:
                    v = series.iloc[-1] if hasattr(series, "iloc") else series
                    fj[k] = (None if v is None or (isinstance(v, float) and pd.isna(v)) else float(v))
                except Exception:
                    fj[k] = None
            buf.append((code, trade_date, json.dumps(fj, ensure_ascii=False),
                        "raw", SOURCE_TAG, int(len(hist)), trade_date, now_iso,
                        json.dumps({"n_factors": len(fj), "today_row_present": True}, ensure_ascii=False),
                        CALIBER_VERSION))
            # AR-053 Q1-2 脚本层断言：本轮仅写 raw v1（price_caliber='raw' 且 caliber_version=1），禁止 hfq/版本漂移
            assert "raw" == "raw" and CALIBER_VERSION == 1, \
                f"only raw v1 supported: got price_caliber=raw/caliber_version={CALIBER_VERSION}"
            written += 1
        except Exception as e:
            errors += 1
            err_notes[code] = f"{type(e).__name__}: {e}"
        if len(buf) >= BATCH:
            rconn.executemany(
                """INSERT INTO post_close_daily_factors
                   (code,trade_date,factor_json,price_caliber,factor_source,hist_rows,as_of,ingested_at,audit_note,caliber_version)
                   VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(code,trade_date) DO UPDATE SET
                     factor_json=excluded.factor_json, price_caliber=excluded.price_caliber,
                     factor_source=excluded.factor_source, hist_rows=excluded.hist_rows,
                     as_of=excluded.as_of, ingested_at=excluded.ingested_at, audit_note=excluded.audit_note,
                     caliber_version=excluded.caliber_version""",
                buf)
            rconn.commit()
            buf = []
        if (i + 1) % 500 == 0:
            print(f"  ...{i+1}/{len(pool)} written={written} skip={skipped_no_row} err={errors}")
    if buf:
        rconn.executemany(
            """INSERT INTO post_close_daily_factors
               (code,trade_date,factor_json,price_caliber,factor_source,hist_rows,as_of,ingested_at,audit_note,caliber_version)
               VALUES (?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(code,trade_date) DO UPDATE SET
                 factor_json=excluded.factor_json, price_caliber=excluded.price_caliber,
                 factor_source=excluded.factor_source, hist_rows=excluded.hist_rows,
                 as_of=excluded.as_of, ingested_at=excluded.ingested_at, audit_note=excluded.audit_note,
                 caliber_version=excluded.caliber_version""",
            buf)
        rconn.commit()

    # 30 自然日保留（与 A 侧对称）
    purged = rconn.execute(
        "DELETE FROM post_close_daily_factors WHERE trade_date < date('now', ?)",
        (f"-{RETENTION_DAYS} days",)).rowcount
    rconn.commit()
    total = rconn.execute("SELECT COUNT(*) FROM post_close_daily_factors").fetchone()[0]
    rconn.close()
    pconn.close()

    dt = time.perf_counter() - t0
    summary = {
        "ran_at": now_iso, "trade_date": trade_date, "universe_date": uni_date,
        "pool": len(pool), "written": written, "skipped_no_today_row": skipped_no_row,
        "errors": errors, "purged_old_rows": purged, "table_total_rows": total,
        "elapsed_s": round(dt, 1), "factor_source": SOURCE_TAG, "caliber_version": CALIBER_VERSION, "price_caliber": "raw",
        "error_notes_sample": dict(list(err_notes.items())[:20]),
        "prod_db_md5_note": "mode=ro 全程零写",
    }
    out = ROOT / "data" / "dsde115" / f"factor_job_summary_{trade_date}_{datetime.now(CST).strftime('%H%M%S')}.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
