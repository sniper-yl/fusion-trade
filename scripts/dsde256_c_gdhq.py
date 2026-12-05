#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-256 · C 批 · stock_gdhq_change 股东增减持增量回补 — 数据工程

源：ak.stock_share_hold_change_sse（上交所董监高变动，按票取全历史）。
窗口：库内 change_date max（11-18）+1 → 今日（12-02）。
表无 PK（to_sql 损伤）→ 仅严格新日期增量 INSERT，禁 DELETE/ALTER。
断点续跑：data/dsde256/c_gdhq_progress.json（已完成 code 集合，每票提交）。
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde256"
A_SHARE_PREFIX = ("60", "68")


def conn_rw():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def conn_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def snap(con, table, datecol):
    r = con.execute(f"SELECT MAX({datecol}), COUNT(*) FROM {table}").fetchone()
    return {"max": r[0], "count": r[1]}


def main():
    import akshare as ak
    cur = conn_ro()
    db_max = cur.execute("SELECT MAX(change_date) FROM stock_gdhq_change").fetchone()[0]
    # SSE 股票池：stock_meta sh.6 域（含在/退市，董监高变动全历史都算）
    codes = [r[0] for r in cur.execute(
        "SELECT code FROM stock_meta WHERE code LIKE 'sh.6%' ORDER BY code").fetchall()]
    cur.close()
    print(f"[gdhq] 池 {len(codes)} 票，库 change_date max={db_max}，窗口 {db_max}~2026-12-02", flush=True)

    PROGRESS = EVID / "c_gdhq_progress.json"
    done = set()
    if PROGRESS.exists():
        try:
            done = set(json.loads(PROGRESS.read_text(encoding="utf-8"))["done"])
        except Exception:
            done = set()

    total = 0
    err = []
    t0 = time.time()
    con = conn_rw()
    before = snap(con, "stock_gdhq_change", "change_date")
    for i, code in enumerate(codes):
        if code in done:
            continue
        raw = code.split(".")[1]
        try:
            df = ak.stock_share_hold_change_sse(symbol=raw)
        except Exception as e:
            err.append({"code": code, "err": type(e).__name__ + ": " + str(e)[:60]})
            done.add(code)
            PROGRESS.write_text(json.dumps({"done": sorted(done), "updated_at": datetime.now().isoformat(timespec="seconds")},
                                           ensure_ascii=False), encoding="utf-8")
            continue
        if df is None or df.empty:
            done.add(code)
            continue
        df = df.copy()
        df["code"] = code
        df = df.rename(columns={
            "公司名称": "name", "姓名": "person_name", "职务": "position",
            "本次变动前持股数": "shares_before", "变动数": "change_shares",
            "本次变动平均价格": "avg_price", "变动后持股数": "shares_after",
            "变动原因": "change_reason", "变动日期": "change_date", "填报日期": "filing_date",
        })
        df["change_date"] = pd.to_datetime(df["change_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        df = df.dropna(subset=["code", "change_date"])
        df = df[df["change_date"] > db_max]
        df = df.drop_duplicates(subset=["code", "person_name", "change_date", "change_shares"], keep="first")
        if not df.empty:
            recs = [tuple(r) for r in df[["code", "name", "person_name", "position", "shares_before",
                                          "change_shares", "avg_price", "shares_after", "change_reason",
                                          "change_date", "filing_date"]].itertuples(index=False)]
            con.cursor().executemany(
                "INSERT INTO stock_gdhq_change (code,name,person_name,position,shares_before,"
                "change_shares,avg_price,shares_after,change_reason,change_date,filing_date) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)", recs)
            con.commit()
            total += len(recs)
        done.add(code)
        PROGRESS.write_text(json.dumps({"done": sorted(done), "updated_at": datetime.now().isoformat(timespec="seconds")},
                                       ensure_ascii=False), encoding="utf-8")
        if (i + 1) % 200 == 0:
            print(f"  [{i+1}/{len(codes)}] done={len(done)} total={total} err={len(err)} "
                  f"elapsed={round(time.time()-t0,1)}s", flush=True)

    after = snap(con, "stock_gdhq_change", "change_date")
    con.close()
    out = EVID / f"c_gdhq_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({
        "ran_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_s": round(time.time() - t0, 1), "pool": len(codes),
        "inserted": total, "err_count": len(err), "err_sample": err[:10],
        "before": before, "after": after,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"inserted": total, "err_count": len(err), "before": before, "after": after},
                     ensure_ascii=False), flush=True)
    print(f"[sink] {out}")


if __name__ == "__main__":
    main()
