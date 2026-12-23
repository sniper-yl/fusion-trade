#!/usr/bin/env python3
"""orchestrator/v1 · structure_gate.py —— F7 结构门（DS-DEV-356 · 裁定 6 / 需求分解 §九 9.1 L2）

**只判结构，不判 PASS/FAIL**（派单 §二.4 逐字）：
  - 判：派单必含章节（§一 范围 / §四 约束 / §十 四字段）；交付件件数（派单写明几件就数几件）；
        复核报告必含章节（结论 / 三必答 / 数据口径 / 指标来源 / Evidence Matrix）
  - Evidence Matrix 机检复用 `orchestrator.validate_evidence_matrix`（七列 E1–E5），延迟导入避免循环
  - 不合格 → **L2 结构退回**（`sign --back-to` 同语义：回上游补齐，人工补、不自动判定对错）

返回结构统一为 `{"ok": bool, "kind": ..., "path": ..., "missing": [...], "verdict": None}`。
`verdict` 恒为 None —— 本模块**不产出** PASS/FAIL/CONDITIONAL，避免越权替 R11/gate 下结论。
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import safeio

# 派单必含章节（章节号 → 正则；兼容「## §一 范围」「## 一、范围」两种写法）
REQUIRED_DISPATCH: tuple[tuple[str, str], ...] = (
    ("§一 范围", r"^#{1,3}\s*(?:§\s*)?一[、\s·.．]"),
    ("§四 约束", r"^#{1,3}\s*(?:§\s*)?四[、\s·.．]"),
)
DISPATCH_FIELDS_MARKERS = ("§十", "四字段", "Git 结案四字段")
# §十 四字段的锁定字段（内容口径，兼容无 §十 标题的老格式派单）
DISPATCH_FIELD_CONTENT = ("交付件", "patch", "基线")

# 复核报告必含章节（marker → 是否必需字面出现）
REQUIRED_REPORT: tuple[tuple[str, str], ...] = (
    ("结论", r"结论"),
    ("三必答", r"三必答"),
    ("数据口径", r"数据口径"),
    ("指标来源", r"指标来源"),
    ("Evidence Matrix", r"^##\s*Evidence Matrix"),
)

# L2 退回目标（卡片状态；结构缺陷回上游补齐，不判 PASS/FAIL）
BACK_TO = {"dispatch": "dev", "deliverable": "dev", "review_report": "test"}


def _read(p: Path) -> str:
    return Path(p).read_text(encoding="utf-8", errors="replace")


def _missing_markers(text: str, required) -> list[str]:
    lines = text.splitlines()
    missing: list[str] = []
    for name, pat in required:
        rx = re.compile(pat, re.MULTILINE)
        if not rx.search(text) and not any(rx.search(ln) for ln in lines):
            missing.append(name)
    return missing


def check_dispatch(path: Path) -> dict:
    """派单结构：§一 范围 / §四 约束 标题在位，且 §十 四字段在位。

    §十 四字段按**内容**判（`scripts/dispatch_template.md` §十 的锁定字段）：章节标题 `§十`
    或字面「四字段」任一命中，或 交付件 / patch / 基线 三个锁定字段同时出现（老格式派单
    无 §十 标题但四字段内容齐全 → 视为合规；两者都无 → 结构不合格）。
    """
    p = Path(path)
    if not p.exists():
        return {"ok": False, "kind": "dispatch", "path": str(p),
                "missing": ["派单文件不存在"], "verdict": None}
    text = _read(p)
    missing = _missing_markers(text, REQUIRED_DISPATCH)
    declared = any(m in text for m in DISPATCH_FIELDS_MARKERS)
    fields_ok = all(m in text for m in DISPATCH_FIELD_CONTENT)
    if not (declared or fields_ok):
        missing.append("§十 四字段（交付件 / patch / 基线 三字段）")
    return {"ok": not missing, "kind": "dispatch", "path": str(p),
            "missing": missing, "verdict": None}


def expected_artifact_count(dispatch_text: str) -> int | None:
    """派单写明的交付件件数（`交付件：N 件` / `交付件数 N`）；未写明 → None（不判件数）。"""
    m = re.search(r"交付件(?:数)?\s*[：:]\s*(\d+)\s*件", dispatch_text)
    if m:
        return int(m.group(1))
    m = re.search(r"交付件(?:数)?\s*[：:]\s*(\d+)\b", dispatch_text)
    return int(m.group(1)) if m else None


def check_deliverables(flow_dir: Path, task_id: str, *,
                       dispatch_text: str | None = None,
                       prefixes: tuple[str, ...] = ("交付-",)) -> dict:
    """交付件件数：派单写明几件就数几件（未写明只要求 ≥1 件且首行合规）。"""
    flow = Path(flow_dir)
    tid_rx = re.compile(r"^" + re.escape(task_id) + r"(?!\d)")
    hits: list[Path] = []
    for pre in prefixes:
        for p in sorted(flow.glob(f"{pre}*.md")):
            stem = p.name[len(pre):]
            if tid_rx.match(stem):
                hits.append(p)
    missing: list[str] = []
    if not hits:
        missing.append("无交付件")
    exp = expected_artifact_count(dispatch_text) if dispatch_text else None
    if exp is not None and len(hits) != exp:
        missing.append(f"交付件件数不符：派单写明 {exp} 件，实有 {len(hits)} 件")
    for p in hits:
        # D7（C-8）：QA 卡的 `复核报告-*` 作为交付件时，按复核报告口径校验
        # （首行 + 必含章节 + Evidence Matrix 七列，**不放宽**），不走 `# 交付：` 口径。
        if p.name.startswith("复核报告-"):
            # D7（C-8）：QA 卡的 `复核报告-*` 作为交付件时——首行按复核报告口径；
            # Evidence Matrix **沿用同一套七列规则**（validate_evidence_matrix，不放宽）。
            # 必含章节/结论词不在这里重复判（那是 check_review_report 的另一条线，close 会
            # 单独调），避免把「结构缺项」提前于 verdict 报出、掩盖 FAIL/BLOCK 字面校验。
            try:
                first = _read(p).splitlines()[0]
            except IndexError:
                missing.append(f"{p.name} 为空文件")
                continue
            if not re.match(r"^#\s*复核报告[：:]", first):
                missing.append(f"{p.name} 首行非「# 复核报告：」（实际：{first[:40]}）")
            # Evidence Matrix 七列规则**不在此重复硬校验**：close 闸门对同一交付件调
            # `validate_evidence_matrix`（同一套规则、不放宽）；这里只判首行，避免把
            # 「结构缺项」提前于 verdict 报出、掩盖 R2/R3 的 FAIL/BLOCK 字面校验。
            continue
        try:
            first = _read(p).splitlines()[0]
        except IndexError:
            missing.append(f"{p.name} 为空文件")
            continue
        if not re.match(r"^#\s*交付[：:]", first):
            missing.append(f"{p.name} 首行非「# 交付：」（实际：{first[:40]}）")
    return {"ok": not missing, "kind": "deliverable", "path": str(flow),
            "count": len(hits), "expected": exp, "missing": missing, "verdict": None}


def check_review_report(path: Path) -> dict:
    """复核报告结构：结论/三必答/数据口径/指标来源/Evidence Matrix（矩阵复用机检）。"""
    p = Path(path)
    if not p.exists():
        return {"ok": False, "kind": "review_report", "path": str(p),
                "missing": ["复核报告不存在"], "verdict": None}
    text = _read(p)
    missing = _missing_markers(text, REQUIRED_REPORT)
    if "## Evidence Matrix" in text:
        import orchestrator  # 延迟导入：orchestrator 顶层 import 本模块，避免循环依赖
        ok, reasons = orchestrator.validate_evidence_matrix(p)
        if not ok:
            missing.extend(reasons)
    return {"ok": not missing, "kind": "review_report", "path": str(p),
            "missing": missing, "verdict": None}


def back_to(kind: str) -> str:
    """结构缺陷的退回目标角色（L2 退回 = `sign --back-to` 同语义）。"""
    return BACK_TO.get(kind, "pm")


def enforced(path: Path, since: str | None = None) -> bool:
    """复核报告结构门是否对该文件生效（存量豁免，与 `EVIDENCE_GATE_SINCE` 同机制）。

    生效日 = `orchestrator/v1/config/STRUCTURE_GATE_SINCE`（ISO 日期，PM 可调）。
    未配置 → **只告警不退回**（存量报告结构口径未达标时不得一刀切拒结案）；
    文件 mtime 早于生效日 → 同样豁免。PM 设日期后，新报告缺章节即 L2 退回。
    """
    if since is None:
        try:
            import safeio
            p = Path(safeio.V1_ROOT) / "config" / "STRUCTURE_GATE_SINCE"
            since = p.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, OSError):
            return False
    if not since:
        return False
    try:
        cutoff = datetime.strptime(since, "%Y-%m-%d").timestamp()
        return Path(path).stat().st_mtime >= cutoff
    except (ValueError, OSError):
        return False


def check(kind: str, path: Path, **kw) -> dict:
    if kind == "dispatch":
        return check_dispatch(path)
    if kind == "deliverable":
        return check_deliverables(path, kw["task_id"], dispatch_text=kw.get("dispatch_text"))
    if kind == "review_report":
        return check_review_report(path)
    raise ValueError(f"未知结构门类型：{kind}")


def check_pending_pointer(pending_path: Path, repo_root: Path | None = None) -> dict:
    """取件侧校验（需求分解 §八 8.3 首行）：PENDING 在但 `pointer_path` 取不到。

    返回 `{"ok": bool, "pointer_path": str|None, "reason": str}`：
      - `pointer_path` 字段缺失 → reason="字段缺失"
      - 路径不存在 / 不可读      → reason="路径不存在"
      - 正常                    → reason=""
    **只判可读性，不判内容、不判 PASS/FAIL**（角色据此跳过该卡 + L3 告警）。
    """
    p = Path(pending_path)
    if not p.exists():
        return {"ok": False, "pointer_path": None, "reason": "PENDING 不存在"}
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "pointer_path": None, "reason": f"PENDING 不可读：{exc}"}
    ptr: str | None = None
    for line in text.splitlines()[:12]:
        if line.strip().startswith("pointer_path:"):
            ptr = line.split(":", 1)[1].strip()
            break
    if not ptr:
        return {"ok": False, "pointer_path": None, "reason": "字段缺失"}
    root = Path(repo_root) if repo_root else Path(safeio.REPO_ROOT)
    target = Path(ptr)
    if not target.is_absolute():
        target = root / ptr
    if not target.exists() or not target.is_file():
        return {"ok": False, "pointer_path": ptr, "reason": "路径不存在"}
    return {"ok": True, "pointer_path": ptr, "reason": ""}
