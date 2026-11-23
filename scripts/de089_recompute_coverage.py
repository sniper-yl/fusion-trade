#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-089 · 覆盖率重算（修正流通股本字段口径）

关键修正：
- 首轮用「已流通股份」字段对比 baostock liqa_shares，一致率仅 35.38%
- 查明：东财「已流通股份」=「已上市流通A股」+「流通受限股份」（宽口径，含限售）
  baostock liqa_shares 对应的是「已上市流通A股」（真流通口径）
- 本脚本用正确字段重算，证明首轮低一致率是字段误选而非数据质量问题

只读复用已落盘的 em_gbjg 原始流水（不重新抓取），重算两个口径并对比。
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
OUT = ROOT / "data" / "de089"
DB = str(ROOT / "data" / "fusiontrader.db")
BASE_SNAPSHOT = OUT / "base_snapshot_20261119.parquet"


def qend_dates(start_year=2010, end="2026-09-30"):
    out = []
    for y in range(start_year, 2027):
        for q in ["03-31", "06-30", "09-30", "12-31"]:
            d = f"{y}-{q}"
            if d <= end:
                out.append(d)
    return out


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print("=== DS-DE-089 覆盖率重算（修正流通字段口径）===")

    # 找最近一次的原始流水落盘
    flow_files = sorted(OUT.glob("em_raw_flow_*.parquet"))
    if not flow_files:
        print("未找到 em_raw_flow parquet，需重新抓取")
        return 1
    raw = pd.read_parquet(flow_files[-1])
    print(f"  原始流水: {flow_files[-1].name}, {len(raw)} 条, {raw['code'].nunique()} 票")
    print(f"  可用字段: {list(raw.columns)}")

    qends = qend_dates(2010, "2026-09-30")

    # forward-fill 两个口径
    recs = []
    for code, g in raw.groupby("code"):
        d = g.copy()
        d["变更日期"] = pd.to_datetime(d["变更日期"], errors="coerce")
        d = d.dropna(subset=["变更日期"]).sort_values("变更日期")
        if d.empty:
            continue
        for qe in qends:
            qt = pd.Timestamp(qe)
            cand = d[d["变更日期"] <= qt]
            if cand.empty:
                continue
            last = cand.iloc[-1]
            recs.append({
                "code": code, "report_date": qe,
                "em_total": last["总股本"] if pd.notna(last["总股本"]) else None,
                # 口径A（宽）：已流通股份 = 已上市流通A股 + 流通受限股份
                "em_liq_wide": last["已流通股份"] if pd.notna(last["已流通股份"]) else None,
                # 口径B（真流通）：已上市流通A股
                "em_liq_narrow": last["已上市流通A股"] if pd.notna(last.get("已上市流通A股")) else None,
                "em_change_date": last["变更日期"].strftime("%Y-%m-%d"),
            })
    em = pd.DataFrame(recs)
    print(f"  forward-fill: {len(em)} 条")

    # 基准
    base = pd.read_parquet(BASE_SNAPSHOT)
    base = base[base["total_shares"].notna()].copy()
    sample_codes = sorted(raw["code"].unique())
    bs = base[base["code"].isin(sample_codes)].copy()
    print(f"  基准子集: {len(bs)} 条 ({bs['code'].nunique()} 票)")

    m = bs.merge(em, on=["code", "report_date"], how="left")
    m["em_hit"] = m["em_total"].notna()
    hit = m[m["em_hit"]].copy()

    def agree(col, target, tol=0.005):
        s = hit.dropna(subset=[col, target])
        if s.empty:
            return None, 0
        rel = (s[col] - s[target]).abs() / s[target].abs().replace(0, pd.NA)
        return float((rel <= tol).mean()), len(s)

    tot_ok, tot_n = agree("em_total", "total_shares")
    wide_ok, wide_n = agree("em_liq_wide", "liqa_shares")
    narrow_ok, narrow_n = agree("em_liq_narrow", "liqa_shares")

    print(f"\n=== 结果 ===")
    print(f"  覆盖率: {m['em_hit'].mean()*100:.2f}% ({m['em_hit'].sum()}/{len(m)})")
    print(f"  总股本一致率(≤0.5%):        {tot_ok*100:.2f}% (n={tot_n})")
    print(f"  流通-宽口径[已流通股份]一致率: {wide_ok*100:.2f}% (n={wide_n}) ← 首轮误用此字段")
    print(f"  流通-窄口径[已上市流通A股]一致率: {narrow_ok*100:.2f}% (n={narrow_n}) ← 正确字段")

    # 分层
    m["year"] = m["report_date"].str[:4]
    by_year = m.groupby("year").agg(base_n=("code", "size"), hit_n=("em_hit", "sum")).reset_index()
    by_year["cov_pct"] = (by_year["hit_n"] / by_year["base_n"] * 100).round(2)
    m["q"] = m["report_date"].str[5:]
    by_q = m.groupby("q").agg(base_n=("code", "size"), hit_n=("em_hit", "sum")).reset_index()
    by_q["cov_pct"] = (by_q["hit_n"] / by_q["base_n"] * 100).round(2)

    # union with share_capital
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sc = pd.read_sql("SELECT code, change_date, total_shares, circulating_shares FROM share_capital", conn)
    conn.close()
    sc["change_date"] = pd.to_datetime(sc["change_date"], errors="coerce")
    sc = sc.dropna(subset=["change_date"]).sort_values(["code", "change_date"])
    sc_recs = []
    for code, g in sc[sc["code"].isin(sample_codes)].groupby("code"):
        for qe in qends:
            qt = pd.Timestamp(qe)
            cand = g[g["change_date"] <= qt]
            if cand.empty:
                continue
            last = cand.iloc[-1]
            sc_recs.append({"code": code, "report_date": qe,
                            "sc_total": last["total_shares"], "sc_liqa": last["circulating_shares"]})
    sc_df = pd.DataFrame(sc_recs)
    m2 = m.merge(sc_df, on=["code", "report_date"], how="left")
    m2["sc_hit"] = m2["sc_total"].notna()
    m2["any_hit"] = m2["em_hit"] | m2["sc_hit"]

    print(f"\n  share_capital 覆盖率: {m2['sc_hit'].mean()*100:.2f}%")
    print(f"  union 综合覆盖率: {m2['any_hit'].mean()*100:.2f}%")

    print(f"\n  按年覆盖率:")
    for _, r in by_year.iterrows():
        print(f"    {r['year']}: {r['cov_pct']:.1f}% ({int(r['hit_n'])}/{int(r['base_n'])})")
    print(f"  按报告期:")
    for _, r in by_q.iterrows():
        print(f"    {r['q']}: {r['cov_pct']:.1f}% ({int(r['hit_n'])}/{int(r['base_n'])})")

    # as-of
    m["report_ts"] = pd.to_datetime(m["report_date"])
    m["change_ts"] = pd.to_datetime(m["em_change_date"], errors="coerce")
    m["lag"] = (m["report_ts"] - m["change_ts"]).dt.days

    summary = {
        "task": "DS-DE-089",
        "as_of": datetime.now().isoformat(timespec="seconds"),
        "interface": "akshare.stock_zh_a_gbjg_em",
        "sampled_codes": len(sample_codes),
        "coverage_pct": round(m["em_hit"].mean() * 100, 2),
        "hit": int(m["em_hit"].sum()), "base_n": int(len(m)),
        "total_shares_agree_pct": round(tot_ok * 100, 2) if tot_ok is not None else None,
        "liqa_wide_agree_pct": round(wide_ok * 100, 2) if wide_ok is not None else None,
        "liqa_narrow_agree_pct": round(narrow_ok * 100, 2) if narrow_ok is not None else None,
        "field_note": "东财已流通股份=已上市流通A股+流通受限股份(宽口径)；baostock liqa_shares 对应已上市流通A股(窄口径)。首轮误用宽口径导致一致率仅35.38%",
        "share_capital_cov_pct": round(m2["sc_hit"].mean() * 100, 2),
        "union_cov_pct": round(m2["any_hit"].mean() * 100, 2),
        "by_year": by_year.to_dict(orient="records"),
        "by_quarter": by_q.to_dict(orient="records"),
        "lookahead_negative_lag": int((m["lag"] < 0).sum()),
        "lag_median_days": float(m["lag"].median()),
    }
    (OUT / f"coverage_final_{ts}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    m.to_parquet(OUT / f"coverage_final_detail_{ts}.parquet", index=False)
    print(f"\n  产物: coverage_final_{ts}.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())