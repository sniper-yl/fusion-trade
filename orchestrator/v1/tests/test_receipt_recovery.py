# -*- coding: utf-8 -*-
"""DS-DEV-735 C1/D1 单测：C-6 rejected_no_artifact 回执条件恢复 + C4/D5 多候选取件。

全部在临时 V1 沙箱内运行，实盘 tasks/state/sessions/flow 零触碰；
恢复路径必须仍过 C-6（交付件在场），不改写回执字节，不跳过 front-matter/mtime 校验。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import orchestrator
import safeio
import state_map as sm
import three_read
import v1bridge

TID = "DS-QA-371"
DELIVERY = "# 复核报告：DS-QA-371\n\n" + ("证据正文 " * 60) + "\n"


class RecoverySandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_735_rec_")
        self.root = Path(self._tmp.name)
        for rel in ("state/hold", "state/done_inbox", "state/receipts",
                    "tasks/check", "tasks/rejected", "tasks/pm-review",
                    "sessions/qa", "sessions/dev", "虚拟团队/流转"):
            (self.root / rel).mkdir(parents=True, exist_ok=True)
        self.flow = self.root / "虚拟团队" / "流转"
        patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(orchestrator, "FLOW_DIR", self.flow),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def card(self, tid: str = TID, state: str = "check", role: str = "QA") -> dict:
        return {"task_id": tid, "index_row": 371, "role": role, "line": "DS",
                "title": "夹具", "state": state, "history": [],
                "pending_at": {state: 1700000000.0},
                "flow_override": str(self.flow)}

    def reject_no_artifact(self, *, fm_role: str = "qa", fm_stage: str = "check",
                           fm_task_id: str = TID) -> tuple[dict, bytes, float]:
        done = self.root / "sessions" / "qa" / f"DONE_{TID}.md"
        text = (f"---\ntask_id: {fm_task_id}\nrole: {fm_role}\nstage: {fm_stage}\n"
                "status: done\n---\n# DONE 测试\n")
        done.write_text(text, encoding="utf-8")
        os.utime(done, (1700000010, 1700000010))  # 晚于 pending_at=1700000000
        task = self.card()
        verdict, info = v1bridge.collect(task)
        assert verdict == "rejected_no_artifact", (verdict, info)
        arch = self.root / info["archived"]
        return task, arch.read_bytes(), arch.stat().st_mtime

    def run_advance(self, task: dict) -> tuple[int, str]:
        with mock.patch.object(sm, "selfcheck", return_value=[]), \
             mock.patch.object(three_read, "check", return_value={
                 "ok": True, "reasons": [], "warnings": [],
                 "snapshot": {"index": {"status_word": "已派发"}},
                 "checked_at": "2026-12-30T00:00:00Z"}), \
             mock.patch.object(orchestrator, "iter_tasks", return_value=[task]), \
             mock.patch.object(orchestrator.ticket_bridge, "resolve_queue_root", return_value=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = orchestrator.cmd_advance(argparse.Namespace(only=TID, queue_root=None))
            return rc, out.getvalue()


class TestReceiptRecovery(RecoverySandbox):
    def test_c1_recover_when_deliverable_arrives_keeps_bytes_and_c6(self):
        """C1：交付件就位后下次 advance 自动恢复归档回执，仍过 C-6 与正常校验，字节不变。"""
        task, orig_bytes, orig_mtime = self.reject_no_artifact()
        (self.flow / f"复核报告-{TID}-R11.md").write_text(DELIVERY, encoding="utf-8")
        rc, out = self.run_advance(task)
        self.assertIn(f"♻ {TID}: 回执恢复（原拒收 at=", out)
        self.assertIn("交付件已就位", out)
        self.assertIn("DONE 校验通过", out)
        hist = [json.loads(x) for x in (self.root / "state" / "history.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertTrue(any(h.get("event") == "receipt_recovered" and h.get("task") == TID for h in hist))
        # 正常归档到 state/receipts，且逐字节等于原回执；mtime 未被骨架改写
        archived = list((self.root / "state" / "receipts").glob(f"DONE_{TID}*"))
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].read_bytes(), orig_bytes)
        self.assertEqual(archived[0].stat().st_mtime, orig_mtime)
        self.assertTrue((self.root / "tasks" / "pm-review" / f"{TID}.json").is_file())

    def test_r1_no_relaxation_without_deliverable(self):
        """R1/C1 反例：交付件仍缺失/≤200B → 不恢复，仍 rejected_no_artifact。"""
        task, orig_bytes, _ = self.reject_no_artifact()
        (self.flow / f"复核报告-{TID}-小.md").write_text("太短", encoding="utf-8")
        self.assertIsNone(v1bridge.try_recover_receipt(task)[0])
        rc, out = self.run_advance(task)
        self.assertNotIn("回执恢复", out)
        self.assertEqual((self.root / "tasks" / "rejected" / f"DONE_{TID}.md").read_bytes(), orig_bytes)
        self.assertFalse((self.root / "sessions" / "qa" / f"DONE_{TID}.md").exists())

    def test_r4_front_matter_mismatch_blocks_recovery(self):
        """R4：归档回执 front-matter role/stage/task_id 与卡不符 → 不恢复。"""
        for kw, val in (("role", "dev"), ("stage", "dev"), ("task_id", "DS-QA-999")):
            with self.subTest(kw=kw):
                self._tmp.cleanup()
                self.setUp()
                task, _orig_bytes, _ = self.reject_no_artifact()
                arch = self.root / "tasks" / "rejected" / f"DONE_{TID}.md"
                txt = arch.read_text(encoding="utf-8")
                txt = txt.replace(f"{kw}: { {'role': 'qa', 'stage': 'check', 'task_id': TID}[kw] }",
                                  f"{kw}: {val}")
                arch.write_text(txt, encoding="utf-8")
                bad_bytes = arch.read_bytes()
                (self.flow / f"复核报告-{TID}-R11.md").write_text(DELIVERY, encoding="utf-8")
                self.assertIsNone(v1bridge.try_recover_receipt(task)[0])
                rc, out = self.run_advance(task)
                self.assertNotIn("回执恢复", out)
                self.assertEqual(arch.read_bytes(), bad_bytes)


class TestDeliverableMultiCandidate(RecoverySandbox):
    """C4/D5：同单多交付候选打印全部文件名并按 mtime 最新取件，不删除任何件。"""

    def test_prints_all_candidates_and_picks_latest_mtime(self):
        d1 = self.flow / f"交付-{TID}-A原件.md"
        d2 = self.flow / f"交付-{TID}-B补正件.md"
        d1.write_text(DELIVERY, encoding="utf-8")
        d2.write_text(DELIVERY, encoding="utf-8")
        os.utime(d1, (1700000000, 1700000000))
        os.utime(d2, (1700000100, 1700000100))  # 文件名排序更前，但 mtime 更新
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            got = orchestrator.find_deliverable({"flow_override": str(self.flow)}, TID, "DEV")
        self.assertEqual(got, d2)
        self.assertIn(d1.name, out.getvalue())
        self.assertIn(d2.name, out.getvalue())
        self.assertIn("按 mtime 最新取件", out.getvalue())
        self.assertTrue(d1.is_file() and d2.is_file())
