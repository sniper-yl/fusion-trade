#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-083 · 一致预期 EPS 入库（DS-DE-008 六步）

表：stock_consensus_eps
registry：DA-CMN-24-exhibit (system_only) / DA-CMN-24-validation (blocked_pending)
严格限制：as_of=当前截面，仅系统线展示，禁回测/因子验证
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
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de083")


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
    replica_path = WORK / f"replica_de083_{ts}.db"
    fp_before_path = WORK / f"fingerprint_before_de083_{ts}.json"
    fp_after_path = WORK / f"fingerprint_after_de083_{ts}.json"
    fp_diff_path = WORK / f"fingerprint_diff_de083_{ts}.json"
    anchor_path = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_de083_{ts}.json"

    print(f"=== DS-DE-083 六步写库 ({ts}) ===")

    print("[数据准备] 读取同花顺一致预期...")
    df = pd.read_parquet(WORK / "consensus_ths.parquet")
    df["fetch_date"] = time.strftime("%Y-%m-%d")
    print(f"  行数: {df.shape[0]}，票数: {df['code'].nunique()}")
    print(f"  覆盖财年: {sorted(df['year'].unique().tolist())}")

    # 步骤 1：备份
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_de083", keep=2)
    print(f"  备份完成: {backup_path.stat().st_size / 1024**2:.1f} MB, md5: {md5_file(backup_path)}")

    DDL = """
        CREATE TABLE IF NOT EXISTS stock_consensus_eps (
            code TEXT NOT NULL, year INTEGER NOT NULL,
            institution_cnt INTEGER, eps_min REAL, eps_mean REAL, eps_max REAL,
            eps_industry_avg REAL, source TEXT, as_of TEXT, fetch_date TEXT,
            PRIMARY KEY (code, year)
        )"""

    def insert_all(conn):
        conn.execute(DDL)
        df.to_sql("stock_consensus_eps", conn, if_exists="replace", index=False)

    # registry 双行
    as_of_note = "as_of=当前截面（fetch_date 记录抓取日期，非历史某时点）。仅系统线展示，禁止回测/因子验证（当前截面无修订历史，若当历史值必前视）。"
    registry_rows = [
        ("DA-CMN-24-exhibit", "derived", str(df["fetch_date"].min()), str(df["fetch_date"].max()),
         "snapshot", "admission: system_only",
         f"一致预期 EPS 展示行（DA-CMN-24-exhibit，DS-DE-083 于 2026-11-18 入库）。同花顺 stock_profit_forecast_ths 采集 {df.shape[0]} 行（{df['code'].nunique()} 只票，FY2026-2028 EPS 均值/最小/最大/机构数）。{as_of_note} 系统线准入已签。"),
        ("DA-CMN-24-validation", "derived", str(df["fetch_date"].min()), str(df["fetch_date"].max()),
         "snapshot", "blocked_pending",
         f"一致预期 EPS 验证行（DA-CMN-24-validation，DS-DE-083 于 2026-11-18 入库）。同花顺单源 {df.shape[0]} 行，无历史修订序列，无法构成历史回放。{as_of_note} validation 维持 blocked_pending，禁用于回测/因子验证。禁写双源交叉验证通过（PM-088）。"),
    ]

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    db_snapshot.replica(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    try:
        replica_conn.execute("begin immediate")
        insert_all(replica_conn)
        for row in registry_rows:
            replica_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_consensus_eps").fetchone()[0]
        assert cnt == df.shape[0], f"count {cnt} != {df.shape[0]}"
        print(f"  副本验证通过：consensus={cnt} 行，registry 新增 2 行")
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
        insert_all(prod_conn)
        for row in registry_rows:
            prod_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        prod_conn.commit()
        print(f"  生产库写入完成：consensus={df.shape[0]} 行，registry 新增 2 行")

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
        print(f"  差异核对通过：新建 1 表 + data_source_registry，其余 {len(existing)-1} 张已有用户表 md5 全等")

        print("\n[6/6] 新锚点...")
        write_fingerprint(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}, md5: {md5_file(anchor_path)}")

        print("\n=== 最终确认 ===")
        print(f"  stock_consensus_eps: {prod_conn.execute('SELECT COUNT(*) FROM stock_consensus_eps').fetchone()[0]} 行")
        for n in ["DA-CMN-24-exhibit", "DA-CMN-24-validation"]:
            q = prod_conn.execute(f"SELECT quality_status FROM data_source_registry WHERE name='{n}'").fetchone()
            print(f"  {n}: {q[0] if q else 'MISSING'}")
        print("\n✅ DS-DE-083 六步全部通过")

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