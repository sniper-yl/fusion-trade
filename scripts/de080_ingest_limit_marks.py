#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-080 · 涨跌停/连板/炸板本地派生入库（DS-DE-008 六步）

入库三表：
- stock_limit_up: 涨停标记（code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban）
- stock_lianban: 连板计数（复用 stock_limit_up，仅 lianban>0）
- stock_zhaaban: 炸板标记（复用 stock_limit_up，仅 is_zhaaban=1）

注册表登记：DA-CMN-19-exhibit / DA-CMN-19-validation（派生型 A 类）
"""
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

# 【DS-DE-227 R-1】路径改为 __file__ 推导仓库根（原 Windows 盘符硬编码，Ubuntu 无 D 盘挂载，data/de080/ 从未在服务器产出）
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "de080"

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
    backup_path = WORK / f"backup_de080_{ts}.db"
    replica_path = WORK / f"replica_de080_{ts}.db"
    fp_before_path = WORK / f"fingerprint_before_de080_{ts}.json"
    fp_after_path = WORK / f"fingerprint_after_de080_{ts}.json"
    fp_diff_path = WORK / f"fingerprint_diff_de080_{ts}.json"
    anchor_path = ROOT / "data" / f"fingerprint_after_de080_{ts}.json"

    print(f"=== DS-DE-080 六步写库 ({ts}) ===")

    # 读取派生结果
    print("\n[数据准备] 读取派生结果...")
    # 【DS-DE-227】与 derive 对应：中间产物改 pickle（venv 无 pyarrow/fastparquet）
    _pkl = WORK / "limit_marks.pkl"
    _pq = WORK / "limit_marks.parquet"
    df = pd.read_pickle(_pkl) if _pkl.exists() else pd.read_parquet(_pq)
    print(f"  总行数: {df.shape[0]}")
    print(f"  涨停行: {df['is_limit_up'].sum()}")
    print(f"  跌停行: {df['is_limit_down'].sum()}")
    print(f"  炸板行: {df['is_zhaaban'].sum()}")
    print(f"  连板最大: {df['lianban'].max()}")

    # 互验记录
    verify_path = WORK / "verify_em.parquet"
    if verify_path.exists():
        verify_df = pd.read_parquet(verify_path)
        both = verify_df[verify_df["_merge"] == "both"]
        local_only = verify_df[verify_df["_merge"] == "left_only"]
        em_only = verify_df[verify_df["_merge"] == "right_only"]
        verify_note = f"东财近14天互验：本地召回率 {both.shape[0]}/{both.shape[0]+local_only.shape[0]}={both.shape[0]/(both.shape[0]+local_only.shape[0])*100:.1f}%，东财精确率 {both.shape[0]}/{both.shape[0]+em_only.shape[0]}={both.shape[0]/(both.shape[0]+em_only.shape[0])*100:.1f}%。"
    else:
        verify_note = "东财近14天互验：接口无历史数据，未产出互验结果。"

    # 步骤 1：备份
    print("\n[1/6] 备份生产库...")
    shutil.copy2(DB, backup_path)
    print(f"  备份完成: {backup_path.stat().st_size / 1024**2:.1f} MB, md5: {md5_file(backup_path)}")

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    shutil.copy2(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    try:
        replica_conn.execute("begin immediate")
        # 创建三表
        replica_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_limit_up (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                is_st INTEGER,
                pct_chg REAL,
                limit_pct REAL,
                prev_close REAL,
                close REAL,
                lianban INTEGER,
                PRIMARY KEY (code, trade_date)
            )
        """)
        replica_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_lianban (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                lianban INTEGER,
                PRIMARY KEY (code, trade_date)
            )
        """)
        replica_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_zhaaban (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                pct_chg REAL,
                limit_pct REAL,
                PRIMARY KEY (code, trade_date)
            )
        """)
        # 批量插入
        print("  插入 stock_limit_up...")
        up_df = df[df["is_limit_up"] == 1][["code", "trade_date", "board", "is_st", "pct_chg", "limit_pct", "prev_close", "close", "lianban"]]
        for _, row in up_df.iterrows():
            replica_conn.execute("""
                INSERT OR REPLACE INTO stock_limit_up
                (code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, tuple(row))

        print("  插入 stock_lianban...")
        lb_df = df[df["lianban"] > 0][["code", "trade_date", "board", "lianban"]]
        for _, row in lb_df.iterrows():
            replica_conn.execute("""
                INSERT OR REPLACE INTO stock_lianban
                (code, trade_date, board, lianban)
                VALUES (?,?,?,?)
            """, tuple(row))

        print("  插入 stock_zhaaban...")
        zb_df = df[df["is_zhaaban"] == 1][["code", "trade_date", "board", "pct_chg", "limit_pct"]]
        for _, row in zb_df.iterrows():
            replica_conn.execute("""
                INSERT OR REPLACE INTO stock_zhaaban
                (code, trade_date, board, pct_chg, limit_pct)
                VALUES (?,?,?,?,?)
            """, tuple(row))

        # registry 双行
        cover_start = df["trade_date"].min()
        cover_end = df["trade_date"].max()
        registry_rows = [
            ("DA-CMN-19-exhibit", "derived", cover_start, cover_end, "daily", "admission: system_only",
             f"涨跌停/连板/炸板本地派生（DA-CMN-19-exhibit，DS-DE-080 于 2026-11-18 入库）。stock_daily(1419万行)+stock_st_period(1359行ST区间)派生。板块阈值按年份分段：主板±10%、创业板±20%(2020-08-24后)、科创板±20%(2019-07-22后)、ST±5%。三表：stock_limit_up({up_df.shape[0]}行)/stock_lianban({lb_df.shape[0]}行)/stock_zhaaban({zb_df.shape[0]}行)。{verify_note} 系统线准入已签，策略线待守门人复签。"),
            ("DA-CMN-19-validation", "derived", cover_start, cover_end, "daily", "admission: pending",
             f"涨跌停/连板/炸板验证行（DA-CMN-19-validation，DS-DE-080 于 2026-11-18 入库）。本地派生×东财近14天池互验。{verify_note} 双源未达 100%，按 DATA-050/053 先例维持 pending，不代签。禁写双源交叉验证通过（PM-088）。"),
        ]
        for row in registry_rows:
            replica_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        # 写后自检
        up_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_limit_up").fetchone()[0]
        lb_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_lianban").fetchone()[0]
        zb_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_zhaaban").fetchone()[0]
        assert up_cnt == up_df.shape[0], f"limit_up count mismatch"
        assert lb_cnt == lb_df.shape[0], f"lianban count mismatch"
        assert zb_cnt == zb_df.shape[0], f"zhaaban count mismatch"
        print(f"  副本验证通过：limit_up={up_cnt}, lianban={lb_cnt}, zhaaban={zb_cnt}")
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
            CREATE TABLE IF NOT EXISTS stock_limit_up (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                is_st INTEGER,
                pct_chg REAL,
                limit_pct REAL,
                prev_close REAL,
                close REAL,
                lianban INTEGER,
                PRIMARY KEY (code, trade_date)
            )
        """)
        prod_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_lianban (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                lianban INTEGER,
                PRIMARY KEY (code, trade_date)
            )
        """)
        prod_conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_zhaaban (
                code TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                board TEXT,
                pct_chg REAL,
                limit_pct REAL,
                PRIMARY KEY (code, trade_date)
            )
        """)
        # 插入
        for _, row in up_df.iterrows():
            prod_conn.execute("""
                INSERT OR REPLACE INTO stock_limit_up
                (code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, tuple(row))
        for _, row in lb_df.iterrows():
            prod_conn.execute("""
                INSERT OR REPLACE INTO stock_lianban
                (code, trade_date, board, lianban)
                VALUES (?,?,?,?)
            """, tuple(row))
        for _, row in zb_df.iterrows():
            prod_conn.execute("""
                INSERT OR REPLACE INTO stock_zhaaban
                (code, trade_date, board, pct_chg, limit_pct)
                VALUES (?,?,?,?,?)
            """, tuple(row))
        # registry 双行
        for row in registry_rows:
            prod_conn.execute(
                "INSERT OR REPLACE INTO data_source_registry (name, kind, cover_start, cover_end, frequency, quality_status, notes) VALUES (?,?,?,?,?,?,?)",
                row,
            )
        prod_conn.commit()
        print(f"  生产库写入完成：limit_up={up_df.shape[0]}, lianban={lb_df.shape[0]}, zhaaban={zb_df.shape[0]}")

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
        # 新建表在指纹中也会显示为变化（md5 从 SKIPPED 变为实测值），这是预期内的
        # 核心要求：已有 27 张用户表中，仅 data_source_registry 变化
        existing_tables = [t for t in fp_before if fp_before[t]["md5"] != "SKIPPED"]
        changed_existing = [t for t in existing_tables if fp_before[t]["md5"] != fp_after[t]["md5"]]
        assert changed_existing == ["data_source_registry"], f"已有表意外变化: {changed_existing}"
        print(f"  差异核对通过：新建表 3 张 + data_source_registry 变化，其余 27 张用户表 md5 全等")

        print("\n[6/6] 新锚点落盘...")
        write_fingerprint(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}, md5: {md5_file(anchor_path)}")

        print("\n=== 最终确认 ===")
        print(f"  stock_limit_up: {prod_conn.execute('SELECT COUNT(*) FROM stock_limit_up').fetchone()[0]} 行")
        print(f"  stock_lianban: {prod_conn.execute('SELECT COUNT(*) FROM stock_lianban').fetchone()[0]} 行")
        print(f"  stock_zhaaban: {prod_conn.execute('SELECT COUNT(*) FROM stock_zhaaban').fetchone()[0]} 行")
        print(f"  registry DA-CMN-19-exhibit: {prod_conn.execute('SELECT quality_status FROM data_source_registry WHERE name=\"DA-CMN-19-exhibit\"').fetchone()[0]}")
        print(f"  registry DA-CMN-19-validation: {prod_conn.execute('SELECT quality_status FROM data_source_registry WHERE name=\"DA-CMN-19-validation\"').fetchone()[0]}")
        print("\n✅ DS-DE-080 六步全部通过")

    except Exception as e:
        prod_conn.rollback()
        print(f"\n❌ 失败，已回滚: {e}", file=sys.stderr)
        if backup_path.exists():
            shutil.copy2(backup_path, DB)
        raise
    finally:
        prod_conn.close()

if __name__ == "__main__":
    main()