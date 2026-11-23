# -*- coding: utf-8 -*-
"""SL-DE-117 · DA-CMN-02 复权因子自建（返工·修正版）
根因（19:5x 诊断）：此前遗漏除权参考价公式的现金红利价格比项。
完整公式（SL-211 §三项2）：
  除权参考价 ref = (前收盘 P − 现金红利 cash + 配股价×配股比) / (1 + 送股比 b + 转增比 cv + 配股比)
  单日复权因子 = P / ref = (1+b+cv+配股比) × P / (P − cash + 配股价×配股比)
  （本库无配股事件 → 配股项=0，已实测）
  ⇒ 因子 = (1+b+cv) × P/(P−cash)
验证（DS-DE-114 教训）：与 local_tdx adj_factor 同基准归一化比变化率 ratio_t=af_t/af_first。
前收盘 P：取 stock_daily 中 < ex_date 的最近交易日 close（除权日前一交易日收盘）。
"""
import sqlite3, json, os, bisect
from datetime import date, datetime

DB = "file:data/fusiontrader.db?mode=ro"
SAMPLES = [("sh.600519", "贵州茅台·分红"), ("sz.000157", "中联重科·高送"),
           ("sz.300376", "易事特·高转增")]
FLAG_THRESH = 0.005
STOP_THRESH = 0.05

def load_events(cur, code):
    ev = {}
    for ex, b, cv, cash in cur.execute(
        "SELECT ex_date,bonus_ratio,convert_ratio,cash_dividend_ratio FROM stock_xdxr_event "
        "WHERE code=? AND ex_date IS NOT NULL AND plan_status='实施分配'", (code,)):
        d = ev.setdefault(ex, {"b": 0.0, "cv": 0.0, "cash": 0.0})
        if b is not None: d["b"] += b / 10.0
        if cv is not None: d["cv"] += cv / 10.0
        if cash is not None: d["cash"] += cash / 10.0
    return ev

def pre_close(cur, code, ex):
    r = cur.execute("SELECT trade_date,close FROM stock_daily WHERE code=? AND trade_date<? "
                    "AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 1", (code, ex)).fetchone()
    return r

def build_self_factor(cur, code):
    """自算累积复权因子：各除权日 (1+b+cv)×P/(P−cash) 连乘"""
    ev = load_events(cur, code)
    if not ev: return {}, {}
    rows = cur.execute("SELECT trade_date,close FROM stock_daily WHERE code=? "
                       "AND close IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
    dates = [d for d, _ in rows]
    # 每个除权日：前收盘 P = < ex_date 最近交易日 close；因子在其后首个交易日生效
    single = {}  # 生效日 -> 单日因子
    detail = {}
    for ex, r in ev.items():
        pc = pre_close(cur, code, ex)
        if not pc: continue
        pd_, P = pc
        b, cv, cash = r["b"], r["cv"], r["cash"]
        denom_price = P - cash  # 配股项=0
        if denom_price <= 0: continue
        factor = (1 + b + cv) * P / denom_price
        i = bisect.bisect_right(dates, pd_)
        if i < len(dates):
            eff = dates[i]
            single[eff] = single.get(eff, 1.0) * factor
            detail[ex] = {"P": round(P, 4), "b": b, "cv": cv, "cash": cash,
                          "factor": round(factor, 8), "effective": eff}
    # 连乘
    cum, result = 1.0, {}
    for d, _ in rows:
        if d in single: cum *= single[d]
        result[d] = cum
    return result, detail

def main():
    con = sqlite3.connect(DB, uri=True); cur = con.cursor()
    out = {"samples": [], "summary": {}}
    all_ok = True
    for code, label in SAMPLES:
        self_fac, detail = build_self_factor(cur, code)
        if not self_fac:
            out["samples"].append({"code": code, "status": "NOT_RUN", "reason": "no events/preclose"})
            all_ok = False; continue
        tdx = dict(cur.execute("SELECT trade_date,adj_factor FROM stock_daily "
                               "WHERE code=? AND adj_factor IS NOT NULL", (code,)).fetchall())
        common = sorted(set(self_fac) & set(tdx))
        cfirst = common[0]
        sb, tb = self_fac[cfirst], tdx[cfirst]
        flagged, rels = [], []
        for d in common:
            if d == cfirst: continue
            sv, tv = self_fac[d] / sb, tdx[d] / tb
            if tv == 0: continue
            rel = abs(sv - tv) / abs(tv)
            rels.append(rel)
            if rel > FLAG_THRESH:
                flagged.append({"date": d, "self_ratio": round(sv, 6), "tdx_ratio": round(tv, 6),
                                "rel": round(rel, 6)})
        n = len(common) - 1
        flag_pct = len(flagged) / n if n else 1.0
        med = sorted(rels)[len(rels) // 2] if rels else None
        out["samples"].append({
            "code": code, "label": label, "status": "OK",
            "n_xdxr_events": len(detail), "n_common_days": len(common), "common_first": cfirst,
            "rel_median": round(med, 8) if med is not None else None,
            "rel_max": round(max(rels), 8) if rels else None,
            "n_flagged": len(flagged), "flag_pct": round(flag_pct, 6),
            "flagged_sample": sorted(flagged, key=lambda x: -x["rel"])[:8],
            "events_detail": detail,
        })
        if flag_pct > STOP_THRESH: all_ok = False
    out["summary"] = {"all_within_stop_thresh": all_ok, "stop_thresh": STOP_THRESH,
                      "flag_thresh": FLAG_THRESH,
                      "formula": "factor=(1+b+cv)×P/(P−cash); 配股项=0(本库无配股); 同基准归一化比变化率",
                      "root_cause_fixed": "此前遗漏现金红利价格比项 P/(P−cash)，仅算 (1+b+cv)"}
    con.close()
    os.makedirs("data/slde117", exist_ok=True)
    json.dump(out, open("data/slde117/prior3_check_v2.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    for s in out["samples"]:
        if s.get("status") == "OK":
            print(f"[{s['code']} {s['label']}] events={s['n_xdxr_events']} common={s['n_common_days']} "
                  f"rel_med={s['rel_median']} rel_max={s['rel_max']} flagged={s['n_flagged']}({s['flag_pct']:.2%})")
            for f in s["flagged_sample"][:3]:
                print(f"    flagged {f['date']} self={f['self_ratio']} tdx={f['tdx_ratio']} rel={f['rel']}")
        else:
            print(f"[{s['code']}] {s['status']}: {s.get('reason')}")
    print("ALL_WITHIN_5%:", out["summary"]["all_within_stop_thresh"])

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
