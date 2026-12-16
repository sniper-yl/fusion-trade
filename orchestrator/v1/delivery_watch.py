#!/usr/bin/env python3
"""orchestrator/v1 · delivery_watch.py —— 投递失败兜底告警旁路（DS-DEV-336）

**只读 `state/wakeup.jsonl`**，判定「同一 `(task_id, stage, role)` 连续 N 轮无
`delivered`」→ 复用既有告警通道 `orchestrator.alarm()` 写 `state/alarm.jsonl`。
既有 `~/.orca/wb-sign-notify/alarm_notify.py`（每 5 分钟 cron）会把 alarm.jsonl 新增
条目推给 PM 会话——**本模块不外发、不新造通道、不改投递主路径**，纯旁路。

## 为什么是「连续 N 轮无 delivered」而不是错误率窗口 / 退避耗尽（05 §九）

- 业界同型口径：Kubernetes 探针 `failureThreshold`「fails N times **in a row**」
  **默认即 3**（`successThreshold` 默认 1，恢复即清）——与本场景同构：低频、
  单次、串行重试的投递，关心的是「这条单子连续没送出去」，不是流量比例。
  错误率窗口（SRE burn-rate 一族）面向高 QPS 请求流，这里每 5 分钟才 1 个样本，
  窗口无统计意义。
- 退避耗尽（backoff exhausted）在本项目**不是失败信号**：`wakeup.py` 的
  `skipped/backoff` 只在**上一轮已 delivered** 时产生，属正常限速。实测
  `state/wakeup.jsonl` 91 条里 68 条（74.7%）是 `skipped/backoff`——若把它计入
  「无 delivered」，几乎每张在办单都会在 15 分钟内误报。
- 本仓既有幂等惯例：`wakeup.escalate()` 靠 `_already_escalated()` 扫历史日志实现
  「同单同阶段同原因只报一次」；`alarm_notify.py` v2 的注释记录了「按
  (task, 首因) 内容去重」的轰炸教训。本模块沿用同一手法（扫 alarm.jsonl 去重），
  **不新增状态文件**。

## 判定口径（可复核）

计数事件（视为「一轮没送出去」）：
  - `event=failed`（链全失败 / 适配器异常）
  - `event=skipped` 且 `reason ∈ {no_adapter, no_role}`（**送不出去**：无可用适配器 / 角色解析失败）
中性事件（既不计数也不清零，直接忽略）：
  - `skipped/backoff`（正常限速）、`skipped/drift`（漂移走人工裁决，非投递失败）、
    `skipped/not_push_type`（该阶段本就无需投递）、`skipped/dry_run`（演练）、`escalated`
清零事件：`event=delivered`

连续计数 ≥ N（默认 3）→ 触发；**同一 stall 片段只告警一次**（片段以该轮首条计数
事件的 `at` 为身份）；出现 `delivered` 后片段结束，之后的新片段可再次告警。

用法：
    python3 delivery_watch.py                # 扫一轮，按需告警（rc=0 无新告警 / rc=10 有新告警）
    python3 delivery_watch.py --n 3 --dry-run  # 只报告不落盘
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import safeio  # noqa: E402

WAKE_LOG = "state/wakeup.jsonl"
ALARM_LOG = "state/alarm.jsonl"

# 默认阈值：连续 3 轮无 delivered（cron 每 5 分钟 → 约 15 分钟）
DEFAULT_N = 3
# 陈旧护栏：片段最后一条计数事件超过该时长视为已不在活跃投递（防历史尾巴误报）
DEFAULT_MAX_AGE_SEC = 6 * 3600

FAILURE_EVENTS: frozenset[str] = frozenset({"failed"})
FAILURE_SKIP_REASONS: frozenset[str] = frozenset({"no_adapter", "no_role"})
NEUTRAL_SKIP_REASONS: frozenset[str] = frozenset(
    {"backoff", "drift", "not_push_type", "dry_run", "corrupt_hold", "parse_error"})

ALARM_TAG = "delivery_stalled"


def _v1_root() -> Path:
    return Path(getattr(safeio, "V1_ROOT", Path(__file__).resolve().parent))


def read_jsonl(rel: str) -> list[dict]:
    """只读载入（缺文件/坏行不抛，坏行跳过——与 wakeup._read_jsonl 同语义）。"""
    p = _v1_root() / rel
    if not p.is_file():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def parse_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def classify(row: dict) -> str:
    """→ 'reset'（delivered） / 'fail'（计入连续失败） / 'ignore'（中性）。"""
    if row.get("event") == "delivered":
        return "reset"
    if row.get("event") in FAILURE_EVENTS:
        return "fail"
    if row.get("event") == "skipped" and row.get("reason") in FAILURE_SKIP_REASONS:
        return "fail"
    return "ignore"


def group_events(rows: list[dict]) -> dict[tuple, list[dict]]:
    """按 (task_id, stage, role) 分组，并按时间戳稳定排序（同戳保持原序）。"""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        tid = r.get("task_id")
        if not tid:
            continue
        key = (tid, r.get("stage"), r.get("role"))
        groups.setdefault(key, []).append(r)
    for key in groups:
        groups[key] = sorted(groups[key],
                             key=lambda e: parse_at(e.get("at")) or datetime.min.replace(tzinfo=timezone.utc))
    return groups


def streak(events: list[dict]) -> list[dict]:
    """返回「最后一条 delivered 之后」的连续计数事件尾部片段。"""
    tail: list[dict] = []
    for e in reversed(events):
        kind = classify(e)
        if kind == "reset":
            break
        if kind == "fail":
            tail.append(e)
        # ignore → 跳过，继续向前看（不打断片段）
    tail.reverse()
    return tail


def episode_id(task_id: str, stage, role, run: list[dict]) -> str:
    return f"{task_id}|{stage}|{role}|{run[0].get('at')}"


def already_alerted(alarm_rows: list[dict], ep: str) -> bool:
    for a in alarm_rows:
        for reason in a.get("reasons") or []:
            if isinstance(reason, str) and reason.endswith(f"episode={ep}"):
                return True
    return False


def _attempt_error_digest(run: list[dict]) -> str:
    """从失败事件里摘一句错误摘要（取最后一条 failed 的 detail/attempts）。"""
    for e in reversed(run):
        if e.get("event") != "failed":
            continue
        det = (e.get("detail") or "").strip()
        if det:
            return det[:160]
        atts = e.get("attempts") or []
        if atts:
            last = atts[-1] if isinstance(atts[-1], dict) else {}
            bits = f"{last.get('channel', '?')}: {str(last.get('detail', ''))[:100]}"
            return bits.strip()
        return f"reason={e.get('reason', '?')}"
    for e in reversed(run):
        if e.get("reason"):
            return f"reason={e['reason']}"
    return "无错误摘要"


def _compact(at: str | None) -> str:
    """`2026-12-16T00:05:00Z` → `20261216T000500Z`（供首因内嵌，抗 alarm_notify 前 80 字截断）。"""
    return (at or "?").replace("-", "").replace(":", "")


def build_reasons(task_id: str, stage, role, run: list[dict], n: int, ep: str) -> list[str]:
    """告警正文五要素：单号 / 角色 / 轮数 / 错误摘要 / 建议动作。

    首因两条硬约束（都来自既有通道 `alarm_notify.py` 的真实行为，非拍脑袋）：
    1) 必须含 `@`，使其 `kind = first.split("@")[0]` = `delivery_stalled`，
       不落入 `ROUTINE_KINDS=("await_sign","await_done")` 而被静默跳过；
    2) 必须**内嵌片段身份（首轮时间戳）且放在前 80 字内**——该通道按
       `(task, 首因前 80 字)` 内容去重且**永不过期**，若首因不含片段身份，
       同一单「恢复后再劣化」的第二次事故会被当成重复而吞掉；
       反之同一片段只写一次（本模块 scan 已保证），所以首因稳定不会造成轰炸。
    """
    first = run[0].get("at")
    last = run[-1].get("at")
    # 首因只放「越线阈值」与片段身份，不放实测轮数——实测轮数随扫描时点变化，
    # 一旦去重失效就会生成新的内容键造成重复轰炸；把它放正文第 2 条。
    head = (f"{ALARM_TAG}@{task_id}:片段{_compact(first)}"
            f" role={role} stage={stage} 连续无delivered≥{n}轮")
    return [
        head,
        f"轮数：实测连续 {len(run)} 轮（{first} → {last}，阈值 N={n}）",
        f"错误摘要：{_attempt_error_digest(run)}",
        "建议动作：查该角色会话是否存活（session/resume 是否 sessionNotFound）"
        "→ 必要时人工 start_now 激活 / 换通道 / 删除坏 hold 卡",
        f"episode={ep}",
    ]


def scan(rows: list[dict], *, n: int = DEFAULT_N, now: datetime | None = None,
         max_age_sec: int = DEFAULT_MAX_AGE_SEC,
         alarm_rows: list[dict] | None = None) -> list[dict]:
    """纯函数：给出应告警的片段（不含写副作用）。"""
    now = now or datetime.now(timezone.utc)
    alarm_rows = read_jsonl(ALARM_LOG) if alarm_rows is None else alarm_rows
    out = []
    for (task_id, stage, role), events in sorted(group_events(rows).items(),
                                                 key=lambda kv: str(kv[0])):
        run = streak(events)
        if len(run) < n:
            continue
        last_at = parse_at(run[-1].get("at"))
        if last_at and max_age_sec and (now - last_at).total_seconds() > max_age_sec:
            continue
        ep = episode_id(task_id, stage, role, run)
        if already_alerted(alarm_rows, ep):
            continue
        out.append({"task_id": task_id, "stage": stage, "role": role,
                    "count": len(run), "episode": ep,
                    "reasons": build_reasons(task_id, stage, role, run, n, ep)})
    return out


def emit(alerts: list[dict], *, alarm_fn=None) -> int:
    """经既有 alarm() 落 alarm.jsonl。返回实际写入条数。"""
    if alarm_fn is None:
        import orchestrator
        alarm_fn = orchestrator.alarm
    for a in alerts:
        alarm_fn(a["task_id"], a["reasons"])
    return len(alerts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="delivery_watch.py",
                                 description="投递失败兜底告警旁路（DS-DEV-336）")
    ap.add_argument("--n", type=int, default=DEFAULT_N, help="连续无 delivered 阈值（默认 3）")
    ap.add_argument("--max-age", type=int, default=DEFAULT_MAX_AGE_SEC,
                    help="片段最后事件最大可容忍年龄（秒），0=不限制")
    ap.add_argument("--dry-run", action="store_true", help="只报告不落 alarm.jsonl")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    args = ap.parse_args(argv)

    rows = read_jsonl(WAKE_LOG)
    alerts = scan(rows, n=args.n, max_age_sec=args.max_age)
    if args.dry_run:
        written = 0
    else:
        written = emit(alerts)
    if args.json:
        print(json.dumps({"events": len(rows), "threshold": args.n,
                          "alerts": alerts, "written": written}, ensure_ascii=False, indent=2))
    else:
        print(f"wakeup.jsonl {len(rows)} 条｜阈值 N={args.n}｜命中 {len(alerts)} 张"
              f"{'（dry-run 未落盘）' if args.dry_run else ''}")
        for a in alerts:
            print(f"  ⚠️ {a['task_id']} role={a['role']} stage={a['stage']} 连续 {a['count']} 轮")
            for r in a["reasons"]:
                print(f"     - {r}")
    return 10 if (written and not args.dry_run) else 0


if __name__ == "__main__":
    raise SystemExit(main())
