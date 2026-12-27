#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev720_pm_inbox_archive.py —— DS-DEV-720 pm_inbox 受理后归档

覆盖派单 §二 T20-1..T20-3：
  T20-1 受理即归档：route_round accepted 后 pm_inbox/<tid>.md 不再在顶层，
        移入 pm_inbox/_accepted/<tid>.md（移不删）；pm_pending 只计未受理的。
  T20-2 幂等：同一 attempt 重复 route 不重复移动、不报错、不丢票；
        _accepted/ 已有同名文件时以最新 attempt 覆盖并落 route_archive 日志。
  T20-3 不回归：iter_tickets(pm_inbox) 不把 _accepted/ 子目录当票。

被测改动点（scripts/queue_monitor.py）：
  - `_archive_pm_inbox(q, tid, attempt)`：顶层摘要 → `_accepted/`，落 route_archive；
  - `_routed_attempt_any(q, tid)`：幂等判定先读顶层、再读归档；
  - `_sweep_accepted_pm_inbox(q, accepted)`：_log 已落 accepted 的历史摘要清扫；
  - route_round：accepted 即归档；rejected 同步归档旧摘要；dry_run 只读不动。

运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev720_pm_inbox_archive.py -v
"""
from __future__ import annotations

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
import queue_monitor  # noqa: E402
import queue_ticket as qt  # noqa: E402

_OK = [{"item": "mock", "ok": True, "detail": "mocked"}]
_FAIL = [{"item": "mock", "ok": False, "detail": "mocked-fail"}]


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


def _write_summary(q: qt.Queue, tid: str, attempt: int) -> Path:
    q.pm_inbox.mkdir(parents=True, exist_ok=True)
    p = q.pm_inbox / f"{tid}.md"
    p.write_text(
        f"# 待验收摘要 · {tid}\n\n- 单号：{tid}\n- stage：check（attempt={attempt}）\n",
        encoding="utf-8",
    )
    return p


def _write_accepted_log(q: qt.Queue, tid: str) -> None:
    qt.log_line(q, "accepted", tid=tid, role="dev", attempt=1)


def _route_archive_events(q: qt.Queue) -> list[dict]:
    out: list[dict] = []
    if not q.log.is_dir():
        return out
    for f in sorted(q.log.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("kind") == "route_archive":
                out.append(rec)
    return out


class PMInboxArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev720_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.q = qt.Queue(self.tmp)
        for d in (self.q.outbox, self.q.pm_inbox, self.q.bad, self.q.claimed):
            d.mkdir(parents=True, exist_ok=True)

    def _route(self, results: list[dict] | None = None, dry_run: bool = False):
        with mock.patch.object(qt, "check_delivery",
                               return_value=results if results is not None else _OK):
            return queue_monitor.route_round(self.q, self.tmp, None, dry_run)

    # T20-1 ---------------------------------------------------------------- #
    def test_fresh_route_archives_summary(self):
        _write_done(self.q.outbox / "DS-DEV-980.1", "DS-DEV-980", 1)
        out = self._route()
        self.assertEqual(len(out), 1)
        self.assertFalse((self.q.pm_inbox / "DS-DEV-980.md").exists())
        archived = self.q.pm_inbox / "_accepted" / "DS-DEV-980.md"
        self.assertTrue(archived.is_file())
        self.assertIn("attempt=1", archived.read_text(encoding="utf-8"))
        self.assertEqual(out[0]["archived"], str(archived))
        # 幂等判定能从归档读到 attempt
        self.assertEqual(queue_monitor._routed_attempt_any(self.q, "DS-DEV-980"), 1)
        # route_archive 留痕
        events = _route_archive_events(self.q)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["tid"], "DS-DEV-980")
        self.assertEqual(events[0]["attempt"], 1)
        self.assertTrue(events[0]["dst"].endswith("_accepted/DS-DEV-980.md"))

    def test_sweep_archives_preexisting_accepted_summary(self):
        # 历史摘要（已受理但没赶上归档）在下一拍 route_round 被清扫
        _write_summary(self.q, "DS-DEV-981", 1)
        _write_accepted_log(self.q, "DS-DEV-981")
        self._route()
        self.assertFalse((self.q.pm_inbox / "DS-DEV-981.md").exists())
        self.assertTrue((self.q.pm_inbox / "_accepted" / "DS-DEV-981.md").is_file())
        self.assertEqual(len(_route_archive_events(self.q)), 1)

    def test_dry_run_does_not_move(self):
        _write_summary(self.q, "DS-DEV-982", 1)
        _write_accepted_log(self.q, "DS-DEV-982")
        self._route(dry_run=True)
        self.assertTrue((self.q.pm_inbox / "DS-DEV-982.md").exists())
        self.assertFalse((self.q.pm_inbox / "_accepted" / "DS-DEV-982.md").exists())

    # T20-2 ---------------------------------------------------------------- #
    def test_repeated_route_does_not_move_twice(self):
        _write_done(self.q.outbox / "DS-DEV-983.1", "DS-DEV-983", 1)
        first = self._route()
        self.assertEqual(len(first), 1)
        archived = self.q.pm_inbox / "_accepted" / "DS-DEV-983.md"
        before = archived.read_text(encoding="utf-8")
        # 同一 attempt 再跑：幂等跳过，不重复移动、不报错
        second = self._route()
        self.assertEqual(second, [])
        self.assertTrue(archived.is_file())
        self.assertEqual(archived.read_text(encoding="utf-8"), before)
        self.assertEqual(len(_route_archive_events(self.q)), 1)

    def test_newer_attempt_overwrites_archive(self):
        _write_done(self.q.outbox / "DS-DEV-984.1", "DS-DEV-984", 1)
        self._route()
        archived = self.q.pm_inbox / "_accepted" / "DS-DEV-984.md"
        self.assertIn("attempt=1", archived.read_text(encoding="utf-8"))
        # 返工 attempt=2：重新路由并覆盖归档（以最新为准）
        _write_done(self.q.outbox / "DS-DEV-984.2", "DS-DEV-984", 2)
        out = self._route()
        self.assertEqual(len(out), 1)
        self.assertIn("attempt=2", archived.read_text(encoding="utf-8"))
        self.assertFalse((self.q.pm_inbox / "DS-DEV-984.md").exists())
        self.assertEqual(len(_route_archive_events(self.q)), 2)

    def test_rejected_route_archives_existing_summary(self):
        # 旧 attempt 已受理、新 attempt 退件 → 旧摘要同步归档
        _write_summary(self.q, "DS-DEV-985", 1)
        _write_done(self.q.outbox / "DS-DEV-985.2", "DS-DEV-985", 2)
        out = self._route(results=_FAIL)
        self.assertEqual(len(out), 1)
        self.assertFalse((self.q.pm_inbox / "DS-DEV-985.md").exists())
        self.assertTrue((self.q.pm_inbox / "_accepted" / "DS-DEV-985.md").is_file())
        self.assertTrue((self.q.bad / "DS-DEV-985.2.md").is_file())

    # T20-3 ---------------------------------------------------------------- #
    def test_iter_tickets_ignores_accepted_subdir(self):
        _write_done(self.q.outbox / "DS-DEV-986.1", "DS-DEV-986", 1)
        self._route()
        self.assertFalse((self.q.pm_inbox / "DS-DEV-986.md").exists())
        self.assertTrue((self.q.pm_inbox / "_accepted" / "DS-DEV-986.md").is_file())
        self.assertEqual(qt.iter_tickets(self.q.pm_inbox), [])


if __name__ == "__main__":
    unittest.main()
