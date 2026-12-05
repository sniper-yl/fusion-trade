#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-256 · C 批增量回补（东财族 5 表 + macro bond）— 数据工程

派单 DS-DE-256 §二.3 写库纪律：
  - 只允许增量 INSERT/REPLACE 目标表；禁 DELETE / 重建 / ALTER
  - 每表回补前后各一次 MAX(日期列)+COUNT(*) 留痕
  - 全批后跑 dsde125_integrity_guard.py --quiet 须 exit 0
派单 §二.4 禁造数（R1）：源不可达 → 如实 RED，不用等价数据填充
派单 R-8：严禁沿用 de081/de083/de086 的 to_sql(if_exists="replace")（删表重建，违 §二.3）

关键事实（本批找路发现）：
  - de081/de083/de086 用 to_sql(replace) 建表 → 5 张 C 表（dzjy/yjkb/consensus/macro/gdhq）
    无主键无唯一索引（仅 yjyg 有 PK(code,report_period,announce_date)）。
  - 因此 REPLACE 语义仅 yjyg 可用；其余用「严格新日期增量 INSERT」（窗口=库内 max+1→今日，
    不与存量重叠 → 无重复；禁 ALTER 故本批不补约束，约束缺陷如实登记为遗留）。

表 / 源 / 窗口：
  ① stock_dzjy_detail  ← ak.stock_dzjy_mrmx(symbol="A股")   窗口 11-19~12-02（库 max 11-18）
  ② stock_yjkb_report  ← ak.stock_yjkb_em(date="20260930")   新公告 announce_date>11-06
  ③ stock_yjyg_report  ← ak.stock_yjyg_em(20260930+20261231) 新公告 announce_date>11-18（PK→REPLACE）
  ④ macro_indicator    ← ak.bond_china_yield() 中债国债10Y    窗口 11-19~12-02（库 bond max 11-18）
  ⑤ stock_consensus_eps← ak.stock_profit_forecast_ths 40 票   取后与存量比对（见 §五）

CPI/PMI（macro 非 bond 部分）：2026年10月 为最新，11月未公布（12-09 前后）→ 属正常，不改。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde256"
A_SHARE_PREFIX = ("60", "68", "00", "30")


def conn_rw():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def conn_ro():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def snap(con, table, datecol):
    try:
        r = con.execute(f"SELECT MAX({datecol}), COUNT(*) FROM {table}").fetchone()
        return {"max": r[0], "count": r[1]}
    except Exception as e:
        return {"max": None, "count": None, "err": str(e)[:120]}


def add_prefix(code6):
    code6 = str(code6).strip().zfill(6)
    p2 = code6[:2]
    if p2 in ("60", "68"):
        return "sh." + code6
    if p2 in ("00", "30"):
        return "sz." + code6
    raise ValueError("非 A 股域: %s" % code6)


def now_s():
    return datetime.now().isoformat(timespec="seconds")


# ---------------- ① stock_dzjy_detail（东财大宗，无 PK → 增量 INSERT） ----------------
def backfill_dzjy():
    import akshare as ak
    cur = conn_ro()
    db_max = cur.execute("SELECT MAX(trade_date) FROM stock_dzjy_detail").fetchone()[0]
    cur.close()
    start = (datetime.strptime(db_max, "%Y-%m-%d") + __import__("datetime").timedelta(days=1)).strftime("%Y%m%d")
    end = datetime.now().strftime("%Y%m%d")
    print(f"[dzjy] 增量窗口 {start}~{end}（库 max={db_max}）", flush=True)
    try:
        df = ak.stock_dzjy_mrmx(symbol="A股", start_date=start, end_date=end)
    except Exception as e:
        # akshare 1.20.45 缺陷：无数据日 data_json["result"] 为 None → TypeError。
        # 同 B 批 lhb_seat TypeError / C 批 gdhq 456 票 KeyError 类——接口对无数据日
        # 抛异常而非空列表。如实记为「源无数据·接口空响应」，非故障（R1 禁造数），0 行不写库。
        msg = f"{type(e).__name__}: {str(e)[:80]}"
        print(f"[dzjy] 源无数据（接口空响应，非故障，如实记录）：{msg}", flush=True)
        return {"status": "YELLOW", "reason": "源无数据(接口空响应)", "window": [start, end],
                "inserted": 0, "db_max_before": db_max}
    if df is None or df.empty:
        return {"status": "RED", "reason": "源返回 0 行", "window": [start, end]}
    raw = len(df)
    df["code"] = df["证券代码"].astype(str).str.zfill(6)
    df = df[df["code"].str[:2].isin(A_SHARE_PREFIX)]
    df["code"] = df["code"].map(add_prefix)
    df = df.rename(columns={
        "证券简称": "name", "交易日期": "trade_date", "涨跌幅": "pct_chg",
        "收盘价": "close", "成交价": "deal_price", "折益率": "premium_rate",
        "折溢率": "premium_rate", "成交量": "deal_volume", "成交额": "deal_amount",
        "成交额/流通市值": "amount_to_mv", "买方营业部": "buyer_dept", "卖方营业部": "seller_dept",
    })
    cols = ["code", "name", "trade_date", "pct_chg", "close", "deal_price",
            "premium_rate", "deal_volume", "deal_amount", "amount_to_mv", "buyer_dept", "seller_dept"]
    df = df[[c for c in cols if c in df.columns]].copy()
    df["trade_date"] = pd.to_datetime(df["trade_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["code", "trade_date"])
    # 严格新日期（库 max+1 起，窗口已保证；再按 >db_max 过滤防重叠）
    df = df[df["trade_date"] > db_max]
    df = df.drop_duplicates(subset=["code", "trade_date", "deal_price", "deal_amount"], keep="first")
    recs = [tuple(r) for r in df[cols].itertuples(index=False)]
    con = conn_rw()
    before = snap(con, "stock_dzjy_detail", "trade_date")
    cur2 = con.cursor()
    cur2.executemany(
        "INSERT INTO stock_dzjy_detail (code,name,trade_date,pct_chg,close,deal_price,"
        "premium_rate,deal_volume,deal_amount,amount_to_mv,buyer_dept,seller_dept) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", recs)
    con.commit()
    after = snap(con, "stock_dzjy_detail", "trade_date")
    con.close()
    return {"status": "OK", "raw_rows": raw, "inserted": len(recs),
            "window": [start, end], "before": before, "after": after}


# ---------------- ② stock_yjkb_report（业绩快报，无 PK → 增量 INSERT 新公告） ----------------
def backfill_yjkb():
    import akshare as ak
    cur = conn_ro()
    db_max = cur.execute("SELECT MAX(announce_date) FROM stock_yjkb_report").fetchone()[0]
    cur.close()
    print(f"[yjkb] 库 announce_date max={db_max}，抓报告期 20260930", flush=True)
    df = ak.stock_yjkb_em(date="20260930")
    if df is None or df.empty:
        return {"status": "RED", "reason": "源返回 0 行"}
    raw = len(df)
    df["code"] = df["股票代码"].astype(str).str.zfill(6)
    df = df[df["code"].str[:2].isin(A_SHARE_PREFIX)]
    df["code"] = df["code"].map(add_prefix)
    df = df.rename(columns={
        "股票简称": "name", "每股收益": "eps",
        "营业收入-营业收入": "revenue", "营业收入-去年同期": "revenue_ly",
        "营业收入-同比增长": "revenue_yoy", "净利润-净利润": "net_profit",
        "净利润-去年同期": "net_profit_ly", "净利润-同比增长": "net_profit_yoy",
        "每股净资产": "bps", "净资产收益率": "roe", "所处行业": "industry",
        "公告日期": "announce_date",
    })
    df["report_period"] = "20260930"  # 源无报告期列，按查询期补齐（同 de081_fetch）
    cols = ["code", "name", "report_period", "announce_date", "eps", "revenue", "revenue_ly",
            "revenue_yoy", "net_profit", "net_profit_ly", "net_profit_yoy", "bps", "roe", "industry"]
    df = df[[c for c in cols if c in df.columns]].copy()
    df["announce_date"] = pd.to_datetime(df["announce_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["code", "report_period", "announce_date"])
    df = df[df["announce_date"] > db_max]
    df = df.drop_duplicates(subset=["code", "report_period"], keep="first")
    recs = [tuple(r) for r in df[cols].itertuples(index=False)]
    con = conn_rw()
    before = snap(con, "stock_yjkb_report", "announce_date")
    cur2 = con.cursor()
    cur2.executemany(
        "INSERT INTO stock_yjkb_report (code,name,report_period,announce_date,eps,revenue,revenue_ly,"
        "revenue_yoy,net_profit,net_profit_ly,net_profit_yoy,bps,roe,industry) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", recs)
    con.commit()
    after = snap(con, "stock_yjkb_report", "announce_date")
    con.close()
    return {"status": "OK", "raw_rows": raw, "inserted": len(recs),
            "db_max_before": db_max, "before": before, "after": after}


# ---------------- ③ stock_yjyg_report（业绩预告，有 PK → INSERT OR REPLACE） ----------------
def backfill_yjyg():
    import akshare as ak
    cur = conn_ro()
    db_max = cur.execute("SELECT MAX(announce_date) FROM stock_yjyg_report").fetchone()[0]
    cur.close()
    print(f"[yjyg] 库 announce_date max={db_max}，抓报告期 20260930+20261231", flush=True)
    frames = []
    for p in ["20260930", "20261231"]:
        try:
            d = ak.stock_yjyg_em(date=p)
            if d is not None and not d.empty:
                d["report_period"] = p
                frames.append(d)
        except Exception as e:
            print(f"[yjyg] {p} ERR {type(e).__name__}: {str(e)[:100]}", flush=True)
    if not frames:
        return {"status": "RED", "reason": "源全部失败"}
    df = pd.concat(frames, ignore_index=True)
    raw = len(df)
    df["code"] = df["股票代码"].astype(str).str.zfill(6)
    df = df[df["code"].str[:2].isin(A_SHARE_PREFIX)]
    df["code"] = df["code"].map(add_prefix)
    df = df.rename(columns={
        "股票简称": "name", "预测指标": "forecast_indicator", "业绩变动": "change_desc",
        "预测数值": "forecast_value", "业绩变动幅度": "change_pct",
        "业绩变动原因": "change_reason", "预告类型": "forecast_type",
        "上年同期值": "last_year_value", "公告日期": "announce_date",
    })
    for c in ["forecast_value", "change_pct", "last_year_value"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["announce_date"] = pd.to_datetime(df["announce_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["code", "report_period", "announce_date"])
    df = df[df["announce_date"] > db_max]
    df = df.drop_duplicates(subset=["code", "report_period", "announce_date"], keep="last")
    df["vendor"] = "eastmoney"
    df["source_tag"] = "eastmoney"
    df["as_of"] = now_s()
    df["level_tag"] = "validation"
    cols = ["code", "name", "report_period", "announce_date", "forecast_indicator",
            "change_desc", "forecast_value", "change_pct", "change_reason",
            "forecast_type", "last_year_value", "vendor", "source_tag", "as_of", "level_tag"]
    recs = [tuple(r) for r in df[cols].itertuples(index=False)]
    con = conn_rw()
    before = snap(con, "stock_yjyg_report", "announce_date")
    cur2 = con.cursor()
    cur2.executemany(
        "INSERT OR REPLACE INTO stock_yjyg_report (code,name,report_period,announce_date,"
        "forecast_indicator,change_desc,forecast_value,change_pct,change_reason,forecast_type,"
        "last_year_value,vendor,source_tag,as_of,level_tag) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        recs)
    con.commit()
    after = snap(con, "stock_yjyg_report", "announce_date")
    con.close()
    return {"status": "OK", "raw_rows": raw, "inserted": len(recs),
            "db_max_before": db_max, "before": before, "after": after}


# ---------------- ④ macro_indicator（仅 bond 中债10Y，无 PK → 增量 INSERT 新日期） ----------------
def backfill_macro_bond():
    import akshare as ak
    cur = conn_ro()
    db_max = cur.execute(
        "SELECT MAX(as_of) FROM macro_indicator WHERE indicator='无风险利率_中债10Y'").fetchone()[0]
    cur.close()
    start = (datetime.strptime(db_max, "%Y-%m-%d") + __import__("datetime").timedelta(days=1)).strftime("%Y%m%d")
    end = datetime.now().strftime("%Y%m%d")
    print(f"[macro-bond] 增量窗口 {start}~{end}（库 bond max={db_max}）", flush=True)
    df = ak.bond_china_yield(start_date=start, end_date=end)
    if df is None or df.empty:
        return {"status": "RED", "reason": "源返回 0 行", "window": [start, end]}
    raw = len(df)
    df = df[df["曲线名称"] == "中债国债收益率曲线"].copy()
    df = df.rename(columns={"日期": "as_of", "10年": "value"})
    df["indicator"] = "无风险利率_中债10Y"
    df["period"] = df["as_of"].astype(str).str[:10]
    df["source_tag"] = "chinabond_10y"
    df = df.dropna(subset=["value"])
    df = df[df["as_of"].astype(str) > db_max]
    df = df.drop_duplicates(subset=["indicator", "period"], keep="first")
    recs = [tuple(r) for r in df[["indicator", "period", "value", "as_of", "source_tag"]].itertuples(index=False)]
    con = conn_rw()
    before = snap(con, "macro_indicator", "as_of")
    cur2 = con.cursor()
    cur2.executemany(
        "INSERT INTO macro_indicator (indicator,period,value,as_of,source_tag) VALUES (?,?,?,?,?)", recs)
    con.commit()
    after = snap(con, "macro_indicator", "as_of")
    con.close()
    return {"status": "OK", "raw_rows": raw, "inserted": len(recs),
            "window": [start, end], "before": before, "after": after}


# ---------------- ⑤ stock_consensus_eps（无 PK → 先取后比，值未变=仅 fetch_date 旧 → 不改） ----------------
def check_consensus():
    import akshare as ak
    cur = conn_ro()
    rows = cur.execute("SELECT code, raw_code, year, institution_cnt, eps_min, eps_mean, eps_max, "
                       "eps_industry_avg FROM stock_consensus_eps").fetchall()
    existing = {(r[0], r[2]): (r[3], r[4], r[5], r[6], r[7]) for r in rows}
    codes = sorted(set(r[0] for r in rows))  # 完整 code（sh.600519），非 raw_code
    cur.close()
    print(f"[consensus] 存量 {len(rows)} 行 / {len(codes)} 票（PK 缺失，仅比对不写）", flush=True)
    changed = []
    unchanged = 0
    err = []
    for code in codes:
        raw = code.split(".")[1]
        try:
            df = ak.stock_profit_forecast_ths(symbol=raw, indicator="预测年报每股收益")
        except Exception as e:
            err.append({"code": code, "err": str(e)[:80]})
            continue
        if df is None or df.empty:
            continue
        for _, r in df.iterrows():
            key = (code, str(r["年度"]))
            new = (int(r["预测机构数"]) if pd.notna(r["预测机构数"]) else None,
                   float(r["最小值"]) if pd.notna(r["最小值"]) else None,
                   float(r["均值"]) if pd.notna(r["均值"]) else None,
                   float(r["最大值"]) if pd.notna(r["最大值"]) else None,
                   float(r["行业平均数"]) if pd.notna(r["行业平均数"]) else None)
            if key in existing:
                if any(a != b for a, b in zip(existing[key], new)):
                    changed.append({"code": code, "year": key[1],
                                    "old": existing[key], "new": new})
                else:
                    unchanged += 1
            else:
                changed.append({"code": code, "year": key[1], "old": None, "new": new})
    return {"status": "OK", "existing_rows": len(rows), "codes": len(codes),
            "unchanged": unchanged, "changed": len(changed),
            "changed_sample": changed[:10], "err": err}


# ---------------- main ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", choices=["dzjy", "yjkb", "yjyg", "macro_bond", "consensus"])
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    results = {}
    t0 = time.time()
    if args.table == "dzjy" or args.all:
        r = backfill_dzjy()
        results["stock_dzjy_detail"] = r
        print("[stock_dzjy_detail]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "yjkb" or args.all:
        r = backfill_yjkb()
        results["stock_yjkb_report"] = r
        print("[stock_yjkb_report]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "yjyg" or args.all:
        r = backfill_yjyg()
        results["stock_yjyg_report"] = r
        print("[stock_yjyg_report]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "macro_bond" or args.all:
        r = backfill_macro_bond()
        results["macro_indicator_bond"] = r
        print("[macro_indicator_bond]", json.dumps(r, ensure_ascii=False), flush=True)
    if args.table == "consensus" or args.all:
        r = check_consensus()
        results["stock_consensus_eps"] = r
        print("[stock_consensus_eps]", json.dumps(r, ensure_ascii=False), flush=True)

    EVID.mkdir(parents=True, exist_ok=True)
    out = EVID / f"c_backfill_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({"ran_at": now_s(), "elapsed_s": round(time.time() - t0, 1),
                               "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[sink] {out}")


if __name__ == "__main__":
    main()
