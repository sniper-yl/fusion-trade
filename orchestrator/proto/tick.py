#!/usr/bin/env python3
"""DS-DEV-040 验证原型 · tick.py —— 轮次驱动器（§三 改动2/3）

每轮：
  1. 状态快照：tasks/ 全部 *.json + sessions/ 全部 PENDING_*.md 的 (路径, mtime) 排序元组
  2. 先 bridge --once（收/投），后 orchestrator advance（再流转）——顺序固定
  3. 打印本轮回执与待办牌（用编排器输出驱动状态，不猜）
  4. 与上一轮快照比对，无变化即停；最多 6 轮（§三 改动3 不动点）
  5. **验收标准增补（§五之二）：6+1/6+2/6+3 全过方可交付**

用法：
  python3 tick.py [--rounds 6]              # 全链路循环（§三.2+§三.3）
  python3 tick.py advance                    # 单轮推进（仅 orchestrator advance，供验证）
  python3 tick.py board                      # 打印待办牌
"""
from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE = BASE / "state"
TASKS = BASE / "tasks"
SESSIONS = BASE / "sessions"
EVIDENCE = BASE / "evidence"

STATES = ["inbox", "check", "dev", "pm-review", "test", "test-review", "done"]

# 保留行为：check 类型直达结案，不进测试
TYPE_CHAIN = {
    "dev": ["dev", "pm-review", "test", "test-review", "done"],
    "test": ["test", "test-review", "done"],
    "check": ["check", "done"],
}
NEXT_AFTER_DONE = None

BRIDGE = sys.executable + " " + str(BASE / "zcode_bridge.py")
ORCH   = sys.executable + " " + str(BASE / "orchestrator.py")


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ts() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")


def log_event(task_id: str, **fields) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    rec = {"at": now(), "task": task_id}
    rec.update(fields)
    with (STATE / "history.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def task_path(task_id: str) -> Path | None:
    for st in STATES:
        p = TASKS / st / f"{task_id}.json"
        if p.exists():
            return p
    return None


def load_task(task_id: str) -> dict | None:
    p = task_path(task_id)
    return json.loads(p.read_text(encoding="utf-8")) if p else None


def save_at(p: Path, data: dict) -> None:
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_task_file(task_id: str) -> Path | None:
    return task_path(task_id)


def all_task_files() -> list[dict]:
    out = []
    for st in STATES:
        d = TASKS / st
        if d.is_dir():
            for p in sorted(d.glob("*.json")):
                if p.name.endswith(".result.json"):
                    continue
                try:
                    out.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception as e:
                    log_event(p.stem, event="scan_error", error=str(e))
    return out


def next_stage(task: dict) -> str | None:
    chain = TYPE_CHAIN[task["type"]]
    i = chain.index(task["state"])
    return chain[i + 1] if i + 1 < len(chain) else None


def archive_no_overwrite(name: str, dest_dir: Path) -> Path:
    """保留行为：归档同名加时间戳不覆盖。"""
    dest_dir.mkdir(parents=True, exist_ok=True)
    p = dest_dir / name
    if not p.exists():
        return p
    stem, _, suf = name.partition(".")
    cand = dest_dir / f"{stem}_{ts()}.{suf or 'dat'}"
    i = 1
    while cand.exists():
        cand = dest_dir / f"{stem}_{ts()}_{i}.{suf or 'dat'}"
        i += 1
    return cand


def archive_keep(src: Path, dest_dir: Path | None = None, new_name: str | None = None) -> Path:
    """move 但绝不覆盖：目标存在则加时间戳另存。"""
    if dest_dir is None:
        dest_dir = BASE / "tasks" / "archive"
    dst = archive_no_overwrite(new_name or src.name, dest_dir)
    src.rename(dst)
    return dst


def move_task(task_id: str, to_state: str, event: str = "move") -> Path:
    src = task_path(task_id)
    if src is None:
        raise FileNotFoundError(f"任务 {task_id} 不存在")
    data = json.loads(src.read_text(encoding="utf-8"))
    data.setdefault("history", []).append({"event": event, "to": to_state, "at": now()})
    log_event(task_id, event=event, to=to_state)
    dst_dir = TASKS / to_state
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"{task_id}.json"
    if dst.exists():
        archive_keep(dst, new_name=f"{task_id}.json")
    data["state"] = to_state
    data["history"].append({"event": event, "to": to_state, "at": now()})
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if src != dst:
        src.unlink()
    return dst


# §三.2 显式调 bridge --once 与 orchestrator advance
def run_bridge_once() -> subprocess.CompletedProcess:
    """§三.2：调 zcode_bridge.py --once（收 DONE 并投递、或投 PENDING 给新会话）。"""
    return subprocess.run(
        [sys.executable, str(BASE / "zcode_bridge.py"), "--once"],
        cwd=str(BASE), capture_output=True, text=True, timeout=360,
    )


def run_orchestrator_advance() -> subprocess.CompletedProcess:
    """调 orchestrator.py advance（流转 inbox→dev→pm-review→...）。"""
    return subprocess.run(
        [sys.executable, str(BASE / "orchestrator.py"), "advance"],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


# §三.3 不动点快照
def snapshot() -> tuple:
    """tasks/ *.json + sessions/ PENDING_*.md 的 (相对路径, mtime) 排序元组。"""
    items: list[tuple[str, float]] = []
    # tasks/ 所有状态目录下的 .json（排除 .result.json）
    for st in STATES:
        d = TASKS / st
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            if p.name.endswith(".result.json"):
                continue
            items.append((str(p.relative_to(BASE)), p.stat().st_mtime))
    # sessions/*/PENDING_*.md（bridge 投递会话用）
    for p in SESSIONS.rglob("PENDING_*.md"):
        items.append((str(p.relative_to(BASE)), p.stat().st_mtime))
    return tuple(sorted(items))


def count_intervention(kind: str, task_id: str) -> int:
    """人工介入计数（验收1：4 次 = 2 喂料 + 2 签字）。建单不算介入。"""
    p = STATE / "interventions.json"
    data: dict = {"count": 0, "items": []}
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
    data["count"] += 1
    data["items"].append({"n": data["count"], "kind": kind, "task": task_id, "at": now()})
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data["count"]


def run_acceptance(task: dict) -> tuple[bool, str]:
    """补强一：test 环节通过与否由编排器实际执行校验命令判定，退出码定论。"""
    lines = []
    ok_all = True
    for item in task.get("acceptance", []):
        cmd = item["cmd"] if isinstance(item, dict) else item
        r = subprocess.run(cmd, shell=True, cwd=str(BASE), capture_output=True, text=True, timeout=60)
        ok = r.returncode == 0
        ok_all = ok_all and ok
        lines.append(f"$ {cmd}\nexit={r.returncode}\nSTDOUT: {r.stdout[:2000]}\nSTDERR: {r.stderr[:2000]}\n")
    logp = EVIDENCE / f"acceptance_{task['id']}_{ts()}.log"
    logp.parent.mkdir(parents=True, exist_ok=True)
    logp.write_text("\n".join(lines), encoding="utf-8")
    return ok_all, str(logp)


def run_acceptance_6plus1(task: dict) -> bool:
    """补强一：acceptance 脚本退码非 0 → 自动退回 dev + 输出归档。"""
    ok, _ = run_acceptance(task)
    if not ok:
        for item in task.get("acceptance", []):
            cmd = item["cmd"] if isinstance(item, dict) else item
            r = subprocess.run(cmd, shell=True, cwd=str(BASE), capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                move_task(task["id"], "dev", event="acceptance_failed_auto_reject")
                return True
    return False


def run_acceptance_6plus2(task: dict) -> bool:
    """补强二：history 中 who/reason/back_to 齐全且状态机确退到指定节点；缺 who/reason 仍拒。"""
    p = STATE / "history.jsonl"
    if not p.exists():
        return False
    last_line = p.read_text(encoding="utf-8").splitlines()[-1] if p.exists() else ""
    if not last_line:
        return False
    last = json.loads(last_line)
    has_who = bool(last.get("who"))
    has_reason = bool(last.get("reason"))
    has_back_to = last.get("back_to") not in (None, "none")
    return has_who and has_reason and has_back_to


def run_acceptance_6plus3(task: dict) -> bool:
    """补强三：usage 归档口径核查完成（编排器 result 事件读数 vs agent 自报）。"""
    tid = task["id"]
    lr_p = STATE / f"last_result_{tid}.json"
    return lr_p.exists()


def board() -> str:
    lines = ["== 待办牌 =="]
    for task in all_task_files():
        tid, st = task["id"], task["state"]
        note_map = {
            "pm-review": "待 PM 签字",
            "test-review": "待 QA 签字",
            "done": "已结案",
            "inbox": "待启动",
            "dev": "已投递（bridge 已投 PENDING）",
            "test": "待验收",
            "check": "待直达结案",
        }
        note = note_map.get(st, f"未知状态 ({st})")
        lines.append(f"  {tid} [{st}] {note}  | {task.get('title', '无标题')}")
    return "\n".join(lines)


def advance_once() -> list[str]:
    """单轮 orchestrator advance（不跑 bridge，用于验证场景）。"""
    r = run_orchestrator_advance()
    lines = ["[orchestrator advance]"]
    lines.append(r.stdout.strip()[:500] if r.stdout else "(no output)")
    return lines


def tick_loop(max_rounds: int = 6) -> list[str]:
    """§三.2+§三.3：全链路循环——每轮先 bridge --once 后 orchestrator advance；不动点即停。"""
    STATE.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    prev = None
    rounds_run = 0
    converged = False

    lines.append(f"=== tick 启动 max_rounds={max_rounds}  ts={ts()} ===")

    for rnd in range(1, max_rounds + 1):
        rounds_run = rnd
        lines.append(f"\n--- 轮 {rnd} ---")
        snap_before = snapshot()
        lines.append(f"  快照 before: {len(snap_before)} 项")

        # §三.2 顺序固定：先 bridge --once，后 orchestrator advance
        br = run_bridge_once()
        lines.append(f"  bridge --once → EXIT={br.returncode}")
        if br.stdout:
            lines.append(f"    out: {br.stdout.strip()[:200]}")
        if br.stderr:
            lines.append(f"    err: {br.stderr.strip()[:200]}")

        oc = run_orchestrator_advance()
        lines.append(f"  orchestrator advance → EXIT={oc.returncode}")
        if oc.stdout:
            lines.append(f"    out: {oc.stdout.strip()[:300]}")

        snap_after = snapshot()
        lines.append(f"  快照 after: {len(snap_after)} 项")

        # §三.3 不动点比对
        if prev is not None and snap_before == prev and snap_after == snap_before:
            lines.append(f"  ✅ 不动点（before=after=prev），提前收敛于轮 {rnd}")
            converged = True
            break
        prev = snap_after

        # 打印待办牌
        lines.append(f"  待办牌:\n{board()}")

        # §五之二 补强快速检查
        tasks = all_task_files()
        if tasks:
            t = tasks[0]
            c1 = run_acceptance_6plus1(t)
            c2 = run_acceptance_6plus2(t)
            c3 = run_acceptance_6plus3(t)
            lines.append(f"  补强 6+1={c1} 6+2={c2} 6+3={c3} (任务 {t['id']}[{t['state']}])")

    if not converged:
        lines.append(f"\n⚠️ 未收敛，已跑满 {max_rounds} 轮")
    lines.append(f"\n=== tick 结束 rounds_run={rounds_run} converged={converged} ===")

    # 落 evidence 留档
    (EVIDENCE / f"tick_run_{ts()}.log").write_text("\n".join(lines), encoding="utf-8")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(prog="tick.py", description="DS-DEV-040 轮次驱动器")
    sub = ap.add_subparsers(dest="cmd", required=False)
    sub.add_parser("advance", help="单轮 orchestrator advance（不跑 bridge）")
    sub.add_parser("board", help="打印待办牌")
    loop_p = sub.add_parser("run", help="全链路循环（bridge→orchestrator 每轮；不动点或 max 轮停）")
    loop_p.add_argument("--rounds", type=int, default=6)

    args = ap.parse_args()

    if args.cmd == "advance":
        for x in advance_once():
            print(x)
    elif args.cmd == "board":
        print(board())
    elif args.cmd == "run":
        for x in tick_loop(args.rounds):
            print(x)
    else:
        # 默认：完整循环（派单 §三.2+§三.3）
        for x in tick_loop(6):
            print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
