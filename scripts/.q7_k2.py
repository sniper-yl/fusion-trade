# -*- coding: utf-8 -*-
"""Q7 K2 口径独立复算：候选 A 全史递推因子 vs 库内因子，逐票逐日相对偏差的「票内极差(pp)」。

候选 A（台账 #75 §三 / 举证交付 §3.1，只按文字实现，不引用交付脚本输出）：
  上市首日 f=1.0；每个 cat1 事件 f *= P_prev/ref
  ref = (P_prev - D + pj*pgr)/(1 + sgr + pgr)
  D=hongli/10, sgr=songgu/10, pgr=peigu/10, pj=peigujia
  P_prev = 本地 TDX 日线中「除权日前一有收盘交易日」收盘价
  偏差 = (f_calc - f_db)/f_db * 100 (pp)；票内极差 = max - min

只读：sqlite mode=ro、gbbq/day 文件只读。输出 data/.q7_k2.json。
"""
import bisect
import json
import os
import sqlite3
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = "file:%s/data/fusiontrader.db?mode=ro" % ROOT.replace("\\", "/")
GBBQ = r"D:\new_tdx\T0002\hq_cache\gbbq"
TDX_DIR = r"D:\new_tdx"
ASOF = "2026-11-06"
WIN_START, WIN_END = "2024-11-04", "2026-10-30"
OUT = os.path.join(ROOT, "data", ".q7_k2.json")

LIST18 = ["sh.600000", "sh.600004", "sh.600006", "sh.600007", "sh.600008",
          "sh.600017", "sh.600020", "sh.600022", "sh.600032", "sh.600033",
          "sh.600035", "sh.600037", "sh.600038", "sh.600052", "sh.600053",
          "sh.600054", "sh.600055", "sz.000001"]


def read_tdx_daily(code):
    mkt, pure = code.split(".")
    p = os.path.join(TDX_DIR, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    if not os.path.exists(p):
        return []
    out = []
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        d, _o, _h, _l, cl, _amt, _vol, _x = struct.unpack("<IIIIIfII", b)
        out.append(("%04d-%02d-%02d" % (d // 10000, d // 100 % 100, d % 100),
                    cl / 100.0))
    return out


def main():
    conn = sqlite3.connect(DB, uri=True, timeout=60)
    from pytdx.reader.gbbq_reader import GbbqReader
    g = GbbqReader().get_df(GBBQ)
    mkt_pre = {0: "sz.", 1: "sh."}

    events = {}
    for it in g.itertuples(index=False):
        if int(it.category) != 1:
            continue
        pre = mkt_pre.get(int(it.market))
        if pre is None:
            continue
        d = str(it.datetime)
        if len(d) == 8 and d.isdigit():
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        code = pre + str(it.code).zfill(6)
        params = (float(it.hongli_panqianliutong), float(it.songgu_qianzongguben),
                  float(it.peigu_houzongguben), float(it.peigujia_qianzongguben))
        if all(x == 0 for x in params):
            continue
        events.setdefault(code, {})[d] = params

    rows = []
    for code in LIST18:
        db = conn.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
            "AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
        tdx = read_tdx_daily(code)
        tdx_dates = [x[0] for x in tdx]
        tdx_close = {x[0]: x[1] for x in tdx}
        evs = sorted(events.get(code, {}).items())
        f, cur_ev = 1.0, -1
        devs = []
        for td, fac in db:
            while cur_ev + 1 < len(evs):
                nd, np_ = evs[cur_ev + 1]
                if nd > td:
                    break
                cur_ev += 1
                j = bisect.bisect_left(tdx_dates, nd) - 1
                P = tdx_close[tdx_dates[j]] if j >= 0 else None
                if not P or P <= 0:
                    continue
                h, sg_, pg_, pj = np_
                D = h / 10.0
                r = (P - D + pj * (pg_ / 10.0)) / (1.0 + sg_ / 10.0 + pg_ / 10.0)
                if r <= 0:
                    continue
                f *= P / r
            if fac:
                devs.append((td, 100.0 * (f - fac) / fac))
        if devs:
            vals = [x[1] for x in devs]
            spreads = max(vals) - min(vals)
        else:
            spreads = None
        rows.append({
            "code": code,
            "n_days": len(devs),
            "dev_min_pp": min(vals) if devs else None,
            "dev_max_pp": max(vals) if devs else None,
            "spread_pp": spreads,
            "first_td": devs[0][0] if devs else None,
            "last_td": devs[-1][0] if devs else None,
        })

    conn.close()
    res = {"rows": rows,
           "n_spread_zero": sum(1 for r in rows if r["spread_pp"] == 0.0),
           "n_spread_pos": sum(1 for r in rows if r["spread_pp"] and r["spread_pp"] > 0),
           "n_spread_none": sum(1 for r in rows if r["spread_pp"] is None),
           "total_days": sum(r["n_days"] for r in rows)}
    top = sorted([r for r in rows if r["spread_pp"] is not None],
                 key=lambda r: -r["spread_pp"])[:5]
    res["top5"] = top
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
