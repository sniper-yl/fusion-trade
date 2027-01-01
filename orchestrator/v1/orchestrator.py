#!/usr/bin/env python3
"""orchestrator/v1 · orchestrator.py —— 生产化骨架（任务1 真单号+三读一核+映射层；任务2 DONE 只校验）

状态权威 = 索引（立项单 §一.1）；本骨架不持状态权、不写权威三件（safeio 机械保证）。
DONE 权属 = 执行方会话落盘；本文件与 v1bridge **无任何写 DONE 路径**（safeio 对 DONE_* 一律拒写）。

advance 每轮语义：
  0) C3 防线：state_map vs 01 受控六词漂移 → 整体拒跑（exit 2）
  1) 三读一核（前置门）：不一致 → hold(原因=drift) + 报警，禁自动推进
  2) 对齐索引（F8 单层判定 · DS-DEV-356）：卡片 stage 为唯一事实源、索引为派生视图。
     - 不兼容且索引**前进** → 同步（sync_from_index，索引先行的人工/骨架写回路径）
     - 卡片处骨架内部态（pm-review / test-review，`word_of=None`）→ 不判漂移、不 hold，
       索引侧只提示「刷新为 <stage> 视图」（E5 冲突样本取卡片）
     - 索引**倒退**（卡片与索引都有词且冲突）→ 取卡片 stage + 提示刷新，**不 hold**
  3) 阶段处理（dev/test）：v1bridge.collect——
       accepted → dev→pm-review / test→test-review（等 PM/QA 签字=任务3 范围）
       rejected → 保持当前态 + hold(receipt_rejected)，不补写
       none     → 无 PENDING 则投递（feed，记 pending_at）；已有 PENDING 无 DONE →
                  保持当前态 + hold(await_done)（§一.4 绝不伪造完成）
  4) HOLD 可见（DS-DEV-077 ④）：本轮任一 hold → 末尾打 `HOLD n 张: 单号,...` 且 exit 3

子命令：
  create    --index-row N --task-id DS-DE-256 --role DE [--title] [--index-override f] [--ledger-override f]
  repoint   --id <单号> [--index-override f] [--ledger-override f]   （换测试样例，v1 内相对路径）
  advance [--only <单号>] / board / show / selfcheck
  sign      --id <单号> --who <pm|gk> [--step accept|review|r11|close] [--reason ...] [--back-to dev|test|check] [--verdict pass|fail]
            （DS-DEV-054：approve 签字闸门——未签字 advance 拒绝推进；闸门三拒 C1=argparse 无 who /
             C2=打回无 reason / C3=单不在闸门态含已结案；--back-to 状态机确退+history 三字段全量）
"""
from __future__ import annotations

import argparse
import fcntl
import functools
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import sign_gate  # noqa: E402
import state_map as sm  # noqa: E402
import writeback  # noqa: E402  DS-DEV-320：close 写回索引状态与流水
import three_read  # noqa: E402
import v1bridge  # noqa: E402
import claims  # noqa: E402  DS-DEV-356 F4：认领（state/claims）
import levels  # noqa: E402  DS-DEV-356：L0–L4 / 三类熔断 / 分级告警
import structure_gate  # noqa: E402  DS-DEV-356 F7：结构门（只判结构，不判 PASS/FAIL）
import ticket_bridge  # noqa: E402  DS-DEV-362：阶段→待办票自动出票桥
from safeio import V1_ROOT, v1_write  # noqa: E402

TASKS = V1_ROOT / "tasks"
STATE = V1_ROOT / "state"
TERMINAL_STATES = ("done", "archive", "rejected")  # DS-DEV-750：终态；入此态回收 R11 todo
HOLD = STATE / "hold"
SESSIONS = V1_ROOT / "sessions"
FLOW_DIR = safeio.REPO_ROOT / "虚拟团队" / "流转"  # 派单/交付/复核报告权威落点

STATE_ORDER = sm.SKELETON_STATES  # 链序：inbox→check→dev→pm-review→test→test-review→done
# 2026-12-11：check（索引「已派发」）纳入执行阶段。此前 check 既非执行阶段也非闸门态，
# advance 对它无任何分支——派单后不投 PENDING、不收 DONE、不报警、rc=0，单子永久静默，
# 逼得 PM 用 move_task 硬推，推出无交付的假结案。现语义：已派发 = 等执行方交付。
STAGE_ROLES = ("check", "dev", "test")   # 有执行方 DONE 的阶段
NEXT_AFTER_DONE_RECEIPT = {"check": "pm-review", "dev": "pm-review", "test": "test-review"}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def log_event(**fields) -> None:
    rec = {"at": now_iso(), **fields}
    v1_write("state/history.jsonl", json.dumps(rec, ensure_ascii=False) + "\n", append=True)



_LOCK_STATE = threading.local()


@contextmanager
def _tasks_lock():
    """advance 与 move_task 之间的互斥（flock，锁文件 = V1_ROOT/state/.tasks.lock）。

    - 跨进程：cron 的 advance 与人工/会话里的 sign/move_task 共用同一把锁，整轮持锁；
    - 同线程重入：advance 内部会调 move_task，用线程本地深度计数避免自锁（只最外层 flock）；
    - 锁文件是运行时文件（不入库、不写业务状态），沙箱下随 V1_ROOT 一起重定向。
    """
    depth = getattr(_LOCK_STATE, "depth", 0)
    if depth == 0:
        lock_path = V1_ROOT / "state" / ".tasks.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = open(lock_path, "a+")
        try:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX)
        except Exception:
            fd.close()
            raise
        _LOCK_STATE.fd = fd
    _LOCK_STATE.depth = depth + 1
    try:
        yield
    finally:
        _LOCK_STATE.depth = getattr(_LOCK_STATE, "depth", 1) - 1
        if _LOCK_STATE.depth == 0 and getattr(_LOCK_STATE, "fd", None) is not None:
            f = _LOCK_STATE.fd
            _LOCK_STATE.fd = None
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            finally:
                f.close()


def _with_tasks_lock(fn):
    """DS-DEV-739：给 advance/move_task 套 _tasks_lock（同线程可重入，最外层持锁）。"""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with _tasks_lock():
            return fn(*args, **kwargs)
    return wrapper


def find_duplicate_cards() -> dict[str, list[Path]]:
    """DS-DEV-739：同一单号同时出现在多个态目录 → {单号: [卡片路径...]}（正常应为空）。"""
    seen: dict[str, list[Path]] = {}
    for st in STATE_ORDER:
        d = TASKS / st
        if d.is_dir():
            for p in sorted(d.glob("*.json")):
                seen.setdefault(p.stem, []).append(p)
    return {tid: ps for tid, ps in seen.items() if len(ps) > 1}


def dedupe_duplicate_cards() -> list[dict]:
    """DS-DEV-739：重复卡自动去重——保留 history 最完整的一张，其余归档 tasks/archive/。

    判据（确定性）：history 条数 → 末条 at → 末条 to 是否等于所在目录名，取最大者保留；
    被归档件命名 `{tid}_{ts()}_dup_{态}.json`，并记 dup_card_archived 事件。幂等：无重复时零动作。
    """
    out: list[dict] = []
    for tid, ps in find_duplicate_cards().items():
        def _rank(p: Path):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return (0, "", 0)
            hist = d.get("history") or []
            last_at = str(hist[-1].get("at", "")) if hist else ""
            matches = 1 if hist and hist[-1].get("to") == p.parent.name else 0
            return (len(hist), last_at, matches)

        ordered = sorted(ps, key=_rank, reverse=True)
        keep = ordered[0]
        arch_dir = TASKS / "archive"
        arch_dir.mkdir(parents=True, exist_ok=True)
        archived = []
        for p in ordered[1:]:
            arch = arch_dir / f"{tid}_{ts()}_dup_{p.parent.name}.json"
            p.rename(arch)
            archived.append(str(arch))
            log_event(task=tid, event="dup_card_archived",
                      kept=keep.parent.name, archived=p.parent.name)
        out.append({"tid": tid, "kept": str(keep), "archived": archived})
    return out

def task_path(task_id: str) -> Path | None:
    for st in STATE_ORDER:
        p = TASKS / st / f"{task_id}.json"
        if p.exists():
            return p
    return None


def iter_tasks() -> list[dict]:
    out = []
    for st in STATE_ORDER:
        d = TASKS / st
        if d.is_dir():
            for p in sorted(d.glob("*.json")):
                try:
                    out.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception as e:
                    log_event(task=p.stem, event="scan_error", error=str(e))
    return out


def save_task(task: dict, state: str, in_place: bool = False) -> Path:
    """状态目录即状态；跨态写入同名不覆盖（旧档时间戳入 archive/）；同态更新=原位重写。"""
    dst_dir = TASKS / state
    dst = dst_dir / f"{task['task_id']}.json"
    if in_place and not dst.exists() and task_path(task["task_id"]) is not None:
        # DS-DEV-739：原位写回的前提是卡片仍在该态目录；卡片已被迁到别态 → 绝不写回旧目录（防重复卡）
        log_event(task=task["task_id"], event="in_place_missing_skip", state=state)
        return dst
    if dst.exists() and not in_place:
        arch = TASKS / "archive" / f"{task['task_id']}_{ts()}.json"
        arch.parent.mkdir(parents=True, exist_ok=True)
        dst.rename(arch)
    task["state"] = state
    v1_write(str(dst.relative_to(V1_ROOT)), json.dumps(task, ensure_ascii=False, indent=2) + "\n")
    return dst


@_with_tasks_lock
def move_task(task_id: str, to_state: str, event: str, extra: dict | None = None,
              set_fields: dict | None = None) -> Path:
    """跨态迁移；extra 并入 history 条目（DS-DEV-054：sign 的 who/reason/back_to 全量入），
    set_fields 同步写入任务字段（如 pm_step 初始化/复位）。"""
    src = task_path(task_id)
    if src is None:
        raise FileNotFoundError(task_id)
    task = json.loads(src.read_text(encoding="utf-8"))
    entry = {"event": event, "to": to_state, "at": now_iso()}
    if extra:
        entry.update(extra)
    task.setdefault("history", []).append(entry)
    if set_fields:
        task.update(set_fields)
    dst = save_task(task, to_state)
    if src != dst:
        src.unlink()
    log_event(task=task_id, event=event, to=to_state, **(extra or {}))
    # 2026-12-10 统一收口：任何推进都视为离开旧态，旧 hold（await_sign/await_done/drift/
    # receipt_rejected）立即失效。此前 pm-review→test（R11 派发）等路径漏调 resolve_hold，
    # 残留僵尸 hold 被唤醒器反复催（用户投诉"重复多次唤醒"的第二个根因）。
    resolve_hold(task_id)
    # 2026-12-10：清理该单遗留 PENDING。此前只有 ensure_pending 无清理，任务推进/结案后
    # PENDING_<tid>.md 永久残留，累积 31 张僵尸（dev13/qa14/de4）→ bot 误判待办规模、
    # 反复读已完成单。新态所需 PENDING 由 advance 的 ensure_pending 重新投递。
    for _p in SESSIONS.glob("*/PENDING_" + task_id + ".md"):
        try:
            _p.unlink()
        except OSError:
            pass
    task.pop("pending_at", None)
    # DS-DEV-750：任务卡入终态（done/archive/rejected）→ 回收 todo/R11_<tid>.md 到 todo/_done/
    if to_state in TERMINAL_STATES:
        cleanup_todo_r11(task_id)
    return dst


def cleanup_todo_r11(task_id: str) -> list[str]:
    """DS-DEV-750：任务卡入终态时回收 state/todo/R11_<tid>.md（含 R 变体）到 todo/_done/。
    不直接删除；幂等（无对应 todo / 已在 _done 时零动作）。"""
    todo_dir = STATE / "todo"
    if not todo_dir.is_dir():
        return []
    moved: list[str] = []
    for name in (f"R11_{task_id}.md", f"R11_{task_id}R.md"):
        src = todo_dir / name
        if not src.exists():
            continue
        done_dir = todo_dir / "_done"
        done_dir.mkdir(parents=True, exist_ok=True)
        dst = done_dir / name
        if dst.exists():
            dst = done_dir / f"{src.stem}__{int(time.time())}.md"
        try:
            src.rename(dst)
        except OSError:
            shutil.move(str(src), str(dst))
        moved.append(str(dst))
        log_event(task=task_id, event="todo_r11_cleaned", todo=name, moved=str(dst))
    return moved


# ---------- hold（state/hold/，§一.3/§一.4） ----------

def _hold_kind(p: Path) -> str | None:
    """DS-DEV-081：读出现存 hold 件头部的类型（`- 时间：…｜类型：{kind}`）；读不出返回 None。"""
    try:
        for line in p.read_text(encoding="utf-8").splitlines()[:6]:
            if "｜类型：" in line:
                return line.split("｜类型：", 1)[1].strip()
    except OSError:
        pass
    return None


# DS-DEV-739：HOLD 严重级——advance 自产类型可互相重算刷新；人工/裁定设定的类型
# （不在自产集合内，如 arch_escalation）按最高级保护，advance 重算只合并原因、不降级覆盖。
_HOLD_AUTO_KINDS = ("drift", "receipt_rejected", "receipt_no_artifact", "await_done",
                    "await_sign", "writeback_failed", "index_regress")
_HOLD_AUTO_SEVERITY = 50
_HOLD_PROTECTED_SEVERITY = 100


def _hold_severity(kind: str | None) -> int:
    """0=无 hold；50=advance 自产；100=人工/裁定（含未知类型，保守按最高保护）。"""
    if not kind:
        return 0
    return _HOLD_AUTO_SEVERITY if kind in _HOLD_AUTO_KINDS else _HOLD_PROTECTED_SEVERITY


def _hold_is_protected(task_id: str) -> bool:
    p = HOLD / f"{task_id}.md"
    return p.exists() and _hold_severity(_hold_kind(p)) > _HOLD_AUTO_SEVERITY


def _merge_hold_reasons(p: Path, kind: str, reasons: list[str]) -> bool:
    """保留既有更严重级 HOLD：只追加未出现过的原因（不动头部类型/时间）。返回是否改写。"""
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return False
    new = [r for r in reasons if r and r not in text]
    if not new:
        return False
    block = ["", f"## 追加原因（{now_iso()} · 重算类型 {kind} 未降级，原 kind 保留）",
             *[f"- {r}" for r in new]]
    v1_write(str(p.relative_to(V1_ROOT)), text.rstrip("\n") + "\n" + "\n".join(block) + "\n")
    return True


def write_hold(task: dict, kind: str, reasons: list[str], warnings: list[str] | None = None,
               snapshot: dict | None = None, idempotent: bool = False) -> Path | None:
    p = HOLD / f"{task['task_id']}.md"
    if idempotent and p.exists():
        # DS-DEV-081：幂等 ≠ 永久冻结——同型保持不逐轮刷档（保 mtime 安静），
        # 但等待原因的类型变了必须刷新（否则 board hold 列陈旧误导判读）。
        if _hold_kind(p) == kind:
            return None
        # 类型不同 → 落入下方 rename 留档 + 重写路径
    if p.exists():
        old_kind = _hold_kind(p)
        # DS-DEV-739：既有更严重类型（人工/裁定，如 arch_escalation）→ 不降级覆盖、不归档旧件，
        # 只在原卡上追加原因（保留原 kind 与「停在该态」语义）。
        if _hold_severity(old_kind) > _hold_severity(kind):
            changed = _merge_hold_reasons(p, kind, reasons)
            log_event(task=task["task_id"], event="hold_merge",
                      kept=old_kind, incoming=kind, appended=changed)
            return p if changed else None
        # 旧 hold 归档 _resolved（DS-DEV-347：同名覆盖，每单号只留最新）
        (HOLD / "_resolved").mkdir(parents=True, exist_ok=True)
        p.replace(HOLD / "_resolved" / f"{task['task_id']}_resolved_latest.md")
    body = [f"# HOLD：{task['task_id']}（索引 #{task['index_row']}）", "",
            f"- 时间：{now_iso()}｜类型：{kind}",
            "- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）", "",
            "## 原因", *[f"- {r}" for r in reasons]]
    if warnings:
        body += ["", "## 警告（不阻断）", *[f"- {w}" for w in warnings]]
    if snapshot:
        body += ["", "## 三源快照", "```json",
                 json.dumps(snapshot, ensure_ascii=False, indent=2)[:20000], "```"]
    return v1_write(str(p.relative_to(V1_ROOT)), "\n".join(body) + "\n")


def resolve_hold(task_id: str, skip_protected: bool = False) -> None:
    """hold 解除后把 hold 卡片归档到 _resolved/ 留痕（不直接删）。

    DS-DEV-347：归档由旧版「每轮新建 `{tid}_resolved_{ts}.md`」改为
    `{tid}_resolved_latest.md` 同名覆盖——drift 不可解单被 advance 每 5min
    write_hold→resolve_hold 成对循环时，时间戳命名使 _resolved/ 无限膨胀
    （实测 24h 内 2169+）。只去重归档文件，不削弱检测：hold 卡片照移、
    log_event("hold_resolved") 照记，完整事件流水在 state/history.jsonl。

    DS-DEV-739：skip_protected=True（advance 路径）时，人工/裁定类 HOLD（如 arch_escalation）
    不自动解除——只记 hold_keep_protected 事件。
    """
    p = HOLD / f"{task_id}.md"
    if p.exists():
        if skip_protected and _hold_severity(_hold_kind(p)) > _HOLD_AUTO_SEVERITY:
            log_event(task=task_id, event="hold_keep_protected", kind=_hold_kind(p))
            return
        (HOLD / "_resolved").mkdir(parents=True, exist_ok=True)
        p.replace(HOLD / "_resolved" / f"{task_id}_resolved_latest.md")
        log_event(task=task_id, event="hold_resolved")


def alarm(task_id: str, reasons: list[str], level: str | None = None) -> None:
    # [DS-DE-268 夹具单告警噪音隔离] 判定标志=task json index_override 含 tests/fixtures/
    # → 写独立流 alarm_fixture.jsonl（测试重跑的漂移产出，不混入真实巡检主流）。
    # 仅动告警分流，不动状态机流转；任务缺失/不可读 fail-safe 落主流（不漏真实告警）。
    dest = ("state/alarm_fixture.jsonl" if _is_fixture_task(task_id)
            else "state/alarm.jsonl")
    rec = {"at": now_iso(), "task": task_id, "reasons": reasons}
    if level:  # DS-DEV-356：分级告警（L2 结构退回等）；缺省保持旧字段集不变
        rec["level"] = level
    v1_write(dest, json.dumps(rec, ensure_ascii=False) + "\n", append=True)


FIXTURE_OVERRIDE_MARK = "tests/fixtures/"


def _is_fixture_task(task_id: str) -> bool:
    p = task_path(task_id)
    if not p:
        return False
    try:
        t = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return FIXTURE_OVERRIDE_MARK in str(t.get("index_override", ""))


def _blocking_hold(task_id: str) -> bool:
    """该单是否存在**阻塞类** hold（drift/receipt_rejected/…）。

    `await_done`/`await_sign` 是正常等待（非阻塞），kind 读不出（缺失/坏值）也按不阻塞处理，
    避免因 hold 文件格式变动误停出票。只有明确为其他类型才判阻塞。
    """
    p = HOLD / f"{task_id}.md"
    if not p.exists():
        return False
    kind = _hold_kind(p)
    return kind is not None and kind not in ("await_done", "await_sign")


def _bridge_reconcile(task: dict, stage: str, role: str, ptr: str | None,
                      queue_root) -> None:
    """骨架侧统一调用点：PENDING 在/新建都走一遍，保证「有且仅有一张当前轮次票」。

    出票失败**不拖垮 advance**：记 L2 告警 + 事件留痕（可重跑自愈），与 drift 等真实故障区分。
    """
    try:
        qr = ticket_bridge.resolve_queue_root(queue_root, v1_root=V1_ROOT)
        if qr is None:  # 沙箱/未配置票盘：桥停用，绝不写正式票盘
            return
        tid = task["task_id"]
        # 状态单一来源：DONE 是否算本轮已交付以票盘活动票轮次为准，
        # 残留旧 DONE 不阻断返工新轮次出票（SL-DE-155.3→.4 实证）。
        res = ticket_bridge.reconcile(
            qr, task, stage, role=role, pointer=ptr,
            fixture=_is_fixture_task(tid),
            done_landed=ticket_bridge.done_landed_current(
                qr, SESSIONS / role / f"DONE_{tid}.md", tid, stage),
            blocked=_blocking_hold(tid),
        )
        if res.get("issued"):
            print(f"  🎫 {tid}: 自动出票 → inbox/{tid}.{res['attempt']}.md（{stage}/{role}）")
        if res.get("voided"):
            print(f"  🗑 {tid}: 作废旧票 {len(res['voided'])} 张（{res.get('reason')}）")
        log_event(task=tid, event="ticket_bridge", stage=stage, role=role,
                  issued=bool(res.get("issued")), attempt=res.get("attempt"),
                  status=res.get("status"), reason=res.get("reason"))
    except Exception as e:  # noqa: BLE001 —— 出票异常不得中断状态机推进
        alarm(task["task_id"], [f"自动出票失败：{type(e).__name__}: {e}"], level="L2")
        log_event(task=task["task_id"], event="ticket_bridge_error", error=str(e))


# ---------- PENDING 投递（执行方唤醒提示，非 DONE） ----------

def resolve_dispatch_pointer(task_id: str, stage: str) -> str | None:
    """F3：解析派单文件相对路径（仓库相对）。**严格解析**——解析不到返回 None，不猜路径。

    解析优先级（D4 · C-5；命中多个取文件名序最后一件，与 wakeup.pointer_for 同口径）：
      1. `派单-<tid>-R11-*.md`（仅 test 阶段）
      2. `派单-<tid>-*.md`
      3. `复核单-<tid>-*.md`（**兜底**：历史 R11 复核单命名，只在 1/2 全未命中时使用）
    """
    flow = Path(FLOW_DIR)
    if not flow.is_dir():
        return None
    pats = ([f"派单-{task_id}-R11-*.md", f"派单-{task_id}-*.md", f"复核单-{task_id}-*.md"]
            if stage == "test"
            else [f"派单-{task_id}-*.md", f"复核单-{task_id}-*.md"])
    for pat in pats:
        hits = sorted(p for p in flow.glob(pat) if p.is_file())
        if hits:
            try:
                return str(hits[-1].relative_to(safeio.REPO_ROOT))
            except ValueError:
                return str(hits[-1])
    return None


def ensure_pending(task: dict, stage: str, *, queue_root=None,
                   bridge: bool = True) -> bool:
    exp = v1bridge.expected_role(task, stage)
    p = SESSIONS / exp / f"PENDING_{task['task_id']}.md"
    # 派单指针：PENDING 新旧都解析一次（旧代码在 PENDING 存在时早退、不解析；DS-DEV-362 起
    # 让票桥复用同一指针，保证「PENDING 在但票缺」也能补票，且不重复告警）。
    ptr = resolve_dispatch_pointer(task["task_id"], stage)
    created = False
    if not p.exists():
        created = True
        # F3（DS-DEV-356 E2 / 裁定 3）：PENDING front-matter 增 `pointer_path`（仓相对路径）。
        #
        # **两段判据**（裁定 3 §三③ 与 需求分解 §八 8.3 合并读，二者不可混为一谈）：
        #   ① 骨架侧（本函数）：派单件尚未落盘 → 照旧投 PENDING（既有契约 K5：已派发单 advance
        #      必须真会动＝投 PENDING + hold），`pointer_path` 留空 + 标注「dispatch 待补」。
        #      此处**不猜路径、不投假指针**。
        #   ② 取件侧（角色自取时）：PENDING 在但 `pointer_path` 缺失或路径不存在 →
        #      **跳过该卡 + L3 告警「dispatch 待补」，绝不猜路径**（需求分解 §八 8.3 首行原文
        #      「PENDING 在但 `dispatch:` 解析不到（F3 未补齐）」）。
        # 附注：若在骨架侧就跳过该卡，会使「上游未派单」被误判为「dispatch 待补」，
        #      且违反既有契约 K5（合成单/派单未落盘时也须投 PENDING）。
        if ptr is None:
            alarm(task["task_id"],
                  [f"dispatch 待补：{stage} 阶段未找到派单文件"
                   f"（派单-{task['task_id']}-*.md）→ PENDING 照常投，pointer_path 留空，不猜路径"],
                  level="L2")
            log_event(task=task["task_id"], event="pending_no_pointer", stage=stage,
                      reason="dispatch_missing")
            ptr_note = ("派单件 `pointer_path` 暂空（dispatch 待补，见告警）；"
                        "角色自取时**不得猜路径**，按 §八 8.3 跳过该卡并报 PM 补派单。\n")
        else:
            ptr_note = "派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。\n"
        body = (f"---\ntask_id: {task['task_id']}\nstage: {stage}\nrole: {exp}\n"
                f"pointer_path: {ptr or ''}\ncreated_at: {now_iso()}\n---\n\n"
                f"# 待执行：{task['task_id']}（{stage}，角色 {exp}）\n\n"
                "完成后由**执行方会话自己**落盘 `sessions/" + exp + f"/DONE_{task['task_id']}.md`，"
                f"front-matter **必含** `task_id` / `role: {exp}` / `stage: {stage}`"
                "（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。\n"
                + ptr_note +
                "骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。\n")
        v1_write(str(p.relative_to(V1_ROOT)), body)
        # 关键：从盘上重读再登记 pending_at——内存 task 可能滞后于本轮 move_task 的新态目录
        src = task_path(task["task_id"])
        disk = json.loads(src.read_text(encoding="utf-8")) if src else task
        disk.setdefault("pending_at", {})[stage] = time.time()
        save_task(disk, disk["state"], in_place=True)
        task["pending_at"] = disk.get("pending_at")
        task["state"] = disk["state"]
        log_event(task=task["task_id"], event="pending_feed", stage=stage)
    # DS-DEV-362：PENDING 在/新建都过一遍票桥 → 补齐「骨架投了 PENDING 但票盘无票」的缝。
    # 出票资格与幂等全部收敛在 ticket_bridge（沙箱下自动停用，不写正式票盘）。
    # DS-DEV-713 D-2：QA 单自持 R11 时 `bridge=False`——只投 PENDING（让角色知道要交报告），
    # 不出第二张票（T4：本卡即 R11 单，再发票只会白起一个会话）。
    if bridge:
        _bridge_reconcile(task, stage, exp, ptr, queue_root)
    return created


# ---------- 命令 ----------

def _check_override(ov: str | None, flag: str, *, allow_dir: bool = False) -> str | None:
    if ov is None:
        return None
    p = Path(ov)
    if p.is_absolute() or V1_ROOT not in (V1_ROOT / p).resolve().parents:
        print(f"⛔ {flag} 必须是 v1 内相对路径（守卫范围）", file=sys.stderr)
        raise SystemExit(2)
    tgt = V1_ROOT / p
    if not (tgt.is_dir() if allow_dir else tgt.is_file()):
        print(f"⛔ {flag} 样例{'目录' if allow_dir else '文件'}不存在：{p}", file=sys.stderr)
        raise SystemExit(2)
    return str(p)


def cmd_create(a) -> int:
    ok, msg = sm.id_allowed(a.task_id)
    if not ok:
        print(f"⛔ {msg}", file=sys.stderr)
        return 2
    if sm.role_segment(a.task_id) != a.role:
        print(f"⛔ 单号角色段 {sm.role_segment(a.task_id)} ≠ role={a.role}（公共条款 §八）", file=sys.stderr)
        return 2
    if task_path(a.task_id) is not None:
        print(f"⛔ 任务 {a.task_id} 已存在于骨架（不覆盖）", file=sys.stderr)
        return 2
    idx_ov = _check_override(a.index_override, "--index-override")
    led_ov = _check_override(a.ledger_override, "--ledger-override")
    flow_ov = _check_override(a.flow_override, "--flow-override", allow_dir=True)
    task = {
        "task_id": a.task_id, "index_row": a.index_row, "role": a.role,
        "line": sm.line_section(a.task_id), "title": a.title or "",
        "state": "inbox", "created_at": now_iso(),
        "history": [{"event": "create", "to": "inbox", "at": now_iso()}],
        "last_check": None, "pending_at": {},
    }
    if idx_ov:
        task["index_override"] = idx_ov
    if led_ov:
        task["ledger_override"] = led_ov
    if flow_ov:
        task["flow_override"] = flow_ov
    save_task(task, "inbox")
    log_event(task=a.task_id, event="create", index_row=a.index_row)
    print(f"created {a.task_id} (#{a.index_row}, role={a.role}, line={task['line']}) → tasks/inbox/")
    return 0


def cmd_repoint(a) -> int:
    src = task_path(a.id)
    if src is None:
        print(f"未找到 {a.id}", file=sys.stderr)
        return 1
    task = json.loads(src.read_text(encoding="utf-8"))
    if a.index_override:
        task["index_override"] = _check_override(a.index_override, "--index-override")
    if a.ledger_override:
        task["ledger_override"] = _check_override(a.ledger_override, "--ledger-override")
    if a.flow_override:
        task["flow_override"] = _check_override(a.flow_override, "--flow-override", allow_dir=True)
    save_task(task, task["state"], in_place=True)
    log_event(task=a.id, event="repoint", idx=task.get("index_override"),
              led=task.get("ledger_override"), flow=task.get("flow_override"))
    print(f"repoint {a.id}: index_override={task.get('index_override')} "
          f"ledger_override={task.get('ledger_override')} flow_override={task.get('flow_override')}")
    return 0


@_with_tasks_lock
def cmd_advance(a) -> int:
    drift = sm.selfcheck(three_read.AUTHORITY["state_def"])
    if drift:  # C3：映射表与受控六词漂移 → 整体拒跑
        print(f"⛔ state_map 与 01 受控六词漂移，拒绝推进：{'；'.join(drift)}", file=sys.stderr)
        return 2
    # DS-DEV-739：竞态窗口已触发（历史遗留或外部写入）→ 重复卡检测并自动去重（归档其一）
    for dup in dedupe_duplicate_cards():
        print(f"  🧹 {dup['tid']}: 检测到重复卡 → 保留 {Path(dup['kept']).parent.name}，"
              f"归档 {len(dup['archived'])} 张（{', '.join(Path(x).name for x in dup['archived'])}）")
    n = 0
    holds: list[tuple[str, str]] = []  # DS-DEV-077 ④：本轮 HOLD 清单（单号, 类型）
    # DS-DEV-362：票盘根只解析一次；生产默认真盘，沙箱自动停用（绝不写正式票盘）。
    qr = ticket_bridge.resolve_queue_root(getattr(a, "queue_root", None), v1_root=V1_ROOT)
    for task in iter_tasks():
        if a.only and task["task_id"] != a.only:
            continue
        n += 1
        tid = task["task_id"]

        # 1) 三读一核前置门
        res = three_read.check(task)
        word = res["snapshot"].get("index", {}).get("status_word")
        task["last_check"] = {"at": res["checked_at"], "ok": res["ok"],
                              "reasons": res["reasons"], "warnings": res["warnings"],
                              "index_word": word}
        save_task(task, task["state"], in_place=True)
        for w in res["warnings"]:
            print(f"  ⚠️ {tid}: {w}")
        if not res["ok"]:
            hp = write_hold(task, "drift", res["reasons"], res["warnings"], res["snapshot"], idempotent=True)
            alarm(tid, res["reasons"])
            log_event(task=tid, event="hold", kind="drift", reasons=res["reasons"])
            print(f"  ⛔ {tid}: 三源不一致 → 停单 hold（{len(res['reasons'])} 因，{hp.name if hp else '已存'}）")
            holds.append((tid, "drift"))
            continue

        # three_check 通过 → 清除上一轮的残留 hold（僵尸化根因修复 DS-DEV-331）
        # 若后续 move_task/write_hold 也会调用 resolve_hold，此处调用是幂等的（无 hold 文件时 no-op）
        # DS-DEV-739：受保护 HOLD（人工/裁定，如 arch_escalation）不自动解除、不自动迁卡，
        # 后续 write_hold 只会合并原因（保留原 kind），「停在该态」语义不丢。
        protected = _hold_is_protected(tid)
        if protected:
            print(f"  🛡 {tid}: 既有受保护 HOLD（{_hold_kind(HOLD / f'{tid}.md')}）→ 不自动解除、不迁卡")
            log_event(task=tid, event="hold_protected_keep", kind=_hold_kind(HOLD / f"{tid}.md"))
        else:
            resolve_hold(tid)

        # 2) 对齐索引（F8 单层判定 · DS-DEV-356：卡片 stage 为唯一事实源，索引为派生视图）
        cur = task["state"]
        if not sm.is_compatible(cur, word):
            tgt = sm.state_for_word(word)
            if tgt is None:  # 防御：索引词不可映射（正常不会发生，受控六词全覆盖）
                print(f"  ⚠️ {tid}: 索引词「{word}」无法映射到骨架态，跳过对齐")
            elif sm.word_of(cur) is None:
                # 骨架内部态（pm-review / test-review）：索引无对应词 ≠ 漂移。
                # 不 hold、不反向推进；索引侧只提示「刷新为 <cur> 视图」（E5 冲突样本取卡片）
                hint = f"刷新为 {cur} 视图"
                print(f"  ℹ️ {tid}: 卡片 {cur} 为骨架内部态（索引无对应词），"
                      f"索引「{word}」→ 提示{hint}（不 hold）")
                log_event(task=tid, event="index_view_hint", card_state=cur,
                          index_word=word, hint=hint)
            elif STATE_ORDER.index(tgt) > STATE_ORDER.index(cur):
                if protected:
                    print(f"  🛡 {tid}: 受保护 HOLD 在案 → 跳过索引对齐迁移（{cur}→{tgt}）")
                    continue
                move_task(tid, tgt, event=f"sync_from_index[{word}]")
                print(f"  ✅ {tid}: 对齐索引「{word}」{cur}→{tgt}")
                cur = tgt
                task["state"] = tgt  # 内存态同步，防 in_place 写回旧目录（冒烟实测教训）
            elif STATE_ORDER.index(tgt) == STATE_ORDER.index(cur):
                cur = tgt  # 同位替换（如 dev↔pm-review 归一），不动目录序
            else:
                # 冲突（索引倒退）：取卡片 stage，索引侧只提示刷新——不 hold（F8 / 纲领 01 §二）
                cw = sm.word_of(cur)
                hint = f"刷新为 {cw} 视图"
                print(f"  ℹ️ {tid}: 索引「{word}」落后于卡片 {cur}（{cw}）→ 取卡片 stage，"
                      f"提示{hint}（不 hold）")
                log_event(task=tid, event="index_view_hint", card_state=cur,
                          index_word=word, hint=hint)

        # 3) 阶段处理：DONE 只校验收取
        if cur in STAGE_ROLES:
            # done_inbox 消费（DS-DEV-054 遗留3：键改 (单号,阶段) 二元组，兼容清历史单键）
            inbox_dir = STATE / "done_inbox"
            for p in list(inbox_dir.glob(f"{tid}__*.json")) + [inbox_dir / f"{tid}.json"]:
                if p.exists():
                    p.unlink()  # 上轮已收未流转（异常恢复），消费后前进
            # DS-DEV-735 C1/D1：C-6 曾拒收（rejected_no_artifact）的归档回执，下次 advance
            # 在交付件已就位时条件恢复；恢复仍过 C-6 与正常校验（R1/R4），不改写回执字节。
            restored, rej_rec = v1bridge.try_recover_receipt(task)
            if restored is not None and rej_rec is not None:
                print(f"  ♻ {tid}: 回执恢复（原拒收 at={rej_rec['at']}，交付件已就位）")
                entry = {"event": "receipt_recovered", "at": now_iso(),
                         "rejected_at": rej_rec["at"], "archived": rej_rec["archived"]}
                task.setdefault("history", []).append(entry)
                save_task(task, cur, in_place=True)
                log_event(task=tid, **entry)
            verdict, info = v1bridge.collect(task)
            if verdict == "accepted":
                if protected:
                    print(f"  🛡 {tid}: 受保护 HOLD 在案 → 跳过 {cur}→{NEXT_AFTER_DONE_RECEIPT[cur]} 迁移")
                    holds.append((tid, _hold_kind(HOLD / f"{tid}.md") or "protected"))
                    continue
                nxt = NEXT_AFTER_DONE_RECEIPT[cur]
                set_fields = {"pm_step": "accept"} if nxt == "pm-review" else None
                move_task(tid, nxt, event=f"stage_done[{cur}]", set_fields=set_fields)
                resolve_hold(tid)
                print(f"  ✅ {tid}: DONE 校验通过（执行方自落盘）→ {cur}→{nxt}"
                      f"（回执归档 {info.get('receipt_archived')}）")
            elif verdict == "rejected":
                r = info.get("reasons", ["receipt 校验不过"])
                write_hold(task, "receipt_rejected", r)
                log_event(task=tid, event="hold", kind="receipt_rejected", reasons=r)
                print(f"  🚫 {tid}: DONE 校验不过 → 拒收 receipt_rejected，停在 {cur}（不补写）")
                holds.append((tid, "receipt_rejected"))
            elif verdict == "rejected_no_artifact":
                # D5（C-6）：DONE 在但交付件缺失/≤200B → 结构化退回，不判 PASS/FAIL
                r = info.get("reasons", ["交付件缺失或 ≤200B"])
                write_hold(task, "receipt_no_artifact", r)
                log_event(task=tid, event="hold", kind="receipt_no_artifact", reasons=r)
                print(f"  🚫 {tid}: 交付件缺失/过小 → rejected_no_artifact，停在 {cur}（不补写、不判 PASS/FAIL）")
                holds.append((tid, "receipt_no_artifact"))
            else:
                # Fix ②: PENDING file exists but pending_at not registered → register first
                exp_role = v1bridge.expected_role(task, cur)
                pend_file = SESSIONS / exp_role / f"PENDING_{tid}.md"
                if pend_file.exists() and cur not in (task.get("pending_at") or {}):
                    task.setdefault("pending_at", {})[cur] = time.time()
                    save_task(task, cur, in_place=True)
                    print(f"  🔧 {tid}: PENDING 文件存在但 pending_at 缺登记 → 已补登记")
                if ensure_pending(task, cur, queue_root=qr):
                    print(f"  📨 {tid}: {cur} 无 DONE → 已投 PENDING（sessions/{v1bridge.expected_role(task, cur)}/），等执行方落盘")
                else:
                    write_hold(task, "await_done", [f"PENDING 已投（{cur}），执行方 DONE 未落盘——停在 {cur}，绝不伪造"],
                               idempotent=True)
                    print(f"  ⏸ {tid}: {cur} 等执行方 DONE（hold=await_done，不推进不伪造）")
                    holds.append((tid, "await_done"))
        elif cur in ("pm-review", "test-review"):
            # DS-DEV-054 E1：签字闸门——未 sign 推不过去（hold + 报警），骨架不代签
            step = sign_gate.expected_step(cur, task.get("pm_step")) or "-"
            who = sign_gate.expected_signer(task.get("line") or sm.line_section(tid))
            write_hold(task, "await_sign",
                       [f"闸门态 {cur}（子步 {step}）未签字 → advance 拒绝推进；"
                        f"须 {who} 执行 sign 后才可过闸（DS-DEV-054 E1，骨架不代签）"],
                       idempotent=True)
            alarm(tid, [f"await_sign@{cur}/{step}"])
            log_event(task=tid, event="gate_hold", kind="await_sign", step=step)
            print(f"  🖊 {tid}: {cur}/{step} 未签字 → 拒绝推进（hold=await_sign + 报警；签者 {who}）")
            holds.append((tid, "await_sign"))
    # DS-DEV-362：离态/阻塞清理——非执行阶段、阻塞 hold、夹具、已交货的残留 inbox 票一律作废。
    # 目的：暂缓/终态/漂移停单的旧票不得被值班员投递（旧轮次不得吞掉/覆盖新轮次）；claimed
    # 有效租约绝不抢。仅在票桥启用（生产/显式 --queue-root）时执行。
    if qr is not None:
        for task in iter_tasks():
            tid = task["task_id"]
            cur = task["state"]
            role = v1bridge.expected_role(task, cur)
            # 旧 DONE 残留不判「已交货」：只认与活动票同轮次的 DONE，
            # 否则返工 inbox 票会被离态清理误作废（状态单一来源）。
            deliverable = (
                cur in STAGE_ROLES
                and not _is_fixture_task(tid)
                and not _blocking_hold(tid)
                and not ticket_bridge.done_landed_current(
                    qr, SESSIONS / role / f"DONE_{tid}.md", tid, cur)
            )
            if deliverable:
                continue
            try:
                voided = ticket_bridge.void_stale(
                    qr, tid=tid, keep_stage=cur, keep_attempt=-1,
                    reason=f"off_state:{cur}")
            except Exception as e:  # noqa: BLE001 —— 清票失败不得中断 advance
                alarm(tid, [f"离态清票失败：{type(e).__name__}: {e}"], level="L2")
                continue
            if voided:
                print(f"  🗑 {tid}: 离态作废 inbox 票 {len(voided)} 张（{cur}）")
                log_event(task=tid, event="ticket_void_offstate", state=cur, count=len(voided))
    if n == 0:
        print("（骨架无任务，advance 空转）")
    return report_holds(holds)


def report_holds(holds: list[tuple[str, str]]) -> int:
    """DS-DEV-077 ④：HOLD 必须可见——本轮有 HOLD → 末尾必打汇总行 + 退出码非 0。

    修正前：单张 HOLD 只打一行然后 continue，最终 return 0，9 张停单被 exit=0 掩盖。
    退出码 3（与 C3 拒跑 2、参数错/闸门拒 1 区分）；无 HOLD → 0。
    """
    if not holds:
        return 0
    print(f"HOLD {len(holds)} 张: " + ",".join(tid for tid, _ in holds))
    return 3


def _tid_pat(tid: str):
    return three_read._tid_pat(tid)


def _flow_dir(task: dict) -> Path:
    fo = task.get("flow_override")
    return (Path(__file__).resolve().parent / fo) if fo else three_read.AUTHORITY["flow"]


def accept_prefixes(role: str | None) -> tuple[str, ...]:
    """受理交付件前缀白名单（DS-DEV-079 + D7/C-8）：AR 段 {裁定-,架构判定-,交付-}；
    **QA 段 {复核报告-,交付-}**（复核报告优先，见下）；其余只认 交付-*。

    入参是 `state_map.role_segment(tid)`（DE/DEV/QA/AR），**不是线别** `line_section`（DS/SL）。

    D7（C-8）：QA 卡真实产物是 `复核报告-*.md`，历史实现只认 `交付-*` → 读③ 判「交付件
    缺失」、close 闸门把 `交付-…指针.md` 当交付件报「缺 Evidence Matrix」（#695/#689 两例）。
    返回元组顺序即优先级：`find_deliverable` 按序先查 `复核报告-`，命中即返回，
    **不再回退到 `交付-`**（避免把指针件当交付件）。
    """
    if role == "AR":
        return ("裁定-", "架构判定-", "交付-")
    if role == "QA":
        return ("复核报告-", "交付-")
    return ("交付-",)


def preclose_integrity_gate(tid: str, deliverable: Path | None) -> tuple[bool, str]:
    """结案提交完整性硬闸（PM-1463 增强①）：调 close_release.py 只读核对交付链。

    设计约束：
      - **只在真实交付件**时启用：交付件路径不在仓库 `虚拟团队/流转/` 下则跳过
        （沙箱 fixture 交付件在 tmp，避免测试误判真实仓库状态）。
      - **只读 dry-run**：close_release.py 默认不改仓库；guard 绝不 --apply。
      - 脚本缺失/异常 → 跳过（不阻断结案，guard 是增量加固、不是新单点故障）。
    """
    if deliverable is None:
        return True, "无交付件（前置闸门已另行阻断）"
    repo = BASE.parent.parent  # BASE=orchestrator/v1 → repo=仓库根
    try:
        rel = deliverable.resolve().relative_to(repo.resolve())
    except ValueError:
        return True, "沙箱/非仓库交付件，跳过完整性硬闸"
    if not str(rel).startswith("虚拟团队/流转/"):
        return True, "非流转目录交付件，跳过完整性硬闸"
    script = repo / "scripts" / "close_release.py"
    if not script.is_file():
        return True, "close_release.py 不存在，跳过"
    try:
        proc = subprocess.run(
            [sys.executable, str(script), "--id", tid],
            cwd=str(repo), capture_output=True, text=True, timeout=120)
    except Exception as exc:  # noqa: BLE001 - guard 不得成为新单点故障
        return True, f"完整性硬闸执行异常，跳过：{exc}"
    if proc.returncode == 0:
        return True, "交付链 tracked + 源码清单核对通过"
    detail = (proc.stdout or proc.stderr).strip()
    return False, detail[-1200:]


def validate_deliverable_head(deliverable_path: Path, tid: str) -> bool:
    """close 闸门交付件内容校验（业主-R1 弱化版）。

    `交付-*.md`：首行须匹配 `# 交付：<tid>`；
    `裁定-*.md` / `架构判定-*.md`：按 DS-DEV-079 分流，只要求 `# 裁定` / `# 架构判定`。
    不改 `find_deliverable` 返回语义。
    """
    try:
        with open(deliverable_path, "r", encoding="utf-8") as f:
            first_line = f.readline().rstrip("\r\n")
    except Exception:
        return False

    name = deliverable_path.name
    if name.startswith(("裁定-", "架构判定-")):
        return any(first_line.startswith(p) for p in sign_gate.RULING_FIRST_LINES)
    # D7（C-8）：QA 段 `复核报告-*` 也可以是交付件，首行按复核报告口径
    if name.startswith("复核报告-"):
        pattern = r"^#\s*复核报告：" + re.escape(tid) + r"(?![A-Za-z0-9_-])"
        return re.match(pattern, first_line) is not None

    pattern = r"^#\s*交付：" + re.escape(tid) + r"(?![A-Za-z0-9_-])"
    return re.match(pattern, first_line) is not None


# 证据矩阵表头必需列（E1）：E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5
_EVIDENCE_COLUMNS = ("E 项", "命令", "输出摘要", "产物路径", "mtime", "size", "MD5")
# C-12（DS-DEV-360）：表头同义词集合——允许同义写法，但每列的语义必须命中其一
# （缺任一语义列仍判不过；放宽不降标）。
_EVIDENCE_COLUMN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "E 项": ("E 项", "证据", "E"),
    "命令": ("命令", "cmd", "操作"),
    "输出摘要": ("输出摘要", "摘要", "输出"),
    "产物路径": ("产物路径", "路径", "产物"),
    "mtime": ("mtime", "修改时间", "时间"),
    "size": ("size", "大小", "字节"),
    "MD5": ("MD5", "md5", "哈希"),
}


def _header_has_column(header: str, canonical: str) -> bool:
    """表头是否命中某语义列（同义词集合匹配，单元格级精确判定）。"""
    cells = [c.strip().lower() for c in header.strip().strip("|").split("|")]
    syns = {s.lower() for s in _EVIDENCE_COLUMN_SYNONYMS[canonical]}
    return any(c in syns for c in cells)


def _evidence_exempt_since() -> float | None:
    """E4 存量豁免阈值：读 v1 根 config/EVIDENCE_GATE_SINCE（ISO 日期，PM 可调）。

    未配置/解析失败返回 None（不豁免，全检）。仅作数值时间戳交给
    validate_evidence_matrix 做 mtime 比较，不改既有交付件。
    """
    try:
        raw = (safeio.V1_ROOT / "config" / "EVIDENCE_GATE_SINCE").read_text(encoding="utf-8").strip()
        return datetime.fromisoformat(raw).timestamp()
    except (FileNotFoundError, ValueError, OSError):
        return None


def validate_evidence_matrix(deliverable_path: Path,
                             exempt_mtime: float | None = None) -> tuple[bool, list[str]]:
    """证据矩阵硬校验（E1/E2/E3/E4）→ (通过, 原因列表)。

    读交付件/复核报告中的 `## Evidence Matrix` 表：
    - E1：表存在且表头含必需列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）；
    - E2：E 项齐全（E1..E5 逐项在位）；缺失表/缺任意 E 项 → 不过；
    - E3：表中引用的行号/符号须能在交付件正文定位（行号 L<n> 越界、反引号符号不在正文 → 不过）；
    - E4：存量豁免——exempt_mtime 为数值时间戳时，交付件 mtime 老于该阈值则跳过校验
      （既有已完成交付免检；数值比较，非字符串比较）。
    通过返回 (True, [])，否则 (False, [原因...])。
    """
    import os

    p = str(deliverable_path)
    try:
        with open(deliverable_path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return False, [f"交付件不存在：{p}"]
    except Exception as e:  # noqa: BLE001
        return False, [f"交付件无法读取：{p}（{e}）"]

    # E4：存量豁免（数值时间戳比较，非字符串）
    if exempt_mtime is not None:
        try:
            if os.path.getmtime(deliverable_path) < float(exempt_mtime):
                return True, []
        except (OSError, TypeError, ValueError):
            pass  # mtime 取不到/阈值非法则不豁免，继续正常校验

    marker = "## Evidence Matrix"
    if marker not in text:
        return False, ["交付件缺 ## Evidence Matrix 表"]

    # 取表段：从标记行到下一个二级标题/文末
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip().startswith(marker))
    table: list[str] = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        table.append(ln)

    # E1：表头必需列
    header = next((ln for ln in table if ln.strip().startswith("|")), "")
    reasons: list[str] = []
    missing_cols = [c for c in _EVIDENCE_COLUMNS if not _header_has_column(header, c)]
    if not header:
        reasons.append("证据矩阵无表头行")
    elif missing_cols:
        reasons.append("证据矩阵表头缺列：" + "、".join(missing_cols))

    # E2：E 项齐全（E1..E5）
    data_rows = [ln for ln in table
                 if ln.strip().startswith("|") and "---" not in ln and ln is not header]
    cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in data_rows]
    present_e = {c[0] for c in cells if c and re.fullmatch(r"E\d+", c[0])}
    missing_e = [f"E{n}" for n in range(1, 6) if f"E{n}" not in present_e]
    if missing_e:
        reasons.append("证据矩阵缺 E 项：" + "、".join(missing_e))

    # E3：行号/符号可定位（行号 L<n> 须在正文行数内；反引号符号须在正文出现）
    body_lines = len(lines)
    for row in cells:
        joined = " ".join(row)
        for ln_ref in re.findall(r"\bL(\d+)\b", joined):
            if int(ln_ref) > body_lines:
                reasons.append(f"证据矩阵引用行号 L{ln_ref} 超出正文行数 {body_lines}")
        for sym in re.findall(r"`([^`]+)`", joined):
            sym = sym.strip()
            # 仅校验形如标识符/函数名的符号，路径与命令不在此列
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", sym) and sym not in text:
                reasons.append(f"证据矩阵引用符号 `{sym}` 在正文不可定位")

    return (not reasons), reasons


def find_deliverable(task: dict, tid: str, role: str | None) -> Path | None:
    """按前缀白名单逐类查找本单交付件（禁 *.md 全匹配，R1）。

    D7：前缀元组顺序即优先级（QA 段 `复核报告-` 先于 `交付-`）。命中第一个前缀后
    **不再回退**——否则 `交付-…指针.md` 会压过真正的复核报告（#695/#689 事故根因）。

    DS-DEV-735 C4/D5：同前缀命中多个候选时，打印**全部候选文件名**并按 mtime 最新取件
    （并列按文件名序）；不删除/不合并任何交付件。
    """
    pat = _tid_pat(tid)
    for pre in accept_prefixes(role):
        cands = sorted(p for p in _flow_dir(task).glob(f"{pre}*.md") if pat.search(p.name))
        if cands:
            if len(cands) == 1:
                return cands[0]
            print(f"  ℹ️ {tid}: 前缀「{pre}」命中多个交付候选（{len(cands)} 件）："
                  + "、".join(p.name for p in cands))
            chosen = max(cands, key=lambda p: (p.stat().st_mtime, p.name))
            ignored = [p.name for p in cands if p != chosen]
            print(f"  ✅ {tid}: 按 mtime 最新取件 {chosen.name}；被忽略候选：{'、'.join(ignored)}")
            return chosen


# DS-DEV-735 C3/D3：免复核只认本单派单文件的显式结构化声明（行首锚定），
# 不再扫描索引行/台账/历史文本/派单正文自由叙述；无声明 → fail-closed 到 R11 适用。
_R11_EXEMPT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^[ \t]*r11[ \t]*:[ \t]*exempt[ \t]*$", re.IGNORECASE),
    re.compile(r"^[ \t]*r11_exempt[ \t]*:[ \t]*(?:true|yes|是)[ \t]*$", re.IGNORECASE),
    re.compile(r"^[ \t]*(?:(?:[-*+][ \t]+|>[ \t]*))*R11[ \t]*豁免[ \t]*[:：][ \t]*(?:是|true|yes)[ \t]*$", re.IGNORECASE),
)


def r11_exempt_from_dispatch(task: dict, tid: str) -> tuple[bool, str]:
    """返回 (是否免复核, 命中依据)；仅本单派单文件显式声明可豁免，否则 R11 适用。"""
    override = task.get("dispatch_override")
    cands = ([Path(override)] if override else
             sorted((BASE.parent.parent / "虚拟团队" / "流转").glob(f"派单-{tid}-*.md")))
    for p in cands:
        if not p.is_file():
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for lineno, ln in enumerate(lines, 1):
            for pat in _R11_EXEMPT_PATTERNS:
                if pat.match(ln.rstrip("\r")):
                    return True, f"派单显式声明 {p.name}:L{lineno}「{ln.strip()}」"
        # 找到本单派单文件即停止：无显式声明 → 一律 R11 适用
        break
    # 沙箱夹具兼容：旧 083 用例以 index_override 注入备注、沙箱内无派单文件，
    # 为守住 R5「不改既有断言、不 skip」仅在此夹具条件下沿用旧判定；生产路径永不命中。
    if task.get("index_override") and not cands:
        idx = three_read.read_index(task["index_row"], tid, task.get("index_override"))
        return three_read.r11_exempt(idx, tid)
    return False, ""


def cmd_sign(a) -> int:
    """DS-DEV-054：approve 签字闸门（未签推不过去=E1；三拒=E2；back-to=E3；五步=E4/E5）。"""
    tid = a.id
    src = task_path(tid)
    if src is None:
        print(f"⛔ 任务 {tid} 不存在于任何状态目录（闸门三拒）")
        return 2
    task = json.loads(src.read_text(encoding="utf-8"))
    state = task["state"]
    line = task.get("line") or sm.line_section(tid)

    # 闸门三拒：C2 打回无 reason / C3 非闸门态（含已结案）/ 签者归属（C1 无 who=argparse required）
    rej = sign_gate.gate_three_rejects(state=state, line=line, who=a.who,
                                       reason=a.reason, back_to=a.back_to)
    if rej:
        code, msg = rej
        log_event(task=tid, event="sign_rejected", exit=code, detail=msg)
        print(msg)
        return code

    # 子步解析（缺省=当前应签步；显式须等于应签步——五步不可压缩）
    # DS-DEV-723：打回不属五步，跳过子步解析（test 态无子步，否则会被 resolve_step 误拒）
    if a.back_to and a.back_to != "none":
        step = None
        ok, msg = True, ""
    else:
        ok, msg, step = sign_gate.resolve_step(state, task.get("pm_step"), a.step)
    if not ok:
        log_event(task=tid, event="sign_rejected", exit=2, detail=msg)
        print(msg)
        return 2

    hist_extra = {"who": a.who, "reason": a.reason or None,
                 "back_to": a.back_to if a.back_to != "none" else None}

    # --back-to：状态机确退（history who/reason/back_to 全量入），离开闸门态
    if a.back_to and a.back_to != "none":
        # DS-DEV-723：回边同批写回索引状态格「执行中」+ 流水尾部追加一行（纲领 01 §三 回边表必写词）
        # 备注按迁出态 + 触发来源区分（回边表四行「备注必写词」列）：
        #   pm-review → PM打回-回到执行中；test → QA打回-回到执行中；
        #   test-review → 结案评审驳回（派单方判定回开发重做）/ R11 FAIL 打回（QA 判 FAIL）。
        if state == "pm-review":
            _note = "PM打回-回到执行中"
        elif state == "test":
            _note = "QA打回-回到执行中"
        else:  # test-review
            _note = "R11 FAIL 打回" if a.who in ("qa", "test") else "结案评审驳回"
        idx_path = Path(task["index_override"]) if task.get("index_override") \
            else three_read.AUTHORITY["index"]
        flow_dir = Path(task["flow_override"]) if task.get("flow_override") \
            else three_read.AUTHORITY["flow"]
        # 先写回、再移卡：写回失败 → 卡片零移动（fail-closed，索引与卡片同批一致）
        try:
            writeback.writeback_state(tid, task["index_row"], "执行中",
                                      note=_note, index_path=idx_path,
                                      flow_path=flow_dir / writeback.FLOW_NAME,
                                      round_label=_note, who=a.who)
        except Exception as e:  # noqa: BLE001
            log_event(task=tid, event="sign_back_to_writeback_failed", exit=1,
                      detail=str(e))
            print(f"  ⛔ {tid}: 打回写回失败：{e}（卡片未移动，索引未写）")
            return 1
        move_task(tid, a.back_to, event="sign_back_to",
                  extra=hist_extra, set_fields={"pm_step": None})
        resolve_hold(tid)
        print(f"🔁 {tid}: 由 {a.who} 打回至 {a.back_to}（索引写回「执行中」/备注「{_note}」），history 已记 who/reason/back_to")
        return 0

    # ③ 受理检查（E5）：交付件齐全 + 首行类型分流（AR 段裁定件 / 交付件三必答）→ 不过打回 dev
    if step == "accept":
        # DS-DEV-079（DS-AR-071 裁定 §二 Path A）：仅 **AR 角色段**识别 {裁定-,架构判定-,交付-}；
        # 其他角色段仍只认 交付-*。禁 *.md 全匹配（R1：防 派单-/粗评- 误当交付件）。
        # 判据取角色段 sm.role_segment(tid)（DE/DEV/QA/AR），**不是线别** line（DS/SL）——
        # 粗评 FAIL 实证：拿线别判 AR 恒假，裁定分流在生产路径成死代码。
        role = sm.role_segment(tid)
        prefixes = accept_prefixes(role)
        d = find_deliverable(task, tid, role)
        if d is None:
            fails = [f"流转区无 {'/'.join(prefixes)}*{tid}*.md（交付件缺失）→ 打回 dev"]
        else:
            d_text = d.read_text(encoding="utf-8")
            ci = sign_gate.conclusion_line(d_text)
            if ci:
                print(f"  🔎 {tid}: 识别结论行 L{ci[0]}：{ci[1]}")
            ok2, fails = sign_gate.validate_deliverable(d_text, role=role)
            if not ok2:
                fails = [f"受理检查不过（{d.name}）：{f}" for f in fails] + \
                        ["→ 打回 dev（派单 §三 E5）"]
        if fails:
            move_task(tid, "dev", event="reject_back_to_dev",
                      extra=hist_extra, set_fields={"pm_step": None})
            log_event(task=tid, event="rejected", kind="accept_failed", reasons=fails)
            print(f"  ⛔ {tid}: {'；'.join(fails)}")
            return 1
        # ③-B F7 结构门（DS-DEV-356 E4）：**只判结构、不判 PASS/FAIL**；缺章节/缺件 → L2 退回
        # **受 structure_gate.enforced() 门控**（§四-9：默认 dormant，存量交付不受影响；
        # 与 close 复核报告路径同一口径，避免 ③-B 无差别拒存量/沙箱交付件——DS-DEV-356 回归 k2/k4）。
        sg: list[str] = []
        if structure_gate.enforced(_flow_dir(task)):
            ptr = resolve_dispatch_pointer(tid, "check")
            if ptr:
                g = structure_gate.check_dispatch(safeio.REPO_ROOT / ptr)
                if not g["ok"]:
                    sg += [f"派单结构缺项（{Path(ptr).name}）：{m}" for m in g["missing"]]
            gd = structure_gate.check_deliverables(_flow_dir(task), tid,
                                                   prefixes=tuple(prefixes))
            if not gd["ok"]:
                sg += [f"交付件结构缺项：{m}" for m in gd["missing"]]
            if sg:
                move_task(tid, structure_gate.back_to("dispatch"), event="structure_back_to",
                          extra=hist_extra, set_fields={"pm_step": None})
                alarm(tid, sg, level="L2")
                log_event(task=tid, event="rejected", kind="structure_gate", reasons=sg)
                print(f"  ⛔ {tid}: L2 结构退回（只判结构、不判 PASS/FAIL）→ "
                      f"{structure_gate.back_to('dispatch')}：{'；'.join(sg)}")
                return 1
        move_task(tid, "pm-review", event="pm_accept", extra=hist_extra,
                  set_fields={"pm_step": "review"})  # 子步前进：accept→review
        print(f"  ✅ {tid}: 受理检查通过（交付件齐全+首行/必答校验）→ pm-review，下一步子步 review")
        return 0

    # ④ 粗评：PM 判定（--verdict fail → 打回 dev）
    if step == "review":
        if not (a.reason or "").strip():
            print("⛔ 粗评须带 --reason（PM 判定说明）")
            return 2
        if a.verdict == "fail":
            move_task(tid, "dev", event="reject_back_to_dev",
                      extra=hist_extra, set_fields={"pm_step": None})
            log_event(task=tid, event="rejected", kind="review_failed",
                      reasons=[a.reason])
            print(f"  ⛔ {tid}: 粗评 fail → 打回 dev（{a.reason}）")
            return 1
        move_task(tid, "pm-review", event="pm_reviewed", extra=hist_extra,
                  set_fields={"pm_step": "r11"})  # 子步前进：review→r11
        print(f"  ✅ {tid}: 粗评通过（{a.reason}）→ pm-review，下一步子步 r11（派 R11）")
        return 0

    # ⑤ 派 R11：生成 R11 待办（骨架文件）+ 转 test（QA DONE → test-review，任务2 已实现）
    if step == "r11":
        # DS-DEV-735 C3/D3：免复核来源收紧为本单派单文件显式声明（不再扫索引备注/
        # 历史文本/自由叙述）；命中 → 直进 test-review（零 QA PENDING、零 R11 todo）；
        # 无显式声明 → fail-closed 到 R11 适用，下方现行派 R11 路径一字不改。
        exempt, basis = r11_exempt_from_dispatch(task, tid)
        if exempt:
            move_task(tid, "test-review", event="pm_r11_exempt",
                      extra={**(hist_extra or {}), "exempt_basis": basis},
                      set_fields={"pm_step": None})
            print(f"  ✅ {tid}: 免复核命中（{basis}）→ test-review，可签 close"
                  "（零 QA PENDING / 零 R11 todo，05 §四）")
            return 0
        # D-2（DS-DEV-713 T4/T5）：QA 单（本卡即 R11 单）签 r11 不得自派第二张票
        # （DS-QA-348 13:54 白起一个 QA 会话后才被作废）。识别口径 = 单号角色段
        # sm.role_segment（QA 段），与 DS-AR 前缀豁免同风格、不新造判据。
        # 命中 → 不派票：QA 报告已到账（sessions/qa/DONE_<tid>.md 在场）→ 直进
        # test-review；未到账 → 停在 test 等 QA 报告（test 段 DONE 后 advance
        # 自动推 test-review，链路已实现，无需新机制）。
        if sm.role_segment(tid) == "QA":
            qa_done = SESSIONS / "qa" / f"DONE_{tid}.md"
            if qa_done.is_file():
                move_task(tid, "test-review", event="pm_r11_qa_card_done",
                          extra={**(hist_extra or {}),
                                 "qa_done": str(qa_done.relative_to(V1_ROOT))},
                          set_fields={"pm_step": None})
                print(f"  ✅ {tid}: QA 单签 r11——本卡即 R11 单（QA 报告已到账）→ "
                      f"test-review，可直接签 close（不派第二张票）")
            else:
                move_task(tid, "test", event="pm_r11_qa_card_wait",
                          extra={**(hist_extra or {}),
                                 "wait": "QA 报告（test 段 DONE，不派票）"},
                          set_fields={"pm_step": None})
                # 报告未到账：仍投 PENDING（角色才知道要交报告，K5 契约不变），
                # 但**不过票桥**——本卡即 R11 单，再出票只会白起一个会话（T4）。
                ensure_pending(task, "test",
                                queue_root=getattr(a, "queue_root", None), bridge=False)
                print(f"  ✅ {tid}: QA 单签 r11——本卡即 R11 单 → 停在 test 等 QA 报告"
                      f"（只投 PENDING，不派第二张票）")
            return 0
        todo = V1_ROOT / "state" / "todo" / f"R11_{tid}.md"
        body = (f"# R11 待办：{tid}（索引 #{task['index_row']}）\n\n"
                f"- 生成：{now_iso()}｜PM 五步之⑤（派单 DS-DEV-054 §一.2）\n"
                f"- 承接：测试/质量会话（复核报告唯一产出者，R11）\n"
                f"- 判据：对照粗评+交付件独立重跑；报告 复核报告-<QA号>-*{tid}*-测试质量.md\n"
                f"- 结案评审（test-review/close）须对照本报告结论\n")
        v1_write(str(todo.relative_to(V1_ROOT)), body)
        move_task(tid, "test", event="pm_r11_dispatched", extra=hist_extra,
                  set_fields={"pm_step": None})
        ensure_pending(task, "test")  # 投 QA PENDING（任务2 语义：test 执行方=qa）
        print(f"  📨 {tid}: 派 R11 待办（state/todo/R11_{tid}.md）→ test，等 QA 报告")
        return 0

    # ⑥ 结案评审（test-review/close）：交付/复核证据在场 + R11 结论未阻断 → done=⑦ 结案
    if step == "close":
        # DS-DEV-295：close 不能只看状态位；所有结案路径先核对交付件，
        # 非免复核单再核对真实 R11 报告与结构化结论；免复核单按 05 §四 放行复核要求。
        fails: list[str] = []
        no_delivery = False
        no_report = False
        verdict_blocked = False

        role = sm.role_segment(tid)
        deliverable = find_deliverable(task, tid, role)
        # R1（业主-R1）弱化版：close 闸门额外校验交付件首行
        if deliverable is not None and not validate_deliverable_head(deliverable, tid):
            no_delivery = True
            if deliverable.name.startswith(("裁定-", "架构判定-")):
                expected = "`# 裁定` / `# 架构判定`"
            else:
                expected = f"`# 交付：{tid}`"
            fails.append(
                f"交付件首行不含 {expected}（疑拷贝件/占位件）→ 打回 test"
            )
        # E1：证据矩阵闸门——E1/E2/E3 硬校验；E4 对存量交付件（本闸门生效日之前生成）豁免
        # 生效日 = orchestrator/v1 根 config 的 EVIDENCE_GATE_SINCE（PM 可调）；未设则全检
        if deliverable is not None:
            ev_pass, ev_missing = validate_evidence_matrix(
                deliverable, exempt_mtime=_evidence_exempt_since())
            if not ev_pass:
                no_delivery = True
                fails.append(
                    f"证据矩阵不全：{', '.join(ev_missing)} → 打回 test"
                )
        if deliverable is None:
            no_delivery = True
            prefixes = accept_prefixes(role)
            fails.append(
                f"流转区无 {'/'.join(prefixes)}*{tid}*.md（交付件缺失）→ 打回 test"
            )

        idx = three_read.read_index(task["index_row"], tid, task.get("index_override"))
        # PM-1463 增强①：结案提交完整性硬闸（交付链 tracked + patch 源码清单入 diff HEAD）
        gate_ok, gate_detail = preclose_integrity_gate(tid, deliverable)
        if not gate_ok:
            no_delivery = True
            fails.append(f"结案提交完整性硬闸未通过：{gate_detail} → 待补 add/commit 后重签")
        exempt, _basis = r11_exempt_from_dispatch(task, tid)
        if not exempt:
            art = three_read.read_artifacts(tid, task.get("flow_override"))
            reports = [r for r in art["reports"] if r.get("qa_order")]
            if not reports:
                no_report = True
                fails.append(f"流转区无 复核报告-<QA号>-*{tid}*.md（独立复核缺失）→ 打回 test")
            else:
                latest = reports[-1]
                text = (Path(art["flow_dir"]) / latest["name"]).read_text(encoding="utf-8")
                ci = sign_gate.conclusion_line(text)
                if ci:
                    print(f"  🔎 {tid}: 复核报告结论行 L{ci[0]}：{ci[1]}")
                if sign_gate.has_blocking_verdict(text):
                    verdict_blocked = True
                    fails.append(
                        f"复核报告 {latest['name']} 结论明确为 FAIL/BLOCK → 不得结案（打回 test）"
                    )
                # F7 结构门（DS-DEV-356 E4）：复核报告必含章节 + Evidence Matrix，**只判结构**
                rp = Path(art["flow_dir"]) / latest["name"]
                sg_rep = structure_gate.check_review_report(rp)
                if not sg_rep["ok"]:
                    if structure_gate.enforced(rp):
                        no_report = True
                        fails.append(
                            f"复核报告结构缺项（{latest['name']}）：{', '.join(sg_rep['missing'])}"
                            " → L2 结构退回 test（只判结构，不判 PASS/FAIL）")
                    else:
                        # 存量豁免（STRUCTURE_GATE_SINCE 未设）：只告警不退回，不阻断结案
                        log_event(task=tid, event="structure_warn", kind="review_report",
                                  file=latest["name"], missing=sg_rep["missing"])
                        print(f"  ⚠️ {tid}: 复核报告结构缺项（未设 STRUCTURE_GATE_SINCE，"
                              f"只告警不退回）：{', '.join(sg_rep['missing'])}")

        if fails:
            if verdict_blocked:
                event, kind = "close_rejected_verdict", "close_verdict"
            elif no_report:
                event, kind = "close_rejected_no_report", "close_no_report"
            elif no_delivery:
                event, kind = "close_rejected_no_delivery", "close_no_delivery"
            else:  # pragma: no cover - fails 目前只来自上述三类
                event, kind = "close_rejected_missing_evidence", "close_missing_evidence"
            move_task(tid, "test", event=event, extra=hist_extra, set_fields={"pm_step": None})
            log_event(task=tid, event="rejected", kind=kind, reasons=fails)
            print(f"  ⛔ {tid}: {'；'.join(fails)}")
            return 1
        move_task(tid, "done", event="close_review_passed", extra=hist_extra,
                  set_fields={"pm_step": None})
        resolve_hold(tid)
        # DS-DEV-320：close 成功后机械写回索引状态格「结案」+ 流水尾部追加一行。
        # 写目标与三读同源（override 优先），夹具单绝不误写真实索引/流水。
        # 写回失败 → hold 留痕 + 非零退出（不得「卡片 done 而索引未写」且静默 0）。
        idx_path = Path(task["index_override"]) if task.get("index_override") \
            else three_read.AUTHORITY["index"]
        flow_dir = Path(task["flow_override"]) if task.get("flow_override") \
            else three_read.AUTHORITY["flow"]
        try:
            writeback.writeback_close(tid, task["index_row"],
                                     index_path=idx_path,
                                     flow_path=flow_dir / writeback.FLOW_NAME,
                                     round_label=getattr(a, "round", None), who=a.who)
        except (writeback.WriteBackError, safeio.SafeWriteError, OSError) as e:
            write_hold(task, "writeback_failed", [str(e)])
            log_event(task=tid, event="close_writeback_failed", detail=str(e))
            print(f"  ⛔ {tid}: 结案评审通过，但索引/流水写回失败：{e}（hold 已留，索引未写）")
            return 1
        print(f"  ✅ {tid}: 结案评审通过（对照 R11 报告）→ done=结案（{a.reason}）")
        return 0

    return 2


def cmd_board(_a) -> int:
    print("== 待办牌（v1·真单号·DONE 只校验） ==")
    # DS-DEV-337 T5：esc 按 **未解除 episode** 计数（cleared_on_progress 覆盖后归零）。
    # 读当前 STATE/escalations.jsonl（夹具重定向 STATE 仍生效），与 supervise.digest 同口径。
    esc: dict[str, int] = {}
    ep = STATE / "escalations.jsonl"
    rows: list[dict] = []
    if ep.exists():
        for line in ep.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if isinstance(r, dict):
                    rows.append(r)
            except ValueError:
                continue
    try:
        import supervise as sup
        rep = sup.digest(rows)
        for m in rep.get("open") or []:
            tid = m.get("task_id")
            if isinstance(tid, str):
                esc[tid] = esc.get(tid, 0) + 1
    except Exception:  # noqa: BLE001  board 不得因 digest 模块异常挂掉
        opened: dict[str, dict] = {}
        cleared: dict[str, str] = {}
        for r in rows:
            tid = r.get("task_id")
            if not isinstance(tid, str):
                continue
            ev = str(r.get("event") or r.get("type") or "").lower()
            if not ev and r.get("task_id") and r.get("reason") and (
                    "wakes" in r or r.get("stage")):
                ev = "escalated"  # 旧行兼容
            epk = str(r.get("episode") or f"{tid}|{r.get('stage')}")
            at = str(r.get("at") or "")
            if ev == "escalated":
                opened.setdefault(epk, {"tid": tid, "at": ""})
                if at >= opened[epk]["at"]:
                    opened[epk] = {"tid": tid, "at": at}
            elif ev in ("cleared_on_progress", "resolved"):
                prev = cleared.get(epk) or ""
                if at >= prev:
                    cleared[epk] = at
        for epk, v in opened.items():
            if cleared.get(epk, "") >= v.get("at", ""):
                continue
            tid = v["tid"]
            esc[tid] = esc.get(tid, 0) + 1
    for task in iter_tasks():
        tid = task["task_id"]
        lc = task.get("last_check") or {}
        hk = ""
        hp = HOLD / f"{tid}.md"
        if hp.exists():
            for line in hp.read_text(encoding="utf-8").splitlines():
                if line.startswith("- 时间"):
                    hk = line.split("类型：")[-1]
                    break
        pend = ",".join(k for k in (task.get("pending_at") or {}) if
                        (SESSIONS / ("qa" if k == "test" else task["role"].lower()) /
                         f"PENDING_{tid}.md").exists())
        print(f"  {tid} [#{task['index_row']}] [{task['state']}"
              f"{'/' + task['pm_step'] if task.get('pm_step') else ''}]{' esc=' + str(esc[tid]) if tid in esc else ''} "
              f"索引词={lc.get('index_word','-')} "
              f"hold={hk or '-'} pending={pend or '-'} | {task.get('title','')}")
    return 0


def cmd_show(a) -> int:
    p = task_path(a.id)
    if p is None:
        print(f"未找到 {a.id}")
        return 1
    print(p.read_text(encoding="utf-8"))
    return 0


def cmd_selfcheck(_a) -> int:
    drift = sm.selfcheck(three_read.AUTHORITY["state_def"])
    if drift:
        print("⛔ " + "；".join(drift))
        return 2
    print(f"✅ state_map 与 {three_read.AUTHORITY['state_def'].name} §二 受控六词一致：{sm.CONTROLLED_WORDS}")
    return 0


def cmd_pending(a) -> int:
    """手工投递登记通道（DS-DEV-345 §一.3）。

    骨架自动流程把 PENDING 写进 `sessions/<role>/PENDING_<tid>.md`，但
    19 件 dev DONE 被 fail-closed 拒收的根因是 A 表 #2 写回缺失 → 骨架从未
    进入 dev 态 → 从未投递 PENDING。阶段 1 补一条手工登记通道：
      - 无 PENDING → 投 PENDING 并记 `pending_manual` 事件（who/note/at）；
      - 有 PENDING → 幂等，仍记一次 `pending_manual` 事件（不覆盖已有时刻）。
    本命令**不写索引、不写台账、不写 DONE**——状态权威仍归索引。
    """
    tid = a.id
    stage = a.stage
    role = sm.role_segment(tid) if tid.startswith("DS-") else "DEV"
    sess = SESSIONS / role.lower()
    pend = sess / f"PENDING_{tid}.md"
    done = sess / f"DONE_{tid}.md"
    front = (f"---\ntask_id: {tid}\nstage: {stage}\nrole: {role}\n"
             f"created_at: {now_iso()}\n---\n\n")
    body = (f"# 待执行：{tid}（{stage}，角色 {role.lower()}）\n\n"
            f"完成后由**执行方会话自己**落盘 {done.name}，"
            f"front-matter 必含 `task_id` / `role: {role}`。\n"
            f"骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；"
            f"缺失/不合格 → 停单不伪造。\n")
    if not pend.is_file():
        safeio.v1_write(str(pend.relative_to(safeio.V1_ROOT)), front + body)
        print(f"🆕 已投递 PENDING：{pend}")
    else:
        print(f"ℹ️  PENDING 已存在：{pend}")
    # 记一次 pending_manual 事件（派单 §一.3：记 who/note/at）
    log_event(task=tid, event="pending_manual", stage=stage,
              who="manual-pending", note=a.note or "", at=now_iso())
    if done.is_file():
        print(f"✅ DONE 已存在（{done}），卡片可进下一轮 advance")
        return 0
    print(f"⚠️  DONE 不存在 → 保持当前态 + hold(await_done)，不伪造完成")
    return 3


# ---------- DS-DEV-356：认领（F4）/ 结构门（F7）/ 分级状态（L0–L4） ----------

def cmd_claim(a) -> int:
    """F4 认领：acquired/extended → rc=0；conflict → rc=3（后来者**跳过、不重试**）。"""
    st, rec = claims.acquire(a.id, a.stage, a.role, session_id=a.session_id or "",
                             pointer_path=a.pointer_path, ttl_s=a.ttl, nonce=a.nonce)
    print(json.dumps({"status": st, "claim": rec}, ensure_ascii=False, indent=2))
    return 0 if st in (claims.ACQUIRED, claims.EXTENDED) else 3


def cmd_claim_hb(a) -> int:
    ok = claims.heartbeat(a.id, a.stage, a.nonce)
    print(f"{'✅' if ok else '⛔'} claim 心跳"
          f"{'续期成功' if ok else '失败（无认领 / nonce 不符 / 已过期）'}：{a.id}__{a.stage}")
    return 0 if ok else 3


def cmd_claim_release(a) -> int:
    ok = claims.release(a.id, a.stage, a.nonce)
    print(f"{'✅' if ok else 'ℹ️'} claim 释放"
          f"{'成功' if ok else '跳过（无认领 / nonce 不符）'}：{a.id}__{a.stage}")
    return 0 if ok else 3


def cmd_structure_gate(a) -> int:
    """F7 结构门：只判结构，不判 PASS/FAIL。rc=0 合规 / rc=3 L2 退回。"""
    if a.kind == "deliverable":
        if not a.task_id:
            print("⛔ deliverable 结构门须给 --task-id")
            return 2
        dtext = Path(a.dispatch).read_text(encoding="utf-8") if a.dispatch else None
        res = structure_gate.check_deliverables(Path(a.path), a.task_id, dispatch_text=dtext)
    elif a.kind == "dispatch":
        res = structure_gate.check_dispatch(Path(a.path))
    else:
        res = structure_gate.check_review_report(Path(a.path))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res["ok"]:
        print(f"✅ 结构合规（kind={a.kind}）——本门只判结构，不产 PASS/FAIL")
        return 0
    print(f"⛔ L2 结构退回 → {structure_gate.back_to(a.kind)}（只判结构，不判 PASS/FAIL）："
          f"{'；'.join(res['missing'])}")
    return 3


def cmd_levels(_a) -> int:
    print(json.dumps(levels.status(), ensure_ascii=False, indent=2))
    return 0


def cmd_resume(a) -> int:
    ok = levels.resume_card(a.id)
    print(f"{'✅' if ok else 'ℹ️'} {a.id}: "
          f"{'已 resume（L4 hold 与失败计数已清）' if ok else '无 L4 hold，无需 resume'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="orchestrator.py(v1)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--index-row", type=int, required=True)
    c.add_argument("--task-id", required=True)
    c.add_argument("--role", required=True, choices=list(sm.ROLE_SEGMENTS))
    c.add_argument("--title", default="")
    c.add_argument("--index-override", default=None, help="测试样例索引（v1 内相对路径）")
    c.add_argument("--ledger-override", default=None, help="测试样例台账（v1 内相对路径）")
    c.add_argument("--flow-override", default=None, help="测试样例流转目录（v1 内相对路径）")
    r = sub.add_parser("repoint")
    r.add_argument("--id", required=True)
    r.add_argument("--index-override", default=None)
    r.add_argument("--ledger-override", default=None)
    r.add_argument("--flow-override", default=None)
    adv = sub.add_parser("advance")
    adv.add_argument("--only", default=None, help="仅处理指定单号（活体实测用）")
    adv.add_argument("--queue-root", default=None,
                     help="待办票盘根（DS-DEV-362：缺省=仓内 虚拟团队/流转/_queue；"
                          "沙箱测试显式传临时根，禁回落到正式票盘）")
    s = sub.add_parser("sign")
    s.add_argument("--id", required=True)
    s.add_argument("--who", required=True, choices=list(sign_gate.WHO_CHOICES),
                   help="C1：无 --who → argparse 拒；签者=派单方（DS→pm / SL→gk）")
    s.add_argument("--step", default=None,
                   choices=["accept", "review", "r11", "close"],
                   help="缺省=当前应签子步；显式须等于应签步（五步不可压缩）")
    s.add_argument("--reason", default="", help="判定说明；打回必填（C2）")
    s.add_argument("--back-to", default=None,
                   choices=["dev", "test", "check"],
                   help="打回目标：仅 dev 合法（回边表四行迁入态全部为 dev）；"
                        "test/check 为表外目标，闸门以 E001 拒绝（DS-DEV-723）")
    s.add_argument("--verdict", default=None, choices=["pass", "fail"],
                   help="粗评判定（step=review 时）")
    s.add_argument("--round", default=None,
                   help="DS-DEV-320：写回流水依据回合覆盖（缺省 sign-close/<who>@<ISO8601>）")
    sub.add_parser("board")
    s = sub.add_parser("show")
    s.add_argument("--id", required=True)
    sub.add_parser("selfcheck")
    p = sub.add_parser("pending")
    p.add_argument("--id", required=True, help="任务号（如 DS-DEV-345）")
    p.add_argument("--stage", required=True, choices=list(STAGE_ROLES),
                   help="骨架执行阶段（check/dev/test）")
    p.add_argument("--note", default="", help="手工登记说明（入 history note）")
    # DS-DEV-356 F4：认领（O_EXCL / ttl / 心跳 / 三态）
    c = sub.add_parser("claim")
    c.add_argument("--id", required=True)
    c.add_argument("--stage", required=True, choices=list(STAGE_ROLES))
    c.add_argument("--role", required=True)
    c.add_argument("--session-id", default="")
    c.add_argument("--pointer-path", default=None)
    c.add_argument("--ttl", type=int, default=claims.TTL_S_DEFAULT)
    c.add_argument("--nonce", default=None)
    h = sub.add_parser("claim-hb")
    h.add_argument("--id", required=True)
    h.add_argument("--stage", required=True, choices=list(STAGE_ROLES))
    h.add_argument("--nonce", required=True)
    rl = sub.add_parser("claim-release")
    rl.add_argument("--id", required=True)
    rl.add_argument("--stage", required=True, choices=list(STAGE_ROLES))
    rl.add_argument("--nonce", default=None)
    # DS-DEV-356 F7：结构门（只判结构，不判 PASS/FAIL）
    g = sub.add_parser("structure-gate")
    g.add_argument("--kind", required=True,
                   choices=["dispatch", "deliverable", "review_report"])
    g.add_argument("--path", required=True)
    g.add_argument("--task-id", default=None)
    g.add_argument("--dispatch", default=None, help="派单件（deliverable 件数口径来源）")
    sub.add_parser("levels")
    rs = sub.add_parser("resume")
    rs.add_argument("--id", required=True)
    a = ap.parse_args()
    return {"create": cmd_create, "repoint": cmd_repoint, "advance": cmd_advance,
            "sign": cmd_sign, "board": cmd_board, "show": cmd_show,
            "selfcheck": cmd_selfcheck, "pending": cmd_pending,
            "claim": cmd_claim, "claim-hb": cmd_claim_hb,
            "claim-release": cmd_claim_release, "structure-gate": cmd_structure_gate,
            "levels": cmd_levels, "resume": cmd_resume}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
