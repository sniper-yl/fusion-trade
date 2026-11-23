# -*- coding: utf-8 -*-
"""SL-DE-118 · DA-CMN-06 流通市值自建（先验 3 只）
技术路线（SL-211 §三项1）：
  自算流通市值 = share_capital.circulating_shares(按 ≤trade_date 最近 change_date) × stock_daily.close
验证：与 daily_market_cap(东财) 对比，阈值 0.1%；flagged>5% 不得交付。
先验票：sz.002881 / sh.688237（SL-DE-116 已知差异票）+ sh.600519（正常票）。
"""
import sqlite3, json, os, bisect

DB = "file:data/fusiontrader.db?mode=ro"
PRIOR = [("sz.002881", "002881·已知差异18%"), ("sh.688237", "688237·已知差异0.3%"),
         ("sh.600519", "600519·正常票")]
FLAG = 0.001    # 0.1% 阈值
STOP = 0.05     # flagged 比例 >5% 停

def shares_at(sc_dates, sc_shares, d):
    """≤ d 最近 change_date 的 circulating_shares"""
    i = bisect.bisect_right(sc_dates, d) - 1
    if i < 0: return None
    return sc_shares[i]

def main():
    con = sqlite3.connect(DB, uri=True)
    cur = con.cursor()
    out = {"prior": []}
    for code, label in PRIOR:
        # share_capital 时点序列
        sc = cur.execute("SELECT change_date, circulating_shares FROM share_capital "
                         "WHERE code=? AND circulating_shares IS NOT NULL AND circulating_shares>0 "
                         "ORDER BY change_date", (code,)).fetchall()
        if not sc:
            out["prior"].append({"code": code, "status": "NOT_RUN", "reason": "no valid circulating_shares"}); continue
        sc_dates = [d for d, _ in sc]; sc_shares = [s for _, s in sc]
        # 逐交易日：自算市值 vs 东财
        rows = cur.execute(
            "SELECT d.trade_date, d.close, m.circulating_mv FROM stock_daily d "
            "JOIN daily_market_cap m ON m.code=d.code AND m.trade_date=d.trade_date "
            "WHERE d.code=? AND d.close IS NOT NULL AND d.close>0 AND m.circulating_mv IS NOT NULL AND m.circulating_mv>0 "
            "ORDER BY d.trade_date", (code,)).fetchall()
        if not rows:
            out["prior"].append({"code": code, "status": "NOT_RUN", "reason": "no join rows"}); continue
        flagged, rels, samples = [], [], []
        no_sc = 0
        for td, close, mv in rows:
            sh = shares_at(sc_dates, sc_shares, td)
            if sh is None:
                no_sc += 1; continue
            self_mv = sh * close
            rel = abs(self_mv - mv) / mv
            rels.append(rel)
            if rel > FLAG:
                flagged.append({"date": td, "self_mv": round(self_mv, 2), "em_mv": round(mv, 2),
                                "self_shares": sh, "em_implied_shares": round(mv / close, 2),
                                "rel": round(rel, 6)})
        n = len(rels)
        flag_pct = len(flagged) / n if n else 1.0
        med = sorted(rels)[n // 2] if n else None
        out["prior"].append({
            "code": code, "label": label, "status": "OK",
            "n_days": n, "n_no_share_at": no_sc,
            "rel_median": round(med, 6) if med is not None else None,
            "rel_max": round(max(rels), 6) if rels else None,
            "n_flagged": len(flagged), "flag_pct": round(flag_pct, 4),
            "top_flagged": sorted(flagged, key=lambda x: -x["rel"])[:6],
            "latest_sample": flagged[-1] if flagged else None,
        })
    out["summary"] = {"flag_thresh": FLAG, "stop_thresh": STOP,
                      "note": "自算=circulating_shares×close; 东财=daily_market_cap.circulating_mv; rel=|自算-东财|/东财"}
    con.close()
    os.makedirs("data/slde118", exist_ok=True)
    json.dump(out, open("data/slde118/prior3_check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for s in out["prior"]:
        if s.get("status") == "OK":
            print(f"[{s['code']} {s['label']}] days={s['n_days']} rel_med={s['rel_median']} rel_max={s['rel_max']} flagged={s['n_flagged']}({s['flag_pct']:.1%})")
            for f in s["top_flagged"][:3]:
                print(f"    {f['date']} self={f['self_mv']:.2e} em={f['em_mv']:.2e} rel={f['rel']} em_impl_shares={f['em_implied_shares']:.4g} self_shares={f['self_shares']:.4g}")
        else:
            print(f"[{s['code']}] {s['status']}: {s.get('reason')}")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
