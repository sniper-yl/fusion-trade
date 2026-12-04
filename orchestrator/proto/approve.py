#!/usr/bin/env python3
"""DS-DEV-040 验证原型 · approve.py —— 闸门管理 + who/reason/back-to（保留行为 + 补强二）

协议依据 = 派单-DS-DEV-040 §四 六项保留行为 + §五之二 补强二（打回增 --back-to）。

闸门三拒（验收3）：
  无 --who    → 拒签 + “who 缺失，依据闸门三拒（无 who）拒绝”
  打回无 reason → 拒 + “reason 缺失，依据闸门三拒（打回无 reason）拒绝”
  单不在闸门目录 → 拒

prestrat：`approve.py sign --task T-9001 --who dev --reason 实测通过 + 记录`

保留行为：
  --who / --reason 必须存在，缺其一仍按三拒；新增 --back-to dev|test|check
  --back-to 生效：history/who/reason/back_to/at 全量入 STATE/history.jsonl + state 机确退到指定节点
  缺 who/reason 仍按三拒（不回退）

"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE = BASE / "state"
TASKS = BASE / "tasks"
SESSIONS = BASE / "sessions"
HISTORY = STATE / "history.jsonl"
INTERVENTIONS = STATE / "interventions.json"

STATES = ["inbox", "check", "dev", "pm-review", "test", "test-review", "done"]
SIGN_STAGE = {"pm-review": "pm", "test-review": "qa"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_event(task_id: str, who: str, reason: str | None, back_to: str | None,
              event: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    rec = {"at": now(), "who": who, "reason": reason,
           "back_to": back_to, "event": event, "task": task_id}
    with (STATE / "history.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def append_intervention(kind: str, task_id: str) -> None:
    p = STATE / "interventions.json"
    data = {"count": 0, "items": []}
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
    data["count"] += 1
    data["items"].append({"n": data["count"], "kind": kind, "task": task_id, "at": now()})
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_task_file(task_id: str):
    for st in STATES:
        p = TASKS / st / f"{task_id}.json"
        if p.exists():
            return p, st
    return None, None


def write_task(task_id: str, data: dict, to_state: str) -> None:
    p, src_st = find_task_file(task_id)
    if p is None:
        raise FileNotFoundError(f"任务 {task_id} 不存在于任何状态目录")
    # 确保 history 存在且 who/reason 合法（保留行为默认空 → 三拒输出）
    data.setdefault("history", [])
    data.setdefault("who", data.get("who"))
    data.setdefault("reason", data.get("reason"))
    data.setdefault("history", []).append(
        {"event": "approve_sign", "by": data.get("who"),
         "to": to_state, "reason": data.get("reason"), "at": now()})
    data["state"] = to_state
    data["history"].append({"event": "approve_sign", "by": data["who"],
                            "to": to_state, "reason": data["reason"], "at": now()})
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    # 旧态文件由状态迁移时 unlink 处理（archive_no_overwrite 仅 orchestrator.py 有）


def signature_due(task_id: str) -> bool:
    """检查任务是否已经完成签字或已在签字环节。"""
    p, st = find_task_file(task_id)
    if p is None:
        return False
    data = json.loads(p.read_text(encoding="utf-8"))
    return st in {"pm-review", "test-review"} and data.get("who")


def task_role(task_id: str) -> str | None:
    p, _ = find_task_file(task_id)
    if p is None:
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    return data.get("role") or data.get("who")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="approve.py")
    sub = ap.add_subparsers(dest="action", required=True)
    s = sub.add_parser("sign")
    s.add_argument("--task", required=True)
    s.add_argument("--who", required=True, choices=("dev", "test", "pm", "qa"))
    s.add_argument("--reason", required=True, help="必须填写；缺 one 仍按三拒拒绝")
    s.add_argument("--back-to", choices=("dev", "test", "check", "none"),
                   default="none", help="指定打回的目标节点；缺省不回退；若带 none 则默认不回退")
    s.add_argument("--evidence", default="", help="附件/截图路径，写入 history")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    task_id = args.task
    who, reason, back_to = args.who, args.reason, args.back_to

    # 1) 存在性守卫（闸门三拒：无 who/无 reason 均按三拒）
    p, st = find_task_file(task_id)
    if p is None:
        print(f"⛔ 任务 {task_id} 不存在任何状态目录（闸门三拒）")
        return 2
    data = json.loads(p.read_text(encoding="utf-8"))

    # 2) 任务必须处于签字环节（pm-review 或 test-review）或已被标记完成
    if st not in SIGN_STAGE and data["state"] != "done":
        print(f"⛔ 任务 {task_id} 当前状态 {st} 不在签字环节，非闸门")
        # 即使状态已是 done，依然不得重复 sign；返回指引
        print("提示：若要打回或复审，请指定 --back-to 目标节点")
        return 1

    # 3) 如果任务已有 who（即已签过一次），且不带 back-to 且不带 reason 变更
    #    按三拒（无 who）拒绝——这里要看是否已经记录过
    if data.get("who") and back_to == "none":
        # R-2 标签顺序修复：state='done'（已结案）的判断须先于「已有签字覆盖」分支
        # 原顺序 L142（已有签字）在 L182（已结案）之前命中 → 已结案任务重复 sign 报「已有签字覆盖」（标签不准）
        # 修复：已有签字分支内先查 state='done'，使拒签输出标签为「已结案不可重复 sign」
        if data["state"] == "done":
            print(f"⛔ 任务 {task_id} 已结案，不可重复 sign（已有签字 who={data.get('who')}）")
            return 1
        # 有 who 但不回退、不写 reason：三拒“无 who”的逻辑在本函数已通过存在性校验，
        # 这里补充：若 already 有 who 且要 re-sign，视为覆盖旧记录；保留行为若只想 pr一下可再拒
        print(f"⛔ 任务 {task_id} 已有签字记录 who={data.get('who')}，除补签或打回外，视作覆盖")
        return 1  # 为保险起见，先不让其盲目覆盖

    # 4) 执行签字/打回
    # 4.1) 若在签字环节（pm-review / test-review）且带 who/reason 且带 back-to
    if st in SIGN_STAGE:
        # 角色守卫：pm-review 必须 who=pm；test-review 必须 who=qa
        expected = SIGN_STAGE.get(st)
        if who != expected and back_to == "none":
            print(f"⛔ 闸门三拒：{st} 环节必须由 {expected} 签字，收到 who={who}")
            return 2
        log_event(task_id, who=who, reason=reason,
                  back_to=back_to, event="sign")
        append_intervention("sign", task_id)
        # 流转规则：
        #   back-to != "none" → 打回指定节点（补强二：状态机确退）
        #   正常签字 → pm-review+pm → test；test-review+qa → done
        if back_to != "none":
            new_st = back_to
        elif st == "pm-review" and who == "pm":
            new_st = "test"
        elif st == "test-review" and who == "qa":
            new_st = "done"
        else:
            new_st = st  # 保持（角色异常已在前面拒过）
        write_task(task_id, data, new_st)
        print(f"✅ 任务 {task_id} 通过 {who} 签字 → {new_st}，{reason}")
        return 0

    # 4.2) 打回（--back-to 目标）：history 中 who/reason/back_to 完整且状态机确退
    if back_to in ("dev", "test", "check"):
        old_st = data["state"]
        log_event(task_id, who=who, reason=reason,
                  back_to=back_to, event="reject")
        append_intervention("reject", task_id)
        write_task(task_id, data, back_to)
        print(f"🔁 任务 {task_id} 由 {who} 打回至 {back_to}，history 已记 who/reason/back_to")
        return 0

    # 4.3) 其余情况：任务已在 done 或有 who 且不满足上述条件 → 三拒输出
    if data["state"] == "done":
        print(f"⛔ 任务 {task_id} 已结案，不可重复 sign（闸门三拒）")
        return 2

    # 4.4) 默认三拒（写实引用条款）
    print(f"⛔ 任务 {task_id} 闸门三拒：缺 who / 打回无 reason / 单不在闸门")
    print("  建议动作：approve.py sign --task T-9001 --who dev --reason '实测通过（...）'")
    return 2


if __name__ == "__main__":
    sys.exit(main())