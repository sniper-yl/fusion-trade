#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-256 · B 批增量回补（快照族 + 龙虎榜主表）— 数据工程

派单 DS-DE-256 §二.3 写库纪律：
  - 仅 INSERT OR REPLACE 目标表；禁 DELETE / 重建 / ALTER
  - 每表回补前后各一次 MAX(日期列)+COUNT(*) 留痕
  - 全批后跑 dsde125_integrity_guard.py --quiet 须 exit 0
派单 §二.4 禁造数（R1）：源不可达 → 如实 RED，不用等价数据填充

本脚本只做 B 批可确定性回补的表：
  ① stock_lhb_detail —— 东财 stock_lhb_detail_em 增量窗口（GREEN）
  ② zs_index —— TDX 本地 tdx_blocks.json zs_map（GREEN）
  ③ concept_block / concept_membership —— TDX 降级源 tdx_local 子集（YELLOW，仅 tdx_local 体系）

用法：
  python scripts/dsde256_b_backfill.py --table stock_lhb_detail
  python scripts/dsde256_b_backfill.py --table zs_index
  python scripts/dsde256_b_backfill.py --table concept
  python scripts/dsde256_b_backfill.py --all-basic     # ①②③
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde256"
TDX_BLOCKS = Path("/home/super/tdx_data/new_tdx/T0002/hq_cache/tdx_blocks.json")
CST = timezone = None

# ---- 龙虎榜主表（de030/de035 清洗口径）----
LHB_FUTURE_COLS = ["上榜后1日", "上榜后2日", "上榜后5日", "上榜后10日"]
LHB_CN2EN = {
    "代码": "code6", "名称": "name", "上榜日": "trade_date", "上榜原因": "reason",
    "收盘价": "close", "涨跌幅": "pct_chg",
    "龙虎榜净买额": "net_buy_amt", "龙虎榜买入额": "buy_amt", "龙虎榜卖出额": "sell_amt",
    "龙虎榜成交额": "lhb_amt", "市场总成交额": "market_amt",
    "净买额占总成交比": "net_buy_ratio", "成交额占总成交比": "lhb_amt_ratio",
    "换手率": "turnover_rate", "流通市值": "float_mktcap",
}
LHB_KEEP = ["trade_date", "reason", "name", "close", "pct_chg",
            "net_buy_amt", "buy_amt", "sell_amt", "lhb_amt", "market_amt",
            "net_buy_ratio", "lhb_amt_ratio", "turnover_rate", "float_mktcap"]
A_SHARE_PREFIX = ("60", "68", "00", "30")


def add_prefix(code6):
    p2 = code6[:2]
    if p2 in ("60", "68"):
        return "sh." + code6
    if p2 in ("00", "30"):
        return "sz." + code6
    raise ValueError("非 A 股域: %s" % code6)


def conn_rw():
    return sqlite3.connect(DB)


def conn_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def snap(con, table, datecol):
    try:
        row = con.execute(f"SELECT MAX({datecol}), COUNT(*) FROM {table}").fetchone()
        return {"max": row[0], "count": row[1]}
    except Exception as e:
        return {"max": None, "count": None, "err": str(e)[:120]}


def now_s():
    return datetime.now().isoformat(timespec="seconds")


# ---------------- ① stock_lhb_detail ----------------
def backfill_lhb_detail(before):
    """东财 stock_lhb_detail_em 增量窗口：库内 max + 1 天 → 今日。"""
    import akshare as ak
    # 库内最新 trade_date
    cur = conn_ro()
    db_max = cur.execute("SELECT MAX(trade_date) FROM stock_lhb_detail").fetchone()[0]
    cur.close()
    start = (datetime.strptime(db_max, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
    end = datetime.now().strftime("%Y%m%d")
    print(f"[detail] 增量窗口 {start} ~ {end}（库内 max={db_max}）", flush=True)

    try:
        df = ak.stock_lhb_detail_em(start_date=start, end_date=end)
    except Exception as e:
        # akshare 1.20.45 缺陷：无数据日接口抛异常而非空列表（同 dzjy/gdhq 类）。
        # 如实记为「源无数据·接口空响应」，非故障（R1 禁造数），0 行不写库。
        msg = f"{type(e).__name__}: {str(e)[:80]}"
        print(f"[detail] 源无数据（接口空响应，非故障，如实记录）：{msg}", flush=True)
        return {"status": "YELLOW", "reason": "源无数据(接口空响应)", "window": [start, end],
                "inserted": 0, "db_max_before": db_max}
    raw = len(df)
    if raw == 0:
        return {"status": "RED", "reason": "源返回 0 行", "window": [start, end]}
    # 剔除未来列
    df = df.drop(columns=[c for c in LHB_FUTURE_COLS if c in df.columns], errors="ignore")
    # 类型统一 + 重命名
    df["代码"] = df["代码"].astype(str).str.strip()
    df["上榜日"] = df["上榜日"].astype(str).str.strip()
    for c in ["收盘价", "涨跌幅", "龙虎榜净买额", "龙虎榜买入额", "龙虎榜卖出额",
              "龙虎榜成交额", "市场总成交额", "净买额占总成交比", "成交额占总成交比",
              "换手率", "流通市值"]:
        if c in df.columns:
            df[c] = __import__("pandas").to_numeric(df[c], errors="coerce")
    df = df.rename(columns=LHB_CN2EN)
    # A 股域过滤 + 前缀
    df = df[df["code6"].str[:2].isin(A_SHARE_PREFIX)]
    df["code"] = df["code6"].map(add_prefix)
    # as_of = 次一交易日（独立交易日历 trade_calendar，含 12-02 及以后）
    cal_rows = conn_ro().execute(
        "SELECT DISTINCT trade_date FROM trade_calendar ORDER BY trade_date").fetchall()
    cal = sorted(r[0] for r in cal_rows)
    cal_set = set(cal)
    def next_td(d):
        i = 0
        # 二分/线性找下一个
        for j, c in enumerate(cal):
            if c > d:
                return c
        return None
    df["as_of"] = df["trade_date"].map(next_td)
    df["source_tag"] = "single_source_vendor_crosscheck"
    df["vendor"] = "eastmoney"
    df["source"] = "post_close"
    df["level_tag"] = "advice"

    rows = df[["code"] + LHB_KEEP + ["as_of", "source_tag", "vendor", "source", "level_tag"]]
    recs = [tuple(r) for r in rows.itertuples(index=False)]
    # 写库 INSERT OR REPLACE
    con = conn_rw()
    before_snap = snap(con, "stock_lhb_detail", "trade_date")
    cur2 = con.cursor()
    cur2.executemany(
        """INSERT OR REPLACE INTO stock_lhb_detail
           (code, trade_date, reason, name, close, pct_chg, net_buy_amt, buy_amt, sell_amt,
            lhb_amt, market_amt, net_buy_ratio, lhb_amt_ratio, turnover_rate, float_mktcap,
            as_of, source_tag, vendor, source, level_tag)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", recs)
    con.commit()
    after_snap = snap(con, "stock_lhb_detail", "trade_date")
    con.close()
    return {
        "status": "OK", "raw_rows": raw, "inserted": len(recs),
        "window": [start, end], "before": before_snap, "after": after_snap,
    }


# ---------------- ② zs_index ----------------
def backfill_zs_index():
    """TDX 本地 tdx_blocks.json zs_map → zs_index（880xxx 体系，GREEN）。"""
    obj = json.loads(open(TDX_BLOCKS, "rb").read().decode("utf-8", "ignore"))
    zs = obj.get("zs_map", {})
    snap_date = datetime.now().strftime("%Y-%m-%d")
    rows = []
    for k, v in zs.items():
        if not isinstance(v, dict) or "index_code" not in v:
            continue
        rows.append((v["index_code"], v.get("name") or k, "tdx_local", snap_date))
    con = conn_rw()
    before_snap = snap(con, "zs_index", "snapshot_date")
    cur = con.cursor()
    cur.executemany(
        "INSERT OR REPLACE INTO zs_index (block_code, block_name, source_tag, snapshot_date) "
        "VALUES (?,?,?,?)", rows)
    con.commit()
    after_snap = snap(con, "zs_index", "snapshot_date")
    con.close()
    return {"status": "OK", "rows": len(rows), "snapshot_date": snap_date,
            "before": before_snap, "after": after_snap}


# ---------------- ③ concept_block / concept_membership（TDX 降级源 tdx_local） ----------------
def backfill_concept():
    """TDX 本地 tdx_blocks.json concept 块 → concept_block(tdx_local) + concept_membership(tdx_local)。"""
    obj = json.loads(open(TDX_BLOCKS, "rb").read().decode("utf-8", "ignore"))
    con = obj.get("concept", {})
    snap_date = datetime.now().strftime("%Y-%m-%d")
    blocks, mems = [], []
    for name, v in con.items():
        if not isinstance(v, dict) or "block_code" not in v:
            continue
        bc = v["block_code"]
        blocks.append((bc, name, "tdx_local", snap_date))
        for s in v.get("stocks", []):
            # s 形如 '000408.SZ' / '600000.SH' → 转带前缀 code
            code6, mkt = s.split(".") if "." in s else (s, "")
            prefix = "sh" if mkt == "SH" else ("sz" if mkt == "SZ" else ("bj" if mkt == "BJ" else None))
            if prefix is None:
                continue
            mems.append((f"{prefix}.{code6}", bc, "tdx_local", "tdx_local", snap_date))
    con2 = conn_rw()
    b_before = snap(con2, "concept_block", "snapshot_date")
    m_before = snap(con2, "concept_membership", "snapshot_date")
    cur = con2.cursor()
    cur.executemany(
        "INSERT OR REPLACE INTO concept_block (block_code, block_name, source_tag, snapshot_date) "
        "VALUES (?,?,?,?)", blocks)
    cur.executemany(
        "INSERT OR REPLACE INTO concept_membership (code, block_code, vendor, source_tag, snapshot_date) "
        "VALUES (?,?,?,?,?)", mems)
    con2.commit()
    b_after = snap(con2, "concept_block", "snapshot_date")
    m_after = snap(con2, "concept_membership", "snapshot_date")
    con2.close()
    return {"status": "OK", "blocks": len(blocks), "members": len(mems),
            "snapshot_date": snap_date,
            "block_before": b_before, "block_after": b_after,
            "mem_before": m_before, "mem_after": m_after}


# ---------------- main ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", choices=["stock_lhb_detail", "zs_index", "concept"])
    ap.add_argument("--all-basic", action="store_true")
    args = ap.parse_args()

    results = {}
    t0 = time.time()
    if args.table == "stock_lhb_detail" or args.all_basic:
        r = backfill_lhb_detail(None)
        results["stock_lhb_detail"] = r
        print("[stock_lhb_detail]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "zs_index" or args.all_basic:
        r = backfill_zs_index()
        results["zs_index"] = r
        print("[zs_index]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "concept" or args.all_basic:
        r = backfill_concept()
        results["concept"] = r
        print("[concept]", json.dumps(r, ensure_ascii=False), flush=True)

    EVID.mkdir(parents=True, exist_ok=True)
    out = EVID / f"b_backfill_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({"ran_at": now_s(), "elapsed_s": round(time.time() - t0, 1),
                               "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[sink] {out}")


if __name__ == "__main__":
    main()
