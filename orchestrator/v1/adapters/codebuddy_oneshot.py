#!/usr/bin/env python3
"""orchestrator/v1 · adapters/codebuddy_oneshot.py —— CodeBuddy CLI 一次性投递通道（qa 灰度）

**为什么有本适配器（DS-DEV-727 · 顾问规格 CodeBuddy 唤醒通道灰度）**：
qa 链首插 `codebuddy_oneshot`，让 qa 唤醒走 CodeBuddy 无头 CLI —— 会话出现在
用户侧边栏（可观测），自定义模型 `custom-local:never-stuck` 走 magpie
永不卡住组、cost 0 不扣积分。与参考一次性通道（DS-DEV-337/352）
接口完全对齐：detached spawn、墙钟护栏、完成判据 = 角色落盘 DONE 回执、异常留痕与
`ExceptionSafeAdapter` 语义不变。本适配器只换「投递命令与二进制名」，不改唤醒主逻辑。

**命令固定（规格 §一.2，禁止擅自加参数）**：
    codebuddy -p <指针消息> -y --model custom-local:never-stuck --session-id <单号>-<attempt>

- `-p` 是 `--print`（无头输出旗标），prompt 为**位置参数**（指针消息，与参考通道的
  `--prompt` 内容一致：单号 + 任务单路径 + 阶段 + 一行指令，不变量 2 不变）。
- `--session-id` 用 `<单号>-<attempt>`（如 `DS-QA-157-1`），侧边栏可辨认；**提交前校验**
  须字母/数字开头（CLI 约束），非法值拒绝并留痕，不得把非法值交 CLI（反例 3）。

**binary 解析（沿用参考通道既有规则，反例 1/2）**：
yaml `binary: "${CODEBUDDY_BIN}"` → 环境变量 → `which codebuddy`。环境变量未定义时
`_expand` 返回 None，**不会把 `${CODEBUDDY_BIN}` 字面当路径**；全部未命中 → None →
`_spawn` 返回 `retryable=False`（链式降级，走既有失败语义），不静默假投递。

**每任务进程状态**：`state/codebuddy_oneshot/<tid>__<stage>.json`（独立命名空间，
与参考通道的 `state/oneshot/` 互不污染，符合「每适配器自有状态」风格）。

**墙钟护栏**：进程跑超 `FT_CODEBUDDY_ONESHOT_MAX_RUNTIME_S`（默认 7200s）仍无 DONE
→ killpg 终止 + 重 spawn（attempt+1，session-id 随之递增）→ 挂死经既有 backoff / max_wakes
升级暴露，不出现「永远 skipped_running 无人知晓」。

**完成判据（DS-DEV-352 D1 口径）**：只看 `(单号, 阶段)` 复合键回执——同单别的阶段回执
不算本阶段完成（fail-safe），与 `done_receipt.done_landed` 共用同一实现，不各写一套。
"""

from __future__ import annotations

def _qa_model():
    try:
        from adapters.model_resolve import qa_model
        from pathlib import Path
        return qa_model(Path(__file__).resolve().parents[2])
    except Exception:
        return "custom-local:never-stuck"

import calendar
import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

import safeio
import done_receipt

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult

ADAPTER_TYPE = "codebuddy_oneshot"

DEFAULT_MAX_RUNTIME_S = 7200.0  # 墙钟护栏：超时无 DONE → killpg

_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")
# session-id 须字母或数字开头（CodeBuddy CLI 约束；规格 §一.2、反例 3）
_SESSION_ID_RE = re.compile(r"\A[A-Za-z0-9]")


def _pointer_message(task_id: str, pointer_path: str, stage: str) -> str:
    """指针消息（不变量 2）：只有单号 / 任务单路径 / 阶段 / 一行指令，不含提示词与判据。

    与参考一次性通道的 `--prompt` 内容完全一致（平台无关，不依赖任何上层专名模块）。
    """
    return (f"【骨架投递】单号：{task_id}｜阶段：{stage}\n"
            f"任务单：{pointer_path}\n"
            "指令：请阅读任务单后执行。")


def _expand(value: str | None) -> str | None:
    """展开 ${ENV}；未定义返回 None（绝不返回字面 ${...}，反例 1）。"""
    if not isinstance(value, str):
        return None
    val = value.strip()
    if not val:
        return None
    m = _ENV_RE.match(val)
    if m:
        return os.environ.get(m.group(1), "").strip() or None
    return val


def _v1_root() -> Path:
    return Path(safeio.V1_ROOT)


def _oneshot_dir() -> Path:
    return _v1_root() / "state" / "codebuddy_oneshot"


def _state_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.json"


def _log_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.log"


def _resp_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.resp.md"


def _extract_response(text: str) -> str:
    """从 CLI 输出里抽最后一段 JSON（CodeBuddy --print 输出含 response 字段）原文。"""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("response"), str):
            return obj["response"]
    return text


def _pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return False
    try:
        with open(f"/proc/{pid}/stat", "r", encoding="utf-8") as f:
            parts = f.read().split()
        if len(parts) > 2 and parts[2] == "Z":
            return False
    except (OSError, IndexError):
        pass
    return True


def _killpg(pid: int, wait: bool = True) -> None:
    """终止整个进程组（start_new_session 的子进程树）。幂等。"""
    if not pid or pid <= 0:
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            return
        except OSError:
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, OSError):
                return
        if wait:
            time.sleep(0.1)


def finalize_response(task_id: str, stage: str, *, max_bytes: int = 4096) -> Path | None:
    """D5（C-6）：会话结束后把 response 摘要（前 4KB）落盘作诊断留痕（幂等）。

    只作诊断留痕：不进流转区、不替代交付件、不参与收取判定。写失败不阻断投递。
    """
    try:
        rp = _resp_path(task_id, stage)
        if rp.exists() and rp.stat().st_size > 0:
            return None
        lp = _log_path(task_id, stage)
        if not lp.is_file() or lp.stat().st_size == 0:
            return None
        text = _extract_response(lp.read_text(encoding="utf-8", errors="replace"))
        head = text[:max_bytes]
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(
            f"# CodeBuddy response 摘要（DS-DEV-727 诊断留痕，不参与收取判定）\n\n"
            f"- task_id: {task_id}\n- stage: {stage}\n"
            f"- source_log: {lp.name}\n- 截取: 前 {max_bytes} 字节\n\n{head}\n",
            encoding="utf-8")
        return rp
    except OSError:
        return None


def _valid_session_id(session_id: str) -> bool:
    """session-id 合法性：须字母或数字开头（CodeBuddy CLI 约束）。"""
    return bool(session_id) and bool(_SESSION_ID_RE.match(session_id))


class CodebuddyOneshotAdapter(ExceptionSafeAdapter):
    """一次性（非 resume）CodeBuddy CLI 投递：detached 子进程 + 每任务 pid 状态 + 存活/墙钟守卫。"""

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, binary: str | None = None,
                 mode: str | None = None, max_runtime_s: float | None = None,
                 cwd: str | None = None, command: list[str] | None = None) -> None:
        # session 刻意忽略：一次性 = 永不 --resume（每次投递新会话）。
        self._session = None
        self._binary = binary
        self._mode = (mode or "guarded").strip() or "guarded"
        self._max_runtime_s = float(max_runtime_s if max_runtime_s is not None else
                                    os.environ.get("FT_CODEBUDDY_ONESHOT_MAX_RUNTIME_S",
                                                   DEFAULT_MAX_RUNTIME_S))
        self._cwd = Path(cwd) if cwd is not None else None
        self._command = list(command) if command else None

    @property
    def cwd(self) -> Path:
        return self._cwd if self._cwd is not None else safeio.REPO_ROOT

    def _resolve_binary(self) -> str | None:
        if self._command:
            return None  # 测试注入模式：直接用 command
        # DS-TEST-5 事故修复（沿用参考一次性通道）：显式指名的**字面** binary 为权威——
        # 缺失即判定永久失败（None → _spawn 返回 retryable=False 链式降级），禁止回落
        # $CODEBUDDY_BIN / which 绕过显式指名；仅 ${ENV} 形式走环境解析。
        raw = str(self._binary) if isinstance(self._binary, str) else ""
        if raw and not _ENV_RE.match(raw):
            return raw if (Path(raw).is_file() and os.access(raw, os.X_OK)) else None
        for cand in (_expand(self._binary), os.environ.get("CODEBUDDY_BIN", "").strip() or None,
                     shutil.which("codebuddy")):
            if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
                return cand
        return None

    def _base_command(self) -> list[str] | None:
        if self._command:
            return list(self._command)
        binary = self._resolve_binary()
        return [binary] if binary else None

    def _next_session_id(self, task_id: str, stage: str) -> str:
        """session-id = <单号>-<attempt>；attempt 取当前状态计数 +1（首投 1）。"""
        st = self._read_state(task_id, stage) or {}
        attempt = int(st.get("attempt") or 0) + 1
        return f"{task_id}-{attempt}"

    # ---- 每任务进程状态（state/codebuddy_oneshot/，独立命名空间）----
    def _read_state(self, task_id: str, stage: str) -> dict | None:
        try:
            with open(_state_path(task_id, stage), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except (FileNotFoundError, ValueError, OSError):
            return None

    def _write_state(self, task_id: str, stage: str, data: dict) -> None:
        try:
            _oneshot_dir().mkdir(parents=True, exist_ok=True)
            with open(_state_path(task_id, stage), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except OSError:
            pass  # 状态写失败不阻断投递（下一轮按无状态重 spawn）

    def _remove_state(self, task_id: str, stage: str) -> None:
        try:
            _state_path(task_id, stage).unlink(missing_ok=True)
        except OSError:
            pass

    def _finalize_response(self, task_id: str, stage: str, *, max_bytes: int = 4096) -> Path | None:
        return finalize_response(task_id, stage, max_bytes=max_bytes)

    def _spawn(self, role: str, task_id: str, pointer_path: str,
               stage: str) -> DeliveryResult | None:
        base = self._base_command()
        if not base:
            return DeliveryResult(ok=False, channel=self.name, retryable=False,
                                  detail="二进制不可用：yaml binary / CODEBUDDY_BIN / which 均未命中")
        session_id = self._next_session_id(task_id, stage)
        if not _valid_session_id(session_id):
            # 反例 3：非法 session-id（非字母/数字开头）→ 提交前拒绝，不交 CLI。
            return DeliveryResult(ok=False, channel=self.name, retryable=False,
                                  detail=f"session-id 非法（须字母/数字开头）：{session_id!r}")
        logp = _log_path(task_id, stage)
        try:
            logp.parent.mkdir(parents=True, exist_ok=True)
            logfh = open(logp, "ab", buffering=0)
        except OSError as e:
            return DeliveryResult(ok=False, channel=self.name, retryable=True,
                                  detail=f"无法打开一次性进程日志 {logp.name}: {e}")
        # 命令固定（规格 §一.2）：-p 为 --print 旗标，prompt 为位置参数（指针消息）。
        argv = base + ["-p", _pointer_message(task_id, pointer_path, stage),
                       "-y", "--model", _qa_model(),
                       "--session-id", session_id]
        try:
            proc = subprocess.Popen(argv, stdout=logfh, stderr=subprocess.STDOUT,
                                    cwd=str(self.cwd), start_new_session=True,
                                    env=os.environ.copy())
        except OSError as e:
            try:
                logfh.close()
            except OSError:
                pass
            return DeliveryResult(ok=False, channel=self.name, retryable=True,
                                  detail=f"一次性 spawn 失败: {e}")
        try:
            logfh.close()
        except OSError:
            pass
        st = self._read_state(task_id, stage) or {}
        attempt = int(st.get("attempt") or 0) + 1
        self._write_state(task_id, stage, {
            "pid": proc.pid, "role": role, "task_id": task_id, "stage": stage,
            "attempt": attempt,
            "spawned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "session_id": session_id,
            "log": str(logp), "mode": self._mode,
        })
        return DeliveryResult(ok=True, channel=self.name, turn_state="accepted",
                              detail=(f"已 spawn CodeBuddy 一次性进程 pid={proc.pid}"
                                      f"（session-id={session_id}；log={logp.name}）"))

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        # 1) 本阶段 DONE 已落盘 → 完成；顺手清掉进程状态（进程必然已退出或即将退出）。
        #    DS-DEV-352 D1：只看 (单号, 阶段) 复合键的回执——同单别的阶段回执不算。
        done_obs: list[str] = []
        done_res = done_receipt.stage_events(task_id, stage, role,
                                             root=_v1_root(), observations=done_obs)
        if done_res["done"]:
            self._remove_state(task_id, stage)
            self._finalize_response(task_id, stage)
            return DeliveryResult(ok=True, channel=self.name, turn_state="completed",
                                  skipped_duplicate=True,
                                  detail="DONE 已落盘，无需重投（一次性）")
        # 1-a) 同一 task_id 别阶段回执在案（只告警，不当作本阶段完成）→ 继续走存活/墙钟/
        #      spawn 判定；同时在结果里带 warnings 便于 wakeup 留痕（可观测日志）。
        other_stage = done_receipt.other_stage_hits(task_id, stage, role,
                                                    root=_v1_root())
        if other_stage:
            done_obs.append(
                f"{task_id}: 阶段 {stage} 未见回执，但同单其它阶段回执在案 "
                f"→ {', '.join(other_stage)}（按未完成处理，值得重投）")
        st = self._read_state(task_id, stage)
        pid = int(st.get("pid") or 0) if st else 0
        alive = _pid_alive(pid)
        if alive:
            age_s = 0.0
            try:
                epoch = calendar.timegm(time.strptime(
                    str(st.get("spawned_at")), "%Y-%m-%dT%H:%M:%SZ"))
                age_s = max(0.0, time.time() - epoch)
            except (ValueError, TypeError, OSError):
                age_s = 0.0
            if age_s <= self._max_runtime_s:
                # 2) 存活且未超墙钟 → 不重复 spawn（skipped_duplicate：wakeup 不计 n 不升级）
                return DeliveryResult(ok=True, channel=self.name,
                                      turn_state="pending",
                                      skipped_duplicate=True,
                                      detail=(f"CodeBuddy 进程 pid={pid} 仍在跑"
                                              f"（已跑 {int(age_s)}s < 上限 {int(self._max_runtime_s)}s）"
                                              f"→ 不重复 spawn"))
            # 3) 超墙钟无 DONE → killpg + 重 spawn（计 n，走既有 backoff / max_wakes 升级）
            _killpg(pid)
            self._remove_state(task_id, stage)
            res = self._spawn(role, task_id, pointer_path, stage)
            if res is not None and res.ok:
                res.detail = f"超墙钟 {int(self._max_runtime_s)}s 无 DONE → 已 killpg 旧进程 pid={pid} 并重投：{res.detail}"
            return res or DeliveryResult(ok=False, channel=self.name, retryable=True,
                                         detail="墙钟超时后重 spawn 失败")
        # 4) 无状态 / 进程已死 → 视同可重投（DONE 判据未满足）
        self._finalize_response(task_id, stage)
        return self._note_obs(
            self._spawn(role, task_id, pointer_path, stage) or DeliveryResult(
                ok=False, channel=self.name, retryable=True, detail="一次性 spawn 未执行"),
            done_obs)

    @staticmethod
    def _note_obs(res: DeliveryResult | None, obs: list[str]) -> DeliveryResult:
        """把可观测日志串进 detail（A3：无法归属阶段的告警必须可观测、不得静默）。"""
        if res is not None and obs:
            return DeliveryResult(ok=res.ok, channel=res.channel,
                                  detail=f"{res.detail}；观测：{'；'.join(obs)}",
                                  retryable=res.retryable, turn_state=res.turn_state,
                                  skipped_duplicate=res.skipped_duplicate)
        return res if res is not None else DeliveryResult(
            ok=False, channel="", retryable=True, detail="无结果")

    def _probe(self, role: str) -> ProbeResult:
        if not self._base_command():
            return ProbeResult(status="dead", detail="二进制不可用（一次性）")
        return ProbeResult(status="alive",
                           detail="CodeBuddy 一次性通道就绪（无常驻进程可探；投递即 spawn，完成判据=DONE）")


# loader 按同名模块动态导入并取 `ADAPTER_CLASS`（DS-DEV-318 起约定）
ADAPTER_CLASS = CodebuddyOneshotAdapter


def oneshot_state(task_id: str, stage: str) -> dict | None:
    """读 (task_id, stage) 的一次性进程状态（pid/spawned_at/log）。"""
    return CodebuddyOneshotAdapter()._read_state(task_id, stage)


def oneshot_pid_alive(task_id: str, stage: str) -> bool:
    """该 (task_id, stage) 的进程是否仍存活（DONE 已落 → 视为不存活）。"""
    st = oneshot_state(task_id, stage)
    return bool(st) and _pid_alive(int(st.get("pid") or 0))
