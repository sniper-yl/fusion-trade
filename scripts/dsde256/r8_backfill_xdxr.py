#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-256 · A批 stock_xdxr_event 增量回补（R-8）

纪律（派单 §二.3 / §五续令① R-8）：
- 禁 to_sql(if_exists="replace")（删表重建，砸 5.1 万历史行）
- 只增量 INSERT 新行；禁 DELETE / 禁重建 / 禁 ALTER
- 每表前后 MAX+COUNT 留痕
- 禁造数（R1）：端点失败如实 RED

用法：
  python3 r8_backfill_xdxr.py analyze   # 只读：拉取+差集分析，不写库
  python3 r8_backfill_xdxr.py apply     # 写库：备份→副本验证→生产增量INSERT→前后对照
"""
import hashlib
import json
import sqlite3
import sys
import time
import traceback
from pathlib import Path

import akshare as ak
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 仓库根（depth-2），from scripts import 需要
from scripts import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
EVIDENCE = ROOT / "data" / "dsde256"
SCRIPT_DIR = ROOT / "scripts" / "dsde256"
EVIDENCE.mkdir(parents=True, exist_ok=True)

# 需要增量回补的报告期（近期可能新增披露的期）
PERIODS = ["20260930", "20260630"]

RENAME_MAP = {
    "报告期": "report_period",
    "送转股份-送转总比例": "bonus_total_ratio",
    "送转股份-送转比例": "bonus_ratio",
    "送转股份-转股比例": "convert_ratio",
    "现金分红-现金分红比例": "cash_dividend_ratio",
    "现金分红-股息率": "dividend_yield",
    "每股收益": "eps",
    "每股净资产": "bps",
    "每股公积金": "capital_reserve",
    "每股未分配利润": "undistributed_profit",
    "净利润同比增长": "net_profit_yoy",
    "总股本": "total_shares",
    "预案公告日": "plan_announce_date",
    "股权登记日": "record_date",
    "除权除息日": "ex_date",
    "方案进度": "plan_status",
    "最新公告日期": "latest_announce_date",
}

# 目标表列（与现生产库 stock_xdxr_event 14 列一致，无 source_tag）
TARGET_COLS = ["code", "name", "report_period", "event_type",
               "bonus_total_ratio", "bonus_ratio", "convert_ratio",
               "cash_dividend_ratio", "dividend_yield",
               "plan_announce_date", "record_date", "ex_date",
               "plan_status", "latest_announce_date"]


def add_prefix(code):
    code = str(code).zfill(6)
    if code.startswith(("6", "5")):
        return "sh." + code
    elif code.startswith(("0", "3", "2", "1")):
        return "sz." + code
    elif code.startswith(("8", "4", "9")):
        return "bj." + code
    return code


def classify_event(row):
    if pd.notna(row.get("cash_dividend_ratio")) and row["cash_dividend_ratio"] > 0:
        return "分红"
    if pd.notna(row.get("bonus_ratio")) and row["bonus_ratio"] > 0:
        return "送股"
    if pd.notna(row.get("convert_ratio")) and row["convert_ratio"] > 0:
        return "转增"
    if pd.notna(row.get("bonus_total_ratio")) and row["bonus_total_ratio"] > 0:
        return "送转"
    return "除权除息"


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_and_clean():
    """拉取并清洗，返回清洗后的 DataFrame（含所有期 concat）"""
    print(f"[fetch] 拉取报告期 {PERIODS} ...", flush=True)
    dfs = []
    fetch_log = []
    for period in PERIODS:
        ts = time.strftime("%H:%M:%S")
        try:
            df = ak.stock_fhps_em(date=period)
            if df is None or df.empty:
                fetch_log.append({"period": period, "status": "empty", "rows": 0, "error": ""})
                print(f"  {period}: 空返回", flush=True)
                continue
            df["报告期"] = period
            df["code"] = df["代码"].apply(add_prefix)
            if "name" not in df.columns:
                df["name"] = df["名称"] if "名称" in df.columns else None
            df = df.rename(columns=RENAME_MAP)
            for old, new in RENAME_MAP.items():
                if old in df.columns and new not in df.columns:
                    df = df.rename(columns={old: new})
            df = df.drop(columns=[c for c in ["代码", "名称"] if c in df.columns], errors="ignore")
            df["event_type"] = df.apply(classify_event, axis=1)
            df = df.dropna(subset=["code", "ex_date"])
            df = df.drop_duplicates(subset=["code", "ex_date", "event_type"], keep="first")
            # 只保留目标列
            out = df[[c for c in TARGET_COLS if c in df.columns]].copy()
            fetch_log.append({"period": period, "status": "ok", "rows": len(out), "error": ""})
            print(f"  {period}: {len(out)} 行", flush=True)
            dfs.append(out)
        except Exception as e:
            fetch_log.append({"period": period, "status": "fail", "rows": 0, "error": str(e)})
            print(f"  {period}: FAIL {type(e).__name__}: {e}", flush=True)
            traceback.print_exc()
        time.sleep(0.3)

    fetch_log_path = EVIDENCE / "r8_fetch_log.json"
    fetch_log_path.write_text(json.dumps(fetch_log, ensure_ascii=False, indent=2), encoding="utf-8")

    if not dfs:
        print("[fetch] 全部期拉取失败，如实 RED", flush=True)
        return pd.DataFrame(columns=TARGET_COLS)
    return pd.concat(dfs, ignore_index=True)


def analyze(conn, fetched):
    """只读差集分析：返回将插入的新行"""
    if fetched.empty:
        print("[analyze] 拉取数据为空，无可回补", flush=True)
        return pd.DataFrame(columns=TARGET_COLS)

    existing_keys = set()
    for (code, ex_date, et) in conn.execute(
        "SELECT code, ex_date, event_type FROM stock_xdxr_event"
    ).fetchall():
        existing_keys.add((str(code), str(ex_date), str(et)))

    fetched = fetched.copy()
    fetched["_key"] = fetched["code"].astype(str) + "|" + fetched["ex_date"].astype(str) + "|" + fetched["event_type"].astype(str)
    existing_key_set = {"|".join(k) for k in existing_keys}
    new_mask = ~fetched["_key"].isin(existing_key_set)
    new_rows = fetched[new_mask].drop(columns=["_key"]).copy()

    print(f"[analyze] 拉取 {len(fetched)} 行，库中已有键 {len(existing_key_set)}，新行 {len(new_rows)}", flush=True)
    if len(new_rows) > 0:
        print(f"[analyze] 新行 ex_date 范围: {new_rows['ex_date'].min()} ~ {new_rows['ex_date'].max()}", flush=True)
        print(f"[analyze] 新行 report_period 分布: {new_rows['report_period'].value_counts().to_dict()}", flush=True)
        print("[analyze] 新行样例（前5）:", flush=True)
        print(new_rows.head(5).to_string(), flush=True)
    return new_rows


def apply_backfill(new_rows):
    """写库：备份→副本验证→生产增量INSERT→前后对照"""
    ts = time.strftime("%Y%m%d_%H%M%S")
    before_count = sqlite3.connect(f"file:{DB}?mode=ro", uri=True).execute(
        "SELECT COUNT(*), MIN(ex_date), MAX(ex_date) FROM stock_xdxr_event"
    ).fetchone()
    before_md5 = md5_file(DB)
    print(f"[before] 行数={before_count[0]}, ex_date {before_count[1]}~{before_count[2]}, md5={before_md5}", flush=True)

    # 备份
    backup = db_snapshot.snapshot(DB, EVIDENCE, "backup_xdxr", keep=2)
    print(f"[1/4] 备份完成: {backup.name}, md5={md5_file(backup)}", flush=True)

    # 副本验证
    replica = EVIDENCE / f"replica_xdxr_{ts}.db"
    db_snapshot.replica(backup, replica)
    rconn = sqlite3.connect(str(replica), timeout=30)
    rconn.execute("PRAGMA busy_timeout=30000")
    try:
        rconn.execute("begin immediate")
        rows = [tuple(None if pd.isna(v) else v for v in row) for row in new_rows[TARGET_COLS].itertuples(index=False, name=None)]
        rconn.executemany(
            "INSERT INTO stock_xdxr_event (code, name, report_period, event_type, "
            "bonus_total_ratio, bonus_ratio, convert_ratio, cash_dividend_ratio, dividend_yield, "
            "plan_announce_date, record_date, ex_date, plan_status, latest_announce_date) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        cnt = rconn.execute("SELECT COUNT(*) FROM stock_xdxr_event").fetchone()[0]
        assert cnt == before_count[0] + len(new_rows), f"副本行数 {cnt} != 预期 {before_count[0] + len(new_rows)}"
        rconn.commit()
        print(f"[2/4] 副本验证通过：{len(new_rows)} 行增量，总行数 {cnt}", flush=True)
    except Exception as e:
        rconn.rollback()
        print(f"[2/4] 副本验证失败: {e}", file=sys.stderr, flush=True)
        raise
    finally:
        rconn.close()

    # 生产库写入
    pconn = sqlite3.connect(str(DB), timeout=30)
    pconn.execute("PRAGMA busy_timeout=30000")
    try:
        pconn.execute("begin immediate")
        rows = [tuple(None if pd.isna(v) else v for v in row) for row in new_rows[TARGET_COLS].itertuples(index=False, name=None)]
        pconn.executemany(
            "INSERT INTO stock_xdxr_event (code, name, report_period, event_type, "
            "bonus_total_ratio, bonus_ratio, convert_ratio, cash_dividend_ratio, dividend_yield, "
            "plan_announce_date, record_date, ex_date, plan_status, latest_announce_date) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        pconn.commit()
        print(f"[3/4] 生产库增量 INSERT {len(new_rows)} 行完成", flush=True)
    except Exception as e:
        pconn.rollback()
        print(f"[3/4] 生产库写入失败已回滚: {e}", file=sys.stderr, flush=True)
        raise
    finally:
        pconn.close()

    # 前后对照
    after = sqlite3.connect(f"file:{DB}?mode=ro", uri=True).execute(
        "SELECT COUNT(*), MIN(ex_date), MAX(ex_date) FROM stock_xdxr_event"
    ).fetchone()
    after_md5 = md5_file(DB)
    print(f"[4/4] after 行数={after[0]}, ex_date {after[1]}~{after[2]}, md5={after_md5}", flush=True)

    # 留痕
    record = {
        "ts": ts,
        "before": {"count": before_count[0], "min_ex_date": before_count[1], "max_ex_date": before_count[2], "md5": before_md5},
        "after": {"count": after[0], "min_ex_date": after[1], "max_ex_date": after[2], "md5": after_md5},
        "inserted": len(new_rows),
        "backup": str(backup),
        "backup_md5": md5_file(backup),
        "periods": PERIODS,
    }
    (EVIDENCE / f"r8_before_after_{ts}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[done] 增量回补完成，留痕 r8_before_after_{ts}.json", flush=True)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "analyze"
    print(f"=== DS-DE-256 R-8 stock_xdxr_event 增量回补（{mode}）===", flush=True)
    ts_anchor = time.strftime("%s")
    print(f"[anchor] epoch={ts_anchor}", flush=True)

    fetched = fetch_and_clean()
    # 保存拉取结果
    fetched_path = EVIDENCE / "r8_fetched_raw.csv"
    fetched.to_csv(fetched_path, index=False)
    print(f"[fetch] 原始拉取已存 {fetched_path}", flush=True)

    ro_conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    new_rows = analyze(ro_conn, fetched)
    ro_conn.close()

    if mode == "analyze":
        print("[analyze] 模式结束，未写库", flush=True)
        return
    if mode == "apply":
        if new_rows.empty:
            print("[apply] 无新行，跳过写库", flush=True)
            return
        apply_backfill(new_rows)


if __name__ == "__main__":
    main()
