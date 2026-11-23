# -*- coding: utf-8 -*-
"""J1 分母口径对照：AD-017 明文 |m_th/m_act - 1| vs 台账数 0.128599% 反推的 |m_act-m_th|/m_th。"""
import bisect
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
    if all(x == 0 for x in params) or d > ASOF:
        continue
    if not (WIN_START <= d <= WIN_END):
        continue
    events.setdefault(code, {})[d] = params

rows = []
for code in LIST18:
    db = conn.execute("SELECT trade_date, adj_factor FROM stock_daily WHERE code=? "
                      "AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
    jm = {}
    for i in range(1, len(db)):
        a, b = db[i - 1][1], db[i][1]
        if a and b and abs(b - a) > 1e-9:
            jm[db[i][0]] = float(b) / float(a)
    td = read_tdx(code)
    tds = sorted(td)
    for d, p in sorted(events.get(code, {}).items()):
        k = bisect.bisect_left(tds, d) - 1
        if k < 0 or d not in jm:
            continue
        P = td[tds[k]]
        h, sg_, pg_, pj = p
        D = h / 10.0
        ref = (P - D + pj * (pg_ / 10.0)) / (1.0 + sg_ / 10.0 + pg_ / 10.0)
        if ref <= 0:
            continue
        mt = P / ref
        ma = jm[d]
        a = abs(mt / ma - 1.0) * 100            # AD-017 明文：分母 m_actual
        b = abs(ma - mt) / mt * 100             # 分母 m_theory
        rows.append((code, d, mt, ma, a, b, abs(a - b)))

print("n=%d" % len(rows))
rows.sort(key=lambda r: -r[4])
print("按 AD-017 明文（分母 m_actual）排序 top5：")
for r in rows[:5]:
    print("  %-11s %s m_th=%.10f m_act=%.10f  A=%.9f%%  B=%.9f%%  Δ=%.3e"
          % (r[0], r[1], r[2], r[3], r[4], r[5], r[6]))
rows.sort(key=lambda r: -r[5])
print("按分母 m_theory 排序 top5：")
for r in rows[:5]:
    print("  %-11s %s m_th=%.10f m_act=%.10f  A=%.9f%%  B=%.9f%%"
          % (r[0], r[1], r[2], r[3], r[4], r[5]))
print("\nmaxA=%.9f%%  maxB=%.9f%%" % (max(r[4] for r in rows), max(r[5] for r in rows)))
print("A口径 >=0.1%%: %d 条；>=0.15%%: %d 条" %
      (sum(1 for r in rows if r[4] >= 0.1), sum(1 for r in rows if r[4] >= 0.15)))
print("B口径 >=0.1%%: %d 条；>=0.15%%: %d 条" %
      (sum(1 for r in rows if r[5] >= 0.1), sum(1 for r in rows if r[5] >= 0.15)))
conn.close()
