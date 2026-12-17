#!/usr/bin/env python3
"""orchestrator/v1 · wakeup.py —— 自流转适配层 M3 唤醒器（设计 §4.6，DS-DEV-317）

职责（只做唤醒，不碰数据面判定）：
  1) 扫 `state/hold/*.md`（await_done / await_sign / drift），解析单号与类型；
  2) 按卡片当前状态目录解析承接角色（check/dev→dev，test→qa，pm-review/test-review→pm）；
     卡片缺失 → 按 hold 类型与索引状态兜底并留痕；
  3) 取 `agents.yaml` 适配器链，依次 deliver 指针消息（单号 + 任务单路径 + 当前阶段）；
  4) 成功记 `state/wakeup.jsonl`，同 (单号, 阶段) 按 `repeat_sec × backoff^n` 退避
     （n=退避计数：全部 attempts；**与升级计数分离**，DS-DEV-337 T2）；
  5) 达 `max_wakes` 或 probe=needs_attention → 写 `state/escalations.jsonl`
     （max_wakes 按同 (单号, 阶段) **连续未恢复** 的 delivered 片段计数，DS-DEV-337 T1-a）；
  6) `drift` 类 hold 不推送，只留 `skipped/drift` 审计记录；
  7) 推进对账：同 (单号, 阶段) 的 escalation episode 若 hold 已解除 / 卡片已离开该阶段 /
     DONE 已落盘 → 追加 `cleared_on_progress`（只追加、不删历史；后续 episode 可重新计数，
     DS-DEV-337 T1-b / 设计 §4.12 G1-b）。

边界（设计 §4.1 五不变量 + 派单 §五）：
- 不写 `tasks/`、`state/hold/`、`DONE_*`、台账、索引、流水；本模块只写
  `state/wakeup.jsonl` 与 `state/escalations.jsonl`（均经 safeio 统一写入口；
  escalations 含 `escalated` 与 `cleared_on_progress` 两类事件，均只追加）；
- 推送只投递指针，不注入提示词/范围/判据正文；
- 适配器异常不阻塞、全部失败时退出码仍为 0；
- 平台无关：不出现平台专名与绝对路径（差异全部在适配器与 yaml）；
- 时钟可注入（`--now`），退避/升级测试不依赖真实 sleep。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import state_map as sm  # noqa: E402
from adapters import loader  # noqa: E402

WAKE_LOG = "state/wakeup.jsonl"
ESC_LOG = "state/escalations.jsonl"
# DS-DEV-337 T1-b：推进对账时判「是否仍卡在同一 hold/stage」所需目录
RECEIPTS_DIR = "state/receipts"
TASKS_STATES = ("inbox", "check", "dev", "test", "test-review", "pm-review", "done")
# escalation stage → 卡片所在 tasks/ 子目录（clear_on_progress 判阶段推进用；与 resolve_role 的目录映射一致）
STAGE_CARD_DIRS = {
    "check": "check", "dev": "dev", "test": "test",
    "test-review": "test-review", "pm-review": "pm-review",
    "unknown": None,
}

# hold 类型（设计 §4.6 第 1 步）
HOLD_TYPES: tuple[str, ...] = ("await_done", "await_sign", "drift")
PUSH_TYPES: tuple[str, ...] = ("await_done", "await_sign")

# 卡片状态目录 → 承接角色（设计 §4.6 第 2 步，与现 hold_wakeup 一致）
STATE_ROLE: dict[str, str] = {
    "check": "dev",
    "dev": "dev",
    "test": "qa",
    "pm-review": "pm",
    "test-review": "pm",
}
# 卡片缺失时的兜底：hold 类型 → 角色（再按索引状态词细化）
HOLD_FALLBACK_ROLE: dict[str, str] = {"await_done": "dev", "await_sign": "pm"}
WORD_ROLE: dict[str, str] = {"已派发": "dev", "执行中": "dev", "待复核": "qa"}
WORD_STAGE: dict[str, str] = {"已派发": "check", "执行中": "dev", "待复核": "test"}

_HEAD_RE = re.compile(r"^#\s*HOLD：\s*([A-Za-z0-9_-]+)\s*（索引\s*#(\d+)）")
_KIND_RE = re.compile(r"｜类型：\s*([A-Za-z_]+)")


@dataclass
class Hold:
    task_id: str
    index_row: int | None
    kind: str
    path: Path


def _v1_root() -> Path:
    return safeio.V1_ROOT


def _hold_dir() -> Path:
    return _v1_root() / "state" / "hold"


def parse_iso(value: str | None) -> datetime | None:
    """解析 `--now`（UTC ISO8601，`Z` 或 `+00:00` 均可）；非法返回 None。"""
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_hold(path: Path) -> tuple[Hold | None, str | None]:
    """解析 hold 文件。返回 (Hold, None) 或 (None, 跳过原因)。"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"unreadable:{type(exc).__name__}"
    except UnicodeDecodeError as exc:
        return None, f"undecodable:{type(exc).__name__}"
    if not text.strip():
        return None, "empty"
    tid: str | None = None
    row: int | None = None
    kind: str | None = None
    for line in text.splitlines()[:8]:
        if tid is None:
            m = _HEAD_RE.match(line.strip())
            if m:
                tid, row = m.group(1), int(m.group(2))
        if kind is None:
            m = _KIND_RE.search(line)
            if m:
                kind = m.group(1)
    if not tid:
        return None, "missing_task_id"
    if not kind:
        return None, "missing_kind"
    if kind not in HOLD_TYPES:
        return None, f"illegal_kind:{kind}"
    return Hold(task_id=tid, index_row=row, kind=kind, path=path), None


def read_card(task_id: str) -> tuple[str | None, dict | None, str | None]:
    """按链序找卡片。返回 (状态目录, 卡片内容, 读取告警)。"""
    for state in sm.SKELETON_STATES:
        p = _v1_root() / "tasks" / state / f"{task_id}.json"
        if p.is_file():
            try:
                return state, json.loads(p.read_text(encoding="utf-8")), None
            except (OSError, ValueError) as exc:
                return state, None, f"card_unreadable:{type(exc).__name__}"
    return None, None, "card_missing"


def read_index_word(index_row: int | None, task_id: str) -> str | None:
    """卡片缺失时按索引状态词兜底（只读；索引缺失/异常一律返回 None，不中断）。"""
    if index_row is None:
        return None
    try:
        import three_read  # 延迟导入：正常路径不需要读索引
        idx = three_read.read_index(index_row, task_id)
    except Exception:  # 读索引失败不得阻塞唤醒
        return None
    if not idx.get("found") or not idx.get("tid_in_row"):
        return None
    return idx.get("status_word")


def resolve_role(hold: Hold, card_state: str | None,
                 card: dict | None,
                 warnings: list[str]) -> tuple[str | None, str | None]:
    """返回 (角色, 阶段)。角色无法解析 → (None, None)。

    角色路由对齐 v1bridge.expected_role：check / dev 阶段取卡片 task["role"]
    小写（DE→de、AR→ar、QA→qa、DEV→dev），test 阶段恒定 qa，
    pm-review / test-review 阶段恒定 pm（复核归 PM，不随任务线变）。
    原实现仅按卡片状态目录 STATE_ROLE 映射（check→dev、dev→dev），
    忽略卡片 role 字段，致 DE/AR/QA 线单的投递指针被误投到 dev 会话，
    DE/AR 线单永远无自动流转案例（用户点名「没见到完整闭环自动流转」的根因之一）。
    """
    if card_state in STATE_ROLE:
        stage = card_state
        if stage in ("check", "dev") and card and card.get("role"):
            return str(card["role"]).lower(), stage
        return STATE_ROLE[stage], stage
    role = HOLD_FALLBACK_ROLE.get(hold.kind)
    word = read_index_word(hold.index_row, hold.task_id)
    stage = WORD_STAGE.get(word) if word else None
    if hold.kind == "await_done" and word in WORD_ROLE:
        role = WORD_ROLE[word]
    if role:
        warnings.append(
            f"{hold.task_id}: 卡片缺失，按 hold 类型 {hold.kind} + 索引状态 {word or '-'} 兜底 role={role}")
    return role, stage


def pointer_for(task_id: str, stage: str | None = None) -> str:
    """任务单指针路径（仓库相对路径；找不到派单件时给可读模式串，不拼绝对路径）。

    stage == "test" 时优先 QA 复核单命名 ``派单-{task_id}-R11-*.md``（取其排序末项），
    无命中再回退现有通用 glob；非 test 阶段行为完全不变（DS-DEV-341）。
    """
    repo = _v1_root().parent.parent
    flow = repo / "虚拟团队" / "流转"
    try:
        if stage == "test":
            r11_hits = sorted(flow.glob(f"派单-{task_id}-R11-*.md"))
            if r11_hits:
                return str(r11_hits[-1].relative_to(repo))
        hits = sorted(flow.glob(f"派单-{task_id}-*.md"))
        if hits:
            return str(hits[-1].relative_to(repo))
    except OSError:
        pass
    return f"虚拟团队/流转/派单-{task_id}-*.md"


def _read_jsonl(rel: str) -> list[dict]:
    p = _v1_root() / rel
    out: list[dict] = []
    try:
        text = p.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return out
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def _append_jsonl(rel: str, rec: dict) -> None:
    safeio.v1_write(rel, json.dumps(rec, ensure_ascii=False) + "\n", append=True)


def _is_escalated_row(r: dict) -> bool:
    """T1-b 兼容：新行 event=escalated；旧行无 event 但有 task_id+reason 也认。"""
    ev = str(r.get("event") or r.get("type") or "").lower()
    if ev == "escalated":
        return True
    if ev in ("cleared_on_progress", "resolved"):
        return False
    return bool(r.get("task_id") and r.get("reason")
                and ev in ("", "escalate")
                and ("wakes" in r or r.get("stage")))


def _is_cleared_row(r: dict) -> bool:
    ev = str(r.get("event") or r.get("type") or "").lower()
    return ev in ("cleared_on_progress", "resolved")


def _delivered_since(records: list[dict], task_id: str, stage: str,
                    since: datetime | None) -> list[dict]:
    """同 (单号, 阶段) 在 `since` 之后的 delivered 记录（升级计数用）。

    DS-DEV-337 T1-a/T2：`since` 传入 episode 最近一次 `cleared_on_progress` 时刻——
    阶段推进 / episode 解除后计数归零（R1：同单在阶段 A 已 delivered N 次，切到阶段 B
    必为 0，不会继承 A 的计数）；`skipped/*` 中性事件天然不计入（E5a 语义保持）。
    """
    out = []
    for r in records:
        if r.get("task_id") != task_id or r.get("stage") != stage:
            continue
        if r.get("event") != "delivered":
            continue
        if since is not None:
            dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
            if dt is None or dt < since:
                continue
        out.append(r)
    return out


def _last_at(records: list[dict]) -> datetime | None:
    for rec in reversed(records):
        at = rec.get("at")
        dt = parse_iso(at) if isinstance(at, str) else None
        if dt is not None:
            return dt
    return None


def _last_cleared_at(records: list[dict], task_id: str,
                     stage: str) -> datetime | None:
    """同 episode 最近一次 `cleared_on_progress` 时刻（无则 None）。"""
    best = None
    for r in records:
        if not _is_cleared_row(r):
            continue
        if r.get("task_id") != task_id or r.get("stage") != stage:
            continue
        dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
        if dt is not None and (best is None or dt > best):
            best = dt
    return best


def _already_escalated(records: list[dict], task_id: str,
                       stage: str, reason: str) -> bool:
    """同 (单号, 阶段, 原因) 是否存在**未被 cleared_on_progress 覆盖**的升级记录。

    DS-DEV-337 T1-b：升级记录只追加不删；episode 解除靠后续
    `cleared_on_progress` 事件标记，此处认该标记。`last_esc >= last_clr` 表示
    escalated 之后没有新的清除 → 仍封锁；反之已解除 → 可重新计数。
    """
    last_esc: datetime | None = None
    last_clr: datetime | None = None
    for r in records:
        if r.get("task_id") != task_id or r.get("stage") != stage:
            continue
        if _is_escalated_row(r) and r.get("reason") == reason:
            dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
            if dt and (last_esc is None or dt > last_esc):
                last_esc = dt
        elif _is_cleared_row(r):
            dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
            if dt and (last_clr is None or dt > last_clr):
                last_clr = dt
    if last_esc is None:
        return False
    if last_clr is not None and last_clr > last_esc:
        return False
    return True


def _episode_key(task_id: str, stage: str, role: str | None = None) -> str:
    """escalation episode 键（T1-b cleared 对账 + supervise 聚合共用）。"""
    return f"{task_id}|{stage}" if role is None else f"{task_id}|{stage}|{role}"


def _pending_hold_kinds(hold_dir: Path) -> dict[str, set[str]]:
    """当前仍卡住的 {task_id: {kind, ...}}（只读解析 hold 文件，不写）。"""
    out: dict[str, set[str]] = {}
    if not hold_dir.is_dir():
        return out
    for p in sorted(hold_dir.glob("*.md")):
        hold, _why = parse_hold(p)
        if hold is None or not hold.task_id:
            continue
        out.setdefault(hold.task_id, set()).add(hold.kind)
    return out


def _done_landed(task_id: str, role: str | None) -> bool:
    """DONE 是否已落入 `state/receipts/`（收取成功 = 产出已确认）。只读探活。

    DS-DEV-337 T1-b 判据 C：回执已归档 → episode 解除。双路径匹配（精确名与含单号，
    与 T3 的 DONE 命名兼容一致）。"""
    d = _v1_root() / RECEIPTS_DIR
    if not d.is_dir():
        return False
    exact = {f"DONE_{task_id}.md"}
    if role:
        exact.add(f"DONE_{role}_{task_id}.md")
    try:
        for p in d.iterdir():
            if not p.is_file():
                continue
            if p.name in exact or (p.name.startswith("DONE_") and task_id in p.name):
                return True
    except OSError:
        return False
    return False


def clear_on_progress(now: datetime | None = None,
                      holds: dict[str, set[str]] | None = None) -> list[dict]:
    """推进对账（DS-DEV-337 T1-b / 设计 §4.12 G1-b）：同 (单号,阶段) 的 escalation
    episode 若已解除 → 追加 `cleared_on_progress`。**只追加、不删历史**。

    解除判据（任一命中即清，均只读判定）：
      A. hold 已解除：该单号当前无任何 await_done/await_sign/drift hold 在挂；
      B. 阶段已推进：卡片不在 escalation 记录 stage 对应的 tasks/ 目录；
      C. DONE 已落盘：`state/receipts/DONE_*.md` 命中该单号。
    返回本次写入的记录列表（供测试断言与台账留痕）。"""
    now = now or datetime.now(timezone.utc)
    esc_records = _read_jsonl(ESC_LOG)
    if not esc_records:
        return []
    holds = _pending_hold_kinds(_hold_dir()) if holds is None else holds
    cleared_eps = {
        _episode_key(r.get("task_id") or "?", r.get("stage") or "?")
        for r in esc_records if _is_cleared_row(r)
    }
    written: list[dict] = []
    seen_eps: set[str] = set()
    for r in esc_records:
        if not _is_escalated_row(r):
            continue
        tid = r.get("task_id") or "?"
        stg = r.get("stage") or "?"
        ep = r.get("episode") or _episode_key(tid, stg)
        if ep in cleared_eps or ep in seen_eps:
            continue
        seen_eps.add(ep)
        reasons: list[str] = []
        if tid not in holds:
            reasons.append("hold_released")
        card_dir, _card, _warn = read_card(tid)
        expect = STAGE_CARD_DIRS.get(stg)
        if expect is not None and card_dir is not None and card_dir != expect:
            reasons.append("stage_advanced")
        if expect is not None and card_dir is None and tid in holds:
            reasons.append("card_moved_out_of_stage")
        if _done_landed(tid, r.get("role")):
            reasons.append("done_landed")
        if not reasons:
            continue
        rec = {
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": "cleared_on_progress",
            "task_id": tid,
            "stage": stg,
            "role": r.get("role"),
            "episode": ep,
            "covers_at": r.get("at"),
            "reason": "+".join(reasons),
        }
        _append_jsonl(ESC_LOG, rec)
        written.append(rec)
    return written


def escalate(now: datetime, hold: Hold, stage: str, role: str,
             reason: str, wakes: int) -> bool:
    """写升级事件（同单同阶段同原因幂等；episode 被 cleared_on_progress 解除后可再写）。

    事件带 `event:"escalated"` + `episode` 键，供 T1-b 对账与 T5 supervise 消费。
    返回是否新写入。"""
    records = _read_jsonl(ESC_LOG)
    if _already_escalated(records, hold.task_id, stage, reason):
        return False
    _append_jsonl(ESC_LOG, {
        "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event": "escalated",
        "task_id": hold.task_id,
        "stage": stage,
        "role": role,
        "reason": reason,
        "episode": _episode_key(hold.task_id, stage),
        "wakes": wakes,
    })
    return True


def _escalate_turn_killed(now: datetime, hold: Hold, stage: str, role: str,
                          result) -> None:
    """投递被受理但宿主确认回合被打断/强杀（DS-DEV-337 T4 / 设计 §4.12 G3）：
    写 escalations reason=turn.killed，并经 orchestrator.alarm 通道上报。
    **不计 delivered**（§三-B R3 / §1.2 验收 P4）。"""
    if _already_escalated(_read_jsonl(ESC_LOG), hold.task_id, stage, "turn.killed"):
        return
    _append_jsonl(ESC_LOG, {
        "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event": "escalated",
        "task_id": hold.task_id,
        "stage": stage,
        "role": role,
        "reason": "turn.killed",
        "episode": _episode_key(hold.task_id, stage),
        "wakes": 0,
        "detail": str(getattr(result, "detail", ""))[:400],
    })
    try:
        import orchestrator as orch  # 复用既有 alarm 通道（§五：不直接 open alarm.jsonl）
        orch.alarm(hold.task_id, [
            f"turn.killed@{stage}: 在途回合被打断，不计 delivered",
            f"建议：核常驻宿主存活 / 重投 / 转文件队列（{hold.task_id}）",
        ])
    except Exception:  # noqa: BLE001  告警旁路不得影响唤醒主流程
        pass


def deliver_chain(chain, role: str, task_id: str, pointer: str,
                  stage: str) -> tuple[object | None, object | None, list[dict]]:
    """依次投递；首个 ok=True 即停。返回 (成功结果, 成功适配器, 尝试明细)。"""
    attempts: list[dict] = []
    for adapter in chain:
        name = getattr(adapter, "name", type(adapter).__name__)
        try:
            result = adapter.deliver(role, task_id, pointer, stage)
        except Exception as exc:  # 适配器契约外异常也不得中断唤醒
            result = None
            attempts.append({"channel": name, "ok": False,
                             "detail": f"{type(exc).__name__}: {exc}",
                             "retryable": True})
            continue
        attempts.append({
            "channel": getattr(result, "channel", name),
            "ok": bool(getattr(result, "ok", False)),
            "detail": str(getattr(result, "detail", "")),
            "retryable": bool(getattr(result, "retryable", True)),
        })
        if getattr(result, "ok", False):
            return result, adapter, attempts
    return None, None, attempts


def run(*, now: datetime | None = None, config_path: str | None = None,
        runtime_path: str | None = None, env: dict[str, str] | None = None) -> int:
    """扫描一轮 hold 并唤醒。永不抛异常（适配器/配置失败都降级为记录）。"""
    now = now or datetime.now(timezone.utc)
    params, cfg_warnings = loader.load_wakeup(config_path=config_path)
    repeat_sec = int(params.get("repeat_sec", 900))
    backoff = int(params.get("backoff", 2))
    max_wakes = int(params.get("max_wakes", 3))
    hold_dir = _hold_dir()

    holds = sorted(hold_dir.glob("*.md")) if hold_dir.is_dir() else []

    # DS-DEV-337 T1-b：先做推进对账再投递——episode 已解除（hold 消失 / 阶段推进 /
    # DONE 已收）→ 追加 cleared_on_progress，计数归零、允许重新投递与新升级。
    cleared = clear_on_progress(now)

    for hp in holds:
        hold, why = parse_hold(hp)
        if hold is None:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "hold": hp.name,
                "event": "skipped",
                "reason": f"invalid_hold:{why}",
            })
            continue
        if hold.kind not in PUSH_TYPES:
            # 设计 §4.6 第 6 步：drift 不推送，仅留审计（人工裁决）
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": None,
                "role": None,
                "event": "skipped",
                "reason": "drift",
            })
            continue

        warnings: list[str] = []
        card_state, card, card_warn = read_card(hold.task_id)
        if card_warn:
            warnings.append(f"{hold.task_id}: {card_warn}")
        role, stage = resolve_role(hold, card_state, card, warnings)
        if role is None:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": None,
                "event": "skipped",
                "reason": "unresolved_role",
                "warnings": warnings,
            })
            continue
        stage = stage or "unknown"

        recs = _read_jsonl(WAKE_LOG)
        esc = _read_jsonl(ESC_LOG)
        # DS-DEV-337 T1/T2 计数分离：
        #   升级计数 n = episode 内 delivered（上次 cleared 之后才算新片段，R1 跨阶段归零）
        #   退避窗口仍按 n 推高（与 E4 既有语义一致）；failed 只推高 backoff 重试节奏
        #   （见下方 skipped/backoff 审计），不并入 max_wakes——backoff exhausted ≠ 角色不响应。
        cleared_dt = _last_cleared_at(esc, hold.task_id, stage)
        wakes = _delivered_since(recs, hold.task_id, stage, cleared_dt)
        n = len(wakes)
        last = _last_at(wakes)
        if n >= max_wakes:
            if _already_escalated(esc, hold.task_id, stage, "max_wakes"):
                continue  # 同 episode 已升级且未解除：不再刷事件、不再投递
            escalate(now, hold, stage, role, "max_wakes", n)
            continue
        if last is not None:
            window = repeat_sec * (backoff ** n)
            if (now - last).total_seconds() < window:
                _append_jsonl(WAKE_LOG, {
                    "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "task_id": hold.task_id,
                    "stage": stage,
                    "role": role,
                    "event": "skipped",
                    "reason": "backoff",
                })
                continue

        chain, chain_warnings = loader.load_chain(
            role, config_path=config_path, runtime_path=runtime_path, env=env)
        result, adapter, attempts = deliver_chain(
            chain, role, hold.task_id, pointer_for(hold.task_id, stage), stage)
        if result is None:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "failed",
                "attempts": attempts,
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            continue

        # DS-DEV-337 T4：投递三态 accepted / turn.completed / turn.killed。
        # turn.killed（宿主确认回合被打断/强杀）不得计为 delivered，改记 turn_killed，
        # 并经 alarm 通道上报；accepted 仅表示通道已受理（设计 §4.3 不变量）。
        turn_state = str(getattr(result, "turn_state", "") or "").lower()
        is_killed = (turn_state in ("killed", "turn.killed")
                     or "turn.killed" in str(getattr(result, "detail", "")).lower())
        if is_killed:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "turn_killed",
                "channel": getattr(result, "channel", getattr(adapter, "name", "")),
                "detail": str(getattr(result, "detail", "")),
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            _escalate_turn_killed(now, hold, stage, role, result)
            continue

        _append_jsonl(WAKE_LOG, {
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "task_id": hold.task_id,
            "stage": stage,
            "role": role,
            "event": "delivered",
            "channel": getattr(result, "channel", getattr(adapter, "name", "")),
            "detail": str(getattr(result, "detail", "")),
            "turn_state": turn_state or "accepted",
            "warnings": warnings + chain_warnings + cfg_warnings,
        })
        n += 1
        probe_status = "unknown"
        try:
            probe_status = adapter.probe(role).status
        except Exception:
            probe_status = "unknown"
        if probe_status == "needs_attention":
            escalate(now, hold, stage, role, "needs_attention", n)
        elif n >= max_wakes:
            escalate(now, hold, stage, role, "max_wakes", n)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="wakeup.py(v1)")
    ap.add_argument("--now", default=None,
                    help="注入时钟（UTC ISO8601，测试/回放；缺省=当前时间）")
    ap.add_argument("--once", action="store_true",
                    help="只跑一轮即退出（默认行为；显式声明用于 cron 调用方明确单次语义）")
    ap.add_argument("--config", default=None, help="agents.yaml 路径（缺省=config/agents.yaml）")
    ap.add_argument("--runtime", default=None,
                    help="运行时注册表路径（缺省=state/agents_runtime.json）")
    a = ap.parse_args(argv)
    now = parse_iso(a.now)
    if a.now and now is None:
        print(f"⛔ --now 不是合法 UTC ISO8601：{a.now}", file=sys.stderr)
        return 2
    return run(now=now, config_path=a.config, runtime_path=a.runtime)


if __name__ == "__main__":
    sys.exit(main())
