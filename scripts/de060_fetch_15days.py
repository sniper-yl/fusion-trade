#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-060 · 补两融 15 天空洞（方案 B：交易所官网口径兜底）

任务：
  1. 从交易所官网口径（ak.stock_margin_detail_sse / _szse）取 15 个空洞日明细
  2. 逐票逐字段对拍（与东财主源相邻有数据日比对）
  3. 标 source_tag + as_of + 生成补数产物（parquet）
  4. 走 DS-DE-008 六步灌库

输入：
  data/de043/margin_em_full_daily_meta.json — no_data_dates_list（15 天清单）
  data/store_sys_margin.db — sys_margin_stock_daily_hist（东财主源 4004 日）

输出：
  data/de060/margin_15days_exchange.parquet — 15 天交易所口径明细
  data/de060/margin_15days_compare.json — 逐票逐字段对拍结果
  data/de060/progress.json — 断点续跑进度
"""

import json
import os
import sqlite3
import time
from datetime import datetime

import akshare as ak
import pandas as pd

OUT = "data/de060"
os.makedirs(OUT, exist_ok=True)

META = "data/de043/margin_em_full_daily_meta.json"
PROGRESS = os.path.join(OUT, "progress.json")
PARQUET = os.path.join(OUT, "margin_15days_exchange.parquet")
COMPARE = os.path.join(OUT, "margin_15days_compare.json")

DB = "data/store_sys_margin.db"
TARGET_TABLE = "sys_margin_stock_daily_hist"


def load_15days():
    """读取 15 天清单"""
    meta = json.load(open(META, encoding="utf-8"))
    dates = meta.get("no_data_dates_list", [])
    print(f"[LOAD] 15 天清单：{len(dates)} 天")
    return dates


def fetch_exchange_detail(date_str):
    """
    取交易所官网口径明细（SSE + SZSE 合并）
    date_str: 'YYYY-MM-DD'
    返回：DataFrame [trade_date, market, code, name, rzye, rzmre, rqyl, rqye, rzrqye, source_tag]
    """
    date_compact = date_str.replace("-", "")
    rows = []

    # 上交所
    try:
        df_sse = ak.stock_margin_detail_sse(date=date_compact)
        if df_sse is not None and len(df_sse) > 0:
            # SSE 实际列名：信用交易日期、标的证券代码、标的证券简称、融资余额、
            #              融资买入额、融资偿还额、融券余量、融券卖出量、融券偿还量
            # 注意：SSE 接口无「融资融券余额」与「融券余额」字段
            #       （DS-DE-064 NULL 安全处理：rqye 置 NULL，rzrqye 取 rzye）
            for _, r in df_sse.iterrows():
                rzye = float(r.get("融资余额", 0)) if pd.notna(r.get("融资余额")) else 0.0
                rqyl = float(r.get("融券余量", 0)) if pd.notna(r.get("融券余量")) else 0.0
                # SSE 接口无「融券余额」字段 → 置 NULL（R1 禁填 0；
                # 同 DS-DE-062 生产库 / DS-DE-063 parquet 产物口径）
                rqye = None
                # DS-DE-064 NULL 安全处理：rqye IS NULL 时 rzrqye 取 rzye；
                # 东财段（rqye 非 NULL）恒等式 rzrqye = rzye + rqye 保持不变
                rzrqye = rzye if rqye is None else rzye + rqye

                rows.append({
                    "trade_date": date_str,
                    "market": "SSE",
                    "code": "sh." + str(r.get("标的证券代码", "")).zfill(6),
                    "name": str(r.get("标的证券简称", "")),
                    "rzye": rzye,
                    "rzmre": float(r.get("融资买入额", 0)) if pd.notna(r.get("融资买入额")) else 0.0,
                    "rqyl": rqyl,
                    "rqye": rqye,
                    "rzrqye": rzrqye,
                    "source_tag": "exchange_sse",
                })
    except Exception as e:
        print(f"  [WARN] SSE {date_str} 失败：{type(e).__name__}: {e}")

    time.sleep(0.3)

    # 深交所
    try:
        df_szse = ak.stock_margin_detail_szse(date=date_compact)
        if df_szse is not None and len(df_szse) > 0:
            # SZSE 实际列名：证券代码、证券简称、融资买入额、融资余额、
            #              融券卖出量、融券余量、融券余额、融资融券余额
            for _, r in df_szse.iterrows():
                rows.append({
                    "trade_date": date_str,
                    "market": "SZSE",
                    "code": "sz." + str(r.get("证券代码", "")).zfill(6),
                    "name": str(r.get("证券简称", "")),
                    "rzye": float(r.get("融资余额", 0)) if pd.notna(r.get("融资余额")) else 0.0,
                    "rzmre": float(r.get("融资买入额", 0)) if pd.notna(r.get("融资买入额")) else 0.0,
                    "rqyl": float(r.get("融券余量", 0)) if pd.notna(r.get("融券余量")) else 0.0,
                    "rqye": float(r.get("融券余额", 0)) if pd.notna(r.get("融券余额")) else 0.0,
                    "rzrqye": float(r.get("融资融券余额", 0)) if pd.notna(r.get("融资融券余额")) else 0.0,
                    "source_tag": "exchange_szse",
                })
    except Exception as e:
        print(f"  [WARN] SZSE {date_str} 失败：{type(e).__name__}: {e}")

    return rows


def fetch_eastmoney_neighbor(date_str, neighbor_offset=-1):
    """
    取东财主源相邻有数据日（用于对拍）
    neighbor_offset: -1=前一交易日, +1=后一交易日
    返回：dict {code: {rzye, rzmre, rqyl, rqye, rzrqye}}
    """
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = conn.cursor()

    # 找相邻有数据日
    if neighbor_offset == -1:
        sql = f"SELECT MAX(trade_date) FROM {TARGET_TABLE} WHERE trade_date < ?"
    else:
        sql = f"SELECT MIN(trade_date) FROM {TARGET_TABLE} WHERE trade_date > ?"

    cur.execute(sql, (date_str,))
    neighbor_date = cur.fetchone()[0]

    if not neighbor_date:
        conn.close()
        return None, None

    # 取该日全部明细
    cur.execute(f"""
        SELECT code, rzye, rzmre, rqyl, rqye, rzrqye
        FROM {TARGET_TABLE}
        WHERE trade_date = ?
    """, (neighbor_date,))

    result = {}
    for row in cur.fetchall():
        code = row[0]
        result[code] = {
            "rzye": row[1] or 0.0,
            "rzmre": row[2] or 0.0,
            "rqyl": row[3] or 0.0,
            "rqye": row[4] or 0.0,
            "rzrqye": row[5] or 0.0,
        }

    conn.close()
    return neighbor_date, result


def compare_fields(exchange_row, eastmoney_dict, date_str):
    """
    逐票逐字段对拍：交易所口径 vs 东财主源（相邻日）
    返回：对拍结果 dict
    """
    code = exchange_row["code"]
    em_data = eastmoney_dict.get(code)

    if not em_data:
        return {
            "code": code,
            "date": date_str,
            "status": "not_in_eastmoney_neighbor",
            "diff_pct": None,
        }

    fields = ["rzye", "rzmre", "rqyl", "rqye", "rzrqye"]
    diffs = {}
    total_diff_pct = 0.0
    valid_fields = 0

    for f in fields:
        ex_val = exchange_row.get(f, 0.0)
        em_val = em_data.get(f, 0.0)

        if em_val == 0:
            if ex_val == 0:
                diffs[f] = {"ex": ex_val, "em": em_val, "diff_pct": 0.0}
            else:
                diffs[f] = {"ex": ex_val, "em": em_val, "diff_pct": None}
            continue

        diff_pct = abs(ex_val - em_val) / abs(em_val) * 100
        diffs[f] = {"ex": ex_val, "em": em_val, "diff_pct": diff_pct}
        total_diff_pct += diff_pct
        valid_fields += 1

    avg_diff_pct = total_diff_pct / valid_fields if valid_fields > 0 else 0.0

    return {
        "code": code,
        "date": date_str,
        "status": "compared",
        "avg_diff_pct": avg_diff_pct,
        "fields": diffs,
    }


def main():
    print("=" * 60)
    print("DS-DE-060 · 补两融 15 天空洞（方案 B）")
    print("=" * 60)
    print()

    # 加载进度
    done_dates = set()
    all_rows = []
    compare_results = []

    if os.path.exists(PROGRESS):
        prog = json.load(open(PROGRESS, encoding="utf-8"))
        done_dates = set(prog.get("done_dates", []))
        print(f"[RESUME] 已完成 {len(done_dates)} 天，续跑剩余")

    if os.path.exists(PARQUET):
        all_rows = pd.read_parquet(PARQUET).to_dict("records")
        print(f"[RESUME] 已有 {len(all_rows)} 行补数数据")

    if os.path.exists(COMPARE):
        compare_results = json.load(open(COMPARE, encoding="utf-8"))
        print(f"[RESUME] 已有 {len(compare_results)} 条对拍结果")

    # 取 15 天清单
    dates_15 = load_15days()
    todo_dates = [d for d in dates_15 if d not in done_dates]
    print(f"\n[PLAN] 待取 {len(todo_dates)} 天：{todo_dates[:3]}...")

    # 逐日取数
    for idx, date_str in enumerate(todo_dates):
        print(f"\n[{idx+1}/{len(todo_dates)}] 取 {date_str}...")

        # 取交易所口径明细
        rows = fetch_exchange_detail(date_str)
        print(f"  交易所口径：{len(rows)} 行（SSE + SZSE）")
        all_rows.extend(rows)

        # 取东财主源相邻日（前一交易日）
        neighbor_date, em_dict = fetch_eastmoney_neighbor(date_str, neighbor_offset=-1)
        if em_dict:
            print(f"  东财相邻日：{neighbor_date}（{len(em_dict)} 只票）")
        else:
            print(f"  [WARN] 东财相邻日未找到，跳过对拍")

        # 逐票对拍
        if em_dict:
            day_compare = []
            for row in rows:
                cmp_result = compare_fields(row, em_dict, date_str)
                day_compare.append(cmp_result)

            compare_results.extend(day_compare)

            # 统计差异
            compared = [c for c in day_compare if c["status"] == "compared"]
            if compared:
                avg_diffs = [c["avg_diff_pct"] for c in compared]
                high_diff = [c for c in compared if c["avg_diff_pct"] > 1.0]
                print(f"  对拍：{len(compared)} 票，平均差异 {sum(avg_diffs)/len(avg_diffs):.2f}%，"
                      f"高差异(>1%) {len(high_diff)} 票")

        # 标记完成
        done_dates.add(date_str)

        # 每 3 天 checkpoint
        if (idx + 1) % 3 == 0 or idx == len(todo_dates) - 1:
            # 落盘
            pd.DataFrame(all_rows).to_parquet(PARQUET, index=False)
            json.dump(compare_results, open(COMPARE, "w", encoding="utf-8"),
                     ensure_ascii=False, indent=2)
            json.dump({"done_dates": list(done_dates)},
                     open(PROGRESS, "w", encoding="utf-8"))
            print(f"  [CKPT] 已落盘 {len(all_rows)} 行 / {len(done_dates)} 天")

        time.sleep(0.5)

    # 最终落盘
    pd.DataFrame(all_rows).to_parquet(PARQUET, index=False)
    json.dump(compare_results, open(COMPARE, "w", encoding="utf-8"),
             ensure_ascii=False, indent=2)
    json.dump({"done_dates": list(done_dates)},
             open(PROGRESS, "w", encoding="utf-8"))

    print("\n" + "=" * 60)
    print(f"[DONE] 15 天补数完成：{len(all_rows)} 行")
    print(f"[DONE] 对拍结果：{len(compare_results)} 条")
    print(f"[DONE] 产物：{PARQUET}")
    print(f"[DONE] 对拍：{COMPARE}")
    print("=" * 60)


if __name__ == "__main__":
    main()
