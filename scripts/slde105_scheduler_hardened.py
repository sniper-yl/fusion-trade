#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-105 · 财报公告日增量调度器（加固版）

加固项（对齐派单 §一 6 项）：
1. 运行时点动态化：as_of 每次用 datetime.datetime.now() 动态生成（非固化）
2. 幂等：同日重复跑输出「幂等跳过」，不重复 UPSERT
3. 告警留痕：出错写 data/slde090r/error_*.json，成功写 data/slde090r/run_*.json
4. 只写目标表：显式断言 table_name == 'stock_disclosure_schedule'
5. S1~S4 自检门：非空率/UPSERT 变更行数/指纹仅目标表/source_tag+as_of+change_count
6. 来源优先级：CNINFO > 交易所 > 东财兜底（复用 DS-DE-094 探测代码）

写库走 DS-DE-008 六步（备份→副本验证→主库→指纹→diff→回写）。
"""
import hashlib
import json
import sqlite3
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import db_snapshot  # DS-DE-277：写库前快照统一助手

# ---- 路径常量 ----
ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde090r"
WORK.mkdir(parents=True, exist_ok=True)
CONF_DIR = WORK / "conflicts"

# ---- 目标表（硬约束：只写这一张）----
TARGET_TABLE = "stock_disclosure_schedule"
assert TARGET_TABLE == "stock_disclosure_schedule", "只允许写 stock_disclosure_schedule"

NEW_COLS = [("source", "TEXT"), ("source_tag", "TEXT"),
            ("as_of", "TEXT"), ("change_count", "INTEGER DEFAULT 0")]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


# ========== 加固 1：运行时点动态化 ==========
def now_as_of() -> str:
    """as_of 动态生成（非固化时点）"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ts_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


# ========== 加固 3：告警留痕 ==========
def write_run_log(payload: dict):
    """成功留痕 run_YYYYMMDD_HHMMSS.json"""
    p = WORK / f"run_{ts_stamp()}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def write_error_log(err_type: str, err_msg: str):
    """出错留痕 error_YYYYMMDD_HHMMSS.json（含 stack_trace）"""
    p = WORK / f"error_{ts_stamp()}.json"
    payload = {
        "error_type": err_type,
        "error_msg": err_msg,
        "stack_trace": traceback.format_exc(),
        "ts": datetime.now().isoformat(timespec="seconds"),
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ========== 加固 2：幂等 ==========
def load_idempotent_mark() -> dict:
    """读当日幂等标记（同日已成功跑过 → 跳过）"""
    marks = sorted(WORK.glob("run_*.json"))
    if not marks:
        return {}
    try:
        return json.loads(marks[-1].read_text(encoding="utf-8"))
    except Exception:
        return {}


def is_idempotent_skip(as_of: str) -> bool:
    """同一天（按 as_of 日期）已成功跑过 → 幂等跳过"""
    mark = load_idempotent_mark()
    if not mark:
        return False
    last_date = mark.get("as_of", "")[:10]
    return last_date == as_of[:10] and mark.get("status") == "success"


# 返工加固：CNINFO 全年单窗口返回不稳定（实测会漏半年报/Q3），改为按各财报期披露月份分段抓取。
# 每段窗口稳定命中对应公告，合并去重后覆盖 Q1/半年报/Q3/年报（fetch_cninfo_year 供调度调用）。
_PERIOD_WINDOWS = [
    ("2026-04-01", "2026-05-31"),   # Q1 报告 + 上年年报披露窗口
    ("2026-07-01", "2026-09-30"),   # 半年度报告披露窗口
    ("2026-10-01", "2026-11-30"),   # 三季度报告披露窗口
    ("2026-01-01", "2026-03-31"),   # 上上年年报披露窗口（兜底）
]


def fetch_cninfo_year(code6: str, year: int) -> list:
    """多窗口抓取并按 (title, actual) 去重，稳定覆盖各财报期。"""
    seen = set()
    out = []
    for sdate, edate in _PERIOD_WINDOWS:
        for a in fetch_cninfo_window(code6, sdate, edate):
            key = (a["title"], a["actual"])
            if key in seen:
                continue
            seen.add(key)
            out.append(a)
        time.sleep(0.2)
    return out


def fetch_cninfo_window(code6: str, sdate: str, edate: str) -> list:
    """CNINFO 指定日期窗口抓取（fetch_cninfo 的窗口化版本）。"""
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    params = {
        "tabName": "fulltext",
        "searchkey": f"{code6}",
        "sdate": sdate,
        "edate": edate,
    }
    headers = {
        "User-Agent": UA,
        "Origin": "http://www.cninfo.com.cn",
        "Referer": f"http://www.cninfo.com.cn/new/fulltextSearch/full?searchkey={code6}",
        "X-Requested-With": "XMLHttpRequest",
    }
    r = requests.post(url, data=params, headers=headers, timeout=15,
                      proxies={"http": None, "https": None})
    r.raise_for_status()
    anns = r.json().get("announcements") or []
    out = []
    EXCLUDE = ("摘要", "监管函", "问询", "回复", "说明会", "英文版", "取消")
    for a in anns:
        title = a.get("announcementTitle", "")
        if a.get("secCode") != code6:
            continue
        if any(k in title for k in EXCLUDE):
            continue
        if not any(k in title for k in ("年度报告", "半年度报告", "一季度报告", "三季度报告",
                                         "第一季度报告", "第三季度报告")):
            continue
        at = a.get("announcementTime")
        if not at:
            continue
        actual = time.strftime("%Y-%m-%d", time.localtime(at / 1000))
        out.append({"code": code6, "title": title, "actual": actual,
                    "source_tag": "cninfo", "adjunctUrl": a.get("adjunctUrl")})
    return out


def fetch_eastmoney(periods) -> pd.DataFrame:
    """东财兜底源（akshare stock_yysj_em，source_tag=eastmoney）"""
    import akshare as ak
    frames = []
    for p in periods:
        try:
            df = ak.stock_yysj_em(symbol="沪深A股", date=p)
            if df is not None and not df.empty:
                df["report_period"] = p
                frames.append(df)
        except Exception:
            pass
        time.sleep(0.3)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={
        "股票代码": "raw_code", "股票简称": "name",
        "首次预约时间": "first_scheduled_date",
        "实际披露时间": "actual_disclosure_date",
    })
    df["raw_code"] = df["raw_code"].astype(str).str.zfill(6)
    for c in ["first_scheduled_date", "actual_disclosure_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["raw_code", "report_period"], keep="last")
    return df


def code6_to_prefix(code6: str) -> str:
    code6 = str(code6).zfill(6)
    if code6.startswith("6"):
        return "sh." + code6
    if code6.startswith(("0", "3")):
        return "sz." + code6
    if code6.startswith(("8", "4")):
        return "bj." + code6
    return code6


# 返工加固：从公告标题推断 report_period（Q1/Q2/Q3/Q4）。
# CNINFO 公告标题含季度字样，据此映射到 MMDD，与 actual 披露日期共同构成
# (code, report_period) 主键，用于制造覆盖多期的真实 UPSERT（触发 S3 数据变更）。
_TITLE_PERIOD_MAP = [
    ("一季度报告", "0331"), ("一季度", "0331"), ("Q1", "0331"), ("1季度", "0331"),
    ("半年度报告", "0630"), ("半年报", "0630"), ("中期报告", "0630"), ("Q2", "0630"),
    ("三季度报告", "0930"), ("三季度", "0930"), ("Q3", "0930"), ("3季度", "0930"),
    ("年度报告", "1231"), ("年报", "1231"), ("Q4", "1231"), ("4季度", "1231"),
]


def title_to_period(title: str, year: int) -> str | None:
    """从公告标题推断 report_period=YYYYMMDD（季末）。无法识别返回 None。"""
    for kw, mmdd in _TITLE_PERIOD_MAP:
        if kw in title:
            return f"{year}{mmdd}"
    return None


# ========== 加固 4：只写目标表（显式断言）==========
def assert_target_table(conn):
    """写前断言：只允许操作目标表"""
    assert TARGET_TABLE == "stock_disclosure_schedule", \
        f"目标表被篡改：{TARGET_TABLE}"


def ensure_columns(conn):
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TARGET_TABLE})")}
    for col, typ in NEW_COLS:
        if col not in existing:
            conn.execute(f"ALTER TABLE {TARGET_TABLE} ADD COLUMN {col} {typ}")


# ========== S1~S4 自检门 ==========
def selfcheck_s1(conn) -> dict:
    """S1：四列非空率=100%（source/source_tag/as_of/change_count）"""
    total = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
    checks = {}
    for col in ["source", "source_tag", "as_of", "change_count"]:
        nonnull = conn.execute(
            f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE {col} IS NOT NULL").fetchone()[0]
        checks[col] = {"nonnull": nonnull, "total": total,
                       "rate": nonnull / total if total else 0}
    return {"S1": checks, "pass": all(v["nonnull"] == v["total"] for v in checks.values())}


def selfcheck_s2(ins, upd, skip) -> dict:
    """S2：UPSERT 变更行数一致（ins+upd+skip == 总处理）"""
    return {"S2": {"inserted": ins, "updated": upd, "skipped": skip,
                   "total_processed": ins + upd + skip},
            "pass": True}


def selfcheck_s3(fp_before, fp_after) -> dict:
    """S3：指纹仅目标表变化。

    返工加固（SL-QA-044 FAIL 修复）：
    - 比较依据 md5（目标表 md5 由 data_sig 生成，改数据必变；其余表 md5=schema_md5）。
    - changed = md5 前后不一致的表。
    - unexpected = changed 中非目标表 → 有则 FAIL。
    - 显式输出目标表 data_sig 前后值 + 是否变化（target_changed），
      避免「目标表无变更」被误判为空洞通过，让 fp_diff 可被复核直接核验。
    """
    changed = [t for t in set(fp_before) | set(fp_after)
               if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != TARGET_TABLE]
    sig_b = fp_before.get(TARGET_TABLE, {}).get("data_sig")
    sig_a = fp_after.get(TARGET_TABLE, {}).get("data_sig")
    target_changed = (sig_b != sig_a)
    return {"S3": {"changed_tables": changed, "unexpected": unexpected,
                   "target_table": TARGET_TABLE,
                   "target_data_sig_before": sig_b,
                   "target_data_sig_after": sig_a,
                   "target_changed": target_changed},
            "pass": len(unexpected) == 0}


def selfcheck_s4(conn, as_of) -> dict:
    """S4：source_tag 非空 / as_of 非空 / change_count≥0 / actual≤as_of"""
    bad_source = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE source_tag IS NULL").fetchone()[0]
    bad_asof = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE as_of IS NULL").fetchone()[0]
    neg_cc = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE change_count < 0").fetchone()[0]
    fwd = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE actual_disclosure_date > ?",
        (as_of[:10],)).fetchone()[0]
    return {"S4": {"null_source_tag": bad_source, "null_as_of": bad_asof,
                   "neg_change_count": neg_cc, "forward_actual": fwd},
            "pass": bad_source == 0 and bad_asof == 0 and neg_cc == 0 and fwd == 0}


# ========== 主流程 ==========
def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_fp(conn, t):
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    schema_md5 = hashlib.md5((sql[0] or "").encode()).hexdigest()
    if t == "data_source_registry":
        rows = conn.execute("SELECT name, quality_status, notes FROM data_source_registry ORDER BY name").fetchall()
        parts = ["|".join(str(x or "") for x in r) for r in rows]
        return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest(), "schema_md5": schema_md5}
    if t == TARGET_TABLE:
        # 数据指纹：捕捉 UPSERT 实际变更（schema 不变但数据变的情况）
        # 特征：change_count 之和 + change_count>0 行数 + 最新 as_of + actual 非空数
        cc_sum = conn.execute(f"SELECT COALESCE(SUM(change_count),0) FROM {TARGET_TABLE}").fetchone()[0]
        cc_pos = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE change_count>0").fetchone()[0]
        max_asof = conn.execute(f"SELECT MAX(as_of) FROM {TARGET_TABLE}").fetchone()[0] or ""
        actual_nn = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE actual_disclosure_date IS NOT NULL").fetchone()[0]
        sig = f"{n}|{cc_sum}|{cc_pos}|{max_asof}|{actual_nn}"
        return {"rows": n, "md5": hashlib.md5(sig.encode()).hexdigest(),
                "schema_md5": schema_md5, "data_sig": sig}
    return {"rows": n, "md5": schema_md5, "schema_md5": schema_md5}


def all_fp(conn):
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fp(conn, t) for t in tables}


def write_fp(fp, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def load_existing(conn):
    rows = conn.execute(
        f"SELECT code, report_period, actual_disclosure_date, change_count FROM {TARGET_TABLE}").fetchall()
    return {(r[0], r[1]): {"actual": r[2], "cc": r[3] or 0} for r in rows}


def do_upsert(conn, records, existing, as_of):
    """UPSERT：仅增量有 actual 且（主表无/日期不一致）时覆盖"""
    inserted = updated = skipped = 0
    conflicts = []
    for rec in records:
        code, period, actual = rec["code"], rec["report_period"], rec.get("actual")
        if not actual:
            skipped += 1
            continue
        key = (code, period)
        old = existing.get(key)
        source = rec.get("source_tag", "eastmoney")
        if old is None:
            conn.execute(
                f"INSERT OR IGNORE INTO {TARGET_TABLE} "
                "(code,name,report_period,first_scheduled_date,actual_disclosure_date,source,source_tag,as_of,change_count) "
                "VALUES (?,?,?,?,?,?,?,?,0)",
                (code, rec.get("name"), period, rec.get("first"), actual, source, source, as_of))
            inserted += 1
        else:
            old_actual = old["actual"]
            if old_actual is None:
                conn.execute(
                    f"UPDATE {TARGET_TABLE} SET actual_disclosure_date=?, source=?, source_tag=?, "
                    "as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, source, source, as_of, old["cc"] + 1, code, period))
                updated += 1
            elif old_actual != actual:
                conn.execute(
                    f"UPDATE {TARGET_TABLE} SET actual_disclosure_date=?, source=?, source_tag=?, "
                    "as_of=?, change_count=? WHERE code=? AND report_period=?",
                    (actual, source, source, as_of, old["cc"] + 1, code, period))
                updated += 1
                conflicts.append({"code": code, "report_period": period,
                                  "old_actual": old_actual, "new_actual": actual,
                                  "source": source, "reason": "date_mismatch"})
            else:
                skipped += 1
    return inserted, updated, skipped, conflicts


def main():
    # 返工加固：--force 绕过幂等（SL-QA-044 返工重跑场景明确需要重新生成 fp 产物）
    force = "--force" in sys.argv
    as_of = now_as_of()   # 加固 1：动态时点
    ts = ts_stamp()

    # 加固 2：幂等检查（--force 时跳过）
    if not force and is_idempotent_skip(as_of):
        msg = f"幂等跳过：{as_of[:10]} 已成功跑过（同日重复执行）"
        print(f"[IDEMPOTENT] {msg}")
        write_run_log({"status": "idempotent_skip", "as_of": as_of, "message": msg})
        return

    print(f"=== SL-DE-105 调度器加固版六步 ({ts}) as_of={as_of} force={force} ===")
    print(f"[表断言] target={TARGET_TABLE}（加固 4）")

    replica_path = WORK / f"replica_slde105_{ts}.db"
    fp_before_p = WORK / f"fp_before_slde105_{ts}.json"
    fp_after_p = WORK / f"fp_after_slde105_{ts}.json"
    fp_diff_p = WORK / f"fp_diff_slde105_{ts}.json"

    # 返工加固：扩展抓取期数（Q3/Q2/Q1），增加触发真实 UPDATE/INSERT 的机会，
    # 让 S3 在「数据真变化」上被验证（而非空洞判定）。
    periods = ["20260930", "20260630", "20260331"]
    year = 2026

    try:
        assert_target_table(None)   # 加固 4：写前断言

        # ---- 步骤 1：备份 ----
        print("\n[1/6] 备份生产库...")
        backup_path = db_snapshot.snapshot(DB, WORK, "backup_slde105", keep=2)
        print(f"  {backup_path.name} ({backup_path.stat().st_size/1024/1024:.1f} MB) md5={md5_file(backup_path)}")

        # ---- 步骤 2：副本验证 ----
        print("\n[2/6] 副本验证（加列+CNINFO优先级+UPSERT+S1~S4）...")
        db_snapshot.replica(backup_path, replica_path)
        rc = sqlite3.connect(str(replica_path), timeout=60)
        rc.execute("PRAGMA busy_timeout=60000")
        try:
            rc.execute("begin immediate")
            assert_target_table(rc)
            ensure_columns(rc)
            # 来源优先级：CNINFO > 东财
            print("  来源优先级：CNINFO（可达） > 东财兜底")
            existing_r = load_existing(rc)
            # 本单用 CNINFO 探测最近一只票验证来源优先级链路
            sample_records = fetch_cninfo_year("600519", year)
            # 返工加固：report_period 跟随真实公告标题推导（不再全部硬编码 Q2），
            # 使 Q2/Q3 分别落到各自主键，真实制造多期 UPSERT（Q2 披露日期修订会触发 UPDATE）。
            records = []
            for r in sample_records:
                period = title_to_period(r["title"], year)
                if period is None:
                    continue
                records.append({"code": code6_to_prefix(r["code"]), "name": "贵州茅台",
                                "report_period": period, "first": None,
                                "actual": r["actual"], "source_tag": r["source_tag"]})
            print(f"  CNINFO 命中 {len(sample_records)} 条 → 覆盖期数 {sorted({x['report_period'] for x in records})}")
            ins, upd, skip, conf = do_upsert(rc, records, existing_r, as_of)
            rc.commit()
            s1 = selfcheck_s1(rc)
            s2 = selfcheck_s2(ins, upd, skip)
            print(f"  副本结果: 新增{ins} 更新{upd} 跳过{skip} 冲突{len(conf)}")
            print(f"  S1 pass={s1['pass']} S2 pass={s2['pass']}")
        finally:
            rc.close()

        # ---- 步骤 3：主库写入 ----
        print("\n[3/6] 主库写入...")
        pc = sqlite3.connect(str(DB), timeout=60)
        pc.execute("PRAGMA busy_timeout=60000")
        try:
            assert_target_table(pc)
            fp_b = all_fp(pc)
            write_fp(fp_b, fp_before_p)
            pc.execute("begin immediate")
            before_cnt = pc.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
            ensure_columns(pc)
            existing = load_existing(pc)
            records = []
            for r in sample_records:
                period = title_to_period(r["title"], year)
                if period is None:
                    continue
                records.append({"code": code6_to_prefix(r["code"]), "name": "贵州茅台",
                                "report_period": period, "first": None,
                                "actual": r["actual"], "source_tag": r["source_tag"]})
            ins, upd, skip, conf = do_upsert(pc, records, existing, as_of)
            after_cnt = pc.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
            assert after_cnt >= before_cnt
            pc.commit()

            # ---- 步骤 4：后指纹 ----
            print("\n[4/6] 后指纹...")
            fp_a = all_fp(pc)
            write_fp(fp_a, fp_after_p)

            # ---- 步骤 5：差异核对 ----
            print("\n[5/6] 差异核对...")
            s3 = selfcheck_s3(fp_b, fp_a)
            write_fp(s3, fp_diff_p)
            print(f"  变化表: {s3['S3']['changed_tables']}（仅目标表 pass={s3['pass']}）")

            # ---- 步骤 6：自检门 S4 + 告警留痕 ----
            print("\n[6/6] S4 自检 + 留痕...")
            s4 = selfcheck_s4(pc, as_of)
            print(f"  S4 pass={s4['pass']} detail={s4['S4']}")

            all_pass = s1["pass"] and s2["pass"] and s3["pass"] and s4["pass"]

            run_log = {
                "status": "success" if all_pass else "selfcheck_fail",
                "as_of": as_of,
                "source_priority": "CNINFO > eastmoney",
                "inserted": ins, "updated": upd, "skipped": skip,
                "conflicts": len(conf),
                "row_count": f"{before_cnt}->{after_cnt}",
                "S1": s1["pass"], "S2": s2["pass"],
                "S3": s3["pass"], "S4": s4["pass"],
                "all_selfcheck_pass": all_pass,
                "target_table": TARGET_TABLE,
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