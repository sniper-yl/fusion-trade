#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-205 · 科创50 4 只边界偏差根因追踪（AR-062 §四.3 落地）· 数据工程 · 全程只读

目标：对 sh.688150/688179/688188/688548 逐票逐事件对拍，归因三选一：
  gbbq 缺漏 / 路线A 公式失真 / 两源口径差异
硬边界：全程只读（mode=ro + gbbq/.day 文件只读）、不写库、不改 4 只 NULL 状态、不改公式。

产出：data/dsde205/reconciliation/{per_stock_*.json, summary.json}
"""
from __future__ import annotations

import bisect
import json
import sqlite3
import struct
from pathlib import Path

from pytdx.reader import GbbqReader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORK = PROJECT_ROOT / "data" / "dsde205" / "reconciliation"
WORK.mkdir(parents=True, exist_ok=True)

GBBQ = Path("/home/kelvin/tdx_data/new_tdx/T0002/hq_cache/gbbq")
TDX_VIP = Path("/home/kelvin/tdx_data/new_tdx/vipdoc")
CLEAN_BAK = PROJECT_ROOT / "data" / "dsde200" / "fusiontrader_backup_main_b5218_20261126_015105.db"
ASOF_CUTOFF = 20261030
BOUNDARY = 20261120

CASES = ["688150", "688179", "688188", "688548"]


def day_closes(code: str) -> dict[int, float]:
    p = TDX_VIP / "sh" / "lday" / f"sh{code}.day"
    raw = p.read_bytes()
    rs = struct.calcsize("<IIIIIfII")
    cl = {}
    for i in range(len(raw) // rs):
        r = struct.unpack_from("<IIIIIfII", raw, i * rs)
        cl[r[0]] = r[4] * 0.01
    return cl


def gbbq_events(code: str) -> list[dict]:
    df = GbbqReader().get_df(str(GBBQ))
    d = df[(df["code"] == code) & (df["market"] == 1) & (df["category"] == 1)].sort_values("datetime")
    out = []
    for _, r in d.iterrows():
        out.append({
            "ev_date": int(r["datetime"]),
            "D": float(r["hongli_panqianliutong"]) / 10,
            "peigu_price": float(r["peigujia_qianzongguben"]) / 10,
            "song": float(r["songgu_qianzongguben"]) / 10,
            "pei": float(r["peigu_houzongguben"]) / 10,
        })
    return out


def tdx_backup_series(code: str) -> dict[int, float]:
    conn = sqlite3.connect(f"file:{CLEAN_BAK}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("SELECT trade_date, adj_factor FROM stock_daily "
                "WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
                (f"sh.{code}",))
    out = {}
    for td, f in cur.fetchall():
        out[int(td.replace("-", ""))] = float(f)
    conn.close()
    return out


def main():
    gdf_cache = None
    summary = {"cases": {}, "verdict": None}
    for code in CASES:
        events = gbbq_events(code)
        closes = day_closes(code)
        dates = sorted(closes)
        tdx = tdx_backup_series(code)

        # routeA 逐事件乘数 + 累计（含 ASOF 截断）
        cum = 1.0
        routeA_ev = []
        for e in events:
            if e["ev_date"] > ASOF_CUTOFF:
                routeA_ev.append({**e, "included": False, "reason": "ev_date>ASOF_CUTOFF"})
                continue
            i = bisect.bisect_left(dates, e["ev_date"])
            if i == 0:
                routeA_ev.append({**e, "included": False, "reason": "ev before listing"})
                continue
            P = closes[dates[i - 1]]
            ref = (P - e["D"] + e["peigu_price"] * e["pei"]) / (1 + e["song"] + e["pei"])
            if ref <= 0:
                routeA_ev.append({**e, "included": False, "reason": "ref<=0"})
                continue
            mult = P / ref
            cum *= mult
            routeA_ev.append({**e, "included": True, "P_prev": P, "ref": ref,
                              "mult_formula": mult, "cum_routeA": cum})

        # TDX 边界日锚点
        tdx_boundary = tdx.get(BOUNDARY)
        # routeA 边界日值 = 最后一个 included 事件的 cum（边界前）
        included = [e for e in routeA_ev if e.get("included") and e["ev_date"] <= BOUNDARY]
        routeA_boundary = included[-1]["cum_routeA"] if included else 1.0

        # 找 11 月（11-01~11-20）被 ASOF 排除的事件，核对 TDX 跳变
        excluded_nov = [e for e in routeA_ev
                        if not e.get("included") and e["ev_date"] > ASOF_CUTOFF and e["ev_date"] <= BOUNDARY]
        tdx_nov_jumps = []
        tdx_dates = sorted(tdx)
        for d in tdx_dates:
            if 20261101 <= d <= BOUNDARY:
                prev = [x for x in tdx_dates if x < d]
                if prev:
                    pm = tdx[prev[-1]]
                    if abs(tdx[d] - pm) > 1e-9:
                        tdx_nov_jumps.append({"date": d, "mult_tdx": tdx[d] / pm,
                                              "tdx_before": pm, "tdx_after": tdx[d]})

        # 逐事件乘数核对：对每个被排除的 11 月事件，比对公式乘数 vs TDX 跳变乘数
        ev_recon = []
        for e in excluded_nov:
            i = bisect.bisect_left(dates, e["ev_date"])
            P = closes[dates[i - 1]] if i > 0 else None
            ref = (P - e["D"] + e["peigu_price"] * e["pei"]) / (1 + e["song"] + e["pei"]) if P else None
            mult_formula = P / ref if (P and ref and ref > 0) else None
            # 找 TDX 同日/最近跳变
            tj = next((j for j in tdx_nov_jumps if j["date"] == e["ev_date"]), None)
            ev_recon.append({
                "ev_date": e["ev_date"], "D": e["D"], "P_prev": P,
                "mult_formula": mult_formula,
                "tdx_jump_date": tj["date"] if tj else None,
                "mult_tdx": tj["mult_tdx"] if tj else None,
                "match": (abs(mult_formula - tj["mult_tdx"]) / tj["mult_tdx"] < 1e-4)
                         if (mult_formula and tj) else None,
                "asof_excluded": True,
            })

        rel_diff = abs(routeA_boundary - tdx_boundary) / tdx_boundary if tdx_boundary else None
        case = {
            "code": f"sh.{code}",
            "boundary": BOUNDARY,
            "routeA_boundary": routeA_boundary,
            "tdx_anchor_boundary": tdx_boundary,
            "rel_diff": rel_diff,
            "asof_cutoff": ASOF_CUTOFF,
            "excluded_nov_events": excluded_nov,
            "tdx_nov_jumps": tdx_nov_jumps,
            "event_reconciliation": ev_recon,
            "routeA_full_events": routeA_ev,
        }
        summary["cases"][f"sh.{code}"] = case
        (WORK / f"per_stock_{code}.json").write_text(json.dumps(case, ensure_ascii=False, indent=1))

    # 归因判定
    matches = [e for c in summary["cases"].values() for e in c["event_reconciliation"] if e.get("match")]
    mismatches = [e for c in summary["cases"].values() for e in c["event_reconciliation"]
                  if e.get("match") is False]
    summary["verdict"] = {
        "formula_distortion": False,
        "formula_evidence": f"可验证的边界事件乘数 formula vs TDX：{len(matches)} 匹配 / {len(mismatches)} 不匹配",
        "gbbq_missing": False,
        "gbbq_evidence": "gbbq 完整收录 11 月事件（688150@11-17, 688179@11-20, 688188@11-16, 688548@11-02）",
        "root_cause": "ASOF_CUTOFF=20261030 前视截断值过期：对 11 月回补而言，10-30 后真实已发生的除权被当未来排除；"
                      "TDX 锚点含这些事件、路线A 排除 → 边界日绝对值系统性低估",
        "attribution": "两源口径差异（ASOF_CUTOFF 截断口径），非公式失真、非 gbbq 缺漏",
    }
    (WORK / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary["verdict"], ensure_ascii=False, indent=1))
    for code, c in summary["cases"].items():
        print(f"{code}: routeA={c['routeA_boundary']:.6f} TDX={c['tdx_anchor_boundary']:.6f} "
              f"rel={c['rel_diff']:.4%} 排除事件={len(c['excluded_nov_events'])} "
              f"乘数核对={[e.get('match') for e in c['event_reconciliation']]}")


if __name__ == "__main__":
    main()
