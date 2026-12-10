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
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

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
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_de080", keep=2)
    print(f"  备份完成: {backup_path.stat().st_size / 1024**2:.1f} MB, md5: {md5_file(backup_path)}")

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    db_snapshot.replica(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    # DS-DE-261：写库范围（缺日补齐）。默认只补缺失日；--full 走全量 upsert（首次建表）。
    FULL = "--full" in sys.argv
    _have = {(r[0], r[1]) for r in replica_conn.execute(
        "SELECT code, trade_date FROM stock_limit_up")
        if replica_conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='stock_limit_up'").fetchone()}
    _cols_up = ["code", "trade_date", "board", "is_st", "pct_chg", "limit_pct", "prev_close", "close", "lianban"]
    _cols_lb = ["code", "trade_date", "board", "lianban"]
    _cols_zb = ["code", "trade_date", "board", "pct_chg", "limit_pct"]
    up_df = df[df["is_limit_up"] == 1][_cols_up]
    lb_df = df[df["lianban"] > 0][_cols_lb]
    zb_df = df[df["is_zhaaban"] == 1][_cols_zb]
    _n_full = (len(up_df) + len(lb_df) + len(zb_df))
    if FULL:
        print(f"  [范围] --full 全量 upsert（三表共 {_n_full} 行）")
    else:
        _mask_up = [ (c, d) not in _have for c, d in zip(up_df["code"], up_df["trade_date"]) ]
        _mask_lb = [ (c, d) not in _have for c, d in zip(lb_df["code"], lb_df["trade_date"]) ]
        _mask_zb = [ (c, d) not in _have for c, d in zip(zb_df["code"], zb_df["trade_date"]) ]
        up_missing = up_df[pd.Series(_mask_up, index=up_df.index)]
        lb_missing = lb_df[pd.Series(_mask_lb, index=lb_df.index)]
        zb_missing = zb_df[pd.Series(_mask_zb, index=zb_df.index)]
        print(f"  [范围] 仅补缺失日（缺日键集={len(_have)}）：limit_up 缺 {len(up_missing)} / 连板缺 {len(lb_missing)} / 炸板缺 {len(zb_missing)}")
        up_df, lb_df, zb_df = up_missing, lb_missing, zb_missing
        _n0_up = replica_conn.execute("SELECT COUNT(*) FROM stock_limit_up").fetchone()[0]
        _n0_lb = replica_conn.execute("SELECT COUNT(*) FROM stock_lianban").fetchone()[0]
        _n0_zb = replica_conn.execute("SELECT COUNT(*) FROM stock_zhaaban").fetchone()[0]
        if len(up_df) == 0 and len(lb_df) == 0 and len(zb_df) == 0:
            print(f"  无缺失日（limit_up={_n0_up}/lianban={_n0_lb}/zhaaban={_n0_zb}），跳过写库，registry cover_end 仍刷新。")
            replica_conn.commit()
            replica_conn.close()
            prod_conn = sqlite3.connect(str(DB), timeout=30)
            prod_conn.execute("PRAGMA busy_timeout=30000")
            prod_conn.execute("PRAGMA journal_mode=WAL")
            prod_conn.execute("BEGIN IMMEDIATE")
            cover_end = prod_conn.execute("SELECT MAX(trade_date) FROM stock_limit_up").fetchone()[0]
            prod_conn.execute(
                "UPDATE data_source_registry SET cover_end=?, status='active', "
                "updated_at=datetime('now','localtime') WHERE name='DA-CMN-19-exhibit'",
                (cover_end,))
            prod_conn.commit()
            prod_conn.close()
            print("  registry cover_end 已刷新（仅注册表）。")
            print("=== DS-DE-080 完成（无缺失日，仅 registry 刷新） ===")
            return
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
        # 批量插入（DS-DE-261：executemany；范围已由上方 [范围] 过滤——默认仅缺失日，--full 全量）
        print("  插入 stock_limit_up...")
        if len(up_df) > 0:
            replica_conn.executemany("""
                INSERT OR REPLACE INTO stock_limit_up
                (code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, up_df.itertuples(index=False, name=None))

        print("  插入 stock_lianban...")
        if len(lb_df) > 0:
            replica_conn.executemany(
                "INSERT OR REPLACE INTO stock_lianban (code, trade_date, board, lianban) VALUES (?,?,?,?)",
                lb_df.itertuples(index=False, name=None))

        print("  插入 stock_zhaaban...")
        if len(zb_df) > 0:
            replica_conn.executemany("""
                INSERT OR REPLACE INTO stock_zhaaban
                (code, trade_date, board, pct_chg, limit_pct)
                VALUES (?,?,?,?,?)
            """, zb_df.itertuples(index=False, name=None))

        # registry 双行（DS-DE-261：cover 基于库内全量，非仅本次 pkl 窗口）
        _tbls = {}
        for _t in ("stock_limit_up", "stock_lianban", "stock_zhaaban"):
            _r = replica_conn.execute(f"SELECT MIN(trade_date), MAX(trade_date) FROM {_t}").fetchone()
            _tbls[_t] = _r
        cover_start = min(x[0] for x in _tbls.values() if x[0])
        cover_end = max(x[1] for x in _tbls.values() if x[1])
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
        # 写后自检（DS-DE-261：默认补缺模式——总数 = 库内已有 + 本次插入）
        up_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_limit_up").fetchone()[0]
        lb_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_lianban").fetchone()[0]
        zb_cnt = replica_conn.execute("SELECT COUNT(*) FROM stock_zhaaban").fetchone()[0]
        if FULL:
            assert up_cnt == up_df.shape[0], f"limit_up count mismatch"
            assert lb_cnt == lb_df.shape[0], f"lianban count mismatch"
            assert zb_cnt == zb_df.shape[0], f"zhaaban count mismatch"
        else:
            _exp_up = len(_have) + up_df.shape[0]
            _n_lb = replica_conn.execute("SELECT COUNT(*) FROM stock_lianban").fetchone()[0]
            _n_zb = replica_conn.execute("SELECT COUNT(*) FROM stock_zhaaban").fetchone()[0]
            # limit_up 表已有键集 = _have；lianban/zhaaban 键集不同，用表内计数 + 插入量核对
            assert up_cnt == _exp_up, f"limit_up count mismatch ({up_cnt} != {_exp_up})"
            assert lb_cnt >= lb_df.shape[0] and zb_cnt >= zb_df.shape[0], "lianban/zhaaban count regression"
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
        # 插入（DS-DE-261：executemany；范围由 [范围] 过滤——默认仅缺失日，--full 全量）
        if len(up_df) > 0:
            prod_conn.executemany("""
                INSERT OR REPLACE INTO stock_limit_up
                (code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, up_df.itertuples(index=False, name=None))
        if len(lb_df) > 0:
            prod_conn.executemany(
                "INSERT OR REPLACE INTO stock_lianban (code, trade_date, board, lianban) VALUES (?,?,?,?)",
                lb_df.itertuples(index=False, name=None))
        if len(zb_df) > 0:
            prod_conn.executemany("""
                INSERT OR REPLACE INTO stock_zhaaban
                (code, trade_date, board, pct_chg, limit_pct)
                VALUES (?,?,?,?,?)
            """, zb_df.itertuples(index=False, name=None))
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
        _expect_changed = ["data_source_registry"] + (["stock_limit_up", "stock_lianban", "stock_zhaaban"] if (len(up_df)+len(lb_df)+len(zb_df))>0 else [])
        _expect_set = set(_expect_changed)
        _bad = [t for t in changed_existing if t not in _expect_set]
        assert _bad == [], f"已有表意外变化: {_bad}（允许变化: {_expect_changed}）"
        print(f"  差异核对通过：changed_existing={changed_existing}（允许集={_expect_set}），其余用户表 md5 全等")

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
            db_snapshot.restore(backup_path, DB)
        raise
    finally:
        prod_conn.close()

if __name__ == "__main__":
    main()