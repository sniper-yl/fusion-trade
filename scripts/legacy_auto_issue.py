#!/usr/bin/env python3
"""遗留单自动建单（DS-DEV-746）。

扫描遗留登记 `*.md`（七要素：遗留单号 / 来源单 / 遗留项 / 验收命令 /
关闭条件 / 期限 / 承接角色），字段齐全且未建过票的登记自动在待办盘
`inbox/` 生成恰好 1 张可执行票；缺字段或验收命令为空时不建票并落报警。

机制入口：`scripts/legacy_auto_issue.py --once`（派单 §三 接口契约）。

用法：
    .venv/bin/python scripts/legacy_auto_issue.py --once \
        [--legacy-dir PATH] [--queue-root PATH] [--alerts-file PATH]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from queue_ticket import (  # noqa: E402
    Queue,
    atomic_create_ticket,
    make_ticket_fm,
    now_iso,
)

REQUIRED_FIELDS = ("遗留单号", "来源单", "遗留项", "验收命令", "关闭条件", "期限", "承接角色")

ROLE_MAP = {
    "开发": "dev", "dev": "dev",
    "测试质量": "qa", "测试": "qa", "qa": "qa",
    "数据工程": "de", "数据": "de", "de": "de",
    "架构": "ar", "ar": "ar",
}

FIELD_RE = re.compile(r"^\s*[-*]\s*([^：:]{1,20}?)\s*[:：]\s*(.*)$")


def parse_legacy(path: Path) -> tuple[dict[str, str], list[str]]:
    """解析单个遗留登记，返回 (字段 dict, 行级告警)。

    只认 `- 字段：值` 行（半角/全角冒号均可）；重复字段取首次出现。
    """
    fields: dict[str, str] = {}
    warnings: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {}, [f"读取失败：{exc}"]
    for raw in text.splitlines():
        m = FIELD_RE.match(raw)
        if not m:
            continue
        key, value = m.group(1).strip(), m.group(2).strip()
        if key in REQUIRED_FIELDS and key not in fields:
            fields[key] = value
    return fields, warnings


def first_title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def legacy_issued(q: Queue, legacy_id: str) -> dict | None:
    p = q.root / "_state" / "legacy_issued.jsonl"
    if not p.exists():
        return None
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("legacy_id") == legacy_id:
            return rec
    return None


def append_jsonl(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


DUE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _valid_due(value: str) -> bool:
    if not DUE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def issue_one(q: Queue, legacy_path: Path, fields: dict[str, str],
              alerts_file: Path) -> tuple[str, str]:
    """返回 (状态, 说明)；状态 ∈ ISSUED / SKIP_DUPLICATE / ALERT。"""
    legacy_id = fields.get("遗留单号", "").strip()

    # 必填字段齐全 + 验收命令非空
    missing = [f for f in REQUIRED_FIELDS if not fields.get(f, "").strip()]
    due_raw = fields.get("期限", "").strip()
    if due_raw and not _valid_due(due_raw):
        missing.append("期限")
    if missing:
        label = legacy_id or legacy_path.name
        print(f"ALERT {legacy_path.name}: missing={','.join(missing)}")
        append_jsonl(alerts_file, {
            "at": now_iso(),
            "file": str(legacy_path),
            "legacy_id": label,
            "missing": missing,
        })
        return "ALERT", ",".join(missing)

    title = first_title(legacy_path.read_text(encoding="utf-8"))
    if legacy_id not in title or "遗留" not in title:
        print(f"ALERT {legacy_path.name}: missing=title_mismatch")
        append_jsonl(alerts_file, {
            "at": now_iso(),
            "file": str(legacy_path),
            "legacy_id": legacy_id,
            "missing": ["title_mismatch"],
        })
        return "ALERT", "title_mismatch"

    role = ROLE_MAP.get(fields["承接角色"].strip().lower(),
                        ROLE_MAP.get(fields["承接角色"].strip()))
    if role is None:
        print(f"ALERT {legacy_path.name}: missing=invalid_role")
        append_jsonl(alerts_file, {
            "at": now_iso(),
            "file": str(legacy_path),
            "legacy_id": legacy_id,
            "missing": ["invalid_role"],
        })
        return "ALERT", "invalid_role"

    # 幂等：台账命中或票已存在 → 不重复建票、不覆盖
    rec = legacy_issued(q, legacy_id)
    if rec is not None:
        print(f"SKIP_DUPLICATE {legacy_id}")
        return "SKIP_DUPLICATE", str(rec.get("ticket"))

    ticket = q.inbox / f"{legacy_id}.1.md"
    if ticket.exists():
        print(f"SKIP_DUPLICATE {legacy_id}")
        return "SKIP_DUPLICATE", str(ticket)

    try:
        pointer = str(legacy_path.resolve())
    except OSError:
        pointer = str(legacy_path)
    fm = make_ticket_fm(legacy_id, role, "check", "P1", 1, pointer,
                        by="legacy_auto_issue")
    body_lines = [
        f"# 待办：{legacy_id}（遗留 · {fields['承接角色'].strip()}）",
        "",
        f"> 遗留单号：{legacy_id}",
        f"> 来源单：{fields['来源单'].strip()}",
        f"> 遗留项：{fields['遗留项'].strip()}",
        f"> 验收命令：`{fields['验收命令'].strip()}`",
        f"> 关闭条件：{fields['关闭条件'].strip()}",
        f"> 期限：{fields['期限'].strip()}",
        f"> 承接角色：{fields['承接角色'].strip()}",
        "",
    ]
    if not atomic_create_ticket(ticket, fm, "\n".join(body_lines)):
        print(f"SKIP_DUPLICATE {legacy_id}")
        return "SKIP_DUPLICATE", str(ticket)

    append_jsonl(q.root / "_state" / "legacy_issued.jsonl", {
        "legacy_id": legacy_id,
        "ticket": str(ticket.relative_to(q.root)),
        "at": now_iso(),
    })
    print(f"ISSUED {legacy_id} -> {ticket}")
    return "ISSUED", str(ticket)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="遗留单登记 → 待办盘自动建单（单次扫描）")
    ap.add_argument("--once", action="store_true", required=True,
                    help="单次扫描后退出（必选）")
    ap.add_argument("--legacy-dir", default="orchestrator/v1/state/legacy")
    ap.add_argument("--queue-root", default="虚拟团队/流转/_queue")
    ap.add_argument("--alerts-file",
                    default="orchestrator/v1/state/legacy_alerts.jsonl")
    args = ap.parse_args(argv)

    legacy_dir = Path(args.legacy_dir)
    if not legacy_dir.is_dir():
        print(f"[legacy_auto_issue] 失败：遗留登记目录不存在：{legacy_dir}",
              file=sys.stderr)
        return 2

    q = Queue(Path(args.queue_root))
    alerts_file = Path(args.alerts_file)

    files = sorted(p for p in legacy_dir.glob("*.md") if p.is_file())
    scanned = issued = skipped = alerts = 0
    for path in files:
        scanned += 1
        try:
            fields, _warnings = parse_legacy(path)
            state, _detail = issue_one(q, path, fields, alerts_file)
        except Exception as exc:  # 单文件异常不阻断其余文件
            print(f"ALERT {path.name}: missing=parse_error({exc})")
            try:
                append_jsonl(alerts_file, {
                    "at": now_iso(),
                    "file": str(path),
                    "missing": ["parse_error"],
                    "error": str(exc),
                })
            except OSError:
                pass
            state = "ALERT"
        if state == "ISSUED":
            issued += 1
        elif state == "SKIP_DUPLICATE":
            skipped += 1
        else:
            alerts += 1

    print(f"SUMMARY scanned={scanned} issued={issued} skipped={skipped} alerts={alerts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
