#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-213 · trade_calendar 续期重试器（分支 B 交付物）

背景：`refresh_trade_calendar`（scripts/dsde155/dimension_update.py L150）只做
「读本地 JSON → 与库差集 → INSERT OR IGNORE」，**源 JSON 没有 2027 就跑多少次都没有**。
本脚本负责「源侧」：重拉权威源 → A-0/A-1 闸门校验 → 完整覆盖才落新 JSON 并复用既有写库函数。

分支判定（派单 §二）：
  分支 A  完整覆盖 = MAX(trade_date) == 2027-12-31 且 2027 条目数 ∈ [240, 250]
          → 备份旧 JSON → 生成新 JSON → wal_checkpoint → 复用 refresh_trade_calendar(commit=True) 六步写库
  分支 B  源仍无 2027 / 部分覆盖 → **不写库、不造数**，落证据并 exit 0（供定时重试）

用法：
  python scripts/dsde213/refresh_calendar.py --check            # 只检查（默认），不写任何东西
  python scripts/dsde213/refresh_calendar.py --commit           # 命中完整覆盖才写 JSON + 写库
  python scripts/dsde213/refresh_calendar.py --check --ignore-window   # 忽略 2026-12-01 起始闸（人工立即查）

重试窗口：派单要求自 2026-12-01 起每日检查；在此之前除 --ignore-window 外直接退出（省一次外网请求）。
禁止：编造休市日、手改 is_open、改 dsde155 的刷新逻辑与写入语句（本脚本只 import 复用）。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# [DE-275 三层防护] 锁层 + 磁盘层 + socket 超时兜底（akshare 高层函数无显式 timeout）
sys.path.insert(0, str(ROOT / "scripts"))
import _net_guard   # noqa: E402
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402

_net_guard.set_default_socket_timeout()
sys.path.insert(0, str(ROOT))

DB_PATH = ROOT / "data" / "fusiontrader.db"
CAL_JSON = ROOT / "data" / "de030" / "trade_calendar_hist.json"
EVID = ROOT / "data" / "dsde213"
LOG_DIR = EVID / "logs"
TARGET_MAX = "2027-12-31"
TARGET_YEAR = "2027"
TARGET_COUNT_RANGE = (240, 250)
RETRY_START = "2026-12-01"


def log(msg: str, log_path: Path = None) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    if log_path is not None:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def fetch_source() -> dict:
    """重拉 akshare 交易日历；函数名随版本不同（1.20.45 为 calendar_trade_date_hist_sina）。"""
    t0 = datetime.now()
    try:
        import akshare as ak
    except Exception as e:                                    # noqa: BLE001
        return {"ok": False, "error": f"import akshare 失败: {type(e).__name__}: {e}",
                "fetched_at": t0.strftime("%Y-%m-%d %H:%M:%S"), "dates": []}
    fn = None
    for name in ("calendar_trade_date_hist_sina", "tool_trade_date_hist_sina"):
        if hasattr(ak, name):
            fn = getattr(ak, name)
            fn_name = name
            break
    if fn is None:
        return {"ok": False, "error": "akshare 无交易日历函数（calendar_/tool_ 两种名均不存在）",
                "fetched_at": t0.strftime("%Y-%m-%d %H:%M:%S"), "dates": []}
    try:
        df = fn()
        dates = sorted(str(d)[:10] for d in df["trade_date"].tolist())
    except Exception as e:                                    # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}",
                "fetched_at": t0.strftime("%Y-%m-%d %H:%M:%S"), "dates": [],
                "func": fn_name}
    return {"ok": True, "error": None, "func": fn_name, "akshare_version": ak.__version__,
            "fetched_at": t0.strftime("%Y-%m-%d %H:%M:%S"),
            "cost_ms": round((datetime.now() - t0).total_seconds() * 1000, 1),
            "dates": dates}


def analyze(dates: list) -> dict:
    """A-0 覆盖完整性 + A-1 结构校验（全部机械化，不含任何主观判断）。"""
    if not dates:
        return {"complete": False, "reasons": ["源返回空"], "count": 0}
    raw = list(dates)
    ds = sorted(set(raw))
    d_objs = [datetime.strptime(d, "%Y-%m-%d").date() for d in ds]
    weekend = [d for d, o in zip(ds, d_objs) if o.weekday() >= 5]
    year_counts = {}
    for d in ds:
        year_counts[d[:4]] = year_counts.get(d[:4], 0) + 1
    n_target = year_counts.get(TARGET_YEAR, 0)
    gaps = []
    for a, b in zip(d_objs, d_objs[1:]):
        n = (b - a).days
        if n >= 4:                       # ≥3 个自然日的空档 = 疑似长假段，列给人工逐段核对
            gaps.append({"from": a.isoformat(), "to": b.isoformat(),
                         "gap_days": n, "weekdays_missing": n - 1})
    # 结构校验只对「目标年及前一年」生效：1990 年代春节长假可达 17~20 天，属历史事实，
    # 不能拿来否决 2027 的覆盖完整性（否则分支 A 永远无法通过）。
    relevant_gaps = [g for g in gaps
                     if g["from"][:4] in (str(int(TARGET_YEAR) - 1), TARGET_YEAR)
                     or g["to"][:4] == TARGET_YEAR]
    cross = [g for g in relevant_gaps
             if g["from"][:4] == str(int(TARGET_YEAR) - 1) and g["to"][:4] == TARGET_YEAR]

    # ---- 续令① R-1：大空档否决（有头有尾但中间挖洞的日历不得写入）----
    gap_veto = any(g["gap_days"] > 12 for g in relevant_gaps)

    # ---- 续令① R-2：跨年连续性显式断言：2027 首个交易日 - 2026 最后交易日 ≤ 12 天 ----
    prev_year = str(int(TARGET_YEAR) - 1)
    d_prev = [d for d in ds if d[:4] == prev_year]
    d_tgt = [d for d in ds if d[:4] == TARGET_YEAR]
    cross_days = None
    if d_prev and d_tgt:
        cross_days = (datetime.strptime(d_tgt[0], "%Y-%m-%d").date()
                      - datetime.strptime(d_prev[-1], "%Y-%m-%d").date()).days
        cross_veto = cross_days > 12
    else:
        cross_veto = True                 # 无法验证即否决（fail-closed，不猜）

    reasons = []
    if len(raw) != len(set(raw)):
        reasons.append(f"存在重复日期（原始 {len(raw)} 条 / 去重 {len(set(raw))} 条）")
    if raw != sorted(raw):
        reasons.append("原始返回非升序")
    if weekend:
        reasons.append(f"含 {len(weekend)} 个周末日期（如 {weekend[:3]}）")
    if gap_veto:
        worst = max(g["gap_days"] for g in relevant_gaps)
        reasons.append(f"大空档否决：目标年前后存在 {worst} 天空档（>12 天），判定为挖洞日历")
    if cross_days is None:
        reasons.append(f"源{'无' if not d_tgt else '缺'}{TARGET_YEAR if not d_tgt else prev_year}数据，"
                       f"跨年连续性无法验证（fail-closed）")
    elif cross_veto:
        reasons.append(f"跨年不连续：{d_prev[-1]} → {d_tgt[0]} 间隔 {cross_days} 天（>12 天）")
    structural_ok = (len(raw) == len(set(raw))) and (raw == sorted(raw)) and not weekend
    complete = (structural_ok and ds[-1] == TARGET_MAX
                and TARGET_COUNT_RANGE[0] <= n_target <= TARGET_COUNT_RANGE[1]
                and not gap_veto and not cross_veto)
    if not structural_ok:
        reasons.append("A-1 结构校验未过（重复/乱序/周末），不得写入")
    if ds[-1] != TARGET_MAX:
        reasons.append(f"MAX={ds[-1]} ≠ {TARGET_MAX}（未完整覆盖{('，属部分覆盖' if n_target else '，源尚无 2027')}）")
    if not (TARGET_COUNT_RANGE[0] <= n_target <= TARGET_COUNT_RANGE[1]):
        reasons.append(f"{TARGET_YEAR} 条目数 {n_target} 不在 {TARGET_COUNT_RANGE[0]}-{TARGET_COUNT_RANGE[1]}")
    return {
        "count": len(ds), "raw_count": len(raw), "min": ds[0], "max": ds[-1],
        "has_target_year": n_target > 0, "count_target_year": n_target,
        "year_counts": dict(sorted(year_counts.items())),
        "weekend_dates": weekend[:20], "weekend_count": len(weekend),
        "long_gaps": relevant_gaps, "cross_year_gaps": cross,
        "gap_veto": bool(gap_veto),
        "cross_year_gap_days": cross_days, "cross_year_veto": bool(cross_veto),
        "long_gaps_rule": "仅列目标年(2027)及前一年(2026)内 ≥4 天自然日空档；任一 >12 天 → 否决写库",
        "complete": bool(complete), "reasons": reasons,
        "dates": ds,
    }


def write_new_json(dates: list, ts: str) -> dict:
    """A-2：先备份旧 JSON（不覆盖无备份），再原子写入新 JSON（保留既有字段口径）。"""
    EVID.mkdir(parents=True, exist_ok=True)
    backup_dir = EVID / "backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"trade_calendar_hist_{ts}.json"
    shutil.copy2(CAL_JSON, backup)
    payload = {
        "source": "akshare_calendar_trade_date_hist_sina (sina)",
        "generated_at": datetime.now().isoformat(),
        "count": len(dates), "min": dates[0], "max": dates[-1],
        "trade_dates": dates,
        "dsde213_note": f"DS-DE-213 分支A续期至 {TARGET_MAX}；旧件备份 {backup.name}",
    }
    tmp = CAL_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CAL_JSON)
    return {"backup": _rel(backup), "backup_path": str(backup),
            "json": _rel(CAL_JSON),
            "pre_sha256": _sha256(backup), "post_sha256": _sha256(CAL_JSON),
            "count": len(dates), "min": dates[0], "max": dates[-1]}


def _rel(p) -> str:
    """相对仓库根展示路径；沙箱/临时目录下退化为绝对路径。"""
    try:
        return str(Path(p).relative_to(ROOT))
    except ValueError:
        return str(p)


def _sha256(p) -> str:
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rollback_json(backup_path: str) -> dict:
    """续令① R-3：写库失败时用既有备份把 trade_calendar_hist.json 回滚为原内容。

    只允许在「库未发生变更」时调用（库已变更则回滚会造成反向不一致，见 main 分支）。
    """
    backup = Path(backup_path)
    tmp = CAL_JSON.with_suffix(".json.rollback")
    shutil.copy2(backup, tmp)
    tmp.replace(CAL_JSON)
    ok = _sha256(CAL_JSON) == _sha256(backup)
    return {"restored_from": str(backup), "sha256": _sha256(CAL_JSON), "verified": ok}


def db_state() -> dict:
    """只读探测 trade_calendar 行数/上限，用于判断写库是否真的发生。"""
    import sqlite3
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        rows, mx = con.execute("SELECT COUNT(*), MAX(trade_date) FROM trade_calendar").fetchone()
    finally:
        con.close()
    return {"rows": rows, "max": mx}


def wal_checkpoint() -> None:
    import sqlite3
    con = sqlite3.connect(DB_PATH, timeout=60)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.commit()
    finally:
        con.close()


def commit_to_db(ts: str) -> dict:
    """A-3：复用 dsde155.refresh_trade_calendar 的六步写库（不改其代码/语句）。"""
    import yaml
    from scripts.dsde155 import dimension_update
    cfg = yaml.safe_load((ROOT / "config" / "dsde155" / "dsde155_update.yaml").read_text(encoding="utf-8"))
    wal_checkpoint()
    return dimension_update.refresh_trade_calendar(cfg, EVID, ts, commit=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检查（默认行为，显式写法）")
    ap.add_argument("--commit", action="store_true", help="完整覆盖时写 JSON + 写库（默认只检查）")
    ap.add_argument("--ignore-window", action="store_true", help=f"忽略 {RETRY_START} 起始闸")
    args = ap.parse_args()

    EVID.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    # [DE-275 锁层+磁盘层] 日历续期互斥 + 写库前空间门槛
    _proc_lock.startup_guard("calendar_refresh")
    _disk_guard.abort_if_low_space("dsde213 日历续期写库前")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    logp = LOG_DIR / "retry.log"
    today = date.today().isoformat()

    log(f"启动 mode={'commit' if args.commit else 'check'} today={today}", logp)
    if today < RETRY_START and not args.ignore_window:
        log(f"NOT_IN_WINDOW: 重试窗口自 {RETRY_START} 起，本次不请求外网（--ignore-window 可强制）", logp)
        (EVID / f"retry_{ts}.json").write_text(json.dumps(
            {"ts": ts, "status": "not_in_window", "today": today,
             "retry_start": RETRY_START}, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    fetched = fetch_source()
    log(f"拉取 ok={fetched['ok']} func={fetched.get('func')} "
        f"count={len(fetched['dates'])} err={fetched.get('error')}", logp)
    if not fetched["ok"]:
        (EVID / f"retry_{ts}.json").write_text(json.dumps(
            {"ts": ts, "status": "source_error", "fetch": {k: v for k, v in fetched.items() if k != "dates"}},
            ensure_ascii=False, indent=2), encoding="utf-8")
        return 1

    rep = analyze(fetched["dates"])
    dates = rep.pop("dates")
    record = {"ts": ts, "today": today, "fetch": {k: v for k, v in fetched.items() if k != "dates"},
              "analysis": rep, "branch": "A" if rep["complete"] else "B"}
    log(f"分析 max={rep['max']} 2027={rep['count_target_year']} "
        f"complete={rep['complete']} → 分支{record['branch']}", logp)

    if rep["complete"] and args.commit:
        j = write_new_json(dates, ts)
        log(f"新 JSON 已落盘（旧件备份 {j['backup']}）", logp)
        before = db_state()
        try:
            res = commit_to_db(ts)
        except Exception as e:                                   # noqa: BLE001 — 必须回滚，不留半完成
            after = db_state()
            record["error"] = f"{type(e).__name__}: {e}"
            if after != before:
                # 库已变更 → 回滚 JSON 会造成反向不一致，保留新 JSON 并标记人工处理
                record["status"] = "db_partial_manual"
                log(f"写库调用抛错但库已变更（{before}→{after}）：不回滚 JSON，"
                    f"保留新件并标记人工核对 err={record['error']}", logp)
            else:
                rb = rollback_json(j["backup_path"])
                record["rollback"] = rb
                record["status"] = "db_failed_rolled_back"
                log(f"写库失败（库未变更）：已用备份回滚 JSON，verified={rb['verified']} "
                    f"sha256={rb['sha256']} err={record['error']}", logp)
            record["db_before"] = before
            (EVID / f"retry_{ts}.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
            return 1
        record["json"] = j
        record["db_result"] = res
        record["status"] = res.get("status", "ok")
        log(f"写库结果 status={record['status']} new_dates={len(res.get('new_dates', []))}", logp)
    elif rep["complete"]:
        record["status"] = "complete_but_check_only"
        log("完整覆盖但未加 --commit：只报告，不写 JSON/库", logp)
    else:
        record["status"] = "source_not_ready"
        log(f"分支B：源未完整覆盖（{'; '.join(rep['reasons'][:3])}）——不写库、不造数", logp)

    (EVID / f"retry_{ts}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"证据 data/dsde213/retry_{ts}.json", logp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
