#!/usr/bin/env python3
"""DS-DEV-738 长单 checkpoint 段回执（沙箱票盘，零真盘写入）。"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))
import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402


class SegmentCheckpoint(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="segment_checkpoint_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.q = qt.Queue(self.tmp / "queue")
        for d in self.q.dirs():
            d.mkdir(parents=True, exist_ok=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        fm = {"tid": "DS-DEV-990", "role": "dev", "stage": "dev",
              "priority": "P1", "attempt": "1", "pointer": "派单.md",
              "claimant": "hand@test",
              "lease_until": "2999-01-01T00:00:00+08:00"}
        self.claim = self.q.claimed_role("dev") / "DS-DEV-990.1.md"
        qt.write_ticket(self.claim, fm, "# 待办\n")

    def seal_segment(self, seg):
        args = SimpleNamespace(queue_root=str(self.q.root), tid="DS-DEV-990",
                               role=None, stage=None, repo_root=str(self.repo),
                               baseline=None, segment=seg)
        return qt.cmd_seal(args)

    def test_segment_seal_does_not_advance_whole_ticket(self):
        self.assertEqual(self.seal_segment("1/3"), 0)
        outbox = self.q.outbox / "DS-DEV-990.1"
        self.assertTrue((outbox / "DONE_DS-DEV-990.p1.md").exists())
        self.assertFalse((outbox / "DONE_DS-DEV-990.md").exists())
        sess = self.repo / "orchestrator/v1/sessions/dev"
        self.assertTrue((sess / "DONE_DS-DEV-990.p1.md").exists())
        self.assertFalse((sess / "DONE_DS-DEV-990.md").exists())
        self.assertTrue(self.claim.exists())  # claimed 保留，未完成段不丢
        fm, _ = qt.split_frontmatter(
            (outbox / "DONE_DS-DEV-990.p1.md").read_text("utf-8"))
        self.assertEqual((fm["status"], fm["segment"]), ("partial", "1/3"))
        # 监控只给续跑提示，不路由整单
        out = qm.route_round(self.q, self.repo, None, False)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["segment_only"] and out[0]["resume"] == 1)
        self.assertFalse((self.q.pm_inbox / "DS-DEV-990.md").exists())
        self.assertFalse((self.q.bad / "DS-DEV-990.1.md").exists())

    def test_resume_pointer_claim_and_status(self):
        self.seal_segment("1/3")
        self.seal_segment("2/3")
        seg = qt.segment_resume(self.q, "DS-DEV-990", attempt=1, role="dev",
                                repo_root=self.repo)
        self.assertEqual((seg["resume"], seg["next_segment"]), (2, 3))
        # 票回 inbox 后 claim 输出 resume: 2
        fm, body = qt.split_frontmatter(self.claim.read_text("utf-8"))
        for k in ("claimant", "lease_until"):
            fm.pop(k, None)
        qt.write_ticket(self.q.inbox / "DS-DEV-990.1.md", fm, body)
        self.claim.unlink()
        args = SimpleNamespace(queue_root=str(self.q.root), role="dev",
                               claimant="hand@test", lease_hours=2.0,
                               repo_root=str(self.repo), json=True)
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(qt.cmd_claim(args), 0)
        rec = json.loads(buf.getvalue())
        self.assertEqual((rec["resume"], rec["next_segment"]), (2, 3))
        # status --json 带 resume
        args = SimpleNamespace(queue_root=str(self.q.root),
                               repo_root=str(self.repo), json=True)
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(qt.cmd_status(args), 0)
        rows = json.loads(buf.getvalue())["tickets"]
        claimed = [r for r in rows if r["zone"] == "claimed/dev"]
        self.assertEqual(claimed[0]["resume"], 2)

    def test_resume_gap_does_not_skip_unfinished_segment(self):
        self.seal_segment("1/3")
        self.seal_segment("3/3")  # 缺 p2
        seg = qt.segment_resume(self.q, "DS-DEV-990", attempt=1, role="dev",
                                repo_root=self.repo)
        self.assertEqual(seg["resume"], 1)  # 不跳段丢 p2
        self.assertEqual(seg["segments"], [1, 3])

    def test_reseal_same_segment_idempotent(self):
        self.seal_segment("1/3")
        self.seal_segment("1/3")
        seg = qt.segment_resume(self.q, "DS-DEV-990", attempt=1, role="dev",
                                repo_root=self.repo)
        self.assertEqual(seg["segments"], [1])
        arch = list((self.q.state / "archive" / "DS-DEV-990.1").glob("*.p1.md"))
        self.assertGreaterEqual(len(arch), 1)  # 旧段回执归档保留审计

    def test_no_segment_resume_zero(self):
        seg = qt.segment_resume(self.q, "DS-DEV-990", attempt=1, role="dev",
                                repo_root=self.repo)
        self.assertEqual(seg["resume"], 0)


if __name__ == "__main__":
    unittest.main()
