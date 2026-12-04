#!/usr/bin/env python3
"""DS-DEV-040 验证原型 · orchestrator.py —— 状态机 + 任务库 + 推进器 + 待办牌

协议依据 = 派单-DS-DEV-040 正文（§三 三处改动 / §四 六项保留行为 / §五之二 三项补强）。
`_顾问交付/` 三件仅背景，本文件是协议本体代码化。隔离：只读写 orchestrator/proto/。

子命令：
  create  --id T-9001 --type dev --title ... [--acceptance cmd1 --acceptance cmd2]
  advance 运行一轮状态推进（test 环节执行验收脚本 = 补强一）
  board   打印待办牌（tick 用它驱动，不猜状态）
  show    打印一张任务 JSON
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
TASKS = BASE / "tasks"
SESSIONS = BASE / "sessions"
STATE = BASE / "state"
EVIDENCE = BASE / "evidence"
ARCHIVE = TASKS / "archive"
REJECTED = TASKS / "rejected"

STATES = ["inbox", "check", "dev", "pm-review", "test", "test-review", "done"]
# 执行环节 → 承接会话角色；签字环节无会话角色
STAGE_ROLE = {"check": "dev", "dev": "dev", "test": "test"}
SIGN_STAGE = {"pm-review": "pm", "test-review": "qa"}
# 保留行为：check 类型直达结案，不进测试
TYPE_CHAIN = {
    "dev": ["dev", "pm-review", "test", "test-review", "done"],
    "test": ["test", "test-review", "done"],
    "check": ["check", "done"],
}
NEXT_AFTER_DONE = None  # done 是终态


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def log_event(task_id: str, **fields) -> None:
    """history 全量留痕（补强二要求 event/who/reason/back_to/at 全进）。"""
    STATE.mkdir(parents=True, exist_ok=True)
    rec = {"at": now(), "task": task_id}
    rec.update(fields)
    with (STATE / "history.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def count_intervention(kind: str, task_id: str) -> int:
    """人工介入计数（验收1：4 次 = 2 喂料 + 2 签字）。建单不算介入。"""
    p = STATE / "interventions.json"
    data = {"count": 0, "items": []}
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
    data["count"] += 1
    data["items"].append({"n": data["count"], "kind": kind, "task": task_id, "at": now()})
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data["count"]


def archive_stem(name: str, dest_dir: Path) -> Path:
    """保留行为：归档同名加时间戳不覆盖（Linux rename 会静默覆盖）。"""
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


def archive_keep(src: Path, dest_dir: Path = ARCHIVE, new_name: str | None = None) -> Path:
    """move 但绝不覆盖：目标存在则加时间戳另存，旧证据保留。"""
    dst = archive_stem(new_name or src.name, dest_dir)
    src.rename(dst)
    return dst


def task_path(task_id: str) -> Path | None:
    for st in STATES:
        p = TASKS / st / f"{task_id}.json"
        if p.exists():
            return p
    for d in (ARCHIVE, REJECTED):
        hits = sorted(d.glob(f"{task_id}_*.json")) + sorted(d.glob(f"{task_id}.json"))
        if hits:
            return hits[-1]
    return None


def load_task(task_id: str) -> dict | None:
    p = task_path(task_id)
    return json.loads(p.read_text(encoding="utf-8")) if p else None


def save_at(p: Path, data: dict) -> None:
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def move_task(task_id: str, to_state: str, event: str = "move") -> Path:
    """状态目录即状态。移动 = 新位置落盘 + 旧位置删除；done/rejected 归档不覆盖。"""
    src = task_path(task_id)
    if src is None:
        raise FileNotFoundError(f"任务 {task_id} 不存在")
    data = json.loads(src.read_text(encoding="utf-8"))
    data["state"] = to_state
    data.setdefault("history", []).append({"event": event, "to": to_state, "at": now()})
    log_event(task_id, event=event, to=to_state)
    dst_dir = TASKS / to_state
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"{task_id}.json"
    if dst.exists():  # 同名旧态文件先加时间戳归档，不覆盖
        archive_keep(dst)
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if src != dst:
        src.unlink()
    return dst


def next_stage(task: dict) -> str | None:
    chain = TYPE_CHAIN[task["type"]]
    i = chain.index(task["state"])
    return chain[i + 1] if i + 1 < len(chain) else None


def resolve_role(task: dict, stage: str) -> str | None:
    """role 守卫（验收2：绝不产生 sessions/None/）：解析不出合法角色→None，禁投递。"""
    role = STAGE_ROLE.get(stage) or task.get("role")
    return role if role in ("dev", "test") else None


def iter_tasks() -> list[dict]:
    """扫描全部状态目录的任务；排除 *.result.json（保留行为：回执不是任务）。"""
    out = []
    for st in STATES:
        d = TASKS / st
        if d.is_dir():
            for p in sorted(d.glob("*.json")):
                if p.name.endswith(".result.json"):
                    continue
                try:
                    out.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception as e:  # 坏文件不拖垮整轮
                    log_event(p.stem, event="scan_error", error=str(e))
    return out


# ---------- 验收脚本化（补强一） ----------

def run_acceptance(task: dict) -> tuple[bool, str]:
    """test 环节通过与否由编排器实际执行校验命令判定，退出码定论；无自报通道。"""
    lines = []
    ok_all = True
    for item in task.get("acceptance", []):
        cmd = item["cmd"] if isinstance(item, dict) else item
        r = subprocess.run(cmd, shell=True, cwd=BASE, capture_output=True, text=True, timeout=60)
        ok = r.returncode == 0
        ok_all = ok_all and ok
        lines.append(f"$ {cmd}\nexit={r.returncode}\nSTDOUT: {r.stdout[:2000]}\nSTDERR: {r.stderr[:2000]}\n")
    logp = archive_stem(f"acceptance_{task['id']}_{ts()}.log", EVIDENCE)
    logp.write_text("\n".join(lines), encoding="utf-8")
    return ok_all, str(logp)


# ---------- 状态推进（被 tick 调用） ----------

def _create_pending(task: dict) -> Path | None:
    """为任务在执行环节（dev/test/check）创建 sessions/{role}/PENDING_{tid}.md。"""
    tid, st = task["id"], task["state"]
    role = resolve_role(task, st)
    if not role:
        return None
    role_dir = SESSIONS / role
    role_dir.mkdir(parents=True, exist_ok=True)
    p = role_dir / f"PENDING_{tid}.md"
    if p.exists():
        return p
    prompt_body = task.get("prompt") or task.get("title") or f"执行任务 {tid}: {st}"
    front = (
        "---\n"
        f"task_id: {tid}\n"
        f"state: {st}\n"
        f"role: {role}\n"
        f"target_session: ''\n"
        f"created_at: {now()}\n"
        "---\n\n"
        f"# 任务 {tid}（{role} 执行）\n\n"
        f"标题：{task.get('title', '')}\n\n"
        "请按以下要求完成本任务，完成后在同目录写 DONE.md 回执：\n\n"
        f"{prompt_body}\n"
    )
    p.write_text(front, encoding="utf-8")
    count_intervention("feed", tid)
    return p


def feed_task(task_id: str) -> tuple | None:
    """手动喂料：把 inbox 任务移到 chain[0]（dev/check/test）+ 创建 PENDING。"""
    p, st = None, None
    for cur in STATES:
        cand = TASKS / cur / f"{task_id}.json"
        if cand.exists():
            p, st = cand, cur
            break
    if p is None:
        return None
    task = json.loads(p.read_text(encoding="utf-8"))
    if st == "inbox":
        chain = TYPE_CHAIN[task["type"]]
        new_st = chain[0]
        move_task(task_id, new_st, event="feed_start")
        task["state"] = new_st
    else:
        new_st = st
    pend = _create_pending(task)
    return pend, new_st


def advance_once() -> list[str]:
    """扫一遍：inbox → chain[0]（喂料）→ 无 PENDING 则创建 → 收 DONE → 流转 → 签字等待。"""
    actions = []
    for task in iter_tasks():
        tid, st = task["id"], task["state"]

        # 0) inbox → chain[0]（喂料介入）
        if st == "inbox":
            res = feed_task(tid)
            if res is not None:
                pend, new_st = res
                actions.append(f"{tid}: inbox→{new_st}（喂料→{pend.name}）")
            continue

        # 0b) dev/test/check 但无 PENDING 且无 DONE → 自动创建 PENDING
        if st in STAGE_ROLE:
            role = resolve_role(task, st)
            if role:
                pend_p = SESSIONS / role / f"PENDING_{tid}.md"
                done_inbox_p = STATE / "done_inbox" / f"{tid}.json"
                done_file_p = SESSIONS / role / f"DONE_{tid}.md"
                if not pend_p.exists() and not done_inbox_p.exists() and not done_file_p.exists():
                    pend = _create_pending(task)
                    actions.append(f"{tid}: {st} 无待办/回执，自动创建 PENDING → {pend.name}")
                    continue

        # 1) 执行环节：DONE 已到账 → 流转
        inbox_p = STATE / "done_inbox" / f"{tid}.json"
        if st in STAGE_ROLE and inbox_p.exists():
            rec = json.loads(inbox_p.read_text(encoding="utf-8"))
            task["receipts"] = task.get("receipts", []) + [rec]
            save_at(task_path(tid), task)
            if task["type"] == "check" and st == "check":
                move_task(tid, "done", event="check_direct_done")
                inbox_p.unlink()
                actions.append(f"{tid}: check→done（check 直达结案）")
            elif st == "test":
                ok, logp = run_acceptance(task)
                if ok:
                    move_task(tid, "test-review", event="acceptance_pass")
                    actions.append(f"{tid}: test→test-review（验收脚本全过）")
                else:
                    task.setdefault("history", []).append(
                        {"event": "reject", "by": "orchestrator", "reason": "acceptance_failed",
                          "back_to": "dev", "at": now(), "evidence": logp})
                    save_at(task_path(tid), task)
                    move_task(tid, "dev", event="auto_reject_acceptance")
                    actions.append(f"{tid}: test→dev（验收 FAIL 自动退回）")
                inbox_p.unlink()
            else:
                nxt = next_stage(task)
                move_task(tid, nxt, event="stage_done")
                actions.append(f"{tid}: {st}→{nxt}（DONE 已收，前移）")
            continue

        # 2) 签字环节：等 approve.py sign
        if st in SIGN_STAGE:
            actions.append(f"{tid}: 在 {st}，等 {SIGN_STAGE[st]} 签字")
    return actions


# ---------- 待办牌 ----------

def board() -> str:
    lines = ["== 待办牌 =="]
    for task in iter_tasks():
        tid, st = task["id"], task["state"]
        if st in STAGE_ROLE:
            has_pending = any((SESSIONS / resolve_role(task, st)).glob(f"PENDING_{tid}.md")) \
                if resolve_role(task, st) else False
            has_done = (STATE / "done_inbox" / f"{tid}.json").exists()
            if has_done:
                note = "DONE 已收，待流转"
            elif has_pending:
                note = "PENDING 已投，会话执行中"
            elif not task.get("feed_" + st, True):
                note = "待喂料（自动喂料（tick 驱动））"
            else:
                note = "待投递"
        elif st in SIGN_STAGE:
            note = f"待 {SIGN_STAGE[st]} 签字"
        elif st == "done":
            note = "已结案"
        else:
            note = "待启动"
        lines.append(f"  {tid} [{st}] {note}  | {task['title']}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(prog="orchestrator.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--id", required=True)
    c.add_argument("--type", required=True, choices=list(TYPE_CHAIN))
    c.add_argument("--title", required=True)
    c.add_argument("--state", default=None, help="初始状态目录，默认 inbox")
    c.add_argument("--acceptance", action="append", default=[], help="可执行校验命令（补强一）")
    c.add_argument("--role", default=None)
    a = sub.add_parser("advance")
    b = sub.add_parser("board")
    s = sub.add_parser("show")
    s.add_argument("--id", required=True)
    args = ap.parse_args()

    if args.cmd == "create":
        if not args.id.startswith("T-9"):
            print(f"⛔ 验证单必须用 T-9xxx 段（派单 §二 隔离），收到 {args.id}", file=sys.stderr)
            return 2
        st = args.state or "inbox"
        if st not in STATES:
            print(f"⛔ 非法状态目录 {st}", file=sys.stderr)
            return 2
        if task_path(args.id) is not None:
            print(f"⛔ 任务 {args.id} 已存在（不覆盖）", file=sys.stderr)
            return 2
        chain = TYPE_CHAIN[args.type]
        init = st if st != "inbox" else (chain[0] if False else "inbox")
        data = {
            "id": args.id, "type": args.type, "title": args.title,
            "state": st, "role": args.role or STAGE_ROLE.get(chain[0]),
            "created_at": now(), "acceptance": args.acceptance,
            "history": [{"event": "create", "to": st, "at": now()}],
            "receipts": [], "usage": {},
        }
        d = TASKS / st
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{args.id}.json"
        if p.exists():
            p = archive_stem(f"{args.id}.json", d)
        save_at(p, data)
        log_event(args.id, event="create", to=st)
        print(f"created {args.id} in tasks/{st}/")
    elif args.cmd == "advance":
        acts = advance_once()
        for x in acts:
            print("  " + x)
        if not acts:
            print("（本轮无状态推进）")
    elif args.cmd == "board":
        print(board())
    elif args.cmd == "show":
        t = load_task(args.id)
        print(json.dumps(t, ensure_ascii=False, indent=2) if t else f"未找到 {args.id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())