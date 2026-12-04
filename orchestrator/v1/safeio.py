#!/usr/bin/env python3
"""orchestrator/v1 · safeio.py —— 写路径守卫（制度前提 §一.2 的机械执行）

制度前提（立项单 §一）：台账 + 索引为唯一权威，骨架为执行器、不持状态权。
本模块把该前提固化为唯一写入口：骨架运行期**一切写操作必须经过 guard_write**，
  1. 黑名单：任务闭环索引 / 台账 / 任务变更流水——骨架任何动作不得写（写权归 PM/守门人）；
  2. 白名单：只允许写 orchestrator/v1/ 目录内部（tasks/ state/ evidence/）；
  3. 违反 → SafeWriteError + state/violations.jsonl 留痕（拒而不静默）。

读操作不受限（三读一核需要读权威文件），但 v1 读一律以只读方式打开。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

V1_ROOT = Path(__file__).resolve().parent
REPO_ROOT = V1_ROOT.parent.parent  # /home/super/workbuddy/fusion-trade

# 绝对路径黑名单（权威三件；与 AGENTS.md/05-公共条款 §三 分权一致）
FORBIDDEN_PATHS: tuple[Path, ...] = (
    REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md",
    REPO_ROOT / "虚拟团队" / "05-台账.md",
    REPO_ROOT / "虚拟团队" / "流转" / "01-任务变更流水.md",
)


class SafeWriteError(RuntimeError):
    pass


def _violations_log() -> Path:
    p = V1_ROOT / "state" / "violations.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def guard_write(target: Path | str, *, op: str = "write") -> Path:
    """校验写目标合法性；违规即拒并留痕，返回可写路径（不创建文件）。"""
    rp = Path(target).resolve()
    reason = None
    if rp.name.startswith("DONE_"):
        # DS-DEV-052 §一.1：DONE 回执落盘权属执行方会话——骨架任何代码路径不得写 DONE_*
        # （含 v1 内部路径；机械保证「代写路径清零」，违规尝试 → 拒绝 + violations.jsonl）
        reason = "DONE_* 回执骨架禁写（落盘权属执行方会话，DS-DEV-052 §一.1；只校验不代写）"
    if reason is None:
        for f in FORBIDDEN_PATHS:
            if rp == f.resolve():
                reason = f"权威文件禁写（骨架不持状态权，立项单 §一.2）：{f.name}"
                break
    if reason is None:
        try:
            rp.relative_to(V1_ROOT)
        except ValueError:
            reason = f"越界写目标（只允许 orchestrator/v1/ 内部）：{rp}"
    if reason:
        rec = {
            "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "who": "orchestrator/v1", "op": op, "target": str(rp), "guard": reason,
        }
        with _violations_log().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        raise SafeWriteError(f"⛔ {reason}")
    return rp


def guard_move(src: Path | str, dst_dir: Path | str) -> tuple[Path, Path]:
    """重命名/移动守卫：只约束**两端均在 v1 内**——移动不写内容，DONE_* 归档移动属合法
    （收取/拒收 = 原样搬移执行方文件，字节不变；内容写入仍由 guard_write 把关）。"""
    s, d = Path(src).resolve(), Path(dst_dir).resolve()
    for p, what in ((s, "源"), (d, "目标目录")):
        if V1_ROOT not in p.parents and p != V1_ROOT:
            rec = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "who": "orchestrator/v1", "op": "move", "target": str(p),
                   "guard": f"越界移动{what}（只允许 orchestrator/v1/ 内部）：{p}"}
            with _violations_log().open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            raise SafeWriteError(f"⛔ 越界移动{what}：{p}")
    return s, d


def v1_write(rel: str, content: str, *, append: bool = False) -> Path:
    """v1 内部唯一写入口（rel 为相对 orchestrator/v1/ 的路径）。"""
    p = guard_write(V1_ROOT / rel, op="append" if append else "write")
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a" if append else "w", encoding="utf-8") as fh:
        fh.write(content)
    return p
