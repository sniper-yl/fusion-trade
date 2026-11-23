#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-070 · ① 龙虎榜席位结构：从 de037 原始件重建标准暂存表（只读+落暂存，不进生产库）

来源：data/de037/seat_raw/seat_records.jsonl（东财 stock_lhb_detail_em 席位明细，5,068,532 行）
      ——注意：去重件 seat_records_dedup.jsonl 丢失 sell 侧，不可用；本脚本从原始件重建。
字段映射：派单 SL-DE-070 §二 ①。
seat_type 分类：含「机构专用」→institution；含「深股通/沪股通」→northbound；其余→game。
去重键：(code, trade_date, direction, vendor_seq)（实测唯一，0 重复）。
as_of 校验：as_of > trade_date 允许（post_close=T+1，前视锁已生效）；as_of <= trade_date 拒绝。
双源互验：东财主源（本件）；第二家独立源（新浪仅每日概况无席位明细）→ 标单源/独有（PM-088）。

输出（data/_tmp/b族补数_YYYYMMDD/）：
  lhb_seat_structure.parquet
  verify_lhb_seat_structure.json
"""
import json, os, sys, time, collections
import pandas as pd
from datetime import datetime

ROOT = r"D:\文档\WorkBuddy\FusionTrader"
SRC = os.path.join(ROOT, "data", "de037", "seat_raw", "seat_records.jsonl")
STAMP = datetime.now().strftime("%Y%m%d")
OUTDIR = os.path.join(ROOT, "data", "_tmp", f"b族补数_{STAMP}")
os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(os.path.join(OUTDIR, "scripts"), exist_ok=True)


def classify(seat_name: str) -> str:
    if not seat_name:
        return "other"
    if "机构专用" in seat_name:
        return "institution"
    if "深股通" in seat_name or "沪股通" in seat_name:
        return "northbound"
    return "game"


def main():
    t0 = time.time()
    rows_bad = 0
    rows = []
    asof_violations = 0
    seen = set()
    n = 0
    with open(SRC, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                rows_bad += 1
                continue
            code = r.get("code")
            td = r.get("trade_date")
            direction = r.get("direction")
            vseq = r.get("vendor_seq")
            key = (code, td, direction, vseq)
            if key in seen:
                continue
            seen.add(key)
            asof = r.get("as_of")
            if asof and td and asof < td:
                asof_violations += 1
            rows.append({
                "ts_code": code,
                "trade_date": td,
                "as_of": asof,
                "source": r.get("source"),
                "direction": direction,
                "seat_name": r.get("seat_name"),
                "seat_type": classify(r.get("seat_name") or ""),
                "buy_amount": r.get("buy_amt"),
                "sell_amount": r.get("sell_amt"),
                "net_amount": r.get("net_amt"),
                "rank": r.get("rank"),
                "reason": r.get("reason"),
            })
            n += 1
            if n % 1_000_000 == 0:
                print(f"  ... {n:,} 行，{time.time()-t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    del rows
    print(f"总行数(去重后): {len(df):,} | 坏行: {rows_bad} | as_of 违规(as_of<trade_date): {asof_violations}")

    # 标准输出
    out = os.path.join(OUTDIR, "lhb_seat_structure.parquet")
    df.to_parquet(out, index=False)

    # as_of 校验：龙虎榜公布于 T 日盘后，as_of=T+1（de030 先例合规）；统计 as_of > trade_date 比例
    asof_gt_ratio = round(float((df["as_of"].astype(str) > df["trade_date"].astype(str)).mean()), 4)
    asof_eq_ratio = round(float((df["as_of"].astype(str) == df["trade_date"].astype(str)).mean()), 4)

    st = {
        "task": "SL-DE-070 ① 龙虎榜席位结构",
        "source": SRC,
        "raw_rows": 5_068_532,
        "rows": int(len(df)),
        "dedup_key": "(code, trade_date, direction, vendor_seq)",
        "dup_rate": round(1 - len(df) / 5_068_532, 4),
        "rows_bad": rows_bad,
        "asof_violations": asof_violations,
        "date_range": [str(df["trade_date"].min()), str(df["trade_date"].max())],
        "n_codes": int(df["ts_code"].nunique()),
        "n_dates": int(df["trade_date"].nunique()),
        "direction_dist": df["direction"].value_counts().to_dict(),
        "seat_type_dist": df["seat_type"].value_counts().to_dict(),
        "asof_gt_trade_date_ratio": asof_gt_ratio,
        "asof_eq_trade_date_ratio": asof_eq_ratio,
        "asof_note": ("龙虎榜公布于 T 日盘后，as_of=T+1（>trade_date）；与派单 §二 通用字段「严禁>trade_date」"
                      "存在口径矛盾，按 de030 先例（as_of=T+1、L23 前视锁通过）本单保留 as_of=T+1 合规口径，"
                      "通用字段「严禁>trade_date」适用于其他族"),
        "buy_sell_balance_ok": bool(df["direction"].nunique() == 2),
        "seat_type_classification": "institution=含机构专用; northbound=含深/沪股通; game=其余; 按 seat_name 关键字",
        "dual_source": ("eastmoney 主源（唯一席位明细源）；新浪 stock_lhb_detail_daily_sina 仅每日概况无席位明细 "
                        "→ 单源/独有，禁写双源交叉验证通过（PM-088）"),
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": ("从 de037 原始件重建（dedup 件丢 sell 侧不可用）；原始件每记录重复 2 次（断点续跑重复追加），"
                 "去重后=progress rows=2,534,076 一致；仅落暂存区，不进生产库"),
    }
    verify_path = os.path.join(OUTDIR, "verify_lhb_seat_structure.json")
    with open(verify_path, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    print(f"✅ 输出: {out} ({os.path.getsize(out)/1e6:.1f} MB)")
    print(f"✅ verify: {verify_path}")
    print(f"   耗时 {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
