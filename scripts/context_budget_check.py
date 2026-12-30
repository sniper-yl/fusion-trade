#!/usr/bin/env python3
"""scripts/context_budget_check.py —— model_tier 校验 + 启动词行数/字节 + 瘦身比例 + 指纹核（DS-DEV-734）

模式（可组合，互斥项见下）：
  --dispatch <派单件>          校 `model_tier` 取值 ∈ {cheap,standard,strong} 且含「执行所需上下文」节
  --lines                      列出 7 份 `虚拟团队/agents/*.md` 行数/字节
  --ratio <r> --baseline <B>   判 `虚拟团队/agents/tester.md` 字节 ≤ baseline*ratio
  --fingerprint-tid <tid>      指纹核：调用 `scripts/fingerprint_check.py verify-dispatch`（不复制算法）

退出码：0=通过 / 1=有缺项 / 2=用法或输入错误。
判据唯一源：`虚拟团队/流转/派单-DS-DEV-734-token降本上下文瘦身机制与试点-开发.md` §三 C2 / C5。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
AGENTS = REPO / "虚拟团队" / "agents"
TESTER = AGENTS / "tester.md"
FINGERPRINT = REPO / "scripts" / "fingerprint_check.py"

MODEL_TIERS = {"cheap", "standard", "strong"}
TIER_RE = re.compile(r"model_tier\**\s*[：:]\s*`?([A-Za-z0-9_\-]+)`?")
CONTEXT_SECTION_RE = re.compile(r"执行所需上下文")


def check_dispatch(path: Path) -> int:
    """校 model_tier 取值与「执行所需上下文」节存在。"""
    if not path.is_file():
        print(f"[context_budget] FAIL 派单件不存在：{path}")
        return 2
    text = path.read_text(encoding="utf-8", errors="surrogateescape")

    m = TIER_RE.search(text)
    if not m:
        print("[context_budget] FAIL 缺 `model_tier` 字段")
        return 1
    tier = m.group(1).strip().lower()
    if tier not in MODEL_TIERS:
        print(f"[context_budget] FAIL model_tier={tier} 不在 {{cheap,standard,strong}}")
        return 1
    print(f"[context_budget] PASS model_tier={tier}")

    if not CONTEXT_SECTION_RE.search(text):
        print("[context_budget] FAIL 缺「执行所需上下文」节")
        return 1
    print("[context_budget] PASS 含「执行所需上下文」节")
    return 0


def list_lines() -> int:
    """列出 7 份启动词行数/字节。"""
    files = sorted(AGENTS.glob("*.md"))
    if not files:
        print(f"[context_budget] FAIL 无启动词文件：{AGENTS}")
        return 1
    print(f"{'文件':<28}{'行数':>6}{'字节':>10}")
    for f in files:
        data = f.read_bytes()
        lines = data.count(b"\n") + (0 if data.endswith(b"\n") else 1)
        print(f"{f.name:<28}{lines:>6}{len(data):>10}")
    print(f"[context_budget] 共 {len(files)} 份启动词")
    return 0


def check_ratio(ratio: float, baseline: int, target: Path = TESTER) -> int:
    """判目标启动词字节 ≤ baseline*ratio（默认 tester.md）。"""
    if not target.is_file():
        print(f"[context_budget] FAIL 待瘦身件不存在：{target}")
        return 2
    size = target.stat().st_size
    limit = int(baseline * ratio)
    ok = size <= limit
    mark = "PASS" if ok else "FAIL"
    print(
        f"[context_budget] {mark} {target.name} {size}B ≤ baseline({baseline})×{ratio}"
        f"={limit}B"
    )
    return 0 if ok else 1


def check_fingerprint(tid: str) -> int:
    """指纹核：调用 scripts/fingerprint_check.py verify-dispatch（不复制算法）。"""
    if not FINGERPRINT.is_file():
        print(f"[context_budget] FAIL 指纹核脚本不存在：{FINGERPRINT}")
        return 2
    cmd = [sys.executable, str(FINGERPRINT), "verify-dispatch", "--tid", tid]
    print(f"[context_budget] 调用指纹核：{' '.join(cmd)}")
    return subprocess.call(cmd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="model_tier 校验 + 启动词行数/字节 + 瘦身比例 + 指纹核"
    )
    ap.add_argument("--dispatch", help="派单件路径（校 model_tier + 执行所需上下文节）")
    ap.add_argument("--lines", action="store_true", help="列出 7 份启动词行数/字节")
    ap.add_argument("--ratio", type=float, help="瘦身比例（配合 --baseline）")
    ap.add_argument("--baseline", type=int, help="瘦身前基线字节（配合 --ratio）")
    ap.add_argument("--file", help="--ratio 目标文件（默认 虚拟团队/agents/tester.md）")
    ap.add_argument("--fingerprint-tid", help="指纹核单号（调用 fingerprint_check.py）")
    args = ap.parse_args(argv)

    modes = [bool(args.dispatch), args.lines, bool(args.ratio is not None or args.baseline is not None), bool(args.fingerprint_tid)]
    if not any(modes):
        ap.error("至少指定一个模式：--dispatch / --lines / --ratio+--baseline / --fingerprint-tid")

    rc = 0
    if args.dispatch:
        rc |= check_dispatch(Path(args.dispatch))
    if args.lines:
        rc |= list_lines()
    if args.ratio is not None or args.baseline is not None:
        if args.ratio is None or args.baseline is None:
            ap.error("--ratio 与 --baseline 须同时给出")
        target = Path(args.file) if args.file else TESTER
        rc |= check_ratio(args.ratio, args.baseline, target)
    if args.fingerprint_tid:
        rc |= check_fingerprint(args.fingerprint_tid)
    return rc


if __name__ == "__main__":
    sys.exit(main())
