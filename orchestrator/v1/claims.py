#!/usr/bin/env python3
"""orchestrator/v1 · claims.py —— F4 认领（DS-DEV-356 · 裁定 2 / 需求分解 §八 8.5）

**解决什么**：同一 (单号, 阶段) 可能被多条通道/多个会话同时投递（oneshot 与常驻并存、
重投与人工自取并发）→ 双写、重复开工。认领文件把「谁在做这张卡」变成可核事实。

落点与命名（派单 §二.3 / §四 补正表）：
  - 文件：`state/claims/<task_id>__<stage>.json`（复合名沿用 `zcode_oneshot._state_path` 风格）
  - 字段：`{task_id, stage, role, claimant:{session_id,pid}, claimed_at, heartbeat_at,
            ttl_s:7200, pointer_path, nonce}`
  - **O_EXCL 原子创建**（`open(..., "x")`）；接管过期认领用「临时文件 + os.replace」

三态（派单 §三 E3，三态各有单测）：
  - `acquired`  —— 无认领（新建）或旧认领已过期（接管，`takeover=True`）
  - `extended`  —— 同 nonce 的持有者续期（心跳刷新，不抢占）
  - `conflict`  —— 他人持有且心跳新鲜（`now - heartbeat_at < ttl_s`）→ **后来者跳过、不重试**

纪律：本模块只写 `state/claims/`（v1 内部），不写索引/台账/流水，不碰 tasks/；无业务判定。
"""
from __future__ import annotations

import json
import os
import socket
import uuid
from datetime import datetime, timezone
from pathlib import Path

import safeio

TTL_S_DEFAULT = 7200  # 对齐 MAX_RUNTIME（派单 §二.3）

ACQUIRED = "acquired"
EXTENDED = "extended"
CONFLICT = "conflict"


def _v1_root() -> Path:
    """动态取 v1 根（测试可 patch safeio.V1_ROOT；模块级常量会绕过夹具）。"""
    return Path(safeio.V1_ROOT)


def claims_dir() -> Path:
    return _v1_root() / "state" / "claims"


def claim_path(task_id: str, stage: str) -> Path:
    return claims_dir() / f"{task_id}__{stage}.json"


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def new_nonce() -> str:
    return uuid.uuid4().hex


def _identity(session_id: str = "") -> dict:
    return {"session_id": session_id or os.environ.get("FT_SESSION_ID", ""),
            "pid": os.getpid(), "host": socket.gethostname()}


def is_fresh(claim: dict, now: datetime | None = None, ttl_s: int | None = None) -> bool:
    """心跳新鲜 = `now - heartbeat_at < ttl_s`（缺字段/不可解析 → 视为过期，可接管）。"""
    now = now or datetime.now(timezone.utc)
    ttl = int(claim.get("ttl_s") or TTL_S_DEFAULT) if ttl_s is None else int(ttl_s)
    hb = _parse(claim.get("heartbeat_at")) or _parse(claim.get("claimed_at"))
    if hb is None:
        return False
    return (now - hb).total_seconds() < ttl


def read(task_id: str, stage: str) -> dict | None:
    p = claim_path(task_id, stage)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        return None


def _write_atomic(p: Path, claim: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    tmp.write_text(json.dumps(claim, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


def acquire(task_id: str, stage: str, role: str, *,
            session_id: str = "", pid: int | None = None,
            pointer_path: str | None = None,
            ttl_s: int = TTL_S_DEFAULT,
            nonce: str | None = None,
            now: datetime | None = None) -> tuple[str, dict]:
    """认领 (task_id, stage)。返回 (三态之一, 认领记录)。

    - 无文件 → O_EXCL 新建 → acquired
    - 同 nonce 且心跳新鲜 → 续期 → extended
    - 他人 nonce 且心跳新鲜 → conflict（调用方应跳过，**不重试**）
    - 心跳过期 → 接管（takeover=True）→ acquired
    """
    now = now or datetime.now(timezone.utc)
    nonce = nonce or new_nonce()
    claim = {
        "task_id": task_id,
        "stage": stage,
        "role": role,
        "claimant": {**_identity(session_id), "pid": pid or os.getpid()},
        "claimed_at": _iso(now),
        "heartbeat_at": _iso(now),
        "ttl_s": int(ttl_s),
        "pointer_path": pointer_path,
        "nonce": nonce,
    }
    p = claim_path(task_id, stage)
    p.parent.mkdir(parents=True, exist_ok=True)

    try:
        fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        cur = read(task_id, stage)
        if cur is None:  # 半截文件（写者崩溃）→ 视为过期，接管
            taken = {**claim, "takeover": True, "prev_nonce": None}
            _write_atomic(p, taken)
            return ACQUIRED, taken
        if is_fresh(cur, now=now):
            if cur.get("nonce") and cur.get("nonce") == nonce:
                renewed = {**cur, "heartbeat_at": _iso(now), "ttl_s": int(ttl_s)}
                _write_atomic(p, renewed)
                return EXTENDED, renewed
            return CONFLICT, cur
        taken = {**claim, "takeover": True, "prev_nonce": cur.get("nonce")}
        _write_atomic(p, taken)
        return ACQUIRED, taken
    else:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(claim, ensure_ascii=False, sort_keys=True))
        return ACQUIRED, claim


def heartbeat(task_id: str, stage: str, nonce: str, *,
              now: datetime | None = None) -> bool:
    """持有者续期。nonce 不符 / 已过期 / 无认领 → False（不复活过期认领）。"""
    now = now or datetime.now(timezone.utc)
    cur = read(task_id, stage)
    if not cur or cur.get("nonce") != nonce or not is_fresh(cur, now=now):
        return False
    _write_atomic(claim_path(task_id, stage), {**cur, "heartbeat_at": _iso(now)})
    return True


def release(task_id: str, stage: str, nonce: str | None = None) -> bool:
    """释放认领（nonce 为空则强制释放，供 PM/运维显式解卡）。"""
    cur = read(task_id, stage)
    if cur is None:
        return False
    if nonce and cur.get("nonce") != nonce:
        return False
    try:
        claim_path(task_id, stage).unlink()
        return True
    except OSError:
        return False


def holder(task_id: str, stage: str, *, now: datetime | None = None) -> dict | None:
    """当前新鲜持有者（无/过期 → None）。"""
    cur = read(task_id, stage)
    return cur if cur and is_fresh(cur, now=now) else None
