#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev718_manifest_roles.py —— DS-DEV-718 接缝 A 收口单测

覆盖派单 §二 T18-1..T18-3：
  T18-1 四角色收录正确：dev/de → `交付-<tid>-*.md` + `patch-<tid>-*.patch`；
        qa → `复核报告-<tid>-*.md`；ar → `裁定-<tid>-*.md`（沙箱断言 item 名与数量）
  T18-2 空转即拒：无匹配 DOC_GLOB 主交付件时，check_delivery 必须失败并拒绝冻结 `[]`，
        不得静默通过、不得写出 .accepted_manifest.json
  T18-3 清单自身与回执不入册：`.accepted_manifest.json` / `DONE_<tid>.md` / 回执排除，
        条目含真实 size/MD5/mtime

运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev718_manifest_roles.py -v
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402

REAL_OUTBOX = _REPO / "虚拟团队" / "流转" / "_queue" / "outbox"
ALL_ROLES = ("dev", "de", "qa", "ar")

MTIME = "1735296000"
SIZE = "1"
MD5 = "0123456789abcdef0123456789abcdef"


def _meta(p: Path) -> dict:
    """独立于被测函数的元数据计算（不复用 qt._meta_for_file）。"""
    b = p.read_bytes()
    return {
        "name": p.name,
        "size": len(b),
        "MD5": hashlib.md5(b, usedforsecurity=False).hexdigest(),
        "mtime": int(p.stat().st_mtime),
    }


def _reference(outbox_dir: Path, tid: str, role: str) -> list[dict]:
    """独立期望名单：字面 glob 常量 + 手工按文件名去重，不读 qt.DOC_GLOB。"""
    pats: list[str] = []
    if role in ("dev", "de"):
        pats = [f"交付-{tid}-*.md", f"patch-{tid}-*.patch"]
    elif role == "qa":
        pats = [f"复核报告-{tid}-*.md"]
    elif role == "ar":
        pats = [f"裁定-{tid}-*.md"]
    else:
        return []
    names: list[str] = []
    for pat in pats:
        for p in sorted(outbox_dir.glob(pat)):
            if p.name not in names:
                names.append(p.name)
    return [_meta(outbox_dir / n) for n in names]


def _write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _delivery_text(tid: str) -> str:
    """满足 seal/体检机检的交付件正文（首行前缀 + 三必答 + E1–E5 矩阵）。"""
    head = "| " + " | ".join(qt.MATRIX_HEADER) + " |"
    sep = "|" + "---|" * 7
    rows = "\n".join(
        f"| E{k} | cmd | summary | path | {MTIME} | {SIZE} | {MD5} |"
        for k in range(1, 6)
    )
    return (
        f"# 交付：{tid} · 测试\n\n"
        "1. **数据口径声明**：无。\n"
        "2. **指标来源声明**：无。\n"
        "3. **未成交·未执行记录声明**：无。\n\n"
        f"## Evidence Matrix\n\n{head}\n{sep}\n{rows}\n"
    )


# --------------------------------------------------------------------------- #
# T18-1 四角色收录（沙箱）
# --------------------------------------------------------------------------- #
def test_four_roles_manifest(tmp_path: Path) -> None:
    tid = "DS-DEV-999"
    d = tmp_path / f"{tid}.1"
    _write(d / f"交付-{tid}-接缝A-开发.md", "# 交付：x\n")
    _write(d / f"patch-{tid}-接缝A.patch", "diff --git a b\n")
    _write(d / f"复核报告-{tid}-测试.md", "# 复核报告：x\n")
    _write(d / f"裁定-{tid}-架构.md", "# 裁定：x\n")
    _write(d / f"DONE_{tid}.md", "done\n")
    _write(d / ".accepted_manifest.json", "[]\n")

    dev = qt._artifact_manifest(d, tid, "dev")
    assert [m["name"] for m in dev] == [
        f"交付-{tid}-接缝A-开发.md",
        f"patch-{tid}-接缝A.patch",
    ], "dev 应只收交付件 + patch（2 件）"

    de = qt._artifact_manifest(d, tid, "de")
    assert [m["name"] for m in de] == [m["name"] for m in dev], "de 与 dev 收录规则一致"

    qa = qt._artifact_manifest(d, tid, "qa")
    assert [m["name"] for m in qa] == [f"复核报告-{tid}-测试.md"], "qa 应只收复核报告（1 件）"

    ar = qt._artifact_manifest(d, tid, "ar")
    assert [m["name"] for m in ar] == [f"裁定-{tid}-架构.md"], "ar 应只收裁定（1 件）"

    # 元数据（size/MD5/mtime 实值）与独立计算一致
    for role, got in (("dev", dev), ("de", de), ("qa", qa), ("ar", ar)):
        assert got == _reference(d, tid, role), f"{role} 清单内容/顺序/MD5 不符"


def test_unknown_role_empty_manifest(tmp_path: Path) -> None:
    """T18-2 fail-safe：未知角色返回空清单，绝不回落 `交付-` 前缀。"""
    tid = "DS-DEV-998"
    d = tmp_path / f"{tid}.1"
    _write(d / f"交付-{tid}-开发.md", "# 交付：x\n")
    _write(d / f"patch-{tid}-x.patch", "diff\n")

    assert qt._artifact_manifest(d, tid, "unknown-role") == []
    assert qt._artifact_manifest(d, tid, "") == []


# --------------------------------------------------------------------------- #
# T18-2 空转即拒
# --------------------------------------------------------------------------- #
def test_check_delivery_rejects_empty_manifest(tmp_path: Path) -> None:
    """无匹配 DOC_GLOB 主交付件时，受理必须失败拒绝冻结 []，且不写清单文件。

    场景：role 未知（`_find_main_doc` 回落到 `交付-` 前缀能找到主件、
    其余机检全过），但 `_artifact_manifest` 按 DOC_GLOB 收不到任何件。
    修复前该场景会静默写 `.accepted_manifest.json = []`。
    """
    tid = "DS-DEV-996"
    qroot = tmp_path / "queue"
    d = qroot / "outbox" / f"{tid}.1"
    _write(d / f"交付-{tid}-空转.md", _delivery_text(tid))

    results = qt.check_delivery(
        qroot, tid, role="ops", attempt=1, stage="dev", require_receipt=False
    )
    by_item = {r["item"]: r for r in results}
    assert "accepted_manifest" in by_item, [r["item"] for r in results]
    assert by_item["accepted_manifest"]["ok"] is False, by_item["accepted_manifest"]
    assert "受理清单为空" in by_item["accepted_manifest"]["detail"]
    assert not (d / ".accepted_manifest.json").exists(), "空清单不得落盘"


# --------------------------------------------------------------------------- #
# T18-3 清单自身与回执不入册
# --------------------------------------------------------------------------- #
def test_manifest_excludes_irrelevant_files(tmp_path: Path) -> None:
    tid = "DS-QA-997"
    d = tmp_path / f"{tid}.1"
    _write(d / f"复核报告-{tid}-测试.md", "# 复核报告：x\n")
    _write(d / f"复核回执-{tid}.md", "回执\n")
    _write(d / f"DONE_{tid}.md", "done\n")
    _write(d / ".accepted_manifest.json", "[]\n")

    names = [m["name"] for m in qt._artifact_manifest(d, tid, "qa")]
    assert names == [f"复核报告-{tid}-测试.md"], "清单自身/回执/DONE 不得入册"


# --------------------------------------------------------------------------- #
# T18-1 真实库扫描
# --------------------------------------------------------------------------- #
def _real_outbox_dirs() -> list[Path]:
    if not REAL_OUTBOX.is_dir():
        return []
    return sorted(p for p in REAL_OUTBOX.iterdir() if p.is_dir() and "." in p.name)


def test_real_outbox_matches_reference() -> None:
    """每个现存 outbox 目录 × 每个角色：manifest 与独立手工 glob 完全一致。"""
    dirs = _real_outbox_dirs()
    if not dirs:
        pytest.skip("真实 outbox 不存在或为空（clean worktree 无 _queue）")
    checked = 0
    for d in dirs:
        tid = d.name.rsplit(".", 1)[0]
        for role in ALL_ROLES + ("unknown-role",):
            got = qt._artifact_manifest(d, tid, role)
            want = _reference(d, tid, role)
            assert got == want, f"{d.name} role={role} 清单不符：{got} != {want}"
            checked += 1
    assert checked >= 5, "真实 outbox 扫描覆盖不足"


def test_real_dev_sample_has_patch() -> None:
    """T18-1：真实 dev 交付目录（DS-DEV-717.1）须同时收录交付件与 patch。"""
    d = REAL_OUTBOX / "DS-DEV-717.1"
    if not d.is_dir():
        pytest.skip("DS-DEV-717.1 不存在（真实样本缺失）")
    tid = "DS-DEV-717"
    names = [m["name"] for m in qt._artifact_manifest(d, tid, "dev")]
    assert any(n.startswith(f"交付-{tid}-") and n.endswith(".md") for n in names), names
    assert any(n.startswith(f"patch-{tid}-") and n.endswith(".patch") for n in names), names
    assert names == [m["name"] for m in _reference(d, tid, "dev")]


def test_real_qa_sample_included() -> None:
    """T18-1：真实 qa 交付目录（DS-QA-353.1）复核报告必须进受理清单，且不含回执。"""
    d = REAL_OUTBOX / "DS-QA-353.1"
    if not d.is_dir():
        pytest.skip("DS-QA-353.1 不存在（真实样本缺失）")
    tid = "DS-QA-353"
    entries = qt._artifact_manifest(d, tid, "qa")
    names = [m["name"] for m in entries]
    assert names, "qa 受理清单不得为空"
    assert all(n.startswith(f"复核报告-{tid}-") for n in names), names
    assert not any("回执" in n for n in names), names
    assert names == [m["name"] for m in _reference(d, tid, "qa")]
