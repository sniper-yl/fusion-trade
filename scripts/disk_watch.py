#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""磁盘监控（顾问规格-磁盘备份防爆盘-MUSE.md 第 4 条）。

每 5 分钟跑一轮（cron 建议见报告，未擅自改 crontab）：
  可用 <150G 预警（WARN）、<100G 急报（CRIT）。
  - 状态恒写告警文件 data/disk_watch_alert.json（可达通道 + 留痕）；
  - WARN/CRIT 时写 data/guard_alerts.log（经 _net_guard，配 NOTIFY_CMD 可推送），
    同等级 1 小时内不重复刷日志，等级变化立即记；
  - 默认 dry-run：只报不删。--apply 且 CRIT 时才自动清最老定时备份，
    删到可用回到 100G 以上即停（候选口径见 backup_guard.plan_cleanup，
    红线三库永不碰）。WARN 即使 --apply 也不删，只预警。

用法：
  python3 scripts/disk_watch.py                 # 查一轮，写状态文件
  python3 scripts/disk_watch.py --apply         # CRIT 时自动清最老定时备份
  python3 scripts/disk_watch.py --warn-gb 9999  # 模拟低空间实测
退出码：默认恒 0（监控本身跑通即成功，避免 cron 误报）；--strict-exit 时
OK=0 / WARN=1 / CRIT=2。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backup_guard as bg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_ALERT_FILE = DATA / "disk_watch_alert.json"
RELOG_INTERVAL_S = 3600  # 同等级重复告警最小间隔


def run(path: str | Path = DATA, root: str | Path = DATA,
        warn_gb: float = bg.WARN_FREE_GB, crit_gb: float = bg.CRIT_FREE_GB,
        alert_file: str | Path = DEFAULT_ALERT_FILE,
        log_file: str | Path | None = None,
        apply: bool = False) -> dict:
    free = bg.free_gb(path)
    level = "CRIT" if free < crit_gb else ("WARN" if free < warn_gb else "OK")
    state: dict = {
        "ts": dt.datetime.now().isoformat(timespec="seconds"),
        "path": str(path), "free_gb": round(free, 2), "level": level,
        "warn_gb": warn_gb, "crit_gb": crit_gb, "apply": apply,
        "candidates": [], "candidate_gb": 0.0, "removed": [], "freed_gb": 0.0,
    }

    # WARN/CRIT 才扫描候选（OK 时保持 5 分钟一轮的轻量）
    plan = None
    if level in ("WARN", "CRIT"):
        plan = bg.plan_cleanup(root)
        state["candidates"] = [
            {"path": c["path"], "size_gb": round(c["size"] / bg._GB, 2),
             "mtime": c["mtime_iso"], "age_days": c["age_days"], "reason": c["reason"]}
            for c in plan["candidates"]]
        state["candidate_gb"] = plan["candidate_gb"]

    if apply and level == "CRIT" and plan is not None:
        res = bg.apply_cleanup(plan, root=root,
                               max_free_target_gb=crit_gb, log_file=log_file)
        state["removed"] = res["removed"]
        state["freed_gb"] = res["freed_gb"]
        state["free_gb_after"] = round(bg.free_gb(path), 2)

    # 告警日志：等级变化或距上次同等级告警超 1 小时才写，防 5 分钟刷屏
    alert_file = Path(alert_file)
    prev = {}
    try:
        prev = json.loads(alert_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prev = {}
    now_s = time.time()
    last_alert_s = prev.get("last_alert_epoch", 0)
    if level in ("WARN", "CRIT") and (
            prev.get("level") != level or now_s - last_alert_s >= RELOG_INTERVAL_S):
        bg.alert(level,
                 f"磁盘监控：可用 {free:.1f}G（WARN<{warn_gb:.0f}G / CRIT<{crit_gb:.0f}G）"
                 f"→ {level}；定时备份候选 {len(state['candidates'])} 项"
                 f"约 {state['candidate_gb']}G"
                 + (f"；已自动清理 {len(state['removed'])} 项释放 {state['freed_gb']}G"
                    if state["removed"] else
                    "；未自动删除（需 --apply 且 CRIT）" if not apply else ""),
                 log_file)
        last_alert_s = now_s
    state["last_alert_epoch"] = last_alert_s

    alert_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = alert_file.with_suffix(alert_file.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(alert_file)
    return state


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="磁盘监控（<150G 预警 / <100G 急报）")
    ap.add_argument("--path", default=str(DATA), help="监控的挂载路径（默认 data/）")
    ap.add_argument("--root", default=str(DATA), help="定时备份扫描根（默认 data/）")
    ap.add_argument("--warn-gb", type=float, default=bg.WARN_FREE_GB)
    ap.add_argument("--crit-gb", type=float, default=bg.CRIT_FREE_GB)
    ap.add_argument("--alert-file", default=str(DEFAULT_ALERT_FILE))
    ap.add_argument("--log-file", default=None,
                    help="告警日志（默认经 _net_guard 写 data/guard_alerts.log）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="只报不删（默认）")
    g.add_argument("--apply", action="store_true",
                   help="CRIT 时自动清最老定时备份到可用>=急报线")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict-exit", action="store_true",
                    help="退出码按等级：OK=0 WARN=1 CRIT=2（默认恒 0）")
    args = ap.parse_args(argv)

    state = run(path=args.path, root=args.root, warn_gb=args.warn_gb,
                crit_gb=args.crit_gb, alert_file=args.alert_file,
                log_file=args.log_file, apply=args.apply)
    if args.json:
        print(json.dumps(state, ensure_ascii=False))
    else:
        print(f"[disk_watch] 可用 {state['free_gb']}G → {state['level']}"
              f"（WARN<{args.warn_gb:.0f}G / CRIT<{args.crit_gb:.0f}G）；"
              f"候选 {len(state['candidates'])} 项约 {state['candidate_gb']}G；"
              f"状态文件 {args.alert_file}")
        for c in state["candidates"]:
            print(f"  候选：{c['path']}（{c['size_gb']}G，{c['mtime']}，{c['reason']}）")
        if state["removed"]:
            print(f"[disk_watch] 已自动清理 {len(state['removed'])} 项，"
                  f"释放 {state['freed_gb']}G，可用回升至 {state.get('free_gb_after')}G")
        elif args.apply and state["level"] == "WARN":
            print("[disk_watch] WARN 级不自动删除，仅预警；CRIT + --apply 才清最老备份。")
    if args.strict_exit:
        return {"OK": 0, "WARN": 1, "CRIT": 2}[state["level"]]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
