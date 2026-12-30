#!/usr/bin/env python3
"""scripts/token_usage_report.py —— oneshot usage 采集与降幅门（DS-DEV-734）

默认：扫 `orchestrator/v1/state/oneshot/*.log`，输出 单/角色/阶段 input/output/total/request 表。
  --ticket <tid>             过滤单号
  --extract <log> --out <j>  从单个 log 提取 usage 写 JSON（供 --compare 用）
  --compare <b.json> <a.json> --gate 0.30   降幅门：1 - after/before >= gate → rc=0

缺 usage 必须报「无 usage 记录」而非 0（R4）；不同角色/阶段混算必须报错、不得给出降幅数（R4）。
判据唯一源：`虚拟团队/流转/派单-DS-DEV-734-token降本上下文瘦身机制与试点-开发.md` §三 C3 / R4。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ONESHOT = REPO / "orchestrator" / "v1" / "state" / "oneshot"

# 文件名：<TICKET>__<stage>.log
LOG_RE = re.compile(r"^(?P<ticket>[A-Za-z0-9\-]+)__(?P<stage>.+)\.log$")
# usage JSON 对象：定位 "usage": { 后做平衡括号提取
USAGE_KEY = '"usage"'
# 角色推断：ticket 第二段
ROLE_MAP = {
    "QA": "测试质量",
    "DEV": "开发",
    "AR": "架构",
    "DE": "数据工程",
    "PM": "PM",
}


def infer_role(ticket: str) -> str:
    parts = ticket.split("-")
    if len(parts) >= 2:
        return ROLE_MAP.get(parts[1].upper(), parts[1].lower())
    return "未知"


def extract_usage(text: str) -> dict | None:
    """从 log 文本提取 usage JSON 对象；无则返回 None。"""
    idx = text.find(USAGE_KEY)
    if idx < 0:
        return None
    brace = text.find("{", idx)
    if brace < 0:
        return None
    depth = 0
    for j in range(brace, len(text)):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                raw = text[brace:j + 1]
                try:
                    return json.loads(raw)
                except json.JSONDecodeError:
                    return None
    return None


def parse_log(path: Path) -> dict | None:
    """解析单个 log，返回 {ticket, role, stage, usage}；无 usage 返回 None。"""
    m = LOG_RE.match(path.name)
    if not m:
        return None
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    usage = extract_usage(text)
    if usage is None:
        return None
    ticket = m.group("ticket")
    return {
        "ticket": ticket,
        "role": infer_role(ticket),
        "stage": m.group("stage"),
        "usage": usage,
    }


def scan(oneshot_dir: Path, ticket_filter: str | None) -> list[dict]:
    rows: list[dict] = []
    for log in sorted(oneshot_dir.glob("*.log")):
        rec = parse_log(log)
        if rec is None:
            continue
        if ticket_filter and rec["ticket"] != ticket_filter:
            continue
        rows.append(rec)
    return rows


def report(rows: list[dict]) -> int:
    if not rows:
        print("[token_usage] 无 usage 记录")
        return 1
    header = f"{'单号':<16}{'角色':<10}{'阶段':<18}{'input':>12}{'output':>10}{'total':>12}{'req':>6}"
    print(header)
    print("-" * len(header))
    for r in rows:
        u = r["usage"]
        print(
            f"{r['ticket']:<16}{r['role']:<10}{r['stage']:<18}"
            f"{u.get('inputTokens', 0):>12}{u.get('outputTokens', 0):>10}"
            f"{u.get('totalTokens', 0):>12}{u.get('modelRequestCount', 0):>6}"
        )
    return 0


def extract(log: Path, out: Path) -> int:
    rec = parse_log(log)
    if rec is None:
        print(f"[token_usage] 无 usage 记录：{log}")
        return 1
    out.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[token_usage] 已提取 {rec['ticket']} {rec['stage']} → {out}")
    return 0


def compare(before_path: Path, after_path: Path, gate: float) -> int:
    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = json.loads(after_path.read_text(encoding="utf-8"))

    # R4：混算拦截——同单 + 同角色 + 同阶段
    if before.get("ticket") != after.get("ticket"):
        print(f"[token_usage] FAIL 混算：单号不同（{before.get('ticket')} vs {after.get('ticket')}）")
        return 2
    if before.get("role") != after.get("role"):
        print(f"[token_usage] FAIL 混算：角色不同（{before.get('role')} vs {after.get('role')}）")
        return 2
    if before.get("stage") != after.get("stage"):
        print(f"[token_usage] FAIL 混算：阶段不同（{before.get('stage')} vs {after.get('stage')}）")
        return 2

    bu = before.get("usage")
    au = after.get("usage")
    if not bu or not au:
        print("[token_usage] FAIL 无 usage 记录（缺失不得按 0 参与计算）")
        return 2
    b_in = bu.get("inputTokens")
    a_in = au.get("inputTokens")
    if b_in is None or a_in is None:
        print("[token_usage] FAIL 无 usage 记录（inputTokens 缺失，不得按 0 参与计算）")
        return 2
    if b_in <= 0:
        print(f"[token_usage] FAIL 改前 inputTokens={b_in} 非法（须 >0）")
        return 2

    reduction = 1 - a_in / b_in
    ok = reduction >= gate
    mark = "PASS" if ok else "FAIL"
    print(
        f"[token_usage] {mark} 降幅 {reduction:.4f}（1 - {a_in}/{b_in}）"
        f" >= gate {gate}"
    )
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="oneshot usage 采集与降幅门")
    ap.add_argument("--oneshot-dir", default=str(ONESHOT), help="oneshot 日志目录")
    ap.add_argument("--ticket", help="过滤单号")
    ap.add_argument("--extract", help="从单个 log 提取 usage")
    ap.add_argument("--out", help="--extract 输出 JSON 路径")
    ap.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"), help="改前/改后 JSON")
    ap.add_argument("--gate", type=float, default=0.30, help="降幅门（默认 0.30）")
    args = ap.parse_args(argv)

    if args.compare:
        if args.gate is None:
            ap.error("--compare 须配合 --gate")
        return compare(Path(args.compare[0]), Path(args.compare[1]), args.gate)
    if args.extract:
        if not args.out:
            ap.error("--extract 须配合 --out")
        return extract(Path(args.extract), Path(args.out))

    rows = scan(Path(args.oneshot_dir), args.ticket)
    return report(rows)


if __name__ == "__main__":
    sys.exit(main())
