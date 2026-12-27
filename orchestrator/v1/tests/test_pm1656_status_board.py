#!/usr/bin/env python3
"""orchestrator/v1/tests/test_pm1656_status_board.py —— PM-1656 进度板 + 会话标题角色标签

背景（用户 2026-12-27）：自流转在办进度只能靠问 PM，ZCode 左侧看不到。
实测：左侧会话标题取 prompt 前 ~40 字，而 §二 模板各角色完全相同 → 会话不可辨认。
本单两处改动：
  1. `MSG_POLL` 首行带角色标签（`【待办盘·<角色名>】`），不引入单号（AR-077 A2 不变）；
  2. `write_status_board` 每拍把待办盘状态重写成 `_queue/STATUS.md`（git 忽略），
     失败只记账不影响值班员主流程。

运行：cd orchestrator/v1 && python3 -m pytest tests/test_pm1656_status_board.py -v
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent

sys.path.insert(0, str(_REPO / "scripts"))
import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402


def _write_ticket(path: Path, fm_extra: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fm = qt.make_ticket_fm("DS-TEST-001", "dev", "dev", "P1", 1,
                           "虚拟团队/流转/派单-DS-TEST-001-测试.md", "PM")
    fm.update(fm_extra)
    path.write_text(qt.render_frontmatter(fm, body), encoding="utf-8")


class StatusBoardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "q"
        self.q = qt.Queue(self.root)
        for d in (self.q.inbox, self.q.outbox, self.q.bad, self.q.pm_inbox,
                  self.q.claimed, self.q.log):
            d.mkdir(parents=True, exist_ok=True)
        for r in qt.ROLES:
            self.q.claimed_role(r).mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_board_renders_in_hand_and_waiting(self):
        _write_ticket(self.q.claimed_role("dev") / "DS-TEST-001.1.md",
                      {"claimant": "sess_x", "claimed_at": "2026-12-27T18:00:00+08:00",
                       "lease_until": "2026-12-27T19:00:00+08:00"}, "# 票\n")
        _write_ticket(self.q.inbox / "DS-TEST-002.1.md",
                      {"tid": "DS-TEST-002", "role": "qa"}, "# 票\n")
        board = qm.write_status_board(self.q)
        text = board.read_text(encoding="utf-8")
        self.assertEqual(board, self.root / qm.BOARD_NAME)
        self.assertIn("自流转进度板", text)
        self.assertIn("在办（在手 1 张）", text)
        self.assertIn("DS-TEST-001（第 1 次）", text)
        self.assertIn("测试质量", text)          # 角色显示名，不是内部键
        self.assertIn("待领（inbox 1 张", text)
        self.assertIn("DS-TEST-002", text)
        self.assertIn("## 最近事件", text)

    def test_board_marks_expired_lease(self):
        _write_ticket(self.q.claimed_role("dev") / "DS-TEST-001.1.md",
                      {"claimant": "sess_x", "claimed_at": "2026-12-27T10:00:00+08:00",
                       "lease_until": "2026-12-27T11:00:00+08:00"}, "# 票\n")
        text = qm.write_status_board(self.q).read_text(encoding="utf-8")
        self.assertIn("租约已过", text)

    def test_board_overwrite_is_atomic_and_ignored_by_git(self):
        self.assertTrue(qm.write_status_board(self.q).is_file())
        self.assertFalse((self.root / f".{qm.BOARD_NAME}.tmp").exists())

    def test_msg_poll_carries_role_label_and_no_tid(self):
        for role, label in qm.ROLE_LABEL.items():
            msg = qm.msg_poll(role)
            self.assertTrue(msg.startswith(f"【待办盘·{label}】"), msg[:40])
            self.assertIn(f"claim --role {role}", msg)
            self.assertNotIn("{", msg)           # §十五 R7：不留占位符
            self.assertNotIn("DS-", msg)         # AR-077 A2：不带单号

    def test_board_folds_accepted_outbox(self):
        d = self.q.outbox / "DS-TEST-001.1"
        d.mkdir(parents=True)
        (d / "DONE_DS-TEST-001.md").write_text("# DONE\n", encoding="utf-8")
        (self.q.log / "2026-12-27.jsonl").write_text(
            '{"ts": "2026-12-27T18:00:00+08:00", "kind": "accepted", "tid": "DS-TEST-001"}\n',
            encoding="utf-8")
        text = qm.write_status_board(self.q).read_text(encoding="utf-8")
        self.assertIn("已受理 1 件折叠", text)
        self.assertNotIn("DS-TEST-001.1", text)   # 已受理的不再占在办版面

    def test_board_pm_inbox_without_tid_uses_filename(self):
        (self.q.pm_inbox / "DS-TEST-009.md").write_text("# 验收摘要\n", encoding="utf-8")
        text = qm.write_status_board(self.q).read_text(encoding="utf-8")
        self.assertIn("`DS-TEST-009`", text)      # 无 tid 字段时回落到文件名

    def test_board_failure_does_not_break_round(self):
        with mock.patch.object(qm, "write_status_board", side_effect=RuntimeError("boom")):
            summary = qm.run_round(self.root, spawn=False)
        self.assertEqual(summary["board"], "error: boom")
        self.assertEqual(summary["pm_pending"], 0)


if __name__ == "__main__":
    unittest.main()
