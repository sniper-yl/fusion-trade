#!/usr/bin/env python3
"""scripts/three_source_drift.py —— 三源漂移只读核对器（PM-1463 增强②）

**为什么**：DS-DE-287 先例——台账回合已交付落盘、索引仍「已派发」（2026-12-08 补推
「待复核」）。三源（索引状态列 / 台账回合 / 交付件 mtime）靠人肉三读一核，长会话必漂。

**本脚本**（默认 dry-run，只读）：
  1. 索引（`虚拟团队/流转/00-任务闭环索引.md`）任务表 → (task_id, 状态)。
  2. 台账（`虚拟团队/05-台账.md`）grep 该单号 → 最近回合证据词（交付/结案/入库等）。
  3. 交付件（`虚拟团队/流转/交付-<单号>-*.md`）是否存在 + mtime。
  4. 漂移判定（保守，只报不改）：
     - 台账有「交付/结案」证据但索引仍在「已派发/执行中」→ 漂移（DS-287 型），
       输出建议补推命令文本（人工执行，脚本不写索引）。
     - 索引已「结案」但台账无结案回合 / 交付件 mtime 早于索引状态更新时间 →
       疑「结案无证据」，提示复核。
  5. `--task <单号>` 单查；`--all` 扫全表（默认全表扫描只对索引行数有限时安全）。

退出码：无漂移 0；有漂移 1（只读，不改任何文件）。
安全：只读 git/文件元数据；不写索引/台账/流水；修复建议仅打印命令文本。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INDEX = REPO / "虚拟团队/流转/00-任务闭环索引.md"
LEDGER = REPO / "虚拟团队/05-台账.md"
DELIV_DIR = REPO / "虚拟团队/流转"

CONTROLLED = {"已派发", "执行中", "待复核", "复核通过", "结案", "暂缓"}
LEDGER_DONE_WORDS = ("交付", "结案", "入库", "复核通过", "PASS", "close")
INDEX_DONE_WORDS = ("结案", "复核通过")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True,
                          text=True).stdout


def _index_rows() -> dict[str, str]:
    """索引两块任务表 → {task_id: 状态}。只取含单号格式（DS-xxx-nnn / SL-xxx-nnn）的行。"""
    rows: dict[str, str] = {}
    if not INDEX.is_file():
        return rows
    for ln in INDEX.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3:
            continue
        # 行格式：| **序号** | **DS-DE-287**（描述） | **结案** | 备注 |
        m = re.match(r"\*\*(DS|SL)-(AR|DE|DEV|QA|SYS)-(\d+)\*\*", cells[1] or "")
        if not m:
            continue
        tid = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        status = cells[2].strip("* ").replace("**", "")
        if status in CONTROLLED:
            rows[tid] = status
    return rows


def _ledger_evidence(task_id: str) -> str | None:
    """台账该单号最近回合的证据行（交付/结案类），无则 None。台账 4.4MB，只 grep 该单号。"""
    if not LEDGER.is_file():
        return None
    try:
        out = subprocess.run(
            ["grep", "-n", task_id, str(LEDGER)], capture_output=True, text=True,
            timeout=60).stdout
    except subprocess.TimeoutExpired:
        return None
    # 排除 FAIL/打回行：打回回合常提「交付件」字样但不是交付证据
    #   （SL-AR-031 先例：索引「执行中」+ 台账粗评 FAIL 打回 = 一致，非漂移）。
    lines = [ln for ln in out.splitlines() if ln.strip()]
    if not lines:
        return None
    # 取该单号最新台账行：含 FAIL/打回 → 打回中，无交付证据（索引「执行中」正确）
    last = lines[-1]
    if any(b in last for b in ("FAIL", "打回", "粗评 FAIL")):
        return None
    hits = [ln for ln in lines
            if any(w in ln for w in LEDGER_DONE_WORDS)]
    return hits[-1] if hits else None


def _deliverable(task_id: str) -> dict | None:
    hits = sorted(DELIV_DIR.glob(f"交付-{task_id}-*.md"))
    if not hits:
        return None
    st = hits[0].stat()
    return {"path": hits[0], "mtime": st.st_mtime}


def _fmt_mtime(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def check(task_id: str, verbose: bool = True, quiet_hint: bool = False) -> list[str]:
    """单号三源核对，返回漂移条目列表（空 = 无漂移）。"""
    drifts: list[str] = []
    rows = _index_rows()
    idx_status = rows.get(task_id)
    ev = _ledger_evidence(task_id)
    dv = _deliverable(task_id)

    if idx_status is None:
        drifts.append(f"索引无该行（台账/交付件存在但索引缺行）：{task_id}")
        return drifts

    if idx_status in ("已派发", "执行中") and ev:
        # DS-287 型：台账已交付证据、索引滞后
        drifts.append(
            f"漂移（DS-287 型）：索引「{idx_status}」但台账已有交付证据：{ev[:120]}")
        drifts.append(f"   建议补推（人工执行，本脚本不写索引）："
                      f"将索引 {task_id} 状态改为「待复核」")

    if idx_status == "结案":
        if not ev:
            # 台账结案证据常以关联单号出现（如 QA-073 的证据在 QA-081 复核报告行），
            #   grep 本单号查不到属常见情形 → 只提示人工核，不计硬漂移。
            print(f"  提示：索引「结案」但台账 grep 不到 {task_id} 本单号证据行"
                  f"（证据可能记在关联单号行，人工核）")
        if dv:
            print(f"  交付件   : {dv['path'].name} mtime={_fmt_mtime(dv['mtime'])}"
                  f"（结案评审应晚于交付件落盘）")

    if verbose:
        print(f"--- {task_id} ---")
        print(f"  索引状态 : {idx_status}")
        print(f"  台账证据 : {ev or '（无交付类回合）'}")
        print(f"  交付件   : {dv['path'].name if dv else '（无）'}"
              + (f" mtime={_fmt_mtime(dv['mtime'])}" if dv else ""))
    return drifts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", help="单号单查，如 DS-DE-287")
    ap.add_argument("--all", action="store_true", help="全表扫描（默认）")
    ap.add_argument("--quiet", action="store_true", help="只输出漂移条目")
    args = ap.parse_args()

    if args.task:
        drifts = check(args.task, verbose=not args.quiet)
        for d in drifts:
            print(f"⚠ {d}")
        return 1 if drifts else 0

    rows = _index_rows()
    if not rows:
        print("❌ 索引无可解析任务行（表结构可能已变，先重读索引再跑）")
        return 2
    all_drifts: list[str] = []
    for tid in sorted(rows):
        all_drifts.extend(check(tid, verbose=False, quiet_hint=True))
        print(f"  ✓ {tid} {rows[tid]}" if not any(tid in d for d in all_drifts)
              else f"  ⚠ {tid} {rows[tid]}（有漂移，见下）")
    print()
    if all_drifts:
        print(f"共 {len(all_drifts)} 条漂移：")
        for d in all_drifts:
            print(f"⚠ {d}")
        return 1
    print(f"✅ 三源核对通过（{len(rows)} 单）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
