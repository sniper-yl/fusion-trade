#!/usr/bin/env python3
"""orchestrator/v1 · adapters/zcode_app.py —— app 会话通道（DS-DEV-318 · M5，设计 §4.5/§4.9）

传输：启动 `zcode app-server` 子进程，stdio 上按 **ZCode Protocol v1** 收发（换行分隔 JSON，
**不带 `jsonrpc` 字段**——实测协议拒绝该键，见交付件 §协议探明）。

投递序列（实测）：
  `session/resume {sessionId}` → 载入既有会话（不存在返回 `-32004 Session not found`）
  `session/send {sessionId, content}` → `{accepted: true, sessionId, stateRevision}`

服务端会在请求处理期间反向发请求（`session/requestRuntimePreferences` 等），客户端必须应答，
否则服务端以 `ensureReady operationFailed` 收尾。本模块只应答已知的三类请求；命中
权限/审批类方法名时记 `needs_attention` 并尽力应答（供 wakeup 升级，DS-DEV-317 消费）。

降级语义（设计 §4.7）：sessionNotFound → `retryable=False`（换下一适配器）；
启动失败 / EOF / 超时 / 协议解析失败 → `ok=False, retryable=True`。子进程一律收尸。

测试注入点：环境变量 `FT_ZCODE_APP_SERVER_CMD` 可整体替换服务命令（假服务脚本），
测试不依赖真实平台进程。
"""
from __future__ import annotations

import json
import os
import re
import select
import shlex
import shutil
import subprocess
import time
from pathlib import Path

import safeio

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult
from .zcode_cli import pointer_message

ADAPTER_TYPE = "zcode_app"

DEFAULT_TIMEOUT_S = 300
PROBE_TIMEOUT_S = 60
_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")

# 服务端反向请求：已知方法的合法应答（实测最小集，见交付件 §协议探明）
_SERVER_REQUEST_RESULTS: dict[str, dict] = {
    "session/requestRuntimePreferences": {"nativeSearchEnhancementsEnabled": False},
    "session/readReplyLanguage": {},
    "interaction/requestOfficialMcpAuthHeaders": {},
}
_APPROVAL_HINTS = ("permission", "approval", "approve", "needs_attention")
_ATTENTION_STATUSES = {"needs_attention", "needs-attention", "awaiting_approval",
                       "awaiting-approval", "waiting_approval", "waiting-approval"}
_ALIVE_STATUSES = {"idle", "running", "starting", "ready"}
_NOT_FOUND_HINTS = ("sessionnotfound", "session not found")


class _ProtocolError(Exception):
    """协议层错误：服务端 error 响应或 EOF/超时。"""

    def __init__(self, code, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}" if code is not None else message)


def _expand(value: str | None) -> str | None:
    if not isinstance(value, str):
        return None
    val = value.strip()
    if not val:
        return None
    m = _ENV_RE.match(val)
    if m:
        return os.environ.get(m.group(1), "").strip() or None
    return val


def _is_session_not_found(err: _ProtocolError) -> bool:
    low = err.message.lower()
    return any(h in low for h in _NOT_FOUND_HINTS)


class _AppServerClient:
    """最小 ZCode Protocol 客户端：一次连接内串行 request/response + 反向请求应答。"""

    def __init__(self, proc: subprocess.Popen, timeout: float) -> None:
        self._proc = proc
        self._timeout = timeout
        self._next_id = 0
        self._buf = b""
        self.needs_attention = False
        self.approval_method = ""

    # ---- 传输 -------------------------------------------------------------

    def _send(self, obj: dict) -> None:
        self._proc.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        self._proc.stdin.flush()

    def _read_message(self, deadline: float) -> dict:
        fd = self._proc.stdout.fileno()
        while True:
            while b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                text = line.decode("utf-8", "replace").strip()
                if not text:
                    continue
                try:
                    obj = json.loads(text)
                except json.JSONDecodeError:
                    continue  # 非协议行（平台日志）忽略
                if isinstance(obj, dict):
                    return obj
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise _ProtocolError(None, f"等待服务端响应超时（{self._timeout:.0f}s）")
            ready, _, _ = select.select([fd], [], [], min(remain, 0.5))
            if not ready:
                if self._proc.poll() is not None:
                    raise _ProtocolError(None, f"服务进程已退出（rc={self._proc.returncode}）")
                continue
            chunk = os.read(fd, 65536)
            if not chunk:
                raise _ProtocolError(None, "服务端 EOF（协议流关闭）")
            self._buf += chunk

    def _answer(self, msg: dict) -> None:
        method = str(msg.get("method") or "")
        if any(h in method.lower() for h in _APPROVAL_HINTS):
            self.needs_attention = True
            self.approval_method = method
        self._send({"id": msg.get("id"), "result": _SERVER_REQUEST_RESULTS.get(method, {})})

    def request(self, method: str, params: dict, timeout: float | None = None) -> dict:
        self._next_id += 1
        rid = self._next_id
        self._send({"id": rid, "method": method, "params": params})
        deadline = time.monotonic() + (timeout if timeout is not None else self._timeout)
        while True:
            msg = self._read_message(deadline)
            if "method" in msg and "id" in msg:  # 服务端反向请求 → 应答后继续等自己的响应
                self._answer(msg)
                continue
            if msg.get("id") != rid:
                continue  # 通知或无关响应
            if "error" in msg:
                err = msg.get("error") or {}
                raise _ProtocolError(err.get("code"), str(err.get("message") or ""))
            result = msg.get("result")
            return result if isinstance(result, dict) else {}


class ZcodeAppAdapter(ExceptionSafeAdapter):
    """app 会话通道：`zcode app-server` 子进程 + ZCode Protocol stdio。"""

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, binary: str | None = None,
                 timeout: int | float | None = None, cwd: str | Path | None = None,
                 command: list[str] | None = None) -> None:
        self._session = session
        self._binary = binary
        self._timeout = float(timeout if timeout is not None
                              else os.environ.get("FT_ZCODE_TIMEOUT_S", DEFAULT_TIMEOUT_S))
        self._cwd = Path(cwd) if cwd is not None else None
        raw = os.environ.get("FT_ZCODE_APP_SERVER_CMD", "").strip()
        self._command = command if command is not None else (
            shlex.split(raw) if raw else None)

    @property
    def cwd(self) -> Path:
        return self._cwd if self._cwd is not None else safeio.REPO_ROOT

    def _resolve_binary(self) -> str | None:
        for cand in (self._binary, os.environ.get("ZCODE_APP_BIN")):
            val = _expand(cand)
            if val:
                return val
        return shutil.which("zcode")

    def _server_command(self) -> list[str] | None:
        if self._command:
            return list(self._command)
        binary = self._resolve_binary()
        return [binary, "app-server"] if binary else None

    # ---- 子进程生命周期 ---------------------------------------------------

    def _start(self) -> subprocess.Popen:
        # stderr 丢弃：平台只往 stderr 打 node 告警；不读 PIPE 可避免长回合把管道写满
        return subprocess.Popen(self._server_command(), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd=str(self.cwd))

    @staticmethod
    def _shutdown(proc: subprocess.Popen) -> None:
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        try:
            if proc.stdout:
                proc.stdout.close()
        except OSError:
            pass

    # ---- 投递后存活窗口 ----------------------------------------------------

    # 投递后让 app-server 子进程存活的最短/最长时间（秒）。
    # `session/send` 内部起回合（executeTurn → sendInput(requireIdle=True)），回合
    # 跑完前进程不能死；但也不能无限等——长回合会被 cron 周期自然续投。
    HOLD_AFTER_DELIVERY_MIN = 3.0
    HOLD_AFTER_DELIVERY_MAX = 20.0

    def _hold_after_delivery(self, proc: subprocess.Popen,
                             client: "_AppServerClient") -> float:
        """投递后等一小段，让承载在子进程上的回合跑完；返回实际存活秒数。

        0 = 进程已自行退出（短提示词可能秒完），不阻塞。
        """
        if proc.poll() is not None:
            return 0.0
        start = time.monotonic()
        deadline = start + self.HOLD_AFTER_DELIVERY_MAX
        while time.monotonic() < deadline:
            remain = deadline - time.monotonic()
            try:
                msg = client._read_message(min(remain, 1.0))
            except _ProtocolError:
                if proc.poll() is not None:
                    break
                continue
            # 回合跑完了：状态回到 idle 或 turn 已结束，可以收尸。
            kind = msg.get("method", "")
            if kind in ("state.updated", "v4/telemetry/event"):
                params = msg.get("params", {})
                status = params.get("patch", {}).get("status") if kind == "state.updated" else None
                ev_kind = params.get("kind") if kind == "v4/telemetry/event" else None
                if status == "idle" or ev_kind in ("turn.completed", "turn.terminal"):
                    break
        return round(time.monotonic() - start, 2)

    # ---- 通道行为 ---------------------------------------------------------

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        if not self._session:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="无会话标识（loader 未解析出 session）→ 降级下一适配器",
                                  retryable=False)
        if not self._server_command():
            return DeliveryResult(ok=False, channel=self.name,
                                  detail="二进制不可用：yaml binary / ZCODE_APP_BIN / which 均未命中",
                                  retryable=False)
        try:
            proc = self._start()
        except OSError as exc:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"app-server 启动失败：{type(exc).__name__}: {exc}",
                                  retryable=False)
        client = _AppServerClient(proc, self._timeout)
        try:
            try:
                client.request("session/resume", {"sessionId": self._session})
            except _ProtocolError as exc:
                if _is_session_not_found(exc):
                    return DeliveryResult(ok=False, channel=self.name,
                                          detail=f"会话不存在（sessionNotFound）：{exc.message}",
                                          retryable=False)
                return DeliveryResult(ok=False, channel=self.name,
                                      detail=f"session/resume 失败：{exc}", retryable=True)
            try:
                res = client.request("session/send", {
                    "sessionId": self._session,
                    "content": pointer_message(task_id, pointer_path, stage)})
            except _ProtocolError as exc:
                if _is_session_not_found(exc):
                    return DeliveryResult(ok=False, channel=self.name,
                                          detail=f"会话不存在（sessionNotFound）：{exc.message}",
                                          retryable=False)
                return DeliveryResult(ok=False, channel=self.name,
                                      detail=f"session/send 失败：{exc}", retryable=True)
            if res.get("accepted"):
                detail = f"session/send accepted（stateRevision={res.get('stateRevision')}）"
                if client.needs_attention:
                    detail += f"；needs_attention: {client.approval_method}"
                # 回合承载在 app-server 子进程上（DS-DEV-334 实测：投递后立即 _shutdown =>
                # 新进程读该会话报 "Session is not active"；保持存活 => turn-started →
                # turn-completed → turn.terminal）。投递后让进程活一段，等它起完回合再收尸。
                kept = self._hold_after_delivery(proc, client)
                if kept:
                    detail += f"；投递后存活 {kept}s（回合已起）"
                return DeliveryResult(ok=True, channel=self.name, detail=detail)
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"未被受理：{json.dumps(res, ensure_ascii=False)[:200]}",
                                  retryable=True)
        finally:
            self._shutdown(proc)

    def _probe(self, role: str) -> ProbeResult:
        if not self._session:
            return ProbeResult(status="dead", detail="无会话标识")
        if not self._server_command():
            return ProbeResult(status="dead", detail="二进制不可用")
        try:
            proc = self._start()
        except OSError as exc:
            return ProbeResult(status="dead", detail=f"启动失败：{type(exc).__name__}: {exc}")
        client = _AppServerClient(proc, self._timeout)
        try:
            res = client.request("session/list", {},
                                 timeout=min(self._timeout, PROBE_TIMEOUT_S))
        except _ProtocolError as exc:
            if _is_session_not_found(exc):
                return ProbeResult(status="dead", detail=exc.message)
            return ProbeResult(status="unknown", detail=str(exc))
        finally:
            self._shutdown(proc)
        sessions = res.get("sessions") if isinstance(res.get("sessions"), list) else []
        entry = next((s for s in sessions
                      if isinstance(s, dict) and s.get("sessionId") == self._session), None)
        if entry is None:
            return ProbeResult(status="dead", detail="会话不在 session/list")
        status = str(entry.get("status") or "")
        if status.lower() in _ATTENTION_STATUSES or entry.get("pendingPermissions"):
            return ProbeResult(status="needs_attention", detail=status or "pendingPermissions")
        if status.lower() in _ALIVE_STATUSES:
            return ProbeResult(status="alive", detail=status)
        return ProbeResult(status="unknown", detail=f"未知会话状态 {status!r}")


ADAPTER_CLASS = ZcodeAppAdapter
