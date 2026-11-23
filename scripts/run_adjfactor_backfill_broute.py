# -*- coding: utf-8 -*-
"""阶段1 全量复权因子正式回填 · B 路线（本地 gbbq 派生）

依据：派单-阶段1-全量复权因子正式回填-数据工程.md（#78 AD-012~AD-022 + §五）
性质：本项目首次写库；默认 dry-run（不落库），--commit 才真正写。
写库白名单：stock_daily.adj_factor（3,976 票×窗口）+ etl_state 至多 1 行
            + quality_ledger 失败/无记录票行；不 ALTER、不改其他列、不改 src/。

公式（AD-012 + AD-017，逐字照抄 #78 / 数据字典 L34）：
  m_theory = P_prev / ref
  ref = (P_prev - D + pj*pgr) / (1 + sgr + pgr)
  D = hongli/10 ; sgr = songgu/10 ; pgr = peigu/10
  P_prev = 本地 TDX 全历史日线 除权日前一有收盘价交易日（bisect 取上一交易日）
  f(t) = 上市/首次除权前段 1.0 起，逐事件累乘 m_theory(e) for e.date <= t
  全史事件只参与累乘（票内常数，归一化后约掉）；只写库内 483 个交易日行。

边界：
  - 18 票（库内已有因子）全跳过；其中 16 在白名单内 → 回填集 = 3,992 - 16 = 3,976
  - 无 gbbq 记录票 → adj_factor 留 NULL + quality_ledger(NO_GBBQ_RECORD)
  - 事件的 ref<=0 / P_prev 缺失 → 该票自该事件日起留 NULL（递推链断），登 EXTREME_PARAM_UNCOMPUTABLE
  - 未来事件（>2026-10-30）不写库、不填 1.0
  - 68 条极端参数全纳入、逐条留痕
"""
import argparse, csv, json, os, sqlite3, struct, sys, bisect
from datetime import datetime
from pytdx.reader.gbbq_reader import GbbqReader

DB = "data/fusiontrader.db"
GBBQ = "D:/new_tdx/T0002/hq_cache/gbbq"
TDX_DIR = "D:/new_tdx"
DATA = "data"
WIN_START, WIN_END = "2024-11-04", "2026-10-30"
ASOF = "2026-10-30"          # 回填截断：事件只取 <= 窗口末
ASOF_FULL = "2026-11-06"     # 全史口径（用于 68 清单 / 无记录判定）
MKT_PRE = {0: "sz.", 1: "sh."}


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
    """返回 (events_by_code, anyrec)
       events_by_code: code -> 有序 cat1 事件列表 [(date, (h,sg,pg,pj))]
       anyrec: 任意 category ∧ market∈{0,1} ∧ datetime<=ASOF_FULL 出现过的 code 集合
               （用于区分「零事件但有 gbbq 记录 → 填 1.0」与「完全无记录 → NULL」）
    """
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
        if d > ASOF_FULL:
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


def code_has_record_ashof(anyrec, code):
    """该票在 gbbq 任意 category 下是否有记录（有记录但零 cat1 事件 → 填 1.0）。"""
    return code in anyrec


def build_factor_for_stock(code, win_dates, events_by_code, anyrec):
    """返回 (values, status, info)
       values: dict date->factor_or_None（仅窗口日）
       status: 'computed' | 'no_record' | 'broken'
       info: 诊断 dict
    """
    tdx = read_tdx_daily(code)
    stock_events = [(d, p) for d, p in events_by_code.get(code, []) if d <= ASOF]
    info = {"n_events_in_scope": len(stock_events), "broken_at": None,
            "no_tdx": tdx is None}
    if not code_has_record_ashof(anyrec, code):
        vals = {d: None for d in win_dates}
        return vals, "no_record", info
    if tdx is None:
        # 有记录但无 TDX 日线 → 无法取 P_prev → 递推链断（无前收）
        vals = {d: None for d in win_dates}
        info["broken_at"] = win_dates[0] if win_dates else None
        return vals, "broken", info

    tdx_dates, tdx_close = tdx
    # 逐事件算 m_theory；首个不可算事件起断链
    eff = []  # (date, m_theory)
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
    # 按窗口日累乘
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true", help="真正写库（默认仅 dry-run）")
    ap.add_argument("--out-prefix", default="data/adjfactor")
    args = ap.parse_args()

    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    wl = set(r[0] for r in conn.execute(
        "SELECT code FROM universe_snapshot WHERE included=1 AND substr(code,1,2) IN ('sh','sz')"))
    has = set(r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NOT NULL"))
    preserved_in_wl = wl & has
    backfill = wl - has
    print("whitelist=%d preserved_in_wl=%d backfill=%d" % (len(wl), len(preserved_in_wl), len(backfill)))
    # 白名单窗口交易日
    win_map = {}
    for code in backfill:
        rows = conn.execute(
            "SELECT trade_date FROM stock_daily WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
            (code, WIN_START, WIN_END)).fetchall()
        win_map[code] = [r[0] for r in rows]
    conn.close()

    events_by_code, anyrec = load_gbbq_events()

    # ---- 68 极端参数清单 ----
    extreme_rows = []
    for code in backfill:
        for d, (h, sg, pg, pj) in events_by_code.get(code, []):
            if d > ASOF_FULL:
                continue
            if (h >= 100) or (sg > 20) or (pg > 20) or (pj > 1000):
                cls = ("songgu>20" if sg > 20 else "hongli>=100" if h >= 100
                       else "peigu>20" if pg > 20 else "peigujia>1000")
                extreme_rows.append((code, d, h, sg, pg, pj, cls,
                                     WIN_START <= d <= WIN_END))

    # ---- 干跑：逐票计算 ----
    stat = {"computed": 0, "no_record": 0, "broken": 0, "rows_written": 0,
            "zero_event_1p0": 0, "event_stocks": 0, "broken_codes": [],
            "no_record_codes": [], "extreme_in_written": 0}
    write_rows = []          # (adj_factor, code, trade_date)
    ql_rows = []             # (code, trade_date, detail)
    extreme_written_set = set()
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
            # 仅写算得出的部分（None 不写，留 NULL）
        # 是否零事件 → 1.0
        n_eff = info.get("n_eff_events", 0)
        if status == "computed" and n_eff == 0:
            stat["zero_event_1p0"] += 1
        if status == "computed" and n_eff > 0:
            stat["event_stocks"] += 1
        if status in ("computed", "broken"):
            stat["computed"] += 1
        for d in win:
            v = vals[d]
            if v is not None:
                write_rows.append((v, code, d))
                stat["rows_written"] += 1
        if status == "broken" and info["broken_at"]:
            ql_rows.append((code, info["broken_at"],
                            "COMPUTABILITY:P_prev_missing@%s" % info["broken_at"]))
    # 68 是否全在 written（按 code 维度）
    written_codes = set(w[1] for w in write_rows)
    extreme_written_codes = set(code for (code, *_ ) in extreme_rows)
    stat["extreme_in_written"] = len(extreme_written_codes & written_codes)

    print("=== DRY-RUN STATS ===")
    for k in ["computed", "no_record", "broken", "rows_written",
              "zero_event_1p0", "event_stocks", "extreme_in_written"]:
        print("  %s = %d" % (k, stat[k]))
    print("  backfill_total = %d  (computed+no_record+broken = %d)" % (
        len(backfill), stat["computed"] + stat["no_record"] + stat["broken"]))
    print("  68 extreme list size = %d ; in written = %d" % (len(extreme_rows), stat["extreme_in_written"]))
    print("  broken_codes = %s" % stat["broken_codes"][:10])
    print("  no_record_codes (前10) = %s" % stat["no_record_codes"][:10])

    # ---- 落盘：68 清单 / 写前快照 / 写前指纹（dry-run 也做） ----
    os.makedirs(DATA, exist_ok=True)
    # 68 CSV
    with open(args.out_prefix + "_extreme68_detail.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "event_date", "hongli_raw", "songgu", "peigu",
                    "peigujia", "P_prev", "ref", "ratio_m_theory", "classification", "window_in"])
        # 需要 P_prev：对 68 重新算（仅这 68 条，开销极小）
        for code, d, h, sg, pg, pj, cls, win_in in extreme_rows:
            tdx = read_tdx_daily(code)
            pref = ""
            ref = ""
            ratio = ""
            if tdx is not None:
                tdx_dates, tdx_close = tdx
                j = bisect.bisect_left(tdx_dates, d) - 1
                if j >= 0:
                    p_prev = tdx_close[tdx_dates[j]]
                    m = theory((h, sg, pg, pj), p_prev)
                    if m is not None:
                        pref = "%.6f" % p_prev
                        ref = "%.6f" % ((p_prev - h / 10.0 + pj * (pg / 10.0)) / (1 + sg / 10.0 + pg / 10.0))
                        ratio = "%.8f" % m
            w.writerow([code, d, h, sg, pg, pj, pref, ref, ratio, cls, "Y" if win_in else "N"])
    print("written: %s_extreme68_detail.csv (%d rows)" % (args.out_prefix, len(extreme_rows)))

    # 写前快照（三表整行）
    rc = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    snap = {}
    for t in ["etl_state", "quality_ledger", "dirty_data_ledger"]:
        cols = [r[1] for r in rc.execute("PRAGMA table_info(%s)" % t)]
        rows = rc.execute("SELECT * FROM %s" % t).fetchall()
        snap[t] = {"cols": cols, "rows": [list(r) for r in rows]}
    with open(args.out_prefix + "_rows_before.json", "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=0)
    print("written: %s_rows_before.json" % args.out_prefix)
    # 写前指纹
    os.system('"%s" scripts/db_fingerprint.py %s > %s_fingerprint_before_backfill.json'
              % (sys.executable, DB, args.out_prefix))
    print("written: %s_fingerprint_before_backfill.json" % args.out_prefix)
    rc.close()

    if not args.commit:
        print("\n[DRY-RUN] 未写库。复查统计后加 --commit 执行。")
        return 0

    # ---- 真正写库 ----
    print("\n=== COMMIT: 写库 ===")
    wconn = sqlite3.connect(DB, timeout=120)
    wconn.execute("PRAGMA journal_mode=WAL")
    try:
        with wconn:
            # ① adj_factor（分批 executemany）
            CH = 100000
            for i in range(0, len(write_rows), CH):
                wconn.executemany(
                    "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=?",
                    write_rows[i:i + CH])
            # ② etl_state 至多 1 行
            wconn.execute(
                "INSERT OR REPLACE INTO etl_state(task,last_code,updated_at,note) "
                "VALUES('adjfactor',?,?,?)",
                ("ALL", now_iso(),
                 "backfilled_codes=%d rows=%d no_record=%d broken=%d"
                 % (stat["computed"], stat["rows_written"], stat["no_record"], stat["broken"])))
            # ③ quality_ledger 失败/无记录票
            for code, td, detail in ql_rows:
                wconn.execute(
                    "INSERT INTO quality_ledger(ts,code,trade_date,issue_type,detail,resolved) "
                    "VALUES(?,?,?,'adjfactor_backfill',?,0)",
                    (now_iso(), code, td, detail))
        print("COMMIT OK")
    except Exception as e:
        print("ROLLBACK due to:", repr(e), file=sys.stderr)
        raise

    # 写后快照 + 指纹
    snap2 = {}
    for t in ["etl_state", "quality_ledger", "dirty_data_ledger"]:
        cols = [r[1] for r in wconn.execute("PRAGMA table_info(%s)" % t)]
        rows = wconn.execute("SELECT * FROM %s" % t).fetchall()
        snap2[t] = {"cols": cols, "rows": [list(r) for r in rows]}
    with open(args.out_prefix + "_rows_after.json", "w", encoding="utf-8") as f:
        json.dump(snap2, f, ensure_ascii=False, indent=0)
    print("written: %s_rows_after.json" % args.out_prefix)
    os.system('"%s" scripts/db_fingerprint.py %s > %s_fingerprint_after_backfill.json'
              % (sys.executable, DB, args.out_prefix))
    print("written: %s_fingerprint_after_backfill.json" % args.out_prefix)
    wconn.close()

    # 库内实际校验
    v = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    print("DB adj_factor 非NULL 票数/行数 =",
          v.execute("SELECT count(distinct code),count(*) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone())
    print("quality_ledger adjfactor_backfill 行数 =",
          v.execute("SELECT count(*) FROM quality_ledger WHERE issue_type='adjfactor_backfill'").fetchone())
    v.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
