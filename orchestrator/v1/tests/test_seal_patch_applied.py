#!/usr/bin/env python3
"""orchestrator/v1/tests/test_seal_patch_applied.py —— DS-DEV-732 盖章检查「已应用判 PASS」单测

覆盖派单 §三 验收 C1–C3 与反例 R1–R5：
  C1 普通可应用 patch（正向 git apply --check rc=0）→ PASS，消息含 rc=0 且不含「已应用」
  C2 已应用 patch（正向 rc≠0、反向 --reverse rc=0）→ PASS，消息含「已应用」提示
  C3 不可应用 patch（正向 rc≠0、反向 rc≠0）→ FAIL，消息含「--reverse 亦不可应用」
  R1 0 字节 patch 文件 → 维持既有语义（正向 rc=0，PASS）
  R2 已应用 + 含空白错误 patch → PASS「已应用」（--whitespace=nowarn 压制空白告警）
  R3 缺 patch 文件 → FAIL「缺 patch-」（顶部早退，不触碰新逻辑）
  R4 部分应用 patch（一 hunk 已应用一 hunk 未应用）→ FAIL（反向亦 rc≠0）
  R5 脏 worktree（未提交修改）→ 仍按 clean HEAD 归档判（正向 rc=0，PASS）

运行：cd /home/super/workbuddy/fusion-trade && PYTHONPATH=orchestrator/v1 \
      .venv/bin/python -m pytest orchestrator/v1/tests/test_seal_patch_applied.py -v
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402


def _git(repo: Path, *args: str, input: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True, input=input)


def _make_repo(root: Path) -> Path:
    """最小 git 仓库：src/factors/demo.py 已提交（VALUE = 1），供 git apply --check 用。"""
    repo = root / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "dev732@example.com")
    _git(repo, "config", "user.name", "dev732")
    (repo / "src" / "factors").mkdir(parents=True)
    (repo / "src" / "factors" / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "src/factors/demo.py")
    _git(repo, "commit", "-qm", "init")
    return repo


def _make_outbox(root: Path) -> Path:
    outbox = root / "outbox"
    outbox.mkdir()
    return outbox


def _write_patch(outbox: Path, tid: str, content: str) -> Path:
    p = outbox / f"patch-{tid}-1.patch"
    p.write_text(content, encoding="utf-8")
    return p


def _check(outbox: Path, repo: Path, tid: str = "DS-DEV-732"):
    return qt._check_patch(outbox, tid, "dev", repo_root=repo, baseline=None)


# ---------------------------------------------------------------- C1–C3

def test_c1_normal_patch_passes(tmp_path: Path):
    """C1：普通可应用 patch —— 正向 rc=0 → PASS，消息含 rc=0 且不含「已应用」。"""
    repo = _make_repo(tmp_path)
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732",
                 "--- a/src/factors/demo.py\n"
                 "+++ b/src/factors/demo.py\n"
                 "@@ -1 +1,2 @@\n"
                 " VALUE = 1\n"
                 "+EXTRA = 2\n")
    ok, msg = _check(outbox, repo)
    assert ok is True, msg
    assert "rc=0" in msg
    assert "已应用" not in msg


def test_c2_already_applied_patch_passes(tmp_path: Path):
    """C2：patch 内容已完整落 HEAD —— 正向 rc≠0、反向 --reverse rc=0 → PASS「已应用」。"""
    repo = _make_repo(tmp_path)
    patch_text = (
        "--- a/src/factors/demo.py\n"
        "+++ b/src/factors/demo.py\n"
        "@@ -1 +1,2 @@\n"
        " VALUE = 1\n"
        "+EXTRA = 2\n"
    )
    # 先在 repo 内应用并提交，使 patch 内容完整存在于 HEAD
    _git(repo, "apply", "-", input=patch_text)
    _git(repo, "commit", "-qam", "apply patch")
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732", patch_text)
    ok, msg = _check(outbox, repo)
    assert ok is True, msg
    assert "已应用" in msg


def test_c3_unapplicable_patch_fails(tmp_path: Path):
    """C3：patch 内容与 HEAD 无关 —— 正向 rc≠0、反向 rc≠0 → FAIL（fail-closed）。"""
    repo = _make_repo(tmp_path)
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732",
                 "--- a/src/factors/demo.py\n"
                 "+++ b/src/factors/demo.py\n"
                 "@@ -1 +1 @@\n"
                 "-VALUE = 99\n"
                 "+VALUE = 100\n")
    ok, msg = _check(outbox, repo)
    assert ok is False, msg
    assert "--reverse 亦不可应用" in msg


# ---------------------------------------------------------------- R1–R5

def test_r1_zero_byte_patch_fails_closed(tmp_path: Path):
    """R1：0 字节 patch 文件 —— 维持 fail-closed（实测 git apply rc=128「没有合法补丁」）。"""
    repo = _make_repo(tmp_path)
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732", "")
    ok, msg = _check(outbox, repo)
    assert ok is False, msg
    assert "已应用" not in msg


def test_r2_applied_patch_with_whitespace_errors_passes(tmp_path: Path):
    """R2：已应用 + 含空白错误 patch —— 反向 --whitespace=nowarn rc=0 → PASS「已应用」。"""
    repo = _make_repo(tmp_path)
    patch_text = (
        "--- a/src/factors/demo.py\n"
        "+++ b/src/factors/demo.py\n"
        "@@ -1 +1,2 @@\n"
        " VALUE = 1\n"
        "+EXTRA = 2   \n"  # 尾随空格（空白错误）
    )
    _git(repo, "apply", "-", input=patch_text)
    _git(repo, "commit", "-qam", "apply patch with trailing ws")
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732", patch_text)
    ok, msg = _check(outbox, repo)
    assert ok is True, msg
    assert "已应用" in msg


def test_r3_missing_patch_fails(tmp_path: Path):
    """R3：缺 patch 文件 —— 顶部早退 FAIL「缺 patch-」，不触碰新逻辑。"""
    repo = _make_repo(tmp_path)
    outbox = _make_outbox(tmp_path)
    ok, msg = _check(outbox, repo)
    assert ok is False, msg
    assert "缺 patch-" in msg


def test_r4_partially_applied_patch_fails(tmp_path: Path):
    """R4：部分应用 patch（hunk1 已应用、hunk2 未应用）—— 反向亦 rc≠0 → FAIL。"""
    repo = _make_repo(tmp_path)
    # demo.py 两行：A 行已改（已应用），B 行未改（未应用）
    (repo / "src" / "factors" / "demo.py").write_text(
        "A = 10\nB = 20\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "partial: A applied, B not")
    patch_text = (
        "--- a/src/factors/demo.py\n"
        "+++ b/src/factors/demo.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-A = 1\n"
        "+A = 10\n"
        "-B = 20\n"
        "+B = 30\n"
    )
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732", patch_text)
    ok, msg = _check(outbox, repo)
    assert ok is False, msg
    assert "--reverse 亦不可应用" in msg


def test_r5_dirty_worktree_judged_by_clean_head(tmp_path: Path):
    """R5：worktree 有未提交修改 —— git archive 取 clean HEAD，正向 rc=0 → PASS。"""
    repo = _make_repo(tmp_path)
    # 把 worktree 弄脏（未提交），patch 基于已提交内容
    (repo / "src" / "factors" / "demo.py").write_text("VALUE = 999\n", encoding="utf-8")
    outbox = _make_outbox(tmp_path)
    _write_patch(outbox, "DS-DEV-732",
                 "--- a/src/factors/demo.py\n"
                 "+++ b/src/factors/demo.py\n"
                 "@@ -1 +1,2 @@\n"
                 " VALUE = 1\n"
                 "+EXTRA = 2\n")
    ok, msg = _check(outbox, repo)
    assert ok is True, msg
    assert "已应用" not in msg
