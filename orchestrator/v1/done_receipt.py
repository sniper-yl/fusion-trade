#!/usr/bin/env python3
"""orchestrator/v1 · done_receipt.py —— DONE 回执的「(单号, 阶段) 复合键」判定（DS-DEV-352）

**为什么有本模块（D1 根治）**：
旧判据 `wakeup._done_landed(task_id, role)` 与 `adapters/zcode_oneshot._done_exists(task_id, role)`
**只看单号**：任一 `DONE_*<单号>*` 落盘即判「本阶段已完成」。同单 dev 阶段回执会被
test / pm-review 阶段当成完成（`skipped_duplicate=True` 静默假成功）——DS-DEV-351 实测
23:05–23:25 五次跳过、`sessions/qa/` 无 DONE、QA 从未被唤起（裁定 DS-QA-331 §四 D1）。

**本模块判据（唯一实现，两处调用方共用）**：`done_landed(task_id, stage, role=None)`。
主判据 = 回执 frontmatter 的 `stage:` 字段 == 当前阶段；无 stage 的存量回执按「证据来源」
唯一推断（见 `infer_stage`），**推断不出 → 判未完成**（fail-safe，宁重投不静默跳过）。

**stage 证据的优先级与可信度（为何不可被伪造/错认）**：
  1. frontmatter `stage:` —— 回执正文的一部分，随回执一起落盘并收取进 `state/receipts/`
     （审计链）；写回执的角色按 `done_receipt` 契约声明本阶段（本轮由 advance 收取，
     副本落 `state/receipts/`）。篡改它等同于篡改审计件，由既有红线（伪造 DONE）兜底。
  2. 无 `stage:` 的存量回执（2026-12-05~12-17 旧格式，88 份里 23 份无 stage）：
     唯一可机械判定的是**文件名**——`DONE_<task_id>_<YYYYMMDDhhmmss>.md` 这类带
     归档时戳的重名件由「advance 收取当刻命名」，时戳 = 被收取回合，不依赖正文；
     时戳件只出现在处理 `test` 阶段收尾（QA 复核产出被归档）的回合，故判 `test`。
     其余无时戳无 stage 的旧件**无法归属** → 判未完成并留 `unattributed_legacy`
     告警（wakeup 落 `warnings` / 适配器 `warnings` 字段），**不得**当成本阶段完成。
  - **绝不**用「文件名含单号」或「任务号前缀（DS-DEV-/DS-QA-）」猜阶段（那是旧缺陷本身）。
  - 目录来源（`sessions/<role>/`）与 `state/receipts/` **同等对待**（同一候选集），
    不按目录名猜 stage（`sessions/qa/` 下也有 check/dev 阶段件，存量样本已核）。

**fail-safe 方向（派单 §三-A3 定死）**：证据不足以证明「本阶段已完成」→ 判 `False`（未完成）。
宁重投（由既有进程存活守卫 + 墙钟护栏 + backoff/max_wakes 兜住）不静默跳过。
**反向**（pan §三-A3 反向）：本阶段回执确在案 → 必须判 `True`，不无限重投。

**向后兼容**：只读查询 + 逐文件小读（只读前 2KB frontmatter），不写任何文件；不抛异常
（读失败按未命中处理）。`state/receipts/` 单目录扫描即旧判据的覆盖面（`sessions/<role>/`
仍由调用方追加为候选目录）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import safeio
import state_map as sm

RECEIPTS_DIR = "state/receipts"
_STAGE_RE = re.compile(r"^stage:\s*([A-Za-z0-9_-]+)\s*$", re.M)
_TASK_RE = re.compile(r"^task_id:\s*(\S+)\s*$", re.M)
# 归档时戳件：DONE_<task_id>_<YYYYMMDDhhmmss>.md（advance 收取当刻命名，8+6 位纯数字）
_STAMP_RE = re.compile(r"_\d{14}\.md$")

# 唯一可机械映射的存量来源：时戳归档件 = test 阶段收尾（QA 复核产出）
_LEGACY_STAMP_STAGE = "test"

Observations = list[str]  # 可观测日志行（未归属 / 误命中）


def _read_frontmatter(path: Path) -> str:
    """只读回执头部（frontmatter 在前 ~2KB 内；整文件读也可，回执都很小）。"""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def declared_stage(path: Path) -> str | None:
    """回执自己声明的阶段（frontmatter `stage:`）；无该字段 → None。"""
    m = _STAGE_RE.search(_read_frontmatter(path))
    return m.group(1).strip().lower() if m else None


def declared_task_id(path: Path) -> str | None:
    m = _TASK_RE.search(_read_frontmatter(path))
    return m.group(1).strip() if m else None


def infer_stage(path: Path) -> tuple[str | None, str]:
    """存量回执（无 stage 字段）的阶段推断：返回 (stage 或 None, 来源标签)。

    唯一可机械联想的来源 = 归档时戳件（`_YYYYMMDDhhmmss`）→ test。
    其余 → (None, "unattributed")；由调用方留可观测日志后按未完成处理。
    """
    if _STAMP_RE.search(path.name):
        return _LEGACY_STAMP_STAGE, "filename_stamp"
    return None, "unattributed"


def candidate_dirs(role: str | None = None, root: Path | None = None) -> list[Path]:
    """DONE 候选目录：`state/receipts/`（收取目录）+ `sessions/<role>/`（提前落盘窗口）。"""
    base = Path(root) if root is not None else Path(safeio.V1_ROOT)
    dirs: list[Path] = [base / RECEIPTS_DIR]
    if role:
        dirs.append(base / "sessions" / role)
    return dirs


def iter_done_files(task_id: str, role: str | None = None,
                    root: Path | None = None) -> list[Path]:
    """候选目录里「文件名指向该单号」的 DONE 文件（版本历史：精确名 + 含单号）。"""
    out: list[Path] = []
    exact = {f"DONE_{task_id}.md"}
    if role:
        exact.add(f"DONE_{role}_{task_id}.md")
    for d in candidate_dirs(role, root):
        if not d.is_dir():
            continue
        try:
            for p in sorted(d.iterdir()):
                if not p.is_file():
                    continue
                if p.name in exact or (p.name.startswith("DONE_")
                                       and task_id in p.name):
                    out.append(p)
        except OSError:
            continue
    return out


def stage_of(path: Path) -> str | None:
    """回执的阶段归属：frontmatter `stage:` 优先，其次存量推断；都没有 → None。"""
    st = declared_stage(path)
    if st:
        return st
    inferred, _src = infer_stage(path)
    return inferred


def _card_read(task_id: str, root: Path | None) -> dict | None:
    base = Path(root) if root else Path(safeio.V1_ROOT)
    for st in sm.SKELETON_STATES:
        p = base / "tasks" / st / f"{task_id}.json"
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
    return None


def _stage_advanced(card: dict | None, stage: str) -> bool:
    """卡片 history 是否已有 `stage_done[<stage>]`（该阶段已被推进过）。"""
    ev = f"stage_done[{stage}]"
    return any(isinstance(h, dict) and h.get("event") == ev
               for h in ((card or {}).get("history") or []))


def _pending_exists(task_id: str, root: Path | None) -> bool:
    base = Path(root) if root else Path(safeio.V1_ROOT)
    return any((base / "sessions").glob(f"*/PENDING_{task_id}.md"))


def _cross_stage_delivered(task_id: str, cur: str, root: Path | None) -> bool:
    """D3（R11 建议）跨阶段 DONE 语义：某 DONE 的 stage 是本卡**更早阶段**，且该阶段
    已推进过（history 有 `stage_done[earlier]`）→ 视为「已交付过」。

    保守条件：**当前阶段从未投递过**（无 PENDING）才命中。若当前阶段已有 PENDING，
    说明骨架已正常派发过，必须按当前阶段判——否则会把正在等待的当前阶段误判完成
    （静默停单），违反 DS-DEV-352 复合键语义与 fail-safe 方向。
    """
    card = _card_read(task_id, root)
    if not card:
        return False
    try:
        order = {s: i for i, s in enumerate(sm.SKELETON_STATES)}
        cur_i = order.get(cur)
        if cur_i is None:
            return False
        # 候选 = receipts + 各角色 sessions（role=None 时 iter_done_files 只扫 receipts，
        # 跨阶段 DONE 常落在原阶段角色目录，必须自己扫全）
        cands = list(iter_done_files(task_id, None, root))
        for r in ("dev", "qa", "pm", "ar"):
            cands.extend(iter_done_files(task_id, r, root))
        for p in cands:
            st = declared_stage(p)
            if not st or st == cur:
                continue
            if order.get(st, 99) < cur_i and _stage_advanced(card, st) \
                    and not _pending_exists(task_id, root):
                return True
    except Exception:  # noqa: BLE001  判据异常按未完成处理（fail-safe）
        return False
    return False


def done_landed(task_id: str, stage: str | None,
                role: str | None = None, root: Path | None = None,
                observations: Observations | None = None) -> bool:
    """(单号, 阶段) 复合键判定：本阶段回执是否已在案。

    - `stage is None` → 判未完成（没有阶段就无法证明「本阶段」完成，fail-safe）。
    - 任一候选文件 `stage_of(p) == stage` → True。
    - 存量无 stage 且无法归属的文件逐条记 `observations`（可观测日志），**不**当作命中。
    """
    if not stage:
        if observations is not None:
            observations.append(f"{task_id}: done_landed 无阶段参数 → 判未完成（fail-safe）")
        return False
    cur = str(stage).strip().lower()
    files = iter_done_files(task_id, role, root)
    unattributed: list[str] = []
    for p in files:
        st = declared_stage(p)
        if st:
            if st == cur:
                return True
            continue
        inferred, src = infer_stage(p)
        if inferred == cur:
            return True
        if inferred is None:
            unattributed.append(p.name)
    if unattributed and observations is not None:
        observations.append(
            f"{task_id}: 阶段 {cur} 未完成；遗留回执缺 stage 且不可归属 "
            f"→ {', '.join(unattributed)}（按未完成处理，不静默跳过）")
    # D3：跨阶段 DONE（更早阶段已交付且已推进、当前阶段从未投递）→ 已交付过
    return _cross_stage_delivered(task_id, cur, root)


def stage_events(task_id: str, stage: str | None, role: str | None = None,
                 root: Path | None = None,
                 observations: Observations | None = None) -> dict:
    """可观测判定结果（给 wakeup 写日志用）：{done: bool, hits: [...], unattributed: [...]}。"""
    hits: list[str] = []
    unattributed: list[str] = []
    cur = str(stage).strip().lower() if stage else ""
    for p in iter_done_files(task_id, role, root):
        st = declared_stage(p)
        if st:
            if cur and st == cur:
                hits.append(p.name)
            continue
        inferred, _src = infer_stage(p)
        if cur and inferred == cur:
            hits.append(p.name)
        elif inferred is None:
            unattributed.append(p.name)
    done = bool(cur and hits)
    if unattributed and observations is not None:
        observations.append(
            f"{task_id}: 阶段 {cur or '-'} 未完成；遗留回执缺 stage 且不可归属 "
            f"→ {', '.join(unattributed)}（按未完成处理，不静默跳过）")
    return {"done": done, "stage": cur or None, "hits": hits,
            "unattributed": unattributed}


def other_stage_hits(task_id: str, stage: str | None, role: str | None = None,
                     root: Path | None = None) -> list[str]:
    """同一 task_id 下**别的阶段**回执文件名（可观测告警用；不得当作本阶段完成）。

    Returns: 形如 ["DONE_X.md(stage=dev)", ...]；仅列出 claim 了其它阶段的文件。
    """
    cur = str(stage).strip().lower() if stage else ""
    out: list[str] = []
    for p in iter_done_files(task_id, role, root):
        st = declared_stage(p)
        if st is None:
            st, _src = infer_stage(p)
        if st and st != cur:
            out.append(f"{p.name}(stage={st})")
    return out
