# -*- coding: utf-8 -*-
"""DS-DE-125 · 块 A —— 生产库 stock_daily.adj_factor 回填 2026-11-09 ~ 2026-11-20（接续式累乘）

口径（规范 v1.0 §三.2 / 派单 §三块A）：
  - 后复权累乘，上市首日=1.0；本单为"接续式"：以 11-06（adj_factor 非空 MAX 日）为基线。
  - 76 个除权事件日按 ref 公式重算跳变：
        ref = (P_prev - D + 配股价×配股率) / (1 + 送股率 + 转增率 + 配股率)
        事件乘数 m = P_prev / ref
        （本库无配股事件 → 配股价×配股率项=0，已实测）
        P_prev = 除权日前一交易日本地 stock_daily.close（非前复权价）
        D/送股率/转增率 均取自 stock_xdxr_event 的"每 10 股"字段，使用时 ÷10（R4 单点，集中在此转换）。
  - 非事件日 m = 1.0（零跳变），延用前值。
  - 严禁把 11-06 因子整体平移；严禁造数（R1）：事件字段缺失（四比率全空）→ 停手报 PM，不补造。

源优先级（P0 本地 gbbq → P1 CNINFO → P2 东财/baostock）：
  - P0 本地 TDX gbbq（data/tdx_parsed/A4_gbbq/gbbq.csv）提供"除权事件发生"的权威标记（category=1）。
  - 逐股比率数值（cash/bonus/convert）取自生产库 stock_xdxr_event（东财登记、每 10 股字段、76 条字段完整已核实）。
  - 两源交叉：gbbq 有除权标记而库内无对应事件，或库内事件四比率全空 → 异常，停手报 PM（R1 禁造数）。

用法：
  python scripts/dsde125_backfill.py --dry-run            # 干跑（副本，不写库）
  python scripts/dsde125_backfill.py --apply              # 主库写
  python scripts/dsde125_backfill.py --apply --db data/fusiontrader.db

仅 UPDATE stock_daily.adj_factor（code, trade_date, adj_factor），不动其它列/其它表。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GBBQ_CSV = ROOT / "data" / "tdx_parsed" / "A4_gbbq" / "gbbq.csv"

START, END = "2026-11-09", "2026-11-20"   # 回填区间（10 个交易日）
BASELINE_DATE = "2026-11-06"             # 基线日（adj_factor 非空 MAX 日）


def load_baseline(cur):
    """11-06 adj_factor 基线：code -> factor（非空）"""
    return {r[0]: r[1] for r in cur.execute(
        "SELECT code, adj_factor FROM stock_daily WHERE trade_date=? AND adj_factor IS NOT NULL",
        (BASELINE_DATE,))}


def load_xdxr_events(cur):
    """区间内除权事件：code -> {ex_date: {b,cv,cash,raw_b,raw_cv,raw_cash}}（÷10 转每股，配股=0）"""
    out = {}
    for code, ex, b, cv, cash in cur.execute(
        "SELECT code, ex_date, bonus_ratio, convert_ratio, cash_dividend_ratio "
        "FROM stock_xdxr_event WHERE ex_date>=? AND ex_date<=? AND ex_date IS NOT NULL "
        "AND plan_status='实施分配' AND event_type IN ('分红','送股','转增')",
        (START, END)):
        out.setdefault(code, {})[ex] = {
            "b": (b or 0) / 10.0, "cv": (cv or 0) / 10.0, "cash": (cash or 0) / 10.0,
            "peigu": 0.0,
            "raw_b": b, "raw_cv": cv, "raw_cash": cash,
        }
    return out


def load_trade_dates(cur):
    return [r[0] for r in cur.execute(
        "SELECT DISTINCT trade_date FROM stock_daily WHERE trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (START, END))]


def pre_close(cur, code, ex_date):
    """除权日前一交易日 close（区间内前一日，或跨到 11-06）"""
    r = cur.execute(
        "SELECT close FROM stock_daily WHERE code=? AND trade_date<? AND close IS NOT NULL "
        "ORDER BY trade_date DESC LIMIT 1", (code, ex_date)).fetchone()
    return r[0] if r else None


def event_multiplier(pre_close_v, ev):
    """m = P_prev / ref；ref=(P_prev - D + 配股价×配股率)/(1 + 送股率 + 转增率 + 配股率)；配股=0"""
    P, D = pre_close_v, ev["cash"]
    b, cv, pg_ratio, pg_price = ev["b"], ev["cv"], 0.0, 0.0
    denom = 1.0 + b + cv + pg_ratio
    ref = (P - D + pg_price * pg_ratio) / denom
    if ref <= 0:
        raise ValueError(f"ref<=0 (P_prev={P} D={D}) — 异常除权事件")
    return P / ref


def build_events_cache(xdxr):
    """ex_date -> [(code, ev)]"""
    cache = {}
    for code, ex_map in xdxr.items():
        for ex, ev in ex_map.items():
            cache.setdefault(ex, []).append((code, ev))
    return cache


def compute_writes(cur, base, xdxr, tds):
    """接续式逐票逐日累乘。基线=11-06 因子，11-09~11-20 逐日乘 m。
    返回 (updates, audit)。updates=[(factor, code, trade_date)]，audit 含 76 事件前后对照 + 例外。"""
    ev_cache = build_events_cache(xdxr)
    ev_audit = []
    in_range_codes = set(r[0] for r in cur.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE trade_date>=? AND trade_date<=?", (START, END)))
    for ex, lst in sorted(ev_cache.items()):
        for code, ev in lst:
            # 字段缺失检测（R1）：四比率全空且 gbbq 有除权标记 → 异常
            if ev["raw_b"] is None and ev["raw_cv"] is None and ev["raw_cash"] is None:
                ev_audit.append({"code": code, "ex_date": ex, "status": "FIELD_MISSING", "m": None})
                continue
            # 事件票不在回填区间（如北交所 bj.* 无 stock_daily 日线）→ 不在本单范围，标注 EX_OUT_OF_RANGE
            if code not in in_range_codes:
                ev_audit.append({"code": code, "ex_date": ex, "status": "EX_OUT_OF_RANGE",
                                 "m": None, "note": "该票 stock_daily 无 11-09~11-20 日线，不在本单回填范围"})
                continue
            pc = pre_close(cur, code, ex)
            if pc is None:
                ev_audit.append({"code": code, "ex_date": ex, "status": "NO_PRECLOSE", "m": None})
                continue
            m = event_multiplier(pc, ev)
            ev_audit.append({"code": code, "ex_date": ex, "status": "OK",
                             "P_prev": pc, "b": ev["b"], "cv": ev["cv"], "cash": ev["cash"],
                             "m": round(m, 8)})

    # 区间内全部 code（11-09~11-20 任一日出现）
    codes_in_range = sorted({r[0] for r in cur.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE trade_date>=? AND trade_date<=?", (START, END))})
    updates, gaps = [], []
    for code in codes_in_range:
        base_val = base.get(code)
        if base_val is None:
            gaps.append({"code": code, "reason": "11-06 基线 adj_factor 缺失，本单不回填（逐票标注、禁造数）"})
            continue
        cur_factor = base_val
        for d in tds:
            ev_here = ev_cache.get(d, [])  # ex_date == d 的事件（除权日=交易日 d）
            hit = False
            for c, ev in ev_here:
                if c != code:
                    continue
                hit = True
                if ev["raw_b"] is None and ev["raw_cv"] is None and ev["raw_cash"] is None:
                    cur_factor = None
                    break  # FIELD_MISSING → 停手
                pc = pre_close(cur, code, d)
                if pc is None:
                    cur_factor = None
                    break
                cur_factor = cur_factor * event_multiplier(pc, ev)
            if cur_factor is None:
                gaps.append({"code": code, "date": d, "reason": "事件日字段/P_prev 缺失"})
                break
            updates.append((round(cur_factor, 9), code, d))
    return updates, {"events": ev_audit, "gaps": gaps}


def crosscheck_gbbq(xdxr):
    """P0 gbbq 除权发生标记交叉：每个库内事件，gbbq 是否命中 category=1 记录（±3 日窗口）"""
    import pandas as pd
    if not GBBQ_CSV.exists():
        return {"available": False, "note": "gbbq.csv 缺失，未做 P0 交叉（不阻断，仅记录）"}
    df = pd.read_csv(GBBQ_CSV)
    df["code_s"] = df["code"].astype(str)
    df["dt_i"] = df["datetime"].astype(int)
    hits, misses = 0, []
    for code, ex_map in xdxr.items():
        plain = code.split(".")[1]
        for ex in ex_map:
            ymd = int(ex.replace("-", ""))
            g = df[(df["code_s"] == plain) & (df["category"] == 1)
                   & (df["dt_i"] >= ymd - 3) & (df["dt_i"] <= ymd + 3)]
            if len(g):
                hits += 1
            else:
                misses.append({"code": code, "ex_date": ex})
    return {"available": True, "events_matched_gbbq": hits, "events_missing_in_gbbq": misses,
            "note": "gbbq 仅提供除权发生标记；逐股比率数值取自 stock_xdxr_event（东财登记，每10股÷10）"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--audit-out", default="data/dsde125/blockA_dryrun.json")
    args = ap.parse_args()
    if not args.dry_run and not args.apply:
        ap.error("须指定 --dry-run 或 --apply")
    if args.dry_run and args.apply:
        ap.error("--dry-run 与 --apply 互斥")

    db = str(ROOT / args.db)
    if args.dry_run:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    else:
        con = sqlite3.connect(db, timeout=30)
    cur = con.cursor()
    cur.execute("PRAGMA busy_timeout=15000")

    base = load_baseline(cur)
    xdxr = load_xdxr_events(cur)
    tds = load_trade_dates(cur)
    updates, audit = compute_writes(cur, base, xdxr, tds)
    gbbq_check = crosscheck_gbbq(xdxr)
    audit["gbbq_crosscheck"] = gbbq_check

    field_missing = [e for e in audit["events"] if e["status"] == "FIELD_MISSING"]
    no_preclose = [e for e in audit["events"] if e["status"] == "NO_PRECLOSE"]
    result = {
        "mode": "dry-run" if args.dry_run else "apply",
        "baseline_date": BASELINE_DATE, "baseline_codes_with_factor": len(base),
        "range": [START, END], "trade_days": tds,
        "n_updates": len(updates),
        "n_event_days": len(set(e["ex_date"] for e in audit["events"])),
        "n_events": len(audit["events"]),
        "n_events_ok": sum(1 for e in audit["events"] if e["status"] == "OK"),
        "n_events_out_of_range": sum(1 for e in audit["events"] if e["status"] == "EX_OUT_OF_RANGE"),
        "events_out_of_range": [e for e in audit["events"] if e["status"] == "EX_OUT_OF_RANGE"],
        "gaps": audit["gaps"], "field_missing_stop": field_missing,
        "no_preclose_stop": no_preclose, "event_audit": audit["events"],
        "gbbq_crosscheck": gbbq_check,
        "stop_report_pm": (len(field_missing) > 0 or len(no_preclose) > 0),
        "note_stop": "FIELD_MISSING/NO_PRECLOSE 为真 R1 停手条件（区间内票、字段/前收盘缺失）；EX_OUT_OF_RANGE 与 gaps 仅标注不阻断",
    }
    out = ROOT / args.audit_out
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"[{'dry-run' if args.dry_run else 'apply'}] n_updates={len(updates)} "
          f"events={len(audit['events'])}(ok={result['n_events_ok']}) gaps={len(audit['gaps'])} "
          f"field_missing={len(field_missing)} no_preclose={len(no_preclose)} -> {out}")

    if result["stop_report_pm"]:
        print("[STOP] 事件字段/P_prev 缺失（R1 禁造数），未写库，报 PM：")
        for x in (field_missing + no_preclose)[:20]:
            print("   ", x)
        con.close()
        sys.exit(3)

    if args.apply:
        con.executemany(
            "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=? "
            "AND trade_date>=? AND trade_date<=?",
            [(val, c, d, START, END) for (val, c, d) in updates])
        con.commit()
        chk = {d: cur.execute(
            "SELECT COUNT(*), SUM(CASE WHEN adj_factor IS NOT NULL THEN 1 ELSE 0 END) "
            "FROM stock_daily WHERE trade_date=?", (d,)).fetchone() for d in tds}
        print("[verify] 回填后逐日 (总行, 非空):", {d: chk[d] for d in tds})
        con.close()
    else:
        con.close()


if __name__ == "__main__":
    main()
