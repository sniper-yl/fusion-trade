# -*- coding: utf-8 -*-
"""DS-DEV-730 · worktree 治理统一规范与存量清理 单测。

覆盖：
  - C1 plan/audit/remove/check-close 四子命令
  - C2 close_release.py --worktree-check 阻断/放行
  - 反例 R1–R5（非法单号 / 未确认清单 / 主仓与保留件 / 未清理阻断 / 脏 worktree 未归档）
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
POLICY_SRC = REPO / "scripts" / "worktree_policy.py"
CLOSE_SRC = REPO / "scripts" / "close_release.py"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=False,
    )


class _TempRepo:
    """临时 git 仓库 + worktree 夹具（全部在 tempdir 内，不碰真实仓库）。"""

    def __init__(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev730_wt_"))
        self.root = self.tmp / "repo"
        self.root.mkdir()
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "dev730@example.local")
        _git(self.root, "config", "user.name", "dev730-test")
        (self.root / "README.md").write_text("base\n", encoding="utf-8")
        _git(self.root, "add", "README.md")
        commit = subprocess.run(
            ["git", "-C", str(self.root), "commit", "-q", "-m", "init"],
            capture_output=True, text=True, check=False,
        )
        if commit.returncode != 0:
            raise RuntimeError(commit.stderr)

    def cleanup(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add_worktree(self, rel_or_abs: str | Path) -> Path:
        p = Path(rel_or_abs)
        if not p.is_absolute():
            p = self.root / p
        p.parent.mkdir(parents=True, exist_ok=True)
        proc = _git(self.root, "worktree", "add", "--detach", str(p), "HEAD")
        if proc.returncode != 0:
            raise RuntimeError(f"worktree add 失败：{proc.stderr}")
        return p

    def worktree_paths(self) -> set[str]:
        out = _git(self.root, "worktree", "list", "--porcelain").stdout
        return {
            line.split(" ", 1)[1].strip()
            for line in out.splitlines()
            if line.startswith("worktree ")
        }


def _policy(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(POLICY_SRC), "--repo-root", str(repo), *args],
        capture_output=True, text=True, check=False,
    )


def _close(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLOSE_SRC), "--repo-root", str(repo), *args],
        capture_output=True, text=True, check=False,
    )


def _manifest(tmp: Path, tid: str, items: list[dict]) -> Path:
    p = tmp / "confirm.json"
    p.write_text(json.dumps({"tid": tid, "items": items}, ensure_ascii=False), encoding="utf-8")
    return p


def _archive(path: Path, lines: int = 1) -> Path:
    ad = path.parent / (path.name + "-archive")
    ad.mkdir(parents=True, exist_ok=True)
    (ad / "status.txt").write_text("M README.md\n" * lines, encoding="utf-8")
    (ad / "diff.patch").write_text("diff --git a/README.md b/README.md\n", encoding="utf-8")
    (ad / "head.txt").write_text("0" * 40 + "\n", encoding="utf-8")
    return ad


class PlanAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = _TempRepo()
        self.addCleanup(self.env.cleanup)

    def test_plan_valid_tid_returns_dot_worktrees_path(self):
        proc = _policy(self.env.root, "plan", "--tid", "DS-DEV-730")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), ".worktrees/DS-DEV-730")

    def test_R1_plan_rejects_empty_foo_numeric_and_bare_prefix(self):
        for bad in ("", "foo", "123", "DS-DEV"):
            proc = _policy(self.env.root, "plan", "--tid", bad)
            self.assertNotEqual(proc.returncode, 0, f"应拒绝 {bad!r}")
            self.assertEqual(proc.stdout.strip(), "", f"拒绝时不得输出合法路径：{bad!r}")

    def test_audit_marks_compliant_data_sibling_tmp_and_dirty_counts(self):
        compliant = self.env.add_worktree(".worktrees/DS-DEV-100")
        data_wt = self.env.add_worktree("data/dev362-wt")
        (data_wt / "README.md").write_text("dirty\n", encoding="utf-8")
        # 项目同级 + 位于 /tmp（tempdir 本身在 /tmp 下）且含扁平单号 dsdev726
        sibling = self.env.add_worktree(self.env.tmp / "repo-wt-dsdev726")
        (sibling / "README.md").write_text("dirty2\n", encoding="utf-8")
        proc = _policy(self.env.root, "audit", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["main_count"], 1)
        self.assertEqual(data["non_main_count"], 3)
        by_path = {Path(e["path"]).resolve(): e for e in data["entries"]}
        c = by_path[compliant.resolve()]
        self.assertTrue(c["compliant"])
        self.assertTrue(c["contains_tid"])
        self.assertEqual(c["tid_hint"], "DS-DEV-100")
        self.assertFalse(c["in_data"])
        self.assertFalse(c["sibling"])
        self.assertEqual(c["dirty_count"], 0)
        self.assertEqual(c["violations"], [])
        self.assertIsInstance(c["mtime"], int)
        self.assertGreater(c["mtime"], 0)
        self.assertIsNotNone(c["age_days"])
        d = by_path[data_wt.resolve()]
        self.assertTrue(d["in_data"])
        self.assertFalse(d["compliant"])
        self.assertEqual(d["dirty_count"], 1)
        self.assertIn("under_data", d["violations"])
        self.assertIn("non_compliant_path", d["violations"])
        s = by_path[sibling.resolve()]
        self.assertTrue(s["sibling"])
        self.assertTrue(s["in_tmp"])
        self.assertTrue(s["contains_tid"])
        self.assertEqual(s["tid_hint"], "DS-DEV-726")
        self.assertEqual(s["dirty_count"], 1)
        self.assertIn("project_sibling", s["violations"])
        self.assertIn("tmp_lingering", s["violations"])


class CheckCloseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = _TempRepo()
        self.addCleanup(self.env.cleanup)

    def test_check_close_blocks_existing_then_passes_after_remove_prune(self):
        wt = self.env.add_worktree(".worktrees/DS-DEV-100")
        proc = _policy(self.env.root, "check-close", "--tid", "DS-DEV-100")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(f"git worktree remove {wt}", proc.stdout)
        self.assertIn("git worktree prune", proc.stdout)
        # 清理
        _git(self.env.root, "worktree", "remove", str(wt))
        _git(self.env.root, "worktree", "prune")
        proc2 = _policy(self.env.root, "check-close", "--tid", "DS-DEV-100")
        self.assertEqual(proc2.returncode, 0, proc2.stdout)
        self.assertIn("PASS", proc2.stdout)

    def test_check_close_catches_violation_location(self):
        sib = self.env.add_worktree(self.env.tmp / "repo-wt-dsdev200")
        proc = _policy(self.env.root, "check-close", "--tid", "DS-DEV-200")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(str(sib), proc.stdout)
        self.assertIn("git worktree prune", proc.stdout)

    def test_check_close_catches_tmp_numeric_legacy_name(self):
        wt = self.env.add_worktree(self.env.tmp / "wt729base")
        proc = _policy(self.env.root, "check-close", "--tid", "DS-DEV-729")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(str(wt), proc.stdout)
        self.assertIn("git worktree prune", proc.stdout)


class RemoveGuardsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = _TempRepo()
        self.addCleanup(self.env.cleanup)

    def test_R2_remove_without_confirmed_rejected(self):
        wt = self.env.add_worktree("data/dev362-wt")
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(wt)}])
        proc = _policy(self.env.root, "remove", "--path", "data/dev362-wt",
                       "--tid", "DS-DEV-730", "--confirm-file", str(mf))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(str(wt), self.env.worktree_paths())

    def test_R2_remove_not_in_confirm_list_rejected(self):
        wt = self.env.add_worktree("data/dev362-wt")
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": "data/other-wt"}])
        proc = _policy(self.env.root, "remove", "--path", "data/dev362-wt",
                       "--tid", "DS-DEV-730", "--confirmed", "--confirm-file", str(mf))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(str(wt), self.env.worktree_paths())

    def test_R3_remove_main_repo_rejected(self):
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(self.env.root)}])
        proc = _policy(self.env.root, "remove", "--path", str(self.env.root),
                       "--tid", "DS-DEV-730", "--confirmed", "--confirm-file", str(mf))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(self.env.root.is_dir())
        self.assertIn(str(self.env.root.resolve()), {str(Path(p).resolve()) for p in self.env.worktree_paths()})

    def test_R3_remove_retained_other_ticket_worktree_rejected(self):
        wt = self.env.add_worktree(".worktrees/DS-DEV-726.3")
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(wt)}])
        proc = _policy(self.env.root, "remove", "--path", str(wt),
                       "--tid", "DS-DEV-730", "--confirmed", "--confirm-file", str(mf))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(str(wt), self.env.worktree_paths())

    def test_R5_dirty_unarchived_force_remove_rejected(self):
        wt = self.env.add_worktree("data/dirty-wt")
        (wt / "README.md").write_text("dirty\n", encoding="utf-8")
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(wt)}])
        proc = _policy(self.env.root, "remove", "--path", str(wt),
                       "--tid", "DS-DEV-730", "--confirmed", "--force",
                       "--confirm-file", str(mf))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("归档", proc.stdout)
        self.assertIn(str(wt), self.env.worktree_paths())

    def test_R5_dirty_with_archive_and_force_removed_with_prune_and_diff(self):
        wt = self.env.add_worktree("data/dirty-wt")
        (wt / "README.md").write_text("dirty\n", encoding="utf-8")
        ad = _archive(wt)
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(wt), "archive_dir": str(ad)}])
        proc = _policy(self.env.root, "remove", "--path", str(wt),
                       "--tid", "DS-DEV-730", "--confirmed", "--force",
                       "--confirm-file", str(mf))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("before=", proc.stdout)
        self.assertIn("after=", proc.stdout)
        self.assertIn("removed=", proc.stdout)
        self.assertNotIn(str(wt), self.env.worktree_paths())
        self.assertNotIn(str(wt), _git(self.env.root, "worktree", "list", "--porcelain").stdout)

    def test_clean_remove_succeeds_with_confirmed_manifest(self):
        wt = self.env.add_worktree("data/clean-wt")
        mf = _manifest(self.env.tmp, "DS-DEV-730", [{"path": str(wt)}])
        proc = _policy(self.env.root, "remove", "--path", str(wt),
                       "--tid", "DS-DEV-730", "--confirmed", "--confirm-file", str(mf))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn(str(wt), self.env.worktree_paths())


class CloseReleaseWorktreeCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = _TempRepo()
        self.addCleanup(self.env.cleanup)

    def test_R4_close_release_blocks_then_passes(self):
        wt = self.env.add_worktree(".worktrees/DS-DEV-999")
        proc = _close(self.env.root, "--worktree-check", "DS-DEV-999")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(f"git worktree remove {wt}", proc.stdout)
        self.assertIn("git worktree prune", proc.stdout)
        _git(self.env.root, "worktree", "remove", str(wt))
        _git(self.env.root, "worktree", "prune")
        proc2 = _close(self.env.root, "--worktree-check", "DS-DEV-999")
        self.assertEqual(proc2.returncode, 0, proc2.stdout)
        self.assertIn("PASS", proc2.stdout)

    def test_close_release_default_includes_worktree_check_with_id(self):
        # --id 指向无交付件的单号：仍须输出 worktree 区块并因缺交付件 + 有 worktree 双向阻断
        self.env.add_worktree(".worktrees/DS-DEV-998")
        proc = _close(self.env.root, "--id", "DS-DEV-998")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("worktree 结案清理核查", proc.stdout)
        self.assertIn("git worktree remove", proc.stdout)


if __name__ == "__main__":
    unittest.main()
