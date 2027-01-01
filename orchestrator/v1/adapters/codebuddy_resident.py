#!/usr/bin/env python3
"""orchestrator/v1 · adapters/codebuddy_resident.py —— CodeBuddy 常驻会话通道（2027-01-01）

用户拍板：7 角色全部常驻、有任务自动唤醒。每角色一个固定 session-id
（注册表 ``orchestrator/v1/state/agents_runtime.json`` 的
``{role: {codebuddy_resident: sid}}``，初始 ``ft-<role>-resident-20270101``），
唤醒命令（已实测 --resume 能续聊记住暗号）：

    codebuddy -p <msg> -y --model <role_model> --resume <sid> --resume-create-missing

约定：
  · pid 存活不重 spawn（同角色单飞；per-role 文件锁串行化唤醒决策，
    拿不到锁 fail-closed 直接 skipped_duplicate，绝不无锁 spawn）。
  · 状态/锁/注册表单一来源：默认锚定主工作树（git common dir 的父目录），
    worktree/测试 checkout 里触发也读写同一份 state，不各起一个同 sid 会话。
  · pytest 进程内禁止真实 spawn（command 未注入的真二进制路径直接
    skipped_duplicate；单测注入 fake command 不受影响）——2027-01-01
    双 PM 进程根因即测试 run_round 误触真实唤醒，见台账/提交说明。
  · 首次 bootstrap 消息前置角色文件指针（虚拟团队/agents/<角色>.md + HANDOFF.md）。
  · 状态落 ``orchestrator/v1/state/resident/<role>.json``
    （session_id/pid/bootstrapped/wake_count/created_at/last_wake_at/rotated_from）。
  · 交接重开（轮换）：年龄或唤醒轮次达 ``config/resident_dispatch.yaml`` 阈值且
    pid 不存活时换新 sid，旧 sid 记 rotated_from，bootstrap 重读角色文件/HANDOFF；
    注册表同步更新。轮换只发生在下一次唤醒前，绝不打断在跑会话。
  · PATH 前置 nvm bin（codebuddy shebang 需 node）与 .venv/bin。
  · 模型按角色解析（model_resolve.role_model），不串模型。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import safeio
except Exception:  # pragma: no cover - 独立导入时无 safeio
    safeio = None  # type: ignore

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult

ADAPTER_TYPE = "codebuddy_resident"
TZ = ZoneInfo("Asia/Shanghai")
ALL_ROLES = ("pm", "dev", "qa", "de", "ar", "guardian", "supervisor")
ROLE_FILES = {
    "pm": "pm.md", "dev": "developer.md", "qa": "tester.md",
    "de": "data-engineer.md", "ar": "architect.md",
    "guardian": "gatekeeper.md", "supervisor": "supervisor.md",
}
ROLE_TIMEOUT = {"pm": 3600, "dev": 7200, "qa": 7200, "de": 7200,
                "ar": 1800, "guardian": 3600, "supervisor": 3600}
_KNOWN_BIN = "/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy"
_SID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_-]*\Z")

DEFAULT_CONFIG = {
    "enabled": False, "gray_roles": [], "max_wakes_per_fingerprint": 3,
    "cooldown_s": 1800, "rotate_after_age_days": 7, "rotate_after_wakes": 50,
}


def default_repo_root() -> Path:
    if safeio is not None:
        return Path(safeio.REPO_ROOT)
    return Path(__file__).resolve().parents[3]


_MAIN_ROOT_CACHE: dict[str, Path] = {}


def _main_worktree_root(repo_root: Path) -> Path:
    """主工作树根目录：git common dir 的父目录；非 git/失败回落 repo_root。

    worktree 与主树共享同一 .git，common dir 指向主树 .git——据此把
    resident state/锁/注册表锚定到主树，消除「每个 checkout 一份 state、
    各自判 pid 不存活、各起一个同 sid 会话」的双进程来源。
    """
    key = str(Path(repo_root).resolve())
    cached = _MAIN_ROOT_CACHE.get(key)
    if cached is not None:
        return cached
    root = Path(repo_root)
    try:
        out = subprocess.run(
            ["git", "-C", key, "rev-parse", "--git-common-dir"],
            capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            common = Path(out.stdout.strip())
            if not common.is_absolute():
                common = (Path(key) / common).resolve()
            if common.name == ".git":
                root = common.parent
    except Exception:
        pass
    _MAIN_ROOT_CACHE[key] = root
    return root


def state_dir(repo_root: Path) -> Path:
    env = (os.environ.get("FT_RESIDENT_STATE_DIR") or "").strip()
    if env:
        return Path(env)
    return _main_worktree_root(repo_root) / "orchestrator/v1/state/resident"


def registry_path(repo_root: Path) -> Path:
    env = (os.environ.get("FT_AGENTS_RUNTIME") or "").strip()
    if env:
        return Path(env)
    return (_main_worktree_root(repo_root)
            / "orchestrator/v1/state/agents_runtime.json")


def config_path(repo_root: Path) -> Path:
    for cand in (Path(repo_root) / "config/resident_dispatch.yaml",
                 Path(repo_root) / "orchestrator/v1/config/resident_dispatch.yaml"):
        if cand.is_file():
            return cand
    return Path(repo_root) / "config/resident_dispatch.yaml"


def load_resident_config(repo_root: Path) -> dict:
    """读 config/resident_dispatch.yaml；缺失/坏文件 → 默认关（fail-safe 零行为变化）。"""
    out = dict(DEFAULT_CONFIG)
    try:
        import yaml
        raw = yaml.safe_load(config_path(repo_root).read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            return out
    except Exception:
        return out
    out["enabled"] = bool(raw.get("enabled", False))
    gr = raw.get("gray_roles") or []
    if isinstance(gr, (list, tuple)):
        out["gray_roles"] = [str(x) for x in gr]
    for key in ("max_wakes_per_fingerprint", "cooldown_s",
                "rotate_after_age_days", "rotate_after_wakes"):
        v = raw.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = max(0, int(v))
    return out


def resident_active(repo_root: Path, role: str, cfg: dict | None = None) -> bool:
    cfg = cfg if cfg is not None else load_resident_config(repo_root)
    return bool(cfg.get("enabled")) and role in (cfg.get("gray_roles") or [])


def resident_sid(repo_root: Path, role: str) -> str:
    """固定 sid 从注册表读；缺失回落初始命名（不写盘，写盘只在轮换/部署时）。"""
    try:
        reg = json.loads(registry_path(repo_root).read_text(encoding="utf-8"))
        sid = str(((reg.get(role) or {}).get(ADAPTER_TYPE)) or "").strip()
        if sid and _SID_RE.match(sid):
            return sid
    except Exception:
        pass
    return f"ft-{role}-resident-20270101"


def _write_registry_sid(repo_root: Path, role: str, sid: str) -> None:
    p = registry_path(repo_root)
    try:
        reg = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        if not isinstance(reg, dict):
            reg = {}
    except Exception:
        reg = {}
    entry = reg.get(role) if isinstance(reg.get(role), dict) else {}
    entry[ADAPTER_TYPE] = sid
    reg[role] = entry
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp{os.getpid()}.{time.time_ns()}")
    tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def state_path(repo_root: Path, role: str) -> Path:
    return state_dir(repo_root) / f"{role}.json"


def read_state(repo_root: Path, role: str) -> dict:
    try:
        data = json.loads(state_path(repo_root, role).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_state(repo_root: Path, role: str, data: dict) -> None:
    p = state_path(repo_root, role)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp{os.getpid()}.{time.time_ns()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def pid_alive(pid: object) -> bool:
    try:
        pid_i = int(pid)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    if pid_i <= 0:
        return False
    try:
        os.kill(pid_i, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    try:
        parts = Path(f"/proc/{pid_i}/stat").read_text(encoding="utf-8").split()
        if len(parts) > 2 and parts[2] == "Z":
            return False
    except OSError:
        pass
    return True


class _RoleLock:
    """per-role 唤醒锁：O_EXCL 锁文件串行化「读 state→判 pid→spawn→写回」。

    fail-closed：等待超时拿不到锁 → acquired=False，调用方必须
    skipped_duplicate 不 spawn（旧实现 fail-open 无锁继续，是双进程隐患）。
    陈旧接管仅当锁主 pid 已死（或内容不可解析且 mtime>30s）；锁主存活
    绝不偷锁。释放时核对 token，防误删他人接管后的锁。
    等待时长 FT_RESIDENT_LOCK_WAIT_S（默认 5s；cron 每分钟一轮，下轮重试）。
    """

    def __init__(self, repo_root: Path, role: str):
        self.path = state_dir(repo_root) / f"{role}.lock"
        self.acquired = False
        self._token = f"{os.getpid()}-{time.time_ns()}"

    def _owner_dead(self) -> bool:
        try:
            head = self.path.read_text(encoding="utf-8").split()
            owner = int(head[0]) if head else 0
        except (OSError, ValueError):
            owner = 0
        if owner > 0:
            return not pid_alive(owner)
        try:
            return time.time() - self.path.stat().st_mtime > 30
        except OSError:
            return True

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            wait_s = float(os.environ.get("FT_RESIDENT_LOCK_WAIT_S") or 5)
        except ValueError:
            wait_s = 5.0
        deadline = time.time() + max(0.0, wait_s)
        while True:
            try:
                fd = os.open(str(self.path),
                             os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                os.write(fd, f"{os.getpid()} {self._token} "
                             f"{time.time():.0f}\n".encode())
                os.close(fd)
                self.acquired = True
                return self
            except FileExistsError:
                if self._owner_dead():
                    self.path.unlink(missing_ok=True)
                    continue
                if time.time() >= deadline:
                    return self  # fail-closed：acquired=False，调用方不 spawn
                time.sleep(0.05)

    def __exit__(self, *exc):
        if self.acquired:
            try:
                if self._token in self.path.read_text(encoding="utf-8"):
                    self.path.unlink(missing_ok=True)
            except OSError:
                pass
            self.acquired = False
        return False


def _resolve_binary() -> str:
    cand = (os.environ.get("CODEBUDDY_BIN") or "").strip()
    if cand:
        return cand if (Path(cand).is_file() and os.access(cand, os.X_OK)) else ""
    if Path(_KNOWN_BIN).is_file() and os.access(_KNOWN_BIN, os.X_OK):
        return _KNOWN_BIN
    return shutil.which("codebuddy") or ""


def _role_model(repo_root: Path, role: str) -> str:
    try:
        from .model_resolve import role_model
        return role_model(Path(repo_root), role)
    except Exception:
        return "custom-local:never-stuck"


# --------------------------------------------------------------------------- #
# 模型熔断自动切换（2027-01-01 紧急修复代码化）
#   背景：qa/pm 通道 deepseek-v4.1-flash 免费额度 429，DS-QA-387 无人认领；
#   手动切 agents.yaml 为 trusted-exec 后，poll 冷却 1800s 仍挡住重试。
#   机制：最新唤醒日志含 429/使用量超出/invalid completion|connection lost|plugin host quit，或 resident
#   state 记录失败 → 该角色熔断：下次唤醒改用兜底模型 trusted-exec（已是
#   它则保持），queue_monitor 据此绕过 poll 冷却与指纹闸冷却（指纹累计
#   上限保留、放宽到 CIRCUIT_MAX_WAKES 防风暴）。成功唤醒（更新的日志
#   无失败，或熔断后 claim 成功）→ 自动关闭熔断、恢复配置模型。
#   状态字段落 state/resident/<role>.json：circuit_open / model_override /
#   circuit_reason / circuit_opened_at / circuit_closed_at / circuit_log。
# --------------------------------------------------------------------------- #
try:
    from .model_resolve import CIRCUIT_FALLBACK as CIRCUIT_FALLBACK_MODEL
except Exception:  # pragma: no cover
    CIRCUIT_FALLBACK_MODEL = "custom-local:trusted-exec"
CIRCUIT_MAX_WAKES = 5  # 熔断期指纹累计上限（常规 3，放宽防冷却挡重试）
_CIRCUIT_TAIL_BYTES = 65536  # 失败日志只读尾部
_CIRCUIT_PATTERNS = (
    re.compile(r"使用量(已)?超出"),
    re.compile(r"\b429\b[^\n]{0,80}(too many|rate|limit|quota|频率|超出|限制)",
               re.IGNORECASE),
    re.compile(r"(too many requests|rate[ _-]?limit|quota exceeded)",
               re.IGNORECASE),
    re.compile(r"(invalid completion|connection lost|plugin host quit|no valid completion)", re.IGNORECASE),
)
_CIRCUIT_FIELDS = ("circuit_open", "model_override", "circuit_reason",
                   "circuit_opened_at", "circuit_closed_at", "circuit_log")


def scan_log_failure(path: Path | str | None) -> str | None:
    """扫日志尾部找模型失败字样；命中返回该行片段（熔断原因），否则 None。"""
    if not path:
        return None
    try:
        p = Path(path)
        with p.open("rb") as fo:
            fo.seek(0, os.SEEK_END)
            size = fo.tell()
            fo.seek(max(0, size - _CIRCUIT_TAIL_BYTES))
            text = fo.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    for line in reversed(text.splitlines()):
        if any(pat.search(line) for pat in _CIRCUIT_PATTERNS):
            return line.strip()[:200]
    return None


def _latest_wake_log(repo_root: Path, role: str, st: dict,
                     log_dir: Path | None = None) -> Path | None:
    """最新唤醒日志：state 记录的 log 与 log_dir 下 poll-<role>-*.log 取 mtime 新者。"""
    cands: list[Path] = []
    if st.get("log"):
        cands.append(Path(str(st["log"])))
    if log_dir is not None and Path(log_dir).is_dir():
        cands += [p for p in Path(log_dir).glob(f"poll-{role}-*.log") if p.is_file()]
    best: Path | None = None
    best_mtime = -1.0
    for p in cands:
        try:
            mtime = p.stat().st_mtime
        except OSError:
            continue
        if mtime > best_mtime:
            best, best_mtime = p, mtime
    return best


def _parse_ts(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def evaluate_circuit(repo_root: Path, role: str, *,
                     log_dir: Path | None = None,
                     now: datetime | None = None,
                     persist: bool = False,
                     claim_ts: datetime | None = None) -> dict:
    """熔断判定（单源）：返回 {circuit_open, model_override, circuit_reason,
    circuit_opened_at, circuit_closed_at, circuit_log, changed}。

    pid 存活（会话在跑）不触发/不关闭——绝不干扰在跑会话；关闭判定等它
    退出后由更新的干净日志或 claim 成功触发。旧失败日志在熔断关闭后
    不重复触发（mtime ≤ circuit_closed_at 视为已处置）。
    """
    repo_root = Path(repo_root)
    now = now or datetime.now(TZ)
    st = read_state(repo_root, role)
    cur = {
        "circuit_open": bool(st.get("circuit_open")),
        "model_override": st.get("model_override") or None,
        "circuit_reason": st.get("circuit_reason") or None,
        "circuit_opened_at": st.get("circuit_opened_at") or None,
        "circuit_closed_at": st.get("circuit_closed_at") or None,
        "circuit_log": st.get("circuit_log") or None,
        "changed": False,
    }
    if pid_alive(st.get("pid")):
        return cur
    opened_at = _parse_ts(cur["circuit_opened_at"])
    closed_at = _parse_ts(cur["circuit_closed_at"])
    # 成功信号①：熔断后 claim 成功 → 关闭（优先于旧失败日志）。
    if cur["circuit_open"] and claim_ts is not None and opened_at is not None \
            and claim_ts > opened_at:
        return _close_circuit(repo_root, role, cur, now, persist,
                              reason="claim 成功")
    latest = _latest_wake_log(repo_root, role, st, log_dir)
    latest_mtime = None
    if latest is not None:
        try:
            latest_mtime = datetime.fromtimestamp(latest.stat().st_mtime, TZ)
        except OSError:
            latest = None
    failure = scan_log_failure(latest) if latest is not None else None
    if failure and closed_at is not None and latest_mtime is not None \
            and latest_mtime <= closed_at + timedelta(seconds=1):
        failure = None  # 已处置过的旧失败日志，不重复熔断
    if not failure:
        # 失败信号②：resident state 记录失败（last_error/failure）。
        state_err = st.get("last_error") or st.get("failure")
        err_at = _parse_ts(st.get("last_error_at") or st.get("failure_at"))
        if state_err and not (closed_at is not None and err_at is not None
                              and err_at <= closed_at):
            failure = str(state_err)[:200]
    if failure:
        if cur["circuit_open"] and latest is not None and (
                str(latest) == cur["circuit_log"]
                or (latest_mtime is not None and opened_at is not None
                    and latest_mtime <= opened_at + timedelta(seconds=1))):
            return cur  # 同一次失败已熔断，保持开启等兜底重试
        cur.update(circuit_open=True, model_override=CIRCUIT_FALLBACK_MODEL,
                   circuit_reason=failure,
                   circuit_opened_at=now.isoformat(timespec="milliseconds"),
                   circuit_log=str(latest) if latest is not None else None,
                   changed=True)
        if persist:
            _persist_circuit(repo_root, role, cur)
        return cur
    # 无失败：熔断中且有更新的干净日志（兜底唤醒成功）→ 关闭恢复配置模型。
    if cur["circuit_open"] and latest is not None and latest_mtime is not None \
            and (opened_at is None or latest_mtime > opened_at):
        return _close_circuit(repo_root, role, cur, now, persist,
                              reason="成功唤醒（日志无失败）")
    return cur


def _close_circuit(repo_root: Path, role: str, cur: dict, now: datetime,
                   persist: bool, *, reason: str) -> dict:
    cur = dict(cur)
    cur.update(circuit_open=False, model_override=None,
               circuit_reason=reason,
               circuit_closed_at=now.isoformat(timespec="milliseconds"),
               changed=True)
    if persist:
        _persist_circuit(repo_root, role, cur, clear_state_error=True)
    return cur


def _persist_circuit(repo_root: Path, role: str, circuit: dict, *,
                     clear_state_error: bool = False,
                     _locked: bool = False) -> None:
    """熔断字段合并写回 state（写前重读最新 state，防覆盖并发写的 pid 等）。

    写回须在 per-role 锁内完成「重读→合并→写」整段，否则与唤醒写回
    交错仍可覆盖 pid；拿不到锁直接跳过（下一轮重新判定，fail-closed）。
    """
    if not _locked:
        with _RoleLock(repo_root, role) as lock:
            if not lock.acquired:
                return
            _persist_circuit(repo_root, role, circuit,
                             clear_state_error=clear_state_error, _locked=True)
        return
    st = read_state(repo_root, role)
    for key in _CIRCUIT_FIELDS:
        st[key] = circuit.get(key)
    if clear_state_error:
        for key in ("last_error", "failure", "last_error_at", "failure_at"):
            st.pop(key, None)
    write_state(repo_root, role, st)


def bootstrap_prefix(role: str) -> str:
    return (f"你是 fusion-trade 的 {role} 常驻会话（固定会话，跨任务续聊）。"
            f"先读角色文件 `虚拟团队/agents/{ROLE_FILES.get(role, role + '.md')}` "
            f"与 `HANDOFF.md`（如存在），按角色职责与五步流程工作；"
            f"结案签字归 PM（系统线）/守门人（策略线），五步齐即可 sign close，不等用户（05 §十五.10）。本次唤醒：")


def _maybe_rotate(repo_root: Path, role: str, st: dict, cfg: dict,
                  now: datetime) -> tuple[dict, str | None]:
    """达轮换阈值（年龄/唤醒轮次）且 pid 不存活 → 换 sid 交接重开。"""
    if not st or pid_alive(st.get("pid")):
        return st, None
    wakes = int(st.get("wake_count") or 0)
    age_days = None
    created = st.get("created_at")
    if created:
        try:
            age_days = (now - datetime.fromisoformat(str(created))).total_seconds() / 86400
        except ValueError:
            age_days = None
    hit_wakes = cfg.get("rotate_after_wakes") and wakes >= int(cfg["rotate_after_wakes"])
    hit_age = (cfg.get("rotate_after_age_days") and age_days is not None
               and age_days >= float(cfg["rotate_after_age_days"]))
    if not (hit_wakes or hit_age):
        return st, None
    old_sid = str(st.get("session_id") or resident_sid(repo_root, role))
    new_sid = f"ft-{role}-resident-{now.strftime('%Y%m%d%H%M%S')}"
    _write_registry_sid(repo_root, role, new_sid)
    new_st = {
        "role": role, "session_id": new_sid, "pid": None, "bootstrapped": False,
        "wake_count": 0, "created_at": now.isoformat(timespec="seconds"),
        "last_wake_at": st.get("last_wake_at"), "rotated_from": old_sid,
        "rotated_at": now.isoformat(timespec="seconds"),
        "rotate_reason": f"wakes={wakes} age_days={age_days}",
        # 熔断状态跨轮换保留（轮换不等于模型恢复）
        **{k: st.get(k) for k in _CIRCUIT_FIELDS if k in st},
        **({"log": st["log"]} if st.get("log") else {}),
    }
    write_state(repo_root, role, new_st)
    return new_st, old_sid


def wake_resident(role: str, content: str, repo_root: Path, *,
                  fingerprint: str | None = None,
                  command: list[str] | None = None,
                  log_path: Path | None = None,
                  timeout_s: int | None = None) -> dict:
    """唤醒常驻会话一次。pid 存活 → ok + skipped_duplicate，不重 spawn。"""
    repo_root = Path(repo_root)
    cfg = load_resident_config(repo_root)
    now = datetime.now(TZ)
    with _RoleLock(repo_root, role) as lock:
        if not lock.acquired:
            # fail-closed：拿不到锁说明另一唤醒正在决策/spawn，本轮跳过，
            # 绝不无锁 spawn（cron 下一轮重试；待办不会丢）。
            st = read_state(repo_root, role)
            return {"role": role, "ok": True, "channel": ADAPTER_TYPE,
                    "detail": "lock_busy: 另一唤醒持锁，本轮跳过不 spawn",
                    "session_id": st.get("session_id")
                    or resident_sid(repo_root, role),
                    "pid": st.get("pid"), "skipped_duplicate": True}
        st = read_state(repo_root, role)
        if st and pid_alive(st.get("pid")):
            return {"role": role, "ok": True, "channel": ADAPTER_TYPE,
                    "detail": f"already_running pid={st.get('pid')}",
                    "session_id": st.get("session_id") or resident_sid(repo_root, role),
                    "pid": st.get("pid"), "skipped_duplicate": True}
        st, rotated_from = _maybe_rotate(repo_root, role, st, cfg, now)
        sid = str(st.get("session_id") or resident_sid(repo_root, role))
        if not _SID_RE.match(sid):
            return {"role": role, "ok": False, "channel": ADAPTER_TYPE,
                    "detail": f"session-id 非法：{sid!r}", "session_id": sid}
        if command is None and os.environ.get("PYTEST_CURRENT_TEST") \
                and not os.environ.get("FT_RESIDENT_ALLOW_PYTEST_SPAWN"):
            # 测试进程绝不真实 spawn：2027-01-01 双 PM 根因即单测
            # run_round（tmp queue + 真实 repo_root）误触真实唤醒并
            # 覆盖生产 state。单测注入 fake command 时不受此闸影响。
            return {"role": role, "ok": True, "channel": ADAPTER_TYPE,
                    "detail": "pytest_no_spawn: 测试进程禁止真实唤醒",
                    "session_id": sid, "pid": st.get("pid"),
                    "skipped_duplicate": True}
        bootstrapped = bool(st.get("bootstrapped"))
        msg = content if bootstrapped else bootstrap_prefix(role) + content
        # 模型熔断：上次唤醒失败（429 等）→ 本次改用兜底模型；成功后自动关闭。
        circuit = evaluate_circuit(
            repo_root, role,
            log_dir=Path(log_path).parent if log_path else None, now=now)
        model = (circuit["model_override"] if circuit["circuit_open"]
                 and circuit["model_override"] else _role_model(repo_root, role))
        if command:
            argv = list(command) + ["-p", msg, "-y", "--model", model,
                                    "--resume", sid, "--resume-create-missing"]
            env = dict(os.environ)
        else:
            cbin = _resolve_binary()
            if not cbin:
                if circuit["changed"]:
                    _persist_circuit(repo_root, role, circuit, _locked=True)
                return {"role": role, "ok": False, "channel": ADAPTER_TYPE,
                        "detail": "no_codebuddy_bin", "session_id": sid,
                        "circuit_open": circuit["circuit_open"], "model": model}
            env = dict(os.environ)
            nvm_bin = str(Path(cbin).parent)
            venv_bin = str(repo_root / ".venv/bin")
            env["PATH"] = os.pathsep.join(
                [nvm_bin, venv_bin, env.get("PATH", "")])
            env["CODEBUDDY_BIN"] = cbin
            tmo = int(timeout_s or os.environ.get(
                "FT_QUEUE_ROLE_TIMEOUT_S", ROLE_TIMEOUT.get(role, 3600)))
            argv = ["timeout", str(tmo), cbin, "-p", msg, "-y", "--model", model,
                    "--resume", sid, "--resume-create-missing"]
        env["FT_SESSION_ID"] = f"sid-{sid}"
        logp = Path(log_path) if log_path else (
            state_dir(repo_root) / f"{role}-{now.strftime('%Y%m%dT%H%M%S')}.log")
        try:
            logp.parent.mkdir(parents=True, exist_ok=True)
            with logp.open("ab") as fo:
                proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo,
                                        stderr=subprocess.STDOUT, cwd=str(repo_root),
                                        env=env, start_new_session=True, close_fds=True)
        except OSError as exc:
            if circuit["changed"]:
                _persist_circuit(repo_root, role, circuit, _locked=True)
            return {"role": role, "ok": False, "channel": ADAPTER_TYPE,
                    "detail": f"spawn_failed: {exc!r}", "session_id": sid,
                    "circuit_open": circuit["circuit_open"], "model": model}
        latest = read_state(repo_root, role)
        if latest.get("pid") not in (None, proc.pid) \
                and pid_alive(latest.get("pid")):
            # 锁外来源（如 env 隔离的另一 state 目录）已登记存活会话：
            # 终止刚 spawn 的自家进程且不覆盖 state，保单飞与单一来源。
            try:
                proc.terminate()
            except OSError:
                pass
            return {"role": role, "ok": True, "channel": ADAPTER_TYPE,
                    "detail": f"state_raced: 已有存活 pid={latest.get('pid')}，"
                              "自家 spawn 已终止不覆盖",
                    "session_id": latest.get("session_id") or sid,
                    "pid": latest.get("pid"), "skipped_duplicate": True}
        new_st = {
            **latest,
            "role": role, "session_id": sid, "pid": proc.pid, "bootstrapped": True,
            "wake_count": max(int(st.get("wake_count") or 0),
                              int(latest.get("wake_count") or 0)) + 1,
            "created_at": st.get("created_at") or now.isoformat(timespec="seconds"),
            "last_wake_at": now.isoformat(timespec="seconds"),
            "last_fingerprint": fingerprint,
            "rotated_from": rotated_from or st.get("rotated_from"),
            "model": model, "log": str(logp),
            **{k: circuit.get(k) for k in _CIRCUIT_FIELDS},
        }
        write_state(repo_root, role, new_st)
        return {"role": role, "ok": True, "channel": ADAPTER_TYPE,
                "detail": f"pid={proc.pid} sid={sid} model={model}"
                          + (" circuit_open" if circuit["circuit_open"] else "")
                          + (f" rotated_from={rotated_from}" if rotated_from else ""),
                "session_id": sid, "pid": proc.pid, "log": str(logp),
                "model": model, "circuit_open": circuit["circuit_open"],
                "skipped_duplicate": False, "bootstrapped_now": not bootstrapped,
                "rotated_from": rotated_from}


class CodebuddyResidentAdapter(ExceptionSafeAdapter):
    """常驻适配器：deliver = 向固定 sid 会话投指针消息（resume 续聊）。"""

    name = ADAPTER_TYPE

    def __init__(self, session: str | None = None, binary: str | None = None,
                 cwd: str | None = None, command: list[str] | None = None) -> None:
        self._session = session  # loader 注入的注册表 sid（与 resident_sid 同源）
        self._binary = binary
        self._cwd = Path(cwd) if cwd else None
        self._command = list(command) if command else None

    @property
    def cwd(self) -> Path:
        return self._cwd if self._cwd is not None else default_repo_root()

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        msg = (f"【骨架投递】单号：{task_id}｜阶段：{stage}\n"
               f"任务单：{pointer_path}\n指令：请阅读任务单后执行。")
        info = wake_resident(role, msg, self.cwd, command=self._command)
        return DeliveryResult(
            ok=bool(info["ok"]), channel=self.name, detail=str(info.get("detail", "")),
            retryable=not info["ok"],
            turn_state="accepted" if info["ok"] else "",
            skipped_duplicate=bool(info.get("skipped_duplicate")))

    def _probe(self, role: str) -> ProbeResult:
        st = read_state(self.cwd, role)
        if pid_alive(st.get("pid")):
            return ProbeResult(status="alive",
                               detail=f"常驻会话运行中 pid={st.get('pid')} sid={st.get('session_id')}")
        if _resolve_binary() or self._command:
            return ProbeResult(status="alive",
                               detail=f"常驻通道就绪（空闲，sid={resident_sid(self.cwd, role)}，唤醒即 resume）")
        return ProbeResult(status="dead", detail="codebuddy 二进制不可用")


ADAPTER_CLASS = CodebuddyResidentAdapter
