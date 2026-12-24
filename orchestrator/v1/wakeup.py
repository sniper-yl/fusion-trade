#!/usr/bin/env python3
"""orchestrator/v1 · wakeup.py —— 自流转适配层 M3 唤醒器（设计 §4.6，DS-DEV-317）

职责（只做唤醒，不碰数据面判定）：
  1) 扫 `state/hold/*.md`（await_done / await_sign / drift），解析单号与类型；
  2) 按卡片当前状态目录解析承接角色（check/dev→dev，test→qa，pm-review/test-review→pm）；
     卡片缺失 → 按 hold 类型与索引状态兜底并留痕；
  3) 取 `agents.yaml` 适配器链，依次 deliver 指针消息（单号 + 任务单路径 + 当前阶段）；
     3b) M1/F-5（DS-DEV-359）：`role=pm` 且 `stage ∈ {pm-review, test-review}` 时**不做任何投递**
         ——写 `state/pm_inbox/<单号>.md` 待人工签摘要 + `wakeup.jsonl` 记事件
         `manual_sign_required`（reason=`pm_sign_not_automatable`，不写 delivered，
         不入 backoff/max_wakes 计数；PM 判定权不外包，实证 #696/#699）；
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
  escalations 含 `escalated` 与 `cleared_on_progress` 两类事件，均只追加；
  M1/F-5 起另写 `state/pm_inbox/<单号>.md`——仅 PM 签字段待人工签摘要，不改卡片/索引）；
- 推送只投递指针，不注入提示词/范围/判据正文；
- 适配器异常不阻塞、全部失败时退出码仍为 0；
- 平台无关：不出现平台专名与绝对路径（差异全部在适配器与 yaml）；
- 时钟可注入（`--now`），退避/升级测试不依赖真实 sleep。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import state_map as sm  # noqa: E402
import done_receipt  # noqa: E402
import claims  # noqa: E402  DS-DEV-356 F4：认领（冲突即跳过、不重试）
import artifacts  # noqa: E402  D2/D3：产物在案无回执探测（与 v1bridge 共用唯一实现）
import levels  # noqa: E402  DS-DEV-356：L0–L4 / 三类熔断 / 分级告警 / heartbeat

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
# M1/F-5（DS-DEV-359）：PM 签字段——判定权不外包，此二段对 pm 零投递
# （pm_inbox 待人工签 + manual_sign_required，不计 backoff/max_wakes）。
PM_SIGN_STAGES: tuple[str, ...] = ("pm-review", "test-review")
PM_SIGN_ACTIONS = {
    "pm-review": "accept/review（受理检查 + 粗评放行）",
    "test-review": "close（结案评审 + 签字 close）",
}

# DS-DEV-343 ① 完成契约：DONE 文件为唯一完成判据；turn_state 降级为提示。
#   墙钟超时回收：投递后超过 DONE_TIMEOUT_S 仍未见 DONE 文件 → 再投一轮（不依赖易失通知）。
#   取值依据：idle_s=1800（宿主空闲退出）→ 2×idle_s=3600，确保宿主有足够时间完成回合；
#   repeat_sec=900（cron 间隔）→ 4×repeat_sec=3600，与退避节奏对齐。
DONE_TIMEOUT_S = 3600.0
# DS-DEV-343 ③ parked 出口：max_wakes 升级后按墙钟窗口重投（非 continue 永久卡死）。
#   取值依据：与 DONE_TIMEOUT_S 同量级，episode 升级后等 1h 再重投（与退避计数分离）。
PARKED_REDELIVER_S = 3600.0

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


def _epoch_or_iso_threshold(epoch: float | int | str | datetime | None) -> datetime | None:
    """Convert epoch float/int or ISO string to UTC datetime threshold.

    Accepts:
    - int/float: epoch timestamp -> UTC datetime via fromtimestamp
    - str: ISO8601 format (with Z/+00:00) -> parse_iso, or fallback to epoch
    - datetime: return as-is (assumed UTC if naive)
    - None: return None
    """
    if epoch is None:
        return None
    if isinstance(epoch, datetime):
        if epoch.tzinfo is None:
            return epoch.replace(tzinfo=timezone.utc)
        return epoch.astimezone(timezone.utc)
    if isinstance(epoch, (int, float)):
        return datetime.fromtimestamp(epoch, timezone.utc)
    if isinstance(epoch, str):
        # Try ISO parsing first
        try:
            result = parse_iso(epoch)
            if result is not None:
                return result
        except (TypeError, ValueError):
            pass
        # Fallback: try epoch conversion from string
        try:
            return datetime.fromtimestamp(float(epoch), timezone.utc)
        except (TypeError, ValueError, OSError):
            return None
    return None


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

    DS-DEV-343 ② 路由修复：角色映射与卡阶段目录映射对齐。
    旧映射仅按 STATE_ROLE（check→dev、dev→dev），忽略卡片 role 字段，
    致 DE/AR 线单误投 dev 会话（DE-296 式误投）。
    新映射：check/dev 阶段优先取卡片 task["role"] 小写（DE→de、AR→ar、
    QA→qa、DEV→dev），与 agents.yaml 角色键一致；卡片 role 缺失或为空时
    回退 STATE_ROLE[stage]；test 阶段恒定 qa；pm-review/test-review 恒定 pm。
    """
    if card_state in STATE_ROLE:
        stage = card_state
        if stage in ("check", "dev") and card and card.get("role"):
            card_role = str(card["role"]).lower()
            default_role = STATE_ROLE[stage]
            if card_role != default_role:
                warnings.append(
                    f"{hold.task_id}: 卡片 role={card_role} 覆盖默认 {default_role}"
                    f"（stage={stage}），按卡片 role 路由")
            return card_role, stage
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


def _v1_write(rel: str, content: str, *, append: bool = False) -> None:
    """v1 唯一写入口（R3 不变式：wakeup.py 内安全写入口只出现一次）。

    DS-DEV-359 M1：pm_inbox 待签摘要（非 jsonl）也经此写，
    故写入口仍是单点，审计日志与待签摘要共用同一守卫。
    """
    safeio.v1_write(rel, content, append=append)


def _append_jsonl(rel: str, rec: dict) -> None:
    _v1_write(rel, json.dumps(rec, ensure_ascii=False) + "\n", append=True)


def _write_text(rel: str, body: str) -> None:
    """v1 内部文本写入口（非 jsonl；DS-DEV-359 M1 的 pm_inbox 待签摘要走这里）。"""
    _v1_write(rel, body)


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


def nonce_seen(records: list[dict], task_id: str, stage: str, nonce: str,
               now: datetime, window_s: float) -> bool:
    """E8 幂等：同 (单号, 阶段, nonce) 在窗口内已投递/完成过 → 重复（跳过）。

    换 nonce 即换指纹 → **必须放行**（幂等键含 nonce，不是只按单号+阶段去重）。
    重投方若要「窗口内重新投递」，须换 nonce（`FT_WAKE_NONCE` 或新 uuid）。
    """
    for rec in reversed(records):
        if rec.get("task_id") != task_id or rec.get("stage") != stage:
            continue
        if rec.get("event") not in ("delivered", "completed"):
            continue
        if rec.get("nonce") != nonce:
            continue
        at = parse_iso(rec.get("at")) if isinstance(rec.get("at"), str) else None
        return bool(at) and (now - at).total_seconds() < window_s
    return False


def _last_delivered_at(records: list[dict], task_id: str,
                       stage: str,
                       since: datetime | None = None) -> datetime | None:
    """同 (单号, 阶段) 最近一次 delivered/completed 事件时刻（DS-DEV-343 ① 墙钟超时用）。"""
    best = None
    for r in records:
        if r.get("task_id") != task_id or r.get("stage") != stage:
            continue
        if r.get("event") not in ("delivered", "completed"):
            continue
        if since is not None:
            dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
            if dt is None or dt < since:
                continue
        dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
        if dt is not None and (best is None or dt > best):
            best = dt
    return best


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


def _last_escalation_at(records: list[dict], task_id: str,
                        stage: str, reason: str) -> datetime | None:
    """同 (单号, 阶段, 原因) 最近一次升级时刻（DS-DEV-343 ③ parked 出口用）。"""
    best = None
    for r in records:
        if r.get("task_id") != task_id or r.get("stage") != stage:
            continue
        if _is_escalated_row(r) and r.get("reason") == reason:
            dt = parse_iso(r.get("at")) if isinstance(r.get("at"), str) else None
            if dt and (best is None or dt > best):
                best = dt
    return best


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


def _done_landed(task_id: str, role: str | None,
                 stage: str | None = None) -> bool:
    """DONE 是否已落入 `state/receipts/` 且**属于当前阶段**（DS-DEV-352 复合键）。

    DS-DEV-337 T1-b 判据 C：回执已归案 → episode 解除。
    DS-DEV-352 D1 根治：判据键由「单号」改为 `(单号, 阶段)` —— 同单 dev 阶段回执
    不得让 test / pm-review 阶段被判已完成（旧实现「任一 DONE_*<单号>* 落盘即完成」
    已造成 DS-DEV-351 五次 skipped_duplicate 静默假成功）。唯一实现见 `done_receipt.py`
    （与一次性通道适配器的 `_done_exists` 共用同一函数，口径不得各写一套）。"""
    return done_receipt.done_landed(task_id, stage, role, root=_v1_root())


# ---------- D3（C-4）投递前三条守卫 ----------
# 任一命中 → `skipped: guard`，不 spawn。语义：执行方已交付（等 advance 收）/
# 已有在办认领（别人生抢）/索引已暂缓（非业务暂停），三种都不该再唤醒。

def _done_any_stage_mtime_after(task_id: str, stage: str,
                                pending_at: dict | None) -> Path | None:
    """D3-1：存在任意阶段的 DONE（`DONE_<tid>.md`）且 mtime 晚于本阶段 pending_at。

    「任意阶段」含 sessions 各角色目录 + state/receipts；mtime 早于 pending_at 的
    旧回执不算（那是上一阶段的旧账）。pending_at 缺该阶段登记 → 无法比对，返回 None
    （不误挡正常路径）。
    """
    epoch = (pending_at or {}).get(stage)
    if not epoch:
        return None
    try:
        threshold = _epoch_or_iso_threshold(epoch)
    except (TypeError, ValueError):
        return None
    if threshold is None:
        return None
    root = _v1_root()
    cands: list[Path] = []
    for d in ("sessions/dev", "sessions/qa", "sessions/pm", "sessions/ar",
              "state/receipts"):
        cands.extend(sorted((root / d).glob(f"DONE_{task_id}*.md")))
    for p in cands:
        try:
            mt = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
        except OSError:
            continue
        if mt > threshold:
            return p
    return None


def _claim_fresh(task_id: str, stage: str, now: datetime | None = None) -> dict | None:
    """D3-2：`state/claims/<tid>__<stage>.json` 存在且心跳新鲜 → 有人在办。"""
    try:
        claim = claims.read(task_id, stage)
    except Exception:  # noqa: BLE001  认领读取异常不阻断投递（与既有容错一致）
        return None
    if claim and claims.is_fresh(claim, now=now):
        return claim
    return None


def _artifact_after_pending(task_id: str, stage: str, pending_at: dict | None,
                            card: dict | None = None) -> Path | None:
    """D2/D3（C-3）：交付/复核产物已在案且晚于本阶段 pending_at，但无 DONE → 不重投。

    只在产物 mtime **晚于**本阶段投递时刻时命中：上一阶段遗留的旧产物不算（不挡正常路径）。
    pending_at 无登记 → 返回 None（不误挡）。
    """
    epoch = (pending_at or {}).get(stage)
    if not epoch:
        return None
    try:
        threshold = _epoch_or_iso_threshold(epoch)
    except (TypeError, ValueError):
        return None
    if threshold is None:
        return None
    art = artifacts.find_any(task_id, root=_v1_root(), flow_override=(card or {}).get("flow_override"))
    if art is None:
        return None
    try:
        if datetime.fromtimestamp(art.stat().st_mtime, timezone.utc) > threshold:
            return art
    except OSError:
        return None
    return None


def _index_word_is_paused(task_id: str, index_row: int | None,
                          card_state: str | None, card: dict | None = None) -> bool:
    """D3-3：索引状态词 =「暂缓」→ 显式跳过（不再依赖 WORD_ROLE 无该词间接实现）。

    索引覆盖路径（卡片 `index_override`，DS-DEV-356 F2 既有字段）优先，缺失时读权威索引。
    """
    word = None
    try:
        import three_read  # 延迟导入：正常路径不需要读索引
        override = (card or {}).get("index_override")
        if index_row is not None:
            idx = three_read.read_index(index_row, task_id, override)
            if idx.get("found") and idx.get("tid_in_row"):
                word = idx.get("status_word")
    except Exception:  # noqa: BLE001  读索引失败不得阻塞唤醒
        word = None
    if not word:
        word = read_index_word(index_row, task_id)
    if word:
        return word.strip() == "暂缓"
    # 索引读不到词时退回卡片状态：卡片已 done 也算「不该再投」（不是暂缓，但不投）
    return card_state == "done"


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
        if r.get("source") == "levels":   # DS-DEV-356：分级告警（L0–L4）不参与 hold 对账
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
        if _done_landed(tid, r.get("role"), stg):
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


def _log_downgraded(task_id: str, stage: str, role: str,
                    attempts: list[dict], now=None) -> None:
    """D9：链式降级明细写入 wakeup.jsonl（event=downgraded, from=<adapter>, to=<next>）。

    仅在前一适配器 ok=False 且链中还存在下一跳时记一条；成功在首跳则 0 条。
    """
    now = now or datetime.now(timezone.utc)
    for i in range(len(attempts) - 1):
        att = attempts[i]
        if att.get("ok") is False:
            try:
                _append_jsonl(WAKE_LOG, {
                    "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "task_id": task_id,
                    "stage": stage,
                    "role": role,
                    "event": "downgraded",
                    "from": att.get("channel"),
                    "to": attempts[i + 1].get("channel"),
                    "detail": str(att.get("detail") or ""),
                })
            except Exception:  # noqa: BLE001 留痕旁路不得影响主流程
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


# --------------------------------------------------------------------------- #
# M1/F-5（DS-DEV-359）：PM 签字段零自动 spawn
# --------------------------------------------------------------------------- #
def pm_manual_sign_request(hold: Hold, stage: str, hp: Path,
                           card: dict | None, now: datetime,
                           warnings: list[str]) -> None:
    """`pm` + `pm-review`/`test-review` 不投递任何适配器，改写「待人工签」。

    - 写 `state/pm_inbox/<单号>.md` 待签摘要（单号 / 阶段 / 待签动作 / 文件路径）；
    - 记 `wakeup.jsonl` 事件 `manual_sign_required`（reason=`pm_sign_not_automatable`）；
    - **不写 delivered** → 天然不入 backoff/max_wakes 计数（设计行为，非失败重试，
      派单 §M1.1 第 3 点）；
    - 幂等：同单同阶段待签文件在位时本轮静默短路，不重写文件、不重复记事件
      （cron 每 tick 一条会刷屏）；PM 签后删除该文件，hold 若仍未解除，下轮重挂待签。
    """
    rel = f"state/pm_inbox/{hold.task_id}.md"
    path = _v1_root() / rel
    if path.exists():
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        if f"stage: {stage}" in text:
            return
    at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    action = PM_SIGN_ACTIONS.get(stage, "review")
    body = "\n".join([
        "---",
        f"task_id: {hold.task_id}",
        f"stage: {stage}",
        "role: pm",
        "event: manual_sign_required",
        "reason: pm_sign_not_automatable",
        f"created_at: {at}",
        f"hold: {hold.kind}",
        f"card_state: {(card or {}).get('state') or '-'}",
        "---",
        "",
        f"# 待人工签 · {hold.task_id} · {stage}",
        "",
        f"- 单号：{hold.task_id}",
        f"- 阶段：{stage}",
        f"- 待签动作：{action}",
        f"- 来源：state/hold/{hp.name}（{hold.kind}）",
        "- 依据：DS-DEV-359 M1/F-5——PM 签字段 wakeup 零投递（判定权不外包；",
        "  #696 自动代签结案评审、#699 空转 45min 被 kill 两次实证）。",
        "- 处置：PM 本人评审并签字后删除本文件；hold 未解除则下轮自动重挂待签。",
        "",
    ])
    try:
        _write_text(rel, body)
        detail = f"pm_inbox={rel} action={action}"
    except Exception as exc:  # 落盘失败仍维持零投递口径，事件留痕供排障
        detail = f"pm_inbox_write_failed:{type(exc).__name__}:{exc}"
    _append_jsonl(WAKE_LOG, {
        "at": at,
        "task_id": hold.task_id,
        "stage": stage,
        "role": "pm",
        "event": "manual_sign_required",
        "reason": "pm_sign_not_automatable",
        "detail": detail,
        "warnings": warnings,
    })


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

    # DS-DEV-356 E6：heartbeat tick（全局熔断「heartbeat 停摆」判据的基线，每轮必写）
    levels.heartbeat_tick(now)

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
            # DS-DEV-356：非推送类 hold（drift / stopped_l4）按 kind 记 reason，便于区分停单原因
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": None,
                "role": None,
                "event": "skipped",
                "reason": hold.kind,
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

        # M1/F-5（DS-DEV-359）：PM 签字段零自动 spawn——短路在投递侧最前端，
        # 不取链不投递（E1①②）；manual_sign_required 非 delivered，不入下方
        # backoff/max_wakes 计数（E1⑤）；非签字段 pm 与非 pm 角色不受影响（E1③④）。
        if role == "pm" and stage in PM_SIGN_STAGES:
            pm_manual_sign_request(hold, stage, hp, card, now, warnings)
            continue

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
                # DS-DEV-343 ③ parked 出口：不再 continue 永久卡死，改按墙钟窗口重投。
                #   升级后等 PARKED_REDELIVER_S 再重投（与退避计数分离：退避按 n 推高，
                #   parked 重投按墙钟不重置 n，只允许重新投递）。
                last_esc = _last_escalation_at(esc, hold.task_id, stage, "max_wakes")
                if last_esc is not None and \
                        (now - last_esc).total_seconds() < PARKED_REDELIVER_S:
                    continue  # 升级后未到墙钟窗口：跳过本轮，下轮 cron 再判
                # 墙钟窗口已过：允许重投（不 continue），fall through 到投递逻辑
                _append_jsonl(WAKE_LOG, {
                    "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "task_id": hold.task_id,
                    "stage": stage,
                    "role": role,
                    "event": "parked_redeliver",
                    "detail": f"max_wakes 升级后墙钟窗口已过（{PARKED_REDELIVER_S:.0f}s），重投",
                    "warnings": warnings,
                })
            else:
                escalate(now, hold, stage, role, "max_wakes", n)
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
        # DS-DEV-356 E6/E7：熔断抑制（全局 / 角色）——只停自动投递，不判 PASS/FAIL
        br = levels.suppress_dispatch(role, now)
        if br:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "skipped",
                "reason": f"breaker:{br}",
                "detail": f"熔断生效（{br}）→ 停自动投递、转人工；PM 修复通道后 resume",
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            continue
        # D3（C-4）三条投递守卫：命中任一 → skipped: guard，不 spawn。
        # 顺序：已有 DONE（等 advance 收）→ claims 在办 → 索引暂缓。
        guard_reason = None
        guard_detail = ""
        done_path = _done_any_stage_mtime_after(
            hold.task_id, stage, (card or {}).get("pending_at"))
        if done_path is not None:
            guard_reason, guard_detail = "done", str(done_path)
        else:
            claim = _claim_fresh(hold.task_id, stage, now)
            if claim is not None:
                guard_reason = "claim"
                guard_detail = f"holder={((claim.get('claimant') or {}).get('session_id'))}"
            elif _index_word_is_paused(hold.task_id, hold.index_row, card_state, card):
                guard_reason, guard_detail = "paused", "index_word=暂缓"
            else:
                art = _artifact_after_pending(
                    hold.task_id, stage, (card or {}).get("pending_at"))
                if art is not None:
                    # D2（C-3）：产物在案、无回执 → 不再按普通未响应重投，留痕交给 collect
                    guard_reason, guard_detail = "no_receipt_but_artifact", str(art)
        if guard_reason is not None:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "skipped",
                "reason": "guard",
                "guard": guard_reason,
                "detail": guard_detail,
            })
            continue
        # DS-DEV-356 F4：认领（O_EXCL + ttl 7200 + 心跳）。他人持有且心跳新鲜 → 跳过、不重试
        # nonce：默认每轮新 uuid（换指纹）；`FT_WAKE_NONCE` 可显式指定，供重投方验证幂等（E8）
        nonce = (os.environ.get("FT_WAKE_NONCE") or "").strip() or uuid.uuid4().hex
        cst, crec = claims.acquire(hold.task_id, stage, role, now=now, nonce=nonce,
                                   pointer_path=pointer_for(hold.task_id, stage))
        if cst == claims.CONFLICT:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "skipped",
                "reason": "claim_conflict",
                "detail": f"holder_nonce={crec.get('nonce')} "
                          f"holder_pid={(crec.get('claimant') or {}).get('pid')} "
                          f"heartbeat_at={crec.get('heartbeat_at')}",
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            continue
        # DS-DEV-356 E8：幂等键 = (单号, 阶段, nonce)；窗口内同 nonce 重投 → 跳过，换 nonce 放行
        if nonce_seen(recs, hold.task_id, stage, nonce, now, repeat_sec):
            claims.release(hold.task_id, stage, nonce)
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "skipped",
                "reason": "nonce_dedup",
                "nonce": nonce,
                "detail": f"同 nonce 在 {int(repeat_sec)}s 窗口内已投递 → 幂等跳过（换 nonce 可放行）",
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            continue
        # DS-DEV-352 D1：投递**前**先做 (单号, 阶段) 复合键判定——本阶段回执已在案 →
        # 不投递，记 completed（旧实现只查单号：同单 dev 回执会让 test 阶段跳过）。
        pre_obs: list[str] = []
        pre_res = done_receipt.stage_events(hold.task_id, stage, role,
                                            root=_v1_root(), observations=pre_obs)
        if pre_res["done"]:
            claims.release(hold.task_id, stage, nonce)   # 完成 → 释放本 tick 认领
            levels.record_success(hold.task_id, stage, role, now=now)
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "completed",
                "channel": "(stage-composite)",
                "detail": f"本阶段 DONE 已在案 → 不重投（done_hits={','.join(pre_res['hits'])}）",
                "turn_state": "completed",
                "done_file": True,
                "done_stage": stage,
                "done_hits": pre_res["hits"],
                "warnings": warnings + chain_warnings + cfg_warnings + pre_obs,
            })
            continue
        warnings = warnings + pre_obs
        result, adapter, attempts = deliver_chain(
            chain, role, hold.task_id, pointer_for(hold.task_id, stage), stage)
        # D9：链式降级明细（from→to）——任一适配器 ok=False 且后面还有下一跳即记一条
        _log_downgraded(hold.task_id, stage, role, attempts, now)
        # DS-DEV-356 F4：认领只作**本次投递尝试**的锁——投递结束即释放（只释放自己的 nonce）。
        #   持续占用会与 repeat_sec 重投语义冲突（ttl 7200s 会把 15min 重投全挡成 conflict）；
        #   角色侧自取可用 `orchestrator.py claim` 持锁，届时下一轮 wakeup 判 conflict 跳过。
        claims.release(hold.task_id, stage, nonce)
        if result is None:
            # DS-DEV-356 E6/E7：分级处置（L0 重投 / L1 换通道已由链序完成 / L3 告警 / L4 停单）
            lv = levels.record_failure(hold.task_id, stage, role, "deliver_failed",
                                       detail=f"attempts={len(attempts)}", now=now)
            rolef = levels.record_role_failure(role, hold.task_id, now=now)
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "failed",
                "level": lv["level"],
                "fails": lv["fails"],
                "next_action": lv["action"],
                "nonce": nonce,
                "attempts": attempts,
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            # 告警 nonce 由「单号:阶段:级别:失败次数」派生：同失败数幂等、失败数变化即换指纹（E8）
            enonce = f"{hold.task_id}:{stage}:{lv['level']}:{lv['fails']}"
            if lv["level"] in ("L3", "L4"):
                levels.escalate(lv["level"], hold.task_id, stage, role, "deliver_failed",
                                detail=f"{lv['fails']} 次投递失败；{lv['action']}",
                                action=lv["action"], nonce=enonce, now=now)
            if lv["level"] == "L4":
                # 单卡停单（只停该卡，其余在途卡继续推进 → E7 隔离）
                levels.stop_card(hold.task_id, stage,
                                 [f"L4 停单：{lv['fails']} 次投递失败（{lv['action']}）"], now=now)
            if rolef["tripped"]:
                levels.escalate("L3", hold.task_id, stage, role, "role_breaker",
                                detail=f"同角色连续 {len(rolef['cards'])} 张卡失败：{rolef['cards']}",
                                action="停用该角色自动投递（全转人工），PM 修复通道后 resume",
                                nonce=f"{role}:{stage}:role_breaker:{len(rolef['cards'])}",
                                now=now)
            continue

        # DS-DEV-343 ① 完成契约：DONE 文件为唯一完成判据，turn_state 降级为提示。
        #   accepted/turn.completed/turn.killed 三态新用途：
        #   - accepted：通道已受理（设计 §4.3 不变量），仍记 delivered 事件；
        #   - turn.completed：宿主确认回合完成，但**不**据此判完成——只用于提示
        #     「角色可能已产出」，触发立即查 DONE 文件（不依赖易失通知）；
        #   - turn.killed：宿主确认回合被打断/强杀，记 turn_killed + alarm 上报。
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

        # DS-DEV-343 ①：投递成功后立即查 DONE 文件（唯一完成判据）。
        #   DS-DEV-352 D1：判据键 = (单号, 阶段) 复合键，只认本阶段回执 —— 同单 dev 回执
        #   不能让 test / pm-review 阶段被判 completed（旧缺陷静默假成功已根治）。
        #   DONE 已落盘 → 记 completed 事件（完成由文件确认，不依赖 turn_state）。
        #   DONE 未落盘 → 记 delivered 事件（仍在等角色产出），并检查墙钟超时。
        done_obs: list[str] = []
        done_res = done_receipt.stage_events(hold.task_id, stage, role,
                                             root=_v1_root(), observations=done_obs)
        done_landed = done_res["done"]
        if done_landed:
            claims.release(hold.task_id, stage, nonce)   # 完成 → 释放本 tick 认领（F4）
            levels.record_success(hold.task_id, stage, role, now=now)
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "completed",
                "channel": getattr(result, "channel", getattr(adapter, "name", "")),
                "detail": str(getattr(result, "detail", "")),
                "turn_state": turn_state or "accepted",
                "done_file": True,
                "done_stage": stage,
                "done_hits": done_res["hits"],
                "warnings": warnings + chain_warnings + cfg_warnings + done_obs,
            })
            # DONE 已落盘 → clear_on_progress 下一轮会清 hold；本轮不递增 n
            # （completed 不计入 max_wakes 计数——完成不是「角色不响应」）
            continue

        # DONE 未落盘：检查墙钟超时——上次投递超过 DONE_TIMEOUT_S 仍未见 DONE
        #   → 重投（回收不依赖易失通知，挂墙钟 + DONE 轮询）。
        #   与退避计数分离：退避按 n 推高（delivery 失败节奏），
        #   墙钟超时按墙钟不重置 n（成功投递后角色卡住，n 不变但墙钟到期重投）。
        last_delivered = _last_delivered_at(recs, hold.task_id, stage, cleared_dt)
        if last_delivered is not None and \
                (now - last_delivered).total_seconds() >= DONE_TIMEOUT_S:
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "timeout_redeliver",
                "detail": f"投递后 {DONE_TIMEOUT_S:.0f}s 仍未见 DONE 文件，墙钟超时重投",
                "warnings": warnings + chain_warnings + cfg_warnings,
            })
            # fall through 到投递逻辑（不 continue），重投一轮

        # PM-1463 方案A（一次性通道）+ 既有幂等去重：通道本轮**未发新投递**
        #   （一次性：进程仍在跑 / DONE 已在；适配器去重窗口命中）
        #   → 记 skipped_duplicate，不计 n、不触发升级。
        #   否则长任务每退避窗重查一次都会把 n 推到 max_wakes 假升级。
        if getattr(result, "skipped_duplicate", False):
            # 通道本轮未发新投递：本阶段 DONE 已在 → 上方 completed 分支已处理（不会到这里）；
            # 走到这里只剩「同 (单号, 阶段) 已有存活进程」（进程存活守卫，保留
            # skipped_duplicate 语义：wakeup 不计 n 不升级）。DS-DEV-352 起通道内 DONE 判据
            # 同样是 (单号, 阶段) 复合键，不会因它阶段回执跳过。
            _append_jsonl(WAKE_LOG, {
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": hold.task_id,
                "stage": stage,
                "role": role,
                "event": "skipped_duplicate",
                "channel": getattr(result, "channel", getattr(adapter, "name", "")),
                "detail": str(getattr(result, "detail", "")),
                "turn_state": turn_state or "accepted",
                "warnings": warnings + chain_warnings + cfg_warnings + done_obs,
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
            "turn_state": turn_state or "accepted",
            "nonce": nonce,
            "warnings": warnings + chain_warnings + cfg_warnings,
        })
        levels.record_success(hold.task_id, stage, role, now=now)  # 投递成功 → 失败计数清零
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
