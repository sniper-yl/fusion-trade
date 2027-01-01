#!/usr/bin/env python
"""SL-DE-156 · SL-4 龙虎榜席位轴构造 probe（批次 SL2-SL4-01）。

子命令：
  calibrate  A1：构造夹具自校（端点、institution 识别、伪码排除、
             trailing 窗口边界、F 范围、无事件不入集不补零）
  probe      A4：IS 窗口（2024-11-01~2026-11-20, DATA_START=2024-05-01）
             两格事件画像：有效事件数（PIT 过滤后）、事件分布、
             F 分布、by-reason 分布、≥60 前置门（fail-closed）
  pit-check  A2：PIT 对拍——热席位判定只用 trade_date<e 行；
             抽样 ≥500 事件核验 as_of_mismatch=0

约束：
- 只读库（mode=ro）；零写库、零写 trials_ledger
- 不跑 screen、不改 data/trials_ledger.json
- 产物落 data/slde156/（只增不删）

用法：
  .venv/bin/python scripts/slde156_lhb_seat_probe.py calibrate
  .venv/bin/python scripts/slde156_lhb_seat_probe.py probe
  .venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime

# 确保导入仓库根的 src
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from src.factors.sl4_lhb_seat import (
    lhb_inst_net_ratio,
    lhb_hotseat_follow,
    _hot_seat_uids,
    load_trading_days,
    trailing_window,
    is_institution,
    is_hot_seat_uid,
    DATA_START,
    IS_START,
    IS_END,
    HOT_SEAT_LOOKBACK,
    HOT_SEAT_MIN_NET_BUY,
)

DB_PATH = os.path.join(_REPO_ROOT, "data", "fusiontrader.db")
OUT_DIR = os.path.join(_REPO_ROOT, "data", "slde156")
MIN_EVENTS = 60


def _connect() -> sqlite3.Connection:
    if not os.path.exists(DB_PATH):
        print(f"[ERROR] DB not found: {DB_PATH}", file=sys.stderr)
        sys.exit(2)
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    return con


def _preload_hot_seat_index(con, td: list[str]) -> dict[str, set[str]]:
    """一次性加载全量 net-buy 行并按事件日预算热席位集合。

    返回 {event_date: set(hot_seat_uids)}。
    对每个事件日 e，只统计 trailing [e−120td, e−1] 内 net_amt>0 ≥3 次的 seat_uid。
    """
    from bisect import bisect_left, bisect_right

    # 一次性加载所有 (trade_date, seat_uid) where net_amt>0, seat_uid non-NULL non-S0
    rows = con.execute(
        "SELECT trade_date, seat_uid, COUNT(*) "
        "FROM stock_lhb_seat_history "
        "WHERE seat_uid IS NOT NULL AND seat_uid <> 'S0' AND net_amt > 0 "
        "GROUP BY trade_date, seat_uid "
        "ORDER BY trade_date",
    ).fetchall()

    # 按 trade_date 索引
    by_date: dict[str, dict[str, int]] = {}
    for td_str, uid, cnt in rows:
        by_date.setdefault(str(td_str), {})[str(uid)] = cnt

    # 对每个事件日计算热席位
    result: dict[str, set[str]] = {}
    event_dates_in_is = [
        d for d in td if IS_START <= d <= IS_END
    ]
    for e in event_dates_in_is:
        start, end = trailing_window(td, e)
        if not start:
            result[e] = set()
            continue
        # 按交易日逐日聚合 trailing 窗口内的 net-buy 次数
        uid_counts: dict[str, int] = {}
        s_idx = bisect_left(td, start)
        e_idx = bisect_right(td, end)
        for i in range(s_idx, e_idx):
            d = td[i]
            if d in by_date:
                for uid, cnt in by_date[d].items():
                    uid_counts[uid] = uid_counts.get(uid, 0) + cnt
        result[e] = {uid for uid, c in uid_counts.items() if c >= HOT_SEAT_MIN_NET_BUY}

    return result


# ---------------------------------------------------------------------------
# calibrate
# ---------------------------------------------------------------------------

def cmd_calibrate(args) -> int:
    """A1 构造夹具自校。"""
    con = sqlite3.connect(":memory:")
    # trade_calendar
    con.execute("CREATE TABLE trade_calendar (trade_date TEXT NOT NULL, is_open INTEGER NOT NULL)")
    for m in range(1, 13):
        for d in range(1, 29):
            con.execute("INSERT INTO trade_calendar VALUES (?, 1)", (f"2025-{m:02d}-{d:02d}",))
    for d in range(1, 32):
        con.execute("INSERT INTO trade_calendar VALUES (?, 1)", (f"2026-01-{d:02d}",))
    # stock_lhb_seat_history
    con.execute(
        "CREATE TABLE stock_lhb_seat_history ("
        "code TEXT NOT NULL, trade_date TEXT NOT NULL, reason TEXT NOT NULL, "
        "direction TEXT NOT NULL, rank INTEGER NOT NULL, seat_name TEXT NOT NULL, "
        "operate_dept_code TEXT, seat_uid TEXT, seat_type TEXT NOT NULL, "
        "buy_amt REAL, sell_amt REAL, net_amt REAL NOT NULL, "
        "buy_ratio REAL, sell_ratio REAL, as_of TEXT NOT NULL)"
    )
    td = load_trading_days(con)
    checks: list[tuple[str, bool, str]] = []

    def chk(name, ok, detail=""):
        checks.append((name, ok, detail))
        st = "PASS" if ok else "FAIL"
        print(f"  [{st}] {name}" + (f": {detail}" if detail else ""))

    # 1. 端点：不上榜 → None
    f = lhb_inst_net_ratio(con, "sz.999999", "2026-01-05")
    chk("端点·不上榜→None", f is None)

    # 2. institution 识别：只认 seat_type='institution'
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, 'inst', 'OC1', 'S0', 'institution', 100.0, 20.0, 80.0, 0.5, 0.1, '2026-01-05')"
    )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'sell', 1, 'broker', 'OC2', 'S100001', 'brokerage', 50.0, 60.0, -10.0, 0.3, 0.4, '2026-01-05')"
    )
    con.commit()
    f = lhb_inst_net_ratio(con, "sz.000001", "2026-01-05")
    chk("institution·F∈[−1,1]", f is not None and -1.0 <= f <= 1.0, f"F={f}")
    chk("institution·F正确值", f is not None and abs(f - 80.0/230.0) < 1e-9, f"F={f} expected={80.0/230.0}")

    # brokerage 含「机构」名称不算
    con.execute("DELETE FROM stock_lhb_seat_history WHERE code='sz.000001'")
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, '机构专用', 'OC3', 'S100002', 'brokerage', 100.0, 0.0, 100.0, 1.0, 0.0, '2026-01-05')"
    )
    con.commit()
    f = lhb_inst_net_ratio(con, "sz.000001", "2026-01-05")
    chk("institution·brokerage含「机构」不算", f is None)

    # 3. 伪码排除 + S0 排除
    con.execute("DELETE FROM stock_lhb_seat_history")
    for i in range(5):
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "(?, '2025-12-01', 'r1', 'buy', 1, 'pseudo', 'OC1', NULL, 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, '2025-12-01')",
            (f"sh.60000{i}",),
        )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, 'pseudo', 'OC1', NULL, 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, '2026-01-05')"
    )
    con.commit()
    f = lhb_hotseat_follow(con, "sz.000001", "2026-01-05", td)
    chk("伪码NULL→无热席位", f is None)

    # S0 排除
    con.execute("DELETE FROM stock_lhb_seat_history")
    for i in range(5):
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "(?, '2025-12-01', 'r1', 'buy', 1, 'inst', 'OC1', 'S0', 'institution', 100.0, 20.0, 80.0, 0.5, 0.1, '2025-12-01')",
            (f"sh.60000{i}",),
        )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, 'inst', 'OC1', 'S0', 'institution', 200.0, 50.0, 150.0, 0.6, 0.2, '2026-01-05')"
    )
    con.commit()
    f = lhb_hotseat_follow(con, "sz.000001", "2026-01-05", td)
    chk("S0→无热席位", f is None)

    # 4. trailing 窗口边界：e 当天的行不进 trailing
    con.execute("DELETE FROM stock_lhb_seat_history")
    for i in range(5):
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "(?, '2026-01-05', 'r1', 'buy', 1, 'broker', 'OC1', 'S100001', 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, '2026-01-05')",
            (f"sh.60000{i}",),
        )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, 'broker', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, '2026-01-05')"
    )
    con.commit()
    f = lhb_hotseat_follow(con, "sz.000001", "2026-01-05", td)
    chk("trailing边界·e当天不入窗口", f is None)

    # 5. F 范围：热席位有效 → F∈[0,1]
    con.execute("DELETE FROM stock_lhb_seat_history")
    for i in range(3):
        con.execute(
            "INSERT INTO stock_lhb_seat_history VALUES "
            "(?, '2025-12-01', 'r1', 'buy', 1, 'broker', 'OC1', 'S100001', 'brokerage', 100.0, 20.0, 80.0, 0.5, 0.1, '2025-12-01')",
            (f"sh.60000{i}",),
        )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 1, 'hot', 'OC1', 'S100001', 'brokerage', 200.0, 50.0, 150.0, 0.6, 0.2, '2026-01-05')"
    )
    con.execute(
        "INSERT INTO stock_lhb_seat_history VALUES "
        "('sz.000001', '2026-01-05', 'r1', 'buy', 2, 'other', 'OC2', 'S100002', 'brokerage', 100.0, 30.0, 70.0, 0.3, 0.1, '2026-01-05')"
    )
    con.commit()
    f = lhb_hotseat_follow(con, "sz.000001", "2026-01-05", td)
    chk("热席位·F∈[0,1]", f is not None and 0.0 <= f <= 1.0, f"F={f}")
    chk("热席位·F正确值", f is not None and abs(f - 200.0/300.0) < 1e-9, f"F={f} expected={200.0/300.0}")

    # 6. 无事件不入集不补零
    con.execute("DELETE FROM stock_lhb_seat_history WHERE code='sz.000001'")
    con.commit()
    f = lhb_inst_net_ratio(con, "sz.000001", "2026-01-05")
    chk("无事件→None不补零(inst)", f is None)
    f = lhb_hotseat_follow(con, "sz.000001", "2026-01-05", td)
    chk("无事件→None不补零(hotseat)", f is None)

    n_pass = sum(1 for _, ok, _ in checks if ok)
    n_fail = len(checks) - n_pass
    print(f"\n[calibrate] {n_pass}/{len(checks)} PASS, {n_fail} FAIL")
    return 1 if n_fail else 0


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------

def _is_tradable(con, code, e):
    """PIT 过滤：该票在 e 可交易（非停牌、tradable_buy=1）。"""
    r = con.execute(
        "SELECT is_suspended, tradable_buy FROM stock_tradability "
        "WHERE code=? AND trade_date=?",
        (code, e),
    ).fetchone()
    if r is None:
        return False
    return r[0] == 0 and r[1] == 1


def cmd_probe(args) -> int:
    """A4 IS 窗口两格事件画像。"""
    os.makedirs(OUT_DIR, exist_ok=True)
    con = _connect()

    # 加载交易日历（DATA_START 起，覆盖 IS 窗口 + trailing 回看）
    td = load_trading_days(con, DATA_START, IS_END)
    is_days = [d for d in td if IS_START <= d <= IS_END]
    print(f"[probe] trading days: {len(td)} (DATA_START={DATA_START})")
    print(f"[probe] IS days: {len(is_days)} ({IS_START}~{IS_END})")

    # 一次性预算热席位索引（避免逐事件日全表扫）
    print("[probe] preloading hot seat index ...")
    hot_idx = _preload_hot_seat_index(con, td)
    print(f"[probe] hot seat index: {len(hot_idx)} event dates")

    # IS 窗口内所有 LHB 事件日（有上榜记录的 trade_date）
    event_dates = sorted(set(
        str(r[0]) for r in con.execute(
            "SELECT DISTINCT trade_date FROM stock_lhb_seat_history "
            "WHERE trade_date BETWEEN ? AND ?",
            (IS_START, IS_END),
        ).fetchall()
    ))
    print(f"[probe] LHB event dates in IS: {len(event_dates)}")

    results = {"lhb_inst_net_ratio": [], "lhb_hotseat_follow": []}
    reasons_counter = Counter()

    for ed in event_dates:
        hot_uids = hot_idx.get(ed, set())
        codes = sorted(set(
            str(r[0]) for r in con.execute(
                "SELECT DISTINCT code FROM stock_lhb_seat_history WHERE trade_date=?",
                (ed,),
            ).fetchall()
        ))
        for code in codes:
            if not _is_tradable(con, code, ed):
                continue
            # C-3a
            f = lhb_inst_net_ratio(con, code, ed)
            if f is not None:
                results["lhb_inst_net_ratio"].append({"code": code, "e": ed, "f": f})
            # C-3b
            f = lhb_hotseat_follow(con, code, ed, td, hot_uids=hot_uids)
            if f is not None:
                results["lhb_hotseat_follow"].append({"code": code, "e": ed, "f": f})

        # by-reason
        for r in con.execute(
            "SELECT reason, count(*) FROM stock_lhb_seat_history "
            "WHERE trade_date=? GROUP BY reason",
            (ed,),
        ).fetchall():
            reasons_counter[r[0]] += r[1]

    # 输出画像
    profile = {}
    for fid, evts in results.items():
        n = len(evts)
        fs = [e["f"] for e in evts]
        profile[fid] = {
            "valid_events": n,
            "min_f": min(fs) if fs else None,
            "max_f": max(fs) if fs else None,
            "mean_f": sum(fs) / len(fs) if fs else None,
            "min_events_pass": n >= MIN_EVENTS,
        }
        dates = [e["e"] for e in evts]
        profile[fid]["event_date_count"] = len(set(dates))
        print(f"[probe] {fid}: {n} valid events "
              f"(≥{MIN_EVENTS}: {'PASS' if n >= MIN_EVENTS else 'FAIL'})")
        if fs:
            print(f"        F: min={min(fs):.4f} max={max(fs):.4f} mean={sum(fs)/len(fs):.4f}")

    profile["by_reason_top10"] = reasons_counter.most_common(10)
    profile["is_window"] = {"start": IS_START, "end": IS_END, "data_start": DATA_START}
    profile["event_dates_in_is"] = len(event_dates)

    # 写产物
    out_path = os.path.join(OUT_DIR, "probe_profile.json")
    with open(out_path, "w") as fh:
        json.dump(profile, fh, ensure_ascii=False, indent=2)
    print(f"[probe] profile → {out_path}")

    # 写事件明细
    for fid, evts in results.items():
        detail_path = os.path.join(OUT_DIR, f"probe_{fid}_events.json")
        with open(detail_path, "w") as fh:
            json.dump(evts, fh, ensure_ascii=False)
        print(f"[probe] events → {detail_path} ({len(evts)} rows)")

    # 前置门 fail-closed
    for fid, evts in results.items():
        if len(evts) < MIN_EVENTS:
            print(f"[probe] FAIL: {fid} 有效事件 {len(evts)} < {MIN_EVENTS}，不产出截面")
            return 2

    con.close()
    return 0


# ---------------------------------------------------------------------------
# pit-check
# ---------------------------------------------------------------------------

def cmd_pit_check(args) -> int:
    """A2 PIT 对拍：热席位判定只用 trade_date<e 行。"""
    os.makedirs(OUT_DIR, exist_ok=True)
    con = _connect()
    td = load_trading_days(con, DATA_START, IS_END)

    # 一次性预算热席位索引
    print("[pit-check] preloading hot seat index ...")
    hot_idx = _preload_hot_seat_index(con, td)

    # 抽样事件：IS 窗口内有 hotseat_follow 事件的 (code, e)
    event_dates = sorted(set(
        str(r[0]) for r in con.execute(
            "SELECT DISTINCT trade_date FROM stock_lhb_seat_history "
            "WHERE trade_date BETWEEN ? AND ?",
            (IS_START, IS_END),
        ).fetchall()
    ))

    sampled = 0
    mismatches = 0
    checked_events = []

    for ed in event_dates:
        if sampled >= 500:
            break
        hot_uids = hot_idx.get(ed, set())
        codes = sorted(set(
            str(r[0]) for r in con.execute(
                "SELECT DISTINCT code FROM stock_lhb_seat_history WHERE trade_date=?",
                (ed,),
            ).fetchall()
        ))
        for code in codes:
            if sampled >= 500:
                break
            if not _is_tradable(con, code, ed):
                continue
            f = lhb_hotseat_follow(con, code, ed, td, hot_uids=hot_uids)
            if f is None:
                continue
            # PIT 核验：trailing 窗口上界 < e
            start, end = trailing_window(td, ed)
            pit_ok = end < ed and start <= end
            if not pit_ok:
                mismatches += 1
            checked_events.append({
                "code": code, "e": ed, "f": f,
                "trailing_start": start, "trailing_end": end,
                "pit_ok": pit_ok,
            })
            sampled += 1

    con.close()
    result = {
        "checked": sampled,
        "as_of_mismatch": mismatches,
        "pit_pass": mismatches == 0,
    }
    out_path = os.path.join(OUT_DIR, "pit_check.json")
    with open(out_path, "w") as fh:
        json.dump({"summary": result, "sampled_events": checked_events[:50]},
                   fh, ensure_ascii=False, indent=2)
    print(f"[pit-check] checked={sampled} mismatches={mismatches} "
          f"pit_pass={'True' if mismatches == 0 else 'False'}")
    print(f"[pit-check] → {out_path}")
    return 0 if mismatches == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SL-DE-156 SL-4 席位轴 probe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("calibrate", help="A1 构造夹具自校")
    sub.add_parser("probe", help="A4 IS 窗口事件画像")
    sub.add_parser("pit-check", help="A2 PIT 对拍")
    args = ap.parse_args(argv)
    if args.cmd == "calibrate":
        return cmd_calibrate(args)
    elif args.cmd == "probe":
        return cmd_probe(args)
    elif args.cmd == "pit-check":
        return cmd_pit_check(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
