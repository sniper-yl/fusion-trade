#!/usr/bin/env python3
"""orchestrator/v1 · ticket_bridge.py —— 骨架阶段 → 目录待办盘「票」的自动出票桥（DS-DEV-362 / T1）

**补的是哪条缝**：`ensure_pending` 只投 `sessions/<role>/PENDING_<tid>.md`（旧唤醒件），
不往 `_queue/inbox/` 出票；`scripts/queue_monitor.py` 按票盘选角（无票不投），于是
「骨架确认进入执行阶段 / 退回返工」之后，执行角色不会被叫起来。本模块只补「出票」这一环，
不改票格式、领取、租约、交货、盖章、体检（全部沿用 `scripts/queue_ticket.py`）。

**唯一入队资格判断（架构 A1–A3 收敛）**：复用卡片状态（唯一事实源）、DONE 在案、派单指针、
角色归属、夹具标记、暂停/阻塞 hold 与三读结论——不另造一套谓词、不扫历史派单重发。

**幂等与轮次**（状态单一来源：票盘为权威）：
  · 轮次身份 = (单号, 阶段, 第 N 次)；当前 N 只认 inbox/claimed 活动票
    （见 `current_attempt`），outbox/pm_inbox/bad 历史落点不决定当前轮次。
  · 同轮次已发（inbox）/已领（claimed）→ no-op，不重发。
  · 无活动票（返工 / 暂停恢复 / 死信 / 人工撤票）→ N 取「各区已见最大 attempt + 1」，
    天然不撞旧号；旧 sessions DONE 不阻断新轮次出票（`done_landed_current`）。
  · 旧轮次残留票 → 移到 `_state/void/` 并标 `status: void`（保留审计、不投递、不抢 claimed 有效租约）。

**安全边界（绝不碰真盘）**：`resolve_queue_root` 只有在「当前 v1 根就是真实仓的 orchestrator/v1」
（生产）时才默认落到真票盘；单元测试把 `safeio.V1_ROOT` / `orchestrator.V1_ROOT` 改写到临时目录后，
自动推导返回 None（桥停用），除非显式 `--queue-root` / `FT_QUEUE_ROOT`。故任何既有测试调用
`ensure_pending` / `cmd_advance` 都不会写到正式票盘。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

import safeio

EXEC_STAGES = ("check", "dev", "test")  # 与 orchestrator.STAGE_ROLES 同口径（有执行方 DONE 的阶段）
_QT_MODULE: object | None = None


# --------------------------------------------------------------------------- #
# 共享票格式：直接复用 scripts/queue_ticket.py，避免两套口径
# --------------------------------------------------------------------------- #
def _qt():
    """惰性加载 scripts/queue_ticket.py（与 PM 手工发票、值班员同一份实现）。"""
    global _QT_MODULE
    if _QT_MODULE is None:
        path = Path(safeio.REPO_ROOT) / "scripts" / "queue_ticket.py"
        spec = importlib.util.spec_from_file_location("_ft_queue_ticket_shared", path)
        if spec is None or spec.loader is None:  # pragma: no cover - 防御
            raise RuntimeError(f"无法加载共享票实现：{path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _QT_MODULE = mod
    return _QT_MODULE


def expected_role(task: dict, stage: str) -> str:
    """与 `v1bridge.expected_role` 同口径：test 阶段是 R11 复核会话=qa，其余取卡片角色小写。"""
    return "qa" if stage == "test" else str(task.get("role", "")).lower()


# --------------------------------------------------------------------------- #
# 票盘根：生产默认真盘；沙箱自动推导返回 None（桥停用，绝不写正式票盘）
# --------------------------------------------------------------------------- #
def resolve_queue_root(explicit: str | os.PathLike | None = None, *, v1_root=None) -> Path | None:
    # 只认真正的路径型显式值：cmd_advance 在测试里可能被喂 mock.Mock() 作 args，
    # 其 .queue_root 是个 Mock（非 None），必须挡掉，否则 Path(Mock) 抛 TypeError。
    if not isinstance(explicit, (str, os.PathLike)):
        explicit = None
    if explicit:
        return Path(explicit)
    env = os.environ.get("FT_QUEUE_ROOT")
    if env:
        return Path(env)
    v1 = Path(v1_root) if isinstance(v1_root, (str, os.PathLike)) else safeio.V1_ROOT
    real_v1 = Path(safeio.REPO_ROOT) / "orchestrator" / "v1"
    try:
        if Path(v1).resolve() == real_v1.resolve():
            return Path(safeio.REPO_ROOT) / "虚拟团队" / "流转" / "_queue"
    except OSError:
        return None
    return None


# --------------------------------------------------------------------------- #
# 轮次身份
# --------------------------------------------------------------------------- #
def _attempt_of(name: str, tid: str) -> int | None:
    """`<tid>.<N>.md` → N；不匹配返回 None。"""
    prefix, suffix = f"{tid}.", ".md"
    if name.startswith(prefix) and name.endswith(suffix):
        mid = name[len(prefix):-len(suffix)]
        if mid.isdigit():
            return int(mid)
    return None


def _entries(qt, q, tid: str) -> list[tuple[str, int, str | None]]:
    """收集该单在票盘各区（含 void/bad/outbox）的 (zone, attempt, stage)。只读。"""
    out: list[tuple[str, int, str | None]] = []
    zones = (("inbox", q.inbox), ("pm_inbox", q.pm_inbox), ("bad", q.bad),
             ("void", q.state / "void"))
    for zone, d in zones:
        if d.is_dir():
            for p in sorted(d.glob(f"{tid}.*.md")):
                a = _attempt_of(p.name, tid)
                if a is None:
                    continue
                try:
                    st = qt.read_ticket(p).get("stage")
                except OSError:
                    st = None
                out.append((zone, a, st))
    for role in qt.ROLES:
        d = q.claimed_role(role)
        if d.is_dir():
            for p in sorted(d.glob(f"{tid}.*.md")):
                a = _attempt_of(p.name, tid)
                if a is None:
                    continue
                try:
                    st = qt.read_ticket(p).get("stage")
                except OSError:
                    st = None
                out.append(("claimed", a, st))
    if q.outbox.is_dir():
        for dd in sorted(q.outbox.glob(f"{tid}.*")):
            if not dd.is_dir():
                continue
            a = _attempt_of(dd.name + ".md", tid)
            if a is None:
                continue
            st = None
            done = dd / f"DONE_{tid}.md"
            if done.is_file():
                try:
                    st = qt.read_ticket(done).get("stage")
                except OSError:
                    st = None
            out.append(("outbox", a, st))
    return out


def current_attempt(queue_root: Path, tid: str, stage: str) -> int:
    """当前轮次号 N（状态单一来源，票盘为权威）。

    当前轮次只认 inbox/claimed 活动票：同阶段活动票存在 → 复用其 attempt
    （幂等，不重发）；无活动票 → 各区已见最大 attempt + 1（新轮次）。
    outbox/pm_inbox/bad 是历史交付/退件落点，**不**决定当前轮次——
    旧口径把 outbox .3 当当前轮次，返工时 ensure_ticket 判 exists 不出 .4
    （SL-DE-155.3 打回后不出 .4 票实证）。
    """
    qt = _qt()
    q = qt.Queue(Path(queue_root))
    active = qt.active_ticket_attempt(q, tid, stage=stage)
    if active is not None:
        return active
    return qt.seen_max_attempt(q, tid) + 1


def done_landed_current(queue_root: Path, done_path: Path, tid: str,
                        stage: str) -> bool:
    """sessions DONE 是否证明**当前活动轮次**已交付（轮次感知）。

    无活动票时 sessions 里残留的旧 DONE 是历史回执，不阻断新一轮出票；
    有活动票时须 fm attempt/stage/status 与活动票一致才算本轮已交付，
    旧轮回执（attempt 不符/缺失/partial）一律不算（防跨轮误收/误作废）。
    """
    qt = _qt()
    q = qt.Queue(Path(queue_root))
    active = qt.active_ticket_attempt(q, tid, stage=stage)
    if active is None:
        return False
    done_path = Path(done_path)
    if not done_path.is_file():
        return False
    try:
        fm, _ = qt.split_frontmatter(done_path.read_text(encoding="utf-8"))
    except OSError:
        return False
    ok, _why = qt.receipt_identity(fm, tid, active, stage)
    return ok



# --------------------------------------------------------------------------- #
# 防重复出票幂等（2027-01-01）：已 accepted 的 (tid, attempt) 不得重派骨架
#   背景：已 accepted 单骨架被 auto_issue 重派 .2-.6——current_attempt 在无活动票时
#   取 seen_max+1，卡片仍停执行阶段时每轮 advance 都新出一张。闸：无活动票且
#   已见最大 attempt 已 accepted（outbox .accepted_manifest.json，或 DONE +
#   pm_inbox/_accepted 摘要同 attempt）→ 不再出新 attempt。
#   真返工逃生口：PM 手工发票（活动票存在即走原路）或移除 accepted manifest。
# --------------------------------------------------------------------------- #
def accepted_attempts(queue_root: Path, tid: str) -> set[int]:
    qt = _qt()
    q = qt.Queue(Path(queue_root))
    out: set[int] = set()
    if q.outbox.is_dir():
        for dd in q.outbox.glob(f"{tid}.*"):
            if not dd.is_dir():
                continue
            a = _attempt_of(dd.name + ".md", tid)
            if a is not None and (dd / ".accepted_manifest.json").is_file():
                out.add(a)
    summary = q.pm_inbox / "_accepted" / f"{tid}.md"
    if summary.is_file():
        try:
            text = summary.read_text(encoding="utf-8")
            fm, _ = qt.split_frontmatter(text)
            raw = str(fm.get("attempt") or "").strip()
            if not raw:
                m = re.search(r"attempt\s*=\s*(\d+)", text)
                raw = m.group(1) if m else ""
            att = int(raw)
            if (q.outbox / f"{tid}.{att}" / f"DONE_{tid}.md").is_file():
                out.add(att)
        except (OSError, ValueError):
            pass
    return out


def _idempotency_record(queue_root: Path, tid: str, stage: str,
                        attempt: int, status: str) -> None:
    """幂等键记录 _queue/_state/auto_issue_idempotency.json（best-effort，不阻断出票）。"""
    try:
        q = _qt().Queue(Path(queue_root))
        p = q.state / "auto_issue_idempotency.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        data[f"{tid}|{stage}|{attempt}"] = {"status": status, "ts": _qt().now_iso()}
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.tmp{os.getpid()}")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        pass

# --------------------------------------------------------------------------- #
# 出票（幂等 + 原子）与旧轮次作废
# --------------------------------------------------------------------------- #
def ensure_ticket(queue_root: Path, *, tid: str, role: str, stage: str, attempt: int,
                  pointer: str, one_line: str | None = None, priority: str = "P0",
                  by: str = "orchestrator") -> dict:
    """保证 (tid, attempt) 这张票在盘：已在任一区 → no-op；否则 `O_EXCL` 原子写 inbox。"""
    qt = _qt()
    qr = Path(queue_root)
    if attempt in accepted_attempts(qr, tid):
        _idempotency_record(qr, tid, stage, attempt, "accepted_no_reissue")
        return {"status": "accepted_no_reissue", "attempt": attempt,
                "zones": qt.ticket_zone_state(qr, tid, attempt)}
    zones = qt.ticket_zone_state(qr, tid, attempt)
    if zones:
        return {"status": "exists", "attempt": attempt, "zones": zones}
    q = qt.Queue(qr)
    dst = q.inbox / qt.ticket_basename(tid, attempt)
    fm = qt.make_ticket_fm(tid, role, stage, priority, attempt, pointer, by)
    body = qt.make_ticket_body(tid, role, attempt, pointer, one_line)
    if qt.atomic_create_ticket(dst, fm, body):
        _idempotency_record(qr, tid, stage, attempt, "issued")
        qt.log_line(q, "auto_issue", tid=tid, role=role, stage=stage,
                    attempt=attempt, path=str(dst))
        return {"status": "issued", "attempt": attempt, "path": str(dst)}
    # 竞态：另一进程刚建 → 视为已发（不覆盖、不重复）
    return {"status": "exists", "attempt": attempt,
            "zones": qt.ticket_zone_state(qr, tid, attempt)}


def void_stale(queue_root: Path, *, tid: str, keep_stage: str, keep_attempt: int,
               reason: str) -> list[str]:
    """把该单 inbox 中不属于 (keep_stage, keep_attempt) 的票移到 `_state/void/`。

    · 只动 inbox（未领取）；claimed 中的有效租约**绝不抢**（不挪、不删）。
    · void 件保留原票全部字段 + `status: void` / `void_reason` / `voided_at`，供审计与去重。
    """
    qt = _qt()
    q = qt.Queue(Path(queue_root))
    moved: list[str] = []
    if not q.inbox.is_dir():
        return moved
    for p in sorted(q.inbox.glob(f"{tid}.*.md")):
        a = _attempt_of(p.name, tid)
        if a is None:
            continue
        try:
            t = qt.read_ticket(p)
        except OSError:
            continue
        if a == keep_attempt and t.get("stage") == keep_stage:
            continue  # 当前轮次票，保留
        fm = {k: v for k, v in t.items() if not k.startswith("_")}
        fm["status"] = "void"
        fm["void_reason"] = reason
        fm["voided_at"] = qt.now_iso()
        body = (t.get("_body") or "").rstrip() + (
            f"\n\n> 作废：{reason}（DS-DEV-362 骨架自动出票：旧轮次/离态票不投递，保留审计）\n")
        dst = q.state / "void" / p.name
        qt.write_ticket(dst, fm, body)
        try:
            p.unlink()
        except OSError:
            pass
        moved.append(str(dst))
    return moved


# --------------------------------------------------------------------------- #
# 入队资格（唯一判断）
# --------------------------------------------------------------------------- #
def eligibility(task: dict, stage: str, *, role: str, pointer: str | None,
                fixture: bool, done_landed: bool, blocked: bool) -> tuple[bool, str]:
    """返回 (可出票, 原因)。覆盖派单 §二「无合法唯一映射时留痕、不猜、不代派」全部分支。"""
    tid = task.get("task_id")
    if stage not in EXEC_STAGES:
        return False, f"非执行阶段({stage})"
    if task.get("state") != stage:
        return False, f"卡片态({task.get('state')})≠阶段({stage})"
    if fixture:
        return False, "测试夹具(tests/fixtures)不出票"
    if blocked:
        return False, "存在阻塞 hold(非 await_done)不出票"
    if done_landed:
        return False, "DONE 已落盘(交货中)不重发"
    if not pointer:
        return False, "派单指针解析不到(不猜路径)"
    # 单号归属：票角色必须等于单号第二段推导角色（防开发卡冒充/预取号提前唤醒 QA）
    try:
        seg_role = _qt().role_from_tid(tid)
    except ValueError:
        return False, f"单号无法推导角色({tid})"
    if role != seg_role:
        return False, f"角色归属不符(票={role} 单号段={seg_role})"
    # test 阶段只放行独立 QA 单，且须已有对应委托（R11 派单指针）
    if stage == "test" and str(task.get("role", "")).upper() != "QA":
        return False, "test 只放行 QA 独立单(不得用开发卡/预取号冒充)"
    return True, "可出票"


def reconcile(queue_root: Path, task: dict, stage: str, *, role: str,
              pointer: str | None, fixture: bool, done_landed: bool,
              blocked: bool) -> dict:
    """一次判定 → 出票 / no-op / 作废旧票。返回可落日志的结果字典。"""
    tid = task.get("task_id")
    ok, why = eligibility(task, stage, role=role, pointer=pointer, fixture=fixture,
                          done_landed=done_landed, blocked=blocked)
    if not ok:
        voided = void_stale(queue_root, tid=tid, keep_stage=stage, keep_attempt=-1,
                            reason=f"off_state:{why}")
        return {"issued": False, "reason": why, "voided": voided}
    # 防重复出票：无活动票且已见最大 attempt 已 accepted → 不重派新 attempt 骨架
    qt = _qt()
    q = qt.Queue(Path(queue_root))
    if qt.active_ticket_attempt(q, tid, stage=stage) is None:
        seen_max = qt.seen_max_attempt(q, tid)
        if seen_max > 0 and seen_max in accepted_attempts(queue_root, tid):
            _idempotency_record(queue_root, tid, stage, seen_max,
                                "accepted_no_reissue")
            voided = void_stale(queue_root, tid=tid, keep_stage=stage,
                                keep_attempt=-1, reason="accepted_no_reissue")
            return {"issued": False, "status": "accepted_no_reissue",
                    "attempt": seen_max,
                    "reason": f"(tid,attempt={seen_max}) 已 accepted，不重派骨架",
                    "voided": voided}
    attempt = current_attempt(queue_root, tid, stage)
    res = ensure_ticket(queue_root, tid=tid, role=role, stage=stage, attempt=attempt,
                        pointer=pointer)
    voided = void_stale(queue_root, tid=tid, keep_stage=stage, keep_attempt=attempt,
                        reason="superseded_by_round")
    res["issued"] = res.get("status") == "issued"
    res["reason"] = why
    res["voided"] = voided
    return res
