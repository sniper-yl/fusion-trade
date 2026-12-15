#!/usr/bin/env python3
"""orchestrator/v1 · adapters/orca_cli.py —— Orca 平台 CLI 投递通道（DS-DEV-330 · P1-1）

由 `~/.orca/wb-sign-notify/hold_wakeup.py` 的现役唤醒逻辑迁入（设计 §4.8「迁移」行）：
投递用 `orca-ide agent send <sid> <text>`（非 bind/非 resume），probe 用
`orca-ide agent show <sid> --json`（检查 places[].updatedAt 三态），会话不存在
`retryable=False` 降级下一通道。

可执行文件解析顺序（派单 §三，禁止代码内写绝对路径）：
  1. agents.yaml 该条 `binary`（`${ENV}` 形式则展开环境变量）；
  2. 环境变量 `ORCA_BIN`；
  3. `shutil.which("orca-ide")` → `shutil.which("orca")`；
  全部失败 → `ok=False, retryable=False`（永久不可用，链式降级到下一适配器）。

本适配器与全部推送面适配器同受不变量 4 保护：任何失败返回降级标记，绝不抛异常。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult

ADAPTER_TYPE = "orca_cli"

_DEFAULT_TIMEOUT_S = 60
_PROBE_TIMEOUT_S = 15
_STALE_MS = 600_000  # 10 分钟未活动 → needs_attention
_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")
_NOT_FOUND_HINTS = ("not found", "unknown", "invalid", "no agent", "no such", "not exist")


def pointer_message(task_id: str, pointer_path: str, stage: str) -> str:
    """指针消息：只有单号 / 任务单路径 / 阶段 / 一行指令（不变量 2）。"""
    return (f"【骨架投递】单号：{task_id}｜阶段：{stage}\n"
            f"任务单：{pointer_path}\n"
            "指令：请阅读任务单后执行。")


def _expand(value: str | None) -> str | None:
    """`${ENV}` → 环境变量值；普通值原样返回；空值返回 None。"""
    if not isinstance(value, str):
        return None
    val = value.strip()
    if not val:
        return None
    m = _ENV_RE.match(val)
    if m:
        return os.environ.get(m.group(1), "").strip() or None
    return val


def _is_session_missing(text: str, sid: str) -> bool:
    """检查 CLI 输出是否含会话缺失关键词。"""
    low = text.lower()
    if any(h in low for h in _NOT_FOUND_HINTS):
        return True
    # agent list 兜底（仅当文本含 session 且未找到 sid 时判不存在）
    if "session" in low and sid and sid not in text:
        return True
    return False


class OrcaCliAdapter(ExceptionSafeAdapter):
    """Orca 平台 CLI 单轮投递通道：`orca-ide agent send <sid> <text>`（DS-DEV-330 P1-1）。"""

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, session_id: str | None = None,
                 binary: str | None = None, timeout: int | float | None = None,
                 command: list[str] | None = None) -> None:
        # session_id 与 session 均可（兼容 hold_wakeup 字段名 + loader 通用字段名）
        self._session = session_id or session or ""
        self._binary = binary
        self._timeout = float(timeout if timeout is not None
                              else os.environ.get("FT_ORCA_TIMEOUT_S", _DEFAULT_TIMEOUT_S))
        raw = os.environ.get("FT_ORCA_CLI_CMD", "").strip()
        self._command = command if command is not None else (
            [p for p in re.split(r"\s+", raw) if p] or None)

    # ---- 可执行解析 ----

    def _resolve_binary(self) -> str | None:
        for cand in (self._binary, os.environ.get("ORCA_BIN")):
            val = _expand(cand)
            if val:
                return val
        for name in ("orca-ide", "orca"):
            found = shutil.which(name)
            if found:
                return found
        return None

    def _base_command(self) -> list[str] | None:
        if self._command:
            return list(self._command)
        binary = self._resolve_binary()
        return [binary] if binary else None

    # ---- 投递 ----

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        base = self._base_command()
        if not base:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="二进制不可用：yaml binary / ORCA_BIN / which 均未命中",
                                  retryable=False)
        sid = self._session
        if not sid:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="无 session_id（yaml 未配置或 ${ENV} 未展开）",
                                  retryable=False)
        text = pointer_message(task_id, pointer_path, stage)
        try:
            proc = subprocess.run(
                base + ["agent", "send", sid, text, "--json"],
                capture_output=True, text=True, timeout=self._timeout)
        except subprocess.TimeoutExpired:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"超时（{self._timeout:.0f}s）已终止子进程",
                                  retryable=True)
        except OSError as exc:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"启动失败：{type(exc).__name__}: {exc}",
                                  retryable=False)
        output = f"{proc.stdout}\n{proc.stderr}"
        if _is_session_missing(output, sid):
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"会话不存在（sid={sid}）→ 降级下一适配器",
                                  retryable=False)
        if proc.returncode != 0:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"非零退出 {proc.returncode}",
                                  retryable=True)
        try:
            payload = json.loads(proc.stdout)
        except (json.JSONDecodeError, ValueError):
            payload = {}
        # 派单 §三-P1-1.3：JSON 响应 `ok` 判成功（hold_wakeup 同口径）；
        # 兼容 accepted/requestId 标记；rc=0 但无任何成功标记 → 视为瞬态可重试。
        rid = payload.get("requestId", "")
        if payload.get("ok") or payload.get("accepted") or rid:
            return DeliveryResult(ok=True, channel=self.name,
                                  detail=f"cli ok: send sid={sid} request={rid}")
        return DeliveryResult(ok=False, channel=self.name,
                              detail=f"rc=0 但响应无 ok/accepted 标记（rc=0）→ 重试语义",
                              retryable=True)

    # ---- probe ----

    def _probe(self, role: str) -> ProbeResult:
        base = self._base_command()
        if not base:
            return ProbeResult(status="dead", detail="二进制不可用")
        sid = self._session
        if not sid:
            return ProbeResult(status="unknown", detail="无 session_id")
        try:
            proc = subprocess.run(
                base + ["agent", "show", sid, "--json"],
                capture_output=True, text=True, timeout=_PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return ProbeResult(status="unknown", detail="agent show 超时")
        except OSError as exc:
            return ProbeResult(status="dead", detail=f"{type(exc).__name__}: {exc}")
        if proc.returncode != 0:
            return ProbeResult(status="dead",
                               detail=f"agent show rc={proc.returncode}")
        try:
            info = json.loads(proc.stdout)
        except (json.JSONDecodeError, ValueError):
            return ProbeResult(status="dead", detail="agent show JSON 解析失败")
        result = info.get("result") or {}
        places = result.get("places") or []
        live = [p for p in places if p.get("updatedAt")]
        if not live:
            return ProbeResult(status="dead", detail="会话无活动 place（dead）")
        now_ms = int(time.time() * 1000)
        age_ms = now_ms - max(int(p["updatedAt"]) for p in live)
        stale_ms = int(os.environ.get("FT_ORCA_STALE_MS", _STALE_MS))
        if age_ms <= stale_ms:
            return ProbeResult(status="alive",
                               detail=f"最后活动 {age_ms // 1000}s 前")
        return ProbeResult(status="needs_attention",
                           detail=f"最后活动 {age_ms // 1000}s 前（超 {stale_ms // 1000}s 阈值）")


ADAPTER_CLASS = OrcaCliAdapter