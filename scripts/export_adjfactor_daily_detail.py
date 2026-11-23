# -*- coding: utf-8 -*-
"""数据工程 · 8,693 行逐日明细「只读落盘留证」
依据：台账 #75 §十一 §五（现行指令）+ 复核报告 §9.4（路径与列定义）

只读边界：
  - 生产库 file:data/fusiontrader.db?mode=ro（无写 SQL）
  - 本地 D:\\new_tdx\\T0002\\hq_cache\\gbbq 只读
  - 输出仅一个 CSV；不回填、不改 src/、不判 PASS / 不定容差 / 不产出裁定
列定义（§9.4，不得增删）：
  code,trade_date,close,adj_factor,event_date,event_hongli,m_theory,m_actual,rel_pct
填充规则：
  - 前 4 列 = 库内 adj_factor 非 NULL 的逐日原值（8,693 行）
  - 后 5 列仅在该交易日命中「cat1 ∩ market{0,1} ∩ as-of ∩ 窗口内 ∩ 非全零」事件时填，否则留空
  - event_hongli = gbbq 原始参数（未 ÷10；D = event_hongli/10）
  - m_theory   = P_prev / ref，路线 A 公式；P_prev 取库内 stock_daily.close 的前一交易日
                 （与复核报告 §7.1 / §7.3 及 PM 独立复算口径一致，便于逐条对拍）
  - m_actual   = 库内因子在该日的跳变乘数 f(d)/f(prev)；无跳变则留空
  - rel_pct    = (m_actual - m_theory) / m_theory * 100，仅两者齐备时填
  - 空值 = 未发生 / 不可得，绝不填 0 或插值（R1）
"""
import argparse, csv, os, sqlite3, struct, sys
from collections import defaultdict
from pytdx.reader.gbbq_reader import GbbqReader

DB = "file:data/fusiontrader.db?mode=ro"
GBBQ = "D:/new_tdx/T0002/hq_cache/gbbq"
TDX_DIR = "D:/new_tdx"
DEFAULT_OUT = "data/adjfactor_daily_detail_8693.csv"
ASOF = "2026-11-06"
WIN_START, WIN_END = "2024-11-04", "2026-10-30"
HEADER = ["code", "trade_date", "close", "adj_factor", "event_date",
          "event_hongli", "m_theory", "m_actual", "rel_pct"]


def fmt(v):
    return "" if v is None else "%.10g" % float(v)


def read_tdx_daily(code):
    """只读本地 TDX 日线（对照用，不写 CSV 列）。"""
    mkt, pure = code.split(".")
    p = os.path.join(TDX_DIR, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    if not os.path.exists(p):
        return {}
    out = {}
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        d, _o, _h, _l, cl, _amt, _vol, _x = struct.unpack("<IIIIIfII", b)
        out["%04d-%02d-%02d" % (d // 10000, d // 100 % 100, d % 100)] = cl / 100.0
    return out


def theory(params, p_prev):
    h, sg, pg, pj = params
    D = h / 10.0
    sgr, pgr = sg / 10.0, pg / 10.0
    ref = (p_prev - D + pj * pgr) / (1.0 + sgr + pgr)
    return (p_prev / ref) if ref > 0 and p_prev > 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出 CSV 路径（默认即 §9.4 指定路径）")
    args = ap.parse_args()

    conn = sqlite3.connect(DB, uri=True, timeout=60)
    rows = conn.execute(
        "SELECT code, trade_date, close, adj_factor FROM stock_daily "
        "WHERE adj_factor IS NOT NULL ORDER BY code, trade_date").fetchall()
    if not rows:
        print("STOP: adj_factor 非 NULL 行为 0", file=sys.stderr)
        return 2

    # 前收序列（逐票，取该票全部 close 非空交易日，不局限于 adj_factor 非 NULL 行）
    prev_close = defaultdict(dict)
    for code, in conn.execute("SELECT DISTINCT code FROM stock_daily "
                              "WHERE adj_factor IS NOT NULL").fetchall():
        seq = conn.execute("SELECT trade_date, close FROM stock_daily "
                           "WHERE code=? AND close IS NOT NULL ORDER BY trade_date",
                           (code,)).fetchall()
        for i in range(1, len(seq)):
            prev_close[code][seq[i][0]] = seq[i - 1][1]

    # 因子跳变乘数（逐票）
    jump = defaultdict(dict)
    by_code = defaultdict(list)
    for code, td, cl, fac in rows:
        by_code[code].append((td, fac))
    for code, seq in by_code.items():
        for i in range(1, len(seq)):
            if seq[i][1] is not None and seq[i - 1][1] is not None \
                    and abs(float(seq[i][1]) - float(seq[i - 1][1])) > 1e-9:
                jump[code][seq[i][0]] = float(seq[i][1]) / float(seq[i - 1][1])

    # gbbq 窗口内白名单事件
    g = GbbqReader().get_df(GBBQ)
    mkt_pre = {0: "sz.", 1: "sh."}
    ev = defaultdict(dict)
    dup_same_day = []
    for it in g.itertuples(index=False):
        if int(it.category) != 1:
            continue
        pre = mkt_pre.get(int(it.market))
        if pre is None:
            continue
        d = str(it.datetime)
        if len(d) == 8 and d.isdigit():
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        if d > ASOF or not (WIN_START <= d <= WIN_END):
            continue
        params = (float(it.hongli_panqianliutong), float(it.songgu_qianzongguben),
                  float(it.peigu_houzongguben), float(it.peigujia_qianzongguben))
        if all(x == 0 for x in params):
            continue
        code = pre + str(it.code).zfill(6)
        if d in ev[code]:
            dup_same_day.append((code, d))
            continue          # AD-013「同日只取 cat1」：保留首条，如实登记重复
        ev[code][d] = params
    ev_total = sum(len(v) for v in ev.values())

    # 生成 CSV
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    stat = {"rows": 0, "event_rows": 0, "m_theory": 0, "m_actual": 0,
            "rel": 0, "rel_max": 0.0, "rel_max_ev": None, "no_actual": [],
            "tdx_prev_diff": []}
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for code, td, close, fac in rows:
            params = ev[code].get(td)
            event_date, event_hongli, mt, ma, rel = "", "", "", "", ""
            if params is not None:
                stat["event_rows"] += 1
                event_date = td
                event_hongli = fmt(params[0])
                p = prev_close[code].get(td)
                t = theory(params, p) if p is not None else None
                if t is not None:
                    mt = fmt(t)
                    stat["m_theory"] += 1
                    a = jump[code].get(td)
                    if a is not None:
                        ma = fmt(a)
                        r = (a - t) / t * 100.0
                        rel = "%.6f" % r
                        stat["m_actual"] += 1
                        stat["rel"] += 1
                        if abs(r) > stat["rel_max"]:
                            stat["rel_max"] = abs(r)
                            stat["rel_max_ev"] = (code, td, r)
                    else:
                        stat["no_actual"].append((code, td))
            w.writerow([code, td, fmt(close), fmt(fac), event_date,
                        event_hongli, mt, ma, rel])
            stat["rows"] += 1

    # 对照：本地 TDX 前收（只打印，绝不写入 CSV）
    tdx_res = []
    for code, ed in ev.items():
        if code not in by_code:
            continue
        td_close = read_tdx_daily(code)
        dts = sorted(td_close)
        import bisect
        for d, params in ed.items():
            j = bisect.bisect_left(dts, d) - 1
            if j < 0:
                continue
            t = theory(params, td_close[dts[j]])
            a = jump[code].get(d)
            if t is not None and a is not None:
                tdx_res.append((code, d, (a - t) / t * 100.0))
    tdx_max = max((abs(x[2]) for x in tdx_res), default=None)

    print("out = %s" % args.out)
    print("header = %s" % ",".join(HEADER))
    for k in ["rows", "event_rows", "m_theory", "m_actual", "rel"]:
        print("%s = %d" % (k, stat[k]))
    print("rel_max_abs = %.6f%%  at %s" % (stat["rel_max"], stat["rel_max_ev"]))
    print("no_m_actual = %s" % stat["no_actual"])
    print("dup_same_day = %s (n=%d)" % (dup_same_day, len(dup_same_day)))
    print("ev_total_in_window = %d" % ev_total)
    print("tdx_prev_close_pairs = %d ; tdx_prev_rel_max_abs = %s" %
          (len(tdx_res), "%.6f%%" % tdx_max if tdx_max is not None else "n/a"))
    print("db_mode = ro ; write_sql = none ; src_changed = none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
