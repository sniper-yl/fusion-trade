#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-256 · B 批 · stock_lhb_seat 席位明细增量回补 — 数据工程

绕过 akshare 1.20.45 `stock_lhb_stock_detail_em` 无数据日 TypeError 缺陷：
  用 stock_lhb_detail 的 (code, trade_date) 上榜组定位真上榜日（非凭异常猜），
  捕获 TypeError = 该上榜组无席位数据 → 如实跳过并登记（不映射为 no_data 伪造）。

沿用既有口径（11-11 快照）：
  - seat_type: 机构专用→institution；其余（含股通专用）→brokerage（既有口径，非 other）
  - as_of = 次一交易日（trade_calendar is_open=1）
  - CHECK: sh.6/sz.0/sz.3 域、rank 1-5、net_amt NOT NULL、as_of > trade_date

写库纪律：仅 INSERT OR REPLACE；禁 DELETE/重建/ALTER；前后 MAX(日期列)+COUNT(*) 留痕。
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde256"
WINDOW_START = "2026-11-12"
WINDOW_END = "2026-12-01"


def conn_rw():
    return sqlite3.connect(DB)


def conn_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def snap(con, table, datecol):
    r = con.execute(f"SELECT MAX({datecol}), COUNT(*) FROM {table}").fetchone()
    return {"max": r[0], "count": r[1]}


def seat_type_of(seat):
    return "institution" if seat == "机构专用" else "brokerage"


def main():
    import akshare as ak
    import pandas as pd

    cur = conn_ro()
    # as_of：每 trade_date 的次一交易日（逐日，因窗口跨 14 个交易日）
    cal = [r[0] for r in cur.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? ORDER BY trade_date",
        (WINDOW_START,)).fetchall()]
    # 已完成日期（断点续跑）
    PROGRESS = EVID / "b_seat_progress.json"
    done_days = set()
    if PROGRESS.exists():
        try:
            done_days = set(json.loads(PROGRESS.read_text(encoding="utf-8"))["done_days"])
        except Exception:
            done_days = set()
    # 待处理日期：窗口内、且库内 max < 该日（避免重复）
    db_days = set(r[0] for r in conn_ro().execute(
        "SELECT DISTINCT trade_date FROM stock_lhb_seat").fetchall())
    target_days = sorted(set(cal) & set(r[0] for r in conn_ro().execute(
        f"SELECT DISTINCT trade_date FROM stock_lhb_detail "
        f"WHERE trade_date>='{WINDOW_START}' AND trade_date<='{WINDOW_END}'").fetchall()))
    cur.close()

    def next_td(d):
        for c in cal:
            if c > d:
                return c
        return None

    total_inserted = 0
    all_skip = []
    t0 = time.time()
    con = conn_rw()
    before = snap(con, "stock_lhb_seat", "trade_date")

    for td in target_days:
        if td in done_days or td in db_days:
            continue  # 已完成或已有数据，跳过
        asof = next_td(td)
        if not asof:
            all_skip.append({"td": td, "why": "no_next_td"})
            continue
        combos = conn_ro().execute(
            """SELECT code FROM stock_lhb_detail WHERE trade_date=?
               AND (code LIKE 'sh.6%' OR code LIKE 'sz.0%' OR code LIKE 'sz.3%')
               ORDER BY code""", (td,)).fetchall()
        day_recs = []
        day_skip = []
        for (code_full,) in combos:
            raw = code_full.split(".")[1]
            for flag, direction in [("买入", "buy"), ("卖出", "sell")]:
                try:
                    df = ak.stock_lhb_stock_detail_em(symbol=raw, date=td.replace("-", ""), flag=flag)
                except TypeError:
                    day_skip.append({"code": code_full, "td": td, "flag": flag, "why": "typeerror_no_data"})
                    continue
                except Exception as e:
                    day_skip.append({"code": code_full, "td": td, "flag": flag,
                                     "why": type(e).__name__, "err": str(e)[:80]})
                    continue
                if df is None or df.empty:
                    continue
                for _, r in df.iterrows():
                    seat = str(r.get("交易营业部名称") or "").strip()
                    if not seat:
                        continue
                    rank = r.get("序号")
                    if rank is None or pd.isna(rank):
                        continue
                    rank = int(rank)
                    if not (1 <= rank <= 5):
                        continue
                    buy = r.get("买入金额"); sell = r.get("卖出金额"); net = r.get("净额")
                    day_recs.append({
                        "code": code_full, "trade_date": td,
                        "reason": str(r.get("类型") or ""),
                        "direction": direction, "rank": rank, "seat_name": seat,
                        "seat_type": seat_type_of(seat),
                        "buy_amt": float(buy) if pd.notna(buy) else None,
                        "sell_amt": float(sell) if pd.notna(sell) else None,
                        "net_amt": float(net) if pd.notna(net) else 0.0,
                        "buy_ratio": float(r.get("买入金额-占总成交比例")) if pd.notna(r.get("买入金额-占总成交比例")) else None,
                        "sell_ratio": float(r.get("卖出金额-占总成交比例")) if pd.notna(r.get("卖出金额-占总成交比例")) else None,
                        "as_of": asof, "source": "post_close",
                        "source_tag": "single_source_official", "level_tag": "advice",
                    })
                time.sleep(0.1)
        # 逐日写库 + 立即提交（断点续跑不丢已完成日）
        if day_recs:
            cur2 = con.cursor()
            cur2.executemany(
                """INSERT OR REPLACE INTO stock_lhb_seat
                   (code, trade_date, reason, direction, rank, seat_name, seat_type,
                    buy_amt, sell_amt, net_amt, buy_ratio, sell_ratio, vendor_seq,
                    as_of, source, source_tag, level_tag)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [(r["code"], r["trade_date"], r["reason"], r["direction"], r["rank"], r["seat_name"],
                  r["seat_type"], r["buy_amt"], r["sell_amt"], r["net_amt"], r["buy_ratio"], r["sell_ratio"],
                  None, r["as_of"], r["source"], r["source_tag"], r["level_tag"]) for r in day_recs])
            con.commit()
            total_inserted += len(day_recs)
        all_skip.extend(day_skip)
        done_days.add(td)
        PROGRESS.write_text(json.dumps({"done_days": sorted(done_days),
                                        "updated_at": datetime.now().isoformat(timespec="seconds")},
                                       ensure_ascii=False), encoding="utf-8")
        print(f"[day {td}] recs={len(day_recs)} skip={len(day_skip)} total={total_inserted}",
              flush=True)

    after = snap(con, "stock_lhb_seat", "trade_date")
    con.close()

    out = EVID / f"b_seat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({
        "ran_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_s": round(time.time() - t0, 1),
        "window": [WINDOW_START, WINDOW_END],
        "done_days": sorted(done_days), "inserted": total_inserted, "skipped": len(all_skip),
        "before": before, "after": after,
        "skip_sample": all_skip[:10],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"done_days": sorted(done_days), "inserted": total_inserted,
                      "skipped": len(all_skip), "before": before, "after": after},
                     ensure_ascii=False))
    print(f"[sink] {out}")


if __name__ == "__main__":
    main()
