#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-070 · ③ 行业内相对强弱（幸存者偏差修正）：universe_snapshot + stock_meta + stock_industry

口径（派单 SL-DE-070 §二 ③）：
  截面（含退市票） = universe_snapshot included=1（当期成分池） ∪ 退市票（stock_meta.out_date 非空，且 ipo≤T<out_date）
                     —— 修正幸存者偏差：退市票在退市前的各期截面中纳入排名
  20d 收益        = close(T) / close(T 往前 20 个交易日) - 1（stock_daily）
  rank_pct        = 申万一级行业内 ret_20d 排名百分位（0~1，rank(pct=True)，基于全量截面含退市票）
  zscore          = (ret - mean) / std，std<1e-6 设 0
  universe_flag   = 'delisted'（退市票：out_date 非空）/ 'current'（至今在市）/ 'all'（并集=全截面）
  industry_code   = 申万一级行业名（sw_l1_name，申万 2021 官方 XLS；一级代码方案源未显式给出 → 用一级名称作
                    分组标识，避免臆造代码方案；sw_code 6 位官方代码作为 industry_code_sw 携带供二级复核）
  as_of           = trade_date（= 截面 rebalance_date；≤ trade_date 合规）

行业源（修正）：本地 sw_industry_hist.parquet（de025 抓取的申万官方 StockClassifyUse_stock.xls，12,933 行/5,937 票，
  含 337/338 退市票；entry_date 记录重分类历史 → 按截面日 T 取 max(entry_date)≤T 的行业，得行业在 T 时的归属）。
  替代 stock_industry（2026-11-11 当前快照，退市票 0 覆盖），两者一级名称分组一致。

口径局限（登记）：
  1. 申万 2021 版分类对 2021-07-30 之前日期为追溯应用（2021 版代码体系回填历史），一级名称跨版本基本稳定
     → 一级分组口径受影响小；四级/版本分段映射（2014/2021 官方不同 XLS）未做，登记 L23 前视局限。
  2. 1 只退市票（sh.600849）无申万映射 → 无法分组排名，登记。
  3. 数据源：universe_snapshot + stock_meta + sw_industry_hist + stock_daily 均本地，事实型单源
     → 单源可入（来源标记 + 抽查，PM-088 / 派单 §三 ③ 事实型单源条款）。
  4. universe_snapshot 有效起点 2010-02-26（st_unknown 全在首期）；20d 收益需 ≥20 个前序交易日。

用法：python scripts/de070_industry_strength.py
输出：data/_tmp/b族补数_YYYYMMDD/industry_relative_strength.parquet + verify_industry_strength.json
"""
import os, sys, json, sqlite3
import pandas as pd
import numpy as np
from datetime import datetime

ROOT = r"D:\文档\WorkBuddy\FusionTrader"
STAMP = datetime.now().strftime("%Y%m%d")
OUTDIR = os.path.join(ROOT, "data", "_tmp", f"b族补数_{STAMP}")
os.makedirs(OUTDIR, exist_ok=True)
DB = os.path.join(ROOT, "data", "fusiontrader.db")


def main():
    con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    cur = con.cursor()

    # 1. 成分池：每期 included=1 集合
    pool = {}  # rebalance_date -> set(code)
    for rd, code in cur.execute("SELECT rebalance_date, code FROM universe_snapshot WHERE included=1"):
        pool.setdefault(rd, set()).add(code)
    periods = sorted(pool.keys())
    print(f"成分池期数: {len(periods)} ({periods[0]} ~ {periods[-1]})")

    # 2. 股票基础：ipo_date / out_date
    meta = {}  # code -> (ipo, out)
    for code, ipo, out in cur.execute("SELECT code, ipo_date, out_date FROM stock_meta"):
        meta[code] = (ipo, out)

    # 3. 行业映射（申万官方历史 XLS，含退市票；entry_date 记录重分类）
    hist = pd.read_parquet(os.path.join(ROOT, "data", "tdx_parsed", "C_industry", "sw_industry_hist.parquet"))
    hist = hist[["stock_code", "entry_date", "sw_code", "sw_l1_name", "sw_l2_name"]].copy()
    hist["entry_date"] = pd.to_datetime(hist["entry_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    hist = hist.sort_values(["stock_code", "entry_date"])
    # stock_code -> [(entry_date, sw_code, sw_l1_name, sw_l2_name)] 按 entry_date 升序
    ind_hist = {}
    for r in hist.itertuples(index=False):
        ind_hist.setdefault(r.stock_code, []).append((r.entry_date, r.sw_code, r.sw_l1_name, r.sw_l2_name))
    print(f"申万历史分类票数: {len(ind_hist)}")

    def industry_at(code, rd):
        """返回 (sw_l1_name, sw_code, sw_l2_name) 为该票在截面日 rd 的行业（max entry_date<=rd）；无则 None"""
        lst = ind_hist.get(code)
        if not lst:
            return None
        pick = None
        for entry, swc, l1, l2 in lst:
            if entry is not None and entry <= rd:
                pick = (l1, swc, l2)
            else:
                break
        return pick

    # 4. 交易日序列 + 20 日回看
    dates = [r[0] for r in cur.execute("SELECT DISTINCT trade_date FROM stock_daily ORDER BY trade_date")]
    dpos = {d: i for i, d in enumerate(dates)}
    print(f"交易日数: {len(dates)} ({dates[0]} ~ {dates[-1]})")

    # 5. 需要取数的日期 = 各截面日 + 各自 20 日前回看日
    need_dates = set()
    period_lookback = {}  # rd -> lookback_date
    for rd in periods:
        if rd in dpos and dpos[rd] - 20 >= 0:
            lb = dates[dpos[rd] - 20]
            need_dates.add(rd)
            need_dates.add(lb)
            period_lookback[rd] = lb
    print(f"可计算截面（有≥20前序交易日）: {len(period_lookback)} / {len(periods)}")

    # 6. 批量取 close（仅需日期集合）
    close_map = {}  # (code, date) -> close
    dl = sorted(need_dates)
    ph = ",".join("?" * len(dl))
    for code, d, close in cur.execute(f"SELECT code, trade_date, close FROM stock_daily WHERE trade_date IN ({ph})", dl):
        close_map[(code, d)] = close
    con.close()
    print(f"close 缓存: {len(close_map):,} 条")

    # 7. 逐期计算
    rows = []
    n_unmapped = 0
    n_noret = 0
    for rd in periods:
        if rd not in period_lookback:
            continue
        lb = period_lookback[rd]
        # 截面（含退市票）
        cs = set(pool[rd])
        for code, (ipo, out) in meta.items():
            if out is not None and (ipo is None or ipo <= rd) and out > rd:
                cs.add(code)
        # 收益
        rets = {}
        for code in cs:
            c1 = close_map.get((code, rd))
            c0 = close_map.get((code, lb))
            if c1 is not None and c0 is not None and c0 > 0:
                rets[code] = c1 / c0 - 1.0
            else:
                n_noret += 1
        # 行业分组内 rank/zscore（按截面日 T 的行业归属）
        groups = {}
        for code, r in rets.items():
            indv = industry_at(code, rd)
            l1 = indv[0] if indv else None
            groups.setdefault(l1, []).append((code, r))
        for l1, items in groups.items():
            if l1 is None:
                n_unmapped += len(items)
            arr = np.array([x[1] for x in items], dtype=float)
            n = len(arr)
            if n >= 2:
                ranks = pd.Series(arr).rank(pct=True).values
                mean = arr.mean()
                std = arr.std(ddof=0)
                zs = np.where(std < 1e-6, 0.0, (arr - mean) / std)
            else:
                ranks = np.array([np.nan])
                zs = np.array([np.nan])
            for (code, r), rp, z in zip(items, ranks, zs):
                indv = industry_at(code, rd)
                l1 = indv[0] if indv else None
                swc = indv[1] if indv else None
                l2 = indv[2] if indv else None
                out = meta.get(code, (None, None))[1]
                flag = "delisted" if out is not None else "current"
                rows.append({
                    "ts_code": code,
                    "trade_date": rd,
                    "as_of": rd,
                    "source": "universe_snapshot+sw_industry_hist_sw2021official",
                    "industry_code": l1,
                    "rank_pct": round(float(rp), 6) if not np.isnan(rp) else None,
                    "zscore": round(float(z), 6) if not np.isnan(z) else None,
                    "universe_flag": flag,
                    "ret_20d": round(float(r), 6),
                    "industry_code_sw": swc,
                    "industry_l1": l1,
                    "industry_l2": l2,
                })

    df = pd.DataFrame(rows)
    out = os.path.join(OUTDIR, "industry_relative_strength.parquet")
    df.to_parquet(out, index=False)

    # verify
    st = {
        "task": "SL-DE-070 ③ 行业内相对强弱（幸存者偏差修正）",
        "source": "universe_snapshot(成分池) + stock_meta(退市/上市) + sw_industry_hist(申万官方XLS,含退市票) + stock_daily(20d收益) — 均本地，事实型单源",
        "rows": int(len(df)),
        "n_periods": int(df["trade_date"].nunique()) if len(df) else 0,
        "period_range": [str(df["trade_date"].min()), str(df["trade_date"].max())] if len(df) else None,
        "n_codes": int(df["ts_code"].nunique()) if len(df) else 0,
        "universe_flag_dist": {k: int(v) for k, v in df["universe_flag"].value_counts().items()} if len(df) else {},
        "n_unmapped_industry": n_unmapped,
        "n_no_return": n_noret,
        "asof_compliance": bool((df["as_of"] <= df["trade_date"]).all()) if len(df) else None,
        "rank_pct_range": [float(df["rank_pct"].min()), float(df["rank_pct"].max())] if len(df) and df["rank_pct"].notna().any() else None,
        "zscore_range": [float(df["zscore"].min()), float(df["zscore"].max())] if len(df) and df["zscore"].notna().any() else None,
        "delisted_ranked_ratio": (round(float(df[df["universe_flag"] == "delisted"]["rank_pct"].notna().mean()), 4)
                                  if len(df) and (df["universe_flag"] == "delisted").any() else None),
        "industry_code_grouping": "申万一级名称(sw_l1_name, 申万2021官方XLS)；sw_code(6位官方代码) 作 industry_code_sw 供二级复核；一级代码方案源未显式给出，不臆造",
        "industry_source": "sw_industry_hist.parquet（de025 申万官方 StockClassifyUse_stock.xls，12,933行/5,937票，含337/338退市票；entry_date≤T 取行业）",
        "industry_missing_delisted": "sh.600849 无申万映射 → 无法分组排名（登记）",
        "limitation_industry_versioning": "申万2021版分类对2021-07-30前日期为追溯应用；一级名称跨版本基本稳定，一级分组受影响小；2014/2021官方版本分段映射未做（L23前视局限）",
        "limitation_universe_start": "universe_snapshot 有效起点 2010-02-26（st_unknown 全在首期）；20d收益需≥20个前序交易日",
        "dual_source": "事实型单源 → 单源可入（来源标记+抽查，PM-088/派单§三③）",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(os.path.join(OUTDIR, "verify_industry_strength.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    print(f"✅ 输出: {out} ({os.path.getsize(out)/1e6:.1f} MB)")
    print(f"✅ verify: {os.path.join(OUTDIR, 'verify_industry_strength.json')}")
    print(f"   行 {len(df):,} | 期 {df['trade_date'].nunique()} | 票 {df['ts_code'].nunique()} | 未映射行业 {n_unmapped} | 无收益 {n_noret}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
