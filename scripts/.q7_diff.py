# -*- coding: utf-8 -*-
"""Q7 差异追查：sh.600017 2025-06-13 的 J1 逐项拆解 + J2 两种口径对照 + 0.1% 线的失败面。"""
import bisect
import json
import os
import sqlite3
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = "file:%s/data/fusiontrader.db?mode=ro" % ROOT.replace("\\", "/")
GBBQ = r"D:\new_tdx\T0002\hq_cache\gbbq"
TDX_DIR = r"D:\new_tdx"
WIN_START, WIN_END = "2024-11-04", "2026-10-30"
ASOF = "2026-11-06"

LIST18 = ["sh.600000", "sh.600004", "sh.600006", "sh.600007", "sh.600008",
          "sh.600017", "sh.600020", "sh.600022", "sh.600032", "sh.600033",
          "sh.600035", "sh.600037", "sh.600038", "sh.600052", "sh.600053",
          "sh.600054", "sh.600055", "sz.000001"]


def read_tdx(code):
    mkt, pure = code.split(".")
    p = os.path.join(TDX_DIR, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    out = {}
    if not os.path.exists(p):
        return out
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        d, _o, _h, _l, cl, _amt, _vol, _x = struct.unpack("<IIIIIfII", b)
        out["%04d-%02d-%02d" % (d // 10000, d // 100 % 100, d % 100)] = cl / 100.0
    return out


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
    if d > ASOF:
        continue
    events.setdefault(code, {})[d] = params

# ---------- 1) sh.600017 2025-06-13 逐项 ----------
code, d = "sh.600017", "2025-06-13"
params = events[code][d]
tdx = read_tdx(code)
dates = sorted(tdx)
j = bisect.bisect_left(dates, d) - 1
P = tdx[dates[j]]
h, sg_, pg_, pj = params
D = h / 10.0
ref = (P - D + pj * (pg_ / 10.0)) / (1.0 + sg_ / 10.0 + pg_ / 10.0)
mt = P / ref
seq = conn.execute(
    "SELECT trade_date, close, adj_factor FROM stock_daily WHERE code=? "
    "AND trade_date BETWEEN '2025-06-09' AND '2025-06-17' ORDER BY trade_date",
    (code,)).fetchall()
print("== sh.600017 2025-06-13 ==")
print("params h=%.10f sg=%.10f pg=%.10f pj=%.10f" % params)
print("P_prev(TDX %s)=%.4f  D=%.10f  ref=%.10f  m_theory=%.12f" % (dates[j], P, D, ref, mt))
print("db window:")
for r in seq:
    print("   ", r)
vals = [r[2] for r in seq if r[2] is not None]
for i in range(1, len(seq)):
    a, b = seq[i - 1][2], seq[i][2]
    if a and b and abs(b - a) > 1e-9:
        print("  jump %s : %.12f -> %.12f ratio=%.12f  J1=%.9f%%" %
              (seq[i][0], a, b, b / a, abs(mt / (b / a) - 1) * 100))
        # 也看库内前收 vs TDX 前收
        print("      lib close prev=%.4f (TDX %.4f)" % (seq[i - 1][1], P))

# ---------- 2) J2 两种口径 ----------
seg = {}
for code in LIST18:
    db = conn.execute("SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
                      "AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
    td = read_tdx(code)
    tds = sorted(td)
    evs = []
    for d2, p2 in sorted(events.get(code, {}).items()):
        k = bisect.bisect_left(tds, d2) - 1
        if k < 0:
            continue
        Pv = td[tds[k]]
        h2, sg2, pg2, pj2 = p2
        D2 = h2 / 10.0
        r2 = (Pv - D2 + pj2 * (pg2 / 10.0)) / (1.0 + sg2 / 10.0 + pg2 / 10.0)
        if r2 <= 0:
            continue
        evs.append((d2, Pv / r2))
    fac = {r[0]: float(r[1]) for r in db if r[1] is not None}
    days = [r[0] for r in db]
    jm = {}
    for i in range(1, len(db)):
        a, b = db[i - 1][1], db[i][1]
        if a and b and abs(b - a) > 1e-9:
            jm[db[i][0]] = float(b) / float(a)
    # 口径①：仅配对的（无跳变则剔除）
    r1 = [(d2, m / jm[d2]) for d2, m in evs if d2 in jm]
    # 口径②：无跳变视 m_actual=1.0（定稿/台账口径）
    r2_ = [(d2, m / jm.get(d2, 1.0)) for d2, m in evs]
    def j2max(rr):
        mx = 0.0
        for t in days:
            p = 1.0
            hit = False
            for d2, rt in rr:
                if d2 > t:
                    p *= rt
                    hit = True
            if hit:
                mx = max(mx, abs(p - 1.0) * 100)
        return mx
    n_ev = len(evs)
    seg[code] = {"n_events": n_ev, "n_paired": len(r1),
                 "J2_strict_paironly": j2max(r1) if r1 else None,
                 "J2_nojump_as1": j2max(r2_) if r2_ else None}

print("\n== J2 两口径对照 ==")
print("%-12s %4s %4s %16s %16s" % ("code", "ev", "pair", "仅配对(%)", "无跳变视为1.0(%)"))
for k, v in seg.items():
    print("%-12s %4d %4d %16s %16s" % (
        k, v["n_events"], v["n_paired"],
        "%.9f" % v["J2_strict_paironly"] if v["J2_strict_paironly"] is not None else "-",
        "%.9f" % v["J2_nojump_as1"] if v["J2_nojump_as1"] is not None else "-"))
sc = {k: v["J2_nojump_as1"] for k, v in seg.items() if v["J2_nojump_as1"] is not None}
print("口径②计分票数=%d  max=%s %.9f%%" % (len(sc), max(sc, key=sc.get), max(sc.values())))
print("≤0.20%%: %d/%d   ≤0.15%%: %d/%d   ≤0.10%%: %d/%d   超0.10%%: %s" % (
    sum(1 for v in sc.values() if v <= 0.20), len(sc),
    sum(1 for v in sc.values() if v <= 0.15), len(sc),
    sum(1 for v in sc.values() if v <= 0.10), len(sc),
    [k for k, v in sc.items() if v > 0.10]))
conn.close()
