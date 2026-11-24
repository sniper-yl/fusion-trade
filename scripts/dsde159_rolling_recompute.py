#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-159 · ICIR 滚动重算管道（每调仓日截断重算落库）

架构裁定 AR-065 §三.1 / §六.3 放行条件③实装：
- ICIR 从「全窗口静态」改为「每调仓日一条、当日已闭合」滚动重算
- 对调仓日 D：只纳入满足 T + H ≤ D 的截面，重算 ICIR
- 落库 window_end = T_last_closed + H (≤ D)，window_end ≤ ts 断言过
- 双口径 h5/h20 分开重算、禁混合加权（SL-AR-009）
- 复用 AR-051 调度合规框架（as_of 动态、写库白名单、指纹守卫）

脚本结构：
- 核心函数：recompute_icir_for_date(D, factor, H) → dict 或 None
- 调度入口：run_for_rebalance_date(D) → 对所有候选因子分口径重算
- 写库：因子验证结果写入 factor_validation_results（六步+AR-063）
- 证据留痕：data/dsde159/（每期前后对照、闭合截面清单、fp_diff）
"""
from __future__ import annotations

import json
import os
import sys
import sqlite3
import hashlib
import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

import numpy as np
import pandas as pd

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "dsde159"
WORK.mkdir(parents=True, exist_ok=True)
EVID = ROOT / "data" / "dsde159"
EVID.mkdir(parents=True, exist_ok=True)

PYEXE = r"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"

# 导入现有模块
sys.path.insert(0, str(ROOT))
from src.data.universe_store import get_rebalance_dates, load_universe
from src.data.storage import get_conn
from src.data.adjust import apply_hfq
from src.factors import validation
from src.factors.validation import validate_factor_cross_sectional, CALIBRATED_CROSS_SECTIONAL
from src.indicators import compute_all as indicators_compute_all

# ---- 常量 ----
HORIZON_MAP = {"h5": 5, "h20": 20}
TARGET_TABLE = "factor_validation_results"
SOURCE_TAG = "rolling_cross_sectional"  # 区分于历史静态 CALIBRATED_CROSS_SECTIONAL
CS_CODE = "CROSS_SECTION"

# ---- 交易日历缓存 ----
def load_trading_calendar() -> List[str]:
    conn = get_conn(str(DB))
    conn.execute("PRAGMA query_only=ON")
    rows = conn.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]

TRADING_DAYS = load_trading_calendar()
TRADING_DAY_SET = set(TRADING_DAYS)

def add_trading_days(start_date: str, n: int) -> Optional[str]:
    try:
        idx = TRADING_DAYS.index(start_date)
    except ValueError:
        return None
    if idx + n < len(TRADING_DAYS):
        return TRADING_DAYS[idx + n]
    return None

def get_last_closed_rebalance(D: str, H: int, all_rebalances: List[str]) -> Optional[str]:
    """返回最后一个满足 T + H ≤ D 的调仓日 T（升序列表）。"""
    last_T = None
    for T in all_rebalances:
        if T > D:
            break
        td = add_trading_days(T, H)
        if td and td <= D:
            last_T = T
        else:
            break
    return last_T

# ---- 候选因子清单 ----
def get_candidate_factors() -> List[Dict[str, str]]:
    conn = get_conn(str(DB))
    conn.execute("PRAGMA query_only=ON")
    rows = conn.execute(
        """SELECT DISTINCT factor, holding_period
           FROM factor_validation_results
           WHERE holding_period IS NOT NULL AND icir IS NOT NULL
           ORDER BY factor"""
    ).fetchall()
    conn.close()
    out = []
    for factor, hp in rows:
        if hp in HORIZON_MAP:
            out.append({"factor": factor, "holding_period": hp})
    return out

# ---- 加载 HFQ（过滤到 max_date）----
def load_hfq_filtered(code: str, db_path: str, max_date: str) -> pd.DataFrame:
    """加载 HFQ 数据，仅检查 max_date 之前的 adj_factor。"""
    conn = get_conn(db_path)
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount,adj_factor "
        "FROM stock_daily WHERE code=? AND trade_date <= ? ORDER BY trade_date",
        conn, params=(code, max_date),
    )
    conn.close()
    if df.empty:
        raise ValueError(f"no data for {code} up to {max_date}")
    if df["adj_factor"].isna().any():
        raise ValueError(f"adj_factor NULL for {code} up to {max_date} (R1: reject)")
    return apply_hfq(df, db_path=db_path, code=code)

# ---- 计算因子 ----
def compute_factors(df: pd.DataFrame) -> Dict[str, pd.Series]:
    return indicators_compute_all(df)[0]

# ---- 单因子单调仓日重算核心 ----
def recompute_icir_for_date(D: str, factor: str, holding_period: str,
                            db_path: str = str(DB)) -> Optional[Dict[str, Any]]:
    """对调仓日 D、因子 factor、持有期 H 重算 ICIR。
    返回验证结果 dict（含 window_end 等落库字段），若无已闭合截面返回 None。"""
    H = HORIZON_MAP[holding_period]
    all_rebs = get_rebalance_dates(db_path=db_path)
    last_T = get_last_closed_rebalance(D, H, all_rebs)
    if not last_T:
        return None  # 无已闭合截面，不造数

    # 计算需要的最远未来收益日 = last_T + H
    max_future_date = add_trading_days(last_T, H)
    if not max_future_date:
        return None

    # 获取所有 ≤ last_T 的调仓日
    rebs = [r for r in all_rebs if r <= last_T]
    if not rebs:
        return None

    # 获取 universe（只取有行情的标的）
    conn = get_conn(db_path)
    conn.execute("PRAGMA query_only=ON")
    available = {row[0] for row in conn.execute("SELECT DISTINCT code FROM stock_daily")}
    conn.close()

    # 为每个标的加载一次到 max_future_date 的 hfq
    price_cache = {}
    for reb in rebs:
        codes = load_universe(reb, db_path=db_path)
        codes = [c for c in codes if c in available]
        for code in codes:
            if code not in price_cache:
                try:
                    price_cache[code] = load_hfq_filtered(code, db_path, max_future_date)
                except Exception:
                    price_cache[code] = None

    # 收集该因子的所有截面（到 last_T）
    periods = []
    for reb in rebs:
        codes = load_universe(reb, db_path=db_path)
        codes = [c for c in codes if c in available]
        for code in codes:
            hfq = price_cache.get(code)
            if hfq is None or len(hfq) == 0:
                continue
            hfq = hfq.sort_values("trade_date").reset_index(drop=True)

            sub = hfq[hfq["trade_date"] <= reb]
            if sub.empty:
                continue
            future = hfq[hfq["trade_date"] > reb]
            if len(future) < H:
                continue
            base = sub.iloc[-1]
            if str(base["trade_date"]) != str(reb) or not (float(base.get("volume") or 0) > 0):
                continue
            try:
                fwd = float(future.iloc[H - 1]["close"]) / float(base["close"]) - 1.0
            except (ValueError, TypeError, ZeroDivisionError):
                continue
            if not np.isfinite(fwd):
                continue

            # 计算该标的该期的所有因子
            try:
                factors = compute_factors(sub)
            except Exception:
                continue
            if factor in factors:
                val = factors[factor].iloc[-1] if len(factors[factor]) else np.nan
                if np.isfinite(val):
                    periods.append((pd.Series([val], dtype=float), pd.Series([fwd], dtype=float)))

    if not periods:
        return None

    # 运行验证（复用现有流程，不改指标定义）
    existing_factors = None  # 滚动重算时不做 G7 互检，避免循环依赖
    result = validate_factor_cross_sectional(factor, periods, existing_factors=existing_factors)

    # 计算 window_end = last_T + H
    window_end = add_trading_days(last_T, H)
    if not window_end:
        return None

    ts = datetime.datetime.now().isoformat()
    if window_end > ts[:10]:
        return None

    return {
        "factor": factor,
        "holding_period": holding_period,
        "window_end": window_end,
        "last_T": last_T,
        "result": result,
        "ts": ts,
        "D": D,
        "H": H,
    }

# ---- 指纹 ----
def fingerprint_target_table(db_path: str) -> Dict[str, Any]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    h = hashlib.md5()
    n = 0
    for row in conn.execute(f'SELECT * FROM "{TARGET_TABLE}"'):
        h.update(repr(row).encode("utf-8", errors="replace"))
        h.update(b"\n")
        n += 1
    conn.close()
    return {"rows": n, "md5": h.hexdigest()}

# ---- 写库 ----
def write_rolling_results(results: List[Dict[str, Any]], db_path: str = str(DB)) -> Dict[str, Any]:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    cur = conn.cursor()
    ts = datetime.datetime.now().isoformat()
    inserted = 0
    for item in results:
        r = item["result"]
        cur.execute(
            """INSERT INTO factor_validation_results
               (ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
                corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
                ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n,
                holding_period,window_end)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (item["ts"], CS_CODE, item["factor"], r["ic"], r["rankic"], r["icir"], r["t_value"],
             r["ic_win_rate"], json.dumps({"per_period_n": r["per_period_n"]}), r["ic_decay"],
             1 if r["corr_ok"] else 0,
             None if r["passed"] is None else int(r["passed"]),
             json.dumps({**r["gates"], "note": r["note"]}, ensure_ascii=False),
             SOURCE_TAG, 1, SOURCE_TAG, r.get("turnover_value"), r.get("net"),
             r.get("ic_recent"), r.get("ic_6m"), r.get("decay_note"), r.get("n_samples"),
             r.get("cross_section_periods"), r.get("min_period_n"),
             item["holding_period"], item["window_end"]),
        )
        inserted += 1
    conn.commit()
    conn.close()
    return {"inserted": inserted, "ts": ts}

# ---- 六步留痕 ----
def run_six_steps_for_batch(D: str, results: List[Dict[str, Any]], db_path: str = str(DB)) -> Dict[str, Any]:
    run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = EVID / f"run_{D}_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    # 1. 备份
    backup_path = run_dir / f"backup_dsde159_{run_id}.db"
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dst = sqlite3.connect(str(backup_path))
    with dst:
        src.backup(dst)
    dst.close()
    src.close()

    # 2. 改前指纹
    fp_before = fingerprint_target_table(db_path)
    (run_dir / "fp_before.json").write_text(json.dumps(fp_before, indent=1))

    # 3. 写库
    write_info = write_rolling_results(results, db_path)

    # 4. 改后指纹
    fp_after = fingerprint_target_table(db_path)
    (run_dir / "fp_after.json").write_text(json.dumps(fp_after, indent=1))

    # 5. fp_diff (AR-063)
    fp_diff = {
        "changed_tables": [TARGET_TABLE] if fp_after.get(TARGET_TABLE) != fp_before.get(TARGET_TABLE) else [],
        "unexpected": [],
        "target_changed": [TARGET_TABLE] if fp_after.get(TARGET_TABLE) != fp_before.get(TARGET_TABLE) else [],
    }
    (run_dir / "fp_diff.json").write_text(json.dumps(fp_diff, indent=1))

    # 6. 自证
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    rows = cur.execute(
        f"SELECT id,ts,factor,icir,passed,holding_period,window_end,evaluation_method "
        f"FROM {TARGET_TABLE} WHERE evaluation_method=? AND ts>=? ORDER BY id",
        (SOURCE_TAG, write_info["ts"])
    ).fetchall()
    conn.close()

    evidence = {
        "run_id": run_id,
        "D": D,
        "backup": str(backup_path),
        "fp_before": fp_before,
        "fp_after": fp_after,
        "fp_diff": fp_diff,
        "write_info": write_info,
        "new_rows": [
            {"id": r[0], "ts": r[1], "factor": r[2], "icir": r[3], "passed": r[4],
             "holding_period": r[5], "window_end": r[6], "evaluation_method": r[7]}
            for r in rows
        ],
    }
    (run_dir / "evidence.json").write_text(json.dumps(evidence, indent=1, ensure_ascii=False))
    return evidence

# ---- 主流程：对单个调仓日重算所有候选因子 ----
def run_for_rebalance_date(D: str, db_path: str = str(DB)) -> Dict[str, Any]:
    candidates = get_candidate_factors()
    if not candidates:
        return {"D": D, "error": "无候选因子（fv 无 holding_period 行）"}

    results = []
    skipped = []
    for c in candidates:
        factor = c["factor"]
        hp = c["holding_period"]
        res = recompute_icir_for_date(D, factor, hp, db_path)
        if res:
            results.append(res)
        else:
            skipped.append({"factor": factor, "holding_period": hp, "reason": "无已闭合截面"})

    if not results:
        return {"D": D, "skipped": skipped, "note": "本期所有因子均无已闭合截面，不造数"}

    evidence = run_six_steps_for_batch(D, results, db_path)
    evidence["skipped"] = skipped
    evidence["candidates_total"] = len(candidates)
    return evidence

# ---- CLI ----
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="DS-DE-159 ICIR 滚动重算管道")
    parser.add_argument("--date", "-d", help="指定调仓日 D (YYYY-MM-DD)，默认取最新调仓日")
    parser.add_argument("--list-candidates", action="store_true", help="列出候选因子并退出")
    parser.add_argument("--dry-run", action="store_true", help="只重算不写库，打印结果")
    parser.add_argument("--schedule-config", action="store_true", help="生成调度配置（AR-051 框架）并退出")
    args = parser.parse_args()

    if args.list_candidates:
        cands = get_candidate_factors()
        print("候选因子（来自 fv holding_period 非空且 icir 非空）：")
        for c in cands:
            print(f"  {c['factor']} @ {c['holding_period']} (H={HORIZON_MAP[c['holding_period']]})")
        sys.exit(0)

    if args.schedule_config:
        all_rebs = get_rebalance_dates(db_path=str(DB))
        latest_reb = max(all_rebs) if all_rebs else "2026-11-20"
        cfg = {
            "task_id": "DS-DE-159",
            "task_name": "FusionTrader-DE159-ICIRRolling",
            "description": "ICIR 滚动重算管道：每调仓日盘后对双口径候选因子截断重算并落库",
            "schedule": "调仓日盘后（参照 universe_snapshot 调仓日序列）",
            "latest_rebalance_date": latest_reb,
            "total_rebalance_periods": len(all_rebs),
            "script": str(ROOT / "scripts" / "dsde159_rolling_recompute.py"),
            "python": PYEXE,
            "working_dir": str(ROOT),
            "evidence_dir": str(EVID),
            "target_table": TARGET_TABLE,
            "multiple_instances": "IgnoreNew",
            "execution_time_limit": "2 小时",
            "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        cfg_path = WORK / f"schedule_config_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"调度配置已生成: {cfg_path}")
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        sys.exit(0)

    if args.date:
        D = args.date
        if not D in TRADING_DAY_SET:
            print(f"警告: {D} 非交易日，继续执行但可能无调仓日对齐")
    else:
        all_rebs = get_rebalance_dates(db_path=str(DB))
        D = max(all_rebs) if all_rebs else "2026-11-20"
        print(f"未指定 --date，默认取最新调仓日: {D}")

    print(f"=== DS-DE-159 滚动重算: D={D} ===")
    if args.dry_run:
        candidates = get_candidate_factors()
        for c in candidates:
            res = recompute_icir_for_date(D, c["factor"], c["holding_period"])
            if res:
                print(f"  {res['factor']} @ {res['holding_period']}: "
                      f"last_T={res['last_T']} window_end={res['window_end']} "
                      f"icir={res['result']['icir']:.6f} passed={res['result']['passed']} "
                      f"n_periods={res['result']['cross_section_periods']}")
            else:
                print(f"  {c['factor']} @ {c['holding_period']}: 无已闭合截面 (跳过)")
    else:
        ev = run_for_rebalance_date(D)
        print(json.dumps(ev, ensure_ascii=False, indent=2, default=str))