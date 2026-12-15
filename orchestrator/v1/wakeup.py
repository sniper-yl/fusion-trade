#!/usr/bin/env python3
"""orchestrator/v1 · wakeup.py —— 自流转适配层 M3 唤醒器（设计 §4.6，DS-DEV-317）

职责（只做唤醒，不碰数据面判定）：
  1) 扫 `state/hold/*.md`（await_done / await_sign / drift），解析单号与类型；
  2) 按卡片当前状态目录解析承接角色（check/dev→dev，test→qa，pm-review/test-review→pm）；
     卡片缺失 → 按 hold 类型与索引状态兜底并留痕；
  3) 取 `agents.yaml` 适配器链，依次 deliver 指针消息（单号 + 任务单路径 + 当前阶段）；
  4) 成功记 `state/wakeup.jsonl`，同 (单号, 阶段) 按 `repeat_sec × backoff^n` 退避；
  5) 达 `max_wakes` 或 probe=needs_attention → 写 `state/escalations.jsonl`；
  6) `drift` 类 hold 不推送，只留 `skipped/drift` 审计记录。

边界（设计 §4.1 五不变量 + 派单 §五）：
- 不写 `tasks/`、`state/hold/`、`DONE_*`、台账、索引、流水；本模块只写
  `state/wakeup.jsonl` 与 `state/escalations.jsonl`（均经 safeio 统一写入口）；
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
                 warnings: list[str]) -> tuple[str | None, str | None]:
    """返回 (角色, 阶段)。角色无法解析 → (None, None)。"""
    if card_state in STATE_ROLE:
        return STATE_ROLE[card_state], card_state
    role = HOLD_FALLBACK_ROLE.get(hold.kind)
    word = read_index_word(hold.index_row, hold.task_id)
    stage = WORD_STAGE.get(word) if word else None
    if hold.kind == "await_done" and word in WORD_ROLE:
        role = WORD_ROLE[word]
    if role:
        warnings.append(
            f"{hold.task_id}: 卡片缺失，按 hold 类型 {hold.kind} + 索引状态 {word or '-'} 兜底 role={role}")
    return role, stage


def pointer_for(task_id: str) -> str:
    """任务单指针路径（仓库相对路径；找不到派单件时给可读模式串，不拼绝对路径）。"""
    repo = _v1_root().parent.parent
    flow = repo / "虚拟团队" / "流转"
    try:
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


def _successes(records: list[dict], task_id: str, stage: str) -> list[dict]:
    return [r for r in records
            if r.get("task_id") == task_id and r.get("stage") == stage
            and r.get("event") == "delivered"]


def _last_at(records: list[dict]) -> datetime | None:
    for rec in reversed(records):
        at = rec.get("at")
        dt = parse_iso(at) if isinstance(at, str) else None
        if dt is not None:
            return dt
    return None


def _already_escalated(records: list[dict], task_id: str,
                       stage: str, reason: str) -> bool:
    return any(r.get("task_id") == task_id and r.get("stage") == stage
               and r.get("reason") == reason for r in records)


def escalate(now: datetime, hold: Hold, stage: str, role: str,
             reason: str, wakes: int) -> bool:
    """写升级事件（同单同阶段同原因幂等）。返回是否新写入。"""
    records = _read_jsonl(ESC_LOG)
    if _already_escalated(records, hold.task_id, stage, reason):
        return False
    _append_jsonl(ESC_LOG, {
        "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "task_id": hold.task_id,
        "stage": stage,
        "role": role,
        "reason": reason,
        "wakes": wakes,
    })
    return True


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
        card_state, _card, card_warn = read_card(hold.task_id)
        if card_warn:
            warnings.append(f"{hold.task_id}: {card_warn}")
        role, stage = resolve_role(hold, card_state, warnings)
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

        wakes = _successes(_read_jsonl(WAKE_LOG), hold.task_id, stage)
        n = len(wakes)
        last = _last_at(wakes)
        if n >= max_wakes:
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
            chain, role, hold.task_id, pointer_for(hold.task_id), stage)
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

        _append_jsonl(WAKE_LOG, {
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "task_id": hold.task_id,
            "stage": stage,
            "role": role,
            "event": "delivered",
            "channel": getattr(result, "channel", getattr(adapter, "name", "")),
            "detail": str(getattr(result, "detail", "")),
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
