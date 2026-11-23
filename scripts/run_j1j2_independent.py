# -*- coding: utf-8 -*-
"""补交 #84 §五 订正 · J1/J2 基准比对（诚实版，v2）。

#84 §三 裁定（必须照办）：
  - 上版 B 类 J2_Bclass=0 是「同算法重算」（indep 与 stored 同源同公式）的**循环值，无判别力**，
    不得写「90/90 全过 / 证明公式实现正确」。
  - 上版 A 类 J1_A/J2_A 因「无量纲因子序列 vs 带价格量纲序列直接相减」的**量纲错误**，
    90/90 落在 60%~100%，属程序错误，非跨源价格分歧，不得交 ④ 裁定、不得写「待裁定分歧」。

本版订正：
  - J1_Bclass：按 AD-017 严格取 P_prev = 除权日前一有收盘价交易日（bisect_left(tdx,d)-1），
    逐事件 |m_actual - m_theory|/m_theory。**仅 90 样本、同源，非独立验证**，按 #78 §四 不写「J1 通过」。
  - J2_Bclass（同源自洽）：按 AD-018 定义 max_t |Π(m_theory/m_actual) - 1| 逐票逐交易日。
    因 m_theory 与 stored 同源同公式，必然 ≈0，**无判别力，仅表明无归一化/日期错配**，不证明公式正确。
  - A 类（跨源独立验证）：**本轮不可得**。#77 判定新浪/TDX 疑似同源、独立性未裁；
    #78 判定云端 hfq 偏差 2.11%、禁进验证主链路。按 #77/#78 如实标「不可得，归 L-1 的 A 场景专题」，
    **不硬造数字**（原 A 类两列标 INVALID + 量纲错误根因）。

输出：data/adjfactor_j1j2_independent.csv（列重命名，A 类两列标 INVALID）。
性质：只读（mode=ro），不写库、不改 src/。
"""
import bisect
import csv
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_adjfactor_backfill_broute as BF  # noqa: E402

DB = "data/fusiontrader.db"
WIN_START, WIN_END = BF.WIN_START, BF.WIN_END
ASOF = BF.ASOF
OUT = "data/adjfactor_j1j2_independent.csv"

# 样本：50 送配抽查 + 68 极端（取在回填集内、且窗口内有事件的票）
SPOTCHECK_JSON = "data/adjfactor_songpei_spotcheck_candidates.json"


def load_sample_codes():
    codes = set()
    if os.path.exists(SPOTCHECK_JSON):
        import json
        obj = json.load(open(SPOTCHECK_JSON, encoding="utf-8"))
        for c in obj:
            codes.add(c["code"])
    p68 = "data/adjfactor_extreme68_detail.csv"
    if os.path.exists(p68):
        with open(p68, encoding="utf-8-sig") as f:
            r = csv.reader(f)
            next(r, None)
            for row in r:
                if row:
                    codes.add(row[0])
    return codes


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    wl = set(r[0] for r in con.execute(
        "SELECT code FROM universe_snapshot WHERE included=1 "
        "AND substr(code,1,2) IN ('sh','sz')"))
    # 回填目标集 = 白名单 − 18 保留票（稳定可复算）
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
    EVENTS_BY_CODE, _ = BF.load_gbbq_events()
    sample = load_sample_codes() & backfill

    rows = []
    stat = {"n": 0, "j1_max": 0.0, "j2_max": 0.0}
    for code in sorted(sample):
        rs = con.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
            "AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, WIN_START, WIN_END)).fetchall()
        if not rs:
            continue
        win_dates = [r[0] for r in rs]
        stored = {r[0]: r[1] for r in rs}
        if any(stored[d] is None for d in win_dates):
            rows.append((code, len(win_dates), "含NULL", "含NULL",
                         "A类不可得(#77独立性未裁,#78云端hfq禁进验证)",
                         "INVALID_量纲错误", "INVALID_量纲错误",
                         "P_prev缺失断链,因子含NULL;本轮独立基准未构造成功"))
            continue
        tdx = BF.read_tdx_daily(code)
        if tdx is None:
            rows.append((code, len(win_dates), "无TDX", "无TDX",
                         "A类不可得(#77独立性未裁,#78云端hfq禁进验证)",
                         "INVALID_量纲错误", "INVALID_量纲错误",
                         "无本地TDX日线;本轮独立基准未构造成功"))
            continue
        tdx_dates, tdx_close = tdx
        last = win_dates[-1]

        # ---- J1_Bclass：逐事件乘数残差（AD-017 严格 P_prev）----
        j1_b = 0.0
        n_ev = 0
        for d, params in EVENTS_BY_CODE.get(code, []):
            if d > ASOF or d not in stored:
                continue
            idx = win_dates.index(d)
            if idx == 0:
                continue
            m_actual = stored[d] / stored[win_dates[idx - 1]]
            # AD-017 P_prev = 除权日前一有收盘价交易日
            j = bisect.bisect_left(tdx_dates, d) - 1
            if j < 0:
                continue
            m_th = BF.theory(params, tdx_close[tdx_dates[j]])
            if m_th is None or m_th <= 0:
                continue
            n_ev += 1
            j1_b = max(j1_b, abs(m_actual - m_th) / m_th)

        # ---- J2_Bclass：同源自洽（AD-018），逐票逐交易日 ----
        # m_theory[d] = 事件日乘数（同源同公式），非事件日 = 1.0
        mult = {d: 1.0 for d in win_dates}
        for d, params in EVENTS_BY_CODE.get(code, []):
            if d > ASOF or d not in stored:
                continue
            j = bisect.bisect_left(tdx_dates, d) - 1
            if j < 0:
                continue
            m = BF.theory(params, tdx_close[tdx_dates[j]])
            if m is None or m <= 0:
                continue
            mult[d] = m
        # 全乘积（归一化分母）
        prod_all = 1.0
        for d in win_dates:
            prod_all *= mult[d]
        j2_b = 0.0
        for k, d in enumerate(win_dates):
            prod_thru = 1.0
            for e in win_dates[:k + 1]:
                prod_thru *= mult[e]
            TH = prod_thru / prod_all        # 同源理论归一化序列
            AC = stored[d] / stored[last]    # 库内归一化序列
            if TH != 0:
                dev = abs(TH - AC) / abs(TH)
                if dev > j2_b:
                    j2_b = dev

        rows.append((code, len(win_dates),
                     "%.6f%%" % (j1_b * 100),
                     "%.6f%%" % (j2_b * 100),
                     "A类不可得(#77独立性未裁,#78云端hfq禁进验证)",
                     "INVALID_量纲错误", "INVALID_量纲错误",
                     "n_events_B=%d;同源自洽J2无判别力;本轮独立基准未构造成功" % n_ev))
        stat["n"] += 1
        if j1_b > stat["j1_max"]:
            stat["j1_max"] = j1_b
        if j2_b > stat["j2_max"]:
            stat["j2_max"] = j2_b
    con.close()

    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "window_days", "J1_Bclass_max(同源事件残差,非独立验证)",
                    "J2_Bclass_selfconsistency(同源自洽,无判别力)",
                    "A_class_status",
                    "J1_Aclass_max(INVALID_量纲错误)", "J2_Aclass_max(INVALID_量纲错误)",
                    "note"])
        for r in rows:
            w.writerow(r)

    print("=== J1/J2 基准比对（#84 订正诚实版）===")
    print("  样本票(回填集内,含事件): %d" % stat["n"])
    print("  J1_Bclass_max = %.6f%% (同源, 非独立验证)" % (stat["j1_max"] * 100))
    print("  J2_Bclass_max = %.6f%% (同源自洽, 无判别力)" % (stat["j2_max"] * 100))
    print("  A类(跨源独立验证): 本轮不可得 (#77独立性未裁 + #78云端hfq禁进验证)")
    print("  落盘: %s (%d 行)" % (OUT, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
