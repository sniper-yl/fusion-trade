"""DS-DE-027 runner · 早期市值补算 + 历史成分股池（universe_snapshot）从 2010 重建。

承接角色：数据工程（独立执行，PM-099 §六）。派单：
虚拟团队/流转/派单-DS-DE-027-早期市值补算与历史成分股池重建-数据工程.md

边界（派单 §三）：
  - 不引入新数据源；不改 src/ 内任何现成逻辑（筛选规则 / 派生公式一字不改）。
  - 唯一代码动作＝本 runner：① 只补缺口区间的市值派生；② 在进程内替换
    stage_snapshot 的 ST 数据入口（all_st_history -> stock_st_period 区间表构造的
    as-of 三态表）；③ 屏蔽 stage_snapshot 固有的 registry 副作用，守「不写其他表」。
  - 写库前 R7 两份备份；不判 gate / 不恢复策略线 / 不写 src/indicators/。
  - 幂等：步骤 1 与步骤 2 均走 ON CONFLICT DO UPDATE，重跑不产生重复行。

用法：
  python scripts/de027_rebuild_universe.py            # 完整执行（备份→步骤1→步骤2→统计→指纹）
  python scripts/de027_rebuild_universe.py --only-report  # 只重出统计/指纹（不写库）
"""
from __future__ import annotations

import argparse
import bisect
import datetime
import hashlib
import json
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "de027"
BAK = ROOT / "data" / "backup_de027" / "pre_de027_tables.db"
ROLLBACK_SQL = ROOT / "data" / "backup_de027" / "rollback.sql"
PROGRESS = OUT / "progress_de027.json"

# 实测边界（2026-11-11 mode=ro）：daily_market_cap 起点 2010-08-06；
# 派单按实测取界为 2010-01-04~2010-08-05（比「1-7 月」多补 5 天，不留半截空洞）。
GAP_START = "2010-01-04"
GAP_END = "2010-08-05"
MCAP_EXISTING_START = "2010-08-06"
# 最后完整月末＝2026-10-30；用「最近交易日 2026-11-06」会多出一个未走完的
# 2026-11 期（非月末），为守月度调仓口径、避免期口径漂移，截断到最后完整月末。
SNAP_START = "2010-01-01"
SNAP_END = "2026-10-31"
# stock_st_period 实测最早 start_date；此前无区间记录，按派单注意 2 标 st_unknown，不硬判 0。
ST_COVERAGE_START = "2010-02-08"
SOURCE_TAG = "akshare+tdx"  # 与既有 stage_market_cap 全量派生一致，不新造 tag


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def log(msg: str) -> None:
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def ro_conn() -> sqlite3.Connection:
    cn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True, timeout=60)
    cn.execute("PRAGMA query_only=1")
    return cn


def save_progress(stage: str, payload: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PROGRESS.write_text(
        json.dumps({"stage": stage, "ts": now(), **payload}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------- R7 备份
def step0_backup() -> dict:
    BAK.parent.mkdir(parents=True, exist_ok=True)
    ro = ro_conn()
    expected = {
        "daily_market_cap": ro.execute("SELECT COUNT(*) FROM daily_market_cap").fetchone()[0],
        "universe_snapshot": ro.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0],
    }
    ro.close()

    if BAK.exists():
        b = sqlite3.connect(f"file:{BAK.as_posix()}?mode=ro", uri=True)
        got = {
            "daily_market_cap": b.execute("SELECT COUNT(*) FROM daily_market_cap").fetchone()[0],
            "universe_snapshot": b.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0],
        }
        b.close()
        if got != expected:
            # 备份存在但行数与当前库不符 → 说明库已被写过，保留原备份不覆盖，另存新备份
            alt = BAK.with_name(f"pre_de027_tables_{datetime.datetime.now():%H%M%S}.db")
            BAK.rename(alt)
            log(f"旧备份行数 {got} 与当前库 {expected} 不符，另存为 {alt.name}，重建备份")
        else:
            log(f"备份已存在且行数一致，跳过备份: {BAK}")
            return {"backup_file": str(BAK), "rows": expected, "reused": True}

    t = time.time()
    cn = sqlite3.connect(str(DB), timeout=120)
    cn.execute("ATTACH DATABASE ? AS bak", (BAK.as_posix(),))
    cn.execute("CREATE TABLE bak.daily_market_cap AS SELECT * FROM main.daily_market_cap")
    cn.execute("CREATE TABLE bak.universe_snapshot AS SELECT * FROM main.universe_snapshot")
    cn.execute("CREATE UNIQUE INDEX bak.ux_mcap ON daily_market_cap(code, trade_date)")
    cn.execute("CREATE UNIQUE INDEX bak.ux_univ ON universe_snapshot(rebalance_date, code)")
    # 提交后直接关连接（SQLite 关闭时自动 DETACH）；显式 DETACH 在事务/游标未净空时
    # 会报 "database bak is locked"，是纯语法层失败点，改由 close 统一收口。
    cn.commit()
    cn.close()

    b = sqlite3.connect(f"file:{BAK.as_posix()}?mode=ro", uri=True)
    got = {
        "daily_market_cap": b.execute("SELECT COUNT(*) FROM daily_market_cap").fetchone()[0],
        "universe_snapshot": b.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0],
    }
    b.close()
    assert got == expected, f"备份行数不一致: {got} != {expected}"

    rollback = (
        "-- DS-DE-027 精确回滚（先停所有写库任务）\n"
        f"ATTACH DATABASE '{BAK.as_posix()}' AS bak;\n"
        "BEGIN;\n"
        "-- 1) daily_market_cap：原库 2010-08-06 之前为 0 行，删除本单补算段即精确回滚\n"
        f"DELETE FROM main.daily_market_cap WHERE trade_date < '{MCAP_EXISTING_START}';\n"
        "-- 2) universe_snapshot：整表还原为备份时的 24 期\n"
        "DELETE FROM main.universe_snapshot;\n"
        "INSERT INTO main.universe_snapshot SELECT * FROM bak.universe_snapshot;\n"
        "COMMIT;\n"
        "DETACH DATABASE bak;\n"
    )
    ROLLBACK_SQL.write_text(rollback, encoding="utf-8")
    log(f"R7 备份完成 {round(time.time()-t,1)}s rows={got} → {BAK}")
    return {"backup_file": str(BAK), "rows": expected, "reused": False,
            "rollback_sql_file": str(ROLLBACK_SQL), "elapsed_s": round(time.time() - t, 1)}


# ------------------------------------------------- 步骤 1 · 早期市值补算
def step1_market_cap() -> dict:
    t = time.time()
    ro = ro_conn()
    rows = ro.execute(
        "SELECT code, trade_date, close FROM stock_daily "
        "WHERE close IS NOT NULL AND trade_date>=? AND trade_date<=? "
        "ORDER BY code, trade_date", (GAP_START, GAP_END),
    ).fetchall()
    caps = ro.execute(
        "SELECT code, change_date, circulating_shares FROM share_capital "
        "ORDER BY code, change_date"
    ).fetchall()
    before = ro.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM daily_market_cap").fetchone()
    ro.close()

    cap_by_code = defaultdict(list)
    for code, cd, cs in caps:
        cap_by_code[code].append((cd, cs))
    cap_keys = {c: [cd for cd, _ in v] for c, v in cap_by_code.items()}

    from src.data import universe_store as us

    written = 0
    skipped_no_share = 0
    missing_codes = set()
    buf = []
    for code, td, close in rows:
        arr = cap_by_code.get(code)
        i = bisect.bisect_right(cap_keys[code], td) - 1 if arr else -1
        cs = arr[i][1] if (arr and i >= 0) else None
        if cs is None:
            # R1：无 as-of 股本（无股本历史 / 变动点全晚于 td / 股本值为空）→ 留 NULL，不写行
            skipped_no_share += 1
            missing_codes.add(code)
            continue
        buf.append((code, td, cs * close, SOURCE_TAG))
        written += 1
        if len(buf) >= 50000:
            us.upsert_market_cap(buf, str(DB))
            log(f"步骤1 已写 {written} 行")
            buf = []
    if buf:
        us.upsert_market_cap(buf, str(DB))

    ro = ro_conn()
    after = ro.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM daily_market_cap").fetchone()
    gap_rows = ro.execute(
        "SELECT COUNT(*), COUNT(DISTINCT code), MIN(trade_date), MAX(trade_date) "
        "FROM daily_market_cap WHERE trade_date < ?", (MCAP_EXISTING_START,),
    ).fetchone()
    ro.close()

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "missing_share_codes.json").write_text(
        json.dumps({"codes": sorted(missing_codes), "count": len(missing_codes)},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    res = {
        "candidate_rows_from_stock_daily": len(rows),
        "candidate_codes": len({r[0] for r in rows}),
        "derived_written": written,
        "skipped_no_asof_share": skipped_no_share,
        "missing_share_code_count": len(missing_codes),
        "missing_code_list_file": str(OUT / "missing_share_codes.json"),
        "mcap_rows_before": before[0], "mcap_rows_after": after[0],
        "mcap_range_before": [before[1], before[2]], "mcap_range_after": [after[1], after[2]],
        "gap_rows_in_db_after": gap_rows[0], "gap_codes_in_db_after": gap_rows[1],
        "gap_range_in_db_after": [gap_rows[2], gap_rows[3]],
        "source_tag": SOURCE_TAG,
        "elapsed_s": round(time.time() - t, 1),
    }
    assert after[0] - before[0] == written, "写入行数与表增量不一致（可能存在重复键）"
    log(f"步骤1 完成: {res}")
    return res


# ------------------------------- 步骤 2 · ST 判源切换 + 成分股池重建
def build_st_asof_map(reb_dates: list[str], meta_codes: list[str]) -> dict:
    """构造 {code: {reb: 1/0/None}}，供既有 _st_asof 的 bisect 原样消费。

    判据（本 runner 内落地，不改 src/）：
      reb < ST_COVERAGE_START(2010-02-08)  -> None（st_unknown，派单注意 2，不硬判 0）
      reb >= 起点：命中 stock_st_period 区间 -> 1；未命中 -> 0。
    每个 reb 键都写入（含 None），避免 bisect 取到更早一期状态造成串期前视。
    """
    ro = ro_conn()
    periods = defaultdict(list)
    for code, s, e in ro.execute("SELECT code, start_date, end_date FROM stock_st_period"):
        periods[code].append((s, e))
    meta_info = {
        r[0]: r[1] for r in ro.execute("SELECT code, out_date FROM stock_meta")
    }
    ro.close()

    out = {}
    for code in meta_codes:
        ps = periods.get(code, ())
        d = {}
        for reb in reb_dates:
            if reb < ST_COVERAGE_START:
                d[reb] = None
            else:
                d[reb] = 1 if any(s <= reb and (e is None or e >= reb) for s, e in ps) else 0
        out[code] = d
    return out, {"period_rows": sum(len(v) for v in periods.values()),
                 "period_codes": len(periods),
                 "meta_codes": len(meta_codes),
                 "meta_out_date_nonnull": sum(1 for v in meta_info.values() if v)}


def step2_rebuild() -> dict:
    import src.data.universe_etl as etl
    import src.data.universe_store as us_mod

    reb_dates = us_mod.month_end_trading_days(SNAP_START, SNAP_END, str(DB))
    meta_codes = [m["code"] for m in us_mod.all_stock_meta(str(DB))]
    log(f"期数 {len(reb_dates)} 首={reb_dates[0]} 末={reb_dates[-1]} meta={len(meta_codes)}")

    st_map, st_meta = build_st_asof_map(reb_dates, meta_codes)
    # 唯一代码动作：在 runner 进程内替换数据入口。stage_snapshot 内部 _st_asof 的
    # bisect 逻辑、筛选规则、市值公式、LIQ 口径、rule_version 全部原样不动。
    us_mod.all_st_history = lambda db_path=None, _m=st_map: _m
    # stage_snapshot 固有副作用会 upsert data_source_registry；派单交付要求「未写其他表」，
    # 故在 runner 内屏蔽，登记内容改落本报告（不改筛选逻辑）。
    etl.storage.register_source = lambda *a, **k: None

    t = time.time()
    period_summary, st_unknown_total = etl.stage_snapshot(
        db_path=str(DB), start=SNAP_START, end=SNAP_END,
    )
    elapsed = round(time.time() - t, 1)
    coverage = [dict(c) for c in etl.LAST_ST_COVERAGE]
    fail_periods = [c for c in coverage if c["level"] == "FAIL"]
    warn_periods = [c for c in coverage if c["level"] == "WARN"]
    log(f"步骤2 完成 {elapsed}s periods={len(period_summary)} "
        f"st_unknown_total={st_unknown_total} FAIL={len(fail_periods)}")
    return {
        "start": SNAP_START, "end": SNAP_END,
        "periods": len(reb_dates), "first_period": reb_dates[0], "last_period": reb_dates[-1],
        "meta_codes": len(meta_codes), "elapsed_s": elapsed,
        "st_source": "stock_st_period (canonical 区间表, 2010-02-08 起)",
        "st_source_meta": st_meta,
        "st_coverage_start": ST_COVERAGE_START,
        "st_unknown_total": st_unknown_total,
        "n6_fail_periods": [c["rebalance_date"] for c in fail_periods],
        "n6_warn_periods": [c["rebalance_date"] for c in warn_periods],
        "n6_fail_detail": fail_periods,
        "rule_version": etl.RULE_VERSION,
        "period_summary": period_summary,
        "st_coverage": coverage,
    }


# ------------------------------------------- 步骤 3 · 统计 + 新指纹锚点
def stream_md5(cn: sqlite3.Connection, table: str, order_by: str) -> dict:
    """与 scripts/db_fingerprint.py 同口径（逐行 repr(row)+\"\\n\" 喂 md5），
    但流式不 fetchall，避免 1300 万行一次性吃满内存；按主键排序保证可复现。"""
    h = hashlib.md5()
    n = 0
    for row in cn.execute(f'SELECT * FROM "{table}" ORDER BY {order_by}'):
        h.update(repr(row).encode("utf-8", errors="replace"))
        h.update(b"\n")
        n += 1
    return {"rows": n, "md5": h.hexdigest()}


def step3_report(backup: dict, s1: dict | None, s2: dict | None) -> dict:
    ro = ro_conn()
    per_period = ro.execute(
        "SELECT rebalance_date, COUNT(*), SUM(included), "
        "SUM(CASE WHEN circulating_mv_at_screen IS NULL THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN exclude_reason='st_unknown' THEN 1 ELSE 0 END), "
        "MIN(n_cross_section), MAX(n_cross_section) "
        "FROM universe_snapshot GROUP BY rebalance_date ORDER BY rebalance_date"
    ).fetchall()
    reasons = ro.execute(
        "SELECT COALESCE(exclude_reason,'included'), COUNT(*) FROM universe_snapshot GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    total = ro.execute("SELECT COUNT(*), COUNT(DISTINCT rebalance_date), MIN(rebalance_date), MAX(rebalance_date) "
                       "FROM universe_snapshot").fetchone()
    dup = ro.execute(
        "SELECT COUNT(*) FROM (SELECT rebalance_date, code FROM universe_snapshot "
        "GROUP BY rebalance_date, code HAVING COUNT(*)>1)"
    ).fetchone()[0]
    ncs_mismatch = ro.execute(
        "SELECT COUNT(*) FROM (SELECT rebalance_date FROM universe_snapshot "
        "GROUP BY rebalance_date HAVING MIN(n_cross_section)<>MAX(n_cross_section) "
        "OR MAX(n_cross_section)<>SUM(included))"
    ).fetchone()[0]
    ro.close()

    per = [{
        "rebalance_date": r[0], "rows": r[1], "included": r[2],
        "mv_null": r[3], "mv_null_ratio": round(r[3] / r[1], 6) if r[1] else None,
        "st_unknown": r[4], "n_cross_section": r[6],
    } for r in per_period]

    # 指纹：两表行数 + 内容 md5（db_fingerprint.py 口径）
    cn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    t = time.time()
    fp_mcap = stream_md5(cn, "daily_market_cap", "code, trade_date")
    log(f"指纹 daily_market_cap {fp_mcap['rows']} 行 {round(time.time()-t,1)}s")
    t = time.time()
    fp_univ = stream_md5(cn, "universe_snapshot", "rebalance_date, code")
    log(f"指纹 universe_snapshot {fp_univ['rows']} 行 {round(time.time()-t,1)}s")
    cn.close()

    st = DB.stat()
    fp = {
        "task": "DS-DE-027",
        "ts": now(),
        "db": str(DB),
        "db_bytes": st.st_size,
        "db_mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%dT%H:%M:%S"),
        "tables": {
            "daily_market_cap": {**fp_mcap,
                                 "min": s1["mcap_range_after"][0] if s1 else None,
                                 "max": s1["mcap_range_after"][1] if s1 else None},
            "universe_snapshot": {**fp_univ, "periods": total[1],
                                  "min": total[2], "max": total[3]},
        },
        "backup": backup,
        "note": (
            "本单写生产库 data/fusiontrader.db，故生产库原锚点 data/fingerprint_after_de020.json 自动失效；"
            "data/de026/fingerprint_after_de026.json 是分钟线库 store_str_minute_history.db（另一库）锚点，"
            "不受本单影响。md5 口径与 scripts/db_fingerprint.py 一致（逐行 repr+\\n），"
            "因该脚本整库 fetchall 在 1300 万行级不可行，改为流式、按主键排序、仅覆盖本单两张表。"
            "此后任何写库操作均使本指纹失效，须重取。"
        ),
    }
    fp["summary_md5"] = hashlib.md5(
        json.dumps(fp["tables"], ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()

    report = {
        "task": "DS-DE-027",
        "ts": now(),
        "db": str(DB),
        "backup": backup,
        "step1_market_cap": s1,
        "step2_universe_rebuild": s2,
        "postcheck": {
            "universe_rows": total[0], "universe_periods": total[1],
            "universe_range": [total[2], total[3]],
            "duplicate_pk_groups": dup,
            "n_cross_section_mismatch_periods": ncs_mismatch,
            "exclude_reason_distribution": [{"reason": r[0], "rows": r[1]} for r in reasons],
            "per_period": per,
        },
        "fingerprint_file": str(OUT / "fingerprint_after_de027.json"),
    }
    (OUT / "fingerprint_after_de027.json").write_text(
        json.dumps(fp, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "de027_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"统计/指纹落盘: rows={total[0]} periods={total[1]} dup={dup} "
        f"ncs_mismatch={ncs_mismatch} summary_md5={fp['summary_md5']}")
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-report", action="store_true", help="只重出统计与指纹，不写库")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"DS-DE-027 runner 启动 db={DB}")
    t0 = time.time()

    if args.only_report:
        step3_report({"reused": True, "note": "--only-report 未重做备份"}, None, None)
        return 0

    backup = step0_backup()
    save_progress("backup_done", {"backup": backup})
    s1 = step1_market_cap()
    save_progress("step1_done", {"step1": s1})
    s2 = step2_rebuild()
    save_progress("step2_done", {"step2_summary": {
        k: s2[k] for k in ("periods", "st_unknown_total", "n6_fail_periods", "elapsed_s")
    }})
    step3_report(backup, s1, s2)
    save_progress("all_done", {"elapsed_total_s": round(time.time() - t0, 1)})
    log(f"全部完成，总耗时 {round(time.time()-t0,1)}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
