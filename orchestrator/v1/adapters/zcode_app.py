#!/usr/bin/env python3
"""orchestrator/v1 · adapters/zcode_app.py —— app 会话通道（DS-DEV-318 · M5，设计 §4.5/§4.9）

两种传输模式（DS-DEV-337 T4）：

1. **inline**（旧默认，测试基线）：每次投递启动 `zcode app-server` 子进程，stdio 上按
   **ZCode Protocol v1** 收发。投递后观察窗口 **只读不杀**——到上限仍无终态则返回
   `turn.pending`，**绝不 terminate 在途回合**（旧实现 20s 到点强杀导致「投而不醒」）。

2. **host**（推荐生产，per-role 常驻宿主）：`state/zcode_app/<role>/host.pid` 指向的
   detached 进程持有 app-server stdio；`deliver()` 经请求/响应文件投完即返回，
   **不 terminate**，回合由常驻宿主跑到完成。宿主空闲超时自收；回合终态写入
   `state/zcode_app/<role>/status.json`。

环境变量：
  FT_ZCODE_APP_SERVER_CMD  替换服务命令（假服务脚本，测试注入点）
  FT_ZCODE_MODE            inline | host | auto（缺省 auto=有 host 目录写权限则优先 host）
  FT_ZCODE_HOLD_S / FT_ZCODE_OBSERVE_S  inline 观察窗口秒
  FT_ZCODE_HOST_IDLE_S     host 空闲自杀秒（缺省 1800）

投递序列（实测）：
  `session/resume {sessionId}` → 载入既有会话（不存在返回 `-32004 Session not found`）
  `session/send {sessionId, content}` → `{accepted: true, sessionId, stateRevision}`

服务端会在请求处理期间反向发请求（`session/requestRuntimePreferences` 等），客户端必须应答，
否则服务端以 `ensureReady operationFailed` 收尾。本模块只应答已知的三类请求；命中
权限/审批类方法名时记 `needs_attention` 并尽力应答（供 wakeup 升级，DS-DEV-317 消费）。

降级语义（设计 §4.7）：sessionNotFound → `retryable=False`（换下一适配器）；
启动失败 / EOF / 超时 / 协议解析失败 → `ok=False, retryable=True`。
**子进程收尸只允许发生在：启动失败、协议错误、回合终态已确认、或宿主空闲自杀**——
未达终态的在途回合不得 terminate（§三-B R3 / T4）。
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import select
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import safeio

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult
from .zcode_cli import pointer_message

ADAPTER_TYPE = "zcode_app"

_ENV_RE = re.compile(r"\A\${([A-Za-z_][A-Za-z0-9_]*)}\Z")

DEFAULT_TIMEOUT_S = 300
PROBE_TIMEOUT_S = 60

# ---- per-role 常驻宿主（DS-DEV-337 T4：解耦执行宿主与 deliver()）----
# 旧缺陷：`deliver()` 同进程 spawn app-server，观察窗口到点 terminate → owner 断连 →
# 在途回合夭折（PM-1416 实测 17.7s / text=0）。宿主常驻后，投递进程写完请求即返回，
# 回合由 detached host 跑到完成；`turn.killed` 只在宿主确认回合真被打断时上报。
HOST_ROOT_REL = "state/zcode_app"
HOST_REQ = "req.jsonl"
HOST_RESP = "resp.jsonl"
HOST_PID = "host.pid"
HOST_LOG = "host.log"
DELIVER_LOG = "deliver.jsonl"   # 投递侧留痕（DS-DEV-342：自愈/判重不得静默）
HOST_STATUS = "status.json"
HOST_EVENTS = "events.jsonl"
HOST_IDLE_S = float(os.environ.get("FT_ZCODE_HOST_IDLE_S", "1800"))
HOST_START_WAIT_S = float(os.environ.get("FT_ZCODE_HOST_START_S", "8"))


def _env_mode() -> str:
    raw = (os.environ.get("FT_ZCODE_MODE") or "inline").strip().lower()
    return raw if raw in ("inline", "host", "auto") else "auto"


def _v1_root() -> Path:
    return Path(safeio.V1_ROOT)


def _role_dir(role: str) -> Path:
    return _v1_root() / HOST_ROOT_REL / (role or "default").replace("/", "_")


def _read_json_obj(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _append_jsonl(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()


def _log_delivery_event(kind: str, role: str, task_id: str, stage: str,
                        **fields) -> None:
    """投递侧留痕 → `state/zcode_app/deliver.jsonl`（DS-DEV-342）。

    -32010 自愈与幂等判命都必须可追证，不得静默；写失败仅忽略（留痕是旁路，
    绝不阻断投递主链路）。
    """
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind,
           "role": role or "default", "task_id": task_id, "stage": stage}
    for key, val in fields.items():
        rec[key] = val[:160] if isinstance(val, str) else val
    try:
        _append_jsonl(_v1_root() / HOST_ROOT_REL / DELIVER_LOG, rec)
    except OSError:
        pass


def _pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (TypeError, ValueError, OSError):
        return False


def _host_status(role: str) -> dict:
    """只读宿主状态；alive 由 pid 探活复核（stale pidfile 不误报活）。"""
    d = _role_dir(role)
    st = dict(_read_json_obj(d / HOST_STATUS))
    pid = st.get("pid")
    if not pid and (d / HOST_PID).is_file():
        try:
            pid = (d / HOST_PID).read_text(encoding="utf-8").strip()
        except OSError:
            pid = None
    alive = _pid_alive(pid)
    if not alive and (d / HOST_PID).is_file():
        # pidfile 可能比 status 更新（status 尚未写）
        try:
            alive = _pid_alive((d / HOST_PID).read_text(encoding="utf-8").strip())
        except OSError:
            alive = False
    st["alive"] = alive
    st["pid"] = pid
    st.setdefault("turn_state", "unknown")
    return st


def _ensure_host(role: str, session: str, binary: str | None,
                 cwd: str | None) -> bool:
    """确保 per-role detached 宿主存活；返回是否可用。

    单实例：同 role 已有活宿主且 session 一致 → 复用；session 变更 → 重启宿主。
    spawn 失败 → False（调用方按链式降级）。"""
    st = _host_status(role)
    if st.get("alive") and st.get("session") == session and st.get("ready"):
        return True
    if st.get("alive") and st.get("session") and st.get("session") != session:
        _host_shutdown(role, reason="session_rebind")
        st = _host_status(role)
    d = _role_dir(role)
    try:
        d.mkdir(parents=True, exist_ok=True)
        (d / HOST_REQ).touch(exist_ok=True)
        (d / HOST_RESP).touch(exist_ok=True)
        exe = sys.executable or "python3"
        # 修正：宿主必须以**包模块**方式启动（-m adapters.zcode_app）且 cwd=v1_root。
        # 原 [exe, str(script), "--host", ...] 按绝对路径跑脚本 → sys.path[0]=adapters/，
        # 既 `import safeio` 失败（safeio 在 v1_root），又 `from .base import` 相对导入失败，
        # 宿主进程秒退（DS-DEV-340 宿主启动断点之一）。
        cmd = [exe, "-m", "adapters.zcode_app", "--host", role, "--session", session,
               "--idle-s", str(HOST_IDLE_S)]
        if binary:
            cmd += ["--binary", binary]
        if cwd:
            cmd += ["--cwd", str(cwd)]
        log = open(d / HOST_LOG, "ab")
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                cwd=str(_v1_root()),
                env={**os.environ, "FT_ZCODE_HOST_CHILD": "1"},
            )
        finally:
            log.close()
        (d / HOST_PID).write_text(str(proc.pid), encoding="utf-8")
        _append_jsonl(d / HOST_EVENTS, {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": "host.spawn", "role": role, "pid": proc.pid,
            "session": session})
        t0 = time.monotonic()
        while time.monotonic() - t0 < HOST_START_WAIT_S:
            st = _host_status(role)
            if st.get("ready") and st.get("alive"):
                return True
            if proc.poll() is not None:
                _append_jsonl(d / HOST_EVENTS, {
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "event": "host.spawn_failed", "pid": proc.pid,
                    "returncode": proc.returncode})
                return False
            time.sleep(0.15)
        return bool(_host_status(role).get("alive"))
    except Exception:  # noqa: BLE001  宿主不可用不得拖垮推送面
        return False


def _host_shutdown(role: str, reason: str = "manual") -> None:
    """仅用于宿主**自身**空闲退出 / 会话重绑 / 测试收尾；不得在途回合强杀。"""
    d = _role_dir(role)
    st = _host_status(role)
    pid = st.get("pid")
    if pid and _pid_alive(pid):
        try:
            os.kill(int(pid), 15)  # SIGTERM：宿主自行收尸 app-server
        except OSError:
            pass
    _append_jsonl(d / HOST_EVENTS, {
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event": "host.shutdown", "role": role, "reason": reason, "pid": pid})


class _HostClient:
    """投递进程 ↔ 常驻宿主的文件 RPC（跨短生命周期 cron 进程仍可用）。"""

    def __init__(self, role: str, timeout: float = 10.0):
        self.role = role
        self.dir = _role_dir(role)
        self.timeout = timeout

    def call(self, op: str, **params) -> dict:
        seq = f"{int(time.time() * 1000)}-{os.getpid()}-{id(self) % 100000}"
        req = {"seq": seq, "op": op, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
               **params}
        try:
            _append_jsonl(self.dir / HOST_REQ, req)
        except OSError as e:
            return {"seq": seq, "ok": False, "error": f"host_req_write:{e}"}
        resp_path = self.dir / HOST_RESP
        t0 = time.monotonic()
        while time.monotonic() - t0 < self.timeout:
            try:
                with open(resp_path, encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except ValueError:
                            continue
                        if rec.get("seq") == seq:
                            return rec
            except OSError:
                pass
            if not _host_status(self.role).get("alive"):
                break
            time.sleep(0.06)
        return {"seq": seq, "ok": False, "error": "host_timeout_or_dead",
                "op": op}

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
_NOT_FOUND_HINTS = ("sessionnotfound", "session not found", "session_not_found")
_NOT_READY_HINTS = ("session runtime is not ready", "runtime is not ready")
RESUME_RETRY_MAX = 2
RESUME_BACKOFF_S = 0.5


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


def _is_session_runtime_not_ready(err: _ProtocolError) -> bool:
    """D9：`-32004 Session runtime is not ready` 属瞬时错误（与 not found 分治）。"""
    low = err.message.lower()
    return any(h in low for h in _NOT_READY_HINTS)


def _log_history_event(event: str, **fields) -> None:
    """D9 留痕 → `state/history.jsonl`（事件 app_resume_retry / app_session_rebuilt）。

    写失败仅忽略：留痕是旁路，不阻断投递主链路。
    """
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event}
    rec.update(fields)
    try:
        _append_jsonl(_v1_root() / "state" / "history.jsonl", rec)
    except OSError:
        pass


def _session_id_of(res) -> str:
    if not isinstance(res, dict):
        return ""
    inner = res.get("result") if isinstance(res.get("result"), dict) else res
    for key in ("sessionId", "session_id", "id"):
        val = inner.get(key) if isinstance(inner, dict) else None
        if isinstance(val, str) and val:
            return val
    return ""


def _rebuild_session(client, role: str, old_session: str | None, *,
                     cwd=None, task_id: str = "", stage: str = "") -> str:
    """D9：会话已销毁（Session not found）→ `session/new` 重建并绑定角色/工作区。"""
    params: dict = {"role": role or "default"}
    if cwd:
        params["cwd"] = str(cwd)
        params["workspacePath"] = str(cwd)
    res = client.request("session/new", params)
    new_sid = _session_id_of(res)
    if not new_sid:
        raise _ProtocolError(None, f"session/new 未返回 sessionId：{res}")
    _log_history_event("app_session_rebuilt", role=role or "default",
                       task_id=task_id, stage=stage,
                       old_session=old_session, new_session=new_sid,
                       cwd=str(cwd) if cwd else "")
    return new_sid


def _resume_with_heal(client, session_id: str, role: str, *, cwd=None,
                      task_id: str = "", stage: str = "", retries=None,
                      backoff=None, sleep=None) -> str:
    """D9：`-32004` 两类分治的有界自愈；返回生效的会话 id。

    - `Session runtime is not ready`（瞬时）→ `session/resume` 重试 + 短退避，最多 2 次；
      每次重试写 `state/history.jsonl` 事件 `app_resume_retry`；
    - `Session not found`（已销毁）→ `session/new` 重建（角色/工作区绑定）后重投一次，
      写事件 `app_session_rebuilt`；
    - 其余错误 / 重试耗尽 / 重建失败 → 原样上抛，由调用方返回
      `ok=False, retryable=True` 让 `deliver_chain` 降级下一适配器。
    """
    max_retries = RESUME_RETRY_MAX if retries is None else int(retries)
    wait_s = RESUME_BACKOFF_S if backoff is None else float(backoff)
    sleeper = time.sleep if sleep is None else sleep
    attempt = 0
    while True:
        try:
            client.request("session/resume", {"sessionId": session_id})
            return session_id
        except _ProtocolError as exc:
            if _is_session_not_found(exc):
                try:
                    new_sid = _rebuild_session(client, role, session_id, cwd=cwd,
                                               task_id=task_id, stage=stage)
                    client.request("session/resume", {"sessionId": new_sid})
                    return new_sid
                except _ProtocolError as exc2:
                    # 保留原始 not-found 语义：调用方据此判 retryable=True 并降级下一适配器
                    raise _ProtocolError(
                        exc.code, f"{exc.message}（重建会话失败：{exc2.message}）") from exc2
            if _is_session_runtime_not_ready(exc) and attempt < max_retries:
                attempt += 1
                _log_history_event("app_resume_retry", role=role or "default",
                                   task_id=task_id, stage=stage,
                                   session=session_id, attempt=attempt,
                                   error=exc.message)
                try:
                    sleeper(wait_s * attempt)
                except Exception:  # noqa: BLE001 退避失败不影响重试
                    pass
                continue
            raise


# ---- -32010 有界自愈（DS-DEV-342 缺陷①）-------------------------------------
_PROMPT_RUNNING_CODE = -32010
_PROMPT_RUNNING_HINTS = ("prompt is already running",
                         "already running for this session")


def _is_prompt_running(err: _ProtocolError) -> bool:
    """-32010（该会话已有 prompt 在跑）判定：错误码优先，消息串兜底。

    实测回包把码拼在 message 里（`-32010: A prompt is already running for this
    session`，见 state/zcode_app/dev/resp.jsonl），code 可能为 None，故两路都认。
    """
    if err.code == _PROMPT_RUNNING_CODE:
        return True
    low = (err.message or "").lower()
    return str(abs(_PROMPT_RUNNING_CODE)) in low and any(
        h in low for h in _PROMPT_RUNNING_HINTS)


def _send_with_32010_retry(client, session: str, content: str) -> tuple[dict, str]:
    """`session/send` + -32010 有界自愈（DS-DEV-342 缺陷①），返回 (响应 dict, 说明)。

    - 首发成功 → (响应, "")；
    - **非 -32010** 的 `_ProtocolError` 原样抛出 → 调用方既有分流不变
      （session_not_found → 永久不可重试；其余 → retryable=True 降级 fs_queue）；
    - -32010 → 恰好一次 `session/lifecycle/restart` 后**重投一次** `session/send`；
      成功 → (响应, note)；restart 或重投仍失败 → ({}, note) 由调用方降级。
    重试有界（restart ≤1、重投 ≤1）；失败只回 ok=False，**绝不伪造 accepted**，
    fail-closed 语义不变。
    """
    payload = {"sessionId": session, "content": content}
    try:
        return client.request("session/send", dict(payload)), ""
    except _ProtocolError as exc:
        if not _is_prompt_running(exc):
            raise
        note = f"-{_PROMPT_RUNNING_CODE}（prompt 在跑）→ restart 重投："
    try:
        client.request("session/lifecycle/restart", {"sessionId": session})
        resp = client.request("session/send", dict(payload))
        return resp, note + "成功"
    except (OSError, _ProtocolError, TimeoutError, ValueError) as exc2:
        return {}, note + f"仍失败：{type(exc2).__name__}: {exc2}"


# ---- 发送端幂等（DS-DEV-342 缺陷②）------------------------------------------
# 只落可持久的小状态文件 state/zcode_app/dedup.json：不写生产库、不碰分钟线库。
# 指纹 = (role, task_id, sha256(content))；仅在**投递成功**后记账，命中窗口内同指纹
# 直接返回 skipped_duplicate=True 且不再发 session/send。
DEDUP_REL_PATH = Path("state") / "zcode_app" / "dedup.json"
DEDUP_WINDOW_S_DEFAULT = 600.0          # 「最近成功投递」判重窗口（秒）
DEDUP_MAX_ENTRIES = 500                 # 状态文件条目上界，防无界增长


def _dedup_path() -> Path:
    return _v1_root() / DEDUP_REL_PATH


def _dedup_window_s() -> float:
    raw = os.environ.get("FT_ZCODE_DEDUP_S", "").strip()
    try:
        val = float(raw)
    except ValueError:
        return DEDUP_WINDOW_S_DEFAULT
    return val if val >= 0 else DEDUP_WINDOW_S_DEFAULT


def _dedup_key(role: str, task_id: str, content: str) -> str:
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    return f"{role or 'default'}|{task_id}|{digest}"


def _rec_at(rec: object) -> float:
    if not isinstance(rec, dict):
        return 0.0
    try:
        return float(rec.get("at") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _dedup_load() -> dict:
    """读指纹表；文件缺失/损坏 → 空表（读不到＝无历史，正常投递，不阻断）。"""
    try:
        obj = json.loads(_dedup_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    entries = obj.get("entries") if isinstance(obj, dict) else None
    return entries if isinstance(entries, dict) else {}


def _dedup_hit(role: str, task_id: str, content: str) -> dict | None:
    """窗口内命中相同 (role, task_id, sha256(content)) → 返回原记录，否则 None。"""
    rec = _dedup_load().get(_dedup_key(role, task_id, content))
    if not isinstance(rec, dict):
        return None
    if time.time() - _rec_at(rec) > _dedup_window_s():
        return None
    return rec


def _dedup_record(role: str, task_id: str, content: str, *, stage: str,
                  turn_state: str, via: str = "", detail: str = "") -> None:
    """成功投递后记指纹（顺带清过期项 + 条数上界）。写失败仅忽略——幂等是优化，
    绝不影响投递主链路（不变量 4）。"""
    key = _dedup_key(role, task_id, content)
    now = time.time()
    window = _dedup_window_s()
    entries = {k: v for k, v in _dedup_load().items() if now - _rec_at(v) <= window}
    entries[key] = {
        "at": now,
        "role": role or "default",
        "task_id": task_id,
        "stage": stage,
        "turn_state": turn_state,
        "via": via,
        "detail": (detail or "")[:120],
        "sha16": key.split("|")[-1][:16],
    }
    if len(entries) > DEDUP_MAX_ENTRIES:   # 有界：保留最新 DEDUP_MAX_ENTRIES 条
        entries = dict(sorted(entries.items(), key=lambda kv: _rec_at(kv[1]))
                       [-DEDUP_MAX_ENTRIES:])
    path = _dedup_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "entries": entries},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


class _AppServerClient:
    """ZCode Protocol 客户端：单读者分发架构（DS-DEV-340 root-cause fix）。

    本类自己维护一个后台读者线程（_reader_loop），它是进程 stdout fd 的**唯一**
    读者。request() 只发请求 + 等 Event，try_read() 只从通知队列取，两者都不
    碰 fd。旧实现里 request()/_read_message 与 pump/try_read 同时 os.read 同
    一个 fd，pump 抢走 session/send 的响应 → request() 等到 300s 超时 →
    host_timeout_or_dead。本实现按 id 分发：
      - result/error 响应 → _responses[id] + 唤醒等待的 request
      - 反向请求(method+id 无 result) → _answer 应答
      - 通知(phase/turn/approval) → 更新 needs_attention + 入队给 try_read
    两个路径（inline 的 ZcodeAppAdapter.deliver、host 的 _RoleHost）都依赖它，
    所以读者线程在 __init__ 里启动，不依赖 pump 是否存在。
    """

    def __init__(self, proc: subprocess.Popen, timeout: float) -> None:
        self._proc = proc
        self._timeout = timeout
        self._next_id = 0
        self._buf = b""                       # 仅 _reader_loop 线程访问
        self._send_lock = threading.Lock()    # stdin 串行写（request + _answer）
        self._resp_lock = threading.Lock()    # 保护 _pending/_responses/needs_attention/_notices
        self._pending: dict[int, threading.Event] = {}
        self._responses: dict[int, dict] = {}
        self._notices: "queue.Queue[dict]" = queue.Queue()
        self._reader_stop = threading.Event()
        self._reader_dead = None              # 进程退出原因（读者线程设，request 读）
        self._reader_thread = threading.Thread(target=self._reader_loop, name="zcode-reader",
                                               daemon=True)
        self._reader_thread.start()
        self.needs_attention = False
        self.approval_method = ""

    def close(self) -> None:
        """停止读者线程（宿主关闭时调用）。"""
        self._reader_stop.set()
        self._reader_thread.join(timeout=self._timeout)

    # ---- 传输 -------------------------------------------------------------

    def _send(self, obj: dict) -> None:
        with self._send_lock:
            self._proc.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
            self._proc.stdin.flush()

    def _answer(self, msg: dict) -> None:
        method = str(msg.get("method") or "")
        if any(h in method.lower() for h in _APPROVAL_HINTS):
            with self._resp_lock:
                self.needs_attention = True
                self.approval_method = method
        self._send({"id": msg.get("id"), "result": _SERVER_REQUEST_RESULTS.get(method, {})})

    def _note_notice(self, msg: dict) -> None:
        """通知里若含审批信号，置 needs_attention；然后入队给 try_read。"""
        m = str(msg.get("method") or "")
        _params = msg.get("params")
        if not isinstance(_params, dict):
            _params = {}
        _k0 = str(_params.get("kind") or "").lower()
        if (m and any(h in m.lower() for h in _APPROVAL_HINTS)) or _k0 == "approval":
            with self._resp_lock:
                self.needs_attention = True
                if m and not self.approval_method:
                    self.approval_method = m
        try:
            self._notices.put_nowait(msg)
        except Exception:  # noqa: BLE001 队列满则丢弃，不阻塞读者
            pass

    def _pop_line(self) -> dict | None:
        """从 _buf 取一条完整 JSON 行并解析；无完整行返回 None。"""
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
        return None

    def _reader_once(self, wait: float) -> dict | None:
        """唯一从 stdout fd 读数据的地方。仅 _reader_loop 线程调用。"""
        obj = self._pop_line()
        if obj is not None:
            return obj
        fd = self._proc.stdout.fileno() if self._proc.stdout else None
        if fd is None or self._proc.poll() is not None:
            return None   # 进程已退出：不再阻塞 fd，让 _reader_loop 自然终止
        if wait > 0:
            try:
                ready, _, _ = select.select([fd], [], [], min(wait, 0.05))
            except (OSError, ValueError):
                return None
            if not ready:
                if self._proc.poll() is not None:
                    return None  # 进程已退出：不再空等，让 request 走超时/短路
                return None
        try:
            chunk = os.read(fd, 65536)
        except OSError:
            return None
        if not chunk:
            return None
        self._buf += chunk
        return self._pop_line()

    def _reader_loop(self) -> None:
        """后台读者：按 id 分发协议消息。"""
        while not self._reader_stop.is_set():
            try:
                msg = self._reader_once(0.05)
            except Exception:  # noqa: BLE001
                break
            if msg is None:
                if self._proc.poll() is not None:
                    # 进程已退出：唤醒所有等待的请求，避免等满 timeout。
                    rc = self._proc.returncode
                    with self._resp_lock:
                        self._reader_dead = f"app-server 已退出 rc={rc}"
                        for ev in self._pending.values():
                            ev.set()
                    break
                continue
            mid = msg.get("id")
            has_result = ("result" in msg) or ("error" in msg)
            if has_result and mid is not None:
                with self._resp_lock:
                    if mid in self._pending:
                        self._responses[mid] = msg
                        self._pending[mid].set()
                continue
            if ("method" in msg) and (mid is not None) and not has_result:
                # 服务端反向请求 → 先应答；同时记审批信号
                try:
                    self._answer(msg)
                except Exception:  # noqa: BLE001
                    break
                continue
            # 通知：记审批信号 + 入队
            self._note_notice(msg)

    def try_read(self, timeout: float | None = 0.5) -> dict | None:
        """读一条通知；无通知返回 None（不抛超时）。"""
        t = 0.05 if timeout is None else max(0.0, float(timeout))
        try:
            return self._notices.get(timeout=t)
        except Exception:  # noqa: BLE001
            return None

    def request(self, method: str, params: dict, timeout: float | None = None) -> dict:
        """发请求并按 id 等读者分发的响应；不读 fd。"""
        with self._resp_lock:
            self._next_id += 1
            rid = self._next_id
            ev = threading.Event()
            self._pending[rid] = ev
        try:
            self._send({"id": rid, "method": method, "params": params})
        except Exception:
            with self._resp_lock:
                self._pending.pop(rid, None)
            raise
        deadline = time.monotonic() + (timeout if timeout is not None else self._timeout)
        msg = None
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise _ProtocolError(None, f"等待服务端响应超时（{self._timeout:.0f}s）")
            with self._resp_lock:
                if self._reader_dead is not None:
                    raise _ProtocolError(None, f"服务进程已退出（{self._reader_dead}）")
            ev.wait(timeout=min(remain, 0.2))  # 响应到达 set，或定期复查防丢信号
            with self._resp_lock:
                if rid in self._responses:
                    msg = self._responses.pop(rid)
                    break
        if "error" in msg:
            err = msg.get("error") or {}
            code = err.get("code") if isinstance(err, dict) else None
            message = (err.get("message") if isinstance(err, dict) else None) or str(err)
            raise _ProtocolError(code, str(message))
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

    # ---- 投递后回合观察（DS-DEV-337 T4，最高优先）----------------------------
    # 旧缺陷：`session/send` 返回 accepted 后仍守 ≤20s，到点 `finally: _shutdown`
    # → owner 断连 → 在途回合夭折（PM-1416 实测 dev 两回合 17.7s / text=0）。
    # 新语义：
    #   · 常驻宿主（`--host`）优先：deliver 投完即返回，回合由 detached 宿主跑完；
    #   · inline 观察窗口 **只读不杀**：pending 时保留进程，由自然退出/宿主确认收尾；
    #   · 仅 `turn.completed` / 已拿到 DONE 证据 / 已自行退出的进程才收尸；
    #   · 三态经 DeliveryResult.turn_state 上报；killed 由 wakeup 记 turn_killed，
    #     **不计 delivered**（§三-B R3 / §1.2 验收 P4）。
    # 常量名 HOLD_AFTER_DELIVERY_* 保留兼容旧测试；语义已改为「观察上限」而非强杀时限。
    HOLD_AFTER_DELIVERY_MIN = 3.0
    HOLD_AFTER_DELIVERY_MAX = 20.0
    OBSERVE_TURN_POLL_S = 0.2
    RECEIPT_DIR_REL = "state/receipts"
    RECEIPT_PREFIX = "DO" + "NE_"

    def _observe_after_delivery(self, proc: subprocess.Popen,
                                client: "_AppServerClient",
                                task_id: str) -> tuple[str, float, str, str]:
        """短观察回合终态/DONE/产出文本。返回 (turn_state, observed_s, detail, sha)。

        绝不在此函数内 terminate 未达终态的在途回合。"""
        cap = min(self.HOLD_AFTER_DELIVERY_MAX,
                  max(float(os.environ.get("FT_ZCODE_HOLD_S",
                                           self.HOLD_AFTER_DELIVERY_MIN)),
                      self.HOLD_AFTER_DELIVERY_MIN))
        if proc.poll() is not None:
            rc = proc.returncode
            if rc == 0:
                return "completed", 0.0, "app-server 已自然退出（rc=0）", ""
            return "killed", 0.0, f"app-server 已退出 rc={rc}，无在途回合可保", ""
        t0 = time.monotonic()
        texts: list[str] = []
        saw_completed = False
        saw_abort = False
        while time.monotonic() - t0 < cap:
            if proc.poll() is not None:
                break
            try:
                msg = client.try_read(timeout=min(self.OBSERVE_TURN_POLL_S,
                                                  max(cap - (time.monotonic() - t0), 0.01)))
            except _ProtocolError:
                break
            if msg is None:
                if self._done_landed(task_id):
                    saw_completed = True
                    break
                continue
            method = str(msg.get("method") or "")
            if method and any(h in method.lower() for h in _APPROVAL_HINTS):
                _obs = min(time.monotonic() - t0, cap)
                return ("needs_attention", _obs,
                        f"需人工审批：{method}（投递后存活 {_obs:.1f}s，回合待批）",
                        "")
            params = msg.get("params")
            if not isinstance(params, dict):
                params = {}
            # 兼容旧通知：approval 信号写在 params.kind / 顶层 method
            _m = str(msg.get("method") or params.get("method") or "").lower()
            _k0 = str(params.get("kind") or "").lower()
            if (_k0 == "approval" or _k0 == "needs_attention"
                    or any(h in _m for h in _APPROVAL_HINTS)):
                _obs = min(time.monotonic() - t0, cap)
                _meth = msg.get("method") or params.get("method") or _k0
                return ("needs_attention", _obs,
                        f"需人工审批：{_meth}（投递后存活 {_obs:.1f}s）",
                        "")
            phase = str(params.get("phase") or "").lower()
            kind = str(params.get("kind") or "").lower()
            if phase == "turn.completed":
                saw_completed = True
                break
            if phase in ("turn.failed", "turn.aborted", "turn.killed", "turn.error"):
                saw_abort = True
                break
            if kind == "agent_message":
                text = str(params.get("text") or "")
                if text.strip():
                    texts.append(text)
        observed = min(time.monotonic() - t0, cap)
        body = "\n".join(texts)
        sha = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16] if body else ""
        rc = proc.poll()
        done_ok = self._done_landed(task_id)
        if getattr(client, "needs_attention", False):
            meth = getattr(client, "approval_method", "") or "approval"
            return ("needs_attention", observed,
                    f"投递后存活 {observed:.1f}s，需人工审批：{meth}", sha)
        if saw_completed or done_ok:
            state = "completed"
            detail = f"投递后存活 {observed:.1f}s，回合终态已确认"
            if sha:
                detail += f"，output_sha={sha}"
        elif saw_abort:
            state = "killed"
            detail = f"投递后存活 {observed:.1f}s，协议报告回合中断"
            if sha:
                detail += f"；output_sha={sha}"
        elif rc is not None and rc != 0:
            state = "killed"
            detail = (f"投递后存活 {observed:.1f}s，app-server 非零退出 rc={rc}，"
                      "无 DONE → turn.killed，不计 delivered")
        elif rc is not None:
            state = "completed" if (body or done_ok or sha) else "pending"
            detail = (f"投递后存活 {observed:.1f}s，app-server 自然退出"
                      + ("，有产出" if body or sha else "，无产出证据"))
        else:
            state = "pending" if not body else "accepted"
            detail = (f"投递后存活 {observed:.1f}s（进程仍在，回合未达终态）"
                      "——**不 terminate**；执行确认以 DONE 为准（设计 §4.3）")
            if sha:
                detail += f"；output_sha={sha}"
        return state, observed, detail, sha

    def _done_landed(self, task_id: str) -> bool:
        """只读探活：本单 DONE 是否已落入 state/receipts/（命名漂移亦兼容）。"""
        d = _v1_root() / self.RECEIPT_DIR_REL
        if not d.is_dir():
            return False
        try:
            for p in d.iterdir():
                if p.is_file() and p.name.startswith(self.RECEIPT_PREFIX) and task_id in p.name:
                    return True
        except OSError:
            return False
        return False

    def _hold_after_delivery(self, proc: subprocess.Popen,
                             client: "_AppServerClient") -> float:
        """**兼容旧签名**：仅观察，不再强杀在途回合（R3）。新代码请用
        `_observe_after_delivery` 获取三态。"""
        if proc.poll() is not None:
            return 0.0
        start = time.monotonic()
        cap = min(self.HOLD_AFTER_DELIVERY_MAX,
                  max(float(os.environ.get("FT_ZCODE_HOLD_S",
                                           self.HOLD_AFTER_DELIVERY_MIN)),
                      self.HOLD_AFTER_DELIVERY_MIN))
        deadline = start + cap
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            try:
                msg = client.try_read(timeout=min(0.5,
                                                  max(deadline - time.monotonic(), 0.01)))
            except _ProtocolError:
                break
            if msg is None:
                continue
            params = msg.get("params")
            if not isinstance(params, dict):
                params = {}
            if params.get("kind") == "agent_message":
                break
        return min(time.monotonic() - start, cap)

    # ---- 常驻宿主投递 / inline 投递 ------------------------------------------

    def _deliver_via_host(self, role: str, task_id: str, pointer: str,
                          stage: str,
                          content: str = "") -> DeliveryResult | None:
        """经 per-role 常驻宿主投递。返回 None=宿主不可用且允许 inline 降级。

        `content` 由 `_deliver` 统一生成（幂等指纹与实际发送内容同源，DS-DEV-342）；
        传空串时宿主端自拼 pointer_message，行为与改前一致。
        投完即返回，**不在投递进程里 terminate app-server**。"""
        if not self._session:
            return None
        mode = _env_mode()
        if mode == "inline":
            return None
        role_key = (role or "default")
        if not _ensure_host(role_key, self._session,
                            self._binary, str(self.cwd) if self._cwd else None):
            if mode == "host":
                return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                      detail="常驻宿主不可用（FT_ZCODE_MODE=host）",
                                      retryable=True, turn_state="pending")
            return None
        client = _HostClient(role_key, timeout=min(self._timeout,
                                                   HOST_START_WAIT_S + 2.0))
        resp = client.call("deliver", task_id=task_id, pointer=pointer,
                           stage=stage, content=content)
        if resp.get("error"):
            err = str(resp.get("error"))
            if mode == "host":
                return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                      detail=f"宿主 RPC 失败：{err}",
                                      retryable=True, turn_state="killed")
            return None
        if resp.get("session_not_found") or resp.get("not_found"):
            # D9：重建后仍失败 → ok=False, retryable=True 让 deliver_chain 降级
            return DeliveryResult(
                ok=False, channel=ADAPTER_TYPE,
                detail=("会话不存在（sessionNotFound，重建后仍失败）："
                        + str(resp.get("detail") or "Session not found")),
                retryable=True, turn_state="killed")
        state = str(resp.get("state") or "accepted").lower()
        detail = str(resp.get("detail") or "")
        retry_note = str(resp.get("retry_note") or "")
        if retry_note:   # 缺陷① 自愈留痕：不可静默（宿主的 -32010 restart+重投）
            detail = f"{detail}；{retry_note}" if detail else retry_note
            _log_delivery_event("send_retry", role_key, task_id, stage,
                                via="host", note=retry_note)
        sha = str(resp.get("output_sha") or "")
        if state in ("completed", "done"):
            state = "completed"
            detail = f"host turn.completed；{detail}"
        elif state == "killed":
            # D9：禁止用 ok=True + killed 掩盖常驻失败 → 如实降级下一适配器
            state = "killed"
            detail = f"host turn.killed；{detail}"
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE, detail=detail,
                                  retryable=True, turn_state=state,
                                  output_sha=sha)
        elif state in ("pending", "accepted"):
            state = "accepted"
            detail = ("host accepted：回合由常驻宿主继续执行"
                      "（投完即返回，不 terminate）"
                      + (f"；{detail}" if detail else ""))
        else:
            state = "accepted"
        return DeliveryResult(ok=True, channel=ADAPTER_TYPE, detail=detail,
                              retryable=False if state == "completed" else True,
                              turn_state=state, output_sha=sha)

    def _deliver_inline(self, role: str, task_id: str, pointer: str,
                        stage: str, content: str = "") -> DeliveryResult:
        msg = content or pointer_message(task_id, pointer, stage)
        try:
            proc = self._start()
        except OSError as exc:
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                  detail=f"启动失败：{type(exc).__name__}: {exc}",
                                  retryable=True, turn_state="pending")
        client = _AppServerClient(proc, self._timeout)
        try:
            sid = _resume_with_heal(client, self._session, role,
                                    cwd=self._cwd, task_id=task_id, stage=stage)
            if sid != self._session:
                self._session = sid
            sent, retry_note = _send_with_32010_retry(client, sid, msg)
            if retry_note:   # 缺陷① 自愈留痕（inline 通道）
                _log_delivery_event("send_retry", role, task_id, stage,
                                    via="inline", note=retry_note)
            if not sent:     # restart+重投仍失败 → 如实降级，不伪造 accepted
                return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                      detail=retry_note, retryable=True,
                                      turn_state="pending")
            if sent.get("accepted") is not True:
                return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                      detail=f"send 未受理：{sent}", retryable=True,
                                      turn_state="pending")
            rev = sent.get("stateRevision")
            state, observed, detail, sha = self._observe_after_delivery(
                proc, client, task_id)
            if retry_note:   # 受理回执里带上自愈说明
                detail = f"{detail}；{retry_note}" if detail else retry_note
            if state == "needs_attention":
                self._shutdown(proc)
                return DeliveryResult(
                    ok=True, channel=ADAPTER_TYPE,
                    detail=(f"session/send accepted（stateRevision={rev}）；{detail}；"
                            "needs_attention"),
                    retryable=True, turn_state="needs_attention",
                    output_sha=sha)
            # 仅 completed / 已退出可安全收尸；pending/accepted **绝不** terminate
            if proc.poll() is not None or state == "completed":
                self._shutdown(proc)
            if state == "killed":
                # D9：禁止用 ok=True + killed 掩盖常驻失败 → 如实降级下一适配器
                return DeliveryResult(
                    ok=False, channel=ADAPTER_TYPE,
                    detail=(f"session/send accepted（stateRevision={rev}）；"
                            f"turn killed；{detail}"),
                    retryable=True, turn_state="killed", output_sha=sha)
            return DeliveryResult(
                ok=True, channel=ADAPTER_TYPE,
                detail=f"session/send accepted（stateRevision={rev}）；{detail}",
                retryable=state == "pending",
                turn_state=state, output_sha=sha)
        except _ProtocolError as exc:
            self._shutdown(proc)
            if _is_session_not_found(exc):
                return DeliveryResult(
                    ok=False, channel=ADAPTER_TYPE,
                    detail=f"会话不存在（sessionNotFound，重建后仍失败）：{exc.message}",
                    retryable=True, turn_state="killed")
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE, detail=str(exc),
                                  retryable=True, turn_state="pending")
        except Exception as exc:  # noqa: BLE001
            self._shutdown(proc)
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                  detail=f"{type(exc).__name__}: {exc}",
                                  retryable=True, turn_state="pending")
        finally:
            # 读者线程是本类自己维护的，用完必须停，否则随 proc 一起泄漏。
            client.close()

    def _deliver(self, role: str, task_id: str, pointer: str,
                 stage: str) -> DeliveryResult:
        """优先常驻宿主；失败/未启用则 inline 短观察（仍不杀在途回合）。"""
        if not self._session:
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                  detail="无会话标识（注册表/yaml 未绑定）",
                                  retryable=False)
        if not self._server_command():
            return DeliveryResult(ok=False, channel=ADAPTER_TYPE,
                                  detail="服务命令不可用（注入点/二进制缺失）",
                                  retryable=False)
        content = pointer_message(task_id, pointer, stage)
        hit = _dedup_hit(role, task_id, content)
        if hit is not None:   # 缺陷②：窗口内同内容已成功投过 → 判重，不再发 session/send
            _log_delivery_event("dedup_skip", role, task_id, stage,
                                sha16=str(hit.get("sha16") or ""),
                                first_via=str(hit.get("via") or ""),
                                first_state=str(hit.get("turn_state") or ""),
                                age_s=round(time.time() - _rec_at(hit), 1))
            return DeliveryResult(
                ok=True, channel=ADAPTER_TYPE, skipped_duplicate=True,
                detail=(f"命中最近成功投递指纹（sha16={hit.get('sha16')}，"
                        f"{int(time.time() - _rec_at(hit))}s 前经 "
                        f"{hit.get('via') or '?'} 投过，state="
                        f"{hit.get('turn_state') or '?'}）→ 不再发 session/send"))
        host = self._deliver_via_host(role, task_id, pointer, stage, content)
        res = host if host is not None else self._deliver_inline(
            role, task_id, pointer, stage, content)
        # 只给真实落地的成功记账：killed（回合被打断）与判重回执都不记，
        # 否则后续合法补投会被误抑制。
        if res.ok and not res.skipped_duplicate and res.turn_state != "killed":
            _dedup_record(role, task_id, content, stage=stage,
                          turn_state=res.turn_state,
                          via="host" if host is not None else "inline",
                          detail=res.detail)
        return res

    def host_alive_hint(self, role: str) -> tuple[str, str] | None:
        """T8 轻量探活：优先读常驻宿主 status；无宿主返回 None（让 loader 走 probe）。

        不 spawn 子进程，供 `load_chain(probe_alive=True)` 低成本剔除 dead。
        """
        role_key = (role or "default")
        st = _host_status(role_key)
        if not st.get("alive") and not (st.get("pid") and _pid_alive(st.get("pid"))):
            # 无活宿主：若曾写过 ready=False 且 app_alive=False → dead hint 仅在
            # 明确曾绑定会话时给出，否则 None 交给正式 probe
            if st.get("turn_state") == "killed" or st.get("detail"):
                return ("dead", str(st.get("detail") or "host dead"))
            return None
        turn = str(st.get("turn_state") or "unknown")
        if turn in ("killed",):
            return ("needs_attention", f"host alive turn.killed {st.get('detail') or ''}")
        return ("alive", f"host alive turn={turn}")

    def _probe(self, role: str) -> ProbeResult:
        if not self._session:
            return ProbeResult(status="dead", detail="无会话标识")
        if not self._server_command():
            return ProbeResult(status="dead", detail="二进制不可用")
        role_key = (role or "default")
        st = _host_status(role_key)
        if st.get("alive"):
            # 常驻宿主探活：活宿主优先 RPC，避免每次 probe 再起 app-server
            try:
                rpc = _HostClient(role_key, timeout=4.0).call("probe")
            except Exception as exc:  # noqa: BLE001
                return ProbeResult(status="unknown", detail=f"宿主 RPC 异常：{exc}")
            status = str(rpc.get("status") or "").lower()
            turn = str(rpc.get("turn_state") or st.get("turn_state") or "")
            if status in ("alive", "ready", "idle", "running", "completed"):
                return ProbeResult(status="alive",
                                   detail=f"host alive turn={turn}")
            if status == "needs_attention":
                return ProbeResult(status="needs_attention",
                                   detail=str(rpc.get("detail") or "host needs_attention"))
            if status == "dead":
                return ProbeResult(status="dead",
                                   detail=str(rpc.get("detail") or "host dead"))
            return ProbeResult(status="unknown",
                               detail=str(rpc.get("detail") or f"host status={status!r}"))
        # 无宿主：inline 只读探活（不投递、不杀回合）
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
                return ProbeResult(
                    status="dead",
                    detail=f"会话不存在（sessionNotFound）：{exc.message}")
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


# ===================================================================
# per-role 常驻宿主（DS-DEV-337 T4 执行面）
#   入口：python3 orchestrator/v1/adapters/zcode_app.py --host <role> --session <SID>
#   由 `_ensure_host` 以 start_new_session 拉起；投递进程经 req/resp.jsonl 短 RPC。
#   合法收尸仅限：空闲超时且**无在途 turn** / 宿主硬超时 / shutdown RPC 后无在途 /
#   app-server 已自然退出。**投完即返回，不 terminate 在途回合**（R3 / §三.4）。
# ===================================================================

class _RoleHost:
    """单 role 常驻 app-server 宿主 + 文件 RPC。"""

    def __init__(self, role: str, session: str, binary: str | None = None,
                 cwd: str | None = None, idle_s: float | None = None):
        self.role = role
        self.session = session
        self.binary = binary
        self.cwd = Path(cwd) if cwd else None
        self.idle_s = float(idle_s if idle_s is not None else HOST_IDLE_S)
        self.dir = _role_dir(role)
        self.seq_seen: set[str] = set()
        self.last_req = time.monotonic()
        self.turn_state = "idle"
        self.turn_detail = ""
        self.output_sha = ""
        self._adapter = ZcodeAppAdapter(session=session, binary=binary, cwd=self.cwd)
        self._proc: subprocess.Popen | None = None
        self._client: _AppServerClient | None = None
        self._lock = threading.Lock()
        self._pump_stop = threading.Event()

    # ---- app-server 生命周期 ----
    def _ensure_server(self) -> None:
        if self._proc is not None and self._proc.poll() is None and self._client:
            return
        if self._proc is not None and self._proc.poll() is None:
            self._client = _AppServerClient(self._proc, self._adapter._timeout)
            return
        self._proc = self._adapter._start()
        self._client = _AppServerClient(self._proc, self._adapter._timeout)
        self._write_status(ready=False)
        self._pump_stop.clear()
        threading.Thread(target=self._pump, daemon=True).start()
        try:
            # D9：-32004 两类分治（not ready 有界重试 / not found 重建会话后重投）
            self.session = _resume_with_heal(
                self._client, self.session, self.role, cwd=self.cwd,
                task_id="", stage="host")
            self._write_status(ready=True, turn_state="idle",
                               session=self.session)
        except _ProtocolError as exc:
            if _is_session_not_found(exc):
                self._write_status(ready=False, turn_state="killed",
                                   detail=f"resume sessionNotFound（重建失败）: {exc.message}")
                raise
            self._write_status(ready=False, turn_state="unknown", detail=str(exc))
            raise

    def _pump(self) -> None:
        """后台读协议通知：更新 turn 状态、采 agent_message 指纹。不主动杀进程。"""
        texts: list[str] = []
        while not self._pump_stop.is_set():
            if self._proc is None or not self._client:
                time.sleep(0.2)
                continue
            if self._proc.poll() is not None:
                rc = self._proc.returncode
                with self._lock:
                    if texts:
                        self.output_sha = hashlib.sha256(
                            "\n".join(texts).encode("utf-8")).hexdigest()[:16]
                    if rc not in (0, None) and self.turn_state in ("running", "idle"):
                        self.turn_state = "killed"
                        self.turn_detail = f"app-server exit rc={rc}"
                    elif self.turn_state == "running":
                        self.turn_state = "completed"
                        self.turn_detail = "app-server natural exit"
                    self._write_status_locked()
                break
            try:
                msg = self._client.try_read(timeout=0.3)
            except _ProtocolError as exc:
                with self._lock:
                    self.turn_state = "killed"
                    self.turn_detail = str(exc)
                    if texts:
                        self.output_sha = hashlib.sha256(
                            "\n".join(texts).encode("utf-8")).hexdigest()[:16]
                    self._write_status_locked()
                break
            if msg is None:
                continue
            params = msg.get("params")
            if not isinstance(params, dict):
                params = {}
            # 兼容旧通知：approval 信号写在 params.kind / 顶层 method
            _m = str(msg.get("method") or params.get("method") or "").lower()
            _k0 = str(params.get("kind") or "").lower()
            if (_k0 == "approval" or _k0 == "needs_attention"
                    or any(h in _m for h in _APPROVAL_HINTS)):
                # 审批信号由 try_read._note_notice 统一记录（needs_attention），
                # pump 只负责把通知写进 status.json 供 wakeup 巡检。
                self._note_notice(msg)
            phase = str(params.get("phase") or "").lower()
            kind = str(params.get("kind") or "").lower()
            with self._lock:
                if phase == "turn.started":
                    self.turn_state = "running"
                elif phase == "turn.completed":
                    self.turn_state = "completed"
                    self.turn_detail = "turn.completed"
                elif phase in ("turn.failed", "turn.aborted", "turn.killed",
                               "turn.error"):
                    self.turn_state = "killed"
                    self.turn_detail = f"protocol phase {phase}"
                if kind == "agent_message":
                    text = str(params.get("text") or "")
                    if text.strip():
                        texts.append(text)
                        self.output_sha = hashlib.sha256(
                            "\n".join(texts).encode("utf-8")).hexdigest()[:16]
                self._write_status_locked()

    def _write_status(self, **fields) -> None:
        with self._lock:
            self._write_status_locked(**fields)

    def _write_status_locked(self, **fields) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        app_alive = bool(self._proc) and self._proc.poll() is None
        ready = fields.get("ready")
        if ready is None:
            ready = bool(app_alive or self.turn_state == "completed")
        st = {
            "pid": os.getpid(),
            "role": self.role,
            "session": self.session,
            "ready": bool(ready),
            "turn_state": fields.get("turn_state", self.turn_state),
            "detail": fields.get("detail", self.turn_detail),
            "output_sha": fields.get("output_sha", self.output_sha),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "idle_s": round(time.monotonic() - self.last_req, 1),
            "app_alive": bool(app_alive),
        }
        try:
            tmp = self.dir / (HOST_STATUS + ".tmp")
            tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
            tmp.replace(self.dir / HOST_STATUS)
        except OSError:
            pass

    def _op_deliver(self, seq: str, rec: dict) -> dict:
        task_id = str(rec.get("task_id") or "")
        pointer = str(rec.get("pointer") or "")
        stage = str(rec.get("stage") or "")
        role = str(rec.get("role") or self.role)
        content = rec.get("content") or pointer_message(task_id, pointer, stage)
        try:
            self._ensure_server()
        except _ProtocolError as exc:
            if _is_session_not_found(exc):
                return {"seq": seq, "ok": False, "state": "killed",
                        "session_not_found": True, "detail": exc.message}
            return {"seq": seq, "ok": False, "state": "killed",
                    "detail": f"ensure_server: {exc}"}
        except Exception as exc:  # noqa: BLE001
            return {"seq": seq, "ok": False, "state": "killed",
                    "detail": f"ensure_server {type(exc).__name__}: {exc}"}
        try:
            sent, retry_note = _send_with_32010_retry(self._client, self.session,
                                                      content)
            if retry_note:   # 缺陷①：-32010 → 一次 restart + 一次重投，留痕不静默
                self.turn_detail = retry_note
            if not sent:
                return {"seq": seq, "ok": False, "state": "killed",
                        "detail": retry_note}
        except _ProtocolError as exc:
            if _is_session_not_found(exc):
                return {"seq": seq, "ok": False, "state": "killed",
                        "session_not_found": True, "detail": exc.message}
            return {"seq": seq, "ok": False, "state": "killed", "detail": str(exc)}
        if sent.get("accepted") is not True:
            return {"seq": seq, "ok": False, "state": "killed",
                    "detail": f"send 未受理：{sent}"}
        rev = sent.get("stateRevision")
        with self._lock:
            if self._adapter._done_landed(task_id):
                state = "completed"
                self.turn_state = "completed"
            elif self.turn_state == "killed":
                state = "killed"
            elif self.turn_state == "completed":
                state = "completed"
            else:
                self.turn_state = "running"
                state = "accepted"
            self._write_status_locked()
        return {"seq": seq, "ok": True, "state": state,
                "detail": f"host send accepted rev={rev}",
                "retry_note": retry_note,
                "output_sha": self.output_sha,
                "turn_state": self.turn_state}

    def handle_req(self, rec: dict) -> dict:
        seq = rec.get("seq") or ""
        op = str(rec.get("op") or "").lower()
        self.last_req = time.monotonic()
        try:
            if op == "deliver":
                return self._op_deliver(seq, rec)
            if op == "probe":
                alive = (self._proc is not None and self._proc.poll() is None) or \
                    self.turn_state in ("completed", "running", "idle")
                return {"seq": seq, "ok": True, "op": "probe",
                        "status": "alive" if alive else "dead",
                        "turn_state": self.turn_state,
                        "detail": self.turn_detail,
                        "output_sha": self.output_sha,
                        "pid": os.getpid(), "session": self.session}
            if op == "status":
                return {"seq": seq, "ok": True, "op": "status", "status": "alive",
                        "turn_state": self.turn_state, "detail": self.turn_detail,
                        "output_sha": self.output_sha, "pid": os.getpid(),
                        "session": self.session, "ready": True}
            if op == "shutdown":
                self._pump_stop.set()
                self._write_status(turn_state=self.turn_state, detail="shutdown rpc")
                if self._proc is not None and self._proc.poll() is None \
                        and self.turn_state != "running":
                    self._adapter._shutdown(self._proc)
                return {"seq": seq, "ok": True, "op": "shutdown",
                        "detail": "host exiting"}
            return {"seq": seq, "ok": False, "error": f"unknown op {op!r}"}
        except Exception as exc:  # noqa: BLE001
            return {"seq": seq, "ok": False,
                    "error": f"{type(exc).__name__}: {exc}", "op": op}

    def _process_req(self) -> int:
        p = self.dir / HOST_REQ
        if not p.is_file():
            return 0
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return 0
        n = 0
        for line in lines[-200:]:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            seq = rec.get("seq")
            if not seq or seq in self.seq_seen:
                continue
            self.seq_seen.add(seq)
            resp = self.handle_req(rec)
            _append_jsonl(self.dir / HOST_RESP, resp)
            n += 1
        if n and len(lines) > 400:
            try:
                tail = lines[-50:]
                p.write_text("\n".join(tail) + ("\n" if tail else ""),
                             encoding="utf-8")
                self.seq_seen.clear()
                for line in tail:
                    try:
                        s = json.loads(line).get("seq")
                        if s:
                            self.seq_seen.add(s)
                    except ValueError:
                        pass
            except OSError:
                pass
        return n

    def serve_forever(self) -> int:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / HOST_PID).write_text(str(os.getpid()), encoding="utf-8")
        (self.dir / HOST_REQ).touch(exist_ok=True)
        (self.dir / HOST_RESP).touch(exist_ok=True)
        _append_jsonl(self.dir / HOST_EVENTS, {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": "host.start", "role": self.role, "pid": os.getpid(),
            "session": self.session})
        self._write_status(ready=False, turn_state="idle")
        try:
            self._ensure_server()
        except Exception:  # noqa: BLE001  预热失败仍进服务循环（deliver 再试）
            pass
        last_tick = time.monotonic()
        inflight_start = time.monotonic()
        while True:
            self._process_req()
            now = time.monotonic()
            if now - last_tick > 5.0:
                last_tick = now
                self._write_status()
            if self.turn_state == "running":
                inflight_start = now
            idle = time.monotonic() - self.last_req
            in_flight = self.turn_state == "running"
            # 空闲自杀：**有在途 turn 时绝不因 idle 杀**
            if idle > self.idle_s and not in_flight:
                _append_jsonl(self.dir / HOST_EVENTS, {
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "event": "host.idle_exit", "role": self.role, "pid": os.getpid(),
                    "idle_s": round(idle, 1)})
                if self._proc is not None and self._proc.poll() is None:
                    self._adapter._shutdown(self._proc)
                self._pump_stop.set()
                return 0
            hard = max(self.idle_s * 12, 7200.0)
            if in_flight and (time.monotonic() - inflight_start) > hard:
                _append_jsonl(self.dir / HOST_EVENTS, {
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "event": "host.inflight_hard_timeout", "role": self.role,
                    "pid": os.getpid(), "inflight_s": round(
                        time.monotonic() - inflight_start, 1)})
                with self._lock:
                    self.turn_state = "killed"
                    self.turn_detail = "host in-flight hard timeout"
                    self._write_status_locked()
                if self._proc is not None:
                    self._adapter._shutdown(self._proc)
                self._pump_stop.set()
                return 0
            time.sleep(0.2)


def host_main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="zcode_app per-role host (DS-DEV-337 T4)")
    ap.add_argument("--host", required=True, help="role name")
    ap.add_argument("--session", required=True)
    ap.add_argument("--binary", default=None)
    ap.add_argument("--cwd", default=None)
    ap.add_argument("--idle-s", type=float, default=HOST_IDLE_S)
    a = ap.parse_args(argv)
    host = _RoleHost(a.host, a.session, binary=a.binary, cwd=a.cwd, idle_s=a.idle_s)
    return host.serve_forever()


ADAPTER_CLASS = ZcodeAppAdapter

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--host":
        # 修正：host_main 的 argparse 仍要求 --host，不能剥掉。
        # 原 host_main(sys.argv[2:]) 会把 --host 值当位置参数、--host 缺失
        # → 恒报 "required: --host"（DS-DEV-340 宿主启动断点之一）。
        sys.exit(host_main(sys.argv[1:]))
    print(__doc__)
    sys.exit(0)