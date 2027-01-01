#!/usr/bin/env python3
"""scripts/progress.py —— 角色进度自报（执行过程可见性的事件写入端）。

角色在开工/换阶段/长任务每段/交付前跑一次，把「我正在干什么」写进
虚拟团队/流转/_queue/_log/progress-YYYY-MM-DD.jsonl（append-only），
scripts/live_status.py 每分钟汇总进 LIVE.md / 工作台 /live。

用法：
  .venv/bin/python scripts/progress.py --role qa --tid SL-QA-171 --phase "跑 C1 screen 第2遍"
  .venv/bin/python scripts/progress.py --role 守门人 --phase "粗评 SL-DEV-071" --pct 60
  .venv/bin/python scripts/progress.py --tail 10
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roles_registry as rr  # noqa: E402

LOG_DIR = rr.REPO / "虚拟团队" / "流转" / "_queue" / "_log"
TZ = ZoneInfo("Asia/Shanghai")


def progress_file(day: datetime | None = None) -> Path:
    d = (day or datetime.now(TZ)).strftime("%Y-%m-%d")
    return LOG_DIR / f"progress-{d}.jsonl"


def report(role_name: str, phase: str, tid: str = "", pct=None, note: str = "") -> dict:
    role = rr.resolve(role_name)
    rec = {"ts": datetime.now(TZ).isoformat(timespec="seconds"),
           "role": role["code"], "name_cn": role["name_cn"],
           "tid": tid or None, "phase": phase, "pct": pct, "note": note or None}
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with progress_file().open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="角色进度自报 → LIVE 实时状态板")
    p.add_argument("--role", help="角色代码或中文名，如 qa / 守门人")
    p.add_argument("--phase", help="当前阶段一句话，如「跑回归测试」")
    p.add_argument("--tid", default="", help="单号（可选）")
    p.add_argument("--pct", type=float, default=None, help="完成百分比 0-100（可选）")
    p.add_argument("--note", default="")
    p.add_argument("--tail", type=int, default=0, help="只看最近 N 条自报")
    args = p.parse_args(argv)
    if args.tail:
        f = progress_file()
        lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
        for ln in lines[-args.tail:]:
            print(ln)
        return 0
    if not args.role or not args.phase:
        p.error("--role 与 --phase 必填（或用 --tail N 查看）")
    try:
        rec = report(args.role, args.phase, args.tid, args.pct, args.note)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"[progress] {rec['name_cn']}({rec['role']}) {rec['tid'] or '-'}：{rec['phase']}"
          "（已写入，LIVE.md 下一分钟刷新可见）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
