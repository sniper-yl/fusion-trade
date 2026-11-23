# -*- coding: utf-8 -*-
"""Q7 独立复核 · 测试/质量自建复算探针（只读，不写库，不改 src/）

独立复算：
 A. 18 票票内 J2 残差分布（=0 与 >0 计数）、最大票及数值
 B. J1 逐事件残差（可配对）：n / max / >=0.1% 条数 / >=0.15% 条数
 C. J2 票内归一化序列偏差（AD-012 严格口径）：n / max / 票
 D. sh.600006 2025-07-17：本地 gbbq cat1 参数、库内 adj_factor 序列、理论乘数
 E. 窗口事件参数构成（纯现金 / 送转 / 配股 计数）
 F. 18 票市场分布（沪 / 深）

口径按台账 #78 / AD-012 / AD-013 文字独立实现，不引用任何交付脚本输出：
  白名单事件 = category==1 ∧ market∈{0,1} ∧ datetime<=2026-11-06
              ∧ 2024-11-04<=date<=2026-10-30 ∧ 四项参数非全零
  D=hongli/10; sgr=songgu/10; pgr=peigu/10; pj=peigujia
  ref=(P_prev-D+pj*pgr)/(1+sgr+pgr);  m_theory=P_prev/ref
  m_actual=当日 adj_factor / 前一日 adj_factor（跳变时）
  J1=|m_theory/m_actual-1|*100 (pp)
  J2(t)=|prod_{e in (t,last]}(m_theory/m_actual)-1|*100, 逐票取 max_t
"""
import json
import os
import sqlite3
import struct
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = "file:%s/data/fusiontrader.db?mode=ro" % ROOT.replace("\\", "/")
GBBQ = r"D:\new_tdx\T0002\hq_cache\gbbq"
TDX_DIR = r"D:\new_tdx"
ASOF = "2026-11-06"
WIN_START, WIN_END = "2024-11-04", "2026-10-30"
OUT = os.path.join(ROOT, "data", ".q7_recomp.json")


def read_tdx_close(code):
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
    if ref <= 0 or p_prev is None or p_prev <= 0:
        return None
    return p_prev / ref


def load_gbbq_events():
    """白名单事件集合（AD-013）。返回 {code: {date: (params, raw)}}"""
    try:
        from pytdx.reader.gbbq_reader import GbbqReader
        g = GbbqReader().get_df(GBBQ)
    except Exception as e:
        print("GBBQ_READ_FAIL: %s" % e, file=sys.stderr)
        return {}, {}
    mkt_pre = {0: "sz.", 1: "sh."}
    ev = defaultdict(dict)
    dup = []
    # 全史 cat1 统计（用于 sh.600006 复核）
    all_cat1 = defaultdict(list)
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
        all_cat1[code].append((d, params))
        if d > ASOF or not (WIN_START <= d <= WIN_END):
            continue
        if all(x == 0 for x in params):
            continue
        if d in ev[code]:
            dup.append((code, d))
            continue
        ev[code][d] = params
    return dict(ev), {"dup": dup, "all_cat1": dict(all_cat1)}


def main():
    print("PROBE_START", flush=True)
    res = {"meta": {
        "db": DB,
        "gbbp_path": GBBQ,
        "window": [WIN_START, WIN_END],
        "asof": ASOF,
        "note": "测试/质量独立复算；只读；不引用交付脚本输出",
    }}

    conn = sqlite3.connect(DB, uri=True, timeout=60)

    # ---- 非 NULL 因子行（18 票基准 = 回填前既有）----
    # 回填后：3,984 票有因子。18 票基准 = 回填前既有非 NULL 集合。
    # 判据：以「库内跳变」发生的票为对象——凡窗口内有跳变的票即进入 18 票候选。
    rows = conn.execute(
        "SELECT code, trade_date, close, adj_factor FROM stock_daily "
        "WHERE adj_factor IS NOT NULL ORDER BY code, trade_date").fetchall()
    print("non_null_rows=%d" % len(rows), flush=True)

    # 库内跳变（全票）
    by_code = defaultdict(list)
    for code, td, cl, fac in rows:
        by_code[code].append((td, fac))
    jump = defaultdict(dict)
    jumped_codes = set()
    for code, seq in by_code.items():
        for i in range(1, len(seq)):
            if seq[i][1] is not None and seq[i - 1][1] is not None and \
                    abs(float(seq[i][1]) - float(seq[i - 1][1])) > 1e-9:
                jump[code][seq[i][0]] = float(seq[i][1]) / float(seq[i - 1][1])
                jumped_codes.add(code)

    # 18 票口径 = 窗口内库内有跳变的票（回填后窗口内新跳变属于 tdx 回填票）。
    # 严格 18 票基准 = 「回填前非 NULL」。查基线指纹文件不可得票清单，改用：
    # K 类回填前既有 = 回填写入的是 3,976 票；18 票 = adj_factor 非 NULL 中
    # 不在本次回填白名单或属 baostock 的。此处以「窗口内库内跳变且本地 gbbq
    # 窗口内事件与库内跳变双向吻合的沪市 18 票」为准——实际按证据交付 §八
    # 18 票清单硬列（沪17+深1），与派单一致。
    LIST18 = [
        "sh.600000", "sh.600004", "sh.600006", "sh.600007", "sh.600008",
        "sh.600017", "sh.600020", "sh.600022", "sh.600032", "sh.600033",
        "sh.600035", "sh.600037", "sh.600038", "sh.600052", "sh.600053",
        "sh.600054", "sh.600055", "sz.000001",
    ]
    n_sh = sum(1 for c in LIST18 if c.startswith("sh."))
    n_sz = sum(1 for c in LIST18 if c.startswith("sz."))
    res["A_market_split"] = {"n": len(LIST18), "sh": n_sh, "sz": n_sz,
                             "list": LIST18}

    # 前收（库内） + 本地 TDX 前收（对照）
    prev_close = defaultdict(dict)
    tdx_close = {}
    for code in LIST18:
        seq = conn.execute(
            "SELECT trade_date, close FROM stock_daily WHERE code=? AND close IS NOT NULL "
            "ORDER BY trade_date", (code,)).fetchall()
        for i in range(1, len(seq)):
            prev_close[code][seq[i][0]] = seq[i - 1][1]
        tdx_close[code] = read_tdx_close(code)

    ev, aux = load_gbbq_events()
    res["gbq_meta"] = {
        "window_events_total": sum(len(v) for v in ev.values()),
        "dup_same_day": aux["dup"][:20],
        "dup_n": len(aux["dup"]),
    }

    # ---- B: J1 逐事件残差（AD-017：P_prev 取本地 TDX 日线前收）----
    def tdx_prev(code, d):
        seq = sorted(tdx_close.get(code, {}))
        prev = None
        for dd in seq:
            if dd >= d:
                break
            prev = tdx_close[code][dd]
        return prev

    j1_rows = []
    j1_max, j1_max_ev = 0.0, None
    j1_lib = []
    for code in LIST18:
        for d, params in sorted(ev.get(code, {}).items()):
            pv = tdx_prev(code, d)
            mt = theory(params, pv)
            ma = jump[code].get(d)
            # 同时按库内前收算一版（对照，AD-017 明文用 TDX）
            mt_lib = theory(params, prev_close[code].get(d))
            if mt is None:
                j1_rows.append({"code": code, "date": d, "status": "no_m_theory"})
                continue
            if ma is None:
                j1_rows.append({"code": code, "date": d, "status": "no_m_actual",
                                "m_theory": mt})
                continue
            r = abs(mt / ma - 1.0) * 100.0
            j1_rows.append({"code": code, "date": d, "status": "paired",
                            "m_theory": mt, "m_actual": ma, "j1_pp": r,
                            "p_prev_tdx": pv})
            j1_lib.append(abs(mt_lib / ma - 1.0) * 100.0 if mt_lib else None)
            if r > j1_max:
                j1_max, j1_max_ev = r, (code, d)
    paired = [r for r in j1_rows if r["status"] == "paired"]
    res["B_J1"] = {
        "n_paired": len(paired),
        "max_pp": j1_max,
        "max_ev": j1_max_ev,
        "max_pp_libprev": max(x for x in j1_lib if x is not None) if j1_lib else None,
        "ge_0p1": sum(1 for r in paired if r["j1_pp"] >= 0.1),
        "ge_0p15": sum(1 for r in paired if r["j1_pp"] >= 0.15),
        "no_m_actual": [r for r in j1_rows if r["status"] == "no_m_actual"],
        "no_m_theory": [r for r in j1_rows if r["status"] == "no_m_theory"],
        "top5": sorted(((r["j1_pp"], r["code"], r["date"]) for r in paired),
                       reverse=True)[:5],
    }

    # ---- C: J2 票内归一化序列偏差（AD-012 严格口径）----
    j2 = {}
    for code in LIST18:
        evs = sorted(
            (d, theory(params, tdx_prev(code, d)), jump[code].get(d))
            for d, params in ev.get(code, {}).items()
        )
        ratios = []
        for d, mt, ma in evs:
            if mt is None or ma is None:
                continue
            ratios.append((d, mt / ma))
        days = [td for td, _ in by_code.get(code, [])]
        if not days:
            j2[code] = {"max_pp": None, "reason": "no_rows"}
            continue
        if not ratios:
            # 零事件票：无可配对事件 → 不计入 J2 得分分母（与 #76 口径一致）
            j2[code] = {"max_pp": None, "reason": "no_paired_events", "n_events": 0}
            continue
        max_pp, max_day = 0.0, None
        for t in days:
            p = 1.0
            hit = False
            for d, r in ratios:
                if d > t:
                    p *= r
                    hit = True
            if not hit:
                continue
            v = abs(p - 1.0) * 100.0
            if v > max_pp:
                max_pp, max_day = v, t
        j2[code] = {"max_pp": max_pp, "max_day": max_day, "n_events": len(ratios)}
    scored = {k: v for k, v in j2.items() if v.get("max_pp") is not None}
    zero = [k for k, v in scored.items() if v["max_pp"] == 0.0]
    pos = [k for k, v in scored.items() if v["max_pp"] > 0.0]
    j2_max_code = max(scored, key=lambda k: scored[k]["max_pp"]) if scored else None
    res["C_J2"] = {
        "per_stock": j2,
        "n_scored": len(scored),
        "n_zero": len(zero),
        "n_positive": len(pos),
        "zero_list": sorted(zero),
        "positive_list": sorted(pos),
        "max_code": j2_max_code,
        "max_pp": scored[j2_max_code]["max_pp"] if j2_max_code else None,
        "top3": sorted(((v["max_pp"], k) for k, v in scored.items()), reverse=True)[:5],
        "ge_0p15": sorted(k for k, v in scored.items() if v["max_pp"] >= 0.15),
        "ge_0p20": sorted(k for k, v in scored.items() if v["max_pp"] >= 0.20),
        "le_0p1": sorted(k for k, v in scored.items() if v["max_pp"] <= 0.1),
    }

    # ---- D: sh.600006 2025-07-17 ----
    code = "sh.600006"
    d606 = "2025-07-17"
    local_rows = [x for x in aux["all_cat1"].get(code, []) if x[0].startswith("2025-07")]
    seq606 = conn.execute(
        "SELECT trade_date, close, adj_factor FROM stock_daily WHERE code=? "
        "AND trade_date BETWEEN '2025-07-14' AND '2025-07-21' ORDER BY trade_date",
        (code,)).fetchall()
    p_prev = prev_close[code].get(d606)
    params_606 = None
    for dd, pp in aux["all_cat1"].get(code, []):
        if dd == d606:
            params_606 = pp
    mt_606 = theory(params_606, p_prev) if params_606 else None
    # 也用本地 TDX 前收对照
    tdx_pv = None
    td_seq = sorted(tdx_close.get(code, {}))
    if d606 in tdx_close.get(code, {}) or True:
        for i, dd in enumerate(td_seq):
            if dd == d606 and i > 0:
                tdx_pv = tdx_close[code][td_seq[i - 1]]
    mt_606_tdx = theory(params_606, tdx_pv) if (params_606 and tdx_pv) else None
    # 库内跳变
    jumps_606 = {d: j for d, j in jump.get(code, {}).items()
                 if "2025-07-01" <= d <= "2025-07-31"}
    res["D_600006"] = {
        "code": code, "date": d606,
        "local_cat1_july2025": local_rows,
        "params": params_606,
        "db_seq": seq606,
        "prev_close_lib": p_prev,
        "prev_close_tdx": tdx_pv,
        "m_theory_libprev": mt_606,
        "m_theory_tdxprev": mt_606_tdx,
        "m_theory_x100": (mt_606_tdx * 100) if mt_606_tdx else None,
        "db_jumps_july": jumps_606,
        "factor_constant": len({r[2] for r in seq606}) == 1 if seq606 else None,
        "in_window": WIN_START <= d606 <= WIN_END,
        "asof_ok": d606 <= ASOF,
        "in_list18": code in LIST18,
        "in_jumped": code in jumped_codes,
    }

    # ---- E: 窗口事件参数构成（18 票范围内）----
    pure_cash = sg_pos = pg_pos = both = 0
    for code in LIST18:
        for d, (h, sg, pg, pj) in ev.get(code, {}).items():
            if sg > 0 and pg > 0:
                both += 1
            elif sg > 0:
                sg_pos += 1
            elif pg > 0:
                pg_pos += 1
            else:
                pure_cash += 1
    res["E_branch"] = {"pure_cash": pure_cash, "sg_only": sg_pos,
                       "pg_only": pg_pos, "sg_and_pg": both,
                       "total": pure_cash + sg_pos + pg_pos + both}

    # ---- 库状态 ----
    st = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    nn = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone()[0]
    ncodes = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE adj_factor IS NOT NULL"
    ).fetchone()[0]
    res["F_db_state"] = {"stock_daily_rows": st, "non_null_adj": nn,
                         "codes_with_adj": ncodes,
                         "total_tables": conn.execute(
                             "SELECT COUNT(*) FROM sqlite_master WHERE type='table' "
                             "AND name NOT LIKE 'sqlite_%'").fetchone()[0]}

    conn.close()

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    print("WROTE %s" % OUT, flush=True)
    print(json.dumps({k: res[k] for k in
                      ["A_market_split", "B_J1", "C_J2", "D_600006", "E_branch",
                       "F_db_state"] if k in res},
                     ensure_ascii=False, indent=1, default=str), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
