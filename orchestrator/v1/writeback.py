#!/usr/bin/env python3
"""orchestrator/v1 · writeback.py —— DS-DEV-320 sign close 写回索引状态与流水

派单 DS-DEV-320 §一.2：close 成功后由骨架机械写回两处——
  1. 索引状态列：本单所在行的状态格改为 **结案**（只改该行状态格，其余字节不变）；
  2. 变更流水：尾部追加一行五列（日期 / 单号 / 状态变化 / 依据回合 / 备注）。

硬约束（派单 §五）：
  - 行级编辑，禁整体重写（05 §三 第 2 条）：只改目标行状态格、只在流水尾部追加；
  - 原子写：临时文件 + os.replace；中途失败目标保持原样、临时文件清理（§五.5）；
  - 幂等：状态已是结案 → 零写入（§三-A E3 / §三-B R2）；
  - 两线状态列均可写回（§三 第4条授权）；单号行区须与索引行区块一致；跨线冲突拒写（保留 §三-B R4 / §一.3 的跨线保护语义）；
  - 台账永不写：本模块不构造台账路径；误指台账由 _guard 拒绝并留痕（R3）；
  - 平台无关：仅标准库，无平台专名 / 绝对路径 / subprocess（03 §八 约束 1）。

失败一律抛 WriteBackError，调用方必须非零退出 + hold/告警，不得静默返回 0。
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

V1_ROOT = Path(__file__).resolve().parent

FLOW_NAME = "01-任务变更流水.md"
_ROW_HEAD = re.compile(r"^\|\s*\*{0,2}(\d+)\*{0,2}\s*\|")
_SL_TID = re.compile(r"^SL-", re.IGNORECASE)

# 受控六词（01 状态与流程定义），写回只允许落入此集合
_STATE_WORDS = ("已派发", "执行中", "待复核", "复核通过", "结案", "暂缓")

# 回边表四种打回备注必写词（#9 事件，只允许这四者之一）
_NOTE_WORDS = ("PM打回-回到执行中", "QA打回-回到执行中", "R11 FAIL 打回", "结案评审驳回")

# 事件号 → 状态词（#2/#6/#7/#8/#9 的归属标签）
_EVENT_LABELS = {"已派发": 1, "执行中": 2, "待复核": 6, "复核通过": 7, "结案": 8, "暂缓": 9}


def _event_label(new_word: str, note: str | None) -> int:
    """#2 与 #9 皆落「执行中」，靠备注是否属回边表必写词区分事件号。

    DS-DEV-723：「结案评审驳回」不含「打回」字样，但同属 #9 打回事件。
    """
    if new_word == "执行中" and note and note in _NOTE_WORDS:
        return 9
    return _EVENT_LABELS.get(new_word, 0)


class WriteBackError(RuntimeError):
    """写回失败（调用方必须非零退出 + hold/告警，不得静默 0）。"""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _violation(target: Path, reason: str) -> None:
    """拒绝留痕（与 safeio 同格式落 state/violations.jsonl，拒而不静默）。"""
    rec = {"at": now_iso(), "who": "orchestrator/v1/writeback", "op": "writeback",
           "target": str(target), "guard": reason}
    log = V1_ROOT / "state" / "violations.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _guard(target: Path) -> None:
    """写目标守卫：DONE_* / 台账名一律拒并留痕；其余由调用方路径派生负责。"""
    name = target.name
    if name.startswith("DONE_"):
        _violation(target, "DONE_* 骨架禁写（DS-DEV-052 §一.1）")
        raise WriteBackError(f"⛔ DONE_* 禁写：{target}")
    if name == "05-台账.md":
        _violation(target, "权威文件禁写（台账永不由骨架写，05 §三 第 4 条）")
        raise WriteBackError(f"⛔ 台账禁写：{target}")


def _atomic_write(path: Path, content: str) -> None:
    """临时文件 + os.replace 原子替换；中途失败目标保持原样、临时文件清理（R5）。"""
    _guard(path)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)  # noqa: BLE001 - 清理后重抛（目标保持原样）
        raise


def _locate_row(lines: list[str], index_row: int, tid: str) -> tuple[int, str]:
    """返回 (行号, 所在区块)；找不到返回 (-1, "")。区块 = 系统线/策略线（## 标题切换）。"""
    section = "DS"
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("## "):
            section = "SL" if "策略线" in s else "DS"
        m = _ROW_HEAD.match(s)
        if m and int(m.group(1)) == int(index_row) and tid in ln:
            return i, section
    return -1, ""


def _unshouldered_pipes(line: str) -> list[int]:
    """取该行**未转义**的列分隔竖线位置。

    表格单元格内的字面竖线写作 `\\|`（如 `dev\\|test\\|check`），只是普通字符，
    不能当分列符。按 `\\|` 跳过转义位，否则状态格会写进描述列（DS-DEV-723 实证）。
    """
    out: list[int] = []
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            i += 2
            continue
        if ch == "|":
            out.append(i)
        i += 1
    return out


def _cell(line: str, idx: int) -> str:
    """取该行第 idx 格（0 基，跳过行首空段）去空白与 `**`；按未转义竖线分列。"""
    s = line.strip()
    parts = []
    prev = 0
    for p in _unshouldered_pipes(s):
        parts.append(s[prev:p])
        prev = p + 1
    parts.append(s[prev:])
    # 行首 `|` 产出首空段，去掉后即第 1 格为 parts[0]
    if parts and not parts[0].strip():
        parts = parts[1:]
    if idx >= len(parts):
        raise WriteBackError(f"索引行格数不足（第 {idx} 格缺失）：{s[:60]!r}")
    return parts[idx].strip().strip("*").strip()


def _splice_status(line: str, new_word: str) -> str:
    """只替换该行第 3 格（状态格）内容，其余字节不动；已是该词则原样返回。"""
    pipes = _unshouldered_pipes(line)
    if len(pipes) < 4:
        raise WriteBackError(f"索引行管道数异常（<4），拒绝改写：{line[:60]!r}")
    new = line[:pipes[2] + 1] + f" **{new_word}** " + line[pipes[3]:]
    return new if new != line else line


def _flow_row(tid: str, index_row: int, old_word: str, new_word: str, round_label: str,
              note: str | None = None) -> str:
    note = note or f"骨架写回（DS-DEV-345 §一.1 #{_event_label(new_word, '')}）"
    return (f"| {datetime.now(timezone.utc).strftime('%Y-%m-%d')} | {tid} / #{index_row} "
            f"| {old_word} → {new_word} | {round_label} | {note} |")


def _flow_has_row(ftext: str, tid: str, new_word: str, note: str | None = None) -> bool:
    """流水已记该单本次状态变更 → 幂等跳过（不重复追加）。

    幂等粒度 = 单号 + 新状态词 + 备注（DS-DEV-723）：只按「单号+状态词」判会
    把同一单先后两次不同来源的打回（PM打回 / QA打回 / 结案评审驳回）误判为重复，
    第二次打回就漏记流水。备注不同即视为新事件。
    """
    for ln in reversed(ftext.splitlines()):
        s = ln.strip()
        if not s.startswith("|") or "---" in s:
            continue
        if tid in s and new_word in s:
            return note is None or note in s
        break
    return False


def writeback_state(tid: str, index_row: int, new_word: str, note: str | None = None,
                    *, index_path: Path, flow_path: Path,
                    round_label: str | None = None, who: str = "") -> dict:
    """写回索引状态格 + 流水尾部追加一行；幂等；两线状态列均可写回。

    new_word 必须是受控六词之一；#9 打回事件另须给出回边表四种必写备注之一。
    返回 {"index_changed": bool, "flow_appended": bool, "flow_row": str|None,
          "round_label": str}；任何失败抛 WriteBackError（目标零改动或已回滚）。
    """
    if new_word not in _STATE_WORDS:
        raise WriteBackError(f"状态词非受控六词（{new_word!r}），拒绝写回 {tid}")
    # 备注必写词只约束 #9 打回事件（落「执行中」的回边表四种）；
    # 其余状态（已派发/待复核/复核通过/结案/暂缓）备注为自由文本。
    if new_word == "执行中" and note is not None and note not in _NOTE_WORDS:
        raise WriteBackError(f"备注非回边表必写词（{note!r}），拒绝写回 {tid}")

    index_path, flow_path = Path(index_path), Path(flow_path)
    label = round_label or f"state-writeback/{who}@{now_iso()}"

    # ---- 审计通道：先记事件，再写（写失败则事件保留，供 hold 定位）----
    from orchestrator import log_event
    log_event(task=tid, event=f"writeback_state[{new_word}]", index_row=index_row,
              who=who, round_label=label, note=note or "")

    # ---- 索引：行级状态格写回 ----
    text = index_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    row_i, section = _locate_row(lines, index_row, tid)
    if row_i < 0:
        raise WriteBackError(f"索引 #{index_row} 找不到 {tid} 行（编号错或行缺失）→ 零改动")
    # 跨线冲突守卫（§一.3 / §三-B R4）：骨架只写单号所属行区的状态格，跨行写回一律拒绝
    tid_cls = "SL" if _SL_TID.match(tid) else "DS"
    if section != tid_cls:
        raise WriteBackError(f"跨线冲突：单号{tid_cls}行与索引行区块{section}不一致，拒绝写回（{tid}）")
    old_word = _cell(lines[row_i], 2)
    index_changed = False
    if old_word != new_word:
        new_line = _splice_status(lines[row_i], new_word)
        if new_line == lines[row_i]:
            raise WriteBackError(f"索引行状态格改写失败（字节级无变化）：{tid}")
        lines[row_i] = new_line
        _atomic_write(index_path, "\n".join(lines) + "\n")
        index_changed = True

    # ---- 流水：尾部追加一行五列（幂等；目标文件缺失 = 样例夹具，跳过不报错） ----
    flow_row = None
    if flow_path.is_file() and not _flow_has_row(
            flow_path.read_text(encoding="utf-8"), tid, new_word, note):
        row = _flow_row(tid, index_row, old_word, new_word, label, note)
        new_ftext = flow_path.read_text(encoding="utf-8")
        new_ftext = new_ftext if new_ftext.endswith("\n") else new_ftext + "\n"
        _atomic_write(flow_path, new_ftext + row + "\n")
        flow_row = row

    return {"index_changed": index_changed, "flow_appended": flow_row is not None,
            "flow_row": flow_row, "round_label": label}


def writeback_close(tid: str, index_row: int, *, index_path: Path, flow_path: Path,
                    round_label: str | None = None, who: str = "") -> dict:
    """#8 close 写回（DS-DEV-320）：new_word 固定为「结案」，不改原行为。"""
    return writeback_state(tid, index_row, "结案", index_path=index_path,
                           flow_path=flow_path, round_label=round_label, who=who)
