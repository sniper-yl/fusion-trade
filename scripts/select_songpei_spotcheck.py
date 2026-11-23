# -*- coding: utf-8 -*-
"""送配股分支历史段抽查样本选择（只读，确定性，不落库）
输出：data/adjfactor_songpei_spotcheck_candidates.json
  - 选样覆盖 sg>0 / pg>0 / 送转+现金 / 不同年代 / 两市场
  - 强制含 sh.600602 19921201 (sg=990) 与 sh.603444 20260917 (窗口内极端)
  - >=30 事件 / >=10 票
"""
import json, sqlite3, bisect, os, struct
from pytdx.reader.gbbq_reader import GbbqReader

GBBQ = "D:/new_tdx/T0002/hq_cache/gbbq"
TDX = "D:/new_tdx"
MKT = {0: "sz.", 1: "sh."}
ASOF = "2026-11-06"


def tdx_prev(code, d):
    mkt, pure = code.split(".")
    p = os.path.join(TDX, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    if not os.path.exists(p):
        return None
    dl = []; cl = {}
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        dd, *_ = struct.unpack("<I", b[:4])
        s = "%04d-%02d-%02d" % (dd // 10000, dd // 100 % 100, dd % 100)
        dl.append(s); cl[s] = struct.unpack("<I", b[4:8])[0] / 100.0
    dl.sort()
    j = bisect.bisect_left(dl, d) - 1
    return cl[dl[j]] if j >= 0 else None


def theory(h, sg, pg, pj, pp):
    D = h / 10.0; sgr, pgr = sg / 10.0, pg / 10.0
    denom = 1.0 + sgr + pgr
    if denom <= 0 or pp is None or pp <= 0:
        return None
    ref = (pp - D + pj * pgr) / denom
    if ref <= 0:
        return None
    return pp / ref


def main():
    g = GbbqReader().get_df(GBBQ)
    c = sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True, timeout=60)
    incl = set(r[0] for r in c.execute(
        "SELECT code FROM universe_snapshot WHERE included=1 AND substr(code,1,2) IN ('sh','sz')"))
    # 收集 cat1 事件
    evs = []
    for it in g.itertuples(index=False):
        pre = MKT.get(int(it.market))
        if pre is None:
            continue
        d = str(it.datetime)
        if len(d) == 8 and d.isdigit():
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        if d > ASOF:
            continue
        if int(it.category) != 1:
            continue
        code = pre + str(it.code).zfill(6)
        h = float(it.hongli_panqianliutong); sg = float(it.songgu_qianzongguben)
        pg = float(it.peigu_houzongguben); pj = float(it.peigujia_qianzongguben)
        evs.append((code, d, h, sg, pg, pj))

    def decade(d):
        return d[:4][:3] + "0s"

    # 强制边界
    forced = {("sh.600602", "1992-12-01"), ("sh.603444", "2026-09-17")}
    sel = []
    sel_codes = set()
    for e in evs:
        if (e[0], e[1]) in forced:
            sel.append(e); sel_codes.add(e[0])

    def classify(h, sg, pg, pj):
        if sg > 0 and pg > 0:
            return "送转+配股"
        if sg > 0 and h > 0:
            return "送转+现金"
        if sg > 0:
            return "送股/转增"
        if pg > 0:
            return "配股"
        return "现金"

    # 分桶：sg>0 / pg>0 / 送转+现金，按年代均衡抽样（每桶上限 10，单票每桶≤2）
    buckets = {"送股/转增": [], "配股": [], "送转+现金": [], "送转+配股": []}
    for e in evs:
        if (e[0], e[1]) in forced:
            continue
        cl = classify(*e[2:])
        if cl in buckets:
            buckets[cl].append(e)
    CAP_PER_BUCKET = 12
    for cl, lst in buckets.items():
        lst.sort(key=lambda e: (0 if e[0] in incl else 1, e[1]))   # 白名单优先，再按日期
        n = len(lst)
        if n == 0:
            continue
        step = max(1, n // CAP_PER_BUCKET)        # 等距抽样，跨年代覆盖
        per_code = {}
        cnt = 0
        for i in range(0, n, step):
            if cnt >= CAP_PER_BUCKET:
                break
            e = lst[i]
            if per_code.get(e[0], 0) >= 2:        # 单票每桶≤2
                continue
            sel.append(e); sel_codes.add(e[0]); per_code[e[0]] = per_code.get(e[0], 0) + 1; cnt += 1

    # 计算 P_prev / ref / m_theory
    out = []
    for code, d, h, sg, pg, pj in sel:
        pp = tdx_prev(code, d)
        m = theory(h, sg, pg, pj, pp)
        out.append({
            "code": code, "event_date": d, "decade": decade(d),
            "hongli": h, "songgu": sg, "peigu": pg, "peigujia": pj,
            "classification": classify(h, sg, pg, pj),
            "P_prev": ("%.4f" % pp) if pp is not None else "",
            "ref": ("%.6f" % ((pp - h / 10.0 + pj * (pg / 10.0)) / (1 + sg / 10.0 + pg / 10.0))) if (pp is not None and m is not None) else "",
            "m_theory": ("%.8f" % m) if m is not None else "",
            "in_whitelist": code in incl,
        })
    out.sort(key=lambda x: (x["event_date"], x["code"]))
    with open("data/adjfactor_songpei_spotcheck_candidates.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    print("selected events =", len(out), "distinct codes =", len(sel_codes))
    from collections import Counter
    print("classification:", dict(Counter(x["classification"] for x in out)))
    print("decades:", dict(Counter(x["decade"] for x in out)))
    print("markets:", dict(Counter(x["code"][:2] for x in out)))
    print("forced present:", all(any(x["code"] == c and x["event_date"] == d for x in out) for c, d in forced))
    print("distinct codes:", sorted(sel_codes))


if __name__ == "__main__":
    main()
