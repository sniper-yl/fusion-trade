#!/usr/bin/env python3
"""scripts/dispatch_criteria_check.py —— 拆小单判据上限机检（派单前硬拦）

规则（2027-01-01 用户拍板 · 05 §十五 / dispatch_template §三-C）：
单票阻塞判据 ≤6 条，§三-B 反例计入阻塞数，超限必须拆单/拆段，不许原样派出。

计数口径（取并集、按判据号去重，改写同号不重复计）：
  1. §三-C 分级表行：`| A1 | 阻塞 | … |`（`| A7 | 非阻塞 |` 不计）；
  2. 全文判据定义行：`- **A1（阻塞）**：…`、`- **新增阻塞判据 A7（阻塞）**：…`
     （返工补充新增判据同样计入——DS-DEV-747 原 A1–A6 后增 A7 即 7 条）；
  3. §三-A / §三-B 段内条目行 `- A1：…` / `- R1：…`（未标级别按阻塞计；
     反例「并入正向、不另计上限」的说法不成立，反例照计）。
  R11 是独立复核环节名、不是判据号，永不计入。
  声明数核对：派单写「阻塞判据 N 条」而实数 > N（少报）→ 硬拦。

用法：
  .venv/bin/python scripts/dispatch_criteria_check.py <派单件.md> [--max 6]
模板格式派单（有 §三-A/B/C）未找到判据标记同样硬拦（fail-closed）；
非模板格式（如 QA 复核单 C1–C10 口径、无 §三-A/B/C）只警告不拦，
其判据上限由复核口径另行约束，不在本机检范围。
退出码：0 = ≤上限可派；2 = 超限/少报/模板格式无判据标记，禁止派单。
pre_dispatch_check.sh 已接入本机检（派单文件存在时硬拦）。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MAX_BLOCKING = 6
# 分级表行 | A1 | 阻塞 | / | R1 | 非阻塞 |
TABLE_RE = re.compile(r"^\|\s*([AR]\d+)\s*\|\s*(非阻塞|阻塞)\s*\|")
# 定义行 - **A1（阻塞）** / - **新增阻塞判据 A7（阻塞）** / - **A6（阻塞，改写后）**
DEF_RE = re.compile(
    r"^[-*]\s+(?:\[[ xX]\]\s*)?\*\*(?:新增阻塞判据\s*)?([AR]\d+)[^（(\n]*[（(](非阻塞|阻塞)")
# §三-A/B 段内条目 - A1： / - **R1**： / - R1（反例）：（级别另行判定）
SECTION_ITEM_RE = re.compile(r"^[-*]\s+(?:\[[ xX]\]\s*)?(?:\*\*)?([AR]\d+)\b")
SECTION_TABLE_RE = re.compile(r"^\|\s*(?:\*\*)?([AR]\d+)\b")
SECTION_RE = re.compile(r"^#{2,4}\s+§三-([AB])\b")
HEADING_RE = re.compile(r"^#{1,4}\s+")
DECLARED_RE = re.compile(r"阻塞判据\s*\*{0,2}\s*(\d+)\s*条")


def count_blocking(text: str) -> dict:
    """返回 {blocking: set, nonblocking: set, declared: int|None}。"""
    blocking: set[str] = set()
    nonblocking: set[str] = set()
    section: str | None = None
    for ln in text.splitlines():
        m = SECTION_RE.match(ln)
        if m:
            section = m.group(1)
            continue
        if HEADING_RE.match(ln) and not SECTION_RE.match(ln):
            # §三-C 等其它标题结束 A/B 段（### §三-C 本身也走这里）
            if section is not None and ("§" in ln or ln.startswith("## ")):
                section = None
        mt = TABLE_RE.match(ln.strip())
        if mt and mt.group(1) != "R11":
            (nonblocking if mt.group(2) == "非阻塞" else blocking).add(mt.group(1))
            continue
        md = DEF_RE.match(ln.strip())
        if md and md.group(1) != "R11":
            (nonblocking if md.group(2) == "非阻塞" else blocking).add(md.group(1))
            continue
        if section in ("A", "B"):
            mi = (SECTION_ITEM_RE.match(ln.strip())
                  or SECTION_TABLE_RE.match(ln.strip()))
            if mi and mi.group(1) != "R11":
                if "非阻塞" in ln:
                    nonblocking.add(mi.group(1))
                else:
                    blocking.add(mi.group(1))
    blocking -= nonblocking  # 明确标非阻塞者不计（分级表为准）
    dm = DECLARED_RE.search(text)
    return {"blocking": blocking, "nonblocking": nonblocking,
            "declared": int(dm.group(1)) if dm else None}


def check_dispatch(text: str, max_blocking: int = MAX_BLOCKING) -> list[str]:
    """返回硬拦问题清单（空 = 可派）。"""
    r = count_blocking(text)
    ids = sorted(r["blocking"], key=lambda x: (x[0], int(x[1:])))
    problems: list[str] = []
    if not ids:
        if re.search(r"^#{2,4}\s+§三-[ABC]\b", text, re.M):
            problems.append("模板格式派单未找到阻塞判据标记（§三-C 分级表 / "
                            "`- **A1（阻塞）**` 定义行 / §三-A·B 条目均无）"
                            "——判据未分级禁止派单，按 dispatch_template §三-C 补齐")
        return problems
    if len(ids) > max_blocking:
        problems.append(f"阻塞判据 {len(ids)} 条超上限 {max_blocking} 条"
                        f"（{'、'.join(ids)}；§三-B 反例计入、返工新增计入）"
                        "——必须拆单或按 §十六拆段，不许原样派出")
    if r["declared"] is not None and r["declared"] < len(ids):
        problems.append(f"派单声明「阻塞判据 {r['declared']} 条」少于实数 {len(ids)} 条"
                        f"（{'、'.join(ids)}）——声明与实数不符，改声明或拆单后重试")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="拆小单判据上限机检：阻塞判据 ≤6（反例计入），超限禁派")
    ap.add_argument("dispatch", help="派单件 .md 路径")
    ap.add_argument("--max", type=int, default=MAX_BLOCKING,
                    help=f"阻塞判据上限（缺省 {MAX_BLOCKING}）")
    args = ap.parse_args(argv)
    path = Path(args.dispatch)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"[criteria] 读派单件失败：{e}", file=sys.stderr)
        return 2
    r = count_blocking(text)
    ids = sorted(r["blocking"], key=lambda x: (x[0], int(x[1:])))
    print(f"[criteria] {path.name}：阻塞判据 {len(ids)} 条"
          f"（{'、'.join(ids) if ids else '无'}）/ 上限 {args.max}"
          + (f"，非阻塞 {len(r['nonblocking'])} 条不计" if r["nonblocking"] else "")
          + (f"，声明 {r['declared']} 条" if r["declared"] is not None else ""))
    if not ids and not re.search(r"^#{2,4}\s+§三-[ABC]\b", text, re.M):
        print("[criteria] ⚠️ 非模板格式派单（无 §三-A/B/C，如 QA 复核单 C 口径）："
              "判据上限机检不适用，只警告不拦")
    problems = check_dispatch(text, args.max)
    for prob in problems:
        print(f"[criteria] ❌ 硬拦：{prob}", file=sys.stderr)
    if problems:
        print("[criteria] 禁止派单（拆单/拆段/改分级后复跑本机检）", file=sys.stderr)
        return 2
    print("[criteria] ✅ 判据上限机检通过，可派单")
    return 0


if __name__ == "__main__":
    sys.exit(main())
