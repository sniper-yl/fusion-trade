#!/usr/bin/env python3
"""orchestrator/v1 · levels.py —— 异常分级 / 三类熔断 / 分级告警（DS-DEV-356 · 需求分解 §八/§九）

**只做处置分级，不做业务判定**：本模块不判 PASS/FAIL、不改受控六词、不写索引/台账/流水。

§九 9.1 五级（数值按 §九 建议基线，架构裁定见 DS-AR-075 §十二）：
  - **L0 自动重试**：同动作重投，退避 `900s × 2^(n-1)`，最多 3 次（复用 wakeup max_wakes=3）
  - **L1 自动降级**：换链序下一适配器；链尽 → L3
  - **L2 结构退回**：回上游补齐，**不判 PASS/FAIL**（结构门在 `structure_gate.py`）
  - **L3 告警升级**：写 `state/escalations.jsonl`（`level:"L3"`）+ 待转发清单；
    触发 = 连续 3 次未成（第 4 次起）或 45min 无进展（复用 `upgrade_after_min=45`）
  - **L4 停单**：单卡 hold（`kind="stopped_l4"`），PM 介入后 `resume`；≥6 次未成 或 ≥2h 无进展

§九 9.2 三类熔断：
  - **单卡**：同一 (单号, 阶段) 累计失败 ≥6 → L4 停单（只停该卡，其余在途卡照常推进）
  - **角色**：同角色连续 3 张卡在环节 4 失败 → 停用该角色自动投递（全转人工）+ L3
  - **全局**：5 分钟内 ≥5 张卡失败，或 heartbeat 停摆（>30min 未 tick）→ 自流转整体降级手动 + L3

§九 9.3 告警落点：`state/escalations.jsonl`（每行一条 JSON，含 `level`）；幂等由 `nonce` 保证
（同 (单号, 阶段, 级别, nonce) 在去重窗口内不重复写；**换 nonce = 换指纹，必须放行**，E8）。
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import safeio

LEVELS = ("L0", "L1", "L2", "L3", "L4")
CARD_L4_FAILS = 6
ROLE_STREAK = 3
GLOBAL_WINDOW_S = 300.0
GLOBAL_CARDS = 5
STALL_S = 1800.0          # heartbeat 停摆阈值（30min）
UPGRADE_AFTER_S = 2700.0  # 45min 无进展 → L3
L4_AFTER_S = 7200.0       # 2h 无进展 → L4
DEDUP_WINDOW_S = 900.0

ESC_LOG_NAME = "state/escalations.jsonl"


def _v1_root() -> Path:
    return Path(safeio.V1_ROOT)


def _state_dir() -> Path:
    p = _v1_root() / "state"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ledger_path() -> Path:
    return _state_dir() / "levels.json"


def esc_log_path() -> Path:
    return _v1_root() / ESC_LOG_NAME


def heartbeat_path() -> Path:
    return _state_dir() / "heartbeat.json"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _load() -> dict:
    try:
        led = json.loads(ledger_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        led = {}
    led.setdefault("cards", {})
    led.setdefault("role_streak", {})
    led.setdefault("global", [])
    led.setdefault("escalated", {})
    return led


def _save(led: dict) -> None:
    p = ledger_path()
    tmp = p.with_name(p.name + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(led, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


def classify(card: dict, now: datetime | None = None) -> tuple[str, str, int]:
    """按失败次数与滞留时长定级 → (level, action, backoff_s)。"""
    now = now or now_utc()
    fails = int(card.get("fails") or 0)
    first = _parse(card.get("first_at"))
    elapsed = (now - first).total_seconds() if first else 0.0
    backoff = int(900 * (2 ** max(0, fails - 1)))
    if fails >= CARD_L4_FAILS or elapsed >= L4_AFTER_S:
        return "L4", "停单：单卡 hold(kind=stopped_l4)，PM 显式 resume", backoff
    if fails >= ROLE_STREAK + 1 or elapsed >= UPGRADE_AFTER_S:
        return "L3", "告警升级：escalations.jsonl(level=L3) + 待转发清单，人工介入", backoff
    if fails >= ROLE_STREAK:
        return "L1", "自动降级：换链序下一适配器；链尽 → L3", backoff
    return "L0", f"自动重试：退避 {backoff}s 后重投（max_wakes=3）", backoff


def check_breakers(now: datetime | None = None, led: dict | None = None) -> list[dict]:
    """三类熔断判定（只读，返回命中的熔断项）。"""
    now = now or now_utc()
    led = led if led is not None else _load()
    hits: list[dict] = []
    for key, card in led["cards"].items():
        if int(card.get("fails") or 0) >= CARD_L4_FAILS:
            hits.append({"kind": "card", "key": key, "task_id": card.get("task_id"),
                         "stage": card.get("stage"), "fails": card.get("fails"),
                         "action": "L4 停单（该卡 hold，其余卡继续）"})
    for role, st in led["role_streak"].items():
        cards = st.get("cards") or []
        if len(cards) >= ROLE_STREAK:
            hits.append({"kind": "role", "key": role, "role": role, "cards": cards,
                         "action": "停用该角色自动投递（全转人工）+ L3"})
    recent = [g for g in led["global"]
              if (now - (_parse(g.get("at")) or now)).total_seconds() <= GLOBAL_WINDOW_S]
    distinct = sorted({g.get("task_id") for g in recent})
    if len(distinct) >= GLOBAL_CARDS:
        hits.append({"kind": "global", "key": "window", "cards": distinct,
                     "action": f"{int(GLOBAL_WINDOW_S)}s 内 ≥{GLOBAL_CARDS} 张卡失败 → 降级手动 + L3"})
    if heartbeat_stalled(now):
        hits.append({"kind": "global", "key": "heartbeat_stall", "action":
                     f"heartbeat >{int(STALL_S)}s 未 tick → 降级手动 + L3"})
    return hits


def record_failure(task_id: str, stage: str, role: str, kind: str, detail: str = "",
                   now: datetime | None = None) -> dict:
    """记一次失败并定级（L0–L4）。返回 {level, fails, action, backoff_s, breakers}。"""
    now = now or now_utc()
    led = _load()
    key = f"{task_id}::{stage}"
    card = led["cards"].setdefault(key, {"task_id": task_id, "stage": stage, "role": role,
                                         "fails": 0, "first_at": _iso(now)})
    card.update({"task_id": task_id, "stage": stage, "role": role,
                 "fails": int(card.get("fails") or 0) + 1,
                 "last_at": _iso(now), "kind": kind, "detail": detail[:300]})
    lv, action, backoff = classify(card, now)
    card["level"] = lv
    led["global"].append({"task_id": task_id, "stage": stage, "role": role,
                          "kind": kind, "at": _iso(now)})
    led["global"] = [g for g in led["global"]
                     if (now - (_parse(g.get("at")) or now)).total_seconds() <= max(GLOBAL_WINDOW_S, 60.0)]
    hits = check_breakers(now, led)
    for h in hits:
        if h["kind"] == "role" and h.get("role") == role:
            card["level"] = lv = "L3"
    _save(led)
    return {"level": lv, "fails": card["fails"], "action": action,
            "backoff_s": backoff, "breakers": hits}


def record_success(task_id: str, stage: str, role: str = "",
                   now: datetime | None = None) -> None:
    """成功后清零该卡计数（角色连续失败链被打断）。"""
    now = now or now_utc()
    led = _load()
    led["cards"].pop(f"{task_id}::{stage}", None)
    if role:
        led["role_streak"].pop(role, None)
    _save(led)


def record_role_failure(role: str, task_id: str, now: datetime | None = None) -> dict:
    """角色维度失败链：同角色连续 3 张**不同卡**失败 → 角色熔断。"""
    now = now or now_utc()
    led = _load()
    st = led["role_streak"].setdefault(role, {"cards": [], "at": _iso(now)})
    cards = [c for c in (st.get("cards") or []) if c != task_id]
    cards.append(task_id)
    st["cards"] = cards[-ROLE_STREAK:]
    st["at"] = _iso(now)
    _save(led)
    return {"role": role, "cards": st["cards"], "tripped": len(st["cards"]) >= ROLE_STREAK}


def escalate(level: str, task_id: str, stage: str, role: str, kind: str, detail: str,
             action: str = "", nonce: str | None = None,
             now: datetime | None = None) -> bool:
    """写分级告警（§九 9.3）。幂等：同 (单号, 阶段, 级别, nonce) 窗口内不重复写；
    换 nonce → 换指纹 → 必写（E8）。返回是否新写入。"""
    if level not in LEVELS:
        raise ValueError(f"未知级别：{level}（只认 {LEVELS}）")
    now = now or now_utc()
    nonce = nonce or uuid.uuid4().hex
    led = _load()
    dkey = f"{task_id}|{stage}|{level}"
    prev = led["escalated"].get(dkey)
    if prev and prev.get("nonce") == nonce:
        at = _parse(prev.get("at"))
        if at and (now - at).total_seconds() < DEDUP_WINDOW_S:
            return False  # 同指纹、窗口内 → 幂等跳过
    rec = {"at": _iso(now), "event": "escalated", "source": "levels",
           "level": level, "task_id": task_id, "stage": stage, "role": role,
           "kind": kind, "detail": detail[:500], "action": action, "nonce": nonce}
    p = esc_log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    led["escalated"][dkey] = {"at": _iso(now), "nonce": nonce, "level": level}
    _save(led)
    return True


def suppress_dispatch(role: str, now: datetime | None = None) -> str | None:
    """熔断期间是否抑制该角色的自动投递。返回熔断类型（global / role / None）。"""
    for h in check_breakers(now):
        if h["kind"] == "global":
            return "global"
        if h["kind"] == "role" and h.get("role") == role:
            return "role"
    return None


def stop_card(task_id: str, stage: str, reasons: list[str],
              now: datetime | None = None) -> Path:
    """L4 停单：只给该卡写 hold（kind=stopped_l4），其余卡不受影响（E7 隔离）。"""
    now = now or now_utc()
    p = _v1_root() / "state" / "hold" / f"{task_id}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = [f"# HOLD：{task_id}（L4 停单）", "",
            f"- 时间：{_iso(now)}｜类型：stopped_l4",
            "- 处置：该卡停在当前阶段，禁自动投递；PM 显式 resume 后解除"
            "（其余在途卡不受影响）", "", "## 原因", *[f"- {r}" for r in reasons]]
    safeio.v1_write(str(p.relative_to(_v1_root())), "\n".join(body) + "\n")
    return p


def resume_card(task_id: str) -> bool:
    """PM 显式 resume：清 L4 hold 与计数。"""
    p = _v1_root() / "state" / "hold" / f"{task_id}.md"
    led = _load()
    for k in [k for k in led["cards"] if led["cards"][k].get("task_id") == task_id]:
        led["cards"].pop(k, None)
    _save(led)
    if p.exists():
        p.unlink()
        return True
    return False


def heartbeat_tick(now: datetime | None = None) -> dict:
    now = now or now_utc()
    rec = {"at": _iso(now), "pid": os.getpid(), "nonce": uuid.uuid4().hex}
    p = heartbeat_path()
    tmp = p.with_name(p.name + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(rec), encoding="utf-8")
    os.replace(tmp, p)
    return rec


def heartbeat_stalled(now: datetime | None = None) -> bool:
    """heartbeat 停摆 = 有记录且超过 STALL_S 未 tick（无记录不误判，首次 tick 建立基线）。"""
    now = now or now_utc()
    try:
        rec = json.loads(heartbeat_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        return False
    at = _parse(rec.get("at"))
    return bool(at) and (now - at).total_seconds() > STALL_S


def status() -> dict:
    """只读状态（board/巡检用）：计数、级别、熔断。"""
    led = _load()
    return {"cards": led["cards"], "role_streak": led["role_streak"],
            "breakers": check_breakers(led=led), "escalated": led["escalated"],
            "heartbeat_stalled": heartbeat_stalled()}
