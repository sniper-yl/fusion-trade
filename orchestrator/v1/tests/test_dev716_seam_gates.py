#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev716_seam_gates.py —— DS-DEV-716 A/B 接缝单测

覆盖派单 §一/§二 T16-1..T16-3：
  A check_delivery 全部通过 → outbox/.accepted_manifest.json（交付件+patch 的 size/MD5/mtime）
  B route_round accepted → sessions/<role>/DONE_<tid>.md 缺失时补写；已存在不覆盖

全部用临时沙箱（tempfile）；`_write_session_done` 的仓库根 monkeypatch 到沙箱，
不写真实 orchestrator/v1/sessions。
运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev716_seam_gates.py -v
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

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent

sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402
import queue_monitor  # noqa: E402

MTIME = "1735296000"
SIZE = "1"
MD5 = "0123456789abcdef0123456789abcdef"
_OK = [{"item": "mock", "ok": True, "detail": "mocked"}]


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
    for d in (q.outbox, q.pm_inbox, q.bad, q.claimed):
        d.mkdir(parents=True, exist_ok=True)
    return q


def _write_done(outbox_dir: Path, tid: str, attempt: int, stage: str = "check") -> None:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    (outbox_dir / f"DONE_{tid}.md").write_text(
        f"---\ntask_id: {tid}\ntid: {tid}\nrole: dev\nstage: {stage}\n"
        f"attempt: {attempt}\nstatus: done\n---\n# DONE · {tid}\n",
        encoding="utf-8",
    )
    (outbox_dir / f"交付-{tid}-测试.md").write_text(
        f"# 交付：{tid} · 测试\n\n结论：交付完成\n", encoding="utf-8"
    )
    (outbox_dir / f"patch-{tid}-测试.patch").write_text(
        "diff --git a/x b/x\n--- a/x\n+++ b/x\n", encoding="utf-8"
    )


class TestAcceptedManifest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev716_a_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.q = _make_queue(self.tmp)
        self.outbox = self.q.outbox / "DS-DEV-991.1"
        self.outbox.mkdir(parents=True)
        self.doc = self.outbox / "交付-DS-DEV-991-开发.md"
        self.doc.write_text(_delivery_text("DS-DEV-991"), encoding="utf-8")
        self.patch = self.outbox / "patch-DS-DEV-991-1.patch"
        self.patch.write_text("diff --git a/x b/x\n", encoding="utf-8")

    def _check(self):
        with mock.patch.object(qt, "_check_patch", return_value=(True, "stub")):
            return qt.check_delivery(self.tmp, "DS-DEV-991", "dev", 1, "check",
                                     require_receipt=False)

    def test_manifest_written_with_real_meta(self):
        results = self._check()
        self.assertTrue(all(r["ok"] for r in results), results)
        man = self.outbox / ".accepted_manifest.json"
        self.assertTrue(man.exists())
        data = json.loads(man.read_text(encoding="utf-8"))
        by_name = {m["name"]: m for m in data}
        self.assertEqual(set(by_name), {self.doc.name, self.patch.name})
        for f in (self.doc, self.patch):
            b = f.read_bytes()
            self.assertEqual(by_name[f.name]["size"], len(b))
            self.assertEqual(by_name[f.name]["MD5"], hashlib.md5(b).hexdigest())
            self.assertEqual(by_name[f.name]["mtime"], int(f.stat().st_mtime))

    def test_manifest_excludes_unrelated_and_itself(self):
        (self.outbox / "notes.txt").write_text("x", encoding="utf-8")
        (self.outbox / "DONE_DS-DEV-991.md").write_text(
            "---\ntask_id: DS-DEV-991\nstage: check\nstatus: done\n---\n",
            encoding="utf-8")
        self._check()
        data = json.loads((self.outbox / ".accepted_manifest.json").read_text("utf-8"))
        names = {m["name"] for m in data}
        self.assertNotIn("notes.txt", names)
        self.assertNotIn("DONE_DS-DEV-991.md", names)
        self.assertNotIn(".accepted_manifest.json", names)

    def test_manifest_idempotent(self):
        self._check()
        first = (self.outbox / ".accepted_manifest.json").read_text(encoding="utf-8")
        self._check()
        second = (self.outbox / ".accepted_manifest.json").read_text(encoding="utf-8")
        self.assertEqual(first, second)

    def test_manifest_write_failure_marks_item(self):
        with mock.patch.object(qt.tempfile, "NamedTemporaryFile",
                               side_effect=OSError("disk full")):
            results = self._check()
        item = [r for r in results if r["item"] == "accepted_manifest"]
        self.assertEqual(len(item), 1)
        self.assertFalse(item[0]["ok"])
        self.assertIn("disk full", item[0]["detail"])


class TestAcceptedSessionDone(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev716_b_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.q = _make_queue(self.tmp)
        self.session_done = (self.tmp / "orchestrator" / "v1" / "sessions"
                             / "dev" / "DONE_DS-DEV-992.md")

    def _route(self):
        with mock.patch.object(qt, "check_delivery", return_value=_OK), \
             mock.patch.object(qt, "REPO_ROOT", self.tmp):
            return queue_monitor.route_round(self.q, self.tmp, None, False)

    def test_accepted_writes_session_done_when_missing(self):
        _write_done(self.q.outbox / "DS-DEV-992.1", "DS-DEV-992", 1, stage="check")
        out = self._route()
        self.assertTrue([o for o in out if o["tid"] == "DS-DEV-992"][0]["ok"])
        self.assertTrue(self.session_done.exists())
        text = self.session_done.read_text(encoding="utf-8")
        self.assertIn("stage: check", text)
        self.assertIn("status: done", text)

    def test_existing_session_done_not_overwritten(self):
        _write_done(self.q.outbox / "DS-DEV-992.1", "DS-DEV-992", 1)
        self.session_done.parent.mkdir(parents=True, exist_ok=True)
        self.session_done.write_text("SENTINEL", encoding="utf-8")
        self._route()
        self.assertEqual(self.session_done.read_text(encoding="utf-8"), "SENTINEL")

    def test_missing_stage_skips_session_done(self):
        _write_done(self.q.outbox / "DS-DEV-992.1", "DS-DEV-992", 1)
        p = self.q.outbox / "DS-DEV-992.1" / "DONE_DS-DEV-992.md"
        p.write_text("---\ntask_id: DS-DEV-992\nstage:\nstatus: done\n---\n",
                     encoding="utf-8")
        self._route()
        self.assertFalse(self.session_done.exists())

    def test_write_error_does_not_break_route(self):
        _write_done(self.q.outbox / "DS-DEV-992.1", "DS-DEV-992", 1)
        with mock.patch.object(qt, "_write_session_done", side_effect=OSError("boom")), \
             mock.patch.object(qt, "check_delivery", return_value=_OK), \
             mock.patch.object(qt, "REPO_ROOT", self.tmp):
            out = queue_monitor.route_round(self.q, self.tmp, None, False)
        rec = [o for o in out if o["tid"] == "DS-DEV-992"][0]
        self.assertTrue(rec["ok"])
        self.assertIn("boom", rec.get("session_done_error", ""))


if __name__ == "__main__":
    unittest.main()
