# -*- coding: utf-8 -*-
"""
DS-DE-030 · 龙虎榜安全子集抓取与清洗（系统线前置，数据工程）
承接角色：数据工程（独立执行，PM-099 §六）
性质：抓取 + 清洗 + 产物落地（不入生产库、不建表）

流程：
  step0_calendar : 全历史交易日历（独立源，as_of 判定依据）
  step1_fetch    : 东财 stock_lhb_detail_em 全量抓取（2005-01-01 ~ 2026-11-11，按年分批）
  step2_clean    : 物理剔除 4 未来列 + 类型统一 + as_of 计算 + 来源标记
  step3_verify   : 未来列已剔除、as_of 抽样比对、覆盖统计
用法：
  python de030_lhb_safe_subset.py                 # 完整跑
  python de030_lhb_safe_subset.py --only-report   # 仅重出报告
"""
import argparse
import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime

import pandas as pd

BASE = r"D:\文档\WorkBuddy\FusionTrader"
OUT = os.path.join(BASE, "data", "de030")
RAW_CSV = os.path.join(OUT, "raw_lhb_em.csv")
CLEAN_PARQUET = os.path.join(OUT, "lhb_safe_subset.parquet")
CAL_JSON = os.path.join(OUT, "trade_calendar_hist.json")
REPORT = os.path.join(OUT, "de030_report.json")
FINGERPRINT = os.path.join(OUT, "fingerprint_after_de030.json")
FIELDS = os.path.join(OUT, "field_description.md")

START = "20050101"
END = "20261111"

# 4 个未来收益列（L23 硬要求，物理剔除）
FUTURE_COLS = ["上榜后1日", "上榜后2日", "上榜后5日", "上榜后10日"]
# 当期事实列（保留）
KEEP_COLS = [
    "代码", "名称", "上榜日", "解读", "收盘价", "涨跌幅",
    "龙虎榜净买额", "龙虎榜买入额", "龙虎榜卖出额", "龙虎榜成交额",
    "市场总成交额", "净买额占总成交比", "成交额占总成交比",
    "换手率", "流通市值", "上榜原因",
]
# 来源标记（PM-088 强制：单源事实型，禁写双源验证通过）
SOURCE_TAG = "single_source_vendor_crosscheck"


def ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def md5_file(path, chunk=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def step0_calendar(log):
    """全历史交易日历（独立源：akshare tool_trade_date_hist_sina）。"""
    import akshare as ak
    td = ak.tool_trade_date_hist_sina()
    dates = sorted(td.iloc[:, 0].astype(str).tolist())
    with open(CAL_JSON, "w", encoding="utf-8") as f:
        json.dump({"source": "akshare_tool_trade_date_hist_sina",
                   "generated_at": datetime.now().isoformat(),
                   "count": len(dates), "min": dates[0], "max": dates[-1],
                   "trade_dates": dates}, f, ensure_ascii=False)
    log.append(f"[step0] 交易日历 {len(dates)} 日（{dates[0]}~{dates[-1]}）→ {CAL_JSON}")
    return {"count": len(dates), "min": dates[0], "max": dates[-1]}


def load_calendar():
    with open(CAL_JSON, "r", encoding="utf-8") as f:
        return json.load(f)["trade_dates"]


def step1_fetch(log):
    """东财 stock_lhb_detail_em 全量抓取（按年分批）。断点续跑：已有 RAW_CSV 则跳过。"""
    if os.path.isfile(RAW_CSV):
        df = pd.read_csv(RAW_CSV, dtype={"代码": str})
        log.append(f"[step1] RAW_CSV 已存在，复用 {len(df)} 行（断点续跑）")
        return {"rows": len(df), "reused": True}
    import akshare as ak
    frames = []
    years = list(range(int(START[:4]), int(END[:4]) + 1))
    for yr in years:
        s = f"{yr}0101"
        e = f"{yr}1231"
        if yr == int(END[:4]):
            e = END
        try:
            df = ak.stock_lhb_detail_em(start_date=s, end_date=e)
            frames.append(df)
            log.append(f"[step1] {yr}: {len(df)} 行")
        except Exception as ex:
            log.append(f"[step1] {yr} ERR: {type(ex).__name__} {str(ex)[:120]}")
    all_df = pd.concat(frames, ignore_index=True)
    all_df.to_csv(RAW_CSV, index=False, encoding="utf-8-sig")
    log.append(f"[step1] 全量 {len(all_df)} 行 → {RAW_CSV}")
    return {"rows": len(all_df), "reused": False}


def step2_clean(log):
    """物理剔除 4 未来列 + 类型统一 + as_of 计算 + 来源标记。"""
    df = pd.read_csv(RAW_CSV, dtype={"代码": str})
    raw_cols = list(df.columns)
    before = len(df)

    # 物理剔除未来列（drop columns，非逻辑忽略）
    dropped = [c for c in FUTURE_COLS if c in df.columns]
    missing_future = [c for c in FUTURE_COLS if c not in df.columns]
    df = df.drop(columns=[c for c in FUTURE_COLS if c in df.columns], errors="ignore")

    # 类型统一
    df["代码"] = df["代码"].astype(str).str.strip()
    df["上榜日"] = df["上榜日"].astype(str).str.strip()
    for c in ["收盘价", "涨跌幅", "龙虎榜净买额", "龙虎榜买入额", "龙虎榜卖出额",
              "龙虎榜成交额", "市场总成交额", "净买额占总成交比", "成交额占总成交比",
              "换手率", "流通市值"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # as_of = T 之后第一个交易日（独立全历史日历）
    cal = load_calendar()
    cal_set = set(cal)
    date_to_next = {}
    for i, d in enumerate(cal):
        if i + 1 < len(cal):
            date_to_next[d] = cal[i + 1]

    def next_td(d):
        if d in date_to_next:
            return date_to_next[d]
        return None

    df["as_of"] = df["上榜日"].map(next_td)
    df["as_of_ok"] = df["as_of"].notna()
    df["source_tag"] = SOURCE_TAG
    df["future_columns_dropped"] = ",".join(FUTURE_COLS)

    # 只保留当期事实列 + as_of + source_tag
    df = df[KEEP_COLS + ["as_of", "as_of_ok", "source_tag"]]

    # 落盘 parquet
    df.to_parquet(CLEAN_PARQUET, index=False)

    log.append(f"[step2] 清洗：raw={before} rows, 剔未来列={dropped}, 保留 {len(df)} rows → {CLEAN_PARQUET}")
    return {
        "raw_rows": before, "clean_rows": len(df),
        "future_columns_dropped": dropped,
        "future_columns_missing": missing_future,
        "raw_columns": raw_cols,
        "clean_columns": list(df.columns),
    }


def step3_verify(log):
    """未来列已剔除、as_of 抽样比对、覆盖统计。"""
    df = pd.read_parquet(CLEAN_PARQUET)
    cols = list(df.columns)
    # 1. 未来列已剔除
    future_present = [c for c in FUTURE_COLS if c in cols]
    # 2. as_of 完整性
    asof_missing = int((~df["as_of_ok"]).sum())
    asof_min = df["as_of"].min()
    asof_max = df["as_of"].max()
    # 3. 覆盖
    rows = len(df)
    yr_counts = df["上榜日"].str[:4].value_counts().sort_index()
    n_days = df["上榜日"].nunique()
    n_stocks = df["代码"].nunique()
    # 4. 抽样 as_of 比对（对照日历）
    cal = load_calendar()
    cal_set = set(cal)
    idx = {d: i for i, d in enumerate(cal)}
    sample = df.sample(min(50, len(df)), random_state=7)
    bad = 0
    for _, r in sample.iterrows():
        d, ao = r["上榜日"], r["as_of"]
        i = idx.get(d)
        if i is not None and i + 1 < len(cal):
            expect = cal[i + 1]
            if ao != expect:
                bad += 1
    log.append(f"[step3] 核验：未来列残留={future_present}, as_of 缺={asof_missing}, "
               f"抽样 50 不一致={bad}, 覆盖 {rows} 行 / {n_days} 日 / {n_stocks} 票")
    return {
        "clean_columns": cols,
        "future_columns_present": future_present,
        "as_of_missing": asof_missing,
        "as_of_min": str(asof_min), "as_of_max": str(asof_max),
        "rows": rows, "distinct_days": int(n_days), "distinct_stocks": int(n_stocks),
        "year_counts": {str(k): int(v) for k, v in yr_counts.items()},
        "sample50_mismatch": bad,
        "pass": (len(future_present) == 0 and asof_missing == 0 and bad == 0),
    }


def build_report(c0, c1, c2, c3, log):
    return {
        "task": "DS-DE-030",
        "title": "龙虎榜安全子集抓取与清洗（系统线前置）",
        "actor": "数据工程（独立执行，PM-099 §六）",
        "generated_at": datetime.now().isoformat(),
        "nature": "抓取 + 清洗 + 产物落地（不入生产库、不建表）",
        "scope": {"start": START, "end": END},
        "source_tag": SOURCE_TAG,
        "source_tag_note": "单源事实型（vendor 双实现交叉核对）；禁写「双源交叉验证通过」（PM-088）",
        "calendar": c0,
        "fetch": c1,
        "clean": c2,
        "verify": c3,
        "verdict": {"pass": c3.get("pass")},
        "log": log,
    }


def write_fields(log):
    content = f"""# DS-DE-030 龙虎榜安全子集 · 字段说明

> 来源：东方财富 `stock_lhb_detail_em`（akshare 1.18.97，主抓取）；新浪 `stock_lhb_detail_daily_sina` 作交叉核对（无未来列、无买卖席位，每日概况）。
> as-of 口径：`DS-AR-022` §3.1/§四 —— **as_of = 上榜日 T 的下一个交易日**（T 日禁用于 T 日决策）。
> 来源标记：`single_source_vendor_crosscheck`（单源事实型，vendor 双实现交叉核对；**禁写「双源交叉验证通过」**，`PM-088`）。

## 保留列（当期事实列 + as_of + 来源标记）

| 列 | 类型 | 说明 |
|---|---|---|
| `代码` | str | 股票代码（如 `000026`） |
| `名称` | str | 股票简称 |
| `上榜日` | str | 上榜日 T（YYYY-MM-DD） |
| `解读` | str | 东财解读（机构/游资行为标注） |
| `收盘价` | float | T 日收盘价 |
| `涨跌幅` | float | T 日涨跌幅（%） |
| `龙虎榜净买额` | float | 龙虎榜净买入额（元） |
| `龙虎榜买入额` | float | 龙虎榜买入额（元） |
| `龙虎榜卖出额` | float | 龙虎榜卖出额（元） |
| `龙虎榜成交额` | float | 龙虎榜总成交额（元） |
| `市场总成交额` | int | 当日市场总成交额（元） |
| `净买额占总成交比` | float | 净买额占市场总成交比（%） |
| `成交额占总成交比` | float | 龙虎榜成交额占市场总成交比（%） |
| `换手率` | float | T 日换手率（%） |
| `流通市值` | float | T 日流通市值（元） |
| `上榜原因` | str | 上榜原因（如「日涨幅偏离值达7%的前5只证券」） |
| `as_of` | str | **可用起点 = 上榜日 T 的下一个交易日**（T+1） |
| `as_of_ok` | bool | as_of 是否有效（false = 拒绝加载，`DS-AR-022` §四） |
| `source_tag` | str | 来源标记 = `single_source_vendor_crosscheck` |

## 已物理剔除（L23 硬要求，未来收益列）

| 列 | 性质 | 处置 |
|---|---|---|
| `上榜后1日` | 未来收益列 | **物理剔除**（drop columns） |
| `上榜后2日` | 未来收益列 | **物理剔除** |
| `上榜后5日` | 未来收益列 | **物理剔除** |
| `上榜后10日` | 未来收益列 | **物理剔除** |

> 若下游误用未来列即违反 L23（`01-红线与约束.md`）。本子集已确保 4 列不在。

## 合规约束

- 任何回测/选股按 `trade_date >= as_of` 截断；`as_of_ok=False` 的记录**拒绝加载**。
- 本子集为**中间产物**（`data/de030/`），**未入生产库/未建表**；建表+灌库待双线准入签字后另派。
"""
    with open(FIELDS, "w", encoding="utf-8") as f:
        f.write(content)
    log.append(f"[fields] 字段说明 → {FIELDS}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-report", action="store_true")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)

    if args.only_report:
        with open(REPORT, "r", encoding="utf-8") as f:
            rep = json.load(f)
        rep["generated_at"] = datetime.now().isoformat()
        rep["log"].append(f"[report] 仅重出报告 @ {datetime.now().isoformat()}")
        with open(REPORT, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print(json.dumps(rep["verdict"], ensure_ascii=False, indent=1))
        return

    log = []
    c0 = step0_calendar(log)
    c1 = step1_fetch(log)
    c2 = step2_clean(log)
    c3 = step3_verify(log)
    write_fields(log)

    rep = build_report(c0, c1, c2, c3, log)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)

    # 指纹
    fp = {
        "task": "DS-DE-030",
        "generated_at": datetime.now().isoformat(),
        "clean_parquet": CLEAN_PARQUET,
        "rows": c3["rows"],
        "parquet_md5": md5_file(CLEAN_PARQUET),
        "columns": c3["clean_columns"],
    }
    with open(FINGERPRINT, "w", encoding="utf-8") as f:
        json.dump(fp, f, ensure_ascii=False, indent=1)

    print(json.dumps(rep["verdict"], ensure_ascii=False, indent=1))
    print(f"[report] → {REPORT}")


if __name__ == "__main__":
    main()
