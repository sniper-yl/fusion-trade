#!/usr/bin/env python3
"""scripts/model_health.py —— 模型健康熔断：死亡判定 / 熔断停投 / 半开探活 / 手动复位（SYS-9）

为什么有这个脚本：
  2026-12-28 magpie 路由到不支持 function call 的模型，de 会话启动即死、值班员每分钟空投，
  5 张票卡了约 2 小时靠人工发现；2026-12-29 又遇 400/409。编排层不能替 magpie 选模型，
  能做的是「发现坏死 → 停投 → 告警 → 半开探活 → 恢复后自动续投」，把 2 小时静默停摆
  变成 5 分钟内停投并喊人。

机制（规格 §三）：
  1. 死亡判定：某角色投递后 `death_window_s`（默认 180s）内没有认领任何票，
     或该轮投递日志命中模型通道错误签名词表 → 记一次「启动死亡」。
  2. 熔断：同一角色连续 `max_consecutive_deaths`（默认 2）次死亡 → 该角色熔断，
     停止投递（票留在 inbox 不丢），写 alarm（`orchestrator/v1/state/alarm.jsonl`）。
  3. 半开探活：熔断 `half_open_s`（默认 600s）后允许投一条探活；探活成功（认领）即复位，
     探活再死则继续熔断并重新计时。
  4. 手动复位：`model_health.py reset <role>` 即时生效。
  5. 状态可见：`_queue/_state/circuit_<role>.json`；投递标记 `_queue/_state/poll_<role>.json`。
  6. 灰度：`config/model_health.yaml` 的 `enabled` 默认 **false**，关=完全不改变现有行为。

用法：
  model_health.py status [--role de] [--queue-root ...]   # 读状态（只读）
  model_health.py reset <role>                            # 手动复位（删状态）
  model_health.py record-death <role> --signature http_400 # 人工/测试记一次死亡
  model_health.py record-success <role>                   # 人工/测试记一次成功
  model_health.py match --text-file <log>                 # 签名词表命中（可配置，新增签名不改代码）

本模块只读写 `_queue/_state/` 与 `alarm.jsonl`（告警），不写库、不改票。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "model_health.yaml"
DEFAULT_QUEUE_ROOT = REPO_ROOT / "虚拟团队" / "流转" / "_queue"
ALARM_PATH = REPO_ROOT / "orchestrator" / "v1" / "state" / "alarm.jsonl"
TZ = timezone(timedelta(hours=8))

DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "death_window_s": 180,
    "max_consecutive_deaths": 2,
    "half_open_s": 600,
    "signatures": [
        "http 400", "400 bad request", "status=400", "status 400",
        "http 409", "409 conflict",
        "function call", "does not support function",
        "invalid api key", "invalid_api_key",
        "model not found", "model_not_found",
        "api error", "upstream error",
    ],
}


# ---------------------------------------------------------------- 配置

def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """读 `config/model_health.yaml` 并与默认值合并；`FT_MODEL_HEALTH=off` 强制关。"""
    cfg = dict(DEFAULTS)
    p = Path(path) if path else DEFAULT_CONFIG
    if p.is_file() and yaml is not None:
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            data = {}
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if v is not None})
    if os.environ.get("FT_MODEL_HEALTH", "").strip().lower() in {"off", "0", "false"}:
        cfg["enabled"] = False
    if os.environ.get("FT_MODEL_HEALTH", "").strip().lower() in {"on", "1", "true"}:
        cfg["enabled"] = True
    cfg["signatures"] = [str(x).strip().lower() for x in (cfg.get("signatures") or []) if str(x).strip()]
    return cfg


# ---------------------------------------------------------------- 状态 IO

def state_dir(queue_root: str | Path | None = None) -> Path:
    d = Path(queue_root) if queue_root else DEFAULT_QUEUE_ROOT
    return d / "_state"


def _state_path(queue_root: str | Path | None, role: str) -> Path:
    return state_dir(queue_root) / f"circuit_{role}.json"


def _poll_marker_path(queue_root: str | Path | None, role: str) -> Path:
    return state_dir(queue_root) / f"poll_{role}.json"


def _now(now: datetime | None = None) -> datetime:
    return now or datetime.now(TZ)


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(TZ).isoformat(timespec="seconds") if dt else None


def _parse(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=TZ)


def read_state(queue_root: str | Path | None, role: str) -> dict[str, Any]:
    p = _state_path(queue_root, role)
    base = {"role": role, "state": "closed", "deaths": 0, "last_error": None,
            "tripped_at": None, "last_success_at": None, "manual_reset_at": None,
            "updated_at": None}
    if not p.is_file():
        return base
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return base
    if not isinstance(data, dict):
        return base
    base.update(data)
    base["role"] = role
    return base


def write_state(queue_root: str | Path | None, st: dict[str, Any]) -> Path:
    p = _state_path(queue_root, st["role"])
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


# ---------------------------------------------------------------- 判定

def trip_status(st: dict[str, Any], cfg: dict[str, Any], now: datetime | None = None) -> str:
    """返回 closed / open / half_open。

    open 且距 `tripped_at` 已过 `half_open_s` → half_open（允许一次探活投递）。
    """
    if st.get("state") != "open":
        return "closed"
    tripped = _parse(st.get("tripped_at"))
    if tripped is None:
        return "open"
    if _now(now) - tripped >= timedelta(seconds=int(cfg.get("half_open_s", 600))):
        return "half_open"
    return "open"


def record_death(queue_root: str | Path | None, role: str, signature: str,
                 cfg: dict[str, Any] | None = None, now: datetime | None = None) -> dict[str, Any]:
    """记一次启动死亡；达到阈值即熔断。返回 {state, tripped, deaths, signature}。"""
    cfg = cfg or load_config()
    st = read_state(queue_root, role)
    if st.get("state") == "open" and trip_status(st, cfg, now) == "half_open":
        # 半开探活又死：重新计时，不累加无意义计数
        st["deaths"] = int(st.get("deaths") or 0) + 1
        st["state"] = "open"
        st["tripped_at"] = _iso(_now(now))
        st["last_error"] = signature
        st["updated_at"] = _iso(_now(now))
        write_state(queue_root, st)
        return {"state": "open", "tripped": True, "deaths": st["deaths"], "signature": signature}

    deaths = int(st.get("deaths") or 0) + 1
    max_deaths = int(cfg.get("max_consecutive_deaths", 2))
    tripped = deaths >= max_deaths
    st.update({
        "deaths": deaths,
        "last_error": signature,
        "updated_at": _iso(_now(now)),
        "state": "open" if tripped else "closed",
    })
    if tripped:
        st["tripped_at"] = _iso(_now(now))
    write_state(queue_root, st)
    return {"state": st["state"], "tripped": tripped, "deaths": deaths, "signature": signature}


def record_success(queue_root: str | Path | None, role: str,
                   now: datetime | None = None) -> dict[str, Any]:
    """认领成功 → 复位（死亡计数清零、状态 closed）。"""
    st = read_state(queue_root, role)
    st.update({"state": "closed", "deaths": 0, "last_error": None,
               "tripped_at": None, "last_success_at": _iso(_now(now)),
               "updated_at": _iso(_now(now))})
    write_state(queue_root, st)
    return st


def reset(queue_root: str | Path | None, role: str, now: datetime | None = None) -> dict[str, Any]:
    """手动复位：即时生效（状态 closed、计数清零），保留复位时间便于审计。"""
    st = read_state(queue_root, role)
    st.update({"state": "closed", "deaths": 0, "tripped_at": None, "last_error": None,
               "manual_reset_at": _iso(_now(now)), "updated_at": _iso(_now(now))})
    write_state(queue_root, st)
    return st


# ---------------------------------------------------------------- 投递标记

def write_poll_marker(queue_root: str | Path | None, role: str, *, log: str | None = None,
                      tickets: list[str] | None = None, now: datetime | None = None) -> Path:
    p = _poll_marker_path(queue_root, role)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = {"role": role, "ts": _iso(_now(now)), "log": log, "tickets": tickets or []}
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


def read_poll_marker(queue_root: str | Path | None, role: str) -> dict[str, Any] | None:
    p = _poll_marker_path(queue_root, role)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if isinstance(data, dict) else None


def clear_poll_marker(queue_root: str | Path | None, role: str) -> None:
    p = _poll_marker_path(queue_root, role)
    if p.is_file():
        try:
            p.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------- 签名

def match_signature(text: str, cfg: dict[str, Any] | None = None) -> str | None:
    """命中签名词表返回签名（小写原文），否则 None。词表可配置，新增签名不改代码。"""
    cfg = cfg or load_config()
    low = (text or "").lower()
    for sig in cfg.get("signatures") or []:
        if sig and sig in low:
            return sig
    return None


def scan_log_for_signature(log_path: str | None, cfg: dict[str, Any] | None = None,
                           tail_bytes: int = 8192) -> str | None:
    if not log_path:
        return None
    p = Path(log_path)
    if not p.is_file():
        return None
    try:
        with p.open("rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            text = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    return match_signature(text, cfg)


# ---------------------------------------------------------------- 告警

def append_alarm(role: str, signature: str, deaths: int,
                 alarm_path: str | Path | None = None, now: datetime | None = None) -> Path:
    """写一条 alarm（复用现有 alarm.jsonl 通道，格式向后兼容：at/task/reasons）。"""
    p = Path(alarm_path) if alarm_path else ALARM_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "at": _iso(_now(now)),
        "task": "SYS-9",
        "kind": "model_circuit_trip",
        "role": role,
        "signature": signature,
        "deaths": deaths,
        "reasons": [f"模型熔断：role={role} 连续 {deaths} 次启动死亡（签名={signature}），"
                    f"已停投；票留在 inbox，半开探活后自动续投"],
    }
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return p


# ---------------------------------------------------------------- 扫描

def sweep_deaths(queue_root: str | Path | None, cfg: dict[str, Any],
                 now: datetime | None = None,
                 claim_ts: Callable[[str], datetime | None] | None = None,
                 log_path: Callable[[str], str | None] | None = None,
                 alarm_path: str | Path | None = None,
                 dry_run: bool = False) -> list[dict[str, Any]]:
    """扫所有角色的投递标记，判死亡 / 恢复。返回事件列表（供日志与告警）。

    claim_ts(role) → 该角色最近一次认领时间。
    log_path(role) → 该角色最近一次投递日志路径（只读尾部 8KB 错误签名扫描）。

    R7（PM-1710）口径：无认领超窗 **或** 本次投递日志命中错误签名均记死亡；
    错误签名优先于认领判定——已认领不能遮蔽本轮错误；同一次投递只计一次；
    无签名且已认领才判 recover（不误杀）。
    """
    events: list[dict[str, Any]] = []
    now = _now(now)
    window = timedelta(seconds=int(cfg.get("death_window_s", 180)))
    d = state_dir(queue_root)
    if not d.is_dir():
        return events
    for marker_file in sorted(d.glob("poll_*.json")):
        role = marker_file.stem.replace("poll_", "", 1)
        marker = read_poll_marker(queue_root, role)
        ts = _parse(marker.get("ts")) if marker else None
        if ts is None:
            if not dry_run:
                clear_poll_marker(queue_root, role)
            continue
        if now - ts < window:
            continue
        # 签名扫描优先：已认领也不能遮蔽本轮投递日志中的错误签名
        signature = None
        if log_path:
            signature = scan_log_for_signature(log_path(role), cfg)
        claimed = claim_ts(role) if claim_ts else None
        if signature is None and claimed is not None and claimed > ts:
            if not dry_run:
                clear_poll_marker(queue_root, role)
                record_success(queue_root, role, now)
            events.append({"kind": "recover", "role": role, "ts": _iso(now)})
            continue
        if signature is None:
            signature = "no_claim_within_window"
        if dry_run:
            events.append({"kind": "death", "role": role, "signature": signature,
                           "ts": _iso(now), "dry_run": True})
            continue
        res = record_death(queue_root, role, signature, cfg, now)
        clear_poll_marker(queue_root, role)
        events.append({"kind": "trip" if res["tripped"] else "death", "role": role,
                       "signature": signature, "deaths": res["deaths"], "ts": _iso(now)})
        if res["tripped"]:
            append_alarm(role, signature, res["deaths"], alarm_path=alarm_path, now=now)
    return events


# ---------------------------------------------------------------- CLI

def _status_rows(queue_root, cfg, now) -> list[dict[str, Any]]:
    roles = set()
    d = state_dir(queue_root)
    if d.is_dir():
        for p in d.glob("circuit_*.json"):
            roles.add(p.stem.replace("circuit_", "", 1))
        for p in d.glob("poll_*.json"):
            roles.add(p.stem.replace("poll_", "", 1))
    rows = []
    for role in sorted(roles):
        st = read_state(queue_root, role)
        st["effective"] = trip_status(st, cfg, now)
        st["pending_poll"] = read_poll_marker(queue_root, role) is not None
        rows.append(st)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="模型健康熔断（SYS-9）")
    ap.add_argument("--queue-root", default=None)
    ap.add_argument("--config", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("status", help="读熔断状态（只读）")
    p.add_argument("--role", default=None)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("reset", help="手动复位某角色")
    p.add_argument("role")

    p = sub.add_parser("record-death", help="记一次启动死亡")
    p.add_argument("role")
    p.add_argument("--signature", default="manual")

    p = sub.add_parser("record-success", help="记一次认领成功（复位）")
    p.add_argument("role")

    p = sub.add_parser("match", help="签名词表命中")
    p.add_argument("--text-file", required=True)

    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    qroot = args.queue_root
    now = datetime.now(TZ)

    if args.cmd == "status":
        rows = _status_rows(qroot, cfg, now)
        if args.role:
            rows = [r for r in rows if r["role"] == args.role]
        if args.json:
            print(json.dumps({"enabled": cfg["enabled"], "roles": rows},
                             ensure_ascii=False, indent=2))
        else:
            print(f"enabled={cfg['enabled']} death_window_s={cfg['death_window_s']} "
                  f"max_deaths={cfg['max_consecutive_deaths']} half_open_s={cfg['half_open_s']}")
            if not rows:
                print("（无熔断状态记录）")
            for r in rows:
                print(f"  {r['role']:<6} state={r['effective']:<9} deaths={r['deaths']} "
                      f"last_error={r['last_error'] or '-'} pending_poll={r['pending_poll']}")
        return 0

    if args.cmd == "reset":
        st = reset(qroot, args.role, now)
        print(f"reset {args.role}: state={st['state']} deaths={st['deaths']} "
              f"manual_reset_at={st['manual_reset_at']}")
        return 0

    if args.cmd == "record-death":
        res = record_death(qroot, args.role, args.signature, cfg, now)
        if res["tripped"]:
            append_alarm(args.role, args.signature, res["deaths"], now=now)
        print(f"record-death {args.role}: {res}")
        return 0

    if args.cmd == "record-success":
        st = record_success(qroot, args.role, now)
        print(f"record-success {args.role}: state={st['state']} deaths={st['deaths']}")
        return 0

    if args.cmd == "match":
        text = Path(args.text_file).read_text(encoding="utf-8", errors="replace")
        hit = match_signature(text, cfg)
        print(hit or "(无命中)")
        return 0 if hit else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
