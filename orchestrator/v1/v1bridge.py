#!/usr/bin/env python3
"""orchestrator/v1 · v1bridge.py —— DONE 收取器：只校验、绝不代写（DS-DEV-052）

**落盘权属**（派单 §一.1）：`sessions/<role>/DONE_<id>.md` 只能由执行方角色会话写入。
本模块对 DONE 只做三件事——**读、校验、重命名归档**，不存在任何创建/写入 DONE 文件的代码路径。
双保险：`safeio.guard_write` 对 `DONE_*` 文件名一律拒绝（含 v1 内部路径），违规尝试 →
SafeWriteError + state/violations.jsonl 留痕。原型 zcode_bridge.py 的「bridge 自写 DONE」
行为**不继承**（proto 只读参考，E5 对照）。

校验项（派单 §一.2，全部不过即拒收，不补写、不生成占位）：
  1. 存在性：sessions/<期望角色>/DONE_<单号>.md
  2. 单号一致：文件名段 == front-matter.task_id == 任务.task_id
  3. 角色自证：front-matter.role == 所在目录名 == 本阶段期望角色
  4. mtime 时序：DONE mtime >= PENDING 落盘登记时刻；无登记 → 不可证 → 拒收
     （原型保留行为：role 自证不符必拒——错投目录/错署名统一 receipt_rejected）

拒收处置（§一.4）：原文件移入 tasks/rejected/（时间戳不覆盖）+ state/hold/ 记因；
收取成功处置：移入 state/receipts/（不覆盖）+ state/done_inbox/<单号>.json 记录（骨架态文件）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import state_map as sm
from safeio import V1_ROOT, guard_move, v1_write

SESSIONS = V1_ROOT / "sessions"
STATE = V1_ROOT / "state"
TASKS = V1_ROOT / "tasks"

# 阶段 → 期望角色（dev/check=承接角色段小写；test=R11 复核会话=qa，公共条款 §四）
def expected_role(task: dict, stage: str) -> str:
    return "qa" if stage == "test" else task["role"].lower()


def parse_front(md_text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", md_text, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                v = v.strip().strip("'\"")
                out[k.strip()] = v
    return out


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def _move_keep(src: Path, dest_dir: Path) -> Path:
    """重命名归档，同名加时间戳不覆盖（原型保留行为）。
    注意：**移动≠写内容**——走 guard_move（containment-only），不受 DONE_* 禁写规则约束；
    被移动的字节原样保留，骨架全程未生成/未改写任何 DONE 内容（§一.1 权属不变）。"""
    src, dest_dir = guard_move(src, dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dst = dest_dir / src.name
    if dst.exists():
        stem, _, suf = src.name.partition(".")
        dst = dest_dir / f"{stem}_{ts()}.{suf or 'dat'}"
    src.rename(dst)
    return dst


def locate(task: dict, stage: str) -> tuple[Path | None, str | None]:
    """返回 (本阶段目录 DONE 路径|None, 错投目录名|None)。"""
    exp = expected_role(task, stage)
    mine = SESSIONS / exp / f"DONE_{task['task_id']}.md"
    if mine.exists():
        return mine, None
    for d in sorted(SESSIONS.iterdir()) if SESSIONS.is_dir() else []:
        if d.is_dir() and d.name != exp and (d / f"DONE_{task['task_id']}.md").exists():
            return d / f"DONE_{task['task_id']}.md", d.name
    return None, None


def validate(task: dict, done: Path, stage: str,
             pending_epoch: float | None) -> tuple[bool, list[str], dict]:
    reasons: list[str] = []
    exp = expected_role(task, stage)
    name_id = done.stem.removeprefix("DONE_")
    if name_id != task["task_id"]:
        reasons.append(f"单号不符：文件名段 {name_id} ≠ {task['task_id']}")
    fm = parse_front(done.read_text(encoding="utf-8"))
    if fm.get("task_id") != task["task_id"]:
        reasons.append(f"front-matter task_id 不符/缺失：{fm.get('task_id')!r}")
    if done.parent.name != exp:
        reasons.append(f"角色自证不符：投于 sessions/{done.parent.name}/，本阶段期望 {exp}/")
    if fm.get("role") != exp:
        reasons.append(f"署名角色段不符：fm.role={fm.get('role')!r} ≠ 期望 {exp!r}")
    if pending_epoch is None:
        reasons.append("无 PENDING 投递登记，mtime 时序不可证 → 拒收（不默认放行）")
    elif done.stat().st_mtime < pending_epoch:
        reasons.append("mtime 早于 PENDING 投递时刻（时序倒挂）→ 拒收")
    meta = {"task_id": task["task_id"], "stage": stage, "role_dir": done.parent.name,
            "fm_role": fm.get("role"), "fm": fm,
            "done_mtime": datetime.fromtimestamp(done.stat().st_mtime,
                       timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    return (not reasons), reasons, meta


def collect(task: dict) -> tuple[str, dict]:
    """收取一张 DONE：none | rejected | accepted。绝不写 DONE 内容。"""
    stage = task["state"]
    done, mis_dir = locate(task, stage)
    if done is None:
        return "none", {}
    pending_epoch = (task.get("pending_at") or {}).get(stage)
    ok, reasons, meta = validate(task, done, stage, pending_epoch)
    if not ok:
        dst = _move_keep(done, TASKS / "rejected")
        rec = {"at": now_iso(), "task": task["task_id"], "stage": stage,
               "verdict": "receipt_rejected", "reasons": reasons,
               "archived": str(dst.relative_to(V1_ROOT)), "meta": meta}
        v1_write(f"state/rejected_{task['task_id']}.json",
                 json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
        return "rejected", rec
    dst = _move_keep(done, STATE / "receipts")
    rec = {"task": task["task_id"], "stage": stage, "role": expected_role(task, stage),
           "at": now_iso(), "receipt_archived": str(dst.relative_to(V1_ROOT)),
           "fm": meta["fm"]}
    # DS-DEV-054 遗留3：done_inbox 键改 (单号,阶段) 二元组——同单 dev/test 两阶段
    # 回执可并存不覆盖（并发冲突修复）；兼容清历史单键（orchestrator.advance 双侧 glob 消费）
    key = f"{task['task_id']}__{stage}"
    v1_write(f"state/done_inbox/{key}.json",
             json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
    return "accepted", rec
