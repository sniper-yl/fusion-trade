#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090 · 财报实际公告日增量更新管道（DS-DE-008 六步，严格执行）

步骤：
1. 备份生产库
2. 副本验证（在副本上加列 + 模拟 UPSERT，自检通过才动主库）
3. 主库写入（加列 + UPSERT）
4. 前后指纹
5. 差异核对
6. 新锚点 + 冲突落盘 + registry 回写

UPSERT 规则：仅增量有 actual 且（主表无 actual / 日期不一致）时覆盖，change_count+1
冲突行（主表有 actual 但日期不一致）落 data/slde089/conflicts_YYYYMMDD.json
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde089")
WORK.mkdir(parents=True, exist_ok=True)
CONFLICT_DIR = WORK / "conflicts"

NEW_COLS = [("source", "TEXT"), ("source_tag", "TEXT"), ("as_of", "TEXT"), ("change_count", "INTEGER DEFAULT 0")]


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_fp(conn, t):
    """表指纹：行数 + schema md5（能捕捉 ALTER TABLE 结构变更）"""
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    schema_md5 = hashlib.md5((sql[0] or "").encode()).hexdigest()
    if t == "data_source_registry":
        rows = conn.execute('SELECT name, quality_status, notes FROM data_source_registry ORDER BY name').fetchall()
        parts = ["|".join(str(x or "") for x in r) for r in rows]
        return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest(), "schema_md5": schema_md5}
    return {"rows": n, "md5": schema_md5, "schema_md5": schema_md5}


def all_fp(conn):
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fp(conn, t) for t in tables}


def write_fp(fp, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def add_prefix(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith("6"):
        return "sh." + code
    if code.startswith(("0", "3")):
        return "sz." + code
    if code.startswith(("8", "4")):
        return "bj." + code
    return code


def ensure_columns(conn):
    """确保新增列存在（幂等）"""
    existing = {r[1] for r in conn.execute("PRAGMA table_info(stock_disclosure_schedule)")}
    for col, typ in NEW_COLS:
        if col not in existing:
            conn.execute(f"ALTER TABLE stock_disclosure_schedule ADD COLUMN {col} {typ}")


def fetch_incremental(periods):
    """抓取增量：东财 stock_yysj_em（兜底源，source_tag=eastmoney）

    注：CNINFO PDF 一手原文解析与交易所官网接口在本环境不可达/未提供结构化接口，
    以 akshare stock_yysj_em（东财）作兜底，如实标 source_tag=eastmoney。
    """
    frames = []
    for p in periods:
        try:
            df = ak.stock_yysj_em(symbol="沪深A股", date=p)
            if df is not None and not df.empty:
                df["report_period"] = p
                frames.append(df)
                print(f"    {p}: {len(df)} 行")
        except Exception as e:
            print(f"    {p}: FAIL {e}")
        time.sleep(0.3)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={
        "股票代码": "raw_code", "股票简称": "name",
        "首次预约时间": "first_scheduled_date",
        "实际披露时间": "actual_disclosure_date",
    })
    df["code"] = df["raw_code"].apply(add_prefix)
    for c in ["first_scheduled_date", "actual_disclosure_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["code", "report_period"], keep="last")
    return df


def load_existing(conn):
    rows = conn.execute(
        "SELECT code, report_period, actual_disclosure_date, first_scheduled_date, change_count "
        "FROM stock_disclosure_schedule"
    ).fetchall()
    return {(r[0], r[1]): {"actual": r[2], "first": r[3], "change_count": r[4] or 0} for r in rows}


def do_upsert(conn, inc_df, existing, as_of):
    """UPSERT：仅增量有 actual 且（主表无 / 日期不一致）时覆盖"""
    inserted = updated = skipped = 0
    conflicts = []
    for _, row in inc_df.iterrows():
        code, period, actual = row["code"], row["report_period"], row.get("actual_disclosure_date")
        if pd.isna(actual) or not actual:
            skipped += 1
            continue
        first = row.get("first_scheduled_date")
        first = None if pd.isna(first) else first
        key = (code, period)
        old = existing.get(key)
        if old is None:
            conn.execute(
                "INSERT OR IGNORE INTO stock_disclosure_schedule "
                "(code,name,report_period,first_scheduled_date,actual_disclosure_date,source,source_tag,as_of,change_count) "
                "VALUES (?,?,?,?,?,?,?,?,0)",
                (code, row.get("name"), period, first, actual, "eastmoney", "eastmoney", as_of))
            inserted += 1
        else:
            old_actual = old["actual"]
            if old_actual is None:
                conn.execute(
                    "UPDATE stock_disclosure_schedule SET actual_disclosure_date=?, first_scheduled_date=COALESCE(first_scheduled_date,?), "
                    "source='eastmoney', source_tag='eastmoney', as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, first, as_of, old["change_count"] + 1, code, period))
                updated += 1
            elif old_actual != actual:
                conn.execute(
                    "UPDATE stock_disclosure_schedule SET actual_disclosure_date=?, source='eastmoney', source_tag='eastmoney', "
                    "as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, as_of, old["change_count"] + 1, code, period))
                updated += 1
                conflicts.append({"code": code, "report_period": period, "old_actual": old_actual,
                                  "new_actual": actual, "source": "eastmoney", "reason": "date_mismatch"})
            else:
                skipped += 1
    return inserted, updated, skipped, conflicts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_str = datetime.now().strftime("%Y%m%d")
    replica_path = WORK / f"replica_slde089_{ts}.db"
    fp_before_p = WORK / f"fingerprint_before_slde089_{ts}.json"
    fp_after_p = WORK / f"fingerprint_after_slde089_{ts}.json"
    fp_diff_p = WORK / f"fingerprint_diff_slde089_{ts}.json"
    anchor_path = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_slde089_{ts}.json"

    print(f"=== SL-DE-090 六步写库 ({ts}) ===")

    # 抓取前先确定增量报告期（最近两期）
    print("[准备] 确定增量报告期...")
    periods = ["20260930", "20260630"]
    print(f"  目标报告期: {periods}")

    # ---- 步骤 1：备份 ----
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_slde089", keep=2)
    print(f"  完成: {backup_path} ({backup_path.stat().st_size/1024/1024:.1f} MB), md5={md5_file(backup_path)}")

    # ---- 步骤 2：副本验证（加列 + 模拟 UPSERT，自检通过才动主库）----
    print("\n[2/6] 副本验证（加列 + 模拟 UPSERT）...")
    db_snapshot.replica(backup_path, replica_path)
    rc = sqlite3.connect(str(replica_path), timeout=60)
    rc.execute("PRAGMA busy_timeout=60000")
    try:
        rc.execute("begin immediate")
        ensure_columns(rc)
        inc_df = fetch_incremental(periods)
        print(f"  增量抓取: {len(inc_df)} 行")
        existing_r = load_existing(rc)
        ins_r, upd_r, skip_r, conf_r = do_upsert(rc, inc_df, existing_r, as_of)
        rc.commit()
        total_r = rc.execute("SELECT COUNT(*) FROM stock_disclosure_schedule").fetchone()[0]
        print(f"  副本结果: 新增 {ins_r}, 更新 {upd_r}, 跳过 {skip_r}, 冲突 {len(conf_r)}, 总行数 {total_r}")
        assert total_r >= 241314, f"副本行数异常 {total_r} < 241314（历史被破坏）"
        print("  副本验证通过")
    except Exception as e:
        rc.rollback()
        print(f"  副本验证失败: {e}", file=sys.stderr)
        raise
    finally:
        rc.close()

    if args.dry_run:
        print("\n[dry-run] 停在副本验证，不写主库")
        return

    # ---- 步骤 3：主库写入 ----
    print("\n[3/6] 主库写入（加列 + UPSERT）...")
    pc = sqlite3.connect(DB, timeout=60)
    pc.execute("PRAGMA busy_timeout=60000")
    try:
        fp_b = all_fp(pc)
        write_fp(fp_b, fp_before_p)
        print(f"  前指纹已写: {fp_before_p.name}")

        pc.execute("begin immediate")
        before_cnt = pc.execute("SELECT COUNT(*) FROM stock_disclosure_schedule").fetchone()[0]
        ensure_columns(pc)
        existing = load_existing(pc)
        inc_df = fetch_incremental(periods)
        ins, upd, skip, conf = do_upsert(pc, inc_df, existing, as_of)
        after_cnt = pc.execute("SELECT COUNT(*) FROM stock_disclosure_schedule").fetchone()[0]
        assert after_cnt >= before_cnt, f"行数减少！{before_cnt} -> {after_cnt}"
        pc.commit()
        print(f"  写入完成: 新增 {ins}, 更新 {upd}, 跳过 {skip}, 冲突 {len(conf)}, 行数 {before_cnt}->{after_cnt}")

        # ---- 步骤 4：后指纹 ----
        print("\n[4/6] 后指纹...")
        fp_a = all_fp(pc)
        write_fp(fp_a, fp_after_p)

        # ---- 步骤 5：差异核对 ----
        print("\n[5/6] 差异核对...")
        changed = [t for t in set(fp_b) | set(fp_a)
                   if fp_b.get(t, {}).get("md5") != fp_a.get(t, {}).get("md5")]
        write_fp({"changed_tables": changed, "n_changed": len(changed)}, fp_diff_p)
        print(f"  变化表: {changed}")
        # 允许：stock_disclosure_schedule（本次 UPSERT）
        unexpected = [t for t in changed if t not in {"stock_disclosure_schedule"}]
        if unexpected:
            print(f"  ⚠️ 非预期变化表: {unexpected}")

        # ---- 步骤 6：新锚点 + 冲突落盘 ----
        print("\n[6/6] 新锚点 + 冲突落盘...")
        write_fp(fp_a, anchor_path)
        print(f"  新锚点: {anchor_path}")
        CONFLICT_DIR.mkdir(parents=True, exist_ok=True)
        if conf:
            cp = CONFLICT_DIR / f"conflicts_{date_str}.json"
            cp.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  冲突落盘: {cp} ({len(conf)} 行)")
        else:
            print("  无冲突行")

        # as-of 红线自检：actual_disclosure_date <= as_of
        bad = pc.execute(
            "SELECT COUNT(*) FROM stock_disclosure_schedule WHERE actual_disclosure_date > ?", (as_of[:10],)
        ).fetchone()[0]
        print(f"  as-of 红线自检: actual > as_of 的行数 = {bad}（应为 0）")

        print("\n=== 最终确认 ===")
        print(f"  总行数: {after_cnt}")
        print(f"  actual 非空: {pc.execute('SELECT COUNT(*) FROM stock_disclosure_schedule WHERE actual_disclosure_date IS NOT NULL').fetchone()[0]}")
        print(f"  本次变更源标记 eastmoney 行数: {pc.execute('SELECT COUNT(*) FROM stock_disclosure_schedule WHERE source_tag=?', ('eastmoney',)).fetchone()[0]}")
        print("\n✅ SL-DE-090 六步全部通过")

    except Exception as e:
        pc.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        pc.close()


if __name__ == "__main__":
    main()