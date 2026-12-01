#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-155 · TDX 本地数据每日定期更新入库 + 未更新检测提示 · 统一入口。

用法：
  python scripts/dsde155/dsde155_main.py --once
    每日定时触发（短进程）：R-1 日线增量入库 + R-2 分钟线检测 + R-3 维度刷新（trade_calendar daily）
                             + R-4 全量检测提示 + 写首跑证据
  python scripts/dsde155/dsde155_main.py --dimension industry [--commit]
    R-3 手动/按周刷新单类维度数据（默认 dry-run，--commit 真写库）
  python scripts/dsde155/dsde155_main.py --dimension all [--commit]
    R-3 全部维度刷新
  python scripts/dsde155/dsde155_main.py --dimension detect-only
    R-3 仅检测（不写库），落 data/dsde155/dimension_detect_{ts}.json
  python scripts/dsde155/dsde155_main.py --daily [--force-start 2026-11-21] [--force-end 2026-11-23]
    R-1 日线增量入库（首跑补缺口 / 常态化增量）
  python scripts/dsde155/dsde155_main.py --minute-check
    R-2 分钟线现状核实（一次性，落 minute_status_check.json）

硬边界（与派单 §三一致）：
  - 不造数（R1）：本地无数据 → 如实登记 no_data，不填 0/NULL 占位
  - 不改业务代码：复用 tdx_source / universe_store / parse_minute_store，新增的只是调度脚本
  - 写库走 DS-DE-008 六步：备份→副本验证→主库→前后指纹→差异核对→新锚点
  - 不改既有业务计划任务（RealtimePoll/DSDE116/DSDE118/DSDE119 触发器一律不动）
  - 不装包、不常驻
  - 检测只读（R-4）：只读本地文件与库，不做写入修复
"""
import argparse
import json
import sys
import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)

from scripts.dsde155 import daily_update, minute_update, dimension_update, detect


def load_cfg() -> dict:
    p = ROOT / "config/dsde155/dsde155_update.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def now_ts() -> str:
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def cmd_once(cfg: dict, args):
    """--once：每日定时触发，短进程完成。
    非交易日（data/de030/trade_calendar_hist.json 判定）→ no-op，仅落日志。
    """
    ts = now_ts()
    out_dir = ROOT / "data/dsde155"
    out_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.date.today().isoformat()
    cal_json = ROOT / cfg["detect"]["trade_calendar_json"]
    trade_dates = set(json.loads(cal_json.read_text(encoding="utf-8"))["trade_dates"])
    is_trading_day = today in trade_dates

    print("=" * 60)
    print(f"DS-DE-155 --once 触发 ({ts}) · 今天={today} · 交易日={is_trading_day}")
    print("=" * 60)

    if not is_trading_day:
        no_op = {"status": "no_op", "reason": "non_trading_day", "today": today}
        (out_dir / f"no_op_{ts}.json").write_text(
            json.dumps(no_op, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[R-5] 非交易日（{today} 不在交易日历），no-op，未写库。日志落 {out_dir / f'no_op_{ts}.json'}")
        return 0

    # R-1 日线增量入库
    if cfg["daily"].get("enabled"):
        result = daily_update.run_daily_incremental(cfg, out_dir, ts)
        (out_dir / f"daily_result_{ts}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[R-1] 结果: {result.get('status')}")
    else:
        print("[R-1] daily.enabled=false，跳过")

    # R-2 分钟线检测 + 增量写入（SL-DE-133 R-1/R-2）
    if cfg["minute"].get("enabled"):
        try:
            hints = minute_update.detect_minute_freshness(cfg, out_dir, ts,
                                                           trade_calendar=sorted(trade_dates),
                                                           today=today)
            (out_dir / f"minute_detect_{ts}.json").write_text(
                json.dumps({"hints": hints}, ensure_ascii=False, indent=2), encoding="utf-8")
            severities = [h.get("severity") for h in hints]
            if any(s == "critical" for s in severities):
                print(f"[R-2] 检测发现 critical 滞后（{severities}），跳过写入，保护 min_bar")
            else:
                policy = cfg["minute"].get("policy", "detect_only")
                if policy == "incremental_import":
                    res = minute_update.import_minute_incremental(cfg, out_dir, ts)
                    print(f"[R-2] 增量写入完成: {res.get('rows_inserted_or_replaced')} 行")
                else:
                    print(f"[R-2] policy={policy}，未执行增量写入（仅检测）")
        except Exception as e:
            print(f"[R-2] 检测/写入异常: {e}")

    # R-3 维度刷新（trade_calendar daily 项 + 已启用的其他映射）
    if cfg["dimension"].get("enabled"):
        dim_results = dimension_update.run_dimension_refresh(cfg, out_dir, ts,
                                                              commit=True)
        (out_dir / f"dimension_result_{ts}.json").write_text(
            json.dumps(dim_results, ensure_ascii=False, indent=2), encoding="utf-8")
        for k, v in dim_results.items():
            print(f"[R-3] {k}: {v.get('status')}")

    # R-4 全量检测提示
    if cfg["detect"].get("enabled"):
        local_latest_map = {}
        db_latest_map = {}
        if cfg["daily"].get("enabled"):
            codes = daily_update.load_code_set(cfg["daily"]["code_set"]["a_list_cache"])
            local_latest_map["daily"] = daily_update.local_latest_date(
                codes, cfg["daily"]["source"]["tdx_dir"])
            db_latest_map["stock_daily"] = daily_update.db_latest_date(
                cfg["daily"]["db"]["db_path"])
        if cfg["minute"].get("enabled"):
            ev = minute_update.check_minute_status(cfg, out_dir, ts)
            local_latest_map["minute_1m"] = ev["local"]["local_latest_date"]
            local_latest_map["minute_5m"] = ev["local"]["local_latest_date"]
            db_latest_map["min_bar"] = None  # min_bar=0 行（设计口径，detect_only）
        hints = detect.detect_all(cfg, out_dir, ts,
                                  today=today,
                                  trade_calendar=sorted(trade_dates),
                                  local_latest_map=local_latest_map,
                                  db_latest_map=db_latest_map)
        (out_dir / f"detect_result_{ts}.json").write_text(
            json.dumps({"hints": hints}, ensure_ascii=False, indent=2), encoding="utf-8")

    # 首跑证据：边界 mtime（业务代码未动）
    boundary_files = [
        "src/data/sources/tdx_source.py",
        "src/data/universe_store.py",
        "src/data/quality.py",
        "scripts/de_tdx_daily_incr_1109_1119.py",
        "scripts/dsde117_import_1120.py",
        "scripts/import_minute_full.py",
        "scripts/parse_minute_store.py",
    ]
    mtime = {}
    for f in boundary_files:
        p = ROOT / f
        if p.exists():
            mtime[f] = datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
    (out_dir / f"boundary_mtime_{ts}.json").write_text(
        json.dumps(mtime, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 60)
    print(f"DS-DE-155 --once 完成 ({ts})，证据落 data/dsde155/")
    print("=" * 60)
    return 0


def cmd_dimension(cfg: dict, args):
    """--dimension industry|all|detect-only"""
    ts = now_ts()
    out_dir = ROOT / "data/dsde155"
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.dimension == "detect-only":
        hints = dimension_update.detect_dimension(cfg, out_dir, ts)
        print(json.dumps(hints, ensure_ascii=False, indent=2))
        return 0
    if args.dimension == "all":
        ids = [m["id"] for m in cfg["dimension"]["mappings"]]
    else:
        ids = [args.dimension]
    results = dimension_update.run_dimension_refresh(cfg, out_dir, ts,
                                                       mapping_ids=ids,
                                                       commit=args.commit)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def cmd_daily(cfg: dict, args):
    """--daily [--force-start] [--force-end]"""
    ts = now_ts()
    out_dir = ROOT / "data/dsde155"
    out_dir.mkdir(parents=True, exist_ok=True)
    result = daily_update.run_daily_incremental(cfg, out_dir, ts,
                                                 force_start=args.force_start,
                                                 force_end=args.force_end)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_minute_check(cfg: dict, args):
    """--minute-check：一次性现状核实"""
    ts = now_ts()
    out_dir = ROOT / "data/dsde155"
    out_dir.mkdir(parents=True, exist_ok=True)
    ev = minute_update.check_minute_status(cfg, out_dir, ts)
    print(json.dumps(ev, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description="DS-DE-155 统一入口")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="每日定时触发（R-1+R-2+R-3+R-4）")
    group.add_argument("--dimension", help="industry|all|detect-only")
    group.add_argument("--daily", action="store_true", help="R-1 日线增量入库")
    group.add_argument("--minute-check", action="store_true", help="R-2 现状核实")
    parser.add_argument("--force-start", help="R-1 强制起始日期 YYYY-MM-DD")
    parser.add_argument("--force-end", help="R-1 强制结束日期 YYYY-MM-DD")
    parser.add_argument("--commit", action="store_true",
                        help="R-3 维度刷新真写库（默认 dry-run）")
    args = parser.parse_args()

    cfg = load_cfg()
    if args.once:
        return cmd_once(cfg, args)
    if args.dimension:
        return cmd_dimension(cfg, args)
    if args.daily:
        return cmd_daily(cfg, args)
    if args.minute_check:
        return cmd_minute_check(cfg, args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
