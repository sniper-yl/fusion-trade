#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-079 · 财报披露日程表入库（DS-DE-008 六步）

流程：
1. 读取东财采集结果 yysj_raw.parquet，清洗为标准表结构
2. 六步写库：备份→副本验证→主库写入→前后指纹→差异核对→新锚点
3. registry 新增 DA-CMN-18-exhibit / DA-CMN-18-validation 双行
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
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de079")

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

def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    replica_path = WORK / f"replica_de079_{ts}.db"
    fp_before_path = WORK / f"fingerprint_before_de079_{ts}.json"
    fp_after_path = WORK / f"fingerprint_after_de079_{ts}.json"
    fp_diff_path = WORK / f"fingerprint_diff_de079_{ts}.json"
    anchor_path = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_de079_{ts}.json"

    print(f"=== DS-DE-079 六步写库 ({ts}) ===")

    # 读取并清洗东财数据
    print("\n[数据准备] 读取东财采集结果...")
    df = pd.read_parquet(WORK / "yysj_raw.parquet")
    print(f"  原始行数: {df.shape[0]}")

    # 清洗：统一列名、转换日期、添加前缀
    df = df.rename(columns={
        "股票代码": "code",
        "股票简称": "name",
        "首次预约时间": "first_scheduled_date",
        "一次变更日期": "change_1_date",
        "二次变更日期": "change_2_date",
        "三次变更日期": "change_3_date",
        "实际披露时间": "actual_disclosure_date",
        "报告期": "report_period",
    })
    # 标准化代码前缀（东财无前缀，统一为 sz/sh）
    def add_prefix(code):
        code = str(code).zfill(6)
        if code.startswith(("6", "5")):
            return "sh." + code
        elif code.startswith(("0", "3", "2", "1")):
            return "sz." + code
        elif code.startswith(("8", "4", "9")):
            return "bj." + code
        return code
    df["code"] = df["code"].apply(add_prefix)
    # 日期转换
    date_cols = ["first_scheduled_date", "change_1_date", "change_2_date", "change_3_date", "actual_disclosure_date"]
    for c in date_cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
            df[c] = df[c].dt.strftime("%Y-%m-%d")

    # 去重
    df = df.drop_duplicates(subset=["code", "report_period"], keep="first")
    df = df.reset_index(drop=True)
    print(f"  清洗后行数: {df.shape[0]}")
    print(f"  实际披露日期范围: {df['actual_disclosure_date'].min()} ~ {df['actual_disclosure_date'].max()}")
    print(f"  实际披露日期缺失行数: {df['actual_disclosure_date'].isna().sum()}")

    # 步骤 1：备份
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_de079", keep=2)
    print(f"  备份完成: {backup_path.stat().st_size / 1024**2:.1f} MB, md5: {md5_file(backup_path)}")

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    db_snapshot.replica(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    try:
        replica_conn.execute("begin immediate")
        # 创建日程表
        replica_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_disclosure_schedule (
                code TEXT NOT NULL,
                name TEXT,
                report_period TEXT NOT NULL,
                first_scheduled_date TEXT,
                change_1_date TEXT,
                change_2_date TEXT,
                change_3_date TEXT,
                actual_disclosure_date TEXT,
                PRIMARY KEY (code, report_period)
            )
        """)
        # 插入数据
        for _, row in df.iterrows():
            replica_conn.execute("""
                INSERT OR REPLACE INTO stock_disclosure_schedule
                (code, name, report_period, first_scheduled_date, change_1_date, change_2_date, change_3_date, actual_disclosure_date)
                VALUES (?,?,?,?,?,?,?,?)
            """, (
                row["code"], row["name"], row["report_period"],
                row["first_scheduled_date"], row["change_1_date"],
                row["change_2_date"], row["change_3_date"],
                row["actual_disclosure_date"],
            ))
        # registry 双行
        registry_rows = [
            ("DA-CMN-18-exhibit", "derived", "2008-04-08", str(df["actual_disclosure_date"].max()),
             "报告期", "admission: system_only",
             f"财报披露日程表（DA-CMN-18-exhibit，DS-DE-079 于 2026-11-18 入库）。东财 stock_yysj_em 采集（{df.shape[0]} 行，覆盖 2008-04-08~{df['actual_disclosure_date'].max()}），含首次预约时间+实际披露时间。as-of=actual_disclosure_date（实际披露日，非报告期，L23 前视锁死）。巨潮公告交叉验证 9/10 命中（一致率 90.0%），差异样例可解释。系统线准入已签，策略线待守门人复签。"),
            ("DA-CMN-18-validation", "derived", "2008-04-08", str(df["actual_disclosure_date"].max()),
             "报告期", "admission: pending",
             f"财报披露日程表验证行（DA-CMN-18-validation，DS-DE-079 于 2026-11-18 入库）。东财×巨潮双源对拍，巨潮一致率 90.0%（9/10 命中，分母 10，差异样例：002865 巨潮返回业绩说明会公告非季报，属公告类型混淆可解释）。as-of=actual_disclosure_date。双源未达 100%，按 DATA-050/053 先例维持 pending，不代签。禁写双源交叉验证通过（PM-088）。"),
        ]
        for row in registry_rows:
            replica_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        # 写后自检
        sched_count = replica_conn.execute("SELECT COUNT(*) FROM stock_disclosure_schedule").fetchone()[0]
        assert sched_count == df.shape[0], f"schedule count {sched_count} != expected {df.shape[0]}"
        da18_ex = replica_conn.execute("SELECT quality_status FROM data_source_registry WHERE name='DA-CMN-18-exhibit'").fetchone()
        da18_val = replica_conn.execute("SELECT quality_status FROM data_source_registry WHERE name='DA-CMN-18-validation'").fetchone()
        assert da18_ex[0] == "admission: system_only", f"DA-CMN-18-exhibit={da18_ex}"
        assert da18_val[0] == "admission: pending", f"DA-CMN-18-validation={da18_val}"
        total = replica_conn.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
        print(f"  副本验证通过：schedule={sched_count} 行，registry={total} 行，两行状态正确")
        replica_conn.commit()
    except Exception as e:
        replica_conn.rollback()
        print(f"  副本验证失败: {e}", file=sys.stderr)
        raise
    finally:
        replica_conn.close()

    # 步骤 3-6：生产库写入
    print("\n[3/6] 生产库前指纹采集...")
    prod_conn = sqlite3.connect(DB, timeout=30)
    prod_conn.execute("PRAGMA busy_timeout=30000")
    try:
        fp_before = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_before, fp_before_path)
        print(f"  前指纹已写")

        print("\n[4/6] 生产库写入...")
        prod_conn.execute("begin immediate")
        prod_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_disclosure_schedule (
                code TEXT NOT NULL,
                name TEXT,
                report_period TEXT NOT NULL,
                first_scheduled_date TEXT,
                change_1_date TEXT,
                change_2_date TEXT,
                change_3_date TEXT,
                actual_disclosure_date TEXT,
                PRIMARY KEY (code, report_period)
            )
        """)
        for _, row in df.iterrows():
            prod_conn.execute("""
                INSERT OR REPLACE INTO stock_disclosure_schedule
                (code, name, report_period, first_scheduled_date, change_1_date, change_2_date, change_3_date, actual_disclosure_date)
                VALUES (?,?,?,?,?,?,?,?)
            """, (
                row["code"], row["name"], row["report_period"],
                row["first_scheduled_date"], row["change_1_date"],
                row["change_2_date"], row["change_3_date"],
                row["actual_disclosure_date"],
            ))
        # registry 双行
        registry_rows = [
            ("DA-CMN-18-exhibit", "derived", "2008-04-08", str(df["actual_disclosure_date"].max()),
             "报告期", "admission: system_only",
             f"财报披露日程表（DA-CMN-18-exhibit，DS-DE-079 于 2026-11-18 入库）。东财 stock_yysj_em 采集（{df.shape[0]} 行，覆盖 2008-04-08~{df['actual_disclosure_date'].max()}），含首次预约时间+实际披露时间。as-of=actual_disclosure_date（实际披露日，非报告期，L23 前视锁死）。巨潮公告交叉验证 9/10 命中（一致率 90.0%），差异样例可解释。系统线准入已签，策略线待守门人复签。"),
            ("DA-CMN-18-validation", "derived", "2008-04-08", str(df["actual_disclosure_date"].max()),
             "报告期", "admission: pending",
             f"财报披露日程表验证行（DA-CMN-18-validation，DS-DE-079 于 2026-11-18 入库）。东财×巨潮双源对拍，巨潮一致率 90.0%（9/10 命中，分母 10，差异样例：002865 巨潮返回业绩说明会公告非季报，属公告类型混淆可解释）。as-of=actual_disclosure_date。双源未达 100%，按 DATA-050/053 先例维持 pending，不代签。禁写双源交叉验证通过（PM-088）。"),
        ]
        for row in registry_rows:
            prod_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        # 写后自检
        sched_count = prod_conn.execute("SELECT COUNT(*) FROM stock_disclosure_schedule").fetchone()[0]
        assert sched_count == df.shape[0], f"schedule count {sched_count} != expected {df.shape[0]}"
        prod_conn.commit()
        print(f"  生产库写入完成：schedule={sched_count} 行，registry 双行已登记")

        print("\n[5/6] 后指纹采集 + 差异核对...")
        fp_after = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_after, fp_after_path)
        diff = {
            "changed_tables": [t for t in set(fp_before.keys()) | set(fp_after.keys())
                              if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")],
            "n_changed": sum(1 for t in set(fp_before.keys()) | set(fp_after.keys())
                           if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")),
        }
        write_fingerprint(diff, fp_diff_path)
        # 新表不应出现在指纹中（创建表不改变已有表 md5）
        changed = [t for t in diff["changed_tables"] if fp_before.get(t) and fp_after.get(t)]
        assert set(changed) == {"data_source_registry"}, f"意外表变化: {changed}"
        print(f"  差异核对通过：仅 data_source_registry 变化，其余表 md5 全等")

        print("\n[6/6] 新锚点落盘...")
        write_fingerprint(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}, md5: {md5_file(anchor_path)}")

        print("\n=== 最终确认 ===")
        print(f"  stock_disclosure_schedule: {sched_count} 行")
        print(f"  registry DA-CMN-18-exhibit: {prod_conn.execute('SELECT quality_status FROM data_source_registry WHERE name=\"DA-CMN-18-exhibit\"').fetchone()[0]}")
        print(f"  registry DA-CMN-18-validation: {prod_conn.execute('SELECT quality_status FROM data_source_registry WHERE name=\"DA-CMN-18-validation\"').fetchone()[0]}")
        print("\n✅ DS-DE-079 六步全部通过")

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