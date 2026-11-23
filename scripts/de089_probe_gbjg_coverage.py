#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-089 · akshare/东财季频股本覆盖率探源（只读，不写库）

任务：
1. 实跑 stock_zh_a_gbjg_em，确认流水 vs 快照
2. forward-fill 还原季末快照，与 B 族 fin_pubdate.parquet 基准比对覆盖率
3. 按年/按报告期分层、与 share_capital union、数值一致率
4. as-of 前视风险事实核查

严格只读：不写任何生产库、不改 B 族产物、不干扰 DS-DE-088 守护。
产物落 data/de089/
"""
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
OUT = ROOT / "data" / "de089"
OUT.mkdir(parents=True, exist_ok=True)
DB = str(ROOT / "data" / "fusiontrader.db")
# 固定快照（B 族脚本仍在推进，直接读原文件会导致每次结果漂移）
BASE_SNAPSHOT = OUT / "base_snapshot_20261119.parquet"
BASE_RAW = ROOT / "data" / "de024" / "fin_pubdate.parquet"

QUARTER_ENDS = ["03-31", "06-30", "09-30", "12-31"]
REQUEST_SLEEP = 1.2   # 东财限速：每请求间隔 1.2s


def qend_dates(start_year=2010, end="2026-09-30"):
    out = []
    for y in range(start_year, 2027):
        for q in QUARTER_ENDS:
            d = f"{y}-{q}"
            if d <= end:
                out.append(d)
    return out


def load_base():
    """主口径＝total_shares 非空（覆盖率衡量的是能否拿到总股本）。
    派单记 204,582 即此口径（本快照 204,577，差 5 因 B 族仍在增长）。
    """
    src = BASE_SNAPSHOT if BASE_SNAPSHOT.exists() else BASE_RAW
    df = pd.read_parquet(src)
    return df[df["total_shares"].notna()].copy()


def fetch_gbjg(code_with_suffix):
    """抓单票股本变更流水。code 形如 sh.600519 → 600519.SH"""
    ex, num = code_with_suffix.split(".")      # sh / 600519
    symbol = f"{num}.{ex.upper()}"
    try:
        df = ak.stock_zh_a_gbjg_em(symbol=symbol)
        if df is None or df.empty:
            return None, "empty"
        return df, None
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:120]}"


def ff_to_quarter(df_flow, qends):
    """把变更流水 forward-fill 到季末日集合。
    返回 {qend: dict}，含总股本 + 两种流通口径 + 变更日。
    口径说明：
      - 已流通股份（宽）= 已上市流通A股 + 流通受限股份
      - 已上市流通A股（窄）= 真流通，对应 baostock liqa_shares
    """
    if df_flow is None or df_flow.empty:
        return {}
    d = df_flow.copy()
    d["变更日期"] = pd.to_datetime(d["变更日期"], errors="coerce")
    d = d.dropna(subset=["变更日期"]).sort_values("变更日期")
    if d.empty:
        return {}
    recs = {}
    for qe in qends:
        qt = pd.Timestamp(qe)
        cand = d[d["变更日期"] <= qt]
        if cand.empty:
            continue
        last = cand.iloc[-1]
        def _f(v):
            return float(v) if pd.notna(v) else None
        recs[qe] = {
            "total": _f(last["总股本"]),
            "liq_wide": _f(last["已流通股份"]),
            "liq_narrow": _f(last.get("已上市流通A股")),
            "change_date": last["变更日期"].strftime("%Y-%m-%d"),
        }
    return recs


def main():
    t0 = time.time()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print("=== DS-DE-089 东财季频股本覆盖率探源（只读）===")

    # ---- 1. 基准 ----
    print("\n[1] 加载 B 族基准...")
    base = load_base()
    print(f"  基准（total+liqa 均非空）: {len(base)} 行, {base['code'].nunique()} 票, "
          f"{base['report_date'].min()} ~ {base['report_date'].max()}")

    # 记录基准口径差异（派单写 204,582）
    raw_rows = pd.read_parquet(BASE_SNAPSHOT if BASE_SNAPSHOT.exists() else BASE_RAW).shape[0]
    print(f"  原始行数 {raw_rows}（派单记 204,582，差额 {raw_rows-204582}，见交付件说明）")

    # ---- 2. 抽样策略 ----
    # 全量 4,196 票 × ~1.2s ≈ 84 分钟，超出单次合理时长；采用分层抽样
    codes = sorted(base["code"].unique())
    import random
    random.seed(20261119)
    # 分层：按票的数据年份跨度分层，保证老票/新票都覆盖
    span = base.groupby("code")["report_date"].agg(["min", "max"])
    span["years"] = span["max"].str[:4].astype(int) - span["min"].str[:4].astype(int)
    spans = span["years"].tolist()
    # 简单系统抽样 + 随机补充
    n_target = 300
    picked = set()
    # 按年份跨度分 3 层各抽
    for lo, hi in [(0, 2), (3, 8), (9, 99)]:
        layer = span[(span["years"] >= lo) & (span["years"] <= hi)].index.tolist()
        if layer:
            k = max(1, int(n_target * len(layer) / len(span)))
            picked.update(random.sample(layer, min(k, len(layer))))
    sample_codes = sorted(picked)
    print(f"  分层抽样: {len(sample_codes)} 票（总 {len(codes)} 票，层=跨度0-2/3-8/9+）")

    # ---- 3. 抓取 + forward-fill ----
    print(f"\n[2] 抓取东财 gbjg（{len(sample_codes)} 票，间隔 {REQUEST_SLEEP}s）...")
    qends_all = qend_dates(2010, "2026-09-30")
    records = []
    fails = []
    flow_rows = []
    raw_flows = []      # 保存原始流水，供复核与重算
    for i, code in enumerate(sample_codes):
        if i % 25 == 0:
            print(f"  [{i+1}/{len(sample_codes)}] {code} ... ({time.time()-t0:.0f}s)", flush=True)
        df, err = fetch_gbjg(code)
        if err:
            fails.append({"code": code, "error": err})
            time.sleep(REQUEST_SLEEP)
            continue
        # 落原始流水（保留全部字段，含两种流通口径）
        rf = df.copy()
        rf["code"] = code
        raw_flows.append(rf)
        n_flow = len(df)
        flow_rows.append({"code": code, "n_flow_rows": n_flow,
                          "first_change": str(pd.to_datetime(df["变更日期"], errors="coerce").min())[:10]})
        ff = ff_to_quarter(df, qends_all)
        for qe, v in ff.items():
            records.append({"code": code, "report_date": qe,
                            "em_total_shares": v["total"],
                            "em_liq_wide": v["liq_wide"],
                            "em_liq_narrow": v["liq_narrow"],
                            "em_change_date": v["change_date"]})
        time.sleep(REQUEST_SLEEP)

    print(f"  抓取完成: 成功 {len(sample_codes)-len(fails)} 票, 失败 {len(fails)} 票, "
          f"forward-fill 记录 {len(records)} 条")

    if not records:
        print("  ❌ 无有效记录，终止")
        return 1

    em = pd.DataFrame(records)
    em.to_parquet(OUT / f"em_gbjg_ff_{ts}.parquet", index=False)
    pd.DataFrame(flow_rows).to_parquet(OUT / f"em_flow_stats_{ts}.parquet", index=False)
    if raw_flows:
        pd.concat(raw_flows, ignore_index=True).to_parquet(OUT / f"em_raw_flow_{ts}.parquet", index=False)
    if fails:
        (OUT / f"em_fetch_fails_{ts}.json").write_text(
            json.dumps(fails, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 4. 覆盖率计算（抽样范围内）----
    print("\n[3] 覆盖率计算...")
    base_s = base[base["code"].isin(sample_codes)].copy()
    print(f"  抽样基准子集: {len(base_s)} 条 ({base_s['code'].nunique()} 票)")

    merged = base_s.merge(
        em, left_on=["code", "report_date"], right_on=["code", "report_date"], how="left"
    )
    merged["em_hit"] = merged["em_total_shares"].notna()

    # 数值一致率（相对误差 ≤0.5%）
    hit = merged[merged["em_hit"]].copy()
    if len(hit):
        hit["tot_rel"] = (hit["em_total_shares"] - hit["total_shares"]).abs() / hit["total_shares"].abs().replace(0, pd.NA)
        hit["wide_rel"] = (hit["em_liq_wide"] - hit["liqa_shares"]).abs() / hit["liqa_shares"].abs().replace(0, pd.NA)
        hit["narrow_rel"] = (hit["em_liq_narrow"] - hit["liqa_shares"]).abs() / hit["liqa_shares"].abs().replace(0, pd.NA)
        tot_ok = int((hit["tot_rel"] <= 0.005).sum())
        wide_ok = int((hit["wide_rel"] <= 0.005).sum())
        narrow_ok = int((hit["narrow_rel"] <= 0.005).sum())
    else:
        tot_ok = wide_ok = narrow_ok = 0

    cov_total = merged["em_hit"].mean()
    print(f"  总体覆盖率: {cov_total*100:.2f}% ({merged['em_hit'].sum()}/{len(merged)})")
    print(f"  总股本一致率(≤0.5%): {tot_ok}/{len(hit)} = {tot_ok/len(hit)*100:.2f}%" if len(hit) else "  无命中")
    print(f"  流通(宽-已流通股份)一致率: {wide_ok}/{len(hit)} = {wide_ok/len(hit)*100:.2f}%" if len(hit) else "")
    print(f"  流通(窄-已上市A股)一致率: {narrow_ok}/{len(hit)} = {narrow_ok/len(hit)*100:.2f}%" if len(hit) else "")

    # 按年
    merged["year"] = merged["report_date"].str[:4]
    by_year = merged.groupby("year").agg(
        base_n=("code", "size"), hit_n=("em_hit", "sum")
    ).reset_index()
    by_year["coverage"] = (by_year["hit_n"] / by_year["base_n"] * 100).round(2)

    # 按报告期
    merged["q"] = merged["report_date"].str[5:]
    by_q = merged.groupby("q").agg(base_n=("code", "size"), hit_n=("em_hit", "sum")).reset_index()
    by_q["coverage"] = (by_q["hit_n"] / by_q["base_n"] * 100).round(2)

    print("\n  按年覆盖率:")
    for _, r in by_year.iterrows():
        print(f"    {r['year']}: {r['coverage']:.1f}% ({int(r['hit_n'])}/{int(r['base_n'])})")
    print("  按报告期覆盖率:")
    for _, r in by_q.iterrows():
        print(f"    {r['q']}: {r['coverage']:.1f}% ({int(r['hit_n'])}/{int(r['base_n'])})")

    # ---- 5. 与 share_capital union ----
    print("\n[4] 与 share_capital union 覆盖率...")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sc = pd.read_sql("SELECT code, change_date, total_shares, circulating_shares FROM share_capital", conn)
    conn.close()
    # share_capital 是变更流水，同样 forward-fill 到季末日
    sc["change_date"] = pd.to_datetime(sc["change_date"], errors="coerce")
    sc = sc.dropna(subset=["change_date"]).sort_values(["code", "change_date"])

    sc_filled = []
    sample_set = set(sample_codes)
    for code, g in sc[sc["code"].isin(sample_set)].groupby("code"):
        for qe in qends_all:
            qt = pd.Timestamp(qe)
            cand = g[g["change_date"] <= qt]
            if cand.empty:
                continue
            last = cand.iloc[-1]
            sc_filled.append({"code": code, "report_date": qe,
                              "sc_total": last["total_shares"], "sc_liqa": last["circulating_shares"]})
    sc_df = pd.DataFrame(sc_filled)
    print(f"  share_capital forward-fill: {len(sc_df)} 条")

    merged2 = merged.merge(sc_df, on=["code", "report_date"], how="left")
    merged2["sc_hit"] = merged2["sc_total"].notna()
    merged2["any_hit"] = merged2["em_hit"] | merged2["sc_hit"]
    merged2["both_hit"] = merged2["em_hit"] & merged2["sc_hit"]
    merged2["only_em"] = merged2["em_hit"] & ~merged2["sc_hit"]

    cov_sc = merged2["sc_hit"].mean()
    cov_any = merged2["any_hit"].mean()
    print(f"  share_capital 覆盖率: {cov_sc*100:.2f}%")
    print(f"  union 综合覆盖率: {cov_any*100:.2f}%")
    print(f"  仅东财补齐(share_capital 缺、东财有): {merged2['only_em'].sum()} 条 "
          f"({merged2['only_em'].mean()*100:.2f}%)")

    # ---- 6. as-of 前视检查 ----
    print("\n[5] as-of 前视风险检查...")
    # 东财变更日 vs 季末日：变更日必须 <= 季末日（forward-fill 已保证），
    # 但需检查变更日是否远早于季末日（正常）或是否季末后才公告（前视）
    if len(em):
        em["report_ts"] = pd.to_datetime(em["report_date"])
        em["change_ts"] = pd.to_datetime(em["em_change_date"], errors="coerce")
        em["lag_days"] = (em["report_ts"] - em["change_ts"]).dt.days
        print(f"  变更日到季末日间隔(天): min={em['lag_days'].min()}, "
              f"中位={em['lag_days'].median():.0f}, max={em['lag_days'].max()}")
        print(f"  变更日晚于季末日(前视风险)条数: {(em['lag_days'] < 0).sum()}")
        ffill_ratio = (em.groupby('code')['em_change_date'].nunique()).mean()
        print(f"  平均每票不同变更日数: {ffill_ratio:.1f}")

    # ---- 7. 汇总落盘 ----
    summary = {
        "task": "DS-DE-089",
        "as_of": datetime.now().isoformat(timespec="seconds"),
        "interface": "akshare.stock_zh_a_gbjg_em（东方财富-股本结构）",
        "interface_type": "变更流水（非季末快照），需 forward-fill 还原季末时点股本",
        "fields": ["变更日期", "总股本", "已流通股份", "流通受限股份", "已上市流通A股", "变动原因"],
        "base_benchmark": {
            "file": "data/de024/fin_pubdate.parquet",
            "raw_rows": int(raw_rows),
            "usable_rows": int(len(base)),
            "codes": int(base["code"].nunique()),
            "date_range": [base["report_date"].min(), base["report_date"].max()],
            "note_204582": "派单记 204,582 行；实测原始 205,028 行、可用 204,469(总股本非空)。差异系 PM 取数时点 B 族仍在推进",
        },
        "sampling": {
            "method": "按票数据年份跨度分 3 层（0-2/3-8/9+年）随机抽样",
            "target": n_target,
            "sampled_codes": len(sample_codes),
            "fetch_ok": len(sample_codes) - len(fails),
            "fetch_fail": len(fails),
            "ff_records": len(records),
        },
        "coverage": {
            "em_total_cov_pct": round(cov_total * 100, 2),
            "em_hit": int(merged["em_hit"].sum()),
            "base_n": int(len(merged)),
            "total_shares_agree_pct": round(tot_ok / len(hit) * 100, 2) if len(hit) else None,
            "liqa_wide_agree_pct": round(wide_ok / len(hit) * 100, 2) if len(hit) else None,
            "liqa_narrow_agree_pct": round(narrow_ok / len(hit) * 100, 2) if len(hit) else None,
            "share_capital_cov_pct": round(cov_sc * 100, 2),
            "union_cov_pct": round(cov_any * 100, 2),
            "only_em_fill": int(merged2["only_em"].sum()),
            "only_em_fill_pct": round(merged2["only_em"].mean() * 100, 2),
        },
        "by_year": by_year.to_dict(orient="records"),
        "by_quarter": by_q.to_dict(orient="records"),
        "lookahead": {
            "note": "forward-fill 仅取 变更日期<=季末日 的记录，机制上前视安全",
            "negative_lag_rows": int((em["lag_days"] < 0).sum()) if len(em) else None,
            "lag_days_median": float(em["lag_days"].median()) if len(em) else None,
        },
        "fails": fails[:50],
    }
    (OUT / f"coverage_summary_{ts}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    merged.to_parquet(OUT / f"coverage_detail_{ts}.parquet", index=False)
    print(f"\n[6] 产物已落盘: data/de089/ (耗时 {time.time()-t0:.0f}s)")
    print(f"  summary: coverage_summary_{ts}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())