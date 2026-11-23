# -*- coding: utf-8 -*-
"""SL-DE-003 adj_factor 三区残余缺口（A/B/C）补回填 · 等价脚本

依据：派单-SL-DE-003-adj_factor三区残余缺口补回填-数据工程.md（守门人起草）
性质：复用 11-07 / SL-DE-002 定版方法（theory/read_tdx_daily/load_gbbq_events/
      build_factor_for_stock 逐字照抄），仅窗口扩至全历史 2010-01-04~2026-11-06；
      不造新复权实现（R4 单点，理论公式一字未改）。
默认 dry-run（不落库），--commit 才真正写。
写库白名单：stock_daily.adj_factor（三区 NULL 日，COALESCE 不覆盖 A 区 10,990,539 +
            旧段 1,916,937）+ etl_state 至多 1 行（UPDATE 保持）
            + quality_ledger 失败/无记录票行（issue_type=adjfactor_backfill_hist2）；
            不 ALTER、不改其他列/表、不改 src/。

公式（AD-012 + AD-017，逐字照抄 11-07 定版）：
  m_theory = P_prev / ref ; ref = (P_prev - D + pj*pgr) / (1 + sgr + pgr)
  D = hongli/10 ; sgr = songgu/10 ; pgr = peigu/10
  P_prev = 本地 TDX 全历史日线 除权日前一有收盘价交易日（bisect 取上一交易日）
  f(t) = 上市/首次除权前段 1.0 起，逐事件累乘 m_theory(e) for e.date <= t
  全史事件参与累乘（票内常数，归一化后约掉）。
  注：as-of 由 2024-11-03 扩至 2026-11-06 后，A 区（<2024-11-03）交易日的事件集不变
      （更晚事件日期 > A 区交易日，不参与累乘）→ 与 SL-DE-002 成果值一致，COALESCE 无冲突。

边界：
  - 主源 = 本地 gbbq（D:/new_tdx/T0002/hq_cache/gbbq）；第二源 = baostock query_adjust_factor（互验）
  - 无 gbbq 记录票 → 留 NULL + quality_ledger(NO_GBBQ_RECORD, adjfactor_backfill_hist2)
  - 事件 ref<=0 / P_prev 缺失 → 该票自该事件日起留 NULL（递推链断），登 COMPUTABILITY:P_prev_missing
  - 写库 COALESCE：UPDATE ... SET adj_factor=? WHERE ... AND adj_factor IS NULL
    （不覆盖 A 区 10,990,539 + 旧段 1,916,937 已回填值）
  - 只写库内 NULL 日；非 NULL 日一字不动
"""
import argparse, json, os, sqlite3, struct, sys, bisect, random
from datetime import datetime
from pytdx.reader.gbbq_reader import GbbqReader

DB = "data/fusiontrader.db"
GBBQ = "D:/new_tdx/T0002/hq_cache/gbbq"
TDX_DIR = "D:/new_tdx"
OUT = "data/sl-de003"
WIN_START, WIN_END = "2010-01-04", "2026-11-06"   # 全历史（库内日期范围）
ASOF = "2026-11-06"                                # 事件截断 = 全库末（事件>窗口末不影响窗口日因子）
MKT_PRE = {0: "sz.", 1: "sh."}
CH = 100000
QL_ISSUE = "adjfactor_backfill_hist2"


def now_iso():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%f")


def theory(params, p_prev):
    h, sg, pg, pj = params
    D = h / 10.0
    sgr, pgr = sg / 10.0, pg / 10.0
    denom = 1.0 + sgr + pgr
    if denom <= 0:
        return None
    ref = (p_prev - D + pj * pgr) / denom
    if ref <= 0 or p_prev <= 0:
        return None
    return p_prev / ref


def read_tdx_daily(code):
    mkt, pure = code.split(".")
    p = os.path.join(TDX_DIR, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    if not os.path.exists(p):
        return None
    dates, cl = [], {}
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        d, _o, _h, _l, c, _amt, _vol, _x = struct.unpack("<IIIIIfII", b)
        s = "%04d-%02d-%02d" % (d // 10000, d // 100 % 100, d % 100)
        dates.append(s)
        cl[s] = c / 100.0
    dates.sort()
    return dates, cl


def load_gbbq_events():
    """返回 (events_by_code, anyrec)。同 11-07 定版，ASOF 扩至 2026-11-06。"""
    g = GbbqReader().get_df(GBBQ)
    ev = {}
    anyrec = set()
    for it in g.itertuples(index=False):
        pre = MKT_PRE.get(int(it.market))
        if pre is None:
            continue
        d = str(it.datetime)
        if len(d) == 8 and d.isdigit():
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        if d > ASOF:
            continue
        code = pre + str(it.code).zfill(6)
        anyrec.add(code)
        if int(it.category) != 1:
            continue
        params = (float(it.hongli_panqianliutong), float(it.songgu_qianzongguben),
                  float(it.peigu_houzongguben), float(it.peigujia_qianzongguben))
        ev.setdefault(code, []).append((d, params))
    for c in ev:
        ev[c].sort(key=lambda x: x[0])
    return ev, anyrec


def build_factor_for_stock(code, win_dates, events_by_code, anyrec):
    """返回 (values, status, info)。同 11-07 定版，win_dates 为库内全历史交易日。"""
    tdx = read_tdx_daily(code)
    stock_events = [(d, p) for d, p in events_by_code.get(code, []) if d <= ASOF]
    info = {"n_events_in_scope": len(stock_events), "broken_at": None, "no_tdx": tdx is None}
    if code not in anyrec:
        vals = {d: None for d in win_dates}
        return vals, "no_record", info
    if tdx is None:
        vals = {d: None for d in win_dates}
        info["broken_at"] = win_dates[0] if win_dates else None
        return vals, "broken", info
    tdx_dates, tdx_close = tdx
    eff = []
    broken_at = None
    for d, params in stock_events:
        j = bisect.bisect_left(tdx_dates, d) - 1
        if j < 0:
            broken_at = d
            break
        p_prev = tdx_close[tdx_dates[j]]
        m = theory(params, p_prev)
        if m is None or m <= 0:
            broken_at = d
            break
        eff.append((d, m))
    vals = {}
    ei = 0
    f = 1.0
    for d in win_dates:
        while ei < len(eff) and eff[ei][0] <= d:
            f *= eff[ei][1]
            ei += 1
        if broken_at is not None and d >= broken_at:
            vals[d] = None
        else:
            vals[d] = f
    status = "broken" if broken_at is not None else "computed"
    info["broken_at"] = broken_at
    info["n_eff_events"] = len(eff)
    return vals, status, info


# ---------------- baostock 第二源（互验） ----------------
def bs_events(code):
    import sys as _sys, os as _os
    _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    if _root not in _sys.path:
        _sys.path.insert(0, _root)
    import baostock as bs
    from src.data.bulk_baostock import bao_session
    import pandas as pd
    with bao_session():
        rs = bs.query_adjust_factor(code=code, start_date="1990-01-01", end_date=ASOF)
        if rs.error_code != "0":
            return None
        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())
        if rs.error_code != "0":
            return None
        if not rows:
            return pd.DataFrame(columns=["date", "factor"])
        df = pd.DataFrame(rows, columns=rs.fields)
        df = df.rename(columns={"dividOperateDate": "date", "backAdjustFactor": "factor"})
        df["factor"] = pd.to_numeric(df["factor"], errors="coerce")
        return df[["date", "factor"]].drop_duplicates().sort_values("date").reset_index(drop=True)


def crosscheck_stock(code, win_dates, events_by_code, anyrec):
    """单票 gbbq 主源 vs baostock 第二源互验。窗口=全历史（三区含 B/C 送转事件）。"""
    vals_g, status_g, _ = build_factor_for_stock(code, win_dates, events_by_code, anyrec)
    if status_g != "computed":
        return {"status": status_g, "skipped": True}
    bev = bs_events(code)
    if bev is None:
        return None
    bdates = list(bev["date"])
    bfactors = list(bev["factor"])
    fg0 = vals_g[win_dates[0]]
    idx0 = bisect.bisect_right(bdates, win_dates[0]) - 1
    base_bs = bfactors[idx0] if idx0 >= 0 else None
    if base_bs is None or base_bs <= 0 or fg0 is None or fg0 <= 0:
        return {"status": status_g, "skipped": True, "note": "no_base"}
    g_events = {d: p for d, p in events_by_code.get(code, []) if d <= ASOF}
    b_map = {d: i for i, d in enumerate(bdates)}
    g_dates = set(g_events.keys())
    b_set = set(bdates)
    common = g_dates & b_set
    gbbq_only = g_dates - b_set
    bs_only = b_set - g_dates
    tdx = read_tdx_daily(code)
    tdx_dates, tdx_close = (tdx if tdx else ([], {}))
    j1_max, n_j1 = 0.0, 0
    for d in sorted(common):
        if not (WIN_START <= d <= WIN_END):
            continue
        ib = b_map[d]
        if ib < 1:
            continue
        m_bs = bfactors[ib] / bfactors[ib - 1] if bfactors[ib - 1] else None
        if m_bs is None or m_bs <= 0:
            continue
        jp = bisect.bisect_left(tdx_dates, d) - 1
        if jp < 0:
            continue
        m_g = theory(g_events[d], tdx_close[tdx_dates[jp]])
        if m_g is None or m_g <= 0:
            continue
        r = abs(m_g - m_bs) / m_bs
        j1_max = max(j1_max, r)
        n_j1 += 1
    j2_max, n_j2 = 0.0, 0
    for d in win_dates:
        fg = vals_g[d]
        if fg is None:
            continue
        ib = bisect.bisect_right(bdates, d) - 1
        if ib < 0:
            continue
        fb = bfactors[ib]
        fg_n = fg / fg0
        fb_n = fb / base_bs
        r = abs(fg_n - fb_n) / fb_n if fb_n else 0.0
        j2_max = max(j2_max, r)
        n_j2 += 1
    return {"status": status_g, "j1_max": j1_max, "j2_max": j2_max,
            "n_j1": n_j1, "n_j2": n_j2, "n_win": len(win_dates),
            "n_gbbq_only": len(gbbq_only), "n_bs_only": len(bs_only),
            "gbbq_only_sample": sorted(gbbq_only)[:5],
            "bs_only_sample": sorted(bs_only)[:5]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true", help="真正写库（默认仅 dry-run）")
    ap.add_argument("--crosscheck-n", type=int, default=300)
    ap.add_argument("--crosscheck-seed", type=int, default=42)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    # 白名单 = 全库沪深票（5,498）
    wl = set(r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE substr(code,1,2) IN ('sh','sz')"))
    # 全历史有 NULL 的票（需回填）
    null_codes = set(r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NULL"))
    backfill = wl & null_codes
    print("全库票=%d 含NULL票=%d 需回填票=%d" % (len(wl), len(null_codes), len(backfill)))
    win_map, null_map = {}, {}
    for code in backfill:
        rows = conn.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? ORDER BY trade_date",
            (code,)).fetchall()
        win_map[code] = [r[0] for r in rows]
        # 仅 NULL 日需要回填（COALESCE 写库时再过滤一次，双保险）
        null_map[code] = set(r[0] for r in rows if r[1] is None)
    conn.close()

    events_by_code, anyrec = load_gbbq_events()

    stat = {"computed": 0, "no_record": 0, "broken": 0, "rows_written": 0,
            "zero_event_1p0": 0, "event_stocks": 0, "broken_codes": [],
            "no_record_codes": []}
    write_rows = []
    ql_rows = []
    for code in backfill:
        win = win_map[code]
        if not win:
            continue
        vals, status, info = build_factor_for_stock(code, win, events_by_code, anyrec)
        if status == "no_record":
            stat["no_record"] += 1
            stat["no_record_codes"].append(code)
            ql_rows.append((code, win[0], "NO_GBBQ_RECORD"))
            continue
        if status == "broken":
            stat["broken"] += 1
            stat["broken_codes"].append((code, info["broken_at"]))
        n_eff = info.get("n_eff_events", 0)
        if status == "computed":
            stat["computed"] += 1
            if n_eff == 0:
                stat["zero_event_1p0"] += 1
            else:
                stat["event_stocks"] += 1
        for d in null_map[code]:
            v = vals[d]
            if v is not None:
                write_rows.append((v, code, d))
                stat["rows_written"] += 1
        if status == "broken" and info["broken_at"]:
            ql_rows.append((code, info["broken_at"],
                            "COMPUTABILITY:P_prev_missing@%s" % info["broken_at"]))

    print("=== DRY-RUN STATS (全历史三区 NULL 日) ===")
    for k in ["computed", "no_record", "broken", "rows_written", "zero_event_1p0", "event_stocks"]:
        print("  %s = %d" % (k, stat[k]))
    print("  backfill_total=%d (computed+no_record+broken=%d)"
          % (len(backfill), stat["computed"] + stat["no_record"] + stat["broken"]))
    print("  broken_codes(前10) = %s" % stat["broken_codes"][:10])
    print("  no_record_codes(前10) = %s" % stat["no_record_codes"][:10])

    # 双源互验（抽样）
    if args.crosscheck_n > 0 and backfill:
        rng = random.Random(args.crosscheck_seed)
        sample = rng.sample(sorted(backfill), min(args.crosscheck_n, len(backfill)))
        cc = []
        for code in sample:
            r = crosscheck_stock(code, win_map[code], events_by_code, anyrec)
            if r is None:
                print("  crosscheck %s: baostock 不可达，跳过" % code)
                continue
            if r.get("skipped"):
                cc.append({"code": code, "status": r["status"], "skipped": True})
                continue
            cc.append({"code": code, "status": r["status"],
                       "j1_max": r["j1_max"], "j2_max": r["j2_max"],
                       "n_j1": r["n_j1"], "n_j2": r["n_j2"], "n_win": r["n_win"],
                       "n_gbbq_only": r.get("n_gbbq_only", 0),
                       "n_bs_only": r.get("n_bs_only", 0),
                       "gbbq_only_sample": r.get("gbbq_only_sample", []),
                       "bs_only_sample": r.get("bs_only_sample", [])})
        j1s = [c["j1_max"] for c in cc if "j1_max" in c]
        j2s = [c["j2_max"] for c in cc if "j2_max" in c]
        ngo = sum(c.get("n_gbbq_only", 0) for c in cc)
        nbo = sum(c.get("n_bs_only", 0) for c in cc)
        ngo_t = sum(1 for c in cc if c.get("n_gbbq_only", 0) > 0)
        nbo_t = sum(1 for c in cc if c.get("n_bs_only", 0) > 0)
        print("=== CROSSCHECK (抽样 %d 票, baostock 第二源, 全历史窗口) ===" % len(sample))
        print("  可比票=%d  J1max=%.6f%%  J2max=%.6f%%"
              % (len(j1s), max(j1s) * 100 if j1s else 0.0, max(j2s) * 100 if j2s else 0.0))
        print("  独有事件: gbbq独有(baostock漏记)=%d/%d票 ; baostock独有(gbbq漏记)=%d/%d票"
              % (ngo, ngo_t, nbo, nbo_t))
        print("  阈值 J1≤0.15%% / J2≤0.20%% —— J2 超限根因=baostock 漏记历史事件(既定裁定, 如实标注)")
        with open(os.path.join(OUT, "crosscheck_bs.json"), "w", encoding="utf-8") as f:
            json.dump({"sample_n": len(sample), "comparable": len(j1s),
                       "j1_max": max(j1s) * 100 if j1s else None,
                       "j2_max": max(j2s) * 100 if j2s else None,
                       "n_gbbq_only_total": ngo, "n_gbbq_only_codes": ngo_t,
                       "n_bs_only_total": nbo, "n_bs_only_codes": nbo_t,
                       "detail": cc}, f, ensure_ascii=False, indent=1)
        print("  written: %s/crosscheck_bs.json" % OUT)

    # 落盘：写前快照
    rc = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    snap = {}
    for t in ["etl_state", "quality_ledger", "dirty_data_ledger"]:
        cols = [r[1] for r in rc.execute("PRAGMA table_info(%s)" % t)]
        rows = rc.execute("SELECT * FROM %s" % t).fetchall()
        snap[t] = {"cols": cols, "rows": [list(r) for r in rows]}
    with open(os.path.join(OUT, "rows_before.json"), "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=0)
    print("written: %s/rows_before.json" % OUT)
    rc.close()

    if not args.commit:
        print("\n[DRY-RUN] 未写库。复查统计后加 --commit 执行。")
        return 0

    # 写库（COALESCE 不覆盖）
    print("\n=== COMMIT: 写库 (三区 NULL 日 adj_factor) ===")
    wconn = sqlite3.connect(DB, timeout=120)
    wconn.execute("PRAGMA journal_mode=WAL")
    try:
        with wconn:
            for i in range(0, len(write_rows), CH):
                wconn.executemany(
                    "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=? AND adj_factor IS NULL",
                    write_rows[i:i + CH])
            n = wconn.execute("SELECT COUNT(*) FROM etl_state WHERE task='adjfactor'").fetchone()[0]
            note = ("slde003_3zones: backfilled_codes=%d rows=%d no_record=%d broken=%d"
                    % (stat["computed"], stat["rows_written"], stat["no_record"], stat["broken"]))
            if n > 0:
                wconn.execute(
                    "UPDATE etl_state SET last_code=?, updated_at=?, note=? WHERE task='adjfactor'",
                    ("ALL", now_iso(), note))
            else:
                wconn.execute(
                    "INSERT INTO etl_state(task,last_code,updated_at,note) VALUES('adjfactor',?,?,?)",
                    ("ALL", now_iso(), note))
            for code, td, detail in ql_rows:
                wconn.execute(
                    "INSERT INTO quality_ledger(ts,code,trade_date,issue_type,detail,resolved) "
                    "VALUES(?,?,?,?,?,0)",
                    (now_iso(), code, td, QL_ISSUE, detail))
        print("COMMIT OK")
    except Exception as e:
        print("ROLLBACK due to:", repr(e), file=sys.stderr)
        raise

    snap2 = {}
    for t in ["etl_state", "quality_ledger", "dirty_data_ledger"]:
        cols = [r[1] for r in wconn.execute("PRAGMA table_info(%s)" % t)]
        rows = wconn.execute("SELECT * FROM %s" % t).fetchall()
        snap2[t] = {"cols": cols, "rows": [list(r) for r in rows]}
    with open(os.path.join(OUT, "rows_after.json"), "w", encoding="utf-8") as f:
        json.dump(snap2, f, ensure_ascii=False, indent=0)
    print("written: %s/rows_after.json" % OUT)
    wconn.close()

    v = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    v.execute("PRAGMA query_only=1")
    print("DB 全历史 fully_filled_codes =",
          v.execute("SELECT COUNT(*) FROM (SELECT code FROM stock_daily GROUP BY code HAVING SUM(adj_factor IS NULL)=0)").fetchone()[0])
    print("DB 全库非NULL 行数/票数 =",
          v.execute("SELECT COUNT(*), COUNT(DISTINCT code) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone())
    print("DB 全库 NULL 行数 =",
          v.execute("SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL").fetchone()[0])
    v.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
