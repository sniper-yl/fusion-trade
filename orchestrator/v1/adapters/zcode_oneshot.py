#!/usr/bin/env python3
"""orchestrator/v1 · adapters/zcode_oneshot.py —— 一次性（非常驻）CLI 投递通道

**为什么有本适配器（PM-1463 架构落地 · 方案 A）**：
现主链 `zcode_app` 是 per-role **常驻宿主**（`_RoleHost` 长驻进程 + 常驻会话运行时）。
常驻会话运行时会被供应商服务端 `resident_deactivated`（-32004）静默杀掉——宿主进程虽活，
但底层会话运行时已死，后续投递全 `turn_killed`，需人工 `host_respawn`（DS-DE-296 实测）。
一次性模式 = **非 resume、无持久会话**：每次 deliver 新起一个
`<bin> --prompt <指针> --cwd <repo>` 子进程，该子进程即「角色会话」，跑完（角色写 DONE）
后进程自然退出。没有常驻运行时，从根上消除 `resident_deactivated` / `-32004` / `turn_killed`。

**关键语义（与 DS-DEV-343 完成契约对齐）**：
  - deliver **detached**（Popen + start_new_session）不阻塞 wakeup：真实任务 1–2h，
    阻塞式会卡死 cron（advance_cron.sh 的 wakeup 无 timeout）。
  - **完成判据 = DONE 文件落盘**（343 契约），不是进程退出码。
  - **进程存活守卫**：同一 (task_id, stage) 已有存活进程 → 不重复 spawn
    （`skipped_duplicate=True`，wakeup 不计 n、不升级）——否则长任务会被退避重投
    spawn 出第二进程、并把 n 推到 max_wakes 假升级。
  - **墙钟护栏**：进程跑超 `FT_ZCODE_ONESHOT_MAX_RUNTIME_S`（默认 7200s）仍无 DONE
    → killpg 终止 + 重 spawn（计 n）→ 挂死进程经既有 backoff / max_wakes 升级暴露，
    不出现「永远 skipped_running 无人知晓」。
  - 进程死了但无 DONE → 视同可重 spawn（走既有 backoff / 升级）。

**turn_state（DS-DEV-337 T4 既有语义）**：spawn→`accepted`；DONE 已落→`completed`。
`skipped_duplicate=True` = 本轮**未发新投递**（进程在跑 / DONE 已在），wakeup 不计 n。

平台无关约束（纲领 03 §八）：本模块不含具体上层平台绝对路径；可执行文件经
`FT_ZCODE_CLI_CMD`（测试注入）/ `ZCODE_BIN`（运行环境）解析，与 zcode_cli 同源。
"""
from __future__ import annotations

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
from .zcode_cli import pointer_message

ADAPTER_TYPE = "zcode_oneshot"

# 一次性会话权限模式：guarded（与现有常驻会话一致；headless 下实测不挂起、自动放行读写，
# PM-1463 实测：guarded + --prompt 创建文件/跑 Bash 均成功 exit 0）。
# 可经 yaml `mode` 覆盖（如 yolo）。默认 guarded。
DEFAULT_MODE = "guarded"
DEFAULT_MAX_RUNTIME_S = 7200.0  # 墙钟护栏：超时无 DONE → killpg + 重 spawn（计 n）
PROBE_TIMEOUT_S = 30

_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")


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


def _v1_root() -> Path:
    return Path(safeio.V1_ROOT)


def _oneshot_dir() -> Path:
    return _v1_root() / "state" / "oneshot"


def _state_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.json"


def _log_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.log"


def _resp_path(task_id: str, stage: str) -> Path:
    return _oneshot_dir() / f"{task_id}__{stage}.resp.md"


def _extract_response(text: str) -> str:
    """取 `--json` 的 response；末行是 JSON 时用其 response 字段，否则退回原文。"""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        r = obj.get("response")
        if isinstance(r, str) and r.strip():
            return r
    return text


def _done_exists(task_id: str, role: str | None,
                 stage: str | None = None) -> bool:
    """DONE 是否已落盘（receipts 收取目录 + 角色会话目录双路径）且**属于当前阶段**。

    DS-DEV-352 D1 根治：判据键 = `(单号, 阶段)` 复合键，与 `wakeup._done_landed` 共用
    同一实现 `done_receipt.done_landed`（口径不得各写一套）。旧「只看单号」实现已删除：
    同单 dev 阶段回执会让 test / pm-review 阶段被判 completed（静默假成功，DS-DEV-351
    实测 5 次 skipped_duplicate、QA 从未被唤起）。
    `stage` 缺省时按无阶段处理 → 判未完成（fail-safe）。"""
    return done_receipt.done_landed(task_id, stage, role, root=_v1_root())


def _pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # 存在但非本用户（罕见）
    except (OSError, ValueError):
        return False
    # 关键：Popen 对象 spawn 后在 deliver 返回时即丢失，不会被 wait，
    # 留下僵尸（Z）。os.kill(pid,0) 对僵尸也返回 True，必须按 /proc/<pid>/stat
    # 第 3 字段排除僵尸，否则长任务会被误判「进程仍在跑」→ 永远 skipped、
    # 不再重投（PM-1463 单测实测抓出）。
    try:
        with open(f"/proc/{pid}/stat", "r", encoding="utf-8") as f:
            parts = f.read().split()
        if len(parts) > 2 and parts[2] == "Z":
            return False
    except (OSError, IndexError):
        # /proc 不可读（非 Linux）或进程已消失：保守按 os.kill 结果
        pass
    return True


def _killpg(pid: int) -> None:
    """终止整个进程组（start_new_session 的子进程是组长）。TERM → 1s → KILL。"""
    for sig, wait in ((signal.SIGTERM, 1.0), (signal.SIGKILL, 0.0)):
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, OSError):
                return
        if wait:
            deadline = time.time() + wait
            while time.time() < deadline:
                if not _pid_alive(pid):
                    return
                time.sleep(0.1)


def finalize_response(task_id: str, stage: str, *, max_bytes: int = 4096) -> Path | None:
    """D5（C-6）：会话结束后把 response 摘要（前 4KB）落 `state/oneshot/<tid>__<stage>.resp.md`。

    只作**诊断留痕**：不进流转区、不替代交付件、不参与收取判定。幂等：已存在非空文件
    不重写（日志已写全的路径不重复）。写失败不阻断投递。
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
            f"# oneshot response 诊断留痕 · {task_id} · stage={stage}\n\n"
            f"- task_id: {task_id}\n- stage: {stage}\n"
            f"- source_log: {lp.name}\n- 截取: 前 {max_bytes} 字节\n\n{head}\n",
            encoding="utf-8")
        return rp
    except OSError:
        return None


class ZcodeOneshotAdapter(ExceptionSafeAdapter):
    """一次性（非 resume）CLI 投递：detached 子进程 + 每任务 pid 状态 + 存活/墙钟守卫。"""

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, binary: str | None = None,
                 mode: str | None = None, max_runtime_s: int | float | None = None,
                 cwd: str | Path | None = None, command: list[str] | None = None) -> None:
        # session 刻意忽略：一次性 = 永不 --resume（每次投递新会话）。
        self._session = None
        self._binary = binary
        self._mode = (mode or os.environ.get("FT_ZCODE_ONESHOT_MODE", DEFAULT_MODE)).strip() or DEFAULT_MODE
        self._max_runtime_s = float(max_runtime_s if max_runtime_s is not None else
                                    os.environ.get("FT_ZCODE_ONESHOT_MAX_RUNTIME_S",
                                                   DEFAULT_MAX_RUNTIME_S))
        self._cwd = Path(cwd) if cwd is not None else None
        # 测试注入点：整体替换命令行（假 CLI 脚本，不依赖真实平台进程），与 zcode_cli 同款。
        raw = os.environ.get("FT_ZCODE_CLI_CMD", "")
        self._command = command if command is not None else (
            [p for p in raw.split("\x1f") if p] if raw else None)

    @property
    def cwd(self) -> Path:
        return self._cwd if self._cwd is not None else safeio.REPO_ROOT

    def _resolve_binary(self) -> str | None:
        if self._command:
            return None  # 测试注入模式：直接用 command
        # DS-TEST-5 事故修复：显式指名的**字面** binary 为权威——缺失即判定
        # 永久失败（None → _spawn 返回 retryable=False 链式降级），禁止回落
        # $ZCODE_BIN / which("zcode")，否则「指名不存在路径」的用例会静默
        # 拉起真实会话（test_t5 曾因此真 spawn）。${ENV} 占位（生产 yaml
        # 写法 binary: "${ZCODE_BIN}"）与未指名仍走原解析链，生产不受影响。
        raw = self._binary.strip() if isinstance(self._binary, str) else ""
        if raw and not _ENV_RE.match(raw):
            return raw if (Path(raw).is_file() and os.access(raw, os.X_OK)) else None
        for cand in (_expand(self._binary), os.environ.get("ZCODE_BIN", "").strip() or None,
                     shutil.which("zcode")):
            if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
                return cand
        return None

    def _base_command(self) -> list[str] | None:
        if self._command:
            return list(self._command)
        binary = self._resolve_binary()
        return [binary] if binary else None

    # ---- 每任务进程状态（state/oneshot/，与 zcode_app 的 state/zcode_app/ 同级同风格）----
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
            _state_path(task_id, stage).write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass  # 状态写失败不阻断投递（下一轮按无状态重 spawn）

    def _remove_state(self, task_id: str, stage: str) -> None:
        try:
            _state_path(task_id, stage).unlink(missing_ok=True)
        except OSError:
            pass

    def _finalize_response(self, task_id: str, stage: str, *, max_bytes: int = 4096) -> Path | None:
        """D5（C-6）：会话结束后把 response 摘要（前 4KB）落盘作诊断留痕（幂等）。"""
        return finalize_response(task_id, stage, max_bytes=max_bytes)

    def _spawn(self, role: str, task_id: str, pointer_path: str,
               stage: str) -> DeliveryResult | None:
        base = self._base_command()
        if not base:
            return DeliveryResult(ok=False, channel=self.name, retryable=False,
                                  detail="二进制不可用：yaml binary / ZCODE_BIN / which 均未命中")
        logp = _log_path(task_id, stage)
        try:
            logp.parent.mkdir(parents=True, exist_ok=True)
            logfh = open(logp, "ab", buffering=0)
        except OSError as e:
            return DeliveryResult(ok=False, channel=self.name, retryable=True,
                                  detail=f"无法打开一次性进程日志 {logp.name}: {e}")
        argv = base + ["--prompt", pointer_message(task_id, pointer_path, stage),
                       "--cwd", str(self.cwd), "--mode", self._mode,
                       "--no-browser", "--json"]
        try:
            proc = subprocess.Popen(argv, stdout=logfh, stderr=subprocess.STDOUT,
                                    cwd=str(self.cwd), start_new_session=True,
                                    stdin=subprocess.DEVNULL)
        except (OSError, ValueError) as e:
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
        self._write_state(task_id, stage, {
            "pid": proc.pid, "role": role, "task_id": task_id, "stage": stage,
            "spawned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "log": str(logp), "mode": self._mode,
        })
        return DeliveryResult(ok=True, channel=self.name, turn_state="accepted",
                              detail=(f"已 spawn 一次性进程 pid={proc.pid}"
                                      f"（非 resume 无常驻运行时；log={logp.name}）"))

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
                # spawned_at 为 UTC（gmtime 落盘）→ 必须用 timegm（UTC epoch）解析；
                # 用 mktime（本地时区）在 CST 机器上会把「刚 spawn」算成 -8h，
                # 触发误 killpg + 每轮重投（PM-1463 单测实测抓出）。
                import calendar
                epoch = calendar.timegm(time.strptime(
                    str(st.get("spawned_at")), "%Y-%m-%dT%H:%M:%SZ"))
                age_s = max(0.0, time.time() - epoch)
            except (ValueError, TypeError, OSError):
                age_s = 0.0
            if age_s <= self._max_runtime_s:
                # 2) 存活且未超墙钟 → 不重复 spawn（skipped_duplicate：wakeup 不计 n 不升级）
                return DeliveryResult(ok=True, channel=self.name, turn_state="accepted",
                                      skipped_duplicate=True,
                                      detail=(f"进程存活 pid={pid}"
                                              f"（已跑 {int(age_s)}s < 上限 {int(self._max_runtime_s)}s）"
                                              f"→ 不重复 spawn"))
            # 3) 超墙钟无 DONE → killpg + 重 spawn（计 n，走既有 backoff / max_wakes 升级）
            _killpg(pid)
            self._remove_state(task_id, stage)
            res = self._spawn(role, task_id, pointer_path, stage)
            if res is not None and res.ok:
                res.detail = f"超墙钟 {int(self._max_runtime_s)}s 无 DONE → 已 killpg 旧进程 pid={pid} 并重投：{res.detail}"
            self._finalize_response(task_id, stage)
            return self._note_obs(res, done_obs) if res is not None else DeliveryResult(
                ok=False, channel=self.name, retryable=True, detail="墙钟超时后重 spawn 失败")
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
            res.detail = f"{res.detail}｜观测：{'；'.join(obs)}" if res.detail else \
                f"观测：{'；'.join(obs)}"
        return res

    def _probe(self, role: str) -> ProbeResult:
        if not self._base_command():
            return ProbeResult(status="dead", detail="二进制不可用（一次性）")
        return ProbeResult(status="alive",
                           detail="一次性通道就绪（无常驻进程可探；投递即 spawn，完成判据=DONE）")


# ---- 只读查询（运维/观察用，不投递）----
def oneshot_state(task_id: str, stage: str) -> dict | None:
    """读 (task_id, stage) 的一次性进程状态（pid/spawned_at/log）。"""
    return ZcodeOneshotAdapter()._read_state(task_id, stage)


def oneshot_pid_alive(task_id: str, stage: str) -> bool:
    st = oneshot_state(task_id, stage)
    return bool(st) and _pid_alive(int(st.get("pid") or 0))


# loader 按同名模块动态导入并取 `ADAPTER_CLASS`（DS-DEV-318 起约定）
ADAPTER_CLASS = ZcodeOneshotAdapter
