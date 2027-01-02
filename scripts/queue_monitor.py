#!/usr/bin/env python3
"""scripts/queue_monitor.py —— 自流转 · 值班员（DS-DEV-358 / T2；v2 常驻轮询 DS-DEV-361 / T1）

上位协议（唯一判据源）：`虚拟团队/流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md` §五

每轮只做四件事（不做业务判定、不改卡片/索引/台账）：
  1. 看待办：inbox 有票 → 向**有票的角色**投一条 §二 模板消息（链式降级：
     oneshot 随用随建为主 → zcode_app 常驻兜底；不带单号）。见 `poll_role` / AR-077 A6/A7/A8。
  2. 看超时：claimed/ 里 lease_until 已过 → 移回 inbox（attempt 不变）；连续 3 次 → bad/ 报 PM。
  3. 看结果：outbox/ 出现完整结果（DONE 落盘）→ 机械体检 → 合格写 pm_inbox 摘要、不合格移 bad/。
  4. 提醒：PM 有 N 件待验收（不带单号）、role=xx 有票可领（不带单号）。

关键约定（协议 v2 §二/§三；通道口径 AR-077 A6/A7/A8）：
  · 无票不打扰：某角色 inbox 无票 → 不投；票留在 inbox、不计 attempt。
  · 通道① oneshot：`zcode --prompt <§二 模板>` + `setsid` + `timeout`，**不读 `FT_ZCODE_MODE`**
    （缺省 env 也必须能投出去）；通道② zcode_app 常驻宿主为可选兜底（session 走 loader 正路）。
  · 投递失败落 poll_failed（票留 inbox，下一轮可重投）；成功落 poll_sent（不写 delivered）。
  · 同角色轮询冷却 ≥30min（--poll-cooldown-s，硬下限 1800s），冷却内跳过并留痕 poll_cooldown。
  · 消息不带单号（防贴错窗口）；三硬规则见 §二。`--no-spawn`/`--spawn-cooldown-s` 保留为 no-op。

用法：
  python scripts/queue_monitor.py                     # 真跑一轮（真 _queue）
  python scripts/queue_monitor.py --dry-run --json    # 只算不写（看计划）
  python scripts/queue_monitor.py --no-spawn          # 只做超时/收件/体检，不投轮询（灰度）
  python scripts/queue_monitor.py --poll-cooldown-s 1800
  python scripts/queue_monitor.py --queue-root /tmp/queue358/q --repo-root /tmp/queue358/repo
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))  # scripts/（queue_ticket）
sys.path.insert(0, str(_HERE.parent / "orchestrator" / "v1"))  # safeio

import safeio  # noqa: E402

import queue_ticket as qt  # noqa: E402
import approved_next_steps as ans  # noqa: E402

# 角色超时（oneshot 通道的 `timeout` 上限；AR-077 A8 随用随建）
# PM-1765 + DS-DEV-748：dev/qa/de 执行会话 7200s 与票租约 2h（LEASE_HOURS=2.0）对齐；
# ar 1800；pm/guardian/supervisor 3600。
ROLE_TIMEOUT = {"dev": 7200, "qa": 7200, "de": 7200, "ar": 1800,
                "pm": 3600, "guardian": 3600, "supervisor": 3600}
DEFAULT_COOLDOWN_S = 300  # 遗留值：--spawn-cooldown-s 已为 no-op，仅兼容旧引用
POLL_COOLDOWN_DEFAULT = 1800  # 同角色轮询冷却下限 ≥30min（协议 v2 DS-DEV-361 T1）

# 角色显示名（只用于进度板与消息首行，不进任何判定）
ROLE_LABEL = {"dev": "开发", "qa": "测试质量", "de": "数据工程", "ar": "架构",
              "pm": "PM/守门人", "guardian": "守门人", "supervisor": "监督"}

# §二 模板消息（不带单号；resume/send 失败时票留 inbox、不计 attempt）
# 角色名在 poll_role 内按被唤醒角色填入（§十五 R7：模板不得留角色占位符）
# 首行带角色标签：ZCode 左侧会话标题取 prompt 前 ~40 字，不带标签时各角色会话长得一样。
MSG_POLL = (
    "【待办盘·{label}】你名下可能有待领活。执行 `.venv/bin/python scripts/queue_ticket.py "
    "claim --role {role}`，无票即返回、不干活；有票按票上指针读派单，"
    "交付物放 `虚拟团队/流转/_queue/outbox/<单号>.<次数>/` 后跑 `seal` 盖章，"
    "会话正文回报一行。没有票就什么都不做，不要向 PM 要活。"
    "claim 输出含 checkpoint resume 指针：resume>0 从 next_segment 续跑、"
    "已封章段不重做、缺段不跳段；长任务（screen/回测/入库）必须用 "
    "`scripts/task_singleton.py run` 前台跑完（单例登记与等待一体），被拒"
    "说明同单旧进程还活着、不得另起第二份；禁止后台启动后用 pgrep/ps "
    "轮询等待——等待命令自身命令行含目标串会自匹配死等（2027-01-01 "
    "实证卡死逾 1 小时）；确需等待已知进程只许 `wait <pid>`（纲领/05 §十六）。"
    "进度自报（用户靠它看你在干什么）：领到票/换阶段/交付前各跑一次 "
    "`.venv/bin/python scripts/progress.py --role {role} --tid <单号> "
    "--phase \"当前阶段一句话\"`，会显示在实时状态板 _queue/LIVE.md。"
)


def msg_poll(role: str) -> str:
    """按被唤醒角色生成 §二 模板消息（AR-077 A2：不带单号；§十五 R7：不留占位符）。"""
    return MSG_POLL.format(role=role, label=ROLE_LABEL.get(role, role))


class MonitorError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# spawn 台账（幂等）
# --------------------------------------------------------------------------- #
def _ledger_path(q: qt.Queue) -> Path:
    return q.state / "spawned.json"


def load_ledger(q: qt.Queue) -> dict:
    p = _ledger_path(q)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_ledger(q: qt.Queue, ledger: dict, cooldown_s: int) -> None:
    now = datetime.now(qt.TZ)
    cutoff = now - timedelta(seconds=max(cooldown_s * 10, 3600))
    pruned = {}
    for k, ts in ledger.items():
        dt = qt.parse_iso(ts)
        if dt and dt >= cutoff:
            pruned[k] = ts
    q.state.mkdir(parents=True, exist_ok=True)
    _ledger_path(q).write_text(json.dumps(pruned, ensure_ascii=False, indent=2), encoding="utf-8")


def _ledger_key(role: str, tid: str, attempt: int) -> str:
    return f"{role}|{tid}|{attempt}"


# --------------------------------------------------------------------------- #
# 投轮询（v2：替代 spawn；经 zcode_app 常驻会话 session/resume + session/send）
# --------------------------------------------------------------------------- #
def _import_zcode_app():
    """延迟导入 adapters.zcode_app（避免值班员在无 app 环境启动即失败）。"""
    v1 = qt.REPO_ROOT / "orchestrator" / "v1"
    if str(v1) not in sys.path:
        sys.path.insert(0, str(v1))
    import adapters.zcode_app as zc  # noqa: E402
    return zc


def _import_loader():
    """延迟导入 adapters.loader（per-role 会话 id 的既有解析正路）。"""
    v1 = qt.REPO_ROOT / "orchestrator" / "v1"
    if str(v1) not in sys.path:
        sys.path.insert(0, str(v1))
    import adapters.loader as loader  # noqa: E402
    return loader


def _resolve_role_session(role: str) -> tuple[str | None, str]:
    """per-role 常驻会话 id：复用 adapters.loader 的 注册表→yaml 解析正路。

    返回 (session, detail)：session 非空即可投（detail=""）；否则 detail ∈
    {no_registry, no_session, loader_error:…}（不得与宿主启动失败混淆）。
    """
    try:
        loader = _import_loader()
        chain, _warns = loader.load_chain(role, probe_alive=False)
    except Exception as exc:  # noqa: BLE001
        return None, f"loader_error: {exc!r}"
    for ad in chain:
        if getattr(ad, "name", None) == "zcode_app":
            sid = (getattr(ad, "_session", None) or "").strip()
            if sid:
                return sid, ""
            break
    # 链里没有可用 zcode_app 会话：按注册表区分「缺该角色」与「id 为空」
    try:
        reg = json.loads(Path(loader.default_runtime_path()).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        reg = {}
    entry = reg.get(role) if isinstance(reg, dict) else None
    if not isinstance(entry, dict):
        return None, "no_registry"
    return None, "no_session"


# DS-DEV-731 C2：已知真实二进制（nvm 安装位）；仅作兜底，不写死为唯一来源。
_CODEBUDDY_KNOWN_BIN = "/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy"


def _resolve_codebuddy_bin(env: dict[str, str] | None = None) -> str:
    """CODEBUDDY_BIN 解析（C2）：env → 已知 nvm 路径 → which（不可用返回空串）。

    显式指名即返回（含坏路径），由调用方判存在性——不静默覆盖用户指定（R2 回退）。
    """
    src = os.environ if env is None else env
    cand = (src.get("CODEBUDDY_BIN") or "").strip()
    if cand:
        return cand
    if Path(_CODEBUDDY_KNOWN_BIN).is_file() and os.access(_CODEBUDDY_KNOWN_BIN, os.X_OK):
        return _CODEBUDDY_KNOWN_BIN
    return shutil.which("codebuddy") or ""


def _spawn_env(repo_root: Path) -> dict[str, str]:
    """唤醒子进程环境（DS-DEV-729）：PATH 前置 `<repo>/.venv/bin`，其余变量继承。

    只前置、不覆盖：venv 内裸 `python3` 命中 `.venv/bin/python3`（3.14.x），
    系统 `git`/`zcode` 等仍从原 PATH 解析（覆写 PATH 会导致找不到 git）。
    DS-DEV-731 C2：cron 无 CODEBUDDY_BIN 时注入解析值（显式指名不覆盖）。
    """
    env = dict(os.environ)
    venv_bin = str(Path(repo_root) / ".venv" / "bin")
    env["PATH"] = f"{venv_bin}{os.pathsep}{os.environ.get('PATH', '')}"
    # DS-DEV-731 C2：cron 无 CODEBUDDY_BIN 时注入解析值（显式指名不覆盖）。
    # PATH 结构保持 729 原样（`.venv/bin` 最前 + 继承原 PATH），不插入其他目录——
    # 729 的 `--verify-spawn-env` 断言 PATH suffix == 原 PATH。
    if not (env.get("CODEBUDDY_BIN") or "").strip():
        resolved = _resolve_codebuddy_bin(env)
        if resolved:
            env["CODEBUDDY_BIN"] = resolved
    return env


def _oneshot_spawn(role: str, content: str, q: qt.Queue, repo_root: Path) -> dict:
    """通道①：随用随建 oneshot（AR-077 A6/A8；M2 改回 worker 主通道）。

    形态沿用 v1 `spawn_role`：`zcode --prompt <§二 模板> --cwd <repo> --mode guarded
    --no-browser --json`，经 `setsid -f` + `timeout` 脱离值班员（一轮 cron 不阻塞）。
    content 即 §二 通用模板（**不带单号**，票只做 inbox 索引，角色自己 claim）。
    不读 `FT_ZCODE_MODE`：缺省 env（未 source）也必须能投出去（M2 第 6 条）。
    ok=True 仅表示会话进程已起，业务完成判据仍是 DONE 落盘。
    """
    zbin = os.environ.get("ZCODE_BIN", "").strip()
    if not zbin:
        return {"role": role, "ok": False, "channel": "zcode_oneshot",
                "detail": "no_zcode_bin"}
    mode = os.environ.get("FT_ZCODE_ONESHOT_MODE", "guarded").strip() or "guarded"
    try:
        timeout_s = int(os.environ.get("FT_QUEUE_ROLE_TIMEOUT_S", ROLE_TIMEOUT.get(role, 3600)))
    except ValueError:
        timeout_s = ROLE_TIMEOUT.get(role, 3600)
    argv = ["setsid", "-f", "timeout", str(timeout_s), zbin,
            "--prompt", content, "--cwd", str(repo_root),
            "--mode", mode, "--no-browser", "--json"]
    q.log.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(qt.TZ).strftime("%Y%m%dT%H%M%S")
    outpath = q.log / f"poll-{role}-{stamp}.log"
    try:
        with outpath.open("ab") as fo:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo,
                                    stderr=subprocess.STDOUT, cwd=str(repo_root),
                                    env=_spawn_env(repo_root), close_fds=True)
    except OSError as exc:  # 二值缺失/不可执行 → 交链上下一通道
        return {"role": role, "ok": False, "channel": "zcode_oneshot",
                "detail": f"spawn_failed: {exc!r}"}
    return {"role": role, "ok": True, "channel": "zcode_oneshot",
            "detail": f"pid={proc.pid}", "log": str(outpath)}


def _role_model(role, repo_root):
    """按角色解析 CodeBuddy 模型（防扩围串模型；qa 行为不变）。"""
    try:
        sys.path.insert(0, str(repo_root / "orchestrator/v1"))
        from adapters.model_resolve import role_model
        return role_model(repo_root, role)
    except Exception:
        return "custom-local:never-stuck"


def _qa_model(repo_root):
    return _role_model("qa", repo_root)

def _codebuddy_spawn(role: str, content: str, q: qt.Queue, repo_root: Path,
                     *, tid: str | None = None, attempt: object = None) -> dict:
    """qa 灰度通道①（DS-DEV-731）：CodeBuddy 无头 CLI 投递 §二 模板。

    命令形态对齐 `codebuddy_oneshot` 适配器：
      `codebuddy -p <content> -y --model custom-local:never-stuck --session-id <sid>`
    经 `setsid -f` + `timeout` 脱离值班员。session-id 用 `<role>-poll-<stamp>-<pid>`
    （字母开头，CLI 合法）。二进制缺失/不可执行 → ok=False 交链上 zcode（不误报成功）。

    DS-DEV-733 C1/C4 增补：
      · `FT_SESSION_ID=sid-<sid>` 注入子进程 env —— `queue_ticket claim` 认它写 claimant，
        票面 claimant 才会是 `sid-<sid>`，与心跳文件同名（旧行为写 `pid-<claim 进程>`，
        下一轮必被判死 → 每分钟「判死回盘 + 重唤醒」风暴）。
      · 投递成功即写心跳（`_write_heartbeat`），退出/ seal 由 cleanup/reclaim 清除。
      · 会话登记写 `sessions.jsonl`（session_id/tid/attempt/pid），供 C3 单飞与 C4 归档
        精确定位，不靠 sid 字符串反推票号。
    """
    env = _spawn_env(repo_root)
    cbin = (env.get("CODEBUDDY_BIN") or "").strip()
    if not cbin or not (Path(cbin).is_file() and os.access(cbin, os.X_OK)):
        return {"role": role, "ok": False, "channel": "codebuddy_oneshot",
                "detail": "no_codebuddy_bin"}
    # DS-DEV-731 C3：codebuddy 的 shebang 是 `#!/usr/bin/env node`，而 cron PATH 无 node。
    # 仅给 codebuddy 子进程把其父目录（nvm bin，含 node）前置到 PATH——不改动 `_spawn_env`
    # 的 729 结构（`.venv/bin` 最前 + 继承原 PATH）。
    cdir = str(Path(cbin).parent)
    if cdir and cdir not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{cdir}{os.pathsep}{env.get('PATH', '')}"
    try:
        timeout_s = int(os.environ.get("FT_QUEUE_ROLE_TIMEOUT_S", ROLE_TIMEOUT.get(role, 3600)))
    except ValueError:
        timeout_s = ROLE_TIMEOUT.get(role, 3600)
    stamp = datetime.now(qt.TZ).strftime("%Y%m%dT%H%M%S")
    sid = f"{role}-poll-{stamp}-{os.getpid()}"
    env["FT_SESSION_ID"] = f"sid-{sid}"
    argv = ["setsid", "-f", "timeout", str(timeout_s), cbin, "-p", content,
            "-y", "--model", _role_model(role, repo_root), "--session-id", sid]
    q.log.mkdir(parents=True, exist_ok=True)
    outpath = q.log / f"poll-{role}-{stamp}.log"
    try:
        with outpath.open("ab") as fo:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo,
                                    stderr=subprocess.STDOUT, cwd=str(repo_root),
                                    env=env, close_fds=True)
    except OSError as exc:  # 二进制缺失/不可执行 → 交链上 zcode
        return {"role": role, "ok": False, "channel": "codebuddy_oneshot",
                "detail": f"spawn_failed: {exc!r}"}
    # C1：投递成功立刻有心跳（不等会话首动作），避免「刚投就被判死」
    _write_heartbeat(sid)
    # C4：会话登记（tid/attempt 由调用方带入；无票轮询写 null）
    _session_registry_append({
        "ts": datetime.now(qt.TZ).isoformat(timespec="seconds"),
        "session_id": sid, "role": role, "tid": tid, "attempt": attempt,
        "pid": proc.pid, "channel": "codebuddy_oneshot", "log": str(outpath),
    })
    return {"role": role, "ok": True, "channel": "codebuddy_oneshot",
            "detail": f"pid={proc.pid}", "log": str(outpath),
            "session_id": sid}


def _role_poll_head_type(role: str, repo_root: Path) -> str | None:
    """读 agents.yaml 该角色链首适配器类型（DS-DEV-731；只读首项 type，不实例化）。

    用于 qa 灰度判定：链首为 codebuddy_oneshot 才走 CodeBuddy。异常/缺失 → None
    （调用方按非灰度处理，行为与改前一致）。
    """
    try:
        import yaml  # 延迟导入：值班员平时不直接依赖 yaml
        cfg_path = Path(repo_root) / "orchestrator" / "v1" / "config" / "agents.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        adapters = ((cfg.get("roles") or {}).get(role) or {}).get("adapters") or []
        if not adapters:
            return None
        return str(adapters[0].get("type") or "") or None
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- #
# 常驻会话唤醒（2027-01-01 用户拍板：7 角色全常驻、有任务自动唤醒）
#   通道 = adapters/codebuddy_resident（固定 sid --resume 续聊，pid 存活不重 spawn）
#   开关 = config/resident_dispatch.yaml（enabled/gray_roles/指纹闸/轮换阈值）
#   防空转 = 待办指纹闸：同指纹冷却内不唤醒，累计达上限停唤醒 + report_pm 升级
# --------------------------------------------------------------------------- #
RESIDENT_ROLES = ("pm", "dev", "qa", "de", "ar", "guardian", "supervisor")
RESIDENT_SID_RE = re.compile(
    r"^ft-(pm|dev|qa|de|ar|guardian|supervisor)-resident-")


def _is_resident_sid(sid: str | None) -> bool:
    return bool(sid and RESIDENT_SID_RE.match(str(sid)))


def _import_resident():
    v1 = qt.REPO_ROOT / "orchestrator" / "v1"
    if str(v1) not in sys.path:
        sys.path.insert(0, str(v1))
    import adapters.codebuddy_resident as cr  # noqa: E402
    return cr


def load_resident_config(repo_root: Path) -> dict:
    try:
        return _import_resident().load_resident_config(Path(repo_root))
    except Exception:  # noqa: BLE001 配置读不到 → 常驻关，行为回落基线
        return {"enabled": False, "gray_roles": [], "max_wakes_per_fingerprint": 3,
                "cooldown_s": 1800, "rotate_after_age_days": 7, "rotate_after_wakes": 50}


def _resident_active(role: str, repo_root: Path, cfg: dict | None = None) -> bool:
    cfg = cfg if cfg is not None else load_resident_config(repo_root)
    return bool(cfg.get("enabled")) and role in (cfg.get("gray_roles") or [])


def _model_circuit(role: str, repo_root: Path, q: qt.Queue, *,
                   persist: bool = False, now: datetime | None = None) -> dict:
    """模型熔断判定（2027-01-01）：最新唤醒日志 429/使用量超出/invalid
    completion 或 resident state 记录失败 → circuit_open，下次唤醒改用
    兜底模型 trusted-exec 且绕过 poll/指纹闸冷却（上限放宽到 5 防风暴）。
    判定单源在 adapters/codebuddy_resident.evaluate_circuit；异常 fail-safe
    按未熔断处理（行为与改前一致，绝不拖垮值班员）。"""
    try:
        cr = _import_resident()
        evaluate = getattr(cr, "evaluate_circuit", None)
        if evaluate is None:
            return {"circuit_open": False}
        return evaluate(Path(repo_root), role, log_dir=q.log, now=now,
                        persist=persist, claim_ts=_role_claim_ts(q, role))
    except Exception:  # noqa: BLE001
        return {"circuit_open": False}


def _resident_spawn(role: str, content: str, q: qt.Queue, repo_root: Path,
                    *, tid: str | None = None, attempt: object = None,
                    fingerprint: str | None = None) -> dict:
    """常驻通道投递：固定 sid resume；pid 存活返回 skipped_duplicate（不重 spawn）。"""
    try:
        cr = _import_resident()
    except Exception as exc:  # noqa: BLE001
        return {"role": role, "ok": False, "channel": "codebuddy_resident",
                "detail": f"import: {exc}"}
    stamp = datetime.now(qt.TZ).strftime("%Y%m%dT%H%M%S")
    q.log.mkdir(parents=True, exist_ok=True)
    outpath = q.log / f"poll-{role}-{stamp}.log"
    info = cr.wake_resident(role, content, Path(repo_root),
                            fingerprint=fingerprint, log_path=outpath)
    if info.get("ok") and not info.get("skipped_duplicate"):
        sid = str(info.get("session_id") or "")
        if sid:
            _write_heartbeat(sid)
            _session_registry_append({
                "ts": datetime.now(qt.TZ).isoformat(timespec="seconds"),
                "session_id": sid, "role": role, "tid": tid, "attempt": attempt,
                "pid": info.get("pid"), "channel": "codebuddy_resident",
                "log": str(outpath),
            })
    return info


def _fingerprint(items) -> str:
    return hashlib.sha256("\n".join(sorted(str(x) for x in items)).encode()).hexdigest()[:16]


def _wake_gate_path(q: qt.Queue) -> Path:
    return q.state / "resident_wake_gate.json"


def _load_wake_gate(q: qt.Queue) -> dict:
    try:
        data = json.loads(_wake_gate_path(q).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_wake_gate(q: qt.Queue, gate: dict) -> None:
    try:
        q.state.mkdir(parents=True, exist_ok=True)
        p = _wake_gate_path(q)
        tmp = p.with_name(f".{p.name}.tmp{os.getpid()}")
        tmp.write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def check_wake_gate(q: qt.Queue, role: str, fingerprint: str,
                    now: datetime, cfg: dict, *,
                    circuit_open: bool = False,
                    actionable: bool = False,
                    progress: bool = False) -> tuple[bool, str, int]:
    """指纹闸判定（只读）：(allow, reason, count)。

    开发环境项 8（唤醒冷却挡任务治本）：冷却只防空转，不挡可行动任务。
      · 指纹变化 = 新条目 count=0，天然绕冷却立即唤醒；
      · actionable（有可行动待办且无人 在跑）：绕冷却立即唤醒，
        累计上限 max_wakes 保留防空转风暴（同指纹反复唤醒无进展达上限停+升级）；
      · progress（上次唤醒后已有 claim 等实质进展）：绕冷却且不受上限挡，
        record 时计数重置——干活中的长任务不被误判空转；
      · 非可行动（旧口径）：同指纹冷却内不唤醒。
    熔断期（circuit_open）：绕过冷却立即重试兜底模型，上限放宽到 5。
    """
    entry = _load_wake_gate(q).get(f"{role}|{fingerprint}") or {}
    count = int(entry.get("count") or 0)
    if progress:
        return True, "", 0
    max_wakes = int(cfg.get("max_wakes_per_fingerprint") or 3)
    if circuit_open:
        max_wakes = max(max_wakes, 5)
    if count >= max_wakes:
        return False, "max_wakes", count
    if circuit_open or actionable:
        return True, "", count
    last = qt.parse_iso(entry.get("last_wake_at"))
    cooldown = int(cfg.get("cooldown_s") or 1800)
    if last is not None and (now - last).total_seconds() < cooldown:
        return False, "cooldown", count
    return True, "", count


def _wake_progress(q: qt.Queue, role: str, fingerprint: str,
                   claim_ts: datetime | None) -> bool:
    """上次同指纹唤醒后该角色已有 claim（实质进展）→ True。"""
    if claim_ts is None:
        return False
    entry = _load_wake_gate(q).get(f"{role}|{fingerprint}") or {}
    last = qt.parse_iso(entry.get("last_wake_at"))
    return last is None or claim_ts > last


def record_wake_gate(q: qt.Queue, role: str, fingerprint: str,
                     now: datetime, cfg: dict, *, reset: bool = False) -> int:
    """成功唤醒后记账：同指纹 count+1。指纹变化 = 新条目（自动重置）；
    reset=True（上次唤醒后有实质进展）计数从 1 重起，不累计误判空转。"""
    gate = _load_wake_gate(q)
    key = f"{role}|{fingerprint}"
    entry = gate.get(key) or {}
    entry["count"] = 1 if reset else int(entry.get("count") or 0) + 1
    if reset:
        entry.pop("escalated", None)
    entry["last_wake_at"] = now.isoformat(timespec="seconds")
    gate[key] = entry
    # 剪枝：7 天未更新的旧指纹条目清掉，防无限膨胀
    cutoff = now - timedelta(days=7)
    gate = {k: v for k, v in gate.items()
            if (qt.parse_iso((v or {}).get("last_wake_at")) or now) >= cutoff}
    _save_wake_gate(q, gate)
    return entry["count"]


def _gate_escalate_once(q: qt.Queue, role: str, fingerprint: str) -> bool:
    """达上限升级只报一次 report_pm（防每分钟刷屏）。返回是否本次新升级。"""
    gate = _load_wake_gate(q)
    key = f"{role}|{fingerprint}"
    entry = gate.get(key) or {}
    if entry.get("escalated"):
        return False
    entry["escalated"] = True
    gate[key] = entry
    _save_wake_gate(q, gate)
    return True


def _role_inbox_dir(repo_root: Path, role: str) -> Path:
    env = (os.environ.get("FT_ROLE_INBOX_DIR") or "").strip()
    base = Path(env) if env else Path(repo_root) / "orchestrator/v1/state/role_inbox"
    return base / role


_HOLD_DIR_REL = Path("orchestrator/v1/state/hold")


def _card_meta(card: Path) -> dict:
    """读待办卡 JSON；损坏/异常 → {}（不阻断扫描）。"""
    try:
        import json as _json

        rec = _json.loads(card.read_text(encoding="utf-8"))
        return rec if isinstance(rec, dict) else {}
    except Exception:  # noqa: BLE001 卡片损坏按未知处理
        return {}


def _card_tid(card: Path) -> str:
    """从待办卡取单号：优先 JSON 的 task_id，回退文件名干。"""
    return str(_card_meta(card).get("task_id") or _card_meta(card).get("tid")
               or "").strip() or card.stem


def _hold_kind(repo_root: Path, tid: str) -> str | None:
    """读 state/hold/<tid>.md 的「类型：X」；无 hold / 解析不出 → None。"""
    if not tid:
        return None
    p = Path(repo_root) / _HOLD_DIR_REL / f"{tid}.md"
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"类型\s*[:：]\s*([A-Za-z_]+)", text)
    return m.group(1) if m else "unknown"


def _card_exclusion(repo_root: Path, stage: str, card: Path) -> str | None:
    """按 §十三 唯一判据返回排除原因；None = 可行动。

    - `user_pause` hold：任何卡均排除。
    - 其余均可行动：含 `test-review` 结案评审卡（签字人 PM/守门人
      按线别 sign close，05 §十五.10，不等用户）与 pm-review 卡
      （即使有 await_sign hold）。
    """
    meta = _card_meta(card)
    tid = str(meta.get("task_id") or meta.get("tid") or "").strip() or card.stem
    if _hold_kind(repo_root, tid) == "user_pause":
        return "user_pause"
    return None


def _resident_todo_items(role: str, q: qt.Queue, repo_root: Path, *,
                         dry_run: bool = False) -> list[Path]:
    """pm/guardian/supervisor 待办扫描（无待办 → 空 → 不唤醒）。

    可行动性（05 §十五.10）：仅 `user_pause` hold 排除；结案评审卡
    （test-review）是签字人可行动待办，按线别分流（pm 只扫 DS-*、
    guardian 只扫 SL-*），五步齐由签字人 sign close，不等用户；
    `pm_inbox` 顶层摘要不受影响。
    """
    items: list[Path] = []
    held = 0
    if role in ("pm", "guardian"):
        if role == "pm" and q.pm_inbox.is_dir():
            items += sorted(q.pm_inbox.glob("*.md"))  # 顶层未受理摘要（_accepted 不算）
        line_prefix = "DS-" if role == "pm" else "SL-"
        for stage in ("pm-review", "test-review"):
            d = Path(repo_root) / "orchestrator/v1/tasks" / stage
            if d.is_dir():
                for card in sorted(d.glob("*.json")):
                    reason = _card_exclusion(repo_root, stage, card)
                    if reason is not None:
                        held += 1
                        if not dry_run:
                            qt.log_line(q, "resident_wake_gate", role=role,
                                        tid=_card_tid(card), ticket=_card_tid(card),
                                        stage=stage, drop_reason=reason)
                        continue
                    if not _card_tid(card).startswith(line_prefix):
                        continue
                    items.append(card)
    inbox = _role_inbox_dir(repo_root, role)
    if inbox.is_dir():
        items += sorted(inbox.glob("*.md"))
    if held and not items:
        qt.log_line(q, "resident_wake_nothing", role=role, held_sign=held)
    return items


def _resident_todo_content(role: str, items: list[Path], repo_root: Path) -> str:
    rel = []
    for p in items:
        try:
            rel.append(str(p.relative_to(Path(repo_root))))
        except ValueError:
            rel.append(str(p))
    listing = "；".join(rel)
    if role in ("pm", "guardian"):
        who = "pm" if role == "pm" else "gk"
        return (f"【常驻唤醒·{ROLE_LABEL.get(role, role)}】有待处理件：{listing}。"
                "请逐件按五步推进（受理/粗评/派复核/打回/形式补齐）；"
                f"test-review 结案评审卡五步齐即由你 sign close --who {who} 结案"
                "（05 §十五.10，签字归 PM/守门人，不等用户）。无新件不要空转。"
                f"进度自报：动手前与每件处理完各跑 `.venv/bin/python "
                f"scripts/progress.py --role {role} --phase \"当前在处理什么\"`，"
                "显示在实时状态板 _queue/LIVE.md。")
    return (f"【常驻唤醒·{ROLE_LABEL.get(role, role)}】有待办指针：{listing}。"
            "请读指针文件按其指令处理，处理结果落盘回报；无新件不要空转。"
            f"进度自报：动手前跑 `.venv/bin/python scripts/progress.py "
            f"--role {role} --phase \"当前在处理什么\"`，显示在 _queue/LIVE.md。")


def resident_trigger_round(q: qt.Queue, repo_root: Path, *, dry_run: bool = False,
                           spawn: bool = True, now: datetime | None = None) -> list[dict]:
    """pm/guardian/supervisor 触发扫描：有待办才唤醒常驻会话（指纹闸防空转）。

    role_inbox 指针唤醒成功后移 _done/（防重复触发）；pm_inbox/review 卡片
    留待 PM 处理，指纹不变时靠冷却+上限闸防重唤醒风暴。
    """
    now = now or datetime.now(qt.TZ)
    repo_root = Path(repo_root)
    cfg = load_resident_config(repo_root)
    out: list[dict] = []
    if not spawn or not cfg.get("enabled"):
        return out
    for role in ("pm", "guardian", "supervisor"):
        if not _resident_active(role, repo_root, cfg):
            continue
        if _role_poll_head_type(role, repo_root) != "codebuddy_resident":
            continue
        items = _resident_todo_items(role, q, repo_root, dry_run=dry_run)
        # 已批准下一步（2027-01-01 治本）：无待办≠没活——该线票盘空且
        # 登记表有 pending 已批准下一步（前置已结案）→ 唤醒派单人派新单。
        # C-1 结案后 C-2 无人派的根因即待办扫描只认已有卡片/指针。
        next_steps = (ans.ready_steps(role, repo_root, q)
                      if not items and role in ("pm", "guardian") else [])
        if not items and not next_steps:
            continue  # 无待办且无已批准下一步不唤醒
        # 指纹认待办清单（阶段目录+文件名集合），不认 mtime：被唤醒会话
        # 自己改卡片 mtime 会让指纹每轮都变、指纹闸失效（2027-01-01 pm 实测）；
        # 但阶段流转（pm-review→test-review）是新可行动状态，必须变指纹绕冷却
        # （旧版只认文件名，阶段变了指纹不变 → 冷却/max 挡住签字待办，项 8）。
        fp = _fingerprint([f"{p.parent.name}/{p.name}" for p in items]
                          + [f"next:{s.get('id')}" for s in next_steps])
        circuit = _model_circuit(role, repo_root, q,
                                 persist=not dry_run, now=now)
        progress = _wake_progress(q, role, fp, _role_claim_ts(q, role))
        allow, reason, count = check_wake_gate(
            q, role, fp, now, cfg,
            circuit_open=bool(circuit.get("circuit_open")),
            actionable=True, progress=progress)
        rec = {"role": role, "items": [p.name for p in items],
               "next_steps": [s.get("id") for s in next_steps], "fingerprint": fp,
               "gate_count": count,
               "circuit_open": bool(circuit.get("circuit_open"))}
        if not allow:
            rec.update(ok=False, skipped=reason)
            if not dry_run:
                qt.log_line(q, "resident_wake_gate", role=role, fingerprint=fp,
                            reason=reason, count=count, items=rec["items"])
                if reason == "max_wakes" and _gate_escalate_once(q, role, fp):
                    qt.log_line(q, "report_pm", role=role, fingerprint=fp,
                                detail=(f"{role} 同一待办指纹已唤醒 {count} 次仍未清，"
                                        "停唤醒，请人工核"))
            out.append(rec)
            continue
        if dry_run:
            rec.update(ok=None, would_wake=True)
            out.append(rec)
            continue
        content = (_resident_todo_content(role, items, repo_root) if items
                   else ans.wake_content(role, next_steps))
        info = _resident_spawn(role, content, q, repo_root, fingerprint=fp)
        rec.update(ok=bool(info.get("ok")), channel=info.get("channel"),
                   detail=info.get("detail"),
                   skipped_duplicate=bool(info.get("skipped_duplicate")))
        if info.get("ok") and not info.get("skipped_duplicate"):
            rec["gate_count"] = record_wake_gate(q, role, fp, now, cfg,
                                                 reset=progress)
            # role_inbox 指针移 _done/（pm_inbox/review 卡片不动）
            inbox = _role_inbox_dir(repo_root, role)
            for p in items:
                if p.parent == inbox and p.is_file():
                    done_dir = inbox / "_done"
                    done_dir.mkdir(parents=True, exist_ok=True)
                    dst = done_dir / p.name
                    if dst.exists():
                        dst = done_dir / f"{p.stem}-{now.strftime('%H%M%S')}{p.suffix}"
                    try:
                        os.replace(p, dst)
                    except OSError:
                        pass
            qt.log_line(q, "resident_wake_sent", role=role, fingerprint=fp,
                        items=rec["items"], channel=info.get("channel"),
                        detail=info.get("detail"))
        elif info.get("ok"):
            qt.log_line(q, "resident_wake_busy", role=role, fingerprint=fp,
                        detail=info.get("detail"))
        else:
            qt.log_line(q, "resident_wake_failed", role=role, fingerprint=fp,
                        detail=info.get("detail"))
        out.append(rec)
    return out


def _dev_batch_content(tickets: list[dict]) -> str:
    """SYS-11 × 单常驻冲突解法（项 4，用户子代理定义）：dev 并行票不逐票
    唤醒（单常驻 pid 存活必 skipped_duplicate、指纹闸冷却还会挡第二票），
    改为一次唤醒 dev 主进程并列明全部并行票：主进程逐票 claim 登记
    （状态/骨架归主进程），再用 scripts/subagent_dispatch.py 自动启动
    子代理并行执行（子代理只执行、不 claim/seal/提交），回收结果后
    主进程统一逐票 seal。"""
    listing = "；".join(
        f"{t.get('tid')}.{t.get('attempt')}" for t in tickets)
    tids = " ".join(f"--ticket {t.get('tid')}" for t in tickets)
    return (
        f"【常驻唤醒·dev 并行批】本批 {len(tickets)} 张可并行票：{listing}。"
        "请先逐票 claim 登记 claimant（状态/骨架由你主进程负责），然后自动"
        "启动子代理并行执行：优先用你会话内的 Agent 子代理工具（一票一子代理，"
        "2027-01-01 实测支持并行）；原生子代理不可用时兜底跑 "
        f"python3 scripts/subagent_dispatch.py {tids}。"
        "子代理只执行、不 claim/seal/提交；回收各子代理结果、逐票核验后"
        "由你统一 seal。单票时亦可直接执行。无新件不要空转。")


def resident_heartbeat_round(repo_root: Path) -> list[str]:
    """常驻 pid 存活期间每轮刷新心跳（租约续期/判活同源）；pid 死则不刷。"""
    refreshed: list[str] = []
    try:
        cr = _import_resident()
        for role in RESIDENT_ROLES:
            st = cr.read_state(Path(repo_root), role)
            sid = str(st.get("session_id") or "")
            if sid and cr.pid_alive(st.get("pid")):
                _write_heartbeat(sid)
                refreshed.append(role)
    except Exception:  # noqa: BLE001 心跳刷新失败不拖垮值班员
        pass
    return refreshed


def _poll_via_app(role: str, content: str, repo_root: Path) -> dict:
    """通道②：zcode_app 常驻宿主（AR-077 A7 降为可选兜底；保留 M1 的会话解析修复）。

    M1（DEV-117）修复点：session 走 `adapters.loader.load_chain` 正路注入，不硬编码。
    content 非空时不触发 pointer_message、不写 delivered 日志，失败仅回 ok=False。
    detail 可辨识：no_registry / no_session / mode_inline / host_start_failed。
    """
    try:
        zc = _import_zcode_app()
    except Exception as exc:  # noqa: BLE001  环境不可用 → 交调用方落 poll_failed
        return {"role": role, "ok": False, "channel": "zcode_app", "detail": f"import: {exc}"}
    session, sdetail = _resolve_role_session(role)
    if not session:
        return {"role": role, "ok": False, "channel": "zcode_app", "detail": sdetail}
    zbin = os.environ.get("ZCODE_BIN", "").strip() or None
    try:
        ad = zc.ZcodeAppAdapter(session=session, binary=zbin, cwd=str(repo_root))
        res = ad._deliver_via_host(role, "-", "", "", content=content)
    except Exception as exc:  # noqa: BLE001
        return {"role": role, "ok": False, "channel": "zcode_app",
                "detail": f"host_start_failed: {exc!r}"}
    if res is None:  # inline 模式短路 / auto 模式宿主起不来
        detail = "mode_inline" if zc._env_mode() == "inline" else "host_start_failed"
        return {"role": role, "ok": False, "channel": "zcode_app", "detail": detail}
    if not res.ok:
        d = str(getattr(res, "detail", "") or "")
        if "宿主不可用" in d:
            d = "host_start_failed"
        return {"role": role, "ok": False, "channel": res.channel,
                "detail": d or "host_start_failed"}
    return {"role": role, "ok": True, "channel": res.channel,
            "detail": getattr(res, "detail", "")}


# 唤醒通道顺序（AR-077 A6/A7：worker 主通道 oneshot，常驻 app 仅可选兜底）
POLL_CHANNELS = ("zcode_oneshot", "zcode_app")
# DS-DEV-731 qa 灰度通道声明：链首 codebuddy_oneshot，失败回退 POLL_CHANNELS（仅 qa）。
POLL_CHANNELS_QA: tuple[str, ...] = ("codebuddy_oneshot", *POLL_CHANNELS)


def poll_role(role: str, q: qt.Queue, repo_root: Path, *, content: str | None = None,
              tid: str | None = None, attempt: object = None) -> dict:
    """向有票角色投一条 §二 模板消息（链式降级）。

    通道① oneshot（随用随建，worker 主渠道，AR-077 A6/A8）→ 通道② zcode_app
    （常驻宿主，可选兜底，M1 会话解析修复保留）→ 全链失败 ok=False。
    返回 {role, ok, channel, detail, attempts}；失败时 detail 取末通道原因（可辨识），
    attempts 留全链痕迹，由调用方据 ok 决定落 poll_sent / poll_failed（票留 inbox、不计 attempt）。
    `tid`/`attempt` 只用于 CodeBuddy 会话登记（C3 单飞 / C4 归档），不改变消息内容。
    """
    if content is None:
        content = msg_poll(role)
    attempts: list[dict] = []
    head = _role_poll_head_type(role, repo_root)
    # 2027-01-01 常驻：链首 codebuddy_resident 且灰度含该角色 → 先唤醒常驻会话，
    # 失败回退原链（只影响新唤醒，不干扰在跑 claimed 票的会话）。
    if head == "codebuddy_resident" and _resident_active(role, repo_root):
        info = _resident_spawn(role, content, q, repo_root, tid=tid, attempt=attempt)
        attempts.append(info)
        if info["ok"]:
            return {**info, "attempts": attempts}
    # DS-DEV-731：qa 链首为 codebuddy_oneshot 时先走 CodeBuddy，失败回退 zcode 链。
    if head == "codebuddy_oneshot":
        info = _codebuddy_spawn(role, content, q, repo_root, tid=tid, attempt=attempt)
        attempts.append(info)
        if info["ok"]:
            return {**info, "attempts": attempts}
    info = _oneshot_spawn(role, content, q, repo_root)
    attempts.append(info)
    if not info["ok"]:
        info = _poll_via_app(role, content, repo_root)
        attempts.append(info)
    if info["ok"]:
        return {**info, "attempts": attempts}
    return {"role": role, "ok": False, "channel": info["channel"],
            "detail": info["detail"], "attempts": attempts}


# --------------------------------------------------------------------------- #
# SYS-11（DS-DEV-741）：自动多会话并行投递
#   可投数 = min(上限 − 在手数, inbox 中与在手票不冲突的票数)
#   上限配置化（config/parallel_dispatch.yaml）· 冲突判定调 SYS-10 · 熔断联动 SYS-9
# --------------------------------------------------------------------------- #
PARALLEL_CONFIG_PATH = _HERE.parent / "config" / "parallel_dispatch.yaml"
PARALLEL_NO_MULTI_ROLES = frozenset({"pm", "guardian", "supervisor"})
PARALLEL_DEFAULT_THRESHOLD = 2


def load_parallel_config(path: Path | None = None) -> dict:
    """读 config/parallel_dispatch.yaml；缺失/坏文件 → 默认关（fail-safe，零行为变化）。"""
    p = Path(path) if path is not None else PARALLEL_CONFIG_PATH
    out = {"enabled": False, "gray_roles": [], "limits": {},
           "inbox_multi_threshold": PARALLEL_DEFAULT_THRESHOLD}
    try:
        if not p.is_file():
            return out
        import yaml
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            return out
    except Exception:  # noqa: BLE001
        return out
    out["enabled"] = bool(raw.get("enabled", False))
    gr = raw.get("gray_roles") or []
    if isinstance(gr, (list, tuple)):
        out["gray_roles"] = [str(x) for x in gr]
    lim = raw.get("limits") or {}
    if isinstance(lim, dict):
        clean: dict[str, int] = {}
        for k, v in lim.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            clean[str(k)] = max(0, int(v))
        out["limits"] = clean
    thr = raw.get("inbox_multi_threshold", PARALLEL_DEFAULT_THRESHOLD)
    if isinstance(thr, (int, float)) and not isinstance(thr, bool):
        out["inbox_multi_threshold"] = max(1, int(thr))
    return out


def _import_conflict_check():
    """加载 scripts/conflict_check.py（SYS-10 产物，只读调用；按路径 spec 加载）。"""
    import importlib.util
    path = qt.REPO_ROOT / "scripts" / "conflict_check.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("conflict_check_sys10", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _role_parallel_limit(pcfg: dict, role: str) -> int:
    """角色并行上限：pm/guardian/supervisor 恒 0（制衡与单派单人原则）；未配置默认 1。"""
    if role in PARALLEL_NO_MULTI_ROLES:
        return 0
    v = (pcfg.get("limits") or {}).get(role, 1)
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 1


def _parallel_active(pcfg: dict, role: str) -> bool:
    """灰度闸门：enabled 且角色在 gray_roles 白名单且上限 > 1。"""
    return (bool(pcfg.get("enabled"))
            and role in (pcfg.get("gray_roles") or [])
            and _role_parallel_limit(pcfg, role) > 1)


def _ticket_conflict_ann(ticket: dict) -> dict | None:
    """票 → 其派单件 conflict 机读标注；缺/非法/指针不存在 → None（调用方 fail-closed）。"""
    ptr = ticket.get("pointer")
    if not ptr:
        return None
    p = Path(ptr)
    if not p.is_absolute():
        p = qt.REPO_ROOT / p
    cc = _import_conflict_check()
    if cc is None:
        return None
    try:
        return cc.load_dispatch(p)
    except Exception:  # noqa: BLE001
        return None


def _tickets_conflict(ticket: dict, other: dict,
                      cache: dict | None = None) -> tuple[bool, str]:
    """SYS-11 冲突判定：调用 SYS-10 conflict_check.pair_conflict。

    返回 (conflict, reason)。fail-closed：任一方缺/非法 conflict 块 → 不可并行。
    """
    def _ann(t: dict) -> dict | None:
        key = f"{t.get('tid')}|{t.get('pointer')}"
        if cache is not None and key in cache:
            return cache[key]
        ann = _ticket_conflict_ann(t)
        if cache is not None:
            cache[key] = ann
        return ann

    ann_a, ann_b = _ann(ticket), _ann(other)
    if ann_a is None or ann_b is None:
        return True, "missing_conflict_block"
    cc = _import_conflict_check()
    if cc is None:
        return True, "conflict_check_unavailable"
    try:
        reasons = cc.pair_conflict(ann_a, ann_b)
    except Exception:  # noqa: BLE001
        return True, "pair_conflict_error"
    if reasons:
        return True, "; ".join(str(x) for x in reasons)[:200]
    return False, ""


# --------------------------------------------------------------------------- #
# 计划（dry-run 可读）
# --------------------------------------------------------------------------- #
def plan_round(q: qt.Queue, ledger: dict, cooldown_s: int, now: datetime,
               no_spawn: bool, parallel_cfg: dict | None = None,
               repo_root: Path | None = None) -> tuple[list[dict], dict]:
    """返回 (candidates, inbox_by_role)。

    v2（DS-DEV-361 T1）：不再 spawn 一次性会话；改为按 role 分组对**有票**的角色
    生成一条「投轮询」候选。`no_spawn` 参数保留为兼容 no-op（灰度时传 True 即静默）。
    candidates 每项：{role, ticket(代表性票), key, claimed_count, inbox_count}；
    冷却按 role 粒度（POLL_COOLDOWN_DEFAULT），同角色冷却内跳过并留痕 poll_cooldown。
    """
    inbox_by_role: dict[str, list[dict]] = {r: [] for r in qt.ROLES}
    pcfg = parallel_cfg if parallel_cfg is not None else load_parallel_config()
    _repo = Path(repo_root) if repo_root is not None else qt.REPO_ROOT
    _circuit_cache: dict[str, bool] = {}

    def _circuit_open(role: str) -> bool:
        # 模型熔断（只读判定，不落盘）：熔断期绕过 poll 冷却立即重试兜底模型。
        if role not in _circuit_cache:
            _circuit_cache[role] = bool(
                _model_circuit(role, _repo, q, now=now).get("circuit_open"))
        return _circuit_cache[role]
    for t in qt.iter_tickets(q.inbox):
        r = t.get("role")
        if r in inbox_by_role:
            inbox_by_role[r].append(t)
    claimed_counts = {r: len(qt.iter_tickets(q.claimed_role(r))) for r in qt.ROLES}

    candidates: list[dict] = []
    if not no_spawn:
        for role in qt.ROLES:
            tickets = qt.ordered(inbox_by_role[role])
            if not tickets:
                continue  # 无票不打扰
            best = tickets[0]
            # C2（DS-DEV-733）：seal 失败退避期内不唤醒、不重投（优先于单飞锁——
            # 退避是「上一轮刚失败」的强信号，应比「有在飞会话」更安静）。
            blocked, remain, btid = _seal_backoff_block(q, role, now.timestamp())
            if blocked:
                qt.log_line(q, "poll_seal_backoff", role=role, tid=btid,
                            remain_s=int(remain),
                            detail="seal 失败退避期内 → 本轮不唤醒")
                continue
            # ---- SYS-11（DS-DEV-741）：并行投递分支 ----
            # 仅当 enabled=true 且 role ∈ gray_roles 且 上限>1 且 inbox 票数 ≥ 阈值时生效；
            # 其余情况走下方原单飞路径（灰度关 = 零行为变化）。
            limit = _role_parallel_limit(pcfg, role)
            live_now = _live_claimed_tickets(q, role)
            threshold = int(pcfg.get("inbox_multi_threshold", PARALLEL_DEFAULT_THRESHOLD))
            parallel_on = _parallel_active(pcfg, role)
            if parallel_on and len(tickets) >= threshold:
                cap = limit - len(live_now)
                ann_cache: dict = {}
                selected: list[dict] = []
                conflict_skipped: list[str] = []
                cooldown_skipped: list[str] = []
                limit_skipped: list[str] = []
                if cap <= 0:
                    limit_skipped = [t.get("tid") for t in tickets]
                    qt.log_line(q, "poll_claimed_busy", role=role,
                                tid=live_now[0].get("tid") if live_now else None,
                                claimed_live=len(live_now), inbox_count=len(tickets),
                                detail="SYS-11 并行上限已满（claimed 未 seal）→ 本轮不唤醒")
                else:
                    for t in tickets:
                        tid_t = t.get("tid")
                        key_t = f"poll|{role}|{tid_t}|{t.get('attempt')}"
                        ts = qt.parse_iso(ledger.get(key_t))
                        if ts is not None and (now - ts).total_seconds() < cooldown_s:
                            # 项 8：冷却只防空转。票仍在 inbox 且并行槽位有空
                            # （cap>0、非在飞票）= 可行动，立即投，不等冷却；
                            # 重复投由 claimed/单飞/冲突判定防，不靠冷却挡。
                            qt.log_line(q, "poll_cooldown_bypass", role=role,
                                        tid=tid_t,
                                        detail=("模型熔断（已切兜底）→ 绕过同票冷却重试"
                                                if _circuit_open(role) else
                                                "可行动票且并行槽位有空 → 绕过同票冷却立即投"))
                        if len(selected) >= cap:
                            limit_skipped.append(tid_t)
                            continue
                        bad = ""
                        for other in list(live_now) + selected:
                            is_c, reason = _tickets_conflict(t, other, ann_cache)
                            if is_c:
                                bad = reason
                                break
                        if bad:
                            conflict_skipped.append(tid_t)
                            continue
                        selected.append(t)
                    if not selected and live_now:
                        qt.log_line(q, "poll_claimed_busy", role=role,
                                    tid=live_now[0].get("tid"),
                                    claimed_live=len(live_now), inbox_count=len(tickets),
                                    detail="在飞票与 inbox 票冲突 → 本轮不唤醒")
                for idx, t in enumerate(selected):
                    key_t = f"poll|{role}|{t.get('tid')}|{t.get('attempt')}"
                    candidates.append({"role": role, "ticket": t, "key": key_t,
                                       "claimed_count": claimed_counts.get(role, 0),
                                       "inbox_count": len(tickets),
                                       "parallel": True, "slot": idx})
                skipped: dict = {}
                if limit_skipped:
                    skipped["limit"] = limit_skipped
                if conflict_skipped:
                    skipped["conflict"] = conflict_skipped
                if cooldown_skipped:
                    skipped["cooldown"] = cooldown_skipped
                qt.log_line(q, "poll_parallel", role=role, claimed_live=len(live_now),
                            limit=limit, new_opened=len(selected),
                            inbox_count=len(tickets), skipped=skipped,
                            detail=("SYS-11 并行投递（上限内、不冲突）" if selected
                                    else "SYS-11 无可并行票"))
                if conflict_skipped:
                    qt.log_line(q, "poll_parallel_conflict", role=role,
                                skipped=conflict_skipped,
                                detail="与在飞/已选票冲突或 conflict 块缺失 → 不并行")
                continue
            # ---- 原单飞路径（灰度关 / 非灰度角色 / 票数不足阈值）----
            qt.log_line(q, "poll_parallel", role=role, claimed_live=len(live_now),
                        limit=limit, new_opened=0, inbox_count=len(tickets),
                        skipped={("gray_off" if not parallel_on else "threshold"):
                                 [t.get("tid") for t in tickets]},
                        detail=("灰度关/未启用 → 单飞串行（与基线一致）" if not parallel_on
                                else "inbox 票数低于多开阈值 → 走单飞串行"))
            # C3（DS-DEV-733）：同角色已有「活 claimant 且未 seal」的票 → 单飞锁拒绝重投。
            # 这是「同一票单飞」的可执行形态：唤醒消息按角色投递（协议 v2 §二 不带单号），
            # 因此锁粒度落在角色——角色已有在飞会话时，不再起第二个会话。
            live = _live_claimed_tickets(q, role)
            if live:
                # 713/361 合同：保留 poll_claimed_busy 事件（T2 断言）；
                # 733 C3 单飞锁：同时留 poll_single_flight（R4 断言）。
                qt.log_line(q, "poll_claimed_busy", role=role,
                            tid=live[0].get("tid"), claimed_live=len(live),
                            inbox_count=len(tickets),
                            detail="同角色已有在飞会话（claimed 未 seal）→ 单飞锁拒绝唤醒")
                qt.log_line(q, "poll_single_flight", role=role,
                            tid=live[0].get("tid"), claimed_live=len(live),
                            inbox_count=len(tickets),
                            detail="同角色已有在飞会话（claimed 未 seal）→ 单飞锁拒绝唤醒")
                continue
            # 冷却按角色粒度：同角色在同一 poll 冷却窗口内只投一次
            key = f"poll|{role}"
            last = qt.parse_iso(ledger.get(key))
            in_cd = bool(last) and (now - last).total_seconds() < cooldown_s
            if in_cd:
                # D-1（DS-DEV-713）：冷却只防「同角色重复打扰」，不防「该角色确实还有
                # 未领的票」。判据二选一（T1/T2）：
                #  · 该角色有已领（claimed）且未 seal 的票 → 会话正在跑 → 不重复唤醒
                #    （不白起、不堆进程，T2）；
                #  · 无活 claimed 且 inbox 仍有票 → 穿透冷却照常投（T1：下一轮 cron ≤1min
                #    即被唤醒，不必等 1800s）。
                claimed_open = _claimed_open_count(q, role)
                if claimed_open > 0 and not _circuit_open(role):
                    qt.log_line(q, "poll_claimed_busy", role=role,
                                inbox_count=len(tickets), claimed_open=claimed_open,
                                detail="claimed 未 seal（正在干活）→ 本轮不唤醒")
                    continue
                qt.log_line(q, "poll_cooldown_bypass", role=role,
                            inbox_count=len(tickets),
                            detail=("模型熔断（已切兜底）→ 绕过 poll 冷却重试"
                                    if claimed_open > 0 else
                                    "D-1：inbox 有票且无活 claimed → 穿透冷却投"))
            # 冷却外 → 原行为不变（T3 单票回归：票领走后 inbox 空 → 上方「无票不打扰」）。
            candidates.append({"role": role, "ticket": best, "key": key,
                               "claimed_count": claimed_counts.get(role, 0),
                               "inbox_count": len(tickets)})
    candidates.sort(key=lambda c: qt.order_key(c["ticket"]))
    return candidates, inbox_by_role


# --------------------------------------------------------------------------- #
# C3/C4（DS-DEV-733）：单飞锁 / seal 失败退避 / 会话登记与归档
# --------------------------------------------------------------------------- #
def _claimed_tickets(q: qt.Queue, role: str) -> list[dict]:
    try:
        return list(qt.iter_tickets(q.claimed_role(role)))
    except OSError:
        return []


def _live_claimed_tickets(q: qt.Queue, role: str) -> list[dict]:
    """C3：该角色 claimed/ 下「活 claimant 且未盖章」的票（单飞锁判据）。

    claimant 为 `hand@*` 等不可判形态时按「在飞」处理（宁可不唤醒，也不重复起会话）；
    只有明确判死（probe 返回 False）的票才允许重新唤醒。
    """
    live: list[dict] = []
    for t in _claimed_tickets(q, role):
        if _attempt_sealed(q, t.get("tid"), t.get("attempt")):
            continue
        if probe_claimant(t.get("claimant"), t.get("lease_until")) is False:
            continue
        live.append(t)
    return live


def _seal_backoff_block(q: qt.Queue, role: str,
                        now_epoch: float | None = None) -> tuple[bool, float, str | None]:
    """C2：该角色 claimed/ 是否有票处于 seal 失败退避期；返回 (blocked, 剩余秒, tid)。"""
    now = time.time() if now_epoch is None else now_epoch
    best = 0.0
    tid: str | None = None
    for t in _claimed_tickets(q, role):
        rem = qt.seal_fail_backoff_remaining(t, now)
        if rem > best:
            best, tid = rem, t.get("tid")
    return best > 0, best, tid


def _registry_path() -> Path:
    return _oneshot_state_dir() / "sessions.jsonl"


def _manifest_path() -> Path:
    return _oneshot_state_dir() / "archive_manifest.jsonl"


def _session_registry_append(rec: dict) -> None:
    try:
        p = _registry_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _session_registry_entries() -> list[dict]:
    p = _registry_path()
    if not p.is_file():
        return []
    out: list[dict] = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and rec.get("session_id"):
            out.append(rec)
    return out


def _session_registry_find(session_id: str) -> dict | None:
    for rec in reversed(_session_registry_entries()):
        if rec.get("session_id") == session_id:
            return rec
    return None


def _session_registry_remove(session_id: str) -> bool:
    p = _registry_path()
    if not p.is_file():
        return False
    keep = [r for r in _session_registry_entries() if r.get("session_id") != session_id]
    try:
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep),
                     encoding="utf-8")
        return True
    except OSError:
        return False


def _codebuddy_session_files(session_id: str) -> list[Path]:
    """best-effort 定位 `~/.codebuddy/projects/*/<session_id>.*`（仅精确匹配会话 id）。"""
    home = (os.environ.get("FT_CODEBUDDY_HOME") or "").strip() or str(Path.home() / ".codebuddy")
    found: list[Path] = []
    proj = Path(home) / "projects"
    if not proj.is_dir():
        return found
    for d in proj.iterdir():
        if not d.is_dir():
            continue
        try:
            for p in d.iterdir():
                if p.is_file() and p.stem == session_id:
                    found.append(p)
        except OSError:
            continue
    return found


def _pid_alive(pid: object) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (ProcessLookupError, ValueError, TypeError):
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _archive_session(session_id: str, *, tid: str | None, reason: str,
                     role: str | None = None) -> dict | None:
    """C4：归档已结束会话 —— 清心跳 + 摘登记 + 删会话记录 + manifest 留痕。

    只处理 `session_id` 精确匹配的会话；重复归档（无心跳且无登记）幂等返回 None。
    `removed` 记录被删的 CodeBuddy 会话记录文件（找不到则为空列表，不算失败）。
    """
    if _is_resident_sid(session_id):
        return None  # 常驻会话绝不归档删记录（跨任务续聊靠它）
    hb = _heartbeat_path(session_id)
    reg = _session_registry_find(session_id)
    if not hb.is_file() and reg is None:
        return None
    removed: list[str] = []
    for f in _codebuddy_session_files(session_id):
        try:
            f.unlink()
            removed.append(str(f))
        except OSError:
            pass
    _clear_heartbeat(session_id)
    _session_registry_remove(session_id)
    entry = {
        "ts": datetime.now(qt.TZ).isoformat(timespec="seconds"),
        "session_id": session_id,
        "tid": tid or (reg or {}).get("tid"),
        "role": role or (reg or {}).get("role"),
        "reason": reason,
        "removed": removed,
    }
    try:
        p = _manifest_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return entry


def _find_claimed_by_tid(q: qt.Queue, tid: str | None) -> list[dict]:
    if not tid:
        return []
    out: list[dict] = []
    for role in qt.ROLES:
        for t in _claimed_tickets(q, role):
            if t.get("tid") == tid:
                out.append(t)
    return out


def _seal_fail_isolate_round(q: qt.Queue, dry_run: bool = False) -> list[dict]:
    """C2：`seal_fail_count >= SEAL_FAIL_MAX_COUNT` 的 claimed 票 → `_queue/bad/`。

    隔离后不再被任何轮询范围扫到（停止每分钟重投），并留 `seal_fail_isolated` +
    `report_pm` 事件、归档对应会话。dry_run 只返回计划、不动盘。
    """
    out: list[dict] = []
    for role in qt.ROLES:
        for t in _claimed_tickets(q, role):
            try:
                cnt = int(t.get("seal_fail_count", "0") or 0)
            except (TypeError, ValueError):
                cnt = 0
            if cnt < qt.SEAL_FAIL_MAX_COUNT:
                continue
            # DS-DEV-736 C1/C5：last_seal_fail 全为纯形式项 → 不隔离入 bad
            # （历史计数可能含纯形式，受理补齐即可，不销票）。
            note = str(t.get("last_seal_fail") or "")
            items = [x.strip() for x in note.split(";") if x.strip()]
            if items and all(qt.classify_check_result(
                    {"item": x, "detail": ""}) == "form" for x in items):
                continue
            src = Path(t["_path"])
            rec = {"role": role, "tid": t.get("tid"), "attempt": t.get("attempt"),
                   "count": cnt, "to": f"bad/{src.name}"}
            if dry_run:
                out.append(rec)
                continue
            dst = q.bad / src.name
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dst)
            except OSError:
                continue
            qt.log_line(q, "seal_fail_isolated", tid=t.get("tid"), count=cnt,
                        detail=f"seal_fail_count={cnt} 达上限 → bad/{src.name}")
            qt.log_line(q, "report_pm", tid=t.get("tid"),
                        detail=f"seal 连续失败 {cnt} 次，票已隔离 bad/，请 PM 处置")
            sid = _session_id_of(t.get("claimant"))
            if sid:
                _archive_session(sid, tid=t.get("tid"), reason="seal_fail_isolated",
                                 role=role)
            out.append(rec)
    return out


def cleanup_round(q: qt.Queue, dry_run: bool = False,
                  no_ticket_grace_s: int = 600) -> list[dict]:
    """C4：清理已结束会话，只留「在飞」与「无票但仍在跑」的会话。

    归档条件（任一）：
      1. 有 tid 且该票已不在 claimed/ —— 已 seal / 已结案 / 已被判死回盘 / 已隔离；
      2. 票仍在 claimed/ 但 claimant 已不是本会话 —— 被重投或接手（孤儿会话）；
      3. 无 tid（无票轮询会话）且进程已退、心跳超过 grace —— 无票返回。
    在飞（票在 claimed/ 且 claimant 仍是 `sid-<session>`）→ 跳过，不归档不删除。
    """
    out: list[dict] = []
    d = _oneshot_state_dir()
    if not d.is_dir():
        return out
    now = time.time()
    for hpath in sorted(d.glob("*.heartbeat")):
        sid = hpath.stem
        if _is_resident_sid(sid):
            continue  # 常驻会话不进清理归档
        reg = _session_registry_find(sid) or {}
        tid = reg.get("tid")
        reason: str | None = None
        claimed = _find_claimed_by_tid(q, tid)
        if tid and not claimed:
            reason = "ticket_released"
            if (q.bad / f"{tid}.{reg.get('attempt')}.md").is_file():
                reason = "ticket_isolated"
            elif (q.outbox / f"{tid}.{reg.get('attempt')}" /
                  f"DONE_{tid}.md").is_file():
                reason = "ticket_sealed"
        elif tid and claimed:
            cur = claimed[0]
            if _attempt_sealed(q, tid, reg.get("attempt")):
                reason = "ticket_sealed"
            elif (cur.get("claimant") or "").strip() != f"sid-{sid}":
                reason = "orphan_claimant"
        elif not tid:
            pid = reg.get("pid")
            hb = _parse_heartbeat(sid) or 0.0
            if not (pid and _pid_alive(pid)) and (now - hb) >= no_ticket_grace_s:
                reason = "no_ticket_exit"
        if not reason:
            continue
        # R5 硬约束：在飞会话一律不归档，唯一例外是「票已盖章」——已结案会话允许收尾。
        # 判「在飞」= 登记 pid 仍活，或心跳仍在 grace 窗口内（`setsid -f` 的 pid 是
        # 立即退出的父进程，不能单独作为存活信号，故以心跳兜底）。
        pid = reg.get("pid")
        alive = bool(pid) and _pid_alive(pid)
        hb_age = now - (_parse_heartbeat(sid) or 0.0)
        in_flight = alive or hb_age < no_ticket_grace_s
        if in_flight and reason != "ticket_sealed":
            continue
        rec = {"session_id": sid, "tid": tid, "reason": reason, "role": reg.get("role")}
        if not dry_run:
            _archive_session(sid, tid=tid, reason=reason, role=reg.get("role"))
        out.append(rec)
    return out



# --------------------------------------------------------------------------- #
# 模型健康熔断（SYS-9 · scripts/model_health.py）
# --------------------------------------------------------------------------- #
def _import_model_health():
    """加载 scripts/model_health.py（按路径 spec 加载，测试/脚本两种入口都能用）。"""
    import importlib.util
    path = qt.REPO_ROOT / "scripts" / "model_health.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("model_health_sys9", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _role_claim_ts(q: qt.Queue, role: str) -> datetime | None:
    """该角色最近一次认领时间（claimed/ 票面 claimed_at 最大值）。"""
    best = None
    for t in qt.iter_tickets(q.claimed_role(role)):
        ts = qt.parse_iso(t.get("claimed_at"))
        if ts is not None and (best is None or ts > best):
            best = ts
    return best


def _latest_poll_log(q: qt.Queue, role: str) -> str | None:
    """该角色最近一次投递日志（`_oneshot_spawn` 写的 poll-<role>-<stamp>.log）。"""
    d = q.log
    if not d.is_dir():
        return None
    files = [p for p in d.glob(f"poll-{role}-*.log") if p.is_file()]
    if not files:
        return None
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return str(files[0])


def apply_circuit(mh, qroot: Path, cfg: dict, candidates: list[dict], now: datetime) -> tuple[list[dict], list[dict]]:
    """按熔断状态过滤本轮投递候选。

    open → 整轮不投（票留 inbox）；half_open → 只放行一条探活；其余原样保留。
    返回 (kept, skipped)，skipped 供日志留痕（poll_circuit_open / poll_half_open）。
    """
    kept: list[dict] = []
    skipped: list[dict] = []
    probed: set[str] = set()
    for c in candidates:
        role = c["role"]
        st = mh.read_state(qroot, role)
        eff = mh.trip_status(st, cfg, now)
        if eff == "open":
            skipped.append({"role": role, "state": "open", "reason": "circuit_open",
                            "tid": (c.get("ticket") or {}).get("tid"),
                            "inbox_count": c.get("inbox_count", 0),
                            "deaths": st.get("deaths", 0)})
            continue
        if eff == "half_open":
            if role in probed:
                skipped.append({"role": role, "state": "half_open",
                                "reason": "half_open_probe_used",
                                "tid": (c.get("ticket") or {}).get("tid"),
                                "inbox_count": c.get("inbox_count", 0),
                                "deaths": st.get("deaths", 0)})
                continue
            probed.add(role)
            skipped.append({"role": role, "state": "half_open", "reason": "probe",
                            "inbox_count": c.get("inbox_count", 0),
                            "deaths": st.get("deaths", 0)})
        kept.append(c)
    return kept, skipped


# --------------------------------------------------------------------------- #
# 租约心跳续期（DS-DEV-736 尾项）：心跳新鲜自动延长 lease_until
# --------------------------------------------------------------------------- #
def lease_renew_round(q: qt.Queue, dry_run: bool = False,
                      now: datetime | None = None) -> list[dict]:
    """claimed 票心跳新鲜且租约过期/剩余不足半程 → lease_until += LEASE_HOURS。

    在 reclaim/expire 判定前执行：会话还活着就不因墙钟租约被回收；心跳
    过期后不再续期，照常判死/超时回收（不无限续命）。probe_claimant 的
    「租约过期即死」语义不变——续期发生在判死之前，把 lease 推到未来。
    """
    out: list[dict] = []
    now = now or datetime.now(qt.TZ)
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            hb = _claimant_heartbeat_ts(t.get("claimant"))
            if hb is None or (time.time() - hb) > HEARTBEAT_TTL_S:
                continue
            lease = qt.parse_iso(t.get("lease_until"))
            if lease is not None and (lease - now).total_seconds() > qt.LEASE_HOURS * 1800:
                continue
            new_lease = (now + timedelta(hours=qt.LEASE_HOURS)).isoformat(timespec="seconds")
            try:
                cnt = int(t.get("lease_renew_count", "0") or 0) + 1
            except (TypeError, ValueError):
                cnt = 1
            rec = {"tid": t.get("tid"), "role": role, "attempt": t.get("attempt"),
                   "claimant": t.get("claimant"), "lease_until": new_lease,
                   "lease_renew_count": cnt}
            if dry_run:
                rec["dry_run"] = True
                out.append(rec)
                continue
            src = Path(t["_path"])
            fm, body = qt.split_frontmatter(src.read_text(encoding="utf-8"))
            fm["lease_until"] = new_lease
            fm["lease_renew_count"] = str(cnt)
            fm["lease_renewed_at"] = now.isoformat(timespec="seconds")
            qt.write_ticket(src, fm, body)
            qt.log_line(q, "lease_renewed", **rec)
            out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# 超时回盘
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# 卡死检测（2027-01-01 实证：dev 会话 pgrep -f 自匹配死等逾 1 小时，
# reclaim 只查死 claimant、租约 2h 兜底太慢）：claimed 票领取已久且
# outbox 交付目录长时间无文件更新 → 疑似活着但卡死，只报警升级
# （stall_suspected + report_pm），不自动杀/回收，防误杀长任务；
# 处置（核 claimant 进程、回收重投）归人/守门人。每进度纪元只报一次。
# --------------------------------------------------------------------------- #
STALL_THRESHOLD_S = 2700  # 45min：长于单次 screen 实测（约 21-45min）


def stall_round(q: qt.Queue, now: datetime, dry_run: bool,
                threshold_s: int = STALL_THRESHOLD_S) -> list[dict]:
    """扫 claimed/ 探「活着但无进展」：claimed_at 与 outbox 最新 mtime
    双判据均超阈值才报警；dry_run 只返回计划、不落日志不写状态。"""
    out: list[dict] = []
    state_path = q.state / "stall_reported.json"
    reported: dict = {}
    try:
        reported = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(reported, dict):
            reported = {}
    except Exception:  # noqa: BLE001 状态坏了按未报处理，不拖垮值班员
        reported = {}
    changed = False
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            claimed_at = qt.parse_iso(t.get("claimed_at"))
            if claimed_at is None:
                continue
            claimed_age_s = (now - claimed_at).total_seconds()
            if claimed_age_s < threshold_s:
                continue
            tid, attempt = t.get("tid"), t.get("attempt")
            last_progress = claimed_at.timestamp()
            outdir = q.outbox / f"{tid}.{attempt}"
            if outdir.is_dir():
                for fp in outdir.rglob("*"):
                    try:
                        last_progress = max(last_progress, fp.stat().st_mtime)
                    except OSError:
                        continue
            idle_s = now.timestamp() - last_progress
            if idle_s < threshold_s:
                continue
            rec = {"tid": tid, "role": role, "attempt": attempt,
                   "claimed_age_s": int(claimed_age_s), "idle_s": int(idle_s),
                   "last_progress": datetime.fromtimestamp(
                       last_progress, qt.TZ).isoformat()}
            key = f"{tid}.{attempt}"
            if reported.get(key) == int(last_progress):
                rec["already_reported"] = True
                out.append(rec)
                continue
            out.append(rec)
            if dry_run:
                continue
            qt.log_line(q, "stall_suspected", tid=tid, role=role,
                        attempt=attempt, idle_s=int(idle_s),
                        detail="claimed 已久且 outbox 无更新，疑似会话卡死，"
                               "请人工核 claimant 进程")
            qt.log_line(q, "report_pm", tid=tid, role=role,
                        reason=f"疑似卡死：{int(idle_s // 60)} 分钟无交付进展"
                               "（只报警，未自动回收）")
            reported[key] = int(last_progress)
            changed = True
    if changed and not dry_run:
        q.state.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(reported, ensure_ascii=False,
                                         indent=2), encoding="utf-8")
    return out


def expire_round(q: qt.Queue, now: datetime, dry_run: bool) -> list[dict]:
    lease_renew_round(q, dry_run=dry_run, now=now)  # 心跳新鲜先续期，不误回收
    out = []
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            lease = qt.parse_iso(t.get("lease_until"))
            # K-2（DS-DEV-359 M5）：lease 缺失/坏值不再默认过期——
            # claimant/lease_until 双缺失 → lease_invalid 跳过（防误杀新 claim 单）；
            # claimant 在场但 lease 缺失 → 同样记 lease_invalid（合法 claim 必带 lease_until）。
            if t.get("claimant") in (None, ""):
                if lease is None:
                    qt.log_line(q, "lease_invalid", tid=t.get("tid"), role=role,
                                reason="claimant_missing_and_lease_missing")
                    continue
            elif lease is None:
                qt.log_line(q, "lease_invalid", tid=t.get("tid"), role=role,
                            reason="claimant_present_but_lease_missing")
            if lease is not None and lease >= now:
                continue
            # K-3（DS-DEV-359 M6）：timed_out 流水行单独落——超时判定即留痕
            # （区别于 lease_expired/expire_move 的"已处置"流水），便于复盘
            # 「哪张单在何时被判定超时」。dry-run 同落（判定事实，与是否移动无关）。
            qt.log_line(q, "timed_out", tid=t.get("tid"), role=role,
                        lease_until=str(t.get("lease_until") or ""),
                        now=now.isoformat())
            src = Path(t["_path"])
            cnt = int(t.get("lease_expired_count", "0") or 0) + 1
            rec = {"tid": t.get("tid"), "role": role, "attempt": t.get("attempt"),
                   "count": cnt, "to_bad": cnt >= qt.EXPIRE_LIMIT}
            if dry_run:
                rec["dry_run"] = True
                out.append(rec)
                continue
            fm, body = qt.split_frontmatter(src.read_text(encoding="utf-8"))
            fm["lease_expired_count"] = str(cnt)
            fm.pop("claimant", None)
            fm.pop("lease_until", None)
            fm.pop("claimed_at", None)
            qt.log_line(q, "lease_expired", tid=t.get("tid"), role=role,
                        attempt=t.get("attempt"), count=cnt)
            if cnt >= qt.EXPIRE_LIMIT:
                q.bad.mkdir(parents=True, exist_ok=True)
                dst = q.bad / src.name
                qt.write_ticket(dst, fm, body + f"\n> 连续 {cnt} 次租约过期 → 退 bad，报 PM\n")
                qt.log_line(q, "report_pm", tid=t.get("tid"), reason=f"连续 {cnt} 次租约过期")
            else:
                q.inbox.mkdir(parents=True, exist_ok=True)
                qt.write_ticket(q.inbox / src.name, fm, body)
            src.unlink()
            log_txt = f"bad/{src.name}" if cnt >= qt.EXPIRE_LIMIT else f"inbox/{src.name}"
            qt.log_line(q, "expire_move", tid=t.get("tid"), to=log_txt)
            rec["to"] = log_txt
            out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# 收件 + 机械体检 → pm_inbox / bad
# --------------------------------------------------------------------------- #
# D-4（DS-DEV-713 / PM-1632 §7.3）：扫 claimed/ 探 claimant 存活，死则本轮退回 inbox
# --------------------------------------------------------------------------- #
def _proc_root() -> Path:
    """`/proc` 根；`FT_QUEUE_PROC_ROOT` 仅供沙箱/测试注入（T10 模拟不可读）。"""
    return Path(os.environ.get("FT_QUEUE_PROC_ROOT", "/proc"))


# --------------------------------------------------------------------------- #
# C1（DS-DEV-733）：CodeBuddy oneshot 会话存活 = 心跳 + 租约（不再靠 cmdline 猜）
# --------------------------------------------------------------------------- #
HEARTBEAT_TTL_S = 7200  # 心跳新鲜度阈值：2h 内有心跳即视为在飞（与票租约 7200s 对齐）
SESSION_CLAIMANT_RE = re.compile(r"^(?:sid|codebuddy)-(.+)$")
# DS-DEV-753：常驻会话主进程 claim 时自拟的 claimant 形态（dev-resident-1516 /
# de-main-20270102）。它不带 sid-/codebuddy- 前缀，旧逻辑落入「其它 claimant」分支
# 且无同名心跳文件 → 返回 None（不可判→保留租约）→ 死会话不回收，只能干等 2h 租约。
# 下面按「角色常驻会话心跳 + 租约」识别，语义与 sid-*/codebuddy-* 一致。
RESIDENT_CLAIMANT_RE = re.compile(
    r"^(pm|dev|qa|de|ar|guardian|supervisor)-(?:resident|main)-")


def _oneshot_state_dir() -> Path:
    """CodeBuddy oneshot 状态目录（心跳 / 会话登记 / 归档清单）。

    默认 `orchestrator/v1/state/codebuddy_oneshot`；`FT_CODEBUDDY_STATE_DIR`
    仅供测试/沙箱注入，生产不设。
    """
    env = (os.environ.get("FT_CODEBUDDY_STATE_DIR") or "").strip()
    if env:
        return Path(env)
    return Path(safeio.V1_ROOT) / "state" / "codebuddy_oneshot"


def _heartbeat_path(session_id: str) -> Path:
    return _oneshot_state_dir() / f"{session_id}.heartbeat"


def _parse_heartbeat(session_id: str) -> float | None:
    """读心跳文件，返回 epoch 秒；文件不存在/坏值 → None。"""
    hpath = _heartbeat_path(session_id)
    if not hpath.is_file():
        return None
    try:
        txt = hpath.read_text(encoding="utf-8").strip()
        if not txt:
            return None
        return float(txt)
    except (ValueError, TypeError, OSError):
        return None


def _write_heartbeat(session_id: str, ts: float | None = None) -> Path | None:
    """写心跳（epoch 秒）；失败返回 None，不抛。"""
    try:
        p = _heartbeat_path(session_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"{time.time() if ts is None else ts:.6f}\n", encoding="utf-8")
        return p
    except OSError:
        return None


def _clear_heartbeat(session_id: str) -> bool:
    """清心跳（seal 完成 / 会话退出 / 判死回收后调用）；不存在视为 False。"""
    try:
        p = _heartbeat_path(session_id)
        if p.is_file():
            p.unlink()
            return True
        return False
    except OSError:
        return False


def _lease_expired(lease_until_iso: str | None) -> bool:
    """票面 `lease_until` 是否已过期（ISO 串）；缺失/坏值 → False（不误判过期）。"""
    if not lease_until_iso:
        return False
    try:
        return datetime.fromisoformat(str(lease_until_iso).strip()).timestamp() <= time.time()
    except (TypeError, ValueError):
        return False


def _lease_active(lease_until_iso: str | None, heartbeat_ts: float | None) -> bool | None:
    """心跳 + 租约联合判活（C1 判据，供调用方与单测直接引用）。

    True = 活；False = 死；None = 不可判（无心跳且无租约 → 保留原租约）。
    """
    if _lease_expired(lease_until_iso):
        return False
    if heartbeat_ts is None:
        return None
    return (time.time() - heartbeat_ts) <= HEARTBEAT_TTL_S


def _session_id_of(claimant: str | None) -> str | None:
    m = SESSION_CLAIMANT_RE.match((claimant or "").strip())
    return m.group(1) if m else None


def _resident_claimant_role(claimant: str | None) -> str | None:
    """常驻会话自拟 claimant（dev-resident-* / de-main-*）→ 角色名；否则 None。"""
    m = RESIDENT_CLAIMANT_RE.match((claimant or "").strip())
    return m.group(1) if m else None


def _resident_role_heartbeat(role: str) -> float | None:
    """该 role 常驻会话的最新心跳 ts（扫 ft-<role>-resident-*.heartbeat 取最大）。

    心跳文件由 resident_heartbeat_round 在 pid 存活期间每轮刷新（_write_heartbeat(sid)，
    sid = state.session_id 形如 ft-<role>-resident-<ts>）。无心跳文件 → None。
    """
    best: float | None = None
    try:
        paths = list(_oneshot_state_dir().glob(f"ft-{role}-resident-*.heartbeat"))
    except OSError:
        return None
    for p in paths:
        try:
            v = float(p.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        if best is None or v > best:
            best = v
    return best


def _claimant_heartbeat_ts(claimant: str | None) -> float | None:
    """claimant 的会话心跳 ts：sid-*/codebuddy-* 按 sid；常驻自拟形态按 role。"""
    sid = _session_id_of(claimant)
    if sid:
        return _parse_heartbeat(sid)
    role = _resident_claimant_role(claimant)
    if role:
        return _resident_role_heartbeat(role)
    return None


def probe_claimant(claimant: str | None, lease_until: str | None = None) -> bool | None:
    """探测 claimant 会话存活（C1）。三态，调用方只对 False 动手。

    - `hand@*`（手动 claimant）→ None（不可判，保留原租约，不回退）；
    - `sid-*` / `codebuddy-*`（CodeBuddy oneshot）→ **心跳 + 租约**：
        `lease_until` 已过期 → False；
        心跳新鲜（≤ HEARTBEAT_TTL_S）→ True；
        心跳缺失/过期 → False（心跳文件是会话在飞的唯一权威信号，不再看 cmdline）；
    - 常驻会话自拟名 claimant（`<role>-resident-*` / `<role>-main-*`，如 `dev-resident-1516`）
      → 与 `sid-*` 同语义「心跳 + 租约」：心跳取该 role 的常驻会话心跳
        （`ft-<role>-resident-*.heartbeat` 最新一枚）；心跳缺失/过期 → False；
    - `pid-*` → 旧 zcode 判据（`/proc/<pid>/cmdline` 含 `zcode`），保留不回退；
    - 其它 claimant → 若存在同名心跳文件则按心跳判，否则 None（不可判→保留）。
    """
    s = (claimant or "").strip()
    if not s:
        return None
    if s.startswith("hand@"):
        return None
    sid = _session_id_of(s)
    if sid:
        if _is_resident_sid(sid):
            # 常驻判活以 state/resident 的 pid 为准（心跳每轮刷新只作租约续期）
            try:
                cr = _import_resident()
                role = RESIDENT_SID_RE.match(sid).group(1)
                st = cr.read_state(qt.REPO_ROOT, role)
                if st.get("session_id") == sid:
                    return cr.pid_alive(st.get("pid"))
            except Exception:  # noqa: BLE001 落回心跳判据
                pass
        if _lease_expired(lease_until):
            return False
        hb = _parse_heartbeat(sid)
        if hb is None:
            return False
        return (time.time() - hb) <= HEARTBEAT_TTL_S
    rrole = _resident_claimant_role(s)
    if rrole:
        # DS-DEV-753：常驻会话自拟 claimant（dev-resident-* / de-main-*）——与 sid-* 同语义
        if _lease_expired(lease_until):
            return False
        hb = _resident_role_heartbeat(rrole)
        if hb is None:
            return False
        return (time.time() - hb) <= HEARTBEAT_TTL_S
    if s.lower().startswith("pid-"):
        pid = s[4:]
        if not pid.isdigit():
            return None
        root = _proc_root()
        try:
            os.listdir(root)  # 根不可见/不可读 → 不可判（不是「进程死了」）
        except OSError:
            return None
        try:
            raw = (root / pid / "cmdline").read_bytes()
        except FileNotFoundError:
            return False  # 根可读但 pid 不存在 → 进程已退出（保留 HEAD 行为）
        except OSError:
            return None   # 有 pid 但读不到 cmdline → 不可判，保留租约
        return b"zcode" in raw.lower()
    hb = _parse_heartbeat(s)
    if hb is None:
        return None
    return (time.time() - hb) <= HEARTBEAT_TTL_S


def _attempt_sealed(q: qt.Queue, tid: str | None, attempt: object) -> bool:
    """该 attempt 是否已盖章：`outbox/<tid>.<attempt>/DONE_<tid>.md` 存在。

    与 `_claimed_open_count` 的「已 seal」判据同一口径（seal fail-closed 不写 DONE）。
    """
    if not tid:
        return False
    try:
        att = int(attempt)
    except (TypeError, ValueError):
        return False
    return (q.outbox / f"{tid}.{att}" / f"DONE_{tid}.md").is_file()


def reclaim_dead_round(q: qt.Queue, dry_run: bool) -> list[dict]:
    """D-4：每轮把 `claimed/` 里 claimant 已死的票退回 inbox（**attempt 不变**）。

    只处理可判为「死」的 claimant：活 → 保留（不打断在干活的会话）；不可判 → 保留
    （不误收，`expire_round` 仍按租约兜底）。退回时清 claimant/lease_until/claimed_at，
    与 `expire_round` 回盘口径一致，便于下一轮 claim 重新写入。

    D-5（T15）：**已盖章的 attempt 不再退回 inbox**——只释放 claimed 槽并落
    `release_sealed_claimant`。否则「seal 完会话退出 → 死 claimant 回盘 → 再被领取」
    会无限重复唤醒（DS-DEV-713 attempt 3 即被这样重投）。
    """
    lease_renew_round(q, dry_run=dry_run)  # 心跳新鲜先续期，判死前把 lease 推到未来
    out: list[dict] = []
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            if t.get("role") != role:
                continue
            claimant = t.get("claimant")
            if probe_claimant(claimant, t.get("lease_until")) is not False:
                continue
            if _attempt_sealed(q, t.get("tid"), t.get("attempt")):
                rec = {"tid": t.get("tid"), "role": role, "attempt": t.get("attempt"),
                       "claimant": claimant, "to": "released"}
                if dry_run:
                    rec["dry_run"] = True
                    out.append(rec)
                    continue
                Path(t["_path"]).unlink(missing_ok=True)
                qt.log_line(q, "release_sealed_claimant", tid=t.get("tid"), role=role,
                            attempt=t.get("attempt"), claimant=claimant)
                # C4：已盖章 → 会话收尾，归档并留 session-id 清单
                sid = _session_id_of(claimant)
                if sid:
                    _archive_session(sid, tid=t.get("tid"), reason="ticket_sealed",
                                     role=role)
                out.append(rec)
                continue
            src = Path(t["_path"])
            rec = {"tid": t.get("tid"), "role": role, "attempt": t.get("attempt"),
                   "claimant": claimant}
            if dry_run:
                rec["dry_run"] = True
                out.append(rec)
                continue
            fm, body = qt.split_frontmatter(src.read_text(encoding="utf-8"))
            fm.pop("claimant", None)
            fm.pop("lease_until", None)
            fm.pop("claimed_at", None)
            q.inbox.mkdir(parents=True, exist_ok=True)
            dst = q.inbox / src.name
            if dst.exists():
                # 同 (tid, attempt) 已在 inbox（重投已落盘）→ 去重，不再造双份
                src.unlink()
                rec["to"] = f"inbox/{src.name} (deduped)"
            else:
                qt.write_ticket(dst, fm, body)
                src.unlink()
                rec["to"] = f"inbox/{src.name}"
            qt.log_line(q, "return_dead_claimant", tid=t.get("tid"), role=role,
                        attempt=t.get("attempt"), claimant=claimant, to=rec["to"])
            # C4：判死回盘 → 死会话归档（心跳/登记/会话记录），避免侧边栏堆积
            sid = _session_id_of(claimant)
            if sid:
                _archive_session(sid, tid=t.get("tid"), reason="dead_claimant",
                                 role=role)
            out.append(rec)
    return out


# --------------------------------------------------------------------------- #
def _claimed_open_count(q: qt.Queue, role: str) -> int:
    """DS-DEV-713 D-1（T2）：该角色「已领（claimed）且未 seal」的活票数量。

    判据（与 D-1 派单要求一致）：
      · claimed/<role>/ 下存在该角色的票（任意 attempt）；且
      · 其**最大 attempt** 既未盖章（outbox 目录缺 DONE 件，seal fail-closed 不写 DONE）
        又未流转出去（不在 bad/、pm_inbox/、_state/void/）→ 角色会话正在跑。
    返回 0 = 无活 claimed（已 seal / 已作废 / 已退件），此时若 inbox 有票可穿透冷却再唤醒。
    """
    d = q.claimed_role(role)
    if not d.is_dir():
        return 0
    tickets = [t for t in qt.iter_tickets(d) if t.get("role") == role]
    if not tickets:
        return 0
    max_att = max(int(t.get("attempt") or 0) for t in tickets)
    open_t = [t for t in tickets if int(t.get("attempt") or 0) == max_att]
    if not open_t:
        return 0
    hit = qt.ticket_zone_state(q.root, open_t[0]["tid"], max_att)
    ob = q.outbox / f"{open_t[0]['tid']}.{max_att}"
    if (ob / f"DONE_{open_t[0]['tid']}.md").is_file():
        return 0  # 已 seal（seal fail-closed 时 DONE 在 outbox 目录）
    if hit.get("bad") or hit.get("pm_inbox") or hit.get("void"):
        return 0  # 已流转走（退件/验收/作废），不算「正在干活」
    return len(open_t)

def _outbox_dirs(q: qt.Queue) -> list[tuple[str, int, Path]]:
    if not q.outbox.is_dir():
        return []
    res = []
    for d in sorted(q.outbox.iterdir()):
        if not d.is_dir():
            continue
        name = d.name
        if "." not in name:
            continue
        tid, _, att = name.rpartition(".")
        try:
            attempt = int(att)
        except ValueError:
            continue
        res.append((tid, attempt, d))
    return res


def _summary_fields(outbox_dir: Path, tid: str, role: str, attempt: int) -> dict:
    done = outbox_dir / f"DONE_{tid}.md"
    dfm, dbody = qt.split_frontmatter(done.read_text(encoding="utf-8"))
    # 自称结论：交付件里的“结论/结论声明”行，否则回执正文首行
    doc = qt._find_main_doc(outbox_dir, role, tid)
    conclusion = ""
    risk = "未声明"
    if doc is not None:
        text = doc.read_text(encoding="utf-8", errors="replace")
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            s = ln.strip().lstrip(">").lstrip("#").strip()
            if s.startswith("结论") or s.startswith("**结论"):
                nxt = next((x.strip().lstrip(">").strip() for x in lines[i + 1:] if x.strip()), "")
                conclusion = nxt or s
                break
        if not conclusion:
            conclusion = qt._first_nonempty_line(text)
        for ln in lines:
            s = ln.strip().lstrip(">").lstrip("#").strip()
            if s.startswith("风险") or s.startswith("**风险"):
                risk = s
                break
    if not conclusion:
        conclusion = qt._first_nonempty_line(dbody) or "见回执"
    # 改动行数
    patches = sorted(outbox_dir.glob(f"patch-{tid}-*.patch"))
    if patches:
        add, rem = qt._count_patch_lines(patches[0])
        changes = f"+{add}/-{rem}（{patches[0].name}）"
    else:
        changes = "0（无 patch）"
    return {
        "单号": tid,
        "角色": role,
        "自称结论": conclusion,
        "机械检查": "六项全过",
        "改动行数": changes,
        "风险标记": risk,
        "stage": dfm.get("stage"),
        "attempt": attempt,
    }


def _routed_attempt(summary: Path) -> int | None:
    """读 pm_inbox 摘要里已路由的 attempt；文件不存在或读不到 → None（视为未路由）。

    摘要格式见 `_summary_fields`：`- stage：<stage>（attempt=<n>）`。
    """
    if not summary.is_file():
        return None
    m = re.search(r"attempt\s*=\s*(\d+)",
                  summary.read_text(encoding="utf-8", errors="replace"))
    return int(m.group(1)) if m else None


def _routed_attempt_any(q: qt.Queue, tid: str) -> int | None:
    """已路由 attempt（T20-1）：先读 pm_inbox 顶层摘要，再读 _accepted/ 归档。

    受理即归档后顶层不再留摘要，幂等判定必须能从归档读到 attempt，
    否则同一 attempt 会被每拍重复路由（重复 accepted 事件 / 重复摘要）。
    """
    att = _routed_attempt(q.pm_inbox / f"{tid}.md")
    if att is not None:
        return att
    return _routed_attempt(q.pm_inbox / "_accepted" / f"{tid}.md")


def _archive_pm_inbox(q: qt.Queue, tid: str, attempt: int) -> str | None:
    """把 pm_inbox/<tid>.md 移入 pm_inbox/_accepted/（移不删、留痕；T20-1/T20-2）。

    - 源不存在 → None（幂等：重复 route 不重复移动）。
    - 目标已存在 → 以最新覆盖（同文件系统 rename 原子覆盖），并落
      route_archive 日志（tid/attempt/src/dst/ts）。
    """
    src = q.pm_inbox / f"{tid}.md"
    if not src.is_file():
        return None
    logged_attempt = _routed_attempt(src) or attempt
    dst_dir = q.pm_inbox / "_accepted"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"{tid}.md"
    src.rename(dst)
    qt.log_line(q, "route_archive", tid=tid, attempt=logged_attempt,
                src=str(src), dst=str(dst))
    return str(dst)


def _sweep_accepted_pm_inbox(q: qt.Queue, accepted: set[str]) -> list[dict]:
    """T20-1：把 _log 已落 accepted 的历史摘要移出顶层（修「PM 有 N 件待验收」假提醒）。

    只动顶层 `*.md`；`_accepted/` 子目录不递归（iter_tickets 同样只看顶层）。
    """
    moved: list[dict] = []
    for p in sorted(q.pm_inbox.glob("*.md")):
        tid = p.stem
        if tid not in accepted:
            continue
        attempt = _routed_attempt(p) or 1
        dst = _archive_pm_inbox(q, tid, attempt)
        if dst:
            moved.append({"tid": tid, "attempt": attempt, "archived": dst})
    return moved


def route_round(q: qt.Queue, repo_root: Path | None, baseline: str | None,
                dry_run: bool) -> list[dict]:
    out = []
    # T20-1：先清扫历史已受理摘要（_log 有 accepted 的票不再计入待验收），
    # 再走本轮路由；dry_run 只读不动文件。
    accepted_snapshot = _accepted_tids(q)
    if not dry_run:
        _sweep_accepted_pm_inbox(q, accepted_snapshot)
    # 同一单号多个 attempt：只看最大 attempt 的 outbox（避免把旧 attempt 的封印当最新）
    latest: dict[str, tuple[int, Path]] = {}
    for tid, attempt, d in _outbox_dirs(q):
        cur = latest.get(tid)
        if cur is None or attempt > cur[0]:
            latest[tid] = (attempt, d)
    for tid in sorted(latest):
        attempt, d = latest[tid]
        done = d / f"DONE_{tid}.md"
        # 状态单一来源：当前轮次以 inbox/claimed 活动票为准，不以 outbox 为准。
        active = qt.active_ticket_attempt(q, tid)
        if not done.exists():
            # DS-DEV-738 C4：只有段回执、无整单 DONE → 续跑提示，不回收不推进。
            seg = qt.segment_resume(q, tid, attempt=attempt, repo_root=repo_root)
            if seg["segments"]:
                rec = {"tid": tid, "attempt": attempt, "ok": None,
                       "segment_only": True, "resume": seg["resume"],
                       "next_segment": seg["next_segment"], "failed": [],
                       "note": f"段回执在案（resume: {seg['resume']}），"
                               f"从段 {seg['next_segment']} 续跑，整单未交付"}
                if dry_run:
                    rec["dry_run"] = True
                else:
                    qt.log_line(q, "segment_resume_hint", tid=tid,
                                attempt=attempt, resume=seg["resume"])
                out.append(rec)
            continue  # 最新 attempt 尚未盖章 → 角色仍在做，跳过（不回退旧 attempt）
        if active is not None and active > attempt:
            # DS-DEV-736 D2：返工票已是更新轮次，旧 outbox 回执不得误收、
            # 不得作废有效返工票；转待人工核告警，不静默。
            rec = {"tid": tid, "attempt": attempt, "ok": None,
                   "stale_receipt": True, "alert": True, "failed": [],
                   "active_attempt": active,
                   "note": f"旧回执 attempt={attempt} < 活动票 attempt={active}，"
                           "不误收、不作废返工票，待人工核"}
            if dry_run:
                rec["dry_run"] = True
            else:
                qt.log_line(q, "stale_receipt_skipped", tid=tid,
                            attempt=attempt, active_attempt=active)
                qt.log_line(q, "report_pm", tid=tid,
                            reason=f"旧回执与活动票轮次不一致（回执 {attempt} / "
                                   f"活动票 {active}），待人工核")
            out.append(rec)
            continue
        # 幂等（attempt 感知，DS-DEV-713 T16）：同一 attempt 已路由 → 跳过；
        # **更新的 attempt 必须重新路由**——旧口径只按 tid 判 pm_inbox 存在，返工
        # attempt 被整单跳过：摘要永久停在旧 attempt，claimed 槽也不释放。
        prev_att = _routed_attempt_any(q, tid)
        if prev_att is not None and prev_att >= attempt:
            continue
        if (q.bad / f"{tid}.{attempt}.md").exists():
            # 本 attempt 已退件入 bad：重复扫描不重复推进/不重复报死信；
            # 重新 seal 成功会先把失效退件移归档（DS-DEV-736 D1）再重新路由。
            continue
        dfm, dbody = qt.split_frontmatter(done.read_text(encoding="utf-8"))
        role = dfm.get("role") or qt.role_from_tid(tid)
        stage = dfm.get("stage")

        # C-15（DS-DEV-360）+ DS-DEV-736 D2：route 需要校验 patch 但
        # `repo_root is None` → 不判 failed、不静默放行：skipped + alert +
        # report_pm 待人工核，monitor 进程 exit≠0（见 main()）。
        if repo_root is None and role in qt.PATCH_ROLES:
            rec = {"tid": tid, "role": role, "attempt": attempt,
                   "ok": None, "skipped": True, "alert": True,
                   "failed": [],
                   "note": "未提供 repo-root，patch 未校验（C-15：不误判死，待人工核）"}
            if dry_run:
                rec["dry_run"] = True
            out.append(rec)
            qt.log_line(q, "route_skipped", tid=tid, role=role, attempt=attempt,
                        reason="repo-root 缺失，patch 未校验")
            if not dry_run:
                qt.log_line(q, "report_pm", tid=tid,
                            reason="route_skipped：repo-root 缺失 patch 未校验，待人工核")
            continue

        # DS-DEV-736 D2：回执归属严格判定——无法证明属本轮（attempt 缺失/
        # 跨轮/partial 段回执冒充）→ 不推进、不入 bad 销票，转待人工核。
        id_ok, id_why = qt.receipt_identity(dfm, tid, attempt)
        if not stage or stage == "done":
            id_ok, id_why = False, f"stage={stage!r} 非法"
        if not id_ok:
            rec = {"tid": tid, "role": role, "attempt": attempt, "ok": None,
                   "stale_receipt": True, "alert": True, "failed": [],
                   "note": f"回执归属不可证：{id_why}，不推进不销票，待人工核"}
            if dry_run:
                rec["dry_run"] = True
            else:
                qt.log_line(q, "stale_receipt_hold", tid=tid, role=role,
                            attempt=attempt, reason=id_why)
                qt.log_line(q, "report_pm", tid=tid,
                            reason=f"回执归属不可证（{id_why}），待人工核")
            out.append(rec)
            continue

        # 手写 DONE 识别（DS-DEV-736 C2）：seal 合法回执必有受理冻结清单
        # 或盖章正文标记；两者皆无 = 未跑 seal 的手写 DONE。
        sealed_proof = (d / ".accepted_manifest.json").is_file() \
            or "机械体检通过，盖章" in dbody
        results = qt.check_delivery(q.root, tid, role, attempt, stage,
                                    repo_root=repo_root, baseline=baseline,
                                    require_receipt=True)
        form_failed, substance_failed = qt.split_form_substance(results)
        all_ok = not form_failed and not substance_failed
        # 纯形式失败不入 bad（C1）：转受理补齐；实质失败仍硬拦（R1/R2）。
        form_only = bool(form_failed) and not substance_failed
        rec = {"tid": tid, "role": role, "attempt": attempt,
               "ok": all_ok or form_only,
               "failed": [r["item"] for r in results if not r["ok"]],
               "form_failed": [r["item"] for r in form_failed],
               "substance_failed": [r["item"] for r in substance_failed],
               "sealed": sealed_proof}
        if dry_run:
            rec["dry_run"] = True
            out.append(rec)
            continue
        # 释放 claimed 槽位：只释放与本 attempt 对应的票（别误删更新的 attempt）
        claimed = [Path(t["_path"]) for t in qt.find_claimed(q, tid)
                   if int(t.get("attempt", "1") or 1) == attempt]
        if all_ok or form_only:
            q.pm_inbox.mkdir(parents=True, exist_ok=True)
            summary = _summary_fields(d, tid, role, attempt)
            mech = summary['机械检查'] if all_ok else (
                "纯形式待受理补齐（不入 bad、不计补交次数）："
                + "、".join(rec["form_failed"]))
            lines = ["# 待验收摘要 · " + tid, "",
                     f"- 单号：{summary['单号']}",
                     f"- 角色：{summary['角色']}",
                     f"- 自称结论：{summary['自称结论']}",
                     f"- 机械检查：{mech}",
                     f"- 改动行数：{summary['改动行数']}",
                     f"- 风险标记：{summary['风险标记']}",
                     f"- stage：{summary['stage']}（attempt={attempt}）", ""]
            (q.pm_inbox / f"{tid}.md").write_text("\n".join(lines), encoding="utf-8")
            qt.log_line(q, "accepted", tid=tid, role=role, attempt=attempt,
                        form_failed=rec["form_failed"])
            if form_only:
                qt.log_line(q, "form_only_accepted", tid=tid, role=role,
                            attempt=attempt, form_failed=rec["form_failed"],
                            detail="纯形式项转受理人补齐，不入 bad、不计补交次数")
            # B：accepted 后补接缝 —— sessions DONE 缺失则补写（带 attempt）；
            # 已存在不覆盖（既有契约；旧回执归属由 done_landed_current 判定，
            # seal 成功路径会先归档旧 sessions 回执再写本轮回执）。
            if stage:
                try:
                    done_path = qt._session_done_path(role, tid, repo_root)
                    if not done_path.exists():
                        written = qt._write_session_done(
                            role, tid, stage, repo_root, attempt=attempt, q=q)
                        rec["session_done"] = str(written) if written else None
                except Exception as e:
                    rec["session_done_error"] = str(e)
                    qt.log_line(q, "session_done_warn", tid=tid, role=role,
                                reason=f"补写 sessions DONE 失败：{e}")
            rec["summary"] = str(q.pm_inbox / f"{tid}.md")
            # T20-1：受理即归档 —— 顶层不再留摘要，pm_pending 只计未受理的。
            # 只归档本路由可追溯的票：新路由（无旧摘要）或 _log 已落 accepted 的返工票；
            # 手工预置、日志无法佐证的摘要保持原样，避免误归档。
            if prev_att is None or tid in accepted_snapshot:
                archived = _archive_pm_inbox(q, tid, attempt)
                if archived:
                    rec["archived"] = archived
                    rec["summary"] = archived
        else:
            # DS-DEV-736 C2：手写 DONE（无 seal 证明）实质失败不得一次
            # 入 bad 销票——保留 claimed 原地重试，3 次上限后才入 bad；
            # 已 seal 的实质失败照旧入 bad（R2）。无 claimed 可保留时
            # bad 退件是唯一记录，照旧落 bad。
            if not sealed_proof and claimed:
                src = claimed[0]
                fm, body = qt.split_frontmatter(src.read_text(encoding="utf-8"))
                try:
                    cnt = int(fm.get("route_fail_count", "0") or 0) + 1
                except (TypeError, ValueError):
                    cnt = 1
                fm["route_fail_count"] = str(cnt)
                fm["last_route_fail"] = "; ".join(rec["substance_failed"])[:200]
                qt.write_ticket(src, fm, body)
                rec["route_fail_count"] = cnt
                if cnt < qt.SEAL_FAIL_MAX_COUNT:
                    rec["held"] = True
                    rec["alert"] = True
                    rec["note"] = (f"手写 DONE 未 seal，实质失败第 {cnt} 次："
                                   "保留 claimed 原地重试，不入 bad 销票")
                    qt.log_line(q, "unsealed_done_hold", tid=tid, role=role,
                                attempt=attempt, count=cnt,
                                failed=rec["substance_failed"])
                    qt.log_line(q, "report_pm", tid=tid,
                                reason=f"手写 DONE 未 seal 且体检未过（第 {cnt} 次），"
                                       "已保留 claimed 待重 seal")
                    out.append(rec)
                    continue
            q.bad.mkdir(parents=True, exist_ok=True)
            badlines = [f"# 退件 · {tid}（第 {attempt} 次）", "",
                        "> 值班员机械体检不合格："]
            badlines += [f"- ❌ {r['item']}：{r['detail']}" for r in results if not r["ok"]]
            (q.bad / f"{tid}.{attempt}.md").write_text("\n".join(badlines) + "\n", encoding="utf-8")
            qt.log_line(q, "rejected", tid=tid, role=role, attempt=attempt,
                        failed=rec["failed"],
                        form_failed=rec["form_failed"],
                        substance_failed=rec["substance_failed"])
            qt.log_line(q, "report_pm", tid=tid, reason="这单没交齐：" + "、".join(rec["failed"]))
            rec["bad"] = str(q.bad / f"{tid}.{attempt}.md")
            # T20-2：退件同步归档旧摘要（若有），避免残留顶层摘要继续计入待验收。
            archived = _archive_pm_inbox(q, tid, attempt)
            if archived:
                rec["archived"] = archived
        for c in claimed:
            c.unlink()
        out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# 一轮
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# 进度板（给人看：IDE 左侧文件树里打开 `_queue/STATUS.md` 即见在办全景）
# --------------------------------------------------------------------------- #
BOARD_NAME = "STATUS.md"
BOARD_EVENTS = 12


def _age_str(start_iso: str | None, now: datetime) -> str:
    t0 = qt.parse_iso(start_iso) if start_iso else None
    if t0 is None:
        return "—"
    mins = max(0, int((now - t0).total_seconds() // 60))
    return f"{mins} 分钟" if mins < 60 else f"{mins // 60}h{mins % 60:02d}m"


def _short(ptr, n: int = 46) -> str:
    s = str(ptr or "—")
    base = Path(s).name if ("/" in s or "\\" in s) else s
    return base if len(base) <= n else base[: n - 1] + "…"


def _board_events(q: qt.Queue, limit: int = BOARD_EVENTS) -> list[str]:
    """最近事件（_log/<date>.jsonl 尾部，只读）。"""
    files = sorted(q.log.glob("*.jsonl"))[-2:] if q.log.is_dir() else []
    recs: list[dict] = []
    for f in files:
        try:
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    recs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        except OSError:
            continue
    out: list[str] = []
    for r in recs[-limit:]:
        ts = str(r.get("ts") or "")
        hms = ts[11:19] if len(ts) >= 19 else ts
        rest = {k: v for k, v in r.items() if k not in ("ts", "kind")}
        detail = " ".join(
            f"{k}={json.dumps(v, ensure_ascii=False)[:30] if isinstance(v, (dict, list)) else _short(v, 30)}"
            for k, v in rest.items())
        out.append(f"- `{hms}` **{r.get('kind')}** {detail}".rstrip())
    return out


def _tid_of(t: dict) -> str:
    """票号：front-matter 有 tid 用 tid，否则取文件名主干（pm_inbox 摘要票无 tid 字段）。"""
    tid = t.get("tid")
    if tid:
        return str(tid)
    name = Path(str(t.get("_path") or "")).name
    return name.rsplit(".", 1)[0] if name else ""


def _accepted_tids(q: qt.Queue) -> set[str]:
    """_log 里已落 accepted 的票号（历史 outbox 目录据此判「已受理」而非待验收）。"""
    tids: set[str] = set()
    if not q.log.is_dir():
        return tids
    for f in sorted(q.log.glob("*.jsonl")):
        try:
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if '"accepted"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("kind") == "accepted" and rec.get("tid"):
                    tids.add(str(rec["tid"]))
        except OSError:
            continue
    return tids


def _legacy_dir(q: qt.Queue) -> Path:
    """遗留单登记目录（预留扫描面）：orchestrator/v1/state/legacy/*.md。

    格式由域C定义前先按此目录扫描；FT_LEGACY_DIR 供测试注入。
    q.root 标准形态为 <repo>/虚拟团队/流转/_queue，向上三级即仓根。
    """
    env = (os.environ.get("FT_LEGACY_DIR") or "").strip()
    if env:
        return Path(env)
    return q.root.parents[2] / "orchestrator/v1/state/legacy"


def legacy_overdue(q: qt.Queue, now: datetime,
                   default_due_days: int = 7) -> tuple[list[dict], int]:
    """扫遗留单登记，返回 (超期件, 总件数)。

    期限取文件头 期限/due/deadline/到期 字段（YYYY-MM-DD）；无期限字段按
    mtime + default_due_days 天。超期 = 期限已过仍未关（文件仍在登记目录）。
    """
    d = _legacy_dir(q)
    if not d.is_dir():
        return [], 0
    overdue: list[dict] = []
    files = sorted(d.glob("*.md"))
    for p in files:
        due = None
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:2000]
        except OSError:
            head = ""
        m = re.search(r"(?:期限|due|deadline|到期)\s*[:：]?\s*(\d{4}-\d{2}-\d{2})",
                      head, re.IGNORECASE)
        if m:
            try:
                due = datetime.fromisoformat(m.group(1)).replace(tzinfo=qt.TZ)
            except ValueError:
                due = None
        if due is None:
            try:
                due = datetime.fromtimestamp(p.stat().st_mtime, qt.TZ) + timedelta(
                    days=default_due_days)
            except OSError:
                continue
        if due < now:
            overdue.append({"name": p.name, "due": due.strftime("%Y-%m-%d"),
                            "overdue_days": max(0, (now - due).days)})
    return overdue, len(files)


def write_status_board(q: qt.Queue, *, now: datetime | None = None,
                       board_path: Path | None = None) -> Path:
    """把待办盘当前状态重写成一块人可读进度板（默认 `_queue/STATUS.md`，git 忽略）。

    纯展示层：只读票据/流水，不做任何业务判定；每轮原子覆盖写（tmp + replace）。
    """
    now = now or datetime.now(qt.TZ)
    path = board_path or (q.root / BOARD_NAME)
    L: list[str] = [
        f"# 自流转进度板 · 待办盘（{now.strftime('%Y-%m-%d %H:%M:%S')}）",
        "",
        "> 由 `scripts/queue_monitor.py` 每拍自动重写，**勿手改**（改了下拍即被覆盖）。",
        "> 范围：待办盘（系统线 DS-* 与走票的策略线 SL-*）；策略线未建票的进度看 `虚拟团队/流转/00-任务闭环索引.md`。",
        "",
    ]

    # ① 在手（claimed/）
    rows: list[str] = []
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            lease = str(t.get("lease_until") or "")
            t_lease = qt.parse_iso(lease) if lease else None
            late = bool(t_lease and t_lease < now)
            rows.append(
                f"| {t.get('tid')}（第 {t.get('attempt', '?')} 次） | {ROLE_LABEL.get(role, role)} | "
                f"{_age_str(t.get('claimed_at') or t.get('created_at'), now)} | "
                f"{lease[11:19] if len(lease) >= 19 else '—'} | "
                f"{'⏰ 租约已过（下拍收回）' if late else '在手'} | {_short(t.get('pointer'))} |"
            )
    L += [f"## 在办（在手 {len(rows)} 张）", ""]
    L += ["| 票号 | 角色 | 已耗时 | 租约至 | 状态 | 指针 |", "|---|---|---|---|---|---|"]
    L += rows or ["| — | — | — | — | 无 | — |"]
    L.append("")

    # ② 待领（inbox/）
    rows = []
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.inbox):
            if t.get("role") != role:
                continue
            rows.append(
                f"| {t.get('tid')} | {ROLE_LABEL.get(role, role)} | "
                f"{_age_str(t.get('created_at'), now)} | 第 {t.get('attempt', '?')} 次 | "
                f"{_short(t.get('pointer'))} |"
            )
    L += [f"## 待领（inbox {len(rows)} 张 · 等值班员唤醒）", ""]
    L += ["| 票号 | 角色 | 已等 | 次数 | 指针 |", "|---|---|---|---|---|"]
    L += rows or ["| — | — | — | — | 无 |"]
    L.append("")

    # ③ 已交付（outbox/）：只列未受理的；已受理的历史件折叠成计数，免得淹没在办
    accepted_tids = _accepted_tids(q)
    pm_tids = {_tid_of(t) for t in qt.iter_tickets(q.pm_inbox)} if q.pm_inbox.is_dir() else set()
    rows = []
    n_accepted = 0
    # 同名多 attempt 只留最新一份（旧 attempt 目录是历史残留，不占版面）
    latest: dict[str, tuple[int, Path]] = {}
    for d in (sorted(dd for dd in q.outbox.iterdir() if dd.is_dir()) if q.outbox.is_dir() else []):
        tid, _, att = d.name.rpartition(".")
        try:
            att_i = int(att)
        except ValueError:
            att_i = 0
        if tid not in latest or att_i >= latest[tid][0]:
            latest[tid] = (att_i, d)
    for tid, (_, d) in latest.items():
        if tid in accepted_tids or (d / ".accepted_manifest.json").is_file():
            n_accepted += 1
            continue
        n_files = sum(1 for f in d.iterdir() if f.is_file())
        done = any(d.glob("DONE_*.md"))
        state = "待 PM 验收" if tid in pm_tids else ("待机械体检" if done else "未回执")
        rows.append(f"| {tid} | {d.name} | {n_files} | {'✅' if done else '—'} | {state} |")
    L += [f"## 已交付 · 未受理（{len(rows)} 件 · 已受理 {n_accepted} 件折叠）", ""]
    L += ["| 单号 | 目录 | 文件数 | DONE | 状态 |", "|---|---|---|---|---|"]
    L += rows or ["| — | — | — | — | 无 |"]
    L.append("")

    # ④ 待 PM 验收（pm_inbox/ 中尚未受理的）与死信（bad/）
    pm = [t for t in qt.iter_tickets(q.pm_inbox) if _tid_of(t) not in accepted_tids] \
        if q.pm_inbox.is_dir() else []
    bad = qt.iter_tickets(q.bad)
    L += [f"## 待 PM 验收 {len(pm)} 件 · 死信 {len(bad)} 件", ""]
    for t in pm:
        L.append(f"- 待验收：`{_tid_of(t)}`（{_short(t.get('pointer'), 60)}）")
    for t in bad:
        tid = _tid_of(t)
        L.append(f"- 死信：`{tid}` role={t.get('role') or qt.role_from_tid(tid)} "
                 f"attempt={t.get('attempt', '?')}（{_short(t.get('pointer'), 60)}）")
    if not pm and not bad:
        L.append("- 无")
    L.append("")

    # ⑥ 遗留单（部分结案遗留：超期未关报警；登记目录 state/legacy/*.md）
    overdue, n_legacy = legacy_overdue(q, now)
    L += [f"## 遗留单 {n_legacy} 件 · 超期 {len(overdue)} 件", ""]
    for it in overdue:
        L.append(f"- ⚠️ 遗留单超期未关：`{it['name']}` 期限 {it['due']}"
                 f"（超期 {it['overdue_days']} 天）")
    if not overdue:
        L.append("- 无超期遗留单")
    L.append("")

    # ⑤ 最近事件
    L += ["## 最近事件", ""]
    L += _board_events(q) or ["- 无"]
    L.append("")

    text = "\n".join(L) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def run_round(queue_root: Path, *, spawn: bool = True, dry_run: bool = False,
              repo_root: Path | None = None, baseline: str | None = None,
              cooldown_s: int = DEFAULT_COOLDOWN_S,
              poll_cooldown_s: int = POLL_COOLDOWN_DEFAULT) -> dict:
    """v2：投轮询替代 spawn。`spawn` 保留为灰度开关（False 时整段静默，仍做超时/收件/体检）。"""
    q = qt.Queue(queue_root)
    now = datetime.now(qt.TZ)
    ledger = load_ledger(q)
    if not dry_run:
        resident_heartbeat_round(repo_root or qt.REPO_ROOT)
    # C2（DS-DEV-733）：先隔离 seal 失败达上限的票，再排本轮唤醒（避免同轮又投出去）
    # 租约心跳续期先行：心跳新鲜的 claimed 票延长 lease_until，不被判死/超时回收
    lease_renewed = lease_renew_round(q, dry_run=dry_run) if q.claimed.is_dir() else []
    isolated = _seal_fail_isolate_round(q, dry_run) if q.claimed.is_dir() else []
    # D-4：先扫 claimed/ 收回死 claimant（attempt 不变），再排本轮唤醒候选
    reclaimed = reclaim_dead_round(q, dry_run) if q.claimed.is_dir() else []
    stalled = stall_round(q, now, dry_run) if q.claimed.is_dir() else []
    # C4：清理已结束会话（已 seal / 已回盘 / 孤儿 claimant / 无票退出）
    archived = cleanup_round(q, dry_run)
    candidates, inbox_by_role = plan_round(q, ledger, poll_cooldown_s, now,
                                           no_spawn=not spawn,
                                           parallel_cfg=load_parallel_config(),
                                           repo_root=repo_root or qt.REPO_ROOT)

    # SYS-9：模型健康熔断（默认关；开启后死亡判定 + 熔断停投 + 半开探活）
    mh = _import_model_health()
    mh_cfg = mh.load_config() if mh is not None else None
    mh_enabled = bool(mh_cfg and mh_cfg.get("enabled")) and spawn
    death_events: list[dict] = []
    circuit_skipped: list[dict] = []
    if mh_enabled:
        try:
            death_events = mh.sweep_deaths(
                q.root, mh_cfg, now, dry_run=dry_run,
                claim_ts=lambda r: _role_claim_ts(q, r),
                log_path=lambda r: _latest_poll_log(q, r))
            candidates, circuit_skipped = apply_circuit(mh, q.root, mh_cfg, candidates, now)
        except Exception as exc:  # noqa: BLE001 熔断不得拖垮值班员主流程
            qt.log_line(q, "model_health_failed", detail=str(exc)[:300])
            mh_enabled = False
        for ev in death_events:
            qt.log_line(q, f"model_{ev['kind']}", role=ev.get("role"),
                        signature=ev.get("signature"), deaths=ev.get("deaths"))
        for sk in circuit_skipped:
            qt.log_line(q, "poll_circuit_open" if sk["state"] == "open" else "poll_half_open",
                        role=sk["role"], reason=sk["reason"], deaths=sk.get("deaths"))
        # SYS-11：熔断联动留痕（C7：poll_parallel 带 circuit 跳过原因）
        if circuit_skipped:
            pcfg_ev = load_parallel_config()
            for role_sk in sorted({sk["role"] for sk in circuit_skipped}):
                kept_n = sum(1 for c in candidates if c["role"] == role_sk)
                qt.log_line(q, "poll_parallel", role=role_sk,
                            claimed_live=len(_live_claimed_tickets(q, role_sk)),
                            limit=_role_parallel_limit(pcfg_ev, role_sk),
                            new_opened=kept_n,
                            skipped={"circuit": [sk.get("tid") for sk in circuit_skipped
                                                 if sk["role"] == role_sk
                                                 and sk.get("reason") != "probe"]},
                            detail="熔断过滤（open 停投 / half_open 只探活 1 条）")

    polled: list[dict] = []
    would_poll: list[dict] = []
    # SYS-11：本轮已被任一候选投出的票（并行多票时，不能把同轮已投的票误记 starved）
    _selected_paths = {c["ticket"].get("_path") for c in candidates}
    # 项 4：dev 并行候选合并为一次主进程唤醒（子代理并行执行、主进程统一
    # seal）；逐票唤醒会被单常驻 singleflight + 指纹闸挡住第二票。
    _dev_batch = [c for c in candidates
                  if c["role"] == "dev" and c.get("parallel")]
    _dev_batch_state: dict = {"done": False, "ok": False, "busy": False}
    if spawn:
        for c in candidates:
            if (c["role"] == "dev" and c.get("parallel")
                    and len(_dev_batch) > 1 and _dev_batch_state["done"]):
                # 批内后续票：已随主进程一次唤醒投出，不再逐票 spawn/过闸
                if _dev_batch_state["ok"] and not dry_run:
                    ledger[c["key"]] = qt.now_iso()
                polled.append({
                    "role": c["role"], "tid": c["ticket"].get("tid"),
                    "ok": bool(_dev_batch_state["ok"]),
                    "inbox_count": c["inbox_count"],
                    "channel": "codebuddy_resident",
                    "dispatched_via": "dev_main_batch",
                    **({"skipped": "dev_main_busy"}
                       if _dev_batch_state["busy"] else {})})
                qt.log_line(q, "poll_dev_batch", role="dev",
                            tid=c["ticket"].get("tid"),
                            batch=[x["ticket"].get("tid") for x in _dev_batch],
                            ok=bool(_dev_batch_state["ok"]),
                            detail="并行票随 dev 主进程一次唤醒投出，子代理并行执行")
                continue
            _repo = repo_root or qt.REPO_ROOT
            _rcfg = load_resident_config(_repo)
            _fp = None
            _progress = False
            if (_resident_active(c["role"], _repo, _rcfg)
                    and _role_poll_head_type(c["role"], _repo) == "codebuddy_resident"):
                _fp = _fingerprint(
                    f"{t.get('tid')}.{t.get('attempt')}"
                    for t in inbox_by_role[c["role"]])
                _circuit = _model_circuit(c["role"], _repo, q,
                                          persist=not dry_run, now=now)
                _progress = _wake_progress(
                    q, c["role"], _fp, _role_claim_ts(q, c["role"]))
                _allow, _reason, _cnt = check_wake_gate(
                    q, c["role"], _fp, now, _rcfg,
                    circuit_open=bool(_circuit.get("circuit_open")),
                    actionable=True, progress=_progress)
                if not _allow:
                    qt.log_line(q, "resident_wake_gate", role=c["role"],
                                tid=c["ticket"].get("tid"), fingerprint=_fp,
                                reason=_reason, count=_cnt)
                    if _reason == "max_wakes" and _gate_escalate_once(q, c["role"], _fp):
                        qt.log_line(q, "report_pm", role=c["role"],
                                    tid=c["ticket"].get("tid"), fingerprint=_fp,
                                    detail=(f"{c['role']} 同一待办指纹已唤醒 {_cnt} 次"
                                            "仍未清，停唤醒，请人工核"))
                    polled.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                                   "ok": False, "inbox_count": c["inbox_count"],
                                   "skipped": _reason, "fingerprint": _fp})
                    continue
            if dry_run:
                would_poll.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                                   "inbox_count": c["inbox_count"],
                                   "fingerprint": _fp})
                continue
            _content = None
            if c["role"] == "dev" and c.get("parallel"):
                _content = _dev_batch_content(
                    [x["ticket"] for x in _dev_batch] or [c["ticket"]])
            info = poll_role(c["role"], q, _repo, content=_content,
                             tid=c["ticket"].get("tid"),
                             attempt=c["ticket"].get("attempt"))
            if c["role"] == "dev" and c.get("parallel") and len(_dev_batch) > 1:
                _dev_batch_state.update(
                    done=True,
                    ok=bool(info["ok"] and not info.get("skipped_duplicate")),
                    busy=bool(info.get("skipped_duplicate")))
            if info["ok"]:
                if info.get("skipped_duplicate"):
                    qt.log_line(q, "poll_claimed_busy", role=c["role"],
                                tid=c["ticket"].get("tid"),
                                detail=info.get("detail") or "already_running")
                if not info.get("skipped_duplicate"):
                    ledger[c["key"]] = qt.now_iso()
                if _fp and not info.get("skipped_duplicate"):
                    record_wake_gate(q, c["role"], _fp, now, _rcfg,
                                     reset=_progress)
                if mh_enabled:
                    try:
                        mh.write_poll_marker(q.root, c["role"], log=info.get("log"),
                                             tickets=[c["ticket"].get("tid")], now=now)
                    except Exception as exc:  # noqa: BLE001
                        qt.log_line(q, "model_health_failed", detail=str(exc)[:300])
                # 通道可审计（PM-1629 观察项）：不落 channel/attempts 的话，事后无法判断
                # 是 oneshot 还是 app 唤醒、也无法判断有没有白起（pid 只在 attempts 里）。
                qt.log_line(q, "poll_sent", role=c["role"],
                            tid=c["ticket"].get("tid"),
                            inbox_count=c["inbox_count"], cooldown_s=poll_cooldown_s,
                            channel=info.get("channel"),
                            attempts=info.get("attempts"))
                polled.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                               "ok": True,
                               "inbox_count": c["inbox_count"],
                               "channel": info["channel"]})
            else:
                # 失败：票留 inbox、不计 attempt、不写冷却 → 下一轮可重投
                qt.log_line(q, "poll_failed", role=c["role"],
                            tid=c["ticket"].get("tid"),
                            inbox_count=c["inbox_count"], detail=info.get("detail", ""))
                polled.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                               "ok": False,
                               "inbox_count": c["inbox_count"],
                               "failed": True, "detail": info.get("detail", "")})
            # 防饿死：本角色本轮未领到的其它票 starved+1
            # （SYS-11：同轮已投出的并行票不计饿死）
            for t in inbox_by_role[c["role"]]:
                if t.get("_path") == c["ticket"].get("_path"):
                    continue
                if t.get("_path") in _selected_paths:
                    continue
                fm, body = qt.split_frontmatter(Path(t["_path"]).read_text(encoding="utf-8"))
                fm["starved"] = str(int(fm.get("starved", "0") or 0) + 1)
                qt.write_ticket(Path(t["_path"]), fm, body)

    if not dry_run and spawn:
        save_ledger(q, ledger, poll_cooldown_s)

    expired = expire_round(q, now, dry_run) if q.claimed.is_dir() else []
    routed = route_round(q, repo_root, baseline, dry_run) if q.outbox.is_dir() else []
    # pm/guardian/supervisor 常驻触发（route 后扫，新 pm_inbox 摘要本轮即触发粗评）
    resident_wakes = resident_trigger_round(
        q, repo_root or qt.REPO_ROOT, dry_run=dry_run, spawn=spawn, now=now)

    pm_pending = len(qt.iter_tickets(q.pm_inbox)) if q.pm_inbox.is_dir() else 0
    role_ready = {r: len(ordered_list) for r, ordered_list in
                  ((r, inbox_by_role[r]) for r in qt.ROLES) if ordered_list}
    reminder_pm = f"PM 有 {pm_pending} 件待验收"
    reminder_roles = [f"role={r} 有 {n} 张票可领" for r, n in role_ready.items()]
    # route_skipped/旧回执/手写 DONE 保留等告警不得静默：进 reminders 可见
    alert_tids = [r["tid"] for r in routed if r.get("alert")]
    if alert_tids:
        reminder_roles.append(
            f"⛔ {len(alert_tids)} 张票待人工核（route_skipped/回执归属/手写 DONE）："
            + "、".join(alert_tids))

    board = None
    if not dry_run:  # 进度板是展示层：失败只记账，不得影响值班员主流程
        try:
            board = str(write_status_board(q, now=now))
        except Exception as exc:  # noqa: BLE001
            board = f"error: {exc}"
            qt.log_line(q, "board_failed", detail=str(exc)[:200])

    return {
        "dry_run": dry_run,
        "spawn": spawn,
        "queue_root": str(q.root),
        "polled": polled,
        "would_poll": would_poll,
        "expired": expired,
        "lease_renewed": lease_renewed,
        "routed": routed,
        "reclaimed": reclaimed,
        "stalled": stalled,
        "seal_isolated": isolated,
        "archived": archived,
        "pm_pending": pm_pending,
        "resident_wakes": resident_wakes,
        "board": board,
        "model_health": {
            "enabled": mh_enabled,
            "deaths": death_events,
            "circuit_skipped": circuit_skipped,
        },
        "reminders": [reminder_pm] + reminder_roles,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="自流转 · 值班员（v2 DS-DEV-361 · 常驻轮询唤醒）")
    p.add_argument("--queue-root", default=str(qt.DEFAULT_QUEUE_ROOT))
    p.add_argument("--repo-root", default=None)
    p.add_argument("--baseline", default=None)
    p.add_argument("--no-spawn", action="store_true",
                   help="灰度：只做超时/收件/体检，不投轮询（v2 已无 spawn，此开关即静默）")
    p.add_argument("--dry-run", action="store_true", help="只算不写")
    p.add_argument("--json", action="store_true")
    p.add_argument("--spawn-cooldown-s", type=int, default=None,
                   help="兼容 no-op（v2 已无 spawn），请改用 --poll-cooldown-s")
    p.add_argument("--poll-cooldown-s", type=int, default=None,
                   help="同角色轮询冷却秒（默认 1800=30min 或 FT_QUEUE_POLL_COOLDOWN_S，下限 1800）")
    args = p.parse_args(argv)

    poll_cd_raw = args.poll_cooldown_s
    if poll_cd_raw is None:  # C-19：样例 cron 的 FT_QUEUE_POLL_COOLDOWN_S 现在真的被读取
        try:
            poll_cd_raw = int((os.environ.get("FT_QUEUE_POLL_COOLDOWN_S") or "").strip()
                              or POLL_COOLDOWN_DEFAULT)
        except ValueError:
            poll_cd_raw = POLL_COOLDOWN_DEFAULT
    poll_cd = max(POLL_COOLDOWN_DEFAULT, poll_cd_raw)  # 硬下限 ≥30min
    repo_root = Path(args.repo_root) if args.repo_root else None
    try:
        summary = run_round(
            Path(args.queue_root), spawn=not args.no_spawn, dry_run=args.dry_run,
            repo_root=repo_root, baseline=args.baseline, poll_cooldown_s=poll_cd,
        )
    except MonitorError as e:
        print(f"[queue_monitor] 失败：{e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    tag = "DRY-RUN" if summary["dry_run"] else "RUN"
    print(f"[queue_monitor] {tag} queue_root={summary['queue_root']}")
    print(f"  投轮询(poll): {sum(1 for x in summary['polled'] if not x.get('failed'))} 投 / "
          f"{sum(1 for x in summary['polled'] if x.get('failed'))} 失败 / 计划 {len(summary['would_poll'])}")
    for s in summary["polled"]:
        if s.get("failed"):
            print(f"    ✗ {s['role']} 票={s['inbox_count']} detail={s.get('detail', '')}")
        else:
            print(f"    + {s['role']} 票={s['inbox_count']} channel={s.get('channel', '')}")
    for s in summary["would_poll"]:
        print(f"    ·(计划) {s['role']} 票={s['inbox_count']}")
    print(f"  死 claimant 回盘(reclaim): {len(summary['reclaimed'])}")
    for e in summary["reclaimed"]:
        print(f"    - {e['tid']} attempt={e['attempt']} claimant={e['claimant']} → {e.get('to', '')}")
    print(f"  超时回盘(expire): {len(summary['expired'])}")
    for e in summary["expired"]:
        print(f"    - {e['tid']} 第 {e['count']} 次 → {e.get('to', 'bad/')}")
    print(f"  租约续期(lease_renewed): {len(summary.get('lease_renewed', []))}")
    for e in summary.get("lease_renewed", []):
        print(f"    - {e['tid']} 心跳新鲜 → lease_until={e['lease_until']}")
    print(f"  收件体检(route): {len(summary['routed'])}")
    skipped_no_repo = []
    alert_tids = []
    for r in summary["routed"]:
        if r.get("alert"):
            alert_tids.append(r["tid"])
        if r.get("skipped"):
            skipped_no_repo.append(r["tid"])
            print(f"    - {r['tid']} ⏭ 跳过（{r.get('note')}）")
        elif r.get("segment_only"):
            print(f"    - {r['tid']} 段回执续跑提示 resume: {r.get('resume')}")
        elif r.get("ok") is None:
            print(f"    - {r['tid']} ⛔ 待人工核（{r.get('note')}）")
        else:
            print(f"    - {r['tid']} {'合格' if r['ok'] else '不合格'} {r.get('failed', [])}")
    for line in summary["reminders"]:
        print(f"  提醒：{line}")
    # C-15 + DS-DEV-736：route_skipped/回执归属不可证/手写 DONE 保留等
    # 告警不得静默放行 → 进程 exit≠0（cron 可感知）。
    if skipped_no_repo:
        print(f"⛔ 告警：{len(skipped_no_repo)} 张票因未提供 --repo-root 跳过 patch 校验："
              f"{'、'.join(skipped_no_repo)}", file=sys.stderr)
        return 2
    if alert_tids:
        print(f"⛔ 告警：{len(alert_tids)} 张票待人工核：{'、'.join(alert_tids)}",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())