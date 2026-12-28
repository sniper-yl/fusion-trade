#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev721_seal_fail_note.py —— DS-DEV-721 seal 失败原因回传票面单测

覆盖派单 §二 T21-1..T21-4：
  T21-1 seal 失败时 claimed 票 front-matter 累加 seal_fail_count、写 last_seal_fail（≤200 字符），stderr 提示「已回传票面」
  T21-2 seal 通过时归零（seal_fail_count=0、last_seal_fail=""），DONE 照常写
  T21-3 票不存在/不可写时不抛异常，只记 seal_fail_note_skip，seal 仍按原逻辑 return 1
  T21-4 连续 3 次失败 → 补齐后 seal 通过 → 字段归零（沙箱全链）
"""

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent

sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402

MTIME = "1735296000"
SIZE = "1"
MD5 = "0123456789abcdef0123456789abcdef"


def _delivery_text(tid: str) -> str:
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


def _make_queue(tmp: Path) -> qt.Queue:
    q = qt.Queue(tmp)
    for d in (q.outbox, q.pm_inbox, q.bad, q.claimed, q.log):
        d.mkdir(parents=True, exist_ok=True)
    return q


def _make_repo(tmp: Path) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "base.txt").write_text("old\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "base.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
         "commit", "-q", "-m", "init"],
        check=True,
    )
    return repo


def _write_ticket(q: qt.Queue, tid: str, role: str = "dev",
                  stage: str = "dev", attempt: int = 1) -> Path:
    p = q.claimed_role(role) / f"{tid}.{attempt}.md"
    qt.write_ticket(
        p,
        qt.make_ticket_fm(tid, role, stage, "P1", attempt, pointer="x", by="PM"),
        f"# 待办：{tid}（{role}，第 {attempt} 次）\n",
    )
    return p


def _write_complete_delivery(q: qt.Queue, tid: str, repo: Path,
                             attempt: int = 1) -> Path:
    out = q.outbox / f"{tid}.{attempt}"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"交付-{tid}-测试.md").write_text(_delivery_text(tid), encoding="utf-8")
    (out / f"证据-E1-{tid}.txt").write_text("evidence " + "x" * 210, encoding="utf-8")
    (out / f"证据-E2-{tid}.txt").write_text("evidence " + "y" * 210, encoding="utf-8")
    (out / f"证据-E3-{tid}.txt").write_text("evidence " + "z" * 210, encoding="utf-8")
    (out / f"证据-E4-{tid}.txt").write_text("evidence " + "w" * 210, encoding="utf-8")
    (out / f"证据-E5-{tid}.txt").write_text("evidence " + "v" * 210, encoding="utf-8")
    (out / f"patch-{tid}-测试.patch").write_text(
        "diff --git a/base.txt b/base.txt\n"
        "--- a/base.txt\n+++ b/base.txt\n"
        "@@ -1 +1 @@\n-old\n+ok\n",
        encoding="utf-8",
    )
    return out


def _seal(qroot: Path, tid: str, repo: Path, role: str = "dev"):
    args = argparse.Namespace(
        queue_root=str(qroot), tid=tid, role=role, stage=None,
        repo_root=str(repo), baseline=None
    )
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = qt.cmd_seal(args)
    return rc, err.getvalue()


class TestSealFailNote(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev721_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.qroot = self.tmp / "queue"
        self.q = _make_queue(self.qroot)
        self.repo = _make_repo(self.tmp)
        self.tid = "DS-DEV-995"
        self.ticket = _write_ticket(self.q, self.tid)

    def _log_events(self, kind: str) -> list[dict]:
        events = []
        for p in self.q.log.glob("*.jsonl"):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("kind") == kind:
                        events.append(rec)
        return events

    def _ticket_fm(self) -> dict[str, str]:
        fm, _ = qt.split_frontmatter(self.ticket.read_text(encoding="utf-8"))
        return fm

    def test_t21_1_and_t21_4_three_fails_then_pass(self):
        # 三次不同的失败组合，逐次累加并回传票面
        for step in range(1, 4):
            if step >= 2:
                out = self.q.outbox / f"{self.tid}.1"
                out.mkdir(parents=True, exist_ok=True)
                (out / f"交付-{self.tid}-测试.md").write_text("short", encoding="utf-8")
            rc, err = _seal(self.qroot, self.tid, self.repo)
            self.assertEqual(rc, 1)
            self.assertIn("已回传票面", err)
            fm = self._ticket_fm()
            self.assertEqual(fm.get("seal_fail_count"), str(step))
            self.assertLessEqual(len(fm.get("last_seal_fail", "")), 200)
            if step == 1:
                self.assertIn("交付目录存在", fm["last_seal_fail"])
        self.assertEqual(len(self._log_events("seal_fail")), 3)
        self.assertIn("; ", self._ticket_fm()["last_seal_fail"])
        self.assertIn("交付文件存在>200B", self._ticket_fm()["last_seal_fail"])

        # 补齐交付件 → seal 通过 → 字段归零，DONE 照常写
        _write_complete_delivery(self.q, self.tid, self.repo)
        rc, err = _seal(self.qroot, self.tid, self.repo)
        self.assertEqual(rc, 0, err)
        fm = self._ticket_fm()
        self.assertEqual(fm.get("seal_fail_count"), "0")
        self.assertEqual(fm.get("last_seal_fail"), "")
        done = self.repo / "orchestrator" / "v1" / "sessions" / "dev" / f"DONE_{self.tid}.md"
        self.assertTrue(done.is_file())
        done.unlink(missing_ok=True)

    def test_t21_1_truncates_long_note(self):
        fm, body = qt.split_frontmatter(self.ticket.read_text(encoding="utf-8"))
        fm["seal_fail_count"] = "0"
        qt.write_ticket(self.ticket, fm, body)
        long_items = [f"检查项{i:02d}-" + "x" * 40 for i in range(10)]
        self.assertTrue(qt._note_seal_fail_on_ticket(self.ticket, long_items))
        note = self._ticket_fm()["last_seal_fail"]
        self.assertEqual(len(note), 200)

    def test_t21_3_missing_ticket_best_effort(self):
        # 模拟 find_claimed 到写回票面之间票被并发移走
        orig = qt.find_claimed
        def _vanish(q, tid):
            hits = orig(q, tid)
            self.ticket.unlink()
            return hits
        with mock.patch.object(qt, "find_claimed", side_effect=_vanish):
            rc, err = _seal(self.qroot, self.tid, self.repo)
        self.assertEqual(rc, 1)
        self.assertNotIn("已回传票面", err)
        self.assertEqual(len(self._log_events("seal_fail_note_skip")), 1)

    def test_t21_3_unwritable_ticket_best_effort(self):
        if os.geteuid() == 0:
            self.skipTest("root 不受 chmod 只读限制")
        self.ticket.chmod(0o444)
        rc, err = _seal(self.qroot, self.tid, self.repo)
        self.assertEqual(rc, 1)
        self.assertNotIn("已回传票面", err)
        self.assertEqual(len(self._log_events("seal_fail_note_skip")), 1)

    def test_t21_2_no_prior_fail_leaves_ticket_untouched(self):
        _write_complete_delivery(self.q, self.tid, self.repo)
        before = self.ticket.read_text(encoding="utf-8")
        rc, err = _seal(self.qroot, self.tid, self.repo)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.ticket.read_text(encoding="utf-8"), before)
        done = self.repo / "orchestrator" / "v1" / "sessions" / "dev" / f"DONE_{self.tid}.md"
        self.assertTrue(done.is_file())
        done.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
