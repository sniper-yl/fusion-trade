# -*- coding: utf-8 -*-
"""补交 #82 §四 条款 1：3,976 回填票逐票逐交易日全量 K 类只读复算。

K 类定义（AD-020 / #78）：
  - 零事件票：窗口内 factor 恒为 1.0（无跳变）
  - 有事件票：factor 仅在 gbbq 事件日跳变，非事件日零跳变
  - NULL 合规票（P_prev 缺失断链）：窗口内全 NULL，登记但不判 FAIL

性质：只读复算，不写库、不改 src/。结果落盘 data/adjfactor_kclass_full.csv 可复算。
复用 run_adjfactor_backfill_broute.load_gbbq_events 取窗口内真实事件日。
"""
import bisect
import csv
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_adjfactor_backfill_broute as BF  # noqa: E402

DB = "data/fusiontrader.db"
WIN_START, WIN_END = BF.WIN_START, BF.WIN_END
ASOF = BF.ASOF
OUT = "data/adjfactor_kclass_full.csv"


def main():
    # 回填集：wl(included=1) − has(已有因子)，与回填主程序一致
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    wl = set(r[0] for r in con.execute(
        "SELECT code FROM universe_snapshot WHERE included=1 "
        "AND substr(code,1,2) IN ('sh','sz')"))
    # 回填目标集 = 白名单 − 18 保留票（窗口前已由 Q7/定稿写好的因子，本次不重算、保留）。
    # 18 保留票代码取自补数前基准 data/adjfactor_daily_detail_8693.csv（与回填程序 has 定义一致）。
    # 该定义与回填结果无关、稳定可复算：3992 − 16(在白名单内的保留票)= 3976（含 10 只断链 NULL 票）。
    reserved = set()
    p8693 = "data/adjfactor_daily_detail_8693.csv"
    if os.path.exists(p8693):
        import csv as _csv
        with open(p8693, encoding="utf-8-sig") as _f:
            _r = list(_csv.reader(_f))
        for _row in _r[1:]:
            if _row:
                reserved.add(_row[0])
    backfill = wl - reserved
    print("whitelist=%d reserved(18保留)=%d backfill目标集=%d"
          % (len(wl), len(reserved & wl), len(backfill)))

    EVENTS_BY_CODE, _ = BF.load_gbbq_events()

    rows = []
    stat = {"total": 0, "trading_days": 0, "PASS": 0,
            "NULL合规": 0, "CHECK": 0, "zero_event_1p0": 0}
    for code in sorted(backfill):
        rs = con.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
            "AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, WIN_START, WIN_END)).fetchall()
        stat["total"] += 1
        stat["trading_days"] += len(rs)
        win_dates = [r[0] for r in rs]
        vals = [r[1] for r in rs]
        nonnull = [v for v in vals if v is not None]
        if len(nonnull) == 0:
            rows.append((code, "NULL合规", "", "", "P_prev缺失断链，全NULL登记不判FAIL"))
            stat["NULL合规"] += 1
            continue
        # 期望跳变日：公式对所有历史事件（含窗口前）≤ 当日生效。预窗口事件在首个窗口交易日集中体现。
        # 故事件集合取「全部 <= ASOF」（不限于窗口内），每个事件取「除权日后首个窗口交易日」为生效日。
        ev_dates = []
        for (d, _p) in EVENTS_BY_CODE.get(code, []):
            if d <= ASOF:
                ev_dates.append(d)
        expected = set()
        for d in ev_dates:
            j = bisect.bisect_left(win_dates, d)
            if j < len(win_dates):
                expected.add(win_dates[j])   # 首个 >= 事件日的窗口交易日
        # 实际跳变日：以「基线 1.0」为首个窗口日前的种子，再逐日差分（避免漏掉首日事件）
        jumps = []
        if abs(nonnull[0] - 1.0) > 1e-6:
            jumps.append(win_dates[0])       # 首日即含事件累乘 → 视作一次跳变
        for i in range(1, len(vals)):
            a, b = vals[i - 1], vals[i]
            if a is not None and b is not None and abs(a - b) > 1e-6:
                jumps.append(rs[i][0])
        jump_set = set(jumps)
        if not expected:
            # 零事件：应恒 1.0（或全部相等）
            all_eq = all(abs(v - nonnull[0]) < 1e-9 for v in nonnull)
            if all_eq and len(jump_set) == 0:
                rows.append((code, "PASS", len(nonnull), 0,
                             "零事件恒1.0，非事件日零跳变"))
                stat["PASS"] += 1
                stat["zero_event_1p0"] += 1
            else:
                rows.append((code, "CHECK", len(nonnull), len(jump_set),
                             "零事件但存在跳变/非恒定: jumps=%s" % sorted(jumps)[:5]))
                stat["CHECK"] += 1
        else:
            if jump_set == expected:
                rows.append((code, "PASS", len(nonnull), len(jump_set),
                             "跳变日集合==各事件[除权日后首个交易日]集合"))
                stat["PASS"] += 1
            else:
                extra = jump_set - expected
                miss = expected - jump_set
                rows.append((code, "CHECK", len(nonnull), len(jump_set),
                             "跳变%s≠期望%s | 多余=%s 缺失=%s"
                             % (sorted(jumps)[:5], sorted(expected),
                                sorted(extra)[:5], sorted(miss)[:5])))
                stat["CHECK"] += 1
    con.close()

    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "kclass", "window_nonnull_days",
                    "n_jumps", "note"])
        for r in rows:
            w.writerow(r)

    print("=== K 类全量复算结果 ===")
    for k in ["total", "trading_days", "PASS", "NULL合规", "CHECK", "zero_event_1p0"]:
        print("  %s = %d" % (k, stat[k]))
    print("  落盘: %s (%d 行)" % (OUT, len(rows)))
    fails = [r for r in rows if r[1] == "CHECK"]
    if fails:
        print("  CHECK 明细(前10):")
        for r in fails[:10]:
            print("    ", r)
    else:
        print("  真实失败(CHECK)数 = 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
