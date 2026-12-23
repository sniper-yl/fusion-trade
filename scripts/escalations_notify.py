#!/usr/bin/env python3
"""D6（C-7）· escalations 外发消费者（只读 escalations，幂等转写 alarm）

**为什么新增独立脚本而不是改 alarm_notify.py**：`alarm_notify.py` 不在本仓
（`~/.orca/wb-sign-notify/alarm_notify.py`，外部 cron 每 5 分钟读
`orchestrator/v1/state/alarm.jsonl`）。改仓外文件不可版本化、不可复核，故按派单
D6 的「二选一」选**独立只读消费者**：把 `state/escalations.jsonl` 里 `level∈{L3,L4}`
且未发过的行转写成 `state/alarm.jsonl` 一条，让既有外发通道自然带上分级告警。

**纪律**：
  - 对 `escalations.jsonl` **只读**（不追加、不改写、不删除）；
  - 幂等：按 `nonce` 去重，已发记 `state/escalations_seen.json`；同时从
    `alarm.jsonl` 的 `escalation_nonce` 字段自愈（seen 文件丢失也不重发）；
  - 只追加 `alarm.jsonl` / `escalations_seen.json`，不碰流转区、不碰 tasks/。

用法：
    python3 scripts/escalations_notify.py [--v1-root DIR] [--dry-run]
退出码：0 正常（含 0 条新发）；2 参数/IO 错误。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
V1 = REPO / "orchestrator" / "v1"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    try:
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    rows.append(rec)
    except FileNotFoundError:
        return []
    return rows


def load_seen(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def save_seen(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    os.replace(tmp, path)


def nonce_of(rec: dict) -> str:
    n = str(rec.get("nonce") or "").strip()
    if n:
        return n
    # 无 nonce 的历史行：用稳定字段摘要做幂等键（同一行重跑仍去重）
    raw = "|".join(str(rec.get(k, "")) for k in ("at", "task_id", "stage", "kind",
                                                 "level", "detail"))
    return "sha1:" + hashlib.sha1(raw.encode("utf-8")).hexdigest()


def alarm_payload(rec: dict, nonce: str) -> dict:
    level = str(rec.get("level") or "").upper()
    task_id = str(rec.get("task_id") or rec.get("task") or "")
    stage = str(rec.get("stage") or "")
    kind = str(rec.get("kind") or "")
    detail = str(rec.get("detail") or "")
    reasons = [f"{level} {kind}: {detail}（task={task_id} stage={stage}）".strip()]
    return {
        "at": now_iso(),
        "task": task_id,
        "reasons": reasons,
        "level": level,
        "kind": kind,
        "source": "escalations",
        "escalation_nonce": nonce,
        "escalation_at": rec.get("at"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="escalations L3/L4 → alarm.jsonl（幂等）")
    ap.add_argument("--v1-root", default=str(V1), help="v1 根目录（默认 orchestrator/v1）")
    ap.add_argument("--dry-run", action="store_true", help="只打印将发的行，不写盘")
    a = ap.parse_args(argv)

    v1 = Path(a.v1_root)
    esc_path = v1 / "state" / "escalations.jsonl"
    alarm_path = v1 / "state" / "alarm.jsonl"
    seen_path = v1 / "state" / "escalations_seen.json"

    if not v1.is_dir():
        print(f"❌ v1 根目录不存在：{v1}", file=sys.stderr)
        return 2

    # 自愈：seen 文件可能缺失，从 alarm.jsonl 已发的 escalation_nonce 补回
    seen = load_seen(seen_path)
    for rec in read_jsonl(alarm_path):
        n = str(rec.get("escalation_nonce") or "").strip()
        if n:
            seen.setdefault(n, {"at": rec.get("at"), "task": rec.get("task"),
                                "recovered": True})

    rows = read_jsonl(esc_path)
    new_rows: list[tuple[str, dict]] = []
    for rec in rows:
        level = str(rec.get("level") or "").upper()
        if level not in ("L3", "L4"):
            continue
        nonce = nonce_of(rec)
        if nonce in seen:
            continue
        seen[nonce] = {"at": rec.get("at"), "task": rec.get("task_id") or rec.get("task"),
                       "level": level, "sent_at": now_iso()}
        new_rows.append((nonce, alarm_payload(rec, nonce)))

    if not a.dry_run:
        if new_rows:
            alarm_path.parent.mkdir(parents=True, exist_ok=True)
            with alarm_path.open("a", encoding="utf-8") as fh:
                for _, payload in new_rows:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
        save_seen(seen_path, seen)

    for nonce, payload in new_rows:
        print(f"➡️  {payload['level']} {payload['task']} nonce={nonce} → alarm.jsonl")
    print(f"escalations 扫描 {len(rows)} 行；新发 {len(new_rows)} 条"
          f"（{'dry-run，未写盘' if a.dry_run else '已写盘'}）")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"❌ escalations_notify 失败：{exc}", file=sys.stderr)
        raise SystemExit(2)