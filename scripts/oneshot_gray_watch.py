#!/usr/bin/env python3
"""scripts/oneshot_gray_watch.py —— PM-1463 方案A qa 灰度观察（只读）

观察一次性（非 resume）投递通道在真实派单下的落地证据：
  1. cron 环境是否提供 ZCODE_BIN（否则 oneshot 会静默降级回 zcode_app，灰度未生效）；
  2. state/oneshot/ 是否有 pid 状态文件（spawn 实据）；
  3. wakeup.jsonl 是否有 zcode_oneshot 通道的 delivered/skipped_duplicate 事件；
  4. sessions/qa/DONE_*.md 最近落盘；
  5. 结论：灰度已触发 / 未触发（等真实 DS-QA 单）/ 配置缺陷。

只读：不写任何文件、不改配置、不派单。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
V1 = REPO / "orchestrator/v1"
WAKE = V1 / "state" / "wakeup.jsonl"
ONESHOT_DIR = V1 / "state" / "oneshot"
QA_SESSIONS = V1 / "sessions" / "qa"
ENV_FILE = Path("/home/super/.orca/wb-sign-notify/wakeup_env.sh")


def _cron_zcode_bin() -> str:
    if not ENV_FILE.is_file():
        return "（wakeup_env.sh 不存在）"
    proc = subprocess.run(
        ["bash", "-c", f". {ENV_FILE} 2>/dev/null; printf '%s' \"${{ZCODE_BIN:-}}\""],
        capture_output=True, text=True)
    return proc.stdout.strip() or "（未设置 → oneshot 会降级，灰度失效）"


def _oneshot_states() -> list[dict]:
    out: list[dict] = []
    if not ONESHOT_DIR.is_dir():
        return out
    for p in sorted(ONESHOT_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"file": p.name, "task": d.get("task_id", "?"),
                    "stage": d.get("stage", "?"), "pid": d.get("pid"),
                    "spawned_at": d.get("spawned_at")})
    return out


def _wake_events() -> dict[str, int]:
    counts: dict[str, int] = {}
    if not WAKE.is_file():
        return counts
    for ln in WAKE.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        ch = str(d.get("channel", ""))
        if "oneshot" in ch:
            ev = str(d.get("event", "?"))
            counts[f"{ch}:{ev}"] = counts.get(f"{ch}:{ev}", 0) + 1
    return counts


def _stuck_repeats() -> list[str]:
    """同 (task, stage) 的 zcode_oneshot completed 事件 ≥3 次且 hold 卡仍在 → 卡住。"""
    if not WAKE.is_file():
        return []
    counts: dict[tuple[str, str], int] = {}
    for ln in WAKE.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if "oneshot" not in str(d.get("channel", "")) or d.get("event") != "completed":
            continue
        key = (str(d.get("task_id", "")), str(d.get("stage", "")))
        if key[0]:
            counts[key] = counts.get(key, 0) + 1
    hold_dir = V1 / "state" / "hold"
    stuck: list[str] = []
    for (tid, stage), n in counts.items():
        if n < 3:
            continue
        card = hold_dir / f"{tid}.md"
        if card.is_file():
            stuck.append(f"{tid}/{stage} ×{n}（hold 卡仍在：{card.name}）")
    return stuck


def _recent_qa_done(n: int = 5) -> list[str]:
    if not QA_SESSIONS.is_dir():
        return []
    hits = sorted(QA_SESSIONS.glob("DONE_*.md"),
                  key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    return [f"{p.name} (mtime={datetime.fromtimestamp(p.stat().st_mtime,
            tz=timezone.utc):%Y-%m-%d %H:%M}Z)" for p in hits]


def main() -> int:
    print("===== PM-1463 qa 一次性通道灰度观察（只读）=====")
    zbin = _cron_zcode_bin()
    print(f"cron ZCODE_BIN : {zbin}")
    states = _oneshot_states()
    print(f"oneshot pid 状态: {len(states)} 个")
    for s in states[:10]:
        print(f"   {s['file']}: task={s['task']} stage={s['stage']} "
              f"pid={s['pid']} spawned={s['spawned_at']}")
    events = _wake_events()
    print(f"wakeup 通道事件: {events or '（无 oneshot 事件）'}")
    done = _recent_qa_done()
    print(f"qa 最近 DONE  : {done or '（无）'}")
    # 卡住单检测：同一 (task, stage, channel) 每 5min 重复 completed ≥3 次 →
    #   DONE 收取未消费（hold 卡反复重建），不是灰度成功，需守门人/PM 介入。
    stuck = _stuck_repeats()
    if stuck:
        print(f"⚠ 疑似卡住单（completed 重复、hold 未消费）: {stuck}")
    print()

    if "未设置" in zbin or "不存在" in zbin:
        print("❌ 配置缺陷：cron 无 ZCODE_BIN，oneshot 通道会静默降级，灰度未生效")
        return 1
    if stuck:
        print("❌ 通道已触发但存在卡住单（重复 completed + hold 未消费）。"
              "灰度验收暂停：先由该线负责人清理 DONE 收取/hold，再继续计数。")
        return 1
    if not states and not events:
        print("⏸ 灰度未触发：当前无 qa 在途单派发。等真实 DS-QA 单；触发后重跑本脚本。")
        print("   触发判据：state/oneshot/*.json 出现 pid 状态 + wakeup.jsonl 出现 "
              "zcode_oneshot delivered 事件。")
        return 0
    print("✅ 灰度已触发且无卡住单。逐项核对 DONE 30min 内落盘、"
          "skipped_duplicate 不计 n；3–5 单零异常后推 dev/de/pm。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
