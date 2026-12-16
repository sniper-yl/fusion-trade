#!/usr/bin/env python3
"""orchestrator/v1 · supervise.py —— escalations 只读消费（DS-DEV-337 T5 / 设计 §4.6 G4）

把「无人消费的升级记录」变成监督者可读的汇总：读 `state/escalations.jsonl`
（含 `escalated` 与 `cleared_on_progress`），按 `digest_sec`（缺省 10800=3h）
折叠同 episode 重复升级，输出 open / cleared / by_reason 与 `esc=N` 一行摘要，
供 board、digest 与告警脚本复用。**只读权威 jsonl，不写权威三件、不改 escalations。**

用法（在 orchestrator/v1/ 下）：
  python3 supervise.py --json
  python3 supervise.py --digest --digest-sec 10800
  python3 supervise.py --esc-only          # 仅打印 esc=N，供 cron/board 拼接

退出码：0=有 open；0=无 open（digest 场景常为 0）；2=状态文件不可读。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

ESC_REL = "state/escalations.jsonl"
WAKE_REL = "state/wakeup.jsonl"
ALARM_REL = "state/alarm.jsonl"


def _v1_root() -> Path:
    return BASE


def parse_at(raw) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        if raw.endswith("Z"):
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def read_jsonl(rel: str) -> list[dict]:
    p = _v1_root() / rel
    out: list[dict] = []
    if not p.is_file():
        return out
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def episode_key(rec: dict) -> str:
    tid = str(rec.get("task_id") or "?")
    stage = str(rec.get("stage") or "?")
    ep = str(rec.get("episode") or "").strip()
    if ep:
        return ep
    role = rec.get("role")
    return f"{tid}|{stage}" if not role else f"{tid}|{stage}|{role}"


def digest(rows: list[dict], *, digest_sec: float = 10800.0,
           now: datetime | None = None) -> dict:
    """折叠 escalations → open episodes + cleared + 计数。

    规则：
      · 同 episode 多条 escalated：保留最后一条为主记录，`repeats` 计数；
      · 若同 episode 存在 `cleared_on_progress` 且时间 ≥ 最后 escalated → 归入 cleared；
      · `digest_sec` 内重复升级只报一次（repeats>1 时标 collapsed）；
      · `esc=N` = open episode 数（与 board 旧口径「条数」不同，此处按 episode 去重）。
    """
    now = now or datetime.now(timezone.utc)
    win = timedelta(seconds=max(0.0, float(digest_sec)))
    eps: "OrderedDict[str, dict]" = OrderedDict()
    cleared: dict[str, dict] = {}
    for r in rows:
        ev = str(r.get("event") or r.get("type") or "").lower()
        if not ev and r.get("task_id") and r.get("reason") and (
                "wakes" in r or r.get("stage")):
            ev = "escalated"  # 旧 escalations.jsonl 无 event 字段兼容
        ep = episode_key(r)
        if ev in ("cleared_on_progress", "resolved"):
            prev = cleared.get(ep)
            if prev is None or str(r.get("at") or "") >= str(prev.get("at") or ""):
                cleared[ep] = r
            continue
        if ev != "escalated":
            continue
        item = eps.get(ep) or {
            "episode": ep,
            "task_id": r.get("task_id"),
            "stage": r.get("stage"),
            "role": r.get("role"),
            "reason": r.get("reason"),
            "first_at": r.get("at"),
            "last_at": r.get("at"),
            "repeats": 0,
            "collapsed": False,
            "wakes": r.get("wakes"),
            "detail": r.get("detail"),
        }
        if r.get("at"):
            if not item.get("first_at") or str(r["at"]) < str(item["first_at"]):
                item["first_at"] = r["at"]
            if not item.get("last_at") or str(r["at"]) >= str(item["last_at"]):
                item["last_at"] = r["at"]
                # 以最后一条的 reason/detail 为准（阶段内可能先 max_wakes 后 needs_attention）
                item["reason"] = r.get("reason") or item.get("reason")
                item["wakes"] = r.get("wakes", item.get("wakes"))
                item["detail"] = r.get("detail", item.get("detail"))
        item["repeats"] += 1
        eps[ep] = item

    open_eps: list[dict] = []
    cleared_eps: list[dict] = []
    for ep, item in eps.items():
        cl = cleared.get(ep)
        la = parse_at(item.get("last_at"))
        ca = parse_at(cl.get("at")) if cl else None
        if ca and la and ca >= la:
            m = dict(item)
            m["cleared_at"] = cl.get("at")
            m["cleared_reason"] = cl.get("reason")
            cleared_eps.append(m)
            continue
        m = dict(item)
        la2 = parse_at(item.get("last_at"))
        m["collapsed"] = bool(item.get("repeats", 0) > 1 and la2
                              and (now - la2) < win)
        open_eps.append(m)

    by_reason: dict[str, int] = {}
    for m in open_eps:
        key = str(m.get("reason") or "unknown")
        by_reason[key] = by_reason.get(key, 0) + 1

    return {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "digest_sec": digest_sec,
        "esc": len(open_eps),
        "open": open_eps,
        "cleared": cleared_eps,
        "by_reason": by_reason,
        "total_escalated": sum(int(i.get("repeats") or 1) for i in eps.values()),
        "source": ESC_REL,
    }


def alarm_pending(rows: list[dict] | None = None) -> int:
    """近批 alarm 条数（只读，供 digest 脚注；无则 0）。"""
    rows = rows if rows is not None else read_jsonl(ALARM_REL)
    return len([r for r in rows if isinstance(r, dict) and r.get("reasons")])


def format_text(rep: dict) -> str:
    lines = [
        f"== escalation digest · esc={rep['esc']} "
        f"cleared={len(rep.get('cleared') or [])} "
        f"by_reason={rep.get('by_reason') or {}}",
        f"  generated={rep.get('generated_at')} digest_sec={rep.get('digest_sec')}",
    ]
    if not rep.get("open"):
        lines.append("  （无未解除升级 episode）")
    for m in rep.get("open") or []:
        coll = " collapsed" if m.get("collapsed") else ""
        lines.append(
            f"  - {m.get('task_id')} [{m.get('stage')}/{m.get('role')}] "
            f"{m.get('reason')} wakes={m.get('wakes')} "
            f"first={m.get('first_at')} last={m.get('last_at')} "
            f"n={m.get('repeats')}{coll}")
    for m in (rep.get("cleared") or [])[:5]:
        lines.append(
            f"  ✓ cleared {m.get('task_id')} [{m.get('stage')}] "
            f"{m.get('reason')} at={m.get('cleared_at')} by={m.get('cleared_reason')}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="escalations 只读消费（T5）")
    ap.add_argument("--json", action="store_true", help="机器可读 JSON 汇总")
    ap.add_argument("--esc-only", action="store_true", help="只打印 esc=N")
    ap.add_argument("--digest", action="store_true", help="可读文本 digest（默认）")
    ap.add_argument("--digest-sec", type=float, default=10800.0,
                    help="同 episode 折叠窗口秒（缺省 3h）")
    ap.add_argument("--now", default=None, help="注入时钟 ISO8601（测试）")
    ap.add_argument("--path", default=ESC_REL, help="escalations 相对/绝对路径")
    a = ap.parse_args(argv)
    now = None
    if a.now:
        now = parse_at(a.now)
        if now is None:
            print(f"⛔ --now 非法：{a.now}", file=sys.stderr)
            return 2
    p = Path(a.path)
    if not p.is_absolute():
        p = _v1_root() / a.path
    if not p.is_file():
        # 无文件 → 空汇总（首次部署合法）
        rows = []
    else:
        rows = read_jsonl(str(p.relative_to(_v1_root())) if p.is_relative_to(_v1_root())
                          else str(p))
        # read_jsonl 期望相对；绝对路径再读一次
        if not rows and p.is_file():
            try:
                rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()
                        if l.strip()]
            except (OSError, ValueError):
                rows = []
    rep = digest(rows, digest_sec=a.digest_sec, now=now)
    if a.esc_only:
        print(f"esc={rep['esc']}")
        return 0
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    print(format_text(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
