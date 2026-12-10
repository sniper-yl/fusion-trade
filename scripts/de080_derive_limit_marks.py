#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-080 · 涨跌停/连板/炸板本地派生（向量化，优化版）

从 stock_daily（OHLCV）+ stock_st_period（ST 区间）本地派生历史涨跌停标记。
板块阈值按年份分段：主板±10%、创业板±20%、科创板±20%、ST±5%。

规则变更节点：
- 创业板注册制 2020-08-24：±10%→±20%
- 科创板开板 2019-07-22：±20%
- ST：±5%（全程）

输出：data/de080/limit_marks.parquet
"""
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd
import numpy as np

# 【DS-DE-227 R-1】路径改为 __file__ 推导仓库根（原 Windows 盘符硬编码，Ubuntu 无 D 盘挂载，data/de080/ 从未在服务器产出）
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "de080"
OUT.mkdir(parents=True, exist_ok=True)


def classify_board(code: str) -> str:
    """按代码前缀判断板块"""
    if code.startswith("sz.30"):
        return "创业板"
    elif code.startswith("sh.68"):
        return "科创板"
    else:
        return "主板"


def limit_pct_by_date(board: str, trade_date: str) -> float:
    """按板块与日期返回涨跌幅限制"""
    d = pd.Timestamp(trade_date)
    if board == "创业板":
        return 0.20 if d >= pd.Timestamp("2020-08-24") else 0.10
    elif board == "科创板":
        return 0.20 if d >= pd.Timestamp("2019-07-22") else 0.10
    else:
        return 0.10


def main():
    t0 = time.time()
    print("[DS-DE-080] 读取 stock_daily + stock_st_period...", flush=True)

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

    # 1. 读取 stock_daily
    print("  读取 stock_daily（1400 万行）...")
    df = pd.read_sql(
        # DS-DE-288：不硬编码 2026-12-01；取近 45 自然日真实行情。
        # 多取的前置行用于计算窗口首日 prev_close；入库层只补缺失键，不改既有行。
        "SELECT code, trade_date, open, high, low, close, volume, amount, source "
        "FROM stock_daily WHERE trade_date >= date((SELECT MAX(trade_date) FROM stock_daily), '-45 days')",
        conn
    )
    print(f"  行数: {df.shape[0]}, 耗时 {time.time()-t0:.1f}s", flush=True)

    # 2. 读取 ST 区间（不展开，后续条件合并）
    st_df = pd.read_sql("SELECT code, start_date, end_date FROM stock_st_period", conn)
    print(f"  ST 区间: {st_df.shape[0]} 条", flush=True)
    conn.close()

    # 3. 向量化：板块、阈值、ST
    df["board"] = df["code"].apply(classify_board)
    df = df.sort_values(["code", "trade_date"]).reset_index(drop=True)

    # 前收盘价
    df["prev_close"] = df.groupby("code")["close"].shift(1)
    # 涨跌幅
    df["pct_chg"] = (df["close"] - df["prev_close"]) / df["prev_close"]

    # 阈值（向量化：按板块分组，用条件判断）
    # 主板 ±10%；创业板 2020-08-24 前 ±10% 后 ±20%；科创板 2019-07-22 后 ±20%
    date_dt = pd.to_datetime(df["trade_date"])
    df["limit_pct"] = 0.10  # 默认主板
    # 创业板：2020-08-24 后 0.20
    cb_mask = df["board"] == "创业板"
    df.loc[cb_mask & (date_dt >= pd.Timestamp("2020-08-24")), "limit_pct"] = 0.20
    # 科创板：2019-07-22 后 0.20
    kcb_mask = df["board"] == "科创板"
    df.loc[kcb_mask & (date_dt >= pd.Timestamp("2019-07-22")), "limit_pct"] = 0.20
    print(f"  阈值计算完成（向量化），耗时 {time.time()-t0:.1f}s", flush=True)

    # 4. ST 标记：向量化区间判断（按票分组，避免全表扫描）
    print("  构建 ST 标记（按票分组）...", flush=True)
    df["is_st"] = 0
    # 将 ST 区间转为 per-code 字典
    st_by_code = {}
    for _, irow in st_df.iterrows():
        code = irow["code"]
        s = pd.Timestamp(irow["start_date"])
        e = pd.Timestamp(irow["end_date"])
        st_by_code.setdefault(code, []).append((s, e))

    # 按 code 分组，逐组标记（只扫描该票的行，不扫全表）
    for code, grp_idx in df.groupby("code", sort=False).groups.items():
        intervals = st_by_code.get(code, [])
        if not intervals:
            continue
        grp_dates = df.loc[grp_idx, "trade_date"]
        grp_dt = pd.to_datetime(grp_dates)
        is_st = np.zeros(len(grp_idx), dtype=int)
        for s, e in intervals:
            is_st = is_st | ((grp_dt >= s) & (grp_dt <= e)).astype(int)
        df.loc[grp_idx, "is_st"] = is_st
    print(f"  ST 标记完成，耗时 {time.time()-t0:.1f}s", flush=True)

    # 5. ST 阈值覆盖
    df["effective_limit_pct"] = df["limit_pct"]
    df.loc[df["is_st"] == 1, "effective_limit_pct"] = 0.05

    # 6. 涨跌停标记（向量化）
    eps = 0.001
    df["is_limit_up"] = (df["pct_chg"] >= df["effective_limit_pct"] - eps).astype(int)
    df["is_limit_down"] = (df["pct_chg"] <= -df["effective_limit_pct"] + eps).astype(int)
    df.loc[df["prev_close"].isna(), ["is_limit_up", "is_limit_down"]] = 0

    # 7. 炸板：盘中触及涨停但收盘未涨停
    df["touch_limit_up"] = df["high"] >= df["prev_close"] * (1 + df["effective_limit_pct"]) - eps
    df["is_zhaaban"] = (df["touch_limit_up"] & (df["is_limit_up"] == 0) & df["prev_close"].notna()).astype(int)

    # 8. 连板计数：向量化连续段计数
    print("  计算连板（向量化）...", flush=True)
    df["_change"] = df["is_limit_up"] != df.groupby("code")["is_limit_up"].shift(1)
    df["_seg_id"] = df.groupby("code")["_change"].cumsum()
    df["_seg_cum"] = df.groupby(["code", "_seg_id"])["is_limit_up"].cumsum()
    df["lianban"] = df["_seg_cum"].where(df["is_limit_up"] == 1, 0)
    df.drop(columns=["_change", "_seg_id", "_seg_cum"], inplace=True)

    print(f"  连板计算完成，耗时 {time.time()-t0:.1f}s", flush=True)

    # 9. 输出
    out_cols = [
        "code", "trade_date", "board", "is_st", "prev_close", "open", "high", "low",
        "close", "pct_chg", "limit_pct", "effective_limit_pct",
        "is_limit_up", "is_limit_down", "is_zhaaban", "lianban"
    ]
    out = df[out_cols].copy()

    # 【DS-DE-227】parquet 依赖（pyarrow/fastparquet）本 venv 未装、且不属硬依赖；
    #   该文件仅作 derive→ingest 的同进程中间产物（ingest 后可删），改用 pickle 序列化（零新依赖）。
    out_path = OUT / "limit_marks.pkl"
    out.to_pickle(out_path)

    print(f"\n[DS-DE-080] 派生完成，总耗时 {time.time()-t0:.1f}s", flush=True)
    print(f"  总行数: {out.shape[0]}")
    print(f"  涨停行: {out['is_limit_up'].sum()}")
    print(f"  跌停行: {out['is_limit_down'].sum()}")
    print(f"  炸板行: {out['is_zhaaban'].sum()}")
    print(f"  连板分布(前10): {out.groupby('lianban')['code'].count().head(10).to_dict()}")
    print(f"  输出: {out_path}")


if __name__ == "__main__":
    main()