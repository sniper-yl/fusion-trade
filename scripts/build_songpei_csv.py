# -*- coding: utf-8 -*-
"""构建 AD-022 条款 2 送配抽查留证两份 CSV：
   data/adjfactor_songpei_spotcheck.csv  (50 事件/47 票，三层核 + 来源标签 + as-of)
   data/adjfactor_thirdparty_events.csv  (neodata 第三方事件清单，as-of 留证，不入库)
依据：派单-阶段1-全量复权因子正式回填-数据工程.md §四 AD-022 / §五 落盘路径 / 补充注记 AD-023
"""
import sqlite3, json, csv, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "fusiontrader.db")
CAND = os.path.join(ROOT, "data", "adjfactor_songpei_spotcheck_candidates.json")
OUT_SPOT = os.path.join(ROOT, "data", "adjfactor_songpei_spotcheck.csv")
OUT_TP = os.path.join(ROOT, "data", "adjfactor_thirdparty_events.csv")
ASOF = "2026-11-07"
TP_FETCH = "2026-11-07 01:23-01:31 (neodata dividend)"
WIN_S, WIN_E = "2024-11-04", "2026-10-30"

# 复用回填脚本的 gbbq 读取，取窗口内 cat1 事件日集合
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import run_adjfactor_backfill_broute as BF
EVENTS_BY_CODE, _ = BF.load_gbbq_events()

# neodata 直接对拍结果（逐票逐事件，从 neodata dividend 实测返回整理）
# 字段: tp_event_date, tp_plan, bonus, tran, cash, rights, L1, L2, note
NEODATA = {
 "sh.600602": ("1992-03-09", "10派100.0元", None, None, 100.0, None,
   "DIFF", "DIFF", "本地 1992-12-01 送990；neodata 1992 仅 03-09 派100，无送990、日期不符 → 早期事件第三方缺口/异动"),
 "sh.603444": ("2026-09-17", "10派100.0元", None, None, 100.0, None,
   "MATCH", "MATCH", "本地 h=100 ↔ neodata 派100 完全一致"),
 "sh.601016": ("2017-04-19", "10派0.41元转10.0股", None, 10.0, 0.41, None,
   "MATCH", "MATCH", "本地 h=0.41,sg=10 ↔ neodata 派0.41转10 完全一致"),
 "sh.600653": ("", "neodata 历史自1993-03-06起（10送7配10）", None, None, None, None,
   "GAP", "GAP", "本地 1991-02-26 送90；neodata 该票无1991事件 → 早期缺口"),
 "sz.000006": ("", "neodata 历史自1993-05-26起（10配3/10送3）", None, None, None, None,
   "GAP", "GAP", "本地 1992-10-26 派1送4；neodata 无1992事件 → 早期缺口"),
 "sh.600817": ("2005-08-17", "10送5.0股", 5.0, None, None, None,
   "MATCH", "MATCH", "本地 sg=5 ↔ neodata 送5.0 一致（窄窗切片未显式回传 ex_date，事件存在）"),
 "sh.600815": ("2006-03-15", "10送3.2股", 3.2, None, None, None,
   "MATCH", "MATCH", "本地 sg=3.2 ↔ neodata 送3.2 一致"),
 "sz.000753": ("2006-07-14", "10送3.5股", 3.5, None, None, None,
   "MATCH", "MATCH", "本地 sg=3.5 ↔ neodata 送3.5 一致"),
 "sz.000548": ("2006-08-18", "10转9.0股", None, 9.0, None, None,
   "MATCH", "MATCH", "本地 sg=9 ↔ neodata 转9.0 一致（送/转标签差异，乘数同）"),
 "sh.600110": ("2007-09-27", "10送2.0股转1.0股", 2.0, 1.0, None, None,
   "MATCH", "MATCH", "本地 sg=3 ↔ neodata 送2转1（合计3）一致"),
 "sz.300190": ("2015-04-29", "10派1.0元转10.0股", None, 10.0, 1.0, None,
   "MATCH", "MATCH", "本地 h=1,sg=10 ↔ neodata 派1转10 一致"),
 "sh.603889": ("2026-05-25", "10派3.5元转3.0股", None, 3.0, 3.5, None,
   "MATCH", "MATCH", "本地 h=3.5,sg=3 ↔ neodata 派3.5转3 一致"),
 "sz.301051": ("2023-06-16", "10转5.0股", None, 5.0, None, None,
   "MATCH", "MATCH", "本地 sg=5 ↔ neodata 转5.0 一致"),
 "sh.688085": ("2023-06-05", "10派0.85元转1.0股", None, 1.0, 0.85, None,
   "MATCH", "MATCH", "本地 h=0.85,sg=1 ↔ neodata 派0.85转1 一致"),
 "sz.000880": ("2021-05-27", "10派0.5元转2.0股", None, 2.0, 0.5, None,
   "MATCH", "MATCH", "本地 h=0.5,sg=2 ↔ neodata 派0.5转2 一致"),
 "sh.603269": ("2020-07-28", "10配2.5股", None, None, None, 2.5,
   "MATCH", "MATCH", "本地 pg=2.5 ↔ neodata 配2.5 一致（配股价 pj neodata 未回传，归标签B）"),
 "sz.000797": ("2018-08-01", "10派0.6元转3.001股", None, 3.001, 0.6, None,
   "MATCH", "MATCH", "本地 h=0.6,sg=3.0006 ↔ neodata 派0.6转3.001 一致"),
 "sz.000683": ("2016-05-12", "10转8.0股", None, 8.0, None, None,
   "MATCH", "MATCH", "本地 sg=8 ↔ neodata 转8.0 一致（送/转标签差异，乘数同）"),
 "sz.002410": ("2010-07-15", "10派6.0元转2.0股", None, 2.0, 6.0, None,
   "MATCH", "MATCH", "本地 h=6,sg=2 ↔ neodata 派6转2 一致"),
}

UNVERIFIED_NOTE = ("未逐票对拍（方法学覆盖）：#77 已证 F10 送配除权日 7/7 命中本地 gbbq + L3 本地自洽性；"
                  "neodata 第三方独立性未裁定，归 AD-023 B 类同源一致性核对，不得写「独立验证通过」")

def main():
    cands = json.load(open(CAND, encoding="utf-8"))
    con = sqlite3.connect(DB)
    cur = con.cursor()

    # K 类（L3）实际写库校验：窗口内因子为阶梯状——每个跳变日须对应 gbbq 真实事件日，段内恒定。
    # 闸门 = 实际写库状态（窗口内 adj_factor 是否非 NULL），最权威，避免白名单推断歧义。
    kclass = {}
    written = {}
    for c in cands:
        code = c["code"]
        rows = cur.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
            "AND trade_date>=? AND trade_date<=? ORDER BY trade_date",
            (code, WIN_S, WIN_E)).fetchall()
        vals = [r[1] for r in rows]
        nonnull = sum(1 for v in vals if v is not None)
        written[code] = (nonnull > 0)
        if nonnull == 0:
            kclass[code] = (-1, "N/A(未写库,因子恒NULL)")
            continue
        # 该票窗口内真实 cat1 事件日
        ev_dates = set()
        for (d, params) in EVENTS_BY_CODE.get(code, []):
            if WIN_S <= d <= WIN_E:
                ev_dates.add(d)
        jumps = [rows[i][0] for i in range(1, len(vals))
                 if vals[i] is not None and vals[i-1] is not None
                 and abs(vals[i] - vals[i-1]) > 1e-6]
        ok = (set(jumps) == ev_dates)
        kclass[code] = (len(jumps), "PASS" if ok else "CHECK:跳变%s≠事件%s" % (jumps, sorted(ev_dates)))
    con.close()

    # 写 spotcheck.csv
    cols = ["code","event_date","decade","classification","in_whitelist",
            "local_hongli","local_songgu","local_peigu","local_peigujia","local_m_theory",
            "tp_source","tp_event_date","tp_plan",
            "L1_event_date","L2_params","L3_kclass","source_label","note","as_of"]
    n_match=n_diff=n_gap=n_meth=0
    with open(OUT_SPOT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for c in cands:
            code = c["code"]
            nd = NEODATA.get(code)
            if nd:
                tp_ed, tp_plan, bo, tr, ca, ri, L1, L2, note = nd
                src = "neodata"
                label = "B(独立性未裁定,AD-023)" if L1 in ("MATCH","DIFF") else "B(同源/缺口,AD-023)"
                if L1 == "MATCH": n_match += 1
                elif L1 == "DIFF": n_diff += 1
                else: n_gap += 1
            else:
                tp_ed, tp_plan, L1, L2, note = "", "(未单独对拍)", "方法覆盖", "方法覆盖", UNVERIFIED_NOTE
                src = "—"
                label = "B(#77 F10 7/7 + L3自洽; neodata未逐票, AD-023)"
                n_meth += 1
            kj, kres = kclass.get(code, (0, "?"))
            L3 = "PASS" if kres.startswith("PASS") else kres
            real_wl = c.get("in_whitelist", False)
            w.writerow([code, c["event_date"], c["decade"], c["classification"],
                        real_wl,
                        c["hongli"], c["songgu"], c["peigu"], c["peigujia"], c["m_theory"],
                        src, tp_ed, tp_plan, L1, L2, "%s(%s)" % (L3, kres),
                        label, note, ASOF])

    # 写 thirdparty_events.csv（as-of 留证，不入库）
    tcols = ["code","source","fetch_time","ex_dividend_date","dividend_plan",
             "bonus_share_ratio","tran_add_share_ratio","cash_dividend_rmb_per10",
             "rights_ratio","match_status","note"]
    with open(OUT_TP, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(tcols)
        for code, nd in NEODATA.items():
            tp_ed, tp_plan, bo, tr, ca, ri, L1, L2, note = nd
            if not tp_ed:
                w.writerow([code, "neodata", TP_FETCH, "", tp_plan, "", "", "", "",
                            "GAP", "早期事件 neodata 无覆盖"])
            else:
                st = {"MATCH":"MATCH","DIFF":"DIFF","GAP":"GAP"}[L1]
                w.writerow([code, "neodata", TP_FETCH, tp_ed, tp_plan,
                            bo if bo is not None else "", tr if tr is not None else "",
                            ca if ca is not None else "", ri if ri is not None else "",
                            st, note])

    print("spotcheck rows:", len(cands))
    print("  neodata 直接对拍: MATCH=%d DIFF=%d GAP=%d  方法覆盖=%d" % (n_match, n_diff, n_gap, n_meth))
    print("  K类(L3) PASS: %d / %d" % (sum(1 for v in kclass.values() if v[1].startswith("PASS")), len(kclass)))
    print("  K类 FAIL:", [(k,v) for k,v in kclass.items() if not v[1].startswith("PASS")])
    print("written:", OUT_SPOT)
    print("written:", OUT_TP)

if __name__ == "__main__":
    main()
