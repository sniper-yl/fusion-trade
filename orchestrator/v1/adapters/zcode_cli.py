#!/usr/bin/env python3
"""orchestrator/v1 · adapters/zcode_cli.py —— CLI 单轮投递通道（DS-DEV-318 · M5）

由 `orchestrator/proto/zcode_bridge.py` 的 `call_zcode` 迁入（设计 §4.8「迁移」行）：
只保留「跑一轮 CLI 把指针消息送进会话」这一段，**删除 bridge 自写回执文件的路径**
（设计 §4.1 不变量 3；回执落盘权属执行方会话，`safeio.guard_write` 亦机械拒绝该文件名）。
不迁入 usage 解析、归档、PENDING 扫描——那些是数据面/编排面的职责，不属推送面。

投递内容只有四项（不变量 2）：单号 + 任务单路径 + 当前阶段 + 一行指令。

可执行文件解析顺序（派单 §1.2，禁止代码内写绝对路径）：
  1. agents.yaml 该条 `binary`（`${ENV}` 形式则展开环境变量）；
  2. 环境变量 `ZCODE_BIN`；
  3. `shutil.which("zcode")`；
  全部失败 → `ok=False, retryable=False`（永久不可用，链式降级到下一适配器）。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import safeio

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult

ADAPTER_TYPE = "zcode_cli"

DEFAULT_TIMEOUT_S = 300
PROBE_TIMEOUT_S = 30
_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")
# 会话不存在：CLI 实测输出 `Error: Session not found: sess_...`（exit=1）
_NOT_FOUND_HINTS = ("sessionnotfound", "session not found")


def pointer_message(task_id: str, pointer_path: str, stage: str) -> str:
    """指针消息：只有单号 / 任务单路径 / 阶段 / 一行指令（不变量 2，不含提示词与判据）。"""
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


def _is_session_not_found(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in _NOT_FOUND_HINTS)


class ZcodeCliAdapter(ExceptionSafeAdapter):
    """CLI 通道：`<bin> --prompt <指针消息> --cwd <仓库根> [--resume <session>]`。

    会话为空 = 新开会话语义（不加 `--resume`），并在 detail 注明。
    """

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, binary: str | None = None,
                 timeout: int | float | None = None, cwd: str | Path | None = None,
                 command: list[str] | None = None) -> None:
        self._session = session
        self._binary = binary
        self._timeout = float(timeout if timeout is not None
                              else os.environ.get("FT_ZCODE_TIMEOUT_S", DEFAULT_TIMEOUT_S))
        self._cwd = Path(cwd) if cwd is not None else None
        # 测试注入点：环境变量可整体替换命令行（假 CLI 脚本，不依赖真实平台进程）
        raw = os.environ.get("FT_ZCODE_CLI_CMD", "").strip()
        self._command = command if command is not None else (
            [p for p in re.split(r"\s+", raw) if p] or None)

    @property
    def cwd(self) -> Path:
        return self._cwd if self._cwd is not None else safeio.REPO_ROOT

    def _resolve_binary(self) -> str | None:
        for cand in (self._binary, os.environ.get("ZCODE_BIN")):
            val = _expand(cand)
            if val:
                return val
        return shutil.which("zcode")

    def _base_command(self) -> list[str] | None:
        if self._command:
            return list(self._command)
        binary = self._resolve_binary()
        return [binary] if binary else None

    def _run(self, argv: list[str], timeout: float) -> subprocess.CompletedProcess:
        # subprocess.run 在超时分支自行 kill + wait，不留僵尸进程
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              cwd=str(self.cwd))

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        base = self._base_command()
        if not base:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="二进制不可用：yaml binary / ZCODE_BIN / which 均未命中",
                                  retryable=False)
        argv = base + ["--prompt", pointer_message(task_id, pointer_path, stage),
                       "--cwd", str(self.cwd)]
        if self._session:
            argv += ["--resume", self._session]
        try:
            proc = self._run(argv, self._timeout)
        except subprocess.TimeoutExpired:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"超时（{self._timeout:.0f}s）已终止子进程",
                                  retryable=True)
        except OSError as exc:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"启动失败：{type(exc).__name__}: {exc}",
                                  retryable=False)
        output = f"{proc.stdout}\n{proc.stderr}"
        if _is_session_not_found(output):
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="会话不存在（sessionNotFound）→ 降级下一适配器",
                                  retryable=False)
        if proc.returncode != 0:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"非零退出 {proc.returncode}",
                                  retryable=True)
        where = f"resume {self._session}" if self._session else "new session（未加 --resume）"
        return DeliveryResult(ok=True, channel=self.name, detail=f"cli ok: {where}")

    def _probe(self, role: str) -> ProbeResult:
        base = self._base_command()
        if not base:
            return ProbeResult(status="dead", detail="二进制不可用")
        try:
            proc = self._run(base + ["version"], min(self._timeout, PROBE_TIMEOUT_S))
        except subprocess.TimeoutExpired:
            return ProbeResult(status="unknown", detail="version 超时")
        except OSError as exc:
            return ProbeResult(status="dead", detail=f"{type(exc).__name__}: {exc}")
        if proc.returncode == 0:
            first = (proc.stdout or proc.stderr).strip().splitlines()
            return ProbeResult(status="alive", detail=first[-1] if first else "ok")
        return ProbeResult(status="dead", detail=f"version 退出 {proc.returncode}")


ADAPTER_CLASS = ZcodeCliAdapter
