#!/usr/bin/env python3
"""orchestrator/v1 · state_map.py —— 状态映射层（唯一映射源）

DS-DEV-051 任务1 交付物。依据：
  - `虚拟团队/流转/立项单-任务流转骨架生产化-PM.md` §二（骨架 7 态 ↔ 受控六词映射表）
  - `虚拟团队/纲领/01-状态与流程定义.md` §二（受控六词唯一源，运行时由 selfcheck() 对照原文校验）

纪律（制度前提 §一）：
  - 骨架只读索引状态列判当前态，映射用于对齐；本模块不产生任何写索引/台账/流水的行为。
  - pm-review 是 PM 多步审查第一段（受理+粗评），介于 执行中/待复核 之间，**索引不落词**——
    与「执行中」兼容，但不参与 WORD_TO_STATE 反向映射（反向唯一落 dev）。

变更本表 = 变更制度口径，须先经架构/PM 确认（不属骨架日常运行范围）。
"""
from __future__ import annotations

import re
from pathlib import Path

# 骨架 7 态（顺序即链序；目录即状态）
SKELETON_STATES: list[str] = [
    "inbox", "check", "dev", "pm-review", "test", "test-review", "done",
]

# 受控六词（立项单 §二 定版）。LEVEL 为进度序，暂缓最低（挂起语义，06 类未派发归此）。
CONTROLLED_WORDS: list[str] = [
    "暂缓", "已派发", "执行中", "待复核", "复核通过", "结案",
]
WORD_LEVEL: dict[str, int] = {w: i for i, w in enumerate(CONTROLLED_WORDS)}

# 7 态 → 六词（pm-review 索引不落词 → None）
STATE_TO_WORD: dict[str, str | None] = {
    "inbox": "暂缓",
    "check": "已派发",
    "dev": "执行中",
    "pm-review": None,          # 介于执行中与待复核之间，索引不落词
    "test": "待复核",
    "test-review": "复核通过",
    "done": "结案",
}

# 六词 → 7 态（唯一反向；执行中规范态取 dev）
WORD_TO_STATE: dict[str, str] = {
    "暂缓": "inbox",
    "已派发": "check",
    "执行中": "dev",
    "待复核": "test",
    "复核通过": "test-review",
    "结案": "done",
}

# 无词态的兼容词集：骨架处在此态时索引允许出现的词
STATE_COMPATIBLE_WORDS: dict[str, set[str]] = {
    # 2026-12-11：pm-review 同时兼容「已派发」——执行方在索引尚未由 PM 从已派发改为执行中时
    # 交付落盘，受理段不应被误判"索引态倒退"停单（check 纳入执行阶段后的配套）。
    "pm-review": {"执行中", "已派发"},
}

# 单号归属角色段（公共条款 §八）
ROLE_SEGMENTS = ("DE", "DEV", "QA", "AR")
TASK_ID_RE = re.compile(r"^(DS|SL)-(DE|DEV|QA|AR)-\d{2,4}(-[A-Z])?$")
# 真实单号禁止 T-9xxx（DS-DEV-040 原型测试号段，已废弃）
PROTO_ID_RE = re.compile(r"^T-9\d{3}$")


def validate_word(word: str) -> str:
    """非受控六词一律拒绝（无效写法须报 PM，01 §二）。"""
    w = word.strip().strip("*").strip()
    if w not in WORD_LEVEL:
        raise ValueError(f"非法状态词「{word}」：状态列只认受控六词 {CONTROLLED_WORDS}")
    return w


def word_of(state: str) -> str | None:
    if state not in STATE_TO_WORD:
        raise ValueError(f"非法骨架态「{state}」：只认 {SKELETON_STATES}")
    return STATE_TO_WORD[state]


def state_for_word(word: str) -> str:
    return WORD_TO_STATE[validate_word(word)]


def level(word: str) -> int:
    return WORD_LEVEL[validate_word(word)]


def is_compatible(state: str, word: str | None) -> bool:
    """骨架态与索引词是否相容（同词，或无词态命中兼容集）。"""
    if word_of(state) is not None:
        return STATE_TO_WORD[state] == word
    return word in STATE_COMPATIBLE_WORDS.get(state, set())


def line_section(task_id: str) -> str:
    """线别判定：DS- → 系统线表（1–4999），SL- → 策略线表（5001–9999）。"""
    m = TASK_ID_RE.match(task_id)
    if not m:
        raise ValueError(f"非法单号「{task_id}」：须形如 DS-DE-256 / SL-DEV-052（T-9xxx 已废弃）")
    return m.group(1)


def role_segment(task_id: str) -> str:
    m = TASK_ID_RE.match(task_id)
    if not m:
        raise ValueError(f"非法单号「{task_id}」")
    return m.group(2)


def id_allowed(task_id: str) -> tuple[bool, str]:
    """真单号准入：原型 T-9xxx 段拒绝并入提示。"""
    if PROTO_ID_RE.match(task_id):
        return False, "T-9xxx 为 DS-DEV-040 原型测试号段，v1 已废弃（真单号=DS-/SL-*）"
    if not TASK_ID_RE.match(task_id):
        return False, f"单号「{task_id}」不符合 DS-/SL- + DE|DEV|QA|AR 归属格式（公共条款 §八）"
    return True, ""


def selfcheck(authority_path: Path) -> list[str]:
    """C3 防线：读本仓 01-状态与流程定义.md §二表原文，校验六词集合与本表一致。

    返回空列表 = 一致；否则返回差异说明（调用方须停单，禁止带漂移推进）。
    """
    text = Path(authority_path).read_text(encoding="utf-8")
    m = re.search(r"## 二、受控状态词表.*?\n((?:\|.*\|\n)+)", text, re.S)
    if not m:
        return [f"未在 {authority_path.name} 定位到 §二 受控状态词表"]
    words: list[str] = []
    for line in m.group(1).splitlines():
        cells = [c.strip().strip("*").strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] not in ("状态", "") and not set(cells[0]) <= set("-: "):
            if not re.fullmatch(r"[一-鿿]{2,4}", cells[0]):
                continue
            words.append(cells[0])
    if set(words) != set(CONTROLLED_WORDS):
        only_authority = sorted(set(words) - set(CONTROLLED_WORDS))
        only_map = sorted(set(CONTROLLED_WORDS) - set(words))
        return [f"映射表与 01 受控六词不一致：权威多 {only_authority} / 本表多 {only_map}"]
    return []
