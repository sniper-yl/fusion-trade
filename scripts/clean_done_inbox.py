#!/usr/bin/env python3
"""scripts/clean_done_inbox.py —— DONE 收取台账清理（DS-DEV-337 T7 / 设计 §4.12 G6）

`state/done_inbox/<单号>__<阶段>.json` 是 v1bridge 收取 DONE 时写的骨架态回执索引。
330 P3 遗留：结案归档后 inbox 记录无人清，目录单调膨胀。本脚本**只清已结案单**：

  1. `tasks/done/<tid>.json` 或 `tasks/archive/<tid>_*.json` 存在 → 该单已结案；
  2. 对应 `state/done_inbox/<tid>__*.json` 先移入 `state/receipts/inbox/`（留痕，不删）；
  3. 可选 `--purge N` 再按时间戳删除 receipts/inbox 下超过 N 天的文件（默认不删）。

安全：
  · 只动 `orchestrator/v1/state/done_inbox/**` → `state/receipts/inbox/**`；
  · 绝不写台账/索引；绝不碰 `state/wakeup.jsonl` / `escalations.jsonl` / PENDING/DONE 源文件；
  · 在办单（check/dev/test/pm-review/...）**跳过**；
  · 默认 dry-run 预览，`--apply` 才移动。

用法：
  python3 scripts/clean_done_inbox.py
  python3 scripts/clean_done_inbox.py --apply
  python3 scripts/clean_done_inbox.py --apply --purge 30   # 归档后再清 30 天前留痕
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
V1 = REPO / "orchestrator" / "v1"
INBOX = V1 / "state" / "done_inbox"
ARCHIVE = V1 / "state" / "receipts" / "inbox"
TASKS = V1 / "tasks"
DONE_DIRS = ("done", "archive")


def _task_ids_settled() -> set[str]:
    """已结案单号集合：tasks/done/*.json 与 tasks/archive/*_*.json。"""
    out: set[str] = set()
    for name in DONE_DIRS:
        d = TASKS / name
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            # archive 文件名形如 DS-DEV-336_20261216013333.json
            stem = p.stem
            tid = stem.split("_", 1)[0] if name == "archive" else stem
            out.add(tid)
            # 也记完整 stem，便于 inbox 前缀匹配
            out.add(stem)
    # 卡片内 task_id 更权威
    for name in DONE_DIRS:
        d = TASKS / name
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                tid = str(obj.get("task_id") or "").strip()
                if tid:
                    out.add(tid)
            except (OSError, ValueError):
                pass
    return out


def _tid_from_inbox_name(name: str) -> str | None:
    """done_inbox 文件名为 `<单号>__<阶段>.json` 或旧式 `<单号>.json`。"""
    if not name.endswith(".json"):
        return None
    stem = name[:-5]
    if "__" in stem:
        return stem.rsplit("__", 1)[0]
    return stem


def scan(apply: bool = False, purge_days: int | None = None,
         now: float | None = None) -> dict:
    now = now if now is not None else time.time()
    settled = _task_ids_settled()
    moved: list[str] = []
    skipped_open: list[str] = []
    skipped_unknown: list[str] = []
    deleted: list[str] = []

    if INBOX.is_dir():
        ARCHIVE.mkdir(parents=True, exist_ok=True)
        for p in sorted(INBOX.glob("*.json")):
            tid = _tid_from_inbox_name(p.name)
            if not tid:
                skipped_unknown.append(p.name)
                continue
            if tid not in settled:
                # 兼容：inbox 名可能含后缀变体，再用前缀匹配
                if not any(tid.startswith(s) or s.startswith(tid) for s in settled if s):
                    skipped_open.append(p.name)
                    continue
            if apply:
                dest = ARCHIVE / p.name
                if dest.exists():
                    dest = ARCHIVE / f"{p.stem}_{int(now)}.json"
                shutil.move(str(p), str(dest))
                moved.append(str(dest.relative_to(REPO)))
            else:
                moved.append(f"[dry]{p.relative_to(REPO)}")
    else:
        skipped_unknown.append("(no done_inbox dir)")

    if purge_days is not None and purge_days >= 0 and ARCHIVE.is_dir():
        cutoff = now - float(purge_days) * 86400.0
        for p in sorted(ARCHIVE.glob("*.json")):
            try:
                if p.stat().st_mtime < cutoff:
                    if apply:
                        p.unlink()
                        deleted.append(str(p.relative_to(REPO)))
                    else:
                        deleted.append(f"[dry]{p.relative_to(REPO)}")
            except OSError:
                pass

    return {
        "apply": bool(apply),
        "settled_tasks": len({t for t in settled if "__" not in t and not t.endswith(".json")}),
        "inbox_before": len(list(INBOX.glob("*.json"))) if INBOX.is_dir() else 0,
        "moved": moved,
        "skipped_open": skipped_open,
        "skipped_unknown": skipped_unknown,
        "purged": deleted,
        "purge_days": purge_days,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="清理已结案单的 done_inbox（T7）")
    ap.add_argument("--apply", action="store_true",
                    help="真正移动归档（默认 dry-run）")
    ap.add_argument("--purge", type=int, default=None, metavar="DAYS",
                    help="再删 receipts/inbox 下超过 N 天的留痕")
    ap.add_argument("--json", action="store_true", help="机器可读结果")
    a = ap.parse_args(argv)
    rep = scan(apply=a.apply, purge_days=a.purge)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    print(f"clean_done_inbox apply={rep['apply']} "
          f"inbox={rep['inbox_before']} moved={len(rep['moved'])} "
          f"skip_open={len(rep['skipped_open'])} purged={len(rep['purged'])}")
    for m in rep["moved"][:20]:
        print(f"  ~ {m}")
    if len(rep["moved"]) > 20:
        print(f"  ... 另 {len(rep['moved']) - 20} 条")
    for s in rep["skipped_open"][:10]:
        print(f"  keep-open {s}")
    for d in rep["purged"][:10]:
        print(f"  -purge {d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
