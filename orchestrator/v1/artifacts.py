#!/usr/bin/env python3
"""orchestrator/v1 · artifacts.py —— 交付件查找（唯一实现 · D5/D7 共用）

**为什么独立成模块**：`wakeup.py` 有架构不变量「不导入状态/闸门模块」
（test_wakeup.TestE7RegressionSource 断言不得 import v1bridge / three_read /
sign_gate / heartbeat），而交付件查找又必须被 `v1bridge.collect`（D5 落盘闸门）
与 `wakeup`（D2/D3「产物在案无回执不重投」）共用 → 抽出本无状态模块，
两处都只依赖 safeio（动态根）+ state_map，不产生新的耦合面。

**只读**：本模块不写任何文件、不改任何状态。
"""
from __future__ import annotations

import re
from pathlib import Path

import safeio

# D7（C-8）：QA 卡真实产物是 `复核报告-*.md`；与 three_read.ARTIFACT_GLOBS 同族。
# 顺序即优先级（`find` 按前缀序先查，先命中先返回）。
ARTIFACT_GLOBS: tuple[str, ...] = ("交付-*.md", "裁定-*.md", "架构判定-*.md",
                                   "复核报告-*.md")


def v1_root() -> Path:
    return Path(safeio.V1_ROOT)


def flow_dir(root: Path | None = None) -> Path:
    """流转区目录：优先 `three_read.AUTHORITY["flow"]`（与 `orchestrator._flow_dir`
    同一权威源，支持沙箱/夹具覆盖），未覆盖时回退 `V1_ROOT/虚拟团队/流转`。"""
    try:
        import three_read
        p = three_read.AUTHORITY.get("flow")
        if p:
            return Path(p)
    except Exception:  # noqa: BLE001  AUTHORITY 不可用时按默认根（fail-safe：宁可不命中）
        pass
    return (Path(root) if root is not None else v1_root()) / "虚拟团队" / "流转"


def tid_re(tid: str) -> re.Pattern[str]:
    """单号边界匹配：`DS-DEV-357` 命中，`DS-DEV-3571` / `XDS-DEV-357` 不命中。"""
    return re.compile(rf"(?<![0-9A-Za-z]){re.escape(tid)}(?![0-9])")


def find(tid: str, prefixes: tuple[str, ...], *, min_size: int = 0,
         root: Path | None = None, flow_override: str | Path | None = None) -> Path | None:
    """按前缀白名单逐类找交付件；`size > min_size` 才算非空。

    前缀顺序即优先级（如 QA 段 `复核报告-` 先于 `交付-`）；同一前缀内按文件名序取首个。
    `flow_override` = 卡片上的派单/交付件覆盖路径（DS-DEV-356 F2 既有字段），存在时优先。
    """
    pat = tid_re(tid)
    flow = Path(flow_override) if flow_override else flow_dir(root)
    for pre in prefixes:
        for p in sorted(flow.glob(f"{pre}*.md")):
            try:
                if pat.search(p.name) and p.is_file() and p.stat().st_size > min_size:
                    return p
            except OSError:
                continue
    return None


def find_any(tid: str, *, min_size: int = 1,
             root: Path | None = None, flow_override=None) -> Path | None:
    """D2/D3：流转区是否存在该单的交付/复核/裁定产物（存在性判定，不做配对）。"""
    pat = tid_re(tid)
    flow = Path(flow_override) if flow_override else flow_dir(root)
    for g in ARTIFACT_GLOBS:
        for p in sorted(flow.glob(g)):
            try:
                if pat.search(p.name) and p.is_file() and p.stat().st_size >= min_size:
                    return p
            except OSError:
                continue
    return None