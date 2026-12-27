#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev717_repo_root_done.py —— DS-DEV-717 repo_root 透传单测

覆盖派单 §二 T17-1..T17-3：
  T17-1 monitor 透传：route_round(queue_root, repo_root=X) accepted → X 树 sessions DONE 落盘，
        主仓（REPO_ROOT）同名路径未被写
  T17-2 seal 透传：seal --repo-root X → 写 X 树；--repo-root 缺省 → 回落 REPO_ROOT（现状）
  T17-3 不回归：由 test_dev716_seam_gates.py 在证据命令中回归（本文件不重复）

全部用临时沙箱（tempfile）；把 qt.REPO_ROOT monkeypatch 到"主仓"沙箱 M，
repo_root 参数给另一个"目标树"沙箱 X，断言只写 X 不写 M。
运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev717_repo_root_done.py -v
"""
from __future__ import annotations

import argparse
import os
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
import queue_monitor as qm  # noqa: E402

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


def _write_done(outbox_dir: Path, tid: str, role: str = "qa",
                stage: str = "check", attempt: int = 1) -> None:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    (outbox_dir / f"DONE_{tid}.md").write_text(
        f"---\ntask_id: {tid}\ntid: {tid}\nrole: {role}\nstage: {stage}\n"
        f"attempt: {attempt}\nstatus: done\n---\n# DONE · {tid}\n",
        encoding="utf-8",
    )
    (outbox_dir / f"交付-{tid}-测试.md").write_text(
        _delivery_text(tid), encoding="utf-8"
    )
    (outbox_dir / f"patch-{tid}-测试.patch").write_text(
        "diff --git a/x b/x\n--- a/x\n+++ b/x\n", encoding="utf-8"
    )


def _done_path(root: Path, role: str, tid: str) -> Path:
    return root / "orchestrator" / "v1" / "sessions" / role / f"DONE_{tid}.md"


class TestMonitorRepoRootPassThrough(unittest.TestCase):
    """T17-1：route_round 把 repo_root 透传到 session DONE 落点。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev717_m_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # M = 模拟主仓（REPO_ROOT 指向它）；X = 目标树（repo_root 参数）
        self.main = self.tmp / "main"
        self.target = self.tmp / "target"
        self.main.mkdir()
        self.target.mkdir()
        self.qroot = self.tmp / "queue"
        self.q = _make_queue(self.qroot)

    def _route(self):
        p = mock.patch.object(qt, "REPO_ROOT", self.main)
        p.start()
        self.addCleanup(p.stop)
        return qm.route_round(self.q, self.target, None, False)

    def test_accepted_writes_target_not_main(self):
        tid = "DS-DEV-997"
        _write_done(self.q.outbox / f"{tid}.1", tid)
        with mock.patch.object(qt, "check_delivery", return_value=_OK):
            recs = self._route()
        rec = [r for r in recs if r.get("tid") == tid][0]
        self.assertTrue(rec.get("ok"), f"route 未通过：{rec}")
        # 目标树落盘
        self.assertTrue(_done_path(self.target, "qa", tid).is_file(),
                        "X 树 sessions DONE 未写")
        # 主仓同名路径未被写
        self.assertFalse(_done_path(self.main, "qa", tid).exists(),
                         "主仓 sessions DONE 被误写（repo_root 未透传）")

    def test_existing_target_done_not_overwritten(self):
        tid = "DS-DEV-996"
        _write_done(self.q.outbox / f"{tid}.1", tid)
        pre = _done_path(self.target, "qa", tid)
        pre.parent.mkdir(parents=True, exist_ok=True)
        pre.write_text("---\ncreated_at: KEEP\n---\n# keep\n", encoding="utf-8")
        old = pre.stat().st_mtime
        with mock.patch.object(qt, "check_delivery", return_value=_OK):
            self._route()
        self.assertEqual(pre.read_text(encoding="utf-8"),
                         "---\ncreated_at: KEEP\n---\n# keep\n")
        self.assertEqual(pre.stat().st_mtime, old)
        self.assertFalse(_done_path(self.main, "qa", tid).exists())


class TestSealRepoRootPassThrough(unittest.TestCase):
    """T17-2：seal 把 --repo-root 透传到 session DONE 落点。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev717_s_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.main = self.tmp / "main"
        self.target = self.tmp / "target"
        self.main.mkdir()
        self.target.mkdir()
        self.qroot = self.tmp / "queue"
        self.q = _make_queue(self.qroot)
        self.tid = "DS-DEV-995"
        qt.write_ticket(
            self.q.claimed_role("qa") / f"{self.tid}.1.md",
            qt.make_ticket_fm(self.tid, "qa", "check", "P1", 1, pointer="x",
                              by="PM"),
            f"# 待办：{self.tid}\n",
        )
        _write_done(self.q.outbox / f"{self.tid}.1", self.tid)

    def _seal(self, repo_root: str | None) -> int:
        args = argparse.Namespace(
            queue_root=str(self.qroot), tid=self.tid, role=None, stage=None,
            repo_root=repo_root, baseline=None,
        )
        with mock.patch.object(qt, "check_delivery", return_value=_OK), \
                mock.patch.object(qt, "_card_stage", return_value=None):
            return qt.cmd_seal(args)

    def test_seal_with_repo_root_writes_target_only(self):
        with mock.patch.object(qt, "REPO_ROOT", self.main):
            self.assertEqual(self._seal(str(self.target)), 0)
        self.assertTrue(_done_path(self.target, "qa", self.tid).is_file())
        self.assertFalse(_done_path(self.main, "qa", self.tid).exists())

    def test_seal_without_repo_root_falls_back_to_repo_root(self):
        with mock.patch.object(qt, "REPO_ROOT", self.main):
            self.assertEqual(self._seal(None), 0)
        self.assertTrue(_done_path(self.main, "qa", self.tid).is_file(),
                        "缺省 --repo-root 未回落 REPO_ROOT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
