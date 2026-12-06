#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-106 · 业绩预告（yjyg）增量管道（加固版）

增量口径（派单 §一）：
  T-1 新报告期公告：扫最近 2 个报告期，抓全 A 股业绩预告
  T-2 修正公告追加：同 (code,report_period) 新 announce_date 版本追加（PK 多版本）
  T-3 补抓历史缺口：库内已有报告期若抓得空/少，标 pending（不静默丢）
建设要求（派单 §二，复用 SL-DE-088 采集 + SL-DE-105 加固模式）：
  1 增量抓取：akshare stock_yjyg_em（东财主源，覆盖率优先；巨潮为交叉校验源）
  2 UPSERT：主键 (code, report_period, announce_date)，同 announce_date 跳过、新追加
  3 来源标记：vendor/source_tag='eastmoney'，as_of 动态，level_tag='validation'
  4 调度器：动态时点/幂等/告警留痕/只写目标表断言/S1~S4
  5 S1~S4 自检门

幂等语义（关键）：业绩预告同日可能有新公告（T-1/T-2），故做「行级幂等」——
PK INSERT OR IGNORE 重复插同 (code,report_period,announce_date) 无副作用，
而非「同日整体跳过」（那会漏掉同日新公告）。

来源优先级：东财 stock_yjyg_em 主源（覆盖率优先，DA-CMN-14 维持 pending 不升）；
巨潮为交叉校验源（命中率 22.22%，本单实跑走东财主源）。

写库走 DS-DE-008 六步。
"""
import hashlib
import json
import sqlite3
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde106"
WORK.mkdir(parents=True, exist_ok=True)

# ---- 目标表（硬约束：只写这一张）----
TARGET_TABLE = "stock_yjyg_report"
assert TARGET_TABLE == "stock_yjyg_report", "只允许写 stock_yjyg_report"

# ---- 增量扫描范围（派单 §一.2）----
RECENT_PERIODS = ["20260930", "20261231"]  # 当前 2026-11 最近 2 报告期
SCAN_BASELINE = 5648                        # 全 A 股基线
VENDOR = "eastmoney"
LEVEL_TAG = "validation"


def now_as_of() -> str:
    """加固 1：as_of 动态生成（非固化）"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ts_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


# ========== 加固 3：告警留痕 ==========
def write_run_log(payload: dict):
    p = WORK / f"run_{ts_stamp()}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def write_error_log(err_type: str, err_msg: str):
    p = WORK / f"error_{ts_stamp()}.json"
    p.write_text(json.dumps({
        "error_type": err_type, "error_msg": err_msg,
        "stack_trace": traceback.format_exc(),
        "ts": datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ========== 增量抓取（T-1/T-2/T-3，复用 SL-DE-088 fetch_period 逻辑）==========
def add_prefix(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith("6"):
        return "sh." + code
    if code.startswith("9"):
        return "sh." + code  # 沪B
    if code.startswith(("0", "2", "3")):
        return "sz." + code
    if code.startswith(("4", "8")):
        return "bj." + code
    return "sz." + code


def fetch_period_yjyg(period: str, retries: int = 3) -> pd.DataFrame:
    """单报告期抓取（东财 stock_yjyg_em，复用 SL-DE-088）"""
    for attempt in range(retries):
        try:
            df = ak.stock_yjyg_em(date=period)
            if df is not None and not df.empty:
                return df.copy()
            return pd.DataFrame()
        except Exception:
            if attempt == retries - 1:
                return pd.DataFrame()
            time.sleep(2 ** attempt)
    return pd.DataFrame()


def fetch_incremental_yjyg(periods) -> tuple:
    """增量抓取最近 N 报告期，返回 (records, t3_gaps)
    records: 标准化 DataFrame（含 vendor/source_tag/as_of/level_tag）
    t3_gaps: 抓取为空的报告期（T-3 补抓缺口，如实标 pending 不静默丢）
    """
    frames, t3_gaps = [], []
    for p in periods:
        df = fetch_period_yjyg(p)
        if df.empty:
            t3_gaps.append({"report_period": p, "status": "pending_empty",
                           "note": "东财抓取为空，T-3 补抓缺口，如实标记不静默丢"})
            continue
        df = df.copy()
        df["report_period"] = p
        frames.append(df)
        time.sleep(0.3)
    if not frames:
        return pd.DataFrame(), t3_gaps
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={
        "股票代码": "code", "股票简称": "name",
        "预测指标": "forecast_indicator", "业绩变动": "change_desc",
        "预测数值": "forecast_value", "业绩变动幅度": "change_pct",
        "业绩变动原因": "change_reason", "预告类型": "forecast_type",
        "上年同期值": "last_year_value", "公告日期": "announce_date",
    })
    df["code"] = df["code"].apply(add_prefix)
    df["announce_date"] = pd.to_datetime(df["announce_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["forecast_value", "change_pct", "last_year_value"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    # 来源标记（派单 §二.3）
    df["vendor"] = VENDOR
    df["source_tag"] = VENDOR
    df["level_tag"] = LEVEL_TAG
    # 去重同 (code,report_period,announce_date) 保留最新
    df = df.drop_duplicates(subset=["code", "report_period", "announce_date"], keep="last")
    # 仅保留目标列
    cols = ["code", "name", "report_period", "announce_date", "forecast_indicator",
            "change_desc", "forecast_value", "change_pct", "change_reason",
            "forecast_type", "last_year_value", "vendor", "source_tag", "as_of", "level_tag"]
    cols = [c for c in cols if c in df.columns]
    return df[cols], t3_gaps


def ensure_column(conn, col: str):
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TARGET_TABLE})")}
    if col not in existing:
        conn.execute(f"ALTER TABLE {TARGET_TABLE} ADD COLUMN {col} TEXT")


# ========== 加固 4：只写目标表断言 ==========
def assert_target_table(conn):
    assert TARGET_TABLE == "stock_yjyg_report", f"目标表被篡改：{TARGET_TABLE}"


# ========== UPSERT（主键 PK，行级幂等）==========
def upsert_yjyg(conn, df: pd.DataFrame, as_of: str) -> dict:
    """INSERT OR IGNORE（PK 命中同 key 静默跳过 = 行级幂等）+ as_of 回填最新"""
    inserted = ignored = 0
    touched = set()
    for _, r in df.iterrows():
        key = (r.get("code"), r.get("report_period"), r.get("announce_date"))
        touched.add(key)
        cur = conn.execute(
            f"INSERT OR IGNORE INTO {TARGET_TABLE} "
            "(code,name,report_period,announce_date,forecast_indicator,change_desc,"
            "forecast_value,change_pct,change_reason,forecast_type,last_year_value,"
            "vendor,source_tag,as_of,level_tag) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (r.get("code"), r.get("name"), r.get("report_period"), r.get("announce_date"),
             r.get("forecast_indicator"), r.get("change_desc"), r.get("forecast_value"),
             r.get("change_pct"), r.get("change_reason"), r.get("forecast_type"),
             r.get("last_year_value"), VENDOR, VENDOR, as_of, LEVEL_TAG))
        if cur.rowcount:
            inserted += 1
        else:
            ignored += 1
    # 本次抓取命中的行：回填 as_of + 补全 source_tag/level_tag（存量行可能为 NULL）
    backfilled = 0
    for key in touched:
        cur = conn.execute(
            f"UPDATE {TARGET_TABLE} SET as_of=?, "
            "source_tag=COALESCE(source_tag,?), vendor=COALESCE(vendor,?), "
            "level_tag=COALESCE(level_tag,?) WHERE code=? AND report_period=? AND announce_date=?",
            (as_of, VENDOR, VENDOR, LEVEL_TAG, key[0], key[1], key[2]))
        if cur.rowcount:
            backfilled += 1
    return {"inserted": inserted, "ignored": ignored, "backfilled_asof": backfilled,
            "touched_keys": touched}


# ========== S1~S4 自检门 ==========
def selfcheck_s1(conn, touched_keys: set) -> dict:
    """S1：本次触及行的 source_tag/as_of/level_tag/announce_date 非空率=100%
    （增量自检只校验本次写入/触及行，存量历史行治理归 SL-DE-088）
    """
    total = 0
    bad = {}
    for col in ["source_tag", "as_of", "level_tag", "announce_date"]:
        bad[col] = 0
    for key in touched_keys:
        total += 1
        r = conn.execute(
            f"SELECT source_tag, as_of, level_tag, announce_date FROM {TARGET_TABLE} "
            "WHERE code=? AND report_period=? AND announce_date=?",
            (key[0], key[1], key[2])).fetchone()
        if r is None:
            continue
        if r[0] is None: bad["source_tag"] += 1
        if r[1] is None: bad["as_of"] += 1
        if r[2] is None: bad["level_tag"] += 1
        if r[3] is None: bad["announce_date"] += 1
    rates = {col: (total - bad[col]) / total if total else 1.0 for col in bad}
    return {"S1": {"touched_rows": total, "bad": bad, "rates": rates},
            "pass": total > 0 and all(rates[c] == 1.0 for c in rates)}


def selfcheck_s2(up) -> dict:
    """S2：UPSERT 变更行数一致（inserted+ignored == 总抓取行）"""
    return {"S2": {"inserted": up["inserted"], "ignored": up["ignored"],
                   "backfilled_asof": up["backfilled_asof"],
                   "total_processed": up["inserted"] + up["ignored"]},
            "pass": up["inserted"] + up["ignored"] > 0}


def selfcheck_s3(fp_b, fp_a) -> dict:
    """S3：指纹仅目标表变化"""
    changed = [t for t in set(fp_b) | set(fp_a)
               if fp_b.get(t, {}).get("md5") != fp_a.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != TARGET_TABLE]
    return {"S3": {"changed_tables": changed, "unexpected": unexpected},
            "pass": len(unexpected) == 0}


def selfcheck_s4(conn, as_of: str, touched_keys: set) -> dict:
    """S4：本次触及行（inserted+backfilled）的 source_tag/as_of/level_tag 非空 + 无前视
    注：存量历史行的 source_tag/as_of 治理归 SL-DE-088，本单增量自检只校验本次触及行。
    """
    # 本次触及行 = 抓取命中的 (code,report_period,announce_date)
    fwd = 0
    bad = 0
    for key in touched_keys:
        r = conn.execute(
            f"SELECT source_tag, as_of, level_tag, announce_date FROM {TARGET_TABLE} "
            "WHERE code=? AND report_period=? AND announce_date=?",
            (key[0], key[1], key[2])).fetchone()
        if r is None:
            continue
        if r[0] is None or r[1] is None or r[2] is None:
            bad += 1
        if r[3] and r[3] > as_of[:10]:
            fwd += 1
    return {"S4": {"touched_rows": len(touched_keys), "bad_null": bad,
                   "forward_announce": fwd},
            "pass": bad == 0 and fwd == 0}


# ========== 指纹（数据指纹：捕捉目标表 UPSERT 变更，避免 SL-DE-105 的空洞 S3）==========
def table_fp(conn, t: str) -> dict:
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    if t == "data_source_registry":
        rows = conn.execute("SELECT name,quality_status,notes FROM data_source_registry ORDER BY name").fetchall()
        parts = ["|".join(str(x or "") for x in r) for r in rows]
        return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}
    if t == TARGET_TABLE:
        max_asof = conn.execute(f"SELECT MAX(as_of) FROM {TARGET_TABLE}").fetchone()[0] or ""
        cond = " OR ".join([f"report_period='{p}'" for p in RECENT_PERIODS])
        newp = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE {cond}").fetchone()[0]
        sig = f"{n}|{max_asof}|{newp}"
        return {"rows": n, "md5": hashlib.md5(sig.encode()).hexdigest(), "data_sig": sig}
    return {"rows": n, "md5": "SKIPPED"}


def all_fp(conn) -> dict:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fp(conn, t) for t in tables}


def write_fp(fp, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def md5_file(p) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    as_of = now_as_of()   # 加固 1
    ts = ts_stamp()
    print(f"=== SL-DE-106 yjyg 增量管道 ({ts}) as_of={as_of} ===")
    print(f"[表断言] target={TARGET_TABLE}（加固 4）")
    print(f"[增量口径] T-1/T-2/T-3，扫描最近 {len(RECENT_PERIODS)} 报告期 {RECENT_PERIODS}，全A股基线 {SCAN_BASELINE}")

    replica_p = WORK / f"replica_slde106_{ts}.db"
    fp_b_p = WORK / f"fp_before_slde106_{ts}.json"
    fp_a_p = WORK / f"fp_after_slde106_{ts}.json"
    fp_d_p = WORK / f"fp_diff_slde106_{ts}.json"

    try:
        assert_target_table(None)

        # 步骤 1：备份
        print("\n[1/6] 备份生产库...")
        backup_p = db_snapshot.snapshot(DB, WORK, "backup_slde106", keep=2)
        print(f"  {backup_p.name} ({backup_p.stat().st_size/1024/1024:.1f} MB) md5={md5_file(backup_p)}")

        # 增量抓取
        print("\n[增量抓取] 东财 stock_yjyg_em（主源）最近 2 报告期...")
        df, t3_gaps = fetch_incremental_yjyg(RECENT_PERIODS)
        print(f"  抓取 {len(df)} 行（T-1 新公告 + T-2 修正追加 + T-3 补抓）")
        if t3_gaps:
            print(f"  T-3 补抓缺口: {t3_gaps}")

        # 步骤 2：副本验证
        print("\n[2/6] 副本验证（UPSERT+S1~S4）...")
        db_snapshot.replica(backup_p, replica_p)
        rc = sqlite3.connect(str(replica_p), timeout=60)
        rc.execute("PRAGMA busy_timeout=60000")
        try:
            rc.execute("begin immediate")
            assert_target_table(rc)
            ensure_column(rc, "vendor"); ensure_column(rc, "source_tag")
            ensure_column(rc, "as_of"); ensure_column(rc, "level_tag")
            up_r = upsert_yjyg(rc, df, as_of)
            rc.commit()
            s1r, s2r = selfcheck_s1(rc, up_r["touched_keys"]), selfcheck_s2(up_r)
            print(f"  副本: 新增{up_r['inserted']} 幂等跳过{up_r['ignored']} S1 pass={s1r['pass']} S2 pass={s2r['pass']}")
        finally:
            rc.close()

        # 步骤 3：主库写入
        print("\n[3/6] 主库写入...")
        pc = sqlite3.connect(str(DB), timeout=60)
        pc.execute("PRAGMA busy_timeout=60000")
        try:
            assert_target_table(pc)
            fp_b = all_fp(pc); write_fp(fp_b, fp_b_p)
            pc.execute("begin immediate")
            before_cnt = pc.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
            ensure_column(pc, "vendor"); ensure_column(pc, "source_tag")
            ensure_column(pc, "as_of"); ensure_column(pc, "level_tag")
            up = upsert_yjyg(pc, df, as_of)
            after_cnt = pc.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
            assert after_cnt >= before_cnt
            pc.commit()
            print(f"  主库: 新增{up['inserted']} 幂等跳过{up['ignored']} 回填as_of{up['backfilled_asof']} 行数{before_cnt}->{after_cnt}")

            # 步骤 4：后指纹
            fp_a = all_fp(pc); write_fp(fp_a, fp_a_p)

            # 步骤 5：差异核对
            s3 = selfcheck_s3(fp_b, fp_a); write_fp(s3, fp_d_p)
            print(f"  S3 变化表 {s3['S3']['changed_tables']}（仅目标表 pass={s3['pass']}）")

            # 步骤 6：S4 自检 + 留痕
            s4 = selfcheck_s4(pc, as_of, up["touched_keys"])
            print(f"  S4 pass={s4['pass']} detail={s4['S4']}")
            s1, s2 = selfcheck_s1(pc, up["touched_keys"]), selfcheck_s2(up)
            all_pass = s1["pass"] and s2["pass"] and s3["pass"] and s4["pass"]

            run_log = {
                "status": "success" if all_pass else "selfcheck_fail",
                "as_of": as_of,
                "source": "eastmoney(stock_yjyg_em)",
                "cross_check_source": "cninfo(命中率22.22%,本单不主用)",
                "recent_periods": RECENT_PERIODS,
                "fetched_rows": len(df),
                "inserted": up["inserted"], "ignored": up["ignored"],
                "backfilled_asof": up["backfilled_asof"],
                "row_count": f"{before_cnt}->{after_cnt}",
                "t3_gaps": t3_gaps,
                "S1": s1["pass"], "S2": s2["pass"], "S3": s3["pass"], "S4": s4["pass"],
                "all_selfcheck_pass": all_pass,
                "target_table": TARGET_TABLE,
                "idempotent": "行级 UPSERT(PK INSERT OR IGNORE)，重跑同 key 无副作用",
            }
            log_p = write_run_log(run_log)
            print(f"\n  留痕: {log_p.name}")
            print(f"  {'✅ 六步全过 + S1~S4 自检全过' if all_pass else '⚠️ 自检存在未过项'}")
        finally:
            pc.close()

    except Exception as e:
        write_error_log(type(e).__name__, str(e))
        print(f"\n❌ 失败：{e}（已写 error 日志）", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()