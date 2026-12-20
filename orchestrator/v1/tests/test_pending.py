#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_pending.py —— 手工投递登记通道（DS-DEV-345 §一.3）

覆盖派单 §三-A P1~P7：
  P1  无 PENDING → 投 PENDING + pending_manual 事件（rc=3 hold，不伪造 DONE）
  P2  PENDING 已存在 → 幂等，只记 pending_manual 事件
  P3  DONE 已存在 → rc=0 放行（卡片可进下一轮 advance）
  P4  DONE 不存在 → rc=3（hold await_done），不伪造完成
  P5  阶段参数校验（无效值被 argparse 拒绝）
  P6  台账零写入（真实 05-台账.md md5 前后一致）
  P7  仅 history.jsonl 追加一条 pending_manual，不写索引/流水

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_pending
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import safeio
import orchestrator

REAL_LEDGER = safeio.REPO_ROOT / "虚拟团队" / "05-台账.md"
TID = "DS-DEV-345"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def argparse_ns(**kw):
    """构造 argparse 命名空间（避免在类体内引用后定义的 global）。"""
    class A:
        pass
    a = A()
    for k, v in kw.items():
        setattr(a, k, v)
    return a


class PendingHandoff(unittest.TestCase):
    """P1~P7：手工投递登记通道，不碰权威三件。"""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="v1ut_pending_"))
        self.sessions = self.root / "sessions"
        self.tasks = self.root / "tasks"
        self.state = self.root / "state"
        (self.sessions / "dev").mkdir(parents=True)
        (self.tasks / "check").mkdir(parents=True)
        (self.state).mkdir(parents=True)
        self.pending = self.sessions / "dev" / f"PENDING_{TID}.md"
        self.done = self.sessions / "dev" / f"DONE_{TID}.md"
        self.history = self.state / "history.jsonl"
        self.history.write_text("", encoding="utf-8")
        self.ledger0 = md5(REAL_LEDGER)

        self.patches = [
            mock.patch.object(orchestrator, "SESSIONS", self.sessions),
            mock.patch.object(orchestrator, "TASKS", self.tasks),
            mock.patch.object(orchestrator, "STATE", self.state),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            # cmd_pending 经 safeio.v1_write 写 PENDING，它读 safeio.V1_ROOT
            mock.patch.object(safeio, "V1_ROOT", self.root),
        ]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in reversed(self.patches)])
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def _last_event(self):
        lines = [l for l in self.history.read_text(encoding="utf-8").splitlines() if l.strip()]
        return json.loads(lines[-1]) if lines else None

    def _args(self, stage="dev", note=""):
        return argparse_ns(id=TID, stage=stage, note=note)

    def test_p1_create_pending_and_feed(self):
        self.assertFalse(self.pending.is_file())
        rc = orchestrator.cmd_pending(self._args())
        self.assertEqual(rc, 3)  # DONE 不存在 → hold
        self.assertTrue(self.pending.is_file())
        self.assertIn("task_id: DS-DEV-345", self.pending.read_text(encoding="utf-8"))
        self.assertIn("role: DEV", self.pending.read_text(encoding="utf-8"))
        self.assertFalse(self.done.is_file())
        ev = self._last_event()
        self.assertEqual(ev["event"], "pending_manual")
        self.assertEqual(ev["who"], "manual-pending")

    def test_p2_pending_idempotent(self):
        self.pending.write_text("---\ntask_id: DS-DEV-345\nstage: dev\nrole: DEV\n---\n\n",
                                encoding="utf-8")
        rc = orchestrator.cmd_pending(self._args())
        self.assertEqual(rc, 3)
        self.assertEqual(self.pending.read_text(encoding="utf-8").count("task_id: DS-DEV-345"), 1)
        self.assertEqual(self._last_event()["event"], "pending_manual")

    def test_p3_done_present_rc_zero(self):
        self.done.write_text("---\ntask_id: DS-DEV-345\nrole: DEV\n---\n\n# 交付\n",
                             encoding="utf-8")
        rc = orchestrator.cmd_pending(self._args())
        self.assertEqual(rc, 0)
        self.assertEqual(self._last_event()["event"], "pending_manual")

    def test_p4_no_done_hold_await_done(self):
        rc = orchestrator.cmd_pending(self._args())
        self.assertEqual(rc, 3)

    def test_p5_invalid_stage_rejected(self):
        with mock.patch.object(sys, "argv", ["orchestrator.py", "pending", "--id", TID,
                                             "--stage", "bogus"]):
            with self.assertRaises(SystemExit):
                orchestrator.main()

    def test_p6_ledger_untouched(self):
        orchestrator.cmd_pending(self._args())
        self.assertEqual(md5(REAL_LEDGER), self.ledger0)
        src = (Path(__file__).resolve().parent.parent / "orchestrator.py"
               ).read_text(encoding="utf-8")
        self.assertNotIn("05-台账.md", src)

    def test_p7_only_history_appended(self):
        before = len([l for l in self.history.read_text(encoding="utf-8").splitlines() if l.strip()])
        orchestrator.cmd_pending(self._args())
        after = len([l for l in self.history.read_text(encoding="utf-8").splitlines() if l.strip()])
        self.assertEqual(after, before + 1)
        ev = self._last_event()
        self.assertEqual(ev["event"], "pending_manual")
        self.assertEqual(ev["stage"], "dev")


if __name__ == "__main__":
    unittest.main()
