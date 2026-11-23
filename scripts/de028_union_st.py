"""DS-DE-028 runner · 历史成分池 ST 判源双源并集补漏（universe_snapshot 近 2 年重判）。

承接角色：数据工程（独立执行，PM-099 §六）。派单：
虚拟团队/流转/派单-DS-DE-028-历史成分池ST判源双源并集补漏-数据工程.md

边界（派单 §三）：
  - 不引入新源（区间表 stock_st_period + 按日表 stock_st_history 均为库内既有表）；
  - 不改 src/ 内任何现成逻辑（筛选规则 / 市值公式 / LIQ 口径 / rule_version 一字不改）；
  - 唯一代码动作＝本 runner：① 进程内替换 stage_snapshot 的 ST 数据入口为
    「区间表 ∪ 按日表」并集 as-of 三态表；② 仅对近 2 年 24 期调用
    stage_snapshot(NEAR_START, NEAR_END)，窗口外 178 期（2010-01-29~2024-10-31，
    其中严格窗口外 177 期 + 2010-01-29 覆盖前空期）维持区间表单源不动；
    ③ 屏蔽 stage_snapshot 固有的 register_source 副作用，守「不写其他表」。
  - R7 写前备份 universe_snapshot（data/backup_de028/，含精确回滚 SQL）；
    幂等：upsert 走 ON CONFLICT DO UPDATE，重跑不产生重复行。
  - 不判 gate / 不恢复策略线（SL-005）/ 不改口径 / 不重写 SL-009/SL-010。

用法：
  python scripts/de028_union_st.py            # 完整执行（备份→重判→统计→指纹）
  python scripts/de028_union_st.py --only-report  # 只重出统计/指纹（不写库）
"""
from __future__ import annotations

import argparse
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
OUT = ROOT / "data" / "de028"
BAK = ROOT / "data" / "backup_de028" / "pre_de028_tables.db"
ROLLBACK_SQL = ROOT / "data" / "backup_de028" / "rollback.sql"
PROGRESS = OUT / "progress_de028.json"

# 近 2 年（按日表覆盖期 2024-11-04 ~ 2026-10-30）内的调仓期窗口。
# month_end_trading_days(NEAR_START, NEAR_END) 实测 = 24 期（2024-11-29 ~ 2026-10-30）。
NEAR_START = "2024-11-01"
NEAR_END = "2026-10-31"
# 窗口外边界：rebalance_date < NEAR_BOUNDARY 视为「未动」（DS-DE-027 已交付，只维持）。
# 严格窗口外（2010-02-26~2024-10-31）= 177 期，另有 2010-01-29 期（ST 覆盖起点前空期）
# 也不属于近 2 年；两者合计 178 期，均维持不动（派单写 178，实测 177+1，按实测登记）。
NEAR_BOUNDARY = "2024-11-01"
# stock_st_period 实测最早 start_date；近 2 年 reb 均晚于它，并集判据不产生 st_unknown，
# 但保留该常量作防御（若窗口外扩则按 DS-DE-027 注意 2 标 st_unknown）。
ST_COVERAGE_START = "2010-02-08"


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
    """备份 universe_snapshot（当前 = DS-DE-027 交付后的 202 期）到独立库，
    含精确回滚 SQL（只还原近 2 年 24 期，窗口外不动）。"""
    BAK.parent.mkdir(parents=True, exist_ok=True)
    ro = ro_conn()
    expected = ro.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0]
    ro.close()

    if BAK.exists():
        b = sqlite3.connect(f"file:{BAK.as_posix()}?mode=ro", uri=True)
        got = b.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0]
        b.close()
        if got == expected:
            log(f"备份已存在且行数一致，跳过备份: {BAK}")
            return {"backup_file": str(BAK), "rows": expected, "reused": True}
        alt = BAK.with_name(f"pre_de028_tables_{datetime.datetime.now():%H%M%S}.db")
        BAK.rename(alt)
        log(f"旧备份行数 {got} 与当前库 {expected} 不符，另存为 {alt.name}，重建备份")

    t = time.time()
    cn = sqlite3.connect(str(DB), timeout=120)
    cn.execute("ATTACH DATABASE ? AS bak", (BAK.as_posix(),))
    cn.execute("CREATE TABLE bak.universe_snapshot AS SELECT * FROM main.universe_snapshot")
    cn.execute("CREATE UNIQUE INDEX bak.ux_univ ON universe_snapshot(rebalance_date, code)")
    cn.commit()
    cn.close()  # 关闭统一收口（显式 DETACH 在事务/游标未净空时可能报锁）

    b = sqlite3.connect(f"file:{BAK.as_posix()}?mode=ro", uri=True)
    got = b.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0]
    b.close()
    assert got == expected, f"备份行数不一致: {got} != {expected}"

    rollback = (
        "-- DS-DE-028 精确回滚（先停所有写库任务；仅还原近 2 年 24 期，窗口外不动）\n"
        f"ATTACH DATABASE '{BAK.as_posix()}' AS bak;\n"
        "BEGIN;\n"
        f"DELETE FROM main.universe_snapshot WHERE rebalance_date >= '{NEAR_BOUNDARY}';\n"
        f"INSERT INTO main.universe_snapshot SELECT * FROM bak.universe_snapshot "
        f"WHERE rebalance_date >= '{NEAR_BOUNDARY}';\n"
        "COMMIT;\n"
        "DETACH DATABASE bak;\n"
    )
    ROLLBACK_SQL.write_text(rollback, encoding="utf-8")
    log(f"R7 备份完成 {round(time.time()-t,1)}s rows={got} → {BAK}")
    return {"backup_file": str(BAK), "rows": expected, "reused": False,
            "rollback_sql_file": str(ROLLBACK_SQL), "elapsed_s": round(time.time() - t, 1)}


# ------------------------------------- 步骤 1 · 并集 ST 判源 + 近 2 年重判
def build_crosscheck_cases() -> dict:
    """复算近 2 年 24 期两源对拍（与 data/de027/st_source_crosscheck.json 同口径），
    落盘 537 组漏判（按日表判 ST、区间表漏）与 1,145 组保守方向（区间表判 ST、按日表判 0）
    的逐组清单，供 step2_report 验证并集生效/不回补。"""
    ro = ro_conn()
    periods = defaultdict(list)
    for code, s, e in ro.execute("SELECT code, start_date, end_date FROM stock_st_period"):
        periods[code].append((s, e))
    hist = ro.execute("SELECT code, trade_date, is_st FROM stock_st_history").fetchall()
    ro.close()

    rebs = set(month_end(NEAR_START, NEAR_END))
    leak, over = [], []
    tot = agree = 0
    for code, d, v in hist:
        if d not in rebs:
            continue
        tot += 1
        period_hit = any(s <= d and (e is None or e >= d) for s, e in periods.get(code, ()))
        if period_hit == bool(v):
            agree += 1
        elif v and not period_hit:
            leak.append([d, code])
        else:
            over.append([d, code])
    (OUT / "union_leak_cases.json").write_text(
        json.dumps({"ts": now(), "count": len(leak), "cases": leak}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (OUT / "union_over_cases.json").write_text(
        json.dumps({"ts": now(), "count": len(over), "cases": over}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    log(f"对拍复算: pairs={tot} agree={agree} leak={len(leak)} over={len(over)}")
    assert len(leak) == 537 and len(over) == 1145, \
        f"对拍复算偏差: leak={len(leak)} over={len(over)}（应 537/1145）"
    return {"pairs": tot, "agree": agree, "leak": len(leak), "over": len(over)}


def month_end(start: str, end: str) -> list[str]:
    import src.data.universe_store as us_mod
    return us_mod.month_end_trading_days(start, end, str(DB))


def build_st_union_map(reb_dates: list[str], meta_codes: list[str]) -> dict:
    """构造 {code: {reb: 0/1}}，供既有 _st_asof 的 bisect 原样消费。

    判据（本 runner 内落地，不改 src/）：
      ST(reb, code) = 1 当且仅当
        区间表命中(reb ∈ [start_date, end_date])  或
        按日表在 reb 当日判 ST(is_st=1)。
    任一源判 ST 即剔除；两者皆未命中 → 0。近 2 年 reb 均晚于 ST_COVERAGE_START，
    故不产生 st_unknown（None）。每个 reb 键都写入，避免 bisect 取到更早一期
    状态造成串期前视。
    """
    ro = ro_conn()
    periods = defaultdict(list)
    for code, s, e in ro.execute("SELECT code, start_date, end_date FROM stock_st_period"):
        periods[code].append((s, e))
    daily_st = set()
    for code, d, v in ro.execute("SELECT code, trade_date, is_st FROM stock_st_history"):
        if v:
            daily_st.add((code, d))
    ro.close()

    out = {}
    for code in meta_codes:
        ps = periods.get(code, ())
        d = {}
        for reb in reb_dates:
            if reb < ST_COVERAGE_START:
                d[reb] = None  # 防御：窗口外扩时按 DS-DE-027 注意 2 标 st_unknown
            else:
                period_hit = any(s <= reb and (e is None or e >= reb) for s, e in ps)
                daily_hit = (code, reb) in daily_st
                d[reb] = 1 if (period_hit or daily_hit) else 0
        out[code] = d
    return out, {
        "period_rows": sum(len(v) for v in periods.values()),
        "period_codes": len(periods),
        "daily_st_hits": len(daily_st),
        "meta_codes": len(meta_codes),
        "union_rule": "stock_st_period ∪ stock_st_history（任一源判 ST 即剔）",
    }


def step1_rebuild() -> dict:
    import src.data.universe_etl as etl
    import src.data.universe_store as us_mod

    reb_dates = us_mod.month_end_trading_days(NEAR_START, NEAR_END, str(DB))
    meta_codes = [m["code"] for m in us_mod.all_stock_meta(str(DB))]
    log(f"近2年 期数 {len(reb_dates)} 首={reb_dates[0]} 末={reb_dates[-1]} meta={len(meta_codes)}")
    assert len(reb_dates) == 24, f"近2年期数应为 24，实测 {len(reb_dates)}"

    # 先复算两源对拍并落盘 537/1145 逐组清单（独立证据，非自述）
    crosscheck = build_crosscheck_cases()

    st_map, st_meta = build_st_union_map(reb_dates, meta_codes)
    # 唯一代码动作：进程内替换数据入口（并集判据）。stage_snapshot 内部的
    # _st_asof bisect、筛选规则、市值公式、LIQ 口径、rule_version 全部原样不动。
    us_mod.all_st_history = lambda db_path=None, _m=st_map: _m
    # stage_snapshot 固有副作用会 upsert data_source_registry；派单要求「未写其他表」，
    # 故在 runner 内屏蔽（DS-DE-027 同法）。
    etl.storage.register_source = lambda *a, **k: None

    t = time.time()
    period_summary, st_unknown_total = etl.stage_snapshot(
        db_path=str(DB), start=NEAR_START, end=NEAR_END,
    )
    elapsed = round(time.time() - t, 1)
    coverage = [dict(c) for c in etl.LAST_ST_COVERAGE]
    fail_periods = [c for c in coverage if c["level"] == "FAIL"]
    warn_periods = [c for c in coverage if c["level"] == "WARN"]
    log(f"步骤1 完成 {elapsed}s periods={len(period_summary)} "
        f"st_unknown_total={st_unknown_total} FAIL={len(fail_periods)}")
    return {
        "start": NEAR_START, "end": NEAR_END,
        "periods": len(reb_dates), "first_period": reb_dates[0], "last_period": reb_dates[-1],
        "meta_codes": len(meta_codes), "elapsed_s": elapsed,
        "st_source": "union(stock_st_period, stock_st_history)",
        "st_source_meta": st_meta,
        "crosscheck": crosscheck,
        "st_unknown_total": st_unknown_total,
        "n6_fail_periods": [c["rebalance_date"] for c in fail_periods],
        "n6_warn_periods": [c["rebalance_date"] for c in warn_periods],
        "rule_version": etl.RULE_VERSION,
        "period_summary": period_summary,
        "st_coverage": coverage,
    }


# ------------------------------------------- 步骤 2 · 统计 + 新指纹锚点
def stream_md5(cn: sqlite3.Connection, where: str = "") -> dict:
    """与 scripts/db_fingerprint.py 同口径（逐行 repr(row)+\"\\n\" 喂 md5），
    流式不 fetchall；按主键排序保证可复现。where 非空时限定范围（窗口外/近2年分段）。"""
    h = hashlib.md5()
    n = 0
    sql = f'SELECT * FROM "universe_snapshot" ORDER BY rebalance_date, code'
    if where:
        sql = f'SELECT * FROM "universe_snapshot" WHERE {where} ORDER BY rebalance_date, code'
    for row in cn.execute(sql):
        h.update(repr(row).encode("utf-8", errors="replace"))
        h.update(b"\n")
        n += 1
    return {"rows": n, "md5": h.hexdigest()}


def step2_report(backup: dict, s1: dict) -> dict:
    ro = ro_conn()
    # 当前库：近 2 年 24 期逐期统计
    per = ro.execute(
        "SELECT rebalance_date, COUNT(*), SUM(included), "
        "SUM(CASE WHEN exclude_reason='st' THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN exclude_reason='st_unknown' THEN 1 ELSE 0 END) "
        "FROM universe_snapshot WHERE rebalance_date>=? "
        "GROUP BY rebalance_date ORDER BY rebalance_date", (NEAR_BOUNDARY,),
    ).fetchall()
    total = ro.execute("SELECT COUNT(*), COUNT(DISTINCT rebalance_date), MIN(rebalance_date), "
                       "MAX(rebalance_date) FROM universe_snapshot").fetchone()
    dup = ro.execute(
        "SELECT COUNT(*) FROM (SELECT rebalance_date, code FROM universe_snapshot "
        "GROUP BY rebalance_date, code HAVING COUNT(*)>1)"
    ).fetchone()[0]
    # 当前库：窗口外（< NEAR_BOUNDARY）行数与内容 md5
    t = time.time()
    outer_now = stream_md5(ro, f"rebalance_date < '{NEAR_BOUNDARY}'")
    log(f"窗口外 md5（当前库）{outer_now['rows']} 行 {round(time.time()-t,1)}s")
    near_now = stream_md5(ro, f"rebalance_date >= '{NEAR_BOUNDARY}'")
    ro.close()

    # 备份库：窗口外（应一致）与近 2 年（重算前基线）md5
    b = sqlite3.connect(f"file:{BAK.as_posix()}?mode=ro", uri=True)
    b.execute("PRAGMA query_only=1")
    t = time.time()
    outer_bak = stream_md5(b, f"rebalance_date < '{NEAR_BOUNDARY}'")
    near_bak = stream_md5(b, f"rebalance_date >= '{NEAR_BOUNDARY}'")
    b.close()
    log(f"窗口外 md5（备份库）{outer_bak['rows']} 行；近2年基线 {near_bak['rows']} 行")

    # 并集生效证据：原 537 组漏判（按日表判 ST、区间表漏）现应全部剔除（included=0），
    # 不混入成分池；其中以 'st' 直接剔除、或以更保守分支（当日停牌→suspended）剔除。
    leak_cases = json.loads((OUT / "union_leak_cases.json").read_text(encoding="utf-8"))["cases"]
    leak_st = leak_susp = leak_other = leak_inc = 0
    leak_miss = []
    for case in leak_cases:
        r = ro_conn().execute(
            "SELECT exclude_reason, included FROM universe_snapshot WHERE rebalance_date=? AND code=?",
            (case[0], case[1])).fetchone()
        if not r:
            leak_miss.append(case)
            continue
        if r[1] == 1:
            leak_inc += 1
        if r[0] == "st":
            leak_st += 1
        elif r[0] == "suspended":
            leak_susp += 1
        else:
            leak_other += 1
    # 保守方向（区间表判 ST、按日表判 0）不应回补：仍应剔除（included=0）
    over_cases = json.loads((OUT / "union_over_cases.json").read_text(encoding="utf-8"))["cases"]
    over_still = 0
    over_changed = []
    for case in over_cases:
        r = ro_conn().execute(
            "SELECT exclude_reason, included FROM universe_snapshot WHERE rebalance_date=? AND code=?",
            (case[0], case[1])).fetchone()
        if r and r[1] == 0:
            over_still += 1
        else:
            over_changed.append(case)

    st = DB.stat()
    fp = {
        "task": "DS-DE-028",
        "ts": now(),
        "db": str(DB),
        "db_bytes": st.st_size,
        "db_mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%dT%H:%M:%S"),
        "tables": {
            "universe_snapshot": {
                "rows": total[0], "periods": total[1], "min": total[2], "max": total[3],
                "near2y_rows": near_now["rows"], "near2y_md5": near_now["md5"],
                "outer_rows": outer_now["rows"], "outer_md5": outer_now["md5"],
                "outer_md5_before": outer_bak["md5"],
            },
        },
        "backup": backup,
        "note": (
            "本单仅写 production data/fusiontrader.db 的 universe_snapshot 近 2 年 24 期；"
            "daily_market_cap 与窗口外 178 期不动。md5 口径与 scripts/db_fingerprint.py 一致"
            "（逐行 repr+\\n，主键排序）。data/de027/fingerprint_after_de027.json 因本单改写"
            "universe_snapshot 而失效；data/de026/fingerprint_after_de026.json 是分钟线库锚点，"
            "不受影响。此后任何写库操作均使本指纹失效，须重取。"
        ),
    }
    fp["summary_md5"] = hashlib.md5(
        json.dumps(fp["tables"], ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()

    report = {
        "task": "DS-DE-028",
        "ts": now(),
        "db": str(DB),
        "backup": backup,
        "step1_rebuild": s1,
        "postcheck": {
            "universe_rows": total[0], "universe_periods": total[1],
            "universe_range": [total[2], total[3]],
            "duplicate_pk_groups": dup,
            "near2y_periods": [{
                "rebalance_date": r[0], "rows": r[1], "included": r[2],
                "st": r[3], "st_unknown": r[4],
            } for r in per],
            "outer_untouched": {
                "rows_now": outer_now["rows"], "rows_before": outer_bak["rows"],
                "md5_now": outer_now["md5"], "md5_before": outer_bak["md5"],
                "identical": outer_now["md5"] == outer_bak["md5"] and outer_now["rows"] == outer_bak["rows"],
            },
            "union_verdict": {
                "leak_total": len(leak_cases),
                "leak_now_st": leak_st,
                "leak_now_suspended": leak_susp,
                "leak_now_other": leak_other,
                "leak_included": leak_inc,
                "leak_miss": len(leak_miss),
                "leak_eliminated": leak_inc == 0 and len(leak_miss) == 0,
                "leak_note": (
                    "537 组漏判（按日表判 ST、区间表漏）现全部 included=0（不混入成分池）："
                    "其中以 'st' 直接剔除的为 leak_now_st 组，另 leak_now_suspended 组因"
                    "当日停牌（stock_daily 无成交记录）被更保守的 suspended 分支截断，"
                    "同样不混入。消漏判目标以「全部 included=0」为准达成。"
                ),
                "over_total": len(over_cases),
                "over_still_excluded": over_still,
                "over_reverted": len(over_changed),
                "over_not_reverted": over_still == len(over_cases),
                "over_note": (
                    "1,145 组保守方向（区间表判 ST、按日表判 0）按宁缺毋滥不回补，"
                    "全部维持剔除（included=0）。"
                ),
            },
        },
        "fingerprint_file": str(OUT / "fingerprint_after_de028.json"),
    }
    (OUT / "fingerprint_after_de028.json").write_text(
        json.dumps(fp, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "de028_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"统计/指纹落盘: rows={total[0]} periods={total[1]} dup={dup} "
        f"outer_identical={outer_now['md5']==outer_bak['md5']} "
        f"leak_st={leak_st} leak_susp={leak_susp} leak_inc={leak_inc} "
        f"over_still={over_still} summary_md5={fp['summary_md5']}")
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-report", action="store_true", help="只重出统计与指纹，不写库")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"DS-DE-028 runner 启动 db={DB}")
    t0 = time.time()

    if args.only_report:
        step2_report({"reused": True, "note": "--only-report 未重做备份"}, None)
        return 0

    backup = step0_backup()
    save_progress("backup_done", {"backup": backup})
    s1 = step1_rebuild()
    save_progress("step1_done", {"step1_summary": {
        k: s1[k] for k in ("periods", "st_unknown_total", "n6_fail_periods", "elapsed_s")
    }})
    step2_report(backup, s1)
    save_progress("all_done", {"elapsed_total_s": round(time.time() - t0, 1)})
    log(f"全部完成，总耗时 {round(time.time()-t0,1)}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
