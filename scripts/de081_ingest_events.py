#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-081 · 业绩快报 + 股东增减持 + 大宗交易入库（DS-DE-008 六步）

三表：
- stock_yjkb_report: 业绩快报（东财单源）
- stock_gdhq_change: 股东/董监高增减持（上交所 SSE 单源；深交所 502 失败）
- stock_dzjy_detail: 大宗交易（东财单源）

registry 3 组 exhibit/validation（共 6 行）
"""
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de081")


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def table_fingerprint(conn, table):
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
        'FROM data_source_registry ORDER BY name'
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_tables_fingerprint(conn):
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fingerprint(conn, t) for t in tables}


def write_fingerprint(fp, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def add_prefix(code):
    code = str(code).zfill(6)
    if code.startswith(("6", "5")):
        return "sh." + code
    elif code.startswith(("0", "3", "2", "1")):
        return "sz." + code
    elif code.startswith(("8", "4", "9")):
        return "bj." + code
    return code


def prepare_data():
    """准备三表数据"""
    print("[数据准备] 清洗三源...")

    # 1. 业绩快报
    yjkb = pd.read_parquet(WORK / "yjkb.parquet")
    yjkb["code"] = yjkb["股票代码"].apply(add_prefix)
    yjkb = yjkb.rename(columns={
        "股票简称": "name",
        "每股收益": "eps",
        "营业收入-营业收入": "revenue",
        "营业收入-去年同期": "revenue_ly",
        "营业收入-同比增长": "revenue_yoy",
        "净利润-净利润": "net_profit",
        "净利润-去年同期": "net_profit_ly",
        "净利润-同比增长": "net_profit_yoy",
        "每股净资产": "bps",
        "净资产收益率": "roe",
        "所处行业": "industry",
        "公告日期": "announce_date",
        "报告期": "report_period",
    })
    yjkb_out = yjkb[["code", "name", "report_period", "announce_date",
                      "eps", "revenue", "revenue_ly", "revenue_yoy",
                      "net_profit", "net_profit_ly", "net_profit_yoy",
                      "bps", "roe", "industry"]].copy()
    yjkb_out = yjkb_out.drop_duplicates(subset=["code", "report_period"], keep="first")
    print(f"  业绩快报: {yjkb_out.shape[0]} 行，报告期 {yjkb_out['report_period'].min()}~{yjkb_out['report_period'].max()}")

    # 2. 股东增减持（上交所 SSE 董监高变动；剔除巨潮股本变动，因其非增减持）
    sse = pd.read_parquet(WORK / "gdhq_sse.parquet")
    sse["code"] = sse["公司代码"].apply(add_prefix)
    sse = sse.rename(columns={
        "公司名称": "name",
        "姓名": "person_name",
        "职务": "position",
        "本次变动前持股数": "shares_before",
        "变动数": "change_shares",
        "本次变动平均价格": "avg_price",
        "变动后持股数": "shares_after",
        "变动原因": "change_reason",
        "变动日期": "change_date",
        "填报日期": "filing_date",
    })
    gdhq_out = sse[["code", "name", "person_name", "position",
                     "shares_before", "change_shares", "avg_price", "shares_after",
                     "change_reason", "change_date", "filing_date"]].copy()
    gdhq_out["change_date"] = pd.to_datetime(gdhq_out["change_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    gdhq_out["filing_date"] = pd.to_datetime(gdhq_out["filing_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    gdhq_out = gdhq_out.dropna(subset=["code", "change_date"])
    gdhq_out = gdhq_out.drop_duplicates(subset=["code", "person_name", "change_date", "change_shares"], keep="first")
    print(f"  股东增减持: {gdhq_out.shape[0]} 行，变动日期 {gdhq_out['change_date'].min()}~{gdhq_out['change_date'].max()}")

    # 3. 大宗交易
    dzjy = pd.read_parquet(WORK / "dzjy.parquet")
    dzjy["code"] = dzjy["证券代码"].apply(add_prefix)
    dzjy = dzjy.rename(columns={
        "证券简称": "name",
        "交易日期": "trade_date",
        "涨跌幅": "pct_chg",
        "收盘价": "close",
        "成交价": "deal_price",
        "折益率": "premium_rate",
        "折溢率": "premium_rate",
        "成交量": "deal_volume",
        "成交额": "deal_amount",
        "成交额/流通市值": "amount_to_mv",
        "买方营业部": "buyer_dept",
        "卖方营业部": "seller_dept",
    })
    dzjy_cols = ["code", "name", "trade_date", "pct_chg", "close", "deal_price",
                 "premium_rate", "deal_volume", "deal_amount", "amount_to_mv",
                 "buyer_dept", "seller_dept"]
    dzjy_out = dzjy[[c for c in dzjy_cols if c in dzjy.columns]].copy()
    dzjy_out["trade_date"] = pd.to_datetime(dzjy_out["trade_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    dzjy_out = dzjy_out.dropna(subset=["code", "trade_date"])
    dzjy_out = dzjy_out.drop_duplicates(subset=["code", "trade_date", "deal_price", "deal_amount"], keep="first")
    print(f"  大宗交易: {dzjy_out.shape[0]} 行，交易日期 {dzjy_out['trade_date'].min()}~{dzjy_out['trade_date'].max()}")

    return yjkb_out, gdhq_out, dzjy_out


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    replica_path = WORK / f"replica_de081_{ts}.db"
    fp_before_path = WORK / f"fingerprint_before_de081_{ts}.json"
    fp_after_path = WORK / f"fingerprint_after_de081_{ts}.json"
    fp_diff_path = WORK / f"fingerprint_diff_de081_{ts}.json"
    anchor_path = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_de081_{ts}.json"

    print(f"=== DS-DE-081 六步写库 ({ts}) ===")

    yjkb_out, gdhq_out, dzjy_out = prepare_data()

    # 步骤 1：备份
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_de081", keep=2)
    print(f"  备份完成: {backup_path.stat().st_size / 1024**2:.1f} MB, md5: {md5_file(backup_path)}")

    DDL = {
        "stock_yjkb_report": """
            CREATE TABLE IF NOT EXISTS stock_yjkb_report (
                code TEXT NOT NULL, name TEXT, report_period TEXT NOT NULL, announce_date TEXT,
                eps REAL, revenue REAL, revenue_ly REAL, revenue_yoy REAL,
                net_profit REAL, net_profit_ly REAL, net_profit_yoy REAL,
                bps REAL, roe REAL, industry TEXT,
                source_tag TEXT DEFAULT 'em_yjkb',
                PRIMARY KEY (code, report_period)
            )""",
        "stock_gdhq_change": """
            CREATE TABLE IF NOT EXISTS stock_gdhq_change (
                code TEXT NOT NULL, name TEXT, person_name TEXT, position TEXT,
                shares_before REAL, change_shares REAL, avg_price REAL, shares_after REAL,
                change_reason TEXT, change_date TEXT NOT NULL, filing_date TEXT,
                source_tag TEXT DEFAULT 'sse_djg',
                PRIMARY KEY (code, person_name, change_date, change_shares)
            )""",
        "stock_dzjy_detail": """
            CREATE TABLE IF NOT EXISTS stock_dzjy_detail (
                code TEXT NOT NULL, name TEXT, trade_date TEXT NOT NULL,
                pct_chg REAL, close REAL, deal_price REAL, premium_rate REAL,
                deal_volume REAL, deal_amount REAL, amount_to_mv REAL,
                buyer_dept TEXT, seller_dept TEXT,
                source_tag TEXT DEFAULT 'em_dzjy',
                PRIMARY KEY (code, trade_date, deal_price, deal_amount)
            )""",
    }

    def insert_all(conn, tag):
        conn.execute(DDL["stock_yjkb_report"])
        conn.execute(DDL["stock_gdhq_change"])
        conn.execute(DDL["stock_dzjy_detail"])
        yjkb_out.to_sql("stock_yjkb_report", conn, if_exists="replace", index=False)
        gdhq_out.to_sql("stock_gdhq_change", conn, if_exists="replace", index=False)
        dzjy_out.to_sql("stock_dzjy_detail", conn, if_exists="replace", index=False)

    # registry 6 行
    registry_rows = [
        ("DA-CMN-20-exhibit", "derived", str(yjkb_out["report_period"].min()), str(yjkb_out["report_period"].max()),
         "季度", "admission: system_only",
         f"业绩快报（DA-CMN-20-exhibit，DS-DE-081 于 2026-11-18 入库）。东财 stock_yjkb_em 采集 {yjkb_out.shape[0]} 行（报告期 {yjkb_out['report_period'].min()}~{yjkb_out['report_period'].max()}），含 eps/营收/净利润/roe。as-of=announce_date（公告日期）。单源东财，巨潮无对应数值接口，按 DATA-050/053 先例入 system_only。系统线准入已签，策略线待守门人复签。"),
        ("DA-CMN-20-validation", "derived", str(yjkb_out["report_period"].min()), str(yjkb_out["report_period"].max()),
         "季度", "admission: pending",
         f"业绩快报验证行（DA-CMN-20-validation，DS-DE-081 于 2026-11-18 入库）。东财单源，第二数值源（巨潮/交易所）未检索到对应业绩快报数值接口。as-of=announce_date。维持 pending，不代签。禁写双源交叉验证通过（PM-088）。"),
        ("DA-CMN-21-exhibit", "derived", str(gdhq_out["change_date"].min()), str(gdhq_out["change_date"].max()),
         "event", "admission: system_only",
         f"股东/董监高增减持（DA-CMN-21-exhibit，DS-DE-081 于 2026-11-18 入库）。上交所 stock_share_hold_change_sse 采集 {gdhq_out.shape[0]} 行（变动日期 {gdhq_out['change_date'].min()}~{gdhq_out['change_date'].max()}），含姓名/职务/变动数/均价/变动后持股。as-of=filing_date（填报日期，非变动日期）。单源上交所；深交所 stock_share_hold_change_szse 因代理 502 失败，待补。入 system_only。"),
        ("DA-CMN-21-validation", "derived", str(gdhq_out["change_date"].min()), str(gdhq_out["change_date"].max()),
         "event", "admission: pending",
         f"股东增减持验证行（DA-CMN-21-validation，DS-DE-081 于 2026-11-18 入库）。上交所单源 {gdhq_out.shape[0]} 行；深交所接口 502 失败未取得，双源未达成。巨潮 stock_hold_change_cninfo 返回股本变动（非增减持），不构成同口径第二源。维持 pending。禁写双源交叉验证通过（PM-088）。"),
        ("DA-CMN-22-exhibit", "derived", str(dzjy_out["trade_date"].min()), str(dzjy_out["trade_date"].max()),
         "event", "admission: system_only",
         f"大宗交易明细（DA-CMN-22-exhibit，DS-DE-081 于 2026-11-18 入库）。东财 stock_dzjy_mrmx 采集 {dzjy_out.shape[0]} 行（交易日期 {dzjy_out['trade_date'].min()}~{dzjy_out['trade_date'].max()}），含成交价/折溢率/成交量/成交额/买卖营业部。as-of=trade_date（交易日期，事实型当日发生）。单源东财，入 system_only。"),
        ("DA-CMN-22-validation", "derived", str(dzjy_out["trade_date"].min()), str(dzjy_out["trade_date"].max()),
         "event", "admission: pending",
         f"大宗交易验证行（DA-CMN-22-validation，DS-DE-081 于 2026-11-18 入库）。东财单源 {dzjy_out.shape[0]} 行，第二数值源（交易所大宗交易专区）未取得同口径全量表。as-of=trade_date。维持 pending。禁写双源交叉验证通过（PM-088）。"),
    ]

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    db_snapshot.replica(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    try:
        replica_conn.execute("begin immediate")
        insert_all(replica_conn, "replica")
        for row in registry_rows:
            replica_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        for t, exp in [("stock_yjkb_report", yjkb_out.shape[0]),
                       ("stock_gdhq_change", gdhq_out.shape[0]),
                       ("stock_dzjy_detail", dzjy_out.shape[0])]:
            got = replica_conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            assert got == exp, f"{t}: {got} != {exp}"
        reg_n = replica_conn.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
        print(f"  副本验证通过：yjkb={yjkb_out.shape[0]}, gdhq={gdhq_out.shape[0]}, dzjy={dzjy_out.shape[0]}, registry={reg_n}")
        replica_conn.commit()
    except Exception as e:
        replica_conn.rollback()
        print(f"  副本验证失败: {e}", file=sys.stderr)
        raise
    finally:
        replica_conn.close()

    # 步骤 3-6：生产库
    print("\n[3/6] 生产库前指纹...")
    prod_conn = sqlite3.connect(DB, timeout=30)
    prod_conn.execute("PRAGMA busy_timeout=30000")
    try:
        fp_before = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_before, fp_before_path)

        print("\n[4/6] 生产库写入...")
        prod_conn.execute("begin immediate")
        insert_all(prod_conn, "prod")
        for row in registry_rows:
            prod_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        prod_conn.commit()
        print(f"  生产库写入完成：三表已落库，registry 新增 6 行")

        print("\n[5/6] 后指纹 + 差异核对...")
        fp_after = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_after, fp_after_path)
        diff = {
            "changed_tables": [t for t in set(fp_before) | set(fp_after)
                              if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")],
        }
        write_fingerprint(diff, fp_diff_path)
        existing = [t for t in fp_before if fp_before[t]["md5"] != "SKIPPED"]
        changed_existing = [t for t in existing if fp_before[t]["md5"] != fp_after.get(t, {}).get("md5")]
        assert changed_existing == ["data_source_registry"], f"已有表意外变化: {changed_existing}"
        print(f"  差异核对通过：新建 3 表 + data_source_registry，其余 {len(existing)-1} 张已有用户表 md5 全等")

        print("\n[6/6] 新锚点...")
        write_fingerprint(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}, md5: {md5_file(anchor_path)}")

        print("\n=== 最终确认 ===")
        for t in ["stock_yjkb_report", "stock_gdhq_change", "stock_dzjy_detail"]:
            print(f"  {t}: {prod_conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]} 行")
        for n in ["DA-CMN-20", "DA-CMN-21", "DA-CMN-22"]:
            for suf in ["exhibit", "validation"]:
                q = prod_conn.execute(
                    f"SELECT quality_status FROM data_source_registry WHERE name='{n}-{suf}'").fetchone()
                print(f"  {n}-{suf}: {q[0] if q else 'MISSING'}")
        print("\n✅ DS-DE-081 六步全部通过")

    except Exception as e:
        prod_conn.rollback()
        print(f"\n❌ 失败，已回滚: {e}", file=sys.stderr)
        if backup_path.exists():
            db_snapshot.restore(backup_path, DB)
        raise
    finally:
        prod_conn.close()


if __name__ == "__main__":
    main()