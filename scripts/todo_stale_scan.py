#!/usr/bin/env python3
"""scripts/todo_stale_scan.py —— DS-DEV-750：state/todo R11 滞留文件扫描/清扫

默认报告模式（只读）：逐个 `state/todo/R11_*.md` 比对任务卡状态
（`orchestrator/v1/tasks/<state>/`），输出三段：
  STALE_DS：卡已终态（done/archive/rejected）或缺失，且 tid 以 DS- 开头
  STALE_SL：同判据但 tid 以 SL- 开头（只列出不动，留策略线守门人）
  LIVE    ：卡在活态（其余状态目录）

`--apply --yes` 才移动 STALE_DS 到 `state/todo/_done/`，写 manifest
（记录数=移动数，含每个文件 MD5）；缺 `--yes` 或清单写失败时零移动并 fail-closed。
`--root` 指定沙箱根（默认仓库根）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

TERMINAL_STATES = ("done", "archive", "rejected")


def classify(todo_dir: Path, tasks_dir: Path) -> dict:
    """分类 R11_*.md：返回 {stale_ds, stale_sl, live}（每项 dict{name, tid, card_state}）。"""
    # 任务卡状态索引：tid -> 所在状态集合
    card_states: dict[str, set[str]] = {}
    if tasks_dir.is_dir():
        for state_dir in sorted(tasks_dir.iterdir()):
            if not state_dir.is_dir():
                continue
            for p in state_dir.glob("*.json"):
                card_states.setdefault(p.stem, set()).add(state_dir.name)
    buckets = {"stale_ds": [], "stale_sl": [], "live": []}
    if not todo_dir.is_dir():
        return buckets
    for p in sorted(todo_dir.glob("R11_*.md")):
        if not p.is_file():
            continue
        raw = p.stem[len("R11_"):]
        tid = raw[:-1] if raw.endswith("R") else raw
        states = card_states.get(tid, set())
        live_states = sorted(s for s in states if s not in TERMINAL_STATES)
        terminal_states = sorted(s for s in states if s in TERMINAL_STATES)
        if live_states:
            item = {"name": p.name, "tid": tid, "card_state": live_states[0]}
            buckets["live"].append(item)
        else:
            card_state = terminal_states[0] if terminal_states else "missing"
            item = {"name": p.name, "tid": tid, "card_state": card_state}
            if tid.startswith("DS-"):
                buckets["stale_ds"].append(item)
            elif tid.startswith("SL-"):
                buckets["stale_sl"].append(item)
            else:
                # 非 DS-/SL- 前缀的 R11 文件不越线，按活态列出不动
                buckets["live"].append(item)
    return buckets


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_apply(args, todo_dir: Path, tasks_dir: Path) -> int:
    buckets = classify(todo_dir, tasks_dir)
    entries = buckets["stale_ds"]
    print(f"apply: STALE_DS={len(entries)} STALE_SL={len(buckets['stale_sl'])} LIVE={len(buckets['live'])}")
    if not entries:
        print("no STALE_DS to move; nothing to do")
        print_summary(buckets)
        return 0
    done_dir = todo_dir / "_done"
    try:
        done_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"ERROR: cannot create _done/: {e}", file=sys.stderr)
        return 2
    # manifest 先落盘（失败则零移动）：sweep_manifest_<ts>.json，含原文件名/卡状态/mtime/MD5
    ts = time.strftime("%Y%m%d-%H%M%S")
    manifest_path = done_dir / f"sweep_manifest_{ts}.json"
    plan = []
    for it in entries:
        src = todo_dir / it["name"]
        st = src.stat()
        plan.append({
            "file": it["name"],
            "tid": it["tid"],
            "card_state": it["card_state"],
            "mtime": st.st_mtime,
            "md5": _md5(src),
            "size": st.st_size,
            "dest": f"_done/{it['name']}",
            "moved": False,
        })
    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z") or None,
        "mode": "apply",
        "todo_dir": "orchestrator/v1/state/todo",
        "total": len(plan),
        "moved": 0,
        "verified": False,
        "entries": plan,
    }
    try:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        print(f"ERROR: manifest write failed, no files moved: {e}", file=sys.stderr)
        return 2
    moved = 0
    for it, pl in zip(entries, plan):
        src = todo_dir / it["name"]
        dst = done_dir / it["name"]
        if dst.exists():
            dst = done_dir / f"{src.stem}__{int(time.time())}.md"
        try:
            shutil.move(str(src), str(dst))
        except OSError as e:
            print(f"WARN move failed {it['name']}: {e}", file=sys.stderr)
            continue
        moved += 1
        pl["dest"] = f"_done/{dst.name}"
        pl["moved"] = True
    # 自检：每个已标记 moved 的条目 dest 存在、MD5 一致、原位无残留
    ok = True
    for pl in plan:
        if not pl["moved"]:
            continue
        dst = done_dir / Path(pl["dest"]).name
        if not dst.exists() or _md5(dst) != pl["md5"] or (todo_dir / pl["file"]).exists():
            pl["verified"] = False
            ok = False
        else:
            pl["verified"] = True
    manifest["moved"] = moved
    manifest["verified"] = ok
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"apply: moved={moved} manifest={manifest_path}")
    return 0 if ok and moved == len(entries) else 3


def print_summary(buckets: dict) -> None:
    print(f"total={len(buckets['stale_ds']) + len(buckets['stale_sl']) + len(buckets['live'])} "
          f"stale_ds={len(buckets['stale_ds'])} stale_sl={len(buckets['stale_sl'])} live={len(buckets['live'])}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="DS-DEV-750: scan/cleanup stale R11 todo files")
    ap.add_argument("--root", default=str(REPO_ROOT), help="仓库根（沙箱用）")
    ap.add_argument("--apply", action="store_true", help="移动 STALE_DS 到 _done/")
    ap.add_argument("--yes", action="store_true", help="确认执行 --apply；缺少则零移动 fail-closed")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    todo_dir = root / "orchestrator" / "v1" / "state" / "todo"
    tasks_dir = root / "orchestrator" / "v1" / "tasks"
    if args.apply:
        if not args.yes:
            print("ERROR: --apply 需要 --yes；已 fail-closed，零移动", file=sys.stderr)
            return 2
        rc = run_apply(args, todo_dir, tasks_dir)
        buckets = classify(todo_dir, tasks_dir)
        print_summary(buckets)
        return rc
    buckets = classify(todo_dir, tasks_dir)
    for key, title in (("stale_ds", "STALE_DS"), ("stale_sl", "STALE_SL"), ("live", "LIVE")):
        print(f"{title} ({len(buckets[key])})")
        for it in buckets[key]:
            print(f"  - {it['name']} → {it['tid']} (card: {it['card_state']})")
    print_summary(buckets)
    return 0


if __name__ == "__main__":
    sys.exit(main())
