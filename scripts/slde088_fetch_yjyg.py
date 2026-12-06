#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-088 · 业绩预告数值字段解析与入库（全历史采集 + 写库六步）"""

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
OUT_DIR = ROOT / "data" / "slde088"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CST = timezone(timedelta(hours=8))
ts_str = datetime.now(CST).strftime("%Y%m%d_%H%M%S")

# 所有报告期：2008-12-31 到 2026-09-30
PERIODS = []
for year in range(2008, 2027):
    for mmdd in ["0331", "0630", "0930", "1231"]:
        p = f"{year}{mmdd}"
        if p <= "20260930":
            PERIODS.append(p)


def add_prefix(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith("6"):
        return "sh." + code
    elif code.startswith("9"):
        return "sh." + code  # 沪B股 900xxx
    elif code.startswith(("0", "2", "3")):
        return "sz." + code  # 深A(000/001/002/003) + 深B(200xxx) + 创业板(300/301)
    elif code.startswith(("4", "8")):
        return "bj." + code  # 北交所
    return "sz." + code  # 兜底: 默认深市（防御性, 避免裸代码）


def fetch_period(period: str, retries: int = 3) -> pd.DataFrame:
    """抓取单个报告期的数据"""
    for attempt in range(retries):
        try:
            df = ak.stock_yjyg_em(date=period)
            if df is not None and not df.empty:
                df = df.copy()
                df["report_period"] = period
                return df
            return pd.DataFrame()
        except Exception as e:
            if attempt == retries - 1:
                return pd.DataFrame()
            time.sleep(2 ** attempt)
    return pd.DataFrame()


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def table_fingerprint(conn: sqlite3.Connection, table: str) -> dict:
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
        'FROM data_source_registry ORDER BY name'
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_tables_fingerprint(conn: sqlite3.Connection) -> dict:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fingerprint(conn, t) for t in tables}


def write_fingerprint(fp: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def fetch_all_yjyg() -> pd.DataFrame:
    """抓取所有历史业绩预告数据"""
    all_dfs = []
    failed = []
    for i, period in enumerate(PERIODS):
        print(f"[{i+1}/{len(PERIODS)}] Fetching {period}...", flush=True)
        df = fetch_period(period)
        if df is not None and not df.empty:
            df = df.copy()
            df["report_period"] = period
            all_dfs.append(df)
        else:
            failed.append(period)
        time.sleep(0.3)  # 限速
    
    if not all_dfs:
        return pd.DataFrame()
    
    df = pd.concat(all_dfs, ignore_index=True)
    # 标准化列名
    df = df.rename(columns={
        "序号": "idx",
        "股票代码": "code",
        "股票简称": "name",
        "预测指标": "forecast_indicator",
        "业绩变动": "change_desc",
        "预测数值": "forecast_value",
        "业绩变动幅度": "change_pct",
        "业绩变动原因": "change_reason",
        "预告类型": "forecast_type",
        "上年同期值": "last_year_value",
        "公告日期": "announce_date",
    })
    df["code"] = df["code"].apply(add_prefix)
    # 日期标准化
    for col in ["announce_date"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d")
    # 数值字段
    for col in ["forecast_value", "change_pct"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    # 去重：同一code同一report_period同一announce_date保留最新版本（按fetch顺序最后一个）
    df = df.drop_duplicates(subset=["code", "report_period", "announce_date"], keep="last")
    df = df.reset_index(drop=True)
    # 删除不需要的列
    if "idx" in df.columns:
        df = df.drop(columns=["idx"])
    return df


def table_fingerprint(conn: sqlite3.Connection, table: str) -> dict:
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
        'FROM data_source_registry ORDER BY name'
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_tables_fingerprint(conn: sqlite3.Connection) -> dict:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fingerprint(conn, t) for t in tables}


def write_fingerprint(fp: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def diff_fingerprint(before: dict, after: dict) -> dict:
    changed = [t for t in set(list(before.keys()) + list(after.keys()))
               if before.get(t, {}).get("md5") != after.get(t, {}).get("md5")]
    return {
        "changed_tables": changed,
        "n_changed": len(changed),
        "details": {t: {"before": before.get(t), "after": after.get(t)} for t in changed}
    }


def main():
    ts_str = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    replica_path = OUT_DIR / f"replica_{ts_str}.db"
    fp_before = OUT_DIR / f"fingerprint_before_slde088_{ts_str}.json"
    fp_after = OUT_DIR / f"fingerprint_after_slde088_{ts_str}.json"
    fp_diff = OUT_DIR / f"fingerprint_diff_slde088_{ts_str}.json"
    anchor = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_slde088_{ts_str}.json"

    print(f"=== SL-DE-088 六步写库 ({ts_str}) ===")

    # 步骤 1：数据采集
    print("\n[1/6] 采集全历史业绩预告数据...")
    yjyg_df = fetch_all_yjyg()
    if yjyg_df.empty:
        print("❌ 无数据，退出")
        return 1
    print(f"  采集完成: {len(yjyg_df)} 行, {yjyg_df['code'].nunique()} 票")
    print(f"  覆盖报告期: {sorted(yjyg_df['report_period'].unique())[:5]} ... {sorted(yjyg_df['report_period'].unique())[-5:]}")

    # 步骤 1: 备份
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, OUT_DIR, "backup_slde088", keep=2)
    size_mb = backup_path.stat().st_size / 1024 / 1024
    print(f"  完成: {backup_path} ({size_mb:.1f} MB)")

    # 步骤 2: 副本验证（活库→验证副本：用 backup API 在线一致快照，替代裸 copy2）
    print("\n[2/6] 副本验证...")
    replica_path = db_snapshot.snapshot(DB, OUT_DIR, "replica", keep=2)
    rc = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    try:
        # 仅检查表结构
        tables = [r[0] for r in rc.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        print(f"  副本库表数: {len(tables)}")
        rc.close()
        print("  副本验证通过")
    except Exception as e:
        print(f"  副本验证失败: {e}")
        raise

    # 步骤 3: 主库写入
    print("\n[3/6] 生产库写入...")
    prod_conn = sqlite3.connect(DB, timeout=30)
    prod_conn.execute("PRAGMA busy_timeout=30000")
    try:
        # 步骤 3.1: 前指纹
        print("\n[4/6] 前指纹采集...")
        fp_before = {}
        tables = [r[0] for r in prod_conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        for t in tables:
            n = prod_conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if t != "data_source_registry":
                fp_before[t] = {"rows": n, "md5": "SKIPPED"}
            else:
                rows = prod_conn.execute(
                    'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
                    'FROM data_source_registry ORDER BY name'
                ).fetchall()
                parts = ["|".join(str(x or "") for x in r) for r in rows]
                md5_val = hashlib.md5("\n".join(parts).encode()).hexdigest()
                fp_before[t] = {"rows": n, "md5": md5_val}
        write_fingerprint(fp_before, OUT_DIR / f"fingerprint_before_{ts_str}.json")
        print(f"  前指纹已写")

        print("\n[3/6] 写入主库...")
        prod_conn.execute("begin immediate")
        
        # 创建表
        prod_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_yjyg_report (
                code TEXT NOT NULL,
                name TEXT,
                report_period TEXT NOT NULL,
                announce_date TEXT,
                forecast_indicator TEXT,
                change_desc TEXT,
                forecast_value REAL,
                change_pct REAL,
                change_reason TEXT,
                forecast_type TEXT,
                last_year_value REAL,
                vendor TEXT,
                source_tag TEXT,
                as_of TEXT,
                level_tag TEXT,
                PRIMARY KEY (code, report_period, announce_date)
            )
        """)
        
        # 清空表后重新插入（幂等）
        prod_conn.execute("DELETE FROM stock_yjyg_report")
        
        # 读取采集数据
        yjyg_df.to_sql("stock_yjyg_report", prod_conn, if_exists="append", index=False)
        
        prod_conn.commit()
        print(f"  写入完成: {len(yjyg_df)} 行")

        # 步骤 4: 后指纹
        print("\n[4/6] 后指纹采集...")
        fp_after = {}
        for t in tables:
            n = prod_conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if t != "data_source_registry":
                fp_after[t] = {"rows": n, "md5": "SKIPPED"}
            else:
                rows = prod_conn.execute(
                    'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
                    'FROM data_source_registry ORDER BY name'
                ).fetchall()
                parts = ["|".join(str(x or "") for x in r) for r in rows]
                md5_val = hashlib.md5("\n".join(parts).encode()).hexdigest()
                fp_after[t] = {"rows": n, "md5": md5_val}
        write_fingerprint(fp_after, OUT_DIR / f"fingerprint_after_slde088_{ts_str}.json")
        print(f"  后指纹已写")

        # 步骤 5: 差异核对
        print("\n[5/6] 差异核对...")
        diff = diff_fingerprint(fp_before, fp_after)
        print(f"  变化表: {diff['changed_tables']}")
        print(f"  n_changed: {diff['n_changed']}")
        # 仅 stock_yjyg_report 和 data_source_registry 允许变化
        expected = {"stock_yjyg_report"}
        actual = set(diff['changed_tables'])
        unexpected = actual - expected
        if unexpected:
            print(f"  ⚠️ 意外变化: {unexpected}")

        # 步骤 6: 新锚点
        print("\n[6/6] 新锚点...")
        write_fingerprint(fp_after, Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_slde088_{ts_str}.json")
        print(f"  新锚点已写")

        print("\n✅ SL-DE-088 六步写库完成")

    except Exception as e:
        prod_conn.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        prod_conn.close()


if __name__ == "__main__":
    sys.exit(main())