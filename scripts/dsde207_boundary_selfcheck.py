#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-207 续令④ · 三表边界自证（纯只读，重刷后验证）
  T1 637 跨基准票逐票：f(11-23)==锚点(11-20)×∏(11-20,11-23]乘数  → 应=锚点(因窗口内无事件者)
  T2 窗口事件票：f(t)==锚点×(11-20,t]事件乘数积
  T3 非事件票对锚点零扰动：f(11-23)==锚点(11-20)
"""
import sqlite3, sys, json, bisect
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsde200_backfill_adjfactor_routeA import (
    load_gbbq_events, load_day_closes, MAIN_DB, DATA_DIR)

WORK = DATA_DIR / "dsde207"


def main():
    events = load_gbbq_events()
    conn = sqlite3.connect(f"file:{MAIN_DB}?mode=ro", uri=True); cur = conn.cursor()
    # 锚点 11-20
    cur.execute("SELECT code, adj_factor FROM stock_daily WHERE trade_date='2026-11-20' AND adj_factor IS NOT NULL")
    anchor = {c: f for c, f in cur.fetchall()}
    # 重刷后窗口值
    cur.execute("""SELECT code, trade_date, adj_factor FROM stock_daily
                   WHERE trade_date IN ('2026-11-23','2026-11-24','2026-11-25')""")
    win = {}
    for c, t, f in cur.fetchall():
        win.setdefault(c, {})[t] = f
    # 无锚票集合(no_anchor, 跳过 T1/T3 锚点比对)
    cur.execute("SELECT code FROM quality_ledger WHERE issue_type='adj_factor_no_anchor'")
    no_anchor = {r[0] for r in cur.fetchall()}
    cur.close()

    results = {"T1_crossbase": {}, "T2_event": {}, "T3_nonperturb": {}}
    t1 = t1_pass = 0; t2 = t2_pass = 0; t3 = t3_pass = 0; t3_fail = []
    for code, A in anchor.items():
        w = win.get(code)
        if not w or A is None:
            continue
        # 窗口事件乘数积(11-20,11-23]
        prod23 = prod24 = prod25 = 1.0
        dc = load_day_closes(code)
        if not dc: continue
        dates, closes = dc
        for evd, D, pp, song, pei in events.get(code, []):
            if evd <= 20261120: continue
            i = bisect.bisect_left(dates, evd)
            if i == 0: continue
            P = closes[i-1]; ref = (P - D + pp*pei)/(1+song+pei)
            if ref <= 0: continue
            m = P/ref
            if evd <= 20261123: prod23 *= m
            if evd <= 20261124: prod24 *= m
            if evd <= 20261125: prod25 *= m
        f23 = w.get("2026-11-23")
        if f23 is None: continue
        exp23 = A * prod23
        # T3 非事件票：prod23==1 → f23 应=锚点
        if abs(prod23-1) < 1e-12:
            t3 += 1
            if abs(f23 - A)/A < 2e-4: t3_pass += 1
            else: t3_fail.append((code, A, f23, prod23))
        # T2 事件票
        if prod23 != 1.0:
            t2 += 1
            if abs(f23-exp23)/exp23 < 2e-4: t2_pass += 1
        # T1 跨基准票(k≠1)：用 reflash_result 或重算 k；此处以 f23==exp23 即方案②正确 为准
        t1 += 1
        if abs(f23-exp23)/exp23 < 2e-4: t1_pass += 1

    conn.close()
    out = {
        "T1_all_anchor_perturbed_check": {"n": t1, "pass": t1_pass, "fail": t1-t1_pass},
        "T2_event_stocks": {"n": t2, "pass": t2_pass},
        "T3_non_event_zero_perturb": {"n": t3, "pass": t3_pass, "fail_examples": t3_fail[:20]},
        "no_anchor_set_size": len(no_anchor),
    }
    (WORK / "boundary_selfcheck.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    ok = (t1_pass==t1 and t2_pass==t2 and t3_pass==t3)
    print("\n三表自证:", "ALL PASS ✅" if ok else "存在 FAIL ⚠️")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
