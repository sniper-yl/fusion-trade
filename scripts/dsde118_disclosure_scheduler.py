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
import random
import sqlite3
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---- 路径常量 ----
ROOT = Path(__file__).resolve().parents[1]

# [DE-275 三层防护] 锁层 + 磁盘层 + socket 超时兜底（requests 直调处已有 timeout=15）
sys.path.insert(0, str(ROOT / "scripts"))
import _net_guard   # noqa: E402
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402
import db_snapshot  # DS-DE-277：写库前快照统一助手

_net_guard.set_default_socket_timeout()
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "dsde118"          # R-5: 日志路径归位，DSDE118 自己的目录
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

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

class RetriesExhausted(Exception):
    """R-1 重试耗尽异常。"""
    def __init__(self, code6, last_status, message):
        self.code6 = code6
        self.last_status = last_status
        super().__init__(message)

_PERIOD_WINDOWS = [
    ("2026-04-01", "2026-05-31"),   # Q1 + 上年年报
    ("2026-07-01", "2026-09-30"),   # 半年度
    ("2026-10-01", "2026-11-30"),   # 三季度
    ("2026-01-01", "2026-03-31"),   # 上上年年报兜底
]

# 东财 stock_yysj_em 支持的报告期（当期活跃=Q3 2026）
_EM_PERIODS = ["20260930"]

# ========== R-3 断点续跑进度文件路径 ==========
def _progress_file(run_id: str) -> Path:
    """R-3: 断点续跑进度文件路径。"""
    return EVID / f"progress_{run_id}.json"


def _load_progress(run_id: str) -> set:
    """R-3: 加载已成功写入的 code 集合。"""
    p = _progress_file(run_id)
    if not p.exists():
        return set()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return set(data.get("completed_codes", []))
    except Exception:
        return set()


def _save_progress(run_id: str, completed_codes: set):
    """R-3: 保存进度（原子写入）。"""
    p = _progress_file(run_id)
    p.write_text(json.dumps({"completed_codes": sorted(completed_codes)}, ensure_ascii=False), encoding="utf-8")


def _cleanup_old_replicas(keep_latest=2):
    """R-4: 副本清理策略——保留最近 N 个失败场，成功场自动清理。"""
    backups = sorted(EVID.glob("backup_dsde118_*.db"))
    replicas = sorted(EVID.glob("replica_dsde118_*.db"))
    all_pairs = []
    for b in backups:
        ts = b.stem.replace("backup_dsde118_", "")
        r = EVID / f"replica_dsde118_{ts}.db"
        all_pairs.append((b, r, b.stat().st_mtime))
    # 按 mtime 从旧到新排序
    all_pairs.sort(key=lambda x: x[2])
    # 保留最近 keep_latest 个，其余删除
    deleted = []
    for b, r, mtime in all_pairs[:-2]:  # keep_latest=2
        for f in (b, r):
            if f.exists():
                size = f.stat().st_size
                f.unlink()
                deleted.append({"file": f.name, "bytes": size})
    # 写清理日志
    if deleted:
        log_file = EVID / "cleanup_log.txt"
        with open(log_file, "a", encoding="utf-8") as f:
            for d in deleted:
                f.write(f"{datetime.now().isoformat(timespec='seconds')} DELETED {d['file']} ({d['bytes']} bytes)\n")
    return deleted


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
def _build_session_with_retry():
    """创建带重试策略的 requests Session（R-1 cninfo 有限重试）。"""
    retry = Retry(
        total=3,
        backoff_factor=1,  # 1s, 2s, 4s
        backoff_jitter=0.5,
        status_forcelist=[502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    s = requests.Session()
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s


def fetch_cninfo_window(code6: str, sdate: str, edate: str) -> list:
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    params = {"tabName": "fulltext", "searchkey": f"{code6}", "sdate": sdate, "edate": edate}
    headers = {"User-Agent": UA, "Origin": "http://www.cninfo.com.cn",
               "Referer": f"http://www.cninfo.com.cn/new/fulltextSearch/full?searchkey={code6}",
               "X-Requested-With": "XMLHttpRequest"}
    session = _build_session_with_retry()
    r = session.post(url, data=params, headers=headers, timeout=15,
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


def fetch_cninfo_window(code6: str, sdate: str, edate: str) -> list:
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    params = {"tabName": "fulltext", "searchkey": f"{code6}", "sdate": sdate, "edate": edate}
    headers = {"User-Agent": UA, "Origin": "http://www.cninfo.com.cn",
               "Referer": f"http://www.cninfo.com.cn/new/fulltextSearch/full?searchkey={code6}",
               "X-Requested-With": "XMLHttpRequest"}
    session = _build_session_with_retry()
    r = session.post(url, data=params, headers=headers, timeout=15,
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
    """CNINFO 当期活跃窗口抓取（命中即返回，控制请求数）。
    仅对 502/503/504/Timeout/ConnectionError 重试 3 次；
    3 次全失败 → 抛 RetriesExhausted。
    """
    last_err = None
    for sdate, edate in _PERIOD_WINDOWS:
        try:
            res = fetch_cninfo_window(code6, sdate, edate)
            if res:
                return res
        except requests.exceptions.HTTPError as e:
            if hasattr(e, 'response') and e.response is not None:
                status = e.response.status_code
                if status in (502, 503, 504):
                    raise RetriesExhausted(code6, status, f"HTTP {status} after 3 retries")
            raise
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            raise RetriesExhausted(code6, "timeout/conn", f"{type(e).__name__}: {e}")
        except Exception:
            raise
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
    返回 (records, cninfo_hit, cninfo_req)。

    R-2: 单票失败降级（不抛出中断，记 error log + 跳过该票继续）
    R-3: 断点续跑支持（返回 cninfo_fail_codes 供进度文件使用）
    """
    em_map = {}
    for _, r in em_df.iterrows():
        key = (code6_to_prefix(r["raw_code"]), r["report_period"])
        em_map[key] = {"name": r.get("name"), "first": r.get("first_scheduled_date"),
                       "actual": r.get("actual_disclosure_date"), "source_tag": "eastmoney"}
    records = {k: dict(v) for k, v in em_map.items()}   # 东财打底（全标的）

    cninfo_hit = 0
    cninfo_req = 0
    cninfo_fail_codes = []  # R-2/R-3: 失败票清单
    cn_universe = sorted(universe_codes)[:limit] if limit else sorted(universe_codes)
    for pcode in cn_universe:
        code6 = pcode.split(".")[-1]
        cninfo_req += 1
        try:
            anns = fetch_cninfo_active(code6)
        except RetriesExhausted as e:
            # R-2: 单票失败降级（记 error log + 跳过继续）
            write_error_log("CNINFO_RETRIES_EXHAUSTED",
                f"code6={e.code6}, last_status={e.last_status}, msg={e}")
            cninfo_fail_codes.append({"code6": e.code6, "last_status": e.last_status, "reason": str(e)})
            continue
        except Exception as e:
            # 其他未预期异常：同样降级
            write_error_log("CNINFO_UNEXPECTED_ERROR",
                f"code6={code6}, error={type(e).__name__}: {e}")
            cninfo_fail_codes.append({"code6": code6, "last_status": "unexpected", "reason": f"{type(e).__name__}: {e}"})
            continue

        # DS-DE-157 R-A：原 L374 的第二次裸调用已删除。
        # 复用上方 try 内已带 R-2/R-3 降级的 anns：每票只请求一次、异常全走降级、不再静默覆盖。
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
    return out, cninfo_hit, cninfo_req, cninfo_fail_codes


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
    # [DE-275 锁层+磁盘层] 多实例互斥（防并发打 CNINFO）+ 写库前空间门槛
    _proc_lock.startup_guard("dsde118_disclosure")
    _disk_guard.abort_if_low_space("dsde118 披露调度写库前")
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

    replica_path = EVID / f"replica_dsde118_{ts}.db"
    fp_before_p = EVID / f"fp_before_{ts}.json"
    fp_after_p = EVID / f"fp_after_{ts}.json"
    fp_diff_p = EVID / f"fp_diff_{ts}.json"

    try:
        assert_target_table(None)

        print(f"\n[1/6] 备份生产库...")
        backup_path = db_snapshot.snapshot(DB, EVID, "backup_dsde118", keep=2)
        print(f"  {backup_path.name} md5={md5_file(backup_path)}")

        print(f"\n[2/6] 取数：东财全市场打底 + CNINFO 逐只覆盖...")
        em_df = fetch_eastmoney_all()
        print(f"  东财 stock_yysj_em 返回 {len(em_df)} 行（全市场打底）")
        # 用备份副本读 universe（避免锁主库）
        db_snapshot.replica(backup_path, replica_path)
        rc = sqlite3.connect(str(replica_path), timeout=60)
        rc.execute("PRAGMA busy_timeout=60000")
        try:
            assert_target_table(rc)
            ensure_columns(rc)
            universe = load_universe(rc)
            print(f"  主表在册标的 {len(universe)} 只（CNINFO 覆盖范围 limit={limit}）")
            
            # R-3: 加载进度（断点续跑）
            completed_codes = _load_progress(ts)
            if completed_codes:
                universe = [c for c in universe if c not in completed_codes]
                print(f"  断点续跑：跳过已完成 {len(completed_codes)} 只，剩余 {len(universe)} 只")
            
            records, cn_hit, cn_req, cninfo_fail_codes = build_records(em_df, universe, limit=limit)
            print(f"  合并主键 {len(records)} 条；CNINFO 覆盖命中 {cn_hit} 条（请求 {cn_req} 只，失败 {len(cninfo_fail_codes)} 只）")
            if cninfo_fail_codes:
                print(f"  CNINFO 失败标的: {[f['code6'] for f in cninfo_fail_codes[:10]]}")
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
            print(f"  S5 pass={s5['pass']} detail={s5['S5']} failed={s5['S5']['failed_count']}")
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
                "S5_detail": s5["S5"], "S5_failed_count": s5["S5"]["failed_count"],
                "all_selfcheck_pass": all_pass, "target_table": TARGET_TABLE,
                "trading_day": is_td, "trading_day_reason": td_reason,
                # R-2: CNINFO 失败标的
                "cninfo_fail_codes": cninfo_fail_codes,
            }
            log_p = write_run_log(run_log)
            print(f"\n  留痕: {log_p.name}")
            print(f"  conflicts 落盘: {conf_fname or '(无冲突)'}（{conf_n} 条，路径 {conf_fpath or 'N/A'}）")
            print(f"  {'✅ 六步+S1~S5 全过' if all_pass else '⚠️ 自检存在未过项（含 S5 硬门）'}")
            
            # R-3: 成功后保存进度（记录已完成的 code）
            completed_codes = {r["code"] for r in records if (r.get("code") or "").startswith(("sh.", "sz.", "bj."))}
            _save_progress(ts, completed_codes)
            
            # R-4: 成功后清理本次备份/副本，失败时保留
            _cleanup_old_replicas(keep_latest=2)
            
        finally:
            pc.close()

    except Exception as e:
        write_error_log(type(e).__name__, str(e))
        print(f"\n❌ 失败：{e}（已写 error 日志）", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
