#!/usr/bin/env python3
"""SL-DE-157 · SL2-SB01 8 格构造 probe（批次 SL2-SB01）。

子命令：
  calibrate  A1：8 格构造夹具自校（端点/排除规则/值域/判重/尺度核）
  probe      A4：主判日历（2020+ 84 期）8 格画像 + 全史 204 期并列披露
  pit-check  A2：抽样 ≥500 信号行实测 as_of == trade_calendar 次一交易日

约束：
- 只读 URI（file:...?mode=ro&immutable=1）；零写库、零写 trials_ledger
- 不跑 screen、不改冻结名册/公式；分钟线库不访问
- 画像证据落 data/slde157/（只增不删）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time

_REPO_ROOT = "/home/super/workbuddy/fusion-trade"
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from src.factors.sl2sb01_cells import (
    BATCH, CELL_IDS, CELL_FUNCS, DATA_START, MAIN_START, MAIN_END,
    MIN_VALID_CODES, MIN_VALID_PERIODS, MIN_EVENTS_CSB7,
    CellContext, load_roster, _assert_frozen_roster,
    as_of_next_trade_day,
)

DB_PATH = os.path.join(_REPO_ROOT, "data", "fusiontrader.db")
OUT_DIR = "/home/super/workbuddy/fusion-trade/虚拟团队/流转/_evidence/SL-519-SL-QA-176-粗评亲跑"


def _connect() -> sqlite3.Connection:
    if not os.path.isfile(DB_PATH):
        raise FileNotFoundError(DB_PATH)
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro&immutable=1", uri=True)
    con.execute("PRAGMA query_only=1")
    return con


# ---------------------------------------------------------------------------
# calibrate
# ---------------------------------------------------------------------------

def cmd_calibrate(args) -> int:
    roster = load_roster()
    _assert_frozen_roster(roster)
    checks: list[tuple[str, bool, str]] = []

    def chk(name, ok, detail=""):
        checks.append((name, ok, detail))
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # 1. 冻结名册逐格公式/方向/窗与代码常量一致
    for c in roster["cells"]:
        cid = c["cell_id"]
        from src.factors.sl2sb01_cells import DIRECTIONS, WINDOWS
        chk(f"{cid} 冻结口径一致", cid in CELL_IDS and cid in CELL_FUNCS)
        chk(f"{cid} 方向={c['direction']}",
            DIRECTIONS.get(cid) == c["direction"] and c["direction"] in ("positive", "negative"))
        chk(f"{cid} 窗={c['window_trading_days']}", WINDOWS.get(cid) == c["window_trading_days"])

    # 2. 内存夹具（8 格端点 + 排除规则 + 判重 + 尺度核）
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE trade_calendar (trade_date TEXT, is_open INTEGER)")
    days = [f"2026-01-{d:02d}" for d in range(1, 29)] + [f"2026-02-{d:02d}" for d in range(1, 29)]
    for d in days:
        con.execute("INSERT INTO trade_calendar VALUES (?, 1)", (d,))
    con.execute("CREATE TABLE stock_lhb_seat_history (code TEXT, trade_date TEXT, seat_uid TEXT, seat_type TEXT, buy_amt REAL, net_amt REAL, as_of TEXT)")
    con.execute("CREATE TABLE stock_dzjy_detail (code TEXT, trade_date TEXT, deal_amount REAL, buyer_dept TEXT, premium_rate REAL)")
    con.execute("CREATE TABLE stock_dzjy_factor (code TEXT, trade_date TEXT, factor_value REAL, as_of TEXT)")
    con.execute("CREATE TABLE stock_zhaaban (code TEXT, trade_date TEXT)")
    con.execute("CREATE TABLE stock_limit_up (code TEXT, trade_date TEXT)")
    con.execute("CREATE TABLE stock_tradability (code TEXT, trade_date TEXT, is_limit_down INTEGER)")
    con.execute("CREATE TABLE stock_daily (code TEXT, trade_date TEXT, amount REAL)")
    d = "2026-01-28"
    # C-SB1 夹具
    for uid, buy in [("S1", 100.0), ("S2", 80.0), ("S3", 60.0), ("S4", 40.0)]:
        con.execute("INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                    ("sz.000001", d, uid, "brokerage", buy, buy, d))
    for uid, stype in [(None, "brokerage"), ("S0", "institution"), ("S999", "northbound")]:
        con.execute("INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                    ("sz.000001", d, uid, stype, 1000.0, 1000.0, d))
    con.execute("INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000001", d, "SFUT", "brokerage", 500.0, 500.0, "2026-01-29"))
    # C-SB2/3（独立票 sz.000002，避免 C-SB1 排除行污染）
    con.execute("INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000002", d, "S10434470", "northbound", 50.0, 30.0, d))
    con.execute("INSERT INTO stock_lhb_seat_history VALUES (?,?,?,?,?,?,?)",
                ("sz.000002", "2026-01-10", "S0", "institution", 100.0, 50.0, "2026-01-10"))
    con.execute("INSERT INTO stock_daily VALUES (?,?,?)", ("sz.000002", d, 300.0))
    # C-SB4（独立票 sz.000004）
    con.execute("INSERT INTO stock_zhaaban VALUES (?,?)", ("sz.000004", "2026-01-10"))
    for td in ("2026-01-11", "2026-01-12"):
        con.execute("INSERT INTO stock_limit_up VALUES (?,?)", ("sz.000004", td))
    # C-SB5/8（独立票 sz.000005）
    con.execute("INSERT INTO stock_tradability VALUES (?,?,1)", ("sz.000005", "2026-01-10"))
    # C-SB6/7（独立票 sz.000006）
    con.execute("INSERT INTO stock_dzjy_detail VALUES (?,?,?,?,?)",
                ("sz.000006", "2026-01-10", 100.0, "机构专用席位", -0.1))
    con.execute("INSERT INTO stock_dzjy_detail VALUES (?,?,?,?,?)",
                ("sz.000006", "2026-01-11", 300.0, "普通营业部", -0.1))
    con.execute("INSERT INTO stock_dzjy_factor VALUES (?,?,?,?)",
                ("sz.000006", "2026-01-10", 0.5, "2026-01-11"))
    con.commit()
    ctx = CellContext(con, "2026-01-01", "2026-02-28")

    f1 = CELL_FUNCS["C-SB1"]("sz.000001", d, ctx)
    chk("C-SB1 端点/排除/top3", f1 is not None and abs(f1 - 240.0/280.0) < 1e-9, f"F={f1}")
    f2 = CELL_FUNCS["C-SB2"]("sz.000002", d, ctx)
    chk("C-SB2 北向净买", f2 is not None and abs(f2 - 30.0/300.0) < 1e-9, f"F={f2}")
    f3 = CELL_FUNCS["C-SB3"]("sz.000002", d, ctx)
    chk("C-SB3 机构频次/60", f3 is not None and abs(f3 - 1.0/60.0) < 1e-9, f"F={f3}")
    f4 = CELL_FUNCS["C-SB4"]("sz.000004", d, ctx)
    chk("C-SB4 触板失败率", f4 is not None and abs(f4 - 1.0/3.0) < 1e-9, f"F={f4}")
    f5 = CELL_FUNCS["C-SB5"]("sz.000005", d, ctx)
    chk("C-SB5 跌停/30", f5 is not None and abs(f5 - 1.0/30.0) < 1e-9, f"F={f5}")
    f6 = CELL_FUNCS["C-SB6"]("sz.000006", d, ctx)
    chk("C-SB6 字面匹配机构专用", f6 is not None and abs(f6 - 0.25) < 1e-9, f"F={f6}")
    f7 = CELL_FUNCS["C-SB7"]("sz.000006", d, ctx)
    # 严格按 factor_value - premium_rate/100 = 0.5 - (-0.1)/100 = 0.501
    chk("C-SB7 冻结公式不静默换尺度",
        f7 is not None and abs(f7 - (0.5 - (-0.1)/100.0)) < 1e-9, f"F={f7}")
    f8 = CELL_FUNCS["C-SB8"]("sz.000005", d, ctx)
    chk("C-SB8 次日打开/20", f8 is not None and abs(f8 - 1.0/20.0) < 1e-9, f"F={f8}")

    # 无事件不入集不补零（C-SB1/2/4/6/7）
    for cid in ("C-SB1", "C-SB2", "C-SB4", "C-SB6", "C-SB7"):
        chk(f"{cid} 无事件→None", CELL_FUNCS[cid]("sz.999999", d, ctx) is None)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print(f"\n[calibrate] {len(checks)-n_fail}/{len(checks)} PASS, {n_fail} FAIL")
    return 1 if n_fail else 0


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------

def _rebalance_dates(con, included_only=False) -> list[str]:
    if included_only:
        rows = con.execute(
            "SELECT DISTINCT rebalance_date FROM universe_snapshot_pit "
            "WHERE included=1 AND rebalance_date>=? AND rebalance_date<=? "
            "ORDER BY rebalance_date",
            (MAIN_START, MAIN_END),
        ).fetchall()
    else:
        rows = con.execute(
            "SELECT DISTINCT rebalance_date FROM universe_snapshot_pit "
            "ORDER BY rebalance_date"
        ).fetchall()
    return [str(r[0]) for r in rows]


def _pit_universe(con, d: str) -> list[str]:
    """PIT 调仓期票池：included=1 ∩ tradable=1 ∩ stock_tradability 可交易。"""
    rows = con.execute(
        "SELECT s.code FROM universe_snapshot_pit s "
        "JOIN universe_tradable_pit u ON u.rebalance_date=s.rebalance_date AND u.code=s.code "
        "JOIN stock_tradability t ON t.code=s.code AND t.trade_date=s.rebalance_date "
        "WHERE s.rebalance_date=? AND s.included=1 AND u.tradable=1 "
        "  AND t.is_suspended=0 AND t.tradable_buy=1 "
        "ORDER BY s.code",
        (d,),
    ).fetchall()
    return [str(r[0]) for r in rows]


def _profile_dates(con, ctx, dates: list[str], label: str) -> dict:
    """按日期集合逐格统计有效值票数、F 分布、C-SB7 事件数。"""
    stats = {cid: {"valid_periods": 0, "periods": len(dates), "f_values": [],
                   "per_period_valid": []} for cid in CELL_IDS}
    csb7_events = 0
    for d in dates:
        codes = _pit_universe(con, d)
        for cid in CELL_IDS:
            fn = CELL_FUNCS[cid]
            vals = [fn(c, d, ctx) for c in codes]
            valid = [v for v in vals if v is not None]
            n_valid = len(valid)
            if cid == "C-SB7":
                csb7_events += n_valid
            stats[cid]["f_values"].extend(valid)
            stats[cid]["per_period_valid"].append(n_valid)
            if n_valid >= MIN_VALID_CODES:
                stats[cid]["valid_periods"] += 1
        if dates and dates.index(d) % 20 == 0:
            print(f"  [{label}] {d}: {dates.index(d)+1}/{len(dates)} 期", flush=True)
    out = {}
    for cid, st in stats.items():
        fs = st["f_values"]
        out[cid] = {
            "valid_periods": st["valid_periods"],
            "periods": st["periods"],
            "pass_floor": st["valid_periods"] >= MIN_VALID_PERIODS,
            "n_valid_total": len(fs),
            "min_f": min(fs) if fs else None,
            "max_f": max(fs) if fs else None,
            "mean_f": sum(fs)/len(fs) if fs else None,
        }
    out["_csb7_valid_events"] = csb7_events
    return out


def cmd_probe(args) -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    con = _connect()
    roster = load_roster()
    _assert_frozen_roster(roster)
    main_dates = _rebalance_dates(con, included_only=True)
    full_dates = _rebalance_dates(con, included_only=False)
    print(f"[probe] 主判日历: {len(main_dates)} 期 ({main_dates[0]}~{main_dates[-1]})")
    print(f"[probe] 全史日历: {len(full_dates)} 期 ({full_dates[0]}~{full_dates[-1]})")
    assert len(main_dates) == 84 and len(full_dates) == 204

    t0 = time.time()
    ctx = CellContext(con, DATA_START, MAIN_END)
    print(f"[probe] 只读预加载完成 {time.time()-t0:.1f}s")

    # R1: C-SB4 两表交集判重（全表，fail-closed 报告）
    overlap = con.execute(
        "SELECT count(*) FROM stock_zhaaban z JOIN stock_limit_up l "
        "ON z.code=l.code AND z.trade_date=l.trade_date"
    ).fetchone()[0]
    print(f"[probe] C-SB4 两表交集行数={overlap}")

    # R2: C-SB7 尺度核（premium_rate 库内为小数，冻结公式要求百分数 /100）
    prem_stats = con.execute(
        "SELECT count(*), min(premium_rate), max(premium_rate), "
        "max(abs(premium_rate)) FROM stock_dzjy_detail "
        "WHERE trade_date BETWEEN ? AND ? AND premium_rate IS NOT NULL",
        (DATA_START, MAIN_END),
    ).fetchone()
    scale_mismatch = (prem_stats[3] is not None and prem_stats[3] <= 1.0)
    print(f"[probe] C-SB7 premium_rate 尺度: rows={prem_stats[0]} "
          f"min={prem_stats[1]} max={prem_stats[2]} maxabs={prem_stats[3]} "
          f"scale_mismatch={scale_mismatch}")

    print("[probe] 主判 84 期画像 ...")
    main = _profile_dates(con, ctx, main_dates, "MAIN84")
    print("[probe] 全史 204 期并列敏感性 ...")
    full = _profile_dates(con, ctx, full_dates, "FULL204")

    # 样本底判定（fail-closed）
    floors = {}
    for cid in CELL_IDS:
        ok = main[cid]["valid_periods"] >= MIN_VALID_PERIODS
        if cid == "C-SB7":
            ok = ok and main["_csb7_valid_events"] >= MIN_EVENTS_CSB7
        floors[cid] = ok
        print(f"[probe] {cid}: 主判有效期 {main[cid]['valid_periods']}/84 "
              f"({'PASS' if ok else 'FAIL fail-closed'})"
              + (f" | C-SB7事件={main['_csb7_valid_events']}" if cid == "C-SB7" else ""))

    # 确定性：同参二次实跑（抽 5 期逐格 F 求和 MD5）
    sample_dates = main_dates[::17][:5]
    def _digest():
        acc = hashlib.md5()
        for d in sample_dates:
            for c in _pit_universe(con, d):
                for cid in CELL_IDS:
                    v = CELL_FUNCS[cid](c, d, ctx)
                    acc.update(f"{c},{d},{cid},{v!r}\n".encode())
        return acc.hexdigest()
    md5_a = _digest()
    md5_b = _digest()
    deterministic = md5_a == md5_b
    print(f"[probe] 确定性二次实跑: {'PASS' if deterministic else 'FAIL'} md5={md5_a}")

    result = {
        "batch": BATCH,
        "data_start": DATA_START,
        "main_window": {"start": MAIN_START, "end": MAIN_END, "periods": len(main_dates)},
        "full_window": {"periods": len(full_dates), "sensitivity_only": True},
        "sample_floor": {"min_valid_periods": MIN_VALID_PERIODS,
                         "min_valid_codes": MIN_VALID_CODES,
                         "min_events_csb7": MIN_EVENTS_CSB7,
                         "results": floors},
        "main_profile": main,
        "full_profile": full,
        "csb4_intersection_rows": overlap,
        "csb7_scale_check": {
            "rows": prem_stats[0], "min": prem_stats[1], "max": prem_stats[2],
            "maxabs": prem_stats[3], "scale_mismatch": scale_mismatch,
            "note": "库内 premium_rate 为小数（|x|<=1）；冻结公式 /100 假设百分数口径；禁静默换公式",
        },
        "determinism": {"pass": deterministic, "md5": md5_a, "sample_dates": sample_dates},
    }
    out_path = os.path.join(OUT_DIR, "probe_profile.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(f"[probe] → {out_path}")
    for cid, ok in floors.items():
        if not ok:
            print(f"[probe] FAIL: {cid} 未达样本底 fail-closed，不放行")
            return 2
    con.close()
    return 0


# ---------------------------------------------------------------------------
# pit-check
# ---------------------------------------------------------------------------

def cmd_pit_check(args) -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    con = _connect()
    ctx = CellContext(con, DATA_START, MAIN_END)
    main_dates = _rebalance_dates(con, included_only=True)

    sampled = 0
    mismatches = 0
    samples = []
    for d in main_dates:
        if sampled >= 500:
            break
        for code in _pit_universe(con, d):
            if sampled >= 500:
                break
            # 抽该票在窗内 as_of 字段的公开行（LHB / dzjy_factor）
            rows = [r for r in ctx.lhb.get(code, ()) if r[5] <= d][:3]
            rows += [r for r in ctx.dzjy_factor.get(code, ()) if r[2] <= d][:2]
            for r in rows:
                if sampled >= 500:
                    break
                asof = r[5] if len(r) == 6 else r[2]
                td_str = r[0] if len(r) == 6 else r[0]
                expected = as_of_next_trade_day(ctx.td, td_str)
                ok = (asof == expected)
                if not ok:
                    mismatches += 1
                samples.append({"code": code, "d": d, "trade_date": td_str,
                                "as_of": asof, "expected": expected, "ok": ok})
                sampled += 1

    con.close()
    res = {"checked": sampled, "as_of_mismatch": mismatches,
           "pit_pass": mismatches == 0, "samples": samples}
    out_path = os.path.join(OUT_DIR, "pit_check.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print(f"[pit-check] checked={sampled} as_of_mismatch={mismatches} "
          f"pit_pass={'True' if mismatches == 0 else 'False'}")
    print(f"[pit-check] → {out_path}")
    return 0 if mismatches == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SL-DE-157 SL2-SB01 8 格 probe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("calibrate", help="A1 构造夹具自校")
    sub.add_parser("probe", help="A4 主判日历 84 期画像 + 全史 204 期")
    sub.add_parser("pit-check", help="A2 PIT 对拍")
    args = ap.parse_args(argv)
    return {"calibrate": cmd_calibrate, "probe": cmd_probe,
            "pit-check": cmd_pit_check}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
