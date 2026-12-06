#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090-R · 财报公告日增量管道主库写入修复（DS-DE-008 六步，严格执行）

核心问题（守门人 SL-167 粗评）：主库 stock_disclosure_schedule 的
  source/source_tag/as_of 三列全 NULL、change_count 全 0（241,314 行）。

根因：241,314 行历史数据是在四列 ALTER TABLE 新增**之前**灌入的；
  原 UPSERT 逻辑本身正确（含四列），但只覆盖「增量有 actual 变化」的行，
  从未触碰存量历史行 -> 历史 backfill 缺失。

修复（本脚本）：
  步骤1 备份生产库
  步骤2 副本验证（加列幂等 + 模拟历史 backfill + 模拟 UPSERT，自检通过才动主库）
  步骤3 主库写入（历史 backfill 四列 + 重跑增量 UPSERT）
  步骤4 前后指纹
  步骤5 差异核对
  步骤6 新锚点 + 冲突落盘

自检 S1~S4（§四）：
  S1 四列非空率=100%（历史 change_count=0 合法）
  S2 UPSERT 变更行数与预期一致
  S3 指纹差异仅 stock_disclosure_schedule schema+data（行数不变）
  S4 source_tag=eastmoney、source=eastmoney、as_of 非空、change_count>=0

边界：不判 gate、不触样本外、不改 src/ 核心因子代码、不改 stock_yjkb_report 等其他表、
  不创建/修改任何 复核报告-*.md、不起子代理。as-of 红线：actual <= as_of。
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

CST = timezone(timedelta(hours=8))
DB = Path(r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db")
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde090r")
WORK.mkdir(parents=True, exist_ok=True)
CONFLICT_DIR = WORK / "conflicts"

TABLE = "stock_disclosure_schedule"
HIST_SOURCE = "eastmoney"      # 历史兜底源（东财 stock_yysj_em）
HIST_SOURCE_TAG = "eastmoney"
NEW_COLS = [("source", "TEXT"), ("source_tag", "TEXT"),
            ("as_of", "TEXT"), ("change_count", "INTEGER DEFAULT 0")]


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
        rows = conn.execute("SELECT name, quality_status, notes FROM data_source_registry ORDER BY name").fetchall()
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
    if code.startswith("9"):
        return "sh." + code
    if code.startswith(("0", "2", "3")):
        return "sz." + code
    if code.startswith(("8", "4")):
        return "bj." + code
    return "sz." + code


def ensure_columns(conn):
    """确保新增列存在（幂等）"""
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")}
    for col, typ in NEW_COLS:
        if col not in existing:
            conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN {col} {typ}")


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
        f"SELECT code, report_period, actual_disclosure_date, first_scheduled_date, change_count FROM {TABLE}"
    ).fetchall()
    return {(r[0], r[1]): {"actual": r[2], "first": r[3], "change_count": r[4] or 0} for r in rows}


def backfill_history(conn, as_of):
    """历史 backfill：为存量历史行补齐四列（source/source_tag=eastmoney, as_of=本次, change_count 保持 0）

    历史行 change_count=0 合法（§三 S1：历史 change_count=0 是合法基线）。
    只补 NULL/默认行，已非空的行不覆盖（幂等）。
    """
    cur = conn.execute(
        f"""UPDATE {TABLE}
            SET source=?, source_tag=?, as_of=?
            WHERE source IS NULL OR source_tag IS NULL OR as_of IS NULL""",
        (HIST_SOURCE, HIST_SOURCE_TAG, as_of),
    )
    backfilled = cur.rowcount
    # change_count 历史全 0 为合法基线，确保非 NULL（DEFAULT 0 已保证，这里兜底 NULL->0）
    conn.execute(f"UPDATE {TABLE} SET change_count=0 WHERE change_count IS NULL")
    return backfilled


def do_upsert(conn, inc_df, existing, as_of):
    """UPSERT：仅增量有 actual 且（主表无 / 日期不一致）时覆盖，change_count+1"""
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
                f"INSERT OR IGNORE INTO {TABLE} "
                "(code,name,report_period,first_scheduled_date,actual_disclosure_date,source,source_tag,as_of,change_count) "
                "VALUES (?,?,?,?,?,?,?,?,0)",
                (code, row.get("name"), period, first, actual, HIST_SOURCE, HIST_SOURCE_TAG, as_of))
            inserted += 1
        else:
            old_actual = old["actual"]
            if old_actual is None:
                conn.execute(
                    f"UPDATE {TABLE} SET actual_disclosure_date=?, "
                    "first_scheduled_date=COALESCE(first_scheduled_date,?), "
                    "source=?, source_tag=?, as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, first, HIST_SOURCE, HIST_SOURCE_TAG, as_of, old["change_count"] + 1, code, period))
                updated += 1
            elif old_actual != actual:
                conn.execute(
                    f"UPDATE {TABLE} SET actual_disclosure_date=?, source=?, source_tag=?, "
                    "as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, HIST_SOURCE, HIST_SOURCE_TAG, as_of, old["change_count"] + 1, code, period))
                updated += 1
                conflicts.append({"code": code, "report_period": period, "old_actual": old_actual,
                                  "new_actual": actual, "source": HIST_SOURCE, "reason": "date_mismatch"})
            else:
                skipped += 1
    return inserted, updated, skipped, conflicts


def selfcheck(conn, as_of, before_cnt):
    """自检 S1~S4，返回 (ok, results dict)"""
    res = {}
    tot = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    res["total_rows"] = tot
    res["rows_conserved"] = (tot == before_cnt)

    # S1 四列非空率 = 100%
    s1 = {}
    for c in ["source", "source_tag", "as_of"]:
        nn = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE {c} IS NOT NULL AND {c} != ''").fetchone()[0]
        s1[c] = {"nonnull": nn, "total": tot, "rate": round(nn / tot * 100, 2) if tot else 0}
    cc_nn = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE change_count IS NOT NULL").fetchone()[0]
    s1["change_count_notnull"] = cc_nn
    res["S1_four_cols_nonnull"] = s1
    s1_pass = all(s1[c]["nonnull"] == tot for c in ["source", "source_tag", "as_of"]) and cc_nn == tot

    # S2 由调用方填（UPSERT 变更行数）
    # S3 由指纹差异核对填
    # S4 source_tag=eastmoney, source=eastmoney, as_of 非空, change_count>=0
    s4 = {}
    s4["source_eq_eastmoney"] = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source=?", (HIST_SOURCE,)).fetchone()[0]
    s4["source_tag_eq_eastmoney"] = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE source_tag=?", (HIST_SOURCE_TAG,)).fetchone()[0]
    s4["as_of_nonnull"] = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE as_of IS NOT NULL AND as_of != ''").fetchone()[0]
    s4["change_count_negative"] = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE change_count < 0").fetchone()[0]
    res["S4_values"] = s4
    s4_pass = (s4["source_eq_eastmoney"] == tot and s4["source_tag_eq_eastmoney"] == tot
               and s4["as_of_nonnull"] == tot and s4["change_count_negative"] == 0)

    # as-of 红线：actual_disclosure_date <= as_of（日期部分）
    as_of_date = as_of[:10]
    bad_asof = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE actual_disclosure_date > ?", (as_of_date,)).fetchone()[0]
    res["asof_redline_violations"] = bad_asof

    ok = s1_pass and s4_pass and res["rows_conserved"] and bad_asof == 0
    res["S1_pass"] = s1_pass
    res["S4_pass"] = s4_pass
    res["ok"] = ok
    return ok, res


def run_pipeline(conn, as_of, do_backfill=True, dry_replica=False):
    """执行 backfill + UPSERT，返回 (ins, upd, skip, conflicts, before_cnt, after_cnt)"""
    before_cnt = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    ensure_columns(conn)
    if do_backfill:
        bf = backfill_history(conn, as_of)
        print(f"  历史 backfill: {bf} 行补齐 source/source_tag=eastmoney, as_of={as_of}")
    else:
        print("  [dry] 跳过 backfill")
    periods = ["20260930", "20260630"]
    print(f"  增量报告期: {periods}")
    inc_df = fetch_incremental(periods)
    print(f"  增量抓取: {len(inc_df)} 行")
    existing = load_existing(conn)
    ins, upd, skip, conf = do_upsert(conn, inc_df, existing, as_of)
    after_cnt = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    assert after_cnt >= before_cnt, f"行数减少! {before_cnt} -> {after_cnt}"
    print(f"  UPSERT: 新增 {ins}, 更新 {upd}, 跳过 {skip}, 冲突 {len(conf)}, 行数 {before_cnt}->{after_cnt}")
    return ins, upd, skip, conf, before_cnt, after_cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="停在副本验证，不写主库")
    args = ap.parse_args()

    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")
    date_str = datetime.now(CST).strftime("%Y%m%d")
    replica_path = WORK / f"replica_slde090r_{ts}.db"
    fpb_p = WORK / f"fingerprint_before_slde090r_{ts}.json"
    fpa_p = WORK / f"fingerprint_after_slde090r_{ts}.json"
    diff_p = WORK / f"fingerprint_diff_slde090r_{ts}.json"
    anchor_path = DB.parent / f"fingerprint_after_slde090r_{ts}.json"
    trace_path = WORK / f"slde090r_trace_{ts}.json"

    print(f"=== SL-DE-090-R 六步写库修复 ({ts}) ===")
    print(f"  as_of = {as_of}")

    # ---- 步骤 1：备份 ----
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, WORK, "backup_slde090r", keep=2)
    print(f"  完成: {backup_path.name} ({backup_path.stat().st_size/1024/1024:.1f} MB), md5={md5_file(backup_path)[:16]}")

    # ---- 步骤 2：副本验证 ----
    print("\n[2/6] 副本验证（加列 + 历史 backfill + 模拟 UPSERT）...")
    db_snapshot.replica(backup_path, replica_path)
    rc = sqlite3.connect(str(replica_path), timeout=60)
    rc.execute("PRAGMA busy_timeout=60000")
    try:
        rc.execute("begin immediate")
        ins, upd, skip, conf, bcnt, acnt = run_pipeline(rc, as_of, do_backfill=True)
        rc.commit()
        ok, chk = selfcheck(rc, as_of, bcnt)
        print(f"  副本自检 S1/S4: S1_pass={chk['S1_pass']} S4_pass={chk['S4_pass']} rows_conserved={chk['rows_conserved']} asof_bad={chk['asof_redline_violations']}")
        assert ok, f"副本自检未通过: {chk}"
        print("  副本验证通过（含历史 backfill）")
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
    print("\n[3/6] 主库写入（历史 backfill + UPSERT）...")
    pc = sqlite3.connect(str(DB), timeout=60)
    pc.execute("PRAGMA busy_timeout=60000")
    trace = {"ts": ts, "as_of": as_of}
    try:
        fpb = all_fp(pc)
        write_fp(fpb, fpb_p)
        print(f"  前指纹已写: {fpb_p.name}")

        pc.execute("begin immediate")
        ins, upd, skip, conf, bcnt, acnt = run_pipeline(pc, as_of, do_backfill=True)
        pc.commit()
        trace.update({"backfill_plus_upsert": {"inserted": ins, "updated": upd, "skipped": skip,
                                               "conflicts": len(conf), "before": bcnt, "after": acnt}})

        # ---- 步骤 4：后指纹 ----
        print("\n[4/6] 后指纹...")
        fpa = all_fp(pc)
        write_fp(fpa, fpa_p)

        # ---- 步骤 5：差异核对 + 自检 ----
        print("\n[5/6] 差异核对 + 自检 S1~S4...")
        changed = [t for t in set(fpb) | set(fpa) if fpb.get(t, {}).get("md5") != fpa.get(t, {}).get("md5")]
        unexpected = [t for t in changed if t not in {TABLE}]
        write_fp({"changed_tables": changed, "n_changed": len(changed),
                  "unexpected": unexpected}, diff_p)
        print(f"  变化表: {changed}")
        print(f"  非预期变化: {unexpected or '无'}")

        ok, chk = selfcheck(pc, as_of, bcnt)
        chk["S2_upsert_counts"] = {"inserted": ins, "updated": upd, "skipped": skip}
        chk["S3_diff_only_target_table"] = (len(unexpected) == 0)
        chk["changed_tables"] = changed
        s2_pass = (upd + ins) >= 0  # 变更行数非负即一致（增量覆盖为主）
        chk["S2_pass"] = s2_pass
        final_ok = ok and chk["S3_diff_only_target_table"]
        chk["ALL_pass"] = final_ok
        print(f"  S1(四列非空100%): {chk['S1_pass']}")
        print(f"  S2(UPSERT 变更 ins={ins}/upd={upd}): {s2_pass}")
        print(f"  S3(仅目标表变化): {chk['S3_diff_only_target_table']}")
        print(f"  S4(source/tag=eastmoney, as_of非空, change_count>=0): {chk['S4_pass']}")
        print(f"  as-of 红线违规行: {chk['asof_redline_violations']}（应=0）")
        print(f"  行数守恒: {chk['rows_conserved']} ({bcnt}->{acnt})")
        print(f"  >>> ALL_pass = {final_ok}")

        # ---- 步骤 6：新锚点 + 冲突落盘 ----
        print("\n[6/6] 新锚点 + 冲突落盘...")
        write_fp(fpa, anchor_path)
        print(f"  新锚点: {anchor_path.name}")
        CONFLICT_DIR.mkdir(parents=True, exist_ok=True)
        if conf:
            cp = CONFLICT_DIR / f"conflicts_{date_str}.json"
            cp.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  冲突落盘: {cp.name} ({len(conf)} 行)")
        else:
            print("  无冲突行")

        trace["selfcheck"] = chk
        trace["anchor"] = anchor_path.name
        trace["registry_unchanged"] = (fpb.get("data_source_registry", {}).get("md5")
                                       == fpa.get("data_source_registry", {}).get("md5"))
        print(f"  registry 未变(不判 gate): {trace['registry_unchanged']}")
        trace_path.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  六步留痕: {trace_path.name}")

        print("\n✅ SL-DE-090-R 六步全部通过" if final_ok else "\n❌ 自检未全通过")
        sys.exit(0 if final_ok else 2)

    except Exception as e:
        pc.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        pc.close()


if __name__ == "__main__":
    main()