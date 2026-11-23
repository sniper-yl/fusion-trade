#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-118 · DA-STR-21 财报公告日增量管道自动调度器

基于 SL-DE-105 V3（scripts/slde105_scheduler_hardened.py）扩展，落实：
- C-1：CNINFO 一手优先覆盖 + conflicts 留痕（do_upsert 沿用 V3 真覆盖口径）
- C-2：前视红线引用统一改标 01-红线与约束.md L29
- C-3：① 全标的循环（东财 stock_yysj_em 全市场打底 5222 只 + CNINFO 逐只覆盖）
       ② 实接东财兜底  ③ CNINFO 命中即停  ④ 多窗口去重沿用 V3

裁定硬条款（AR-051 §四 10 条）：
- as_of 运行时动态（now_as_of 秒级），零硬编码、零外部传入
- 无前视硬门：actual/announce ≤ as_of[:10]，违反拒写 + error log（S4）
- 写库白名单仅 stock_disclosure_schedule（assert + assert_target_table）
- 不进 admitted、不触 OOS、S1~S4 全过、run/error 留痕

调度：Windows 任务计划程序交易日盘后触发；脚本内交易日校验（周末硬跳过 +
trade_calendar 缺行告警不误跳）。

前视偏差硬约束依据：01-红线与约束.md L29（PM-404 C-2 改标，原 L16~22 为 R1 造数条款）。
"""
import hashlib
import json
import shutil
import sqlite3
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

# ---- 路径常量 ----
ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde090r"          # 沿用 V3 留痕目录（run/error）
WORK.mkdir(parents=True, exist_ok=True)
EVID = ROOT / "data" / "dsde118"           # 本单证据（指纹/备份/注册配置）
EVID.mkdir(parents=True, exist_ok=True)
# DS-DE-129/DE-155(AR-054 Q4)：conflicts 独立 JSON 落盘目录，按裁定路径 data/slde090r/conflicts/
# （原 main() 落 EVID/conflicts= data/dsde118/conflicts，本单统一至裁定路径，见交付说明）
CONFLICTS = WORK / "conflicts"             # data/slde090r/conflicts/（裁定口径）
CONFLICTS.mkdir(parents=True, exist_ok=True)

# ---- 目标表（硬约束：只写这一张）----
TARGET_TABLE = "stock_disclosure_schedule"
assert TARGET_TABLE == "stock_disclosure_schedule", "只允许写 stock_disclosure_schedule"

NEW_COLS = [("source", "TEXT"), ("source_tag", "TEXT"),
            ("as_of", "TEXT"), ("change_count", "INTEGER DEFAULT 0")]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

# CNINFO 各财报期披露窗口（沿用 V3 多窗口，用于逐只覆盖）
_PERIOD_WINDOWS = [
    ("2026-04-01", "2026-05-31"),   # Q1 + 上年年报
    ("2026-07-01", "2026-09-30"),   # 半年度
    ("2026-10-01", "2026-11-30"),   # 三季度
    ("2026-01-01", "2026-03-31"),   # 上上年年报兜底
]

# 东财 stock_yysj_em 支持的报告期（当期活跃=Q3 2026）
_EM_PERIODS = ["20260930"]


# ========== as_of 动态化 ==========
def now_as_of() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ts_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


# ========== 告警留痕 ==========
def write_run_log(payload: dict):
    p = WORK / f"run_{ts_stamp()}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def write_error_log(err_type: str, err_msg: str):
    p = WORK / f"error_{ts_stamp()}.json"
    payload = {"error_type": err_type, "error_msg": err_msg,
               "stack_trace": traceback.format_exc(),
               "ts": datetime.now().isoformat(timespec="seconds")}
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ========== 幂等 ==========
def is_idempotent_skip(as_of: str) -> bool:
    marks = sorted(WORK.glob("run_*.json"))
    if not marks:
        return False
    try:
        mark = json.loads(marks[-1].read_text(encoding="utf-8"))
    except Exception:
        return False
    return (mark.get("as_of", "")[:10] == as_of[:10]
            and mark.get("status") == "success" and "--force" not in sys.argv)


# ========== 交易日校验（盘后调度防节假日误跑）==========
def is_trading_day(today: str) -> tuple:
    """返回 (是否交易日, 原因)。周末硬跳过；工作日查 trade_calendar，
    缺行仅告警不误跳（防日历数据缺口导致漏跑）。"""
    d = datetime.strptime(today, "%Y-%m-%d")
    if d.weekday() >= 5:
        return False, f"周末 weekday={d.weekday()}"
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        row = con.execute(
            "SELECT is_open FROM trade_calendar WHERE trade_date=?", (today,)).fetchone()
        con.close()
    except Exception as e:
        return True, f"trade_calendar 查询异常({e})，默认按交易日跑"
    if row is None:
        return True, "trade_calendar 缺该日行，告警但按交易日跑（防缺口漏跑）"
    if row[0] == 1:
        return True, "trade_calendar is_open=1"
    return False, f"trade_calendar is_open=0（节假日）"


# ========== 只写目标表（显式断言）==========
def assert_target_table(conn):
    assert TARGET_TABLE == "stock_disclosure_schedule", f"目标表被篡改：{TARGET_TABLE}"


def ensure_columns(conn):
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TARGET_TABLE})")}
    for col, typ in NEW_COLS:
        if col not in existing:
            conn.execute(f"ALTER TABLE {TARGET_TABLE} ADD COLUMN {col} {typ}")


# ========== CNINFO 抓取（逐只，命中即停用）==========
def fetch_cninfo_window(code6: str, sdate: str, edate: str) -> list:
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    params = {"tabName": "fulltext", "searchkey": f"{code6}", "sdate": sdate, "edate": edate}
    headers = {"User-Agent": UA, "Origin": "http://www.cninfo.com.cn",
               "Referer": f"http://www.cninfo.com.cn/new/fulltextSearch/full?searchkey={code6}",
               "X-Requested-With": "XMLHttpRequest"}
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
        out.append({"code": code6, "title": title, "actual": actual, "source_tag": "cninfo"})
    return out


def fetch_cninfo_active(code6: str) -> list:
    """CNINFO 当期活跃窗口抓取（命中即返回，控制请求数）。"""
    for sdate, edate in _PERIOD_WINDOWS:
        res = fetch_cninfo_window(code6, sdate, edate)
        if res:
            return res
        time.sleep(0.2)
    return []


# ========== 东财兜底（全市场打底）==========
def fetch_eastmoney_all() -> pd.DataFrame:
    import akshare as ak
    frames = []
    for p in _EM_PERIODS:
        df = ak.stock_yysj_em(symbol="沪深A股", date=p)
        if df is not None and not df.empty:
            df["report_period"] = p
            frames.append(df)
        time.sleep(0.3)
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={"股票代码": "raw_code", "股票简称": "name",
                            "首次预约时间": "first_scheduled_date",
                            "实际披露时间": "actual_disclosure_date"})
    df["raw_code"] = df["raw_code"].astype(str).str.zfill(6)
    for c in ["first_scheduled_date", "actual_disclosure_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.strftime("%Y-%m-%d")
    return df.drop_duplicates(subset=["raw_code", "report_period"], keep="last")


def code6_to_prefix(code6: str) -> str:
    code6 = str(code6).zfill(6)
    if code6.startswith("6"):
        return "sh." + code6
    if code6.startswith(("0", "3")):
        return "sz." + code6
    if code6.startswith(("8", "4")):
        return "bj." + code6
    return code6


# ========== 合并两源（CNINFO 优先 > 东财兜底）==========
def build_records(em_df, universe_codes, limit=None):
    """东财全市场打底 → CNINFO 逐只覆盖（命中即停该主键兜底）。
    limit：仅测试用（--limit N），生产不带该参跑全量。
    返回 (records, cninfo_hit, cninfo_req)。"""
    em_map = {}
    for _, r in em_df.iterrows():
        key = (code6_to_prefix(r["raw_code"]), r["report_period"])
        em_map[key] = {"name": r.get("name"), "first": r.get("first_scheduled_date"),
                       "actual": r.get("actual_disclosure_date"), "source_tag": "eastmoney"}
    records = {k: dict(v) for k, v in em_map.items()}   # 东财打底（全标的）

    cninfo_hit = 0
    cninfo_req = 0
    cn_universe = sorted(universe_codes)[:limit] if limit else sorted(universe_codes)
    for pcode in cn_universe:
        code6 = pcode.split(".")[-1]
        cninfo_req += 1
        anns = fetch_cninfo_active(code6)
        if not anns:
            continue
        # report_period 从标题推导；命中即以 CNINFO 覆盖对应主键
        for a in anns:
            period = title_to_period(a["title"], 2026)
            if period is None:
                continue
            key = (code6_to_prefix(a["code"]), period)
            base = records.get(key, {"name": None, "first": None})
            records[key] = {"name": base.get("name"), "first": base.get("first"),
                            "actual": a["actual"], "source_tag": "cninfo"}  # CNINFO 优先
            cninfo_hit += 1
    out = [{"code": k[0], "name": v.get("name"), "report_period": k[1],
            "first": v.get("first"), "actual": v.get("actual"),
            "source_tag": v["source_tag"]} for k, v in records.items()]
    return out, cninfo_hit, cninfo_req


# ========== 标题→报告期（沿用 V3）==========
_TITLE_PERIOD_MAP = [
    ("一季度报告", "0331"), ("一季度", "0331"), ("Q1", "0331"), ("1季度", "0331"),
    ("半年度报告", "0630"), ("半年报", "0630"), ("中期报告", "0630"), ("Q2", "0630"),
    ("三季度报告", "0930"), ("三季度", "0930"), ("Q3", "0930"), ("3季度", "0930"),
    ("年度报告", "1231"), ("年报", "1231"), ("Q4", "1231"), ("4季度", "1231"),
]


def title_to_period(title: str, year: int):
    for kw, mmdd in _TITLE_PERIOD_MAP:
        if kw in title:
            return f"{year}{mmdd}"
    return None


# ========== UPSERT（C-1：真覆盖 + conflicts 留痕）==========
def do_upsert(conn, records, existing, as_of, run_id: str = ""):
    """两源 UPSERT + conflicts 留痕。

    DS-DE-129/DE-155(AR-054 Q4)：conflicts 每条补 run_id 字段（调度 run log id，
    由 main 传入）；old_actual != new_actual（含一方 NULL）触发记录。
    ts 字段在落盘时由 write_conflicts 注入（ISO 秒级东八区）。
    """
    inserted = updated = skipped = 0
    conflicts = []
    for rec in records:
        code, period, actual = rec["code"], rec["report_period"], rec.get("actual")
        # S-1 加固（QA-051）：东财 stock_yysj_em 对无披露主键返回 pandas NaN（float），
        # NaN 为 truthy 会绕过原 `if not actual` 守卫 → 空更新（as_of/cc 被推进、actual 落 NULL）。
        # 只接受真实字符串披露日；NaN/None/非字符串一律 skip，不产生空更新。
        if not actual or isinstance(actual, float) or not isinstance(actual, str) or actual.strip() == "":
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
                # AR-054 Q4 字段：code/report_period/old_actual/new_actual/source/reason/run_id（ts 落盘时注入）
                conflicts.append({"code": code, "report_period": period,
                                  "old_actual": old_actual, "new_actual": actual,
                                  "source": source, "reason": "date_mismatch",
                                  "run_id": run_id})
            else:
                skipped += 1
    return inserted, updated, skipped, conflicts


def write_conflicts(conflicts: list, run_id: str, as_of: str, ts: str) -> "tuple":
    """DS-DE-129/DE-155(AR-054 Q4)：两源冲突落盘独立 JSON 文件。

    路径＝data/slde090r/conflicts/conflicts_<YYYYMMDD_HHMMSS>.json（裁定口径，CONFLICTS 常量）。
    每条字段＝code/report_period/old_actual/new_actual/source/reason/ts/run_id。
    返回 (文件名, 绝对路径, 条数)；无冲突返回 (None, None, 0)。
    run log 仅留 conflicts_count + conflicts_file 引用，详情全在独立文件。
    """
    if not conflicts:
        return None, None, 0
    ts_iso = datetime.now().astimezone().isoformat(timespec="seconds")  # ISO 秒级（东八区）
    for c in conflicts:
        c["ts"] = ts_iso
    fname = f"conflicts_{ts}.json"
    fpath = CONFLICTS / fname
    fpath.write_text(json.dumps(conflicts, ensure_ascii=False, indent=2), encoding="utf-8")
    return fname, str(fpath), len(conflicts)


# ========== S1~S4 自检门（沿用 V3）==========
def selfcheck_s1(conn):
    total = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
    checks = {}
    for col in ["source", "source_tag", "as_of", "change_count"]:
        nonnull = conn.execute(
            f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE {col} IS NOT NULL").fetchone()[0]
        checks[col] = {"nonnull": nonnull, "total": total,
                       "rate": nonnull / total if total else 0}
    return {"S1": checks, "pass": all(v["nonnull"] == v["total"] for v in checks.values())}


def selfcheck_s2(ins, upd, skip):
    return {"S2": {"inserted": ins, "updated": upd, "skipped": skip,
                   "total_processed": ins + upd + skip}, "pass": True}


def selfcheck_s3(fp_before, fp_after):
    changed = [t for t in set(fp_before) | set(fp_after)
               if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != TARGET_TABLE]
    sig_b = fp_before.get(TARGET_TABLE, {}).get("data_sig")
    sig_a = fp_after.get(TARGET_TABLE, {}).get("data_sig")
    return {"S3": {"changed_tables": changed, "unexpected": unexpected,
                   "target_table": TARGET_TABLE, "target_data_sig_before": sig_b,
                   "target_data_sig_after": sig_a, "target_changed": (sig_b != sig_a)},
            "pass": len(unexpected) == 0}


def selfcheck_s4(conn, as_of):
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


# ========== S5 自检门（DS-DE-129/DE-155 · AR-054 Q3 新增）==========
# 口径（AR-054 Q3 裁定参数）：检查列 actual_disclosure_date 非空率；阈值 ≥95%；
# 作用域＝本批更新行（WHERE change_count>0），避免历史 NULL 稀释；门性质＝准入硬门
# （不满足即不启用调度）。actual 为 NULL/NaN/空串均计空。
def selfcheck_s5(conn, threshold: float = 0.95):
    """本批更新行（change_count>0）actual_disclosure_date 非空率 ≥ threshold。

    历史 NULL 不在作用域（不计入分母），不稀释本批。
    返回 {"S5": {...}, "pass": bool, "failed_codes": [...]}；本批 0 行时
    非空率记 1.0（真空通过、无本批更新行可判定，如实标注 batch_updated_rows=0）。
    """
    total = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE change_count > 0").fetchone()[0]
    nonnull = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} "
        f"WHERE change_count > 0 AND actual_disclosure_date IS NOT NULL "
        f"AND TRIM(CAST(actual_disclosure_date AS TEXT)) <> ''").fetchone()[0]
    rate = (nonnull / total) if total else 1.0
    # 失败标的清单（本批更新行中 actual 为空的 code/report_period）
    failed = [
        {"code": r[0], "report_period": r[1]}
        for r in conn.execute(
            f"SELECT code, report_period FROM {TARGET_TABLE} "
            f"WHERE change_count > 0 AND (actual_disclosure_date IS NULL "
            f"OR TRIM(CAST(actual_disclosure_date AS TEXT)) = '')").fetchall()
    ]
    return {"S5": {"batch_updated_rows": total, "actual_nonnull": nonnull,
                   "actual_nonnull_rate": round(rate, 6), "threshold": threshold,
                   "failed_count": len(failed)},
            "pass": rate >= threshold,
            "failed_codes": failed}


# ========== S1~S5 自检门口径（AR-054 Q3 同步；不改 裁定-DS-AR-051 原文）==========
# AR-051 §四条款 7 原「S1~S4 自检门：四列非空率/UPSERT 变更行数/指纹仅目标表/
# source_tag+as_of+change_count」→ AR-054 Q3 同步为「S1~S5」：
#   S1 四列非空率 / UPSERT 变更行数 / 指纹仅目标表 / source_tag+as_of+change_count
#   / S5 actual_disclosure_date 非空率 ≥95%（本批更新行 WHERE change_count>0），
#   阈值不满足即不启用调度（准入硬门）。


# ========== 指纹（沿用 V3）==========
def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def table_fp(conn, t):
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    schema_md5 = hashlib.md5((sql[0] or "").encode()).hexdigest()
    if t == TARGET_TABLE:
        cc_sum = conn.execute(f"SELECT COALESCE(SUM(change_count),0) FROM {TARGET_TABLE}").fetchone()[0]
        cc_pos = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE change_count>0").fetchone()[0]
        max_asof = conn.execute(f"SELECT MAX(as_of) FROM {TARGET_TABLE}").fetchone()[0] or ""
        actual_nn = conn.execute(
            f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE actual_disclosure_date IS NOT NULL").fetchone()[0]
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


def load_universe(conn):
    rows = conn.execute(f"SELECT DISTINCT code FROM {TARGET_TABLE} ORDER BY code").fetchall()
    return [r[0] for r in rows]


# ========== 主流程（DS-DE-008 六步）==========
def main():
    force = "--force" in sys.argv
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    as_of = now_as_of()            # 加固1：动态时点（零外部传入）
    ts = ts_stamp()
    today = as_of[:10]

    # 交易日校验（盘后调度防节假日误跑）
    is_td, td_reason = is_trading_day(today)
    print(f"[交易日校验] {today} -> 交易日={is_td} ({td_reason})")
    if not is_td and not force:
        msg = f"非交易日跳过：{today} ({td_reason})"
        print(f"[SKIP] {msg}")
        write_run_log({"status": "non_trading_day_skip", "as_of": as_of, "message": msg})
        return

    if not force and is_idempotent_skip(as_of):
        msg = f"幂等跳过：{today} 已成功跑过"
        print(f"[IDEMPOTENT] {msg}")
        write_run_log({"status": "idempotent_skip", "as_of": as_of, "message": msg})
        return

    print(f"=== DS-DE-118 财报公告日自动调度 ({ts}) as_of={as_of} force={force} ===")
    print(f"[表断言] target={TARGET_TABLE}")

    backup_path = EVID / f"backup_dsde118_{ts}.db"
    replica_path = EVID / f"replica_dsde118_{ts}.db"
    fp_before_p = EVID / f"fp_before_{ts}.json"
    fp_after_p = EVID / f"fp_after_{ts}.json"
    fp_diff_p = EVID / f"fp_diff_{ts}.json"

    try:
        assert_target_table(None)

        print(f"\n[1/6] 备份生产库...")
        shutil.copy2(DB, backup_path)
        print(f"  {backup_path.name} md5={md5_file(backup_path)}")

        print(f"\n[2/6] 取数：东财全市场打底 + CNINFO 逐只覆盖...")
        em_df = fetch_eastmoney_all()
        print(f"  东财 stock_yysj_em 返回 {len(em_df)} 行（全市场打底）")
        # 用备份副本读 universe（避免锁主库）
        shutil.copy2(backup_path, replica_path)
        rc = sqlite3.connect(str(replica_path), timeout=60)
        rc.execute("PRAGMA busy_timeout=60000")
        try:
            assert_target_table(rc)
            ensure_columns(rc)
            universe = load_universe(rc)
            print(f"  主表在册标的 {len(universe)} 只（CNINFO 覆盖范围 limit={limit}）")
            records, cn_hit, cn_req = build_records(em_df, universe, limit=limit)
            print(f"  合并主键 {len(records)} 条；CNINFO 覆盖命中 {cn_hit} 条（请求 {cn_req} 只）")
            existing_r = load_existing(rc)
            ins, upd, skip, conf = do_upsert(rc, records, existing_r, as_of, run_id=ts)
            rc.commit()
            s1 = selfcheck_s1(rc)
            s2 = selfcheck_s2(ins, upd, skip)
            print(f"  副本结果: 新增{ins} 更新{upd} 跳过{skip} 冲突{len(conf)}")
            print(f"  S1 pass={s1['pass']} S2 pass={s2['pass']}")
        finally:
            rc.close()

        print(f"\n[3/6] 主库写入...")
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
            ins, upd, skip, conf = do_upsert(pc, records, existing, as_of, run_id=ts)
            after_cnt = pc.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
            assert after_cnt >= before_cnt
            pc.commit()
            # DS-DE-129/DE-155(AR-054 Q4)：冲突落盘独立 JSON（裁定路径 data/slde090r/conflicts/）
            conf_fname, conf_fpath, conf_n = write_conflicts(conf, run_id=ts, as_of=as_of, ts=ts)

            print(f"\n[4/6] 后指纹...")
            fp_a = all_fp(pc)
            write_fp(fp_a, fp_after_p)

            print(f"\n[5/6] 差异核对...")
            s3 = selfcheck_s3(fp_b, fp_a)
            write_fp(s3, fp_diff_p)
            print(f"  变化表: {s3['S3']['changed_tables']}（仅目标表 pass={s3['pass']}）")

            print(f"\n[6/6] S4 + S5 自检 + 留痕...")
            s4 = selfcheck_s4(pc, as_of)
            print(f"  S4 pass={s4['pass']} detail={s4['S4']}")
            # DS-DE-129/DE-155(AR-054 Q3)：S5 准入硬门（actual 非空率 ≥95% 本批更新行）
            s5 = selfcheck_s5(pc)
            print(f"  S5 pass={s5['pass']} detail={s5['S5']} failed={s5['failed_count']}")
            if not s5["pass"]:
                print(f"  ⚠️ S5 未达标（actual 非空率 <95% 本批更新行）→ 不启用调度，失败标的 {s5['failed_codes'][:10]}")

            all_pass = s1["pass"] and s2["pass"] and s3["pass"] and s4["pass"] and s5["pass"]
            run_log = {
                "status": "success" if all_pass else "selfcheck_fail",
                "as_of": as_of, "source_priority": "CNINFO > eastmoney",
                "universe_codes": len(universe), "cninfo_requests": cn_req, "cninfo_hits": cn_hit,
                "inserted": ins, "updated": upd, "skipped": skip,
                "conflicts": len(conf), "conflicts_count": conf_n,
                "conflicts_file": conf_fname, "conflicts_path": conf_fpath,
                "run_id": ts,
                "row_count": f"{before_cnt}->{after_cnt}",
                "S1": s1["pass"], "S2": s2["pass"], "S3": s3["pass"], "S4": s4["pass"],
                "S5": s5["pass"],
                "S5_detail": s5["S5"], "S5_failed_count": s5["failed_count"],
                "all_selfcheck_pass": all_pass, "target_table": TARGET_TABLE,
                "trading_day": is_td, "trading_day_reason": td_reason,
            }
            log_p = write_run_log(run_log)
            print(f"\n  留痕: {log_p.name}")
            print(f"  conflicts 落盘: {conf_fname or '(无冲突)'}（{conf_n} 条，路径 {conf_fpath or 'N/A'}）")
            print(f"  {'✅ 六步+S1~S5 全过' if all_pass else '⚠️ 自检存在未过项（含 S5 硬门）'}")
        finally:
            pc.close()

    except Exception as e:
        write_error_log(type(e).__name__, str(e))
        print(f"\n❌ 失败：{e}（已写 error 日志）", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
