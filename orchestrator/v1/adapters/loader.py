#!/usr/bin/env python3
"""orchestrator/v1 · adapters/loader.py —— 配置加载：agents.yaml + 运行时注册表（DS-DEV-316）

解析顺序（设计 §4.4，高优先在前）：
  1. 运行时注册表 `state/agents_runtime.json`（存在且合法则覆盖 yaml 中同角色同类型的 session）；
  2. yaml 的 `${ENV_NAME}` 展开（环境变量未定义 → 跳过该适配器并告警，绝不把 `${VAR}` 字面当会话标识）；
  3. 链尾追加 `fallback`（默认 `fs_queue`）。

失败语义（设计 §4.7）：yaml 缺失 / 解析失败 / 注册表损坏 → **不抛异常**，
该角色直接落兜底链（fs_queue 永远可用），并返回可读告警文本。

密钥纪律（不变量 5）：yaml 的 session 只允许 `${ENV_NAME}` 形式；
字面 40 位 hex 或含 token/secret/key= 的值 → 该条配置判非法并告警。

本模块保持平台无关：适配器类型注册表只登记本单已实现的类型；
其余类型一律实例化为「未实现占位」（deliver 恒 ok=False retryable=True，链式降级继续），
真实实现由后续单在 `ADAPTER_TYPES` 注册后自动生效——换平台只改 yaml，不改核心。
"""
from __future__ import annotations

import importlib
import inspect
import json
import os
import re
import time
from pathlib import Path

import yaml  # 既有项目依赖

import safeio

from .base import SessionAdapter, UnimplementedAdapter
from .fs_queue import FsQueueAdapter
from .null import NullAdapter

# 本单已实现的通道类型；后续单在此注册自己的类型即可
ADAPTER_TYPES: dict[str, type] = {
    "null": NullAdapter,
    "fs_queue": FsQueueAdapter,
}
DEFAULT_FALLBACK = "fs_queue"
DEFAULT_WAKEUP: dict[str, int] = {
    "repeat_sec": 900,
    "backoff": 2,
    "max_wakes": 3,
    "upgrade_after_min": 45,
    "digest_sec": 10800,
}

_ENV_RE = re.compile(r"\A\$\{([A-Za-z_][A-Za-z0-9_]*)\}\Z")
_HEX40_RE = re.compile(r"\A[0-9a-fA-F]{40}\Z")
_SECRET_HINT_RE = re.compile(r"(token|secret|key\s*=)", re.I)
_TYPE_NAME_RE = re.compile(r"\A[a-z][a-z0-9_]*\Z")


def default_config_path() -> Path:
    return safeio.V1_ROOT / "config" / "agents.yaml"


def default_runtime_path() -> Path:
    return safeio.V1_ROOT / "state" / "agents_runtime.json"


def _adapter_class(adapter_type: str) -> type | None:
    """类型 → 适配器类。静态表优先；否则按同名模块动态导入（模块导出 `ADAPTER_CLASS`）。

    加载器本身不写任何平台专名：新增通道 = 在 adapters/ 放一个与类型同名的模块并导出
    `ADAPTER_CLASS`（DS-DEV-318 起）。类型名只允许 `[a-z][a-z0-9_]*`，不做任意导入。
    """
    cls = ADAPTER_TYPES.get(adapter_type)
    if cls is not None:
        return cls
    if not _TYPE_NAME_RE.match(adapter_type):
        return None
    try:
        mod = importlib.import_module(f".{adapter_type}", __package__)
    except Exception:
        return None
    cls = getattr(mod, "ADAPTER_CLASS", None)
    return cls if isinstance(cls, type) else None


def _make(adapter_type: str, session: str | None,
          warnings: list[str], binary: str | None = None) -> SessionAdapter:
    cls = _adapter_class(adapter_type)
    if cls is None:
        # 未注册/未实现的类型 → 占位实例（交付恒失败、可重试），真实实现归后续单
        return UnimplementedAdapter(adapter_type)
    if binary and "binary" in inspect.signature(cls.__init__).parameters:
        return cls(session=session, binary=binary)
    return cls(session=session)


def _fallback_adapter(warnings: list[str], fallback_type: str = DEFAULT_FALLBACK) -> SessionAdapter:
    if fallback_type not in ADAPTER_TYPES:
        warnings.append(f"fallback 类型 {fallback_type!r} 不可用，回落 {DEFAULT_FALLBACK}")
        fallback_type = DEFAULT_FALLBACK
    return _make(fallback_type, None, warnings)


def _load_yaml(path: Path, warnings: list[str]) -> dict | None:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        warnings.append(f"agents.yaml 缺失（{path.name}）：全部角色直接落兜底链")
        return None
    except (OSError, UnicodeDecodeError) as exc:
        warnings.append(f"agents.yaml 读取失败：{exc}：全部角色直接落兜底链")
        return None
    try:
        cfg = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        warnings.append(f"agents.yaml 解析失败（{type(exc).__name__}）：全部角色直接落兜底链")
        return None
    if not isinstance(cfg, dict):
        warnings.append("agents.yaml 顶层不是映射：全部角色直接落兜底链")
        return None
    return cfg


def _load_registry(path: Path, warnings: list[str]) -> dict[str, dict[str, str]]:
    """运行时注册表：{role: {adapter_type: session}}。缺失=正常；损坏=告警后忽略。"""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        warnings.append(f"运行时注册表读取失败：{exc}：回落 yaml")
        return {}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        warnings.append(f"运行时注册表损坏（{type(exc).__name__}）：回落 yaml")
        return {}
    if not isinstance(data, dict):
        warnings.append("运行时注册表顶层不是映射：忽略")
        return {}
    out: dict[str, dict[str, str]] = {}
    for role, types in data.items():
        if not isinstance(role, str) or not isinstance(types, dict):
            warnings.append(f"运行时注册表角色段非法（role={role!r}）：忽略该角色")
            continue
        out[role] = {t: s for t, s in types.items()
                     if isinstance(t, str) and isinstance(s, str) and s.strip()}
    return out


def _resolve_session(entry: dict, adapter_type: str, role: str,
                     registry: dict[str, dict[str, str]], env: dict[str, str],
                     warnings: list[str]) -> tuple[bool, str | None]:
    """返回 (是否可用, session 值)。优先级：运行时注册表 > yaml env > 判非法/跳过。"""
    reg = registry.get(role, {}).get(adapter_type)
    if reg:
        return True, reg
    session = entry.get("session")
    if session is None:
        return True, None
    if not isinstance(session, str) or not session.strip():
        warnings.append(f"角色 {role} 适配器 {adapter_type}：session 值非法，该条判非法跳过")
        return False, None
    m = _ENV_RE.match(session.strip())
    if m:
        val = env.get(m.group(1), "").strip()
        if not val:
            warnings.append(f"角色 {role} 适配器 {adapter_type}：环境变量 "
                            f"{m.group(1)} 未定义，跳过该适配器（不把字面量当会话标识）")
            return False, None
        return True, val
    if _HEX40_RE.match(session.strip()) or _SECRET_HINT_RE.search(session):
        warnings.append(f"角色 {role} 适配器 {adapter_type}：session 疑似密钥字面量，判非法跳过"
                        "（yaml 只允许 ${ENV_NAME}，密钥不进仓库）")
        return False, None
    warnings.append(f"角色 {role} 适配器 {adapter_type}：session 只允许 ${{ENV_NAME}} 形式，"
                    f"字面值 {session.strip()!r} 判非法跳过")
    return False, None


def _chain_probe_path() -> Path:
    """探活结果缓存（只写 v1 state 白名单内）。"""
    return Path(__file__).resolve().parents[1] / "state" / "chain_probe.json"


def _read_chain_probe_cache() -> dict:
    try:
        obj = json.loads(_chain_probe_path().read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_chain_probe_cache(data: dict) -> None:
    p = _chain_probe_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
        tmp.replace(p)
    except OSError:
        pass


def probe_session_alive(adapter: SessionAdapter, role: str, *,
                        force: bool = False) -> tuple[str, str]:
    """会话存活探活（DS-DEV-337 T8）。

    status ∈ alive | needs_attention | dead | unknown。
    优先宿主 hint（常驻宿主状态文件，避免每轮 cron 真起 app-server 子进程）；
    否则 `adapter.probe`。异常一律 unknown 并留告警文本，**绝不**抛给推送面。
    短 TTL 缓存 `state/chain_probe.json`（`FT_CHAIN_PROBE_TTL_S`，缺省 60s）。
    """
    name = getattr(adapter, "name", type(adapter).__name__)
    key = f"{role}|{name}"
    now = time.time()
    try:
        ttl = float(os.environ.get("FT_CHAIN_PROBE_TTL_S") or 60)
    except ValueError:
        ttl = 60.0
    cache = _read_chain_probe_cache()
    if not force:
        hit = cache.get(key)
        if isinstance(hit, dict) and (now - float(hit.get("ts") or 0)) <= ttl:
            return str(hit.get("status") or "unknown"), str(hit.get("detail") or "cached")
    status, detail = "unknown", ""
    hint = getattr(adapter, "host_alive_hint", None)
    if callable(hint):
        try:
            h = hint(role)
            if isinstance(h, (tuple, list)) and h:
                st0 = str(h[0] or "unknown")
                if st0 in ("alive", "needs_attention", "dead"):
                    status = st0
                    detail = str(h[1] if len(h) > 1 else st0)
            elif h is True:
                status, detail = "alive", "host-hint"
        except Exception as exc:  # noqa: BLE001
            detail = f"host-hint:{type(exc).__name__}"
    if status == "unknown":
        try:
            pr = adapter.probe(role)
            status = str(getattr(pr, "status", "unknown") or "unknown")
            detail = str(getattr(pr, "detail", "") or status)
        except Exception as exc:  # noqa: BLE001
            status, detail = "unknown", f"probe异常:{type(exc).__name__}"
    cache[key] = {"ts": now, "status": status, "detail": (detail or "")[:240],
                  "role": role, "adapter": name}
    _write_chain_probe_cache(cache)
    return status, detail


def _filter_dead_chain(chain: list[SessionAdapter], role: str,
                       warnings: list[str], *, force: bool = False,
                       fallback_type: str | None = None
                       ) -> list[SessionAdapter]:
    """剔除探活 dead 的适配器；needs_attention/unknown 保留；链尾 fallback 永不剔。"""
    fb = fallback_type or DEFAULT_FALLBACK
    if not chain:
        return [_fallback_adapter(warnings, fb)]
    kept: list[SessionAdapter] = []
    for a in chain:
        aname = getattr(a, "name", type(a).__name__)
        if aname == fb:
            kept.append(a)
            continue
        try:
            st, dtl = probe_session_alive(a, role, force=force)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"session_probe_error: {role}/{aname} → {exc}")
            kept.append(a)
            continue
        if st == "dead":
            warnings.append(f"session_dead: {role}/{aname} → {dtl}")
            continue
        if st == "needs_attention":
            warnings.append(f"session_attention: {role}/{aname} → {dtl}")
        elif st == "unknown":
            warnings.append(f"session_unknown: {role}/{aname} → {dtl}")
        kept.append(a)
    if not kept or getattr(kept[-1], "name", "") != fb:
        kept.append(_make(fb, None, warnings))
    return kept


def _probe_requested(cfg, env_map, probe_alive: bool | None) -> bool:
    """是否启用 T8 探活：显式参数 > env FT_PROBE_CHAIN > yaml probe_chain。"""
    if probe_alive is not None:
        return bool(probe_alive)
    raw = None
    try:
        raw = (env_map or os.environ).get("FT_PROBE_CHAIN")
    except AttributeError:
        raw = os.environ.get("FT_PROBE_CHAIN")
    if raw is None:
        raw = os.environ.get("FT_PROBE_CHAIN")
    if str(raw or "").strip().lower() in ("1", "true", "yes", "on"):
        return True
    if isinstance(cfg, dict) and cfg.get("probe_chain") is True:
        return True
    return False


def load_chain(role: str, *,
               config_path: Path | str | None = None,
               runtime_path: Path | str | None = None,
               env: dict[str, str] | None = None,
               probe_alive: bool | None = None,
               force_probe: bool = False) -> tuple[list[SessionAdapter], list[str]]:
    """取角色推送链。永不抛异常；返回 (适配器列表, 告警文本列表)。

    链非空保证：任何失败路径末尾都有 fallback（默认 fs_queue）。
    DS-DEV-337 T8：可选会话存活探活剔除 dead（默认关——避免 cron 每轮真 probe）。
    开法：`probe_alive=True` / env `FT_PROBE_CHAIN=1` / yaml `probe_chain: true`。
    """
    warnings: list[str] = []
    env_map = os.environ if env is None else env
    cfg = _load_yaml(Path(config_path) if config_path else default_config_path(), warnings)
    reg_path = Path(runtime_path) if runtime_path else default_runtime_path()
    registry = _load_registry(reg_path, warnings)

    if cfg is not None:
        try:
            roles = cfg.get("roles") if isinstance(cfg.get("roles"), dict) else None
            if roles is None:
                warnings.append("agents.yaml 缺 roles 映射：该角色落兜底链")
            section = (roles or {}).get(role)
            if not isinstance(section, dict):
                warnings.append(f"agents.yaml 无角色 {role!r} 配置：落兜底链")
                section = None
            entries = (section or {}).get("adapters")
            if entries is not None and not isinstance(entries, list):
                warnings.append(f"角色 {role} 的 adapters 不是列表：忽略")
                entries = None
            fallback_type = cfg.get("fallback")
            if not isinstance(fallback_type, str) or not fallback_type.strip():
                fallback_type = DEFAULT_FALLBACK
            chain: list[SessionAdapter] = []
            seen: set[str] = set()
            for entry in entries or []:
                if not isinstance(entry, dict):
                    warnings.append(f"角色 {role}：适配器条目不是映射，跳过：{entry!r}")
                    continue
                t = entry.get("type")
                if not isinstance(t, str) or not t.strip():
                    warnings.append(f"角色 {role}：适配器条目缺 type，跳过：{entry!r}")
                    continue
                t = t.strip()
                if t in seen:
                    continue
                ok, session = _resolve_session(entry, t, role, registry, env_map, warnings)
                if not ok:
                    continue
                seen.add(t)
                binary = entry.get("binary")
                chain.append(_make(t, session, warnings,
                                   binary if isinstance(binary, str) else None))
            if fallback_type not in seen:
                chain.append(_fallback_adapter(warnings, fallback_type))
            if not chain:  # 理论上到不了（fallback 恒在），双保险
                chain.append(_fallback_adapter(warnings))
            # DS-DEV-337 T8：按需探活剔除 dead（链尾 fallback 仍保留）
            if _probe_requested(cfg, env_map, probe_alive):
                chain = _filter_dead_chain(
                    chain, role, warnings, force=force_probe,
                    fallback_type=fallback_type)
            return chain, warnings
        except Exception as exc:  # 结构性异常也不得抛给调用方（设计 §4.7）
            warnings.append(f"agents.yaml 处理异常（{type(exc).__name__}: {exc}）：落兜底链")
    return [_fallback_adapter(warnings)], warnings


def load_wakeup(*, config_path: Path | str | None = None) -> tuple[dict[str, int], list[str]]:
    """wakeup 参数（设计 §4.4 五参数）：缺省/坏值回落默认，不抛异常。"""
    warnings: list[str] = []
    out = dict(DEFAULT_WAKEUP)
    cfg = _load_yaml(Path(config_path) if config_path else default_config_path(), warnings)
    if cfg:
        sec = cfg.get("wakeup")
        if isinstance(sec, dict):
            for k in DEFAULT_WAKEUP:
                v = sec.get(k)
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    if v is not None:
                        warnings.append(f"wakeup.{k} 非数值，回落默认 {DEFAULT_WAKEUP[k]}")
                    continue
                out[k] = int(v)
        elif sec is not None:
            warnings.append("agents.yaml wakeup 段不是映射：回落默认参数")
    return out, warnings
