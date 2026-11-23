# -*- coding: utf-8 -*-
"""SL-DE-117 · DA-CMN-02 复权因子自建（先验：3 只）
技术路线（SL-211 §三项2）：
  除权参考价 = (前收盘 − 现金红利 + 配股价×配股比) / (1 + 送股比 + 转增比 + 配股比)
  复权因子 = 各除权日 (前收盘 / 除权参考价) 连乘
验证（DS-DE-114 教训）：与 local_tdx adj_factor 同基准归一化后比变化率
  ratio_t = af_t / af_first，NOT 直接对拍绝对值。
口径：xdxr 比例字段按「每10股」→ /10；xdxr 无配股事件 → 配股项=0。
前收盘：取 stock_daily 中 ≤ ex_date 的最近交易日 close（ex_date 可能停牌无当日行情）。
"""
import sqlite3, json, os

DB = "file:data/fusiontrader.db?mode=ro"
SAMPLES = [("sh.600519", "贵州茅台·分红"), ("sz.000157", "中联重科·高送"),
           ("sz.300376", "易事特·高转增")]
FLAG_THRESH = 0.005   # flagged: |自算变化率 - tdx变化率| / tdx变化率 > 0.5%
STOP_THRESH = 0.05    # flagged 比例 > 5% 不得交付

def load_events(cur, code):
    """按 ex_date 聚合送股/转增/现金红利（同一 ex_date 多类合并）"""
    rows = cur.execute(
        "SELECT ex_date, event_type, bonus_ratio, convert_ratio, cash_dividend_ratio "
        "FROM stock_xdxr_event WHERE code=? AND ex_date IS NOT NULL AND plan_status='实施分配' "
        "ORDER BY ex_date", (code,)).fetchall()
    ev = {}
    for ex, et, bonus, conv, cash in rows:
        d = ev.setdefault(ex, {"bonus": 0.0, "conv": 0.0, "cash": 0.0})
        if bonus is not None: d["bonus"] += bonus / 10.0
        if conv is not None: d["conv"] += conv / 10.0
        if cash is not None: d["cash"] += cash / 10.0
    return ev  # ex_date -> ratios

def preclose(cur, code, ex):
    """≤ ex_date 最近交易日 close（前收盘）"""
    r = cur.execute(
        "SELECT trade_date, close FROM stock_daily WHERE code=? AND trade_date<=? "
        "AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 1", (code, ex)).fetchone()
    return r if r else (None, None)

def build_self_factor(cur, code):
    """自算累积复权因子（绝对值，未归一化），返回 {trade_date: cum_factor}"""
    ev = load_events(cur, code)
    if not ev: return {}, {}
    # 逐除权日算单日因子
    daily_factor = {}  # 除权生效后的首个交易日 -> 单日因子；用 ex_date 标记
    # 累积：遍历交易日，遇到除权日(用前收盘基准)乘因子
    # 实现：先把每个 ex_date 映射到"前收盘日"，因子在"前收盘日之后第一个交易日"生效
    ex_preclose = {}
    for ex in ev:
        pd_, pc = preclose(cur, code, ex)
        if pc is None: continue
        r = ev[ex]
        denom = 1 + r["bonus"] + r["conv"]  # 配股=0
        if denom <= 0: continue
        ref = (pc - r["cash"]) / denom  # 配股价×配股比=0
        if ref <= 0: continue
        ex_preclose[ex] = {"pre_date": pd_, "pre_close": pc, "ref": ref,
                           "factor": pc / ref, **r}
    # 累积到每个交易日
    cum = 1.0
    result = {}
    exset = {v["pre_date"]: k for k, v in ex_preclose.items()}  # pre_date -> ex_date
    # 因子在 pre_date 的下一个交易日生效（即除权日/复牌日）
    rows = cur.execute("SELECT trade_date, close FROM stock_daily WHERE code=? "
                       "AND close IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
    dates = [d for d, _ in rows]
    # 预计算每个 pre_date 之后的下一个交易日
    import bisect
    apply_at = {}  # trade_date -> 单日因子
    for ex, info in ex_preclose.items():
        pd_ = info["pre_date"]
        i = bisect.bisect_right(dates, pd_)
        if i < len(dates):
            apply_at[dates[i]] = apply_at.get(dates[i], 1.0) * info["factor"]
    for d, _ in rows:
        if d in apply_at:
            cum *= apply_at[d]
        result[d] = cum
    return result, ex_preclose

def build_tdx_ratio(cur, code, common_dates):
    """local_tdx adj_factor 同基准归一化变化率"""
    af = dict(cur.execute("SELECT trade_date, adj_factor FROM stock_daily "
                          "WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall())
    if not af: return {}, None
    base = next((af[d] for d in common_dates if d in af), None)
    if base is None or base == 0: return {}, None
    return {d: af[d] / base for d in common_dates if d in af}, af

def main():
    con = sqlite3.connect(DB, uri=True)
    cur = con.cursor()
    out = {"samples": [], "summary": {}}
    all_ok = True
    for code, label in SAMPLES:
        self_fac, ex_info = build_self_factor(cur, code)
        if not self_fac:
            out["samples"].append({"code": code, "label": label, "status": "NOT_RUN",
                                   "reason": "no xdxr events / no preclose"}); all_ok = False; continue
        # 共同日期 = 自算因子日期 ∩ tdx 有 adj_factor 日期
        tdx_af = dict(cur.execute("SELECT trade_date, adj_factor FROM stock_daily "
                                  "WHERE code=? AND adj_factor IS NOT NULL", (code,)).fetchall())
        common = sorted(set(self_fac) & set(tdx_af))
        if len(common) < 2:
            out["samples"].append({"code": code, "status": "NOT_RUN", "reason": "common<2"}); all_ok = False; continue
        # 同基准归一化（共同首日）
        cfirst = common[0]
        self_base = self_fac[cfirst]
        tdx_base = tdx_af[cfirst]
        if self_base == 0 or tdx_base == 0:
            out["samples"].append({"code": code, "status": "NOT_RUN", "reason": "zero base"}); all_ok = False; continue
        self_ratio = {d: self_fac[d] / self_base for d in common}
        tdx_ratio = {d: tdx_af[d] / tdx_base for d in common}
        # 逐日比变化率
        flagged, rels = [], []
        for d in common:
            if cfirst == d: continue  # 基准日变化率=0 跳过
            sv, tv = self_ratio[d], tdx_ratio[d]
            if tv == 0: continue
            rel = abs(sv - tv) / abs(tv)
            rels.append(rel)
            if rel > FLAG_THRESH:
                flagged.append({"date": d, "self_ratio": round(sv, 6), "tdx_ratio": round(tv, 6),
                                "rel": round(rel, 6)})
        flag_pct = len(flagged) / max(1, len(common) - 1)
        med = sorted(rels)[len(rels)//2] if rels else None
        out["samples"].append({
            "code": code, "label": label, "status": "OK",
            "n_xdxr_events": len(ex_info), "n_common_days": len(common),
            "common_first": cfirst,
            "rel_median": round(med, 6) if med is not None else None,
            "rel_max": round(max(rels), 6) if rels else None,
            "n_flagged": len(flagged), "flag_pct": round(flag_pct, 4),
            "flagged_sample": sorted(flagged, key=lambda x: -x["rel"])[:8],
            "events_detail": {ex: {k: round(v, 6) for k, v in info.items() if k != "pre_date"}
                              for ex, info in list(ex_info.items())},
        })
        if flag_pct > STOP_THRESH: all_ok = False
    out["summary"] = {"all_within_stop_thresh": all_ok, "stop_thresh": STOP_THRESH,
                      "flag_thresh": FLAG_THRESH,
                      "note": "自算=xdxr事件连乘; tdx=local_tdx adj_factor; 同基准归一化比变化率; 配股项=0(本库无配股事件)"}
    con.close()
    os.makedirs("data/slde117", exist_ok=True)
    with open("data/slde117/prior3_check.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    # 控制台摘要
    for s in out["samples"]:
        if s.get("status") == "OK":
            print(f"[{s['code']} {s['label']}] events={s['n_xdxr_events']} common={s['n_common_days']} "
                  f"rel_med={s['rel_median']} rel_max={s['rel_max']} flagged={s['n_flagged']}({s['flag_pct']:.1%})")
            for fg in s["flagged_sample"][:3]:
                print(f"    flagged {fg['date']} self={fg['self_ratio']} tdx={fg['tdx_ratio']} rel={fg['rel']}")
        else:
            print(f"[{s['code']}] {s['status']}: {s.get('reason')}")
    print("ALL_WITHIN:", out["summary"]["all_within_stop_thresh"])

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
