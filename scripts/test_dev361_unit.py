#!/usr/bin/env python3
"""scripts/test_dev361_unit.py —— DS-DEV-361 自流转 v2（常驻轮询唤醒）定向回归

覆盖：
  T1 queue_monitor 去 spawn 改投轮询：无票不投 / 投递成功 poll_sent / 失败 poll_failed 不计 attempt /
     同角色冷却 poll_cooldown / 消息不带单号 / spawn_role 已删除。
  T2 queue_ticket seal → sessions/<role>/DONE_<tid>.md 接缝：stage 取卡（或票）/ status=done。
  T3 advance_cron.sh 无 wakeup 调用 / cron_queue_monitor.sh.example 无 ZCODE_BIN 硬前置。
  T4 agents/*.md（7 份）均含【待办盘】领取条。

全部用临时沙箱（tempfile），真实 tasks/、虚拟团队/流转/、data/ 零写入。
投轮询一律 mock 掉 zcode_app（不拉起真实会话、不连 app-server）。

运行：python3 scripts/test_dev361_unit.py -v
"""
from __future__ import annotations

import importlib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

_SCRIPTS = Path(__file__).resolve().parent
_REPO = _SCRIPTS.parent
sys.path.insert(0, str(_SCRIPTS))

import queue_ticket as qt  # noqa: E402
import queue_monitor as qm  # noqa: E402


# --------------------------------------------------------------------------- #
# 沙箱辅助
# --------------------------------------------------------------------------- #
class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dev361_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.q = qt.Queue(self.tmp / "q")
        self.q.dirs() if hasattr(self.q, "dirs") else None
        for d in (self.q.inbox, self.q.claimed, self.q.outbox, self.q.bad,
                  self.q.pm_inbox, self.q.log, self.q.state):
            d.mkdir(parents=True, exist_ok=True)

    def _ticket(self, tid, role, stage="dev", attempt=1):
        fm = {"task_id": tid, "tid": tid, "role": role, "stage": stage,
              "attempt": str(attempt), "created_at": qt.now_iso()}
        qt.write_ticket(self.q.inbox / f"{tid}.{attempt}.md", fm, f"# {tid}\n")


# --------------------------------------------------------------------------- #
# T1 · 去 spawn 改投轮询
# --------------------------------------------------------------------------- #
class T1PollTest(_Base):
    def test_spawn_role_removed(self):
        self.assertFalse(hasattr(qm, "spawn_role"), "v2 应删除 spawn_role")

    def test_no_ticket_no_poll(self):
        """无票不打扰：inbox 空 → 不投任何角色。"""
        called = []
        with mock.patch.object(qm, "poll_role", side_effect=lambda *a, **k: called.append(a) or {"ok": True}):
            qm.run_round(self.q.root, spawn=True)
        self.assertEqual(called, [], "无票不应投轮询")

    def test_poll_sent_on_success(self):
        self._ticket("DS-DEV-990", "dev")
        with mock.patch.object(qm, "poll_role",
                               return_value={"role": "dev", "ok": True, "channel": "zcode_app", "detail": ""}):
            summary = qm.run_round(self.q.root, spawn=True)
        self.assertEqual(len(summary["polled"]), 1)
        self.assertFalse(summary["polled"][0].get("failed"))
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_sent", kinds, "投递成功应落 poll_sent")
        self.assertNotIn("delivered", kinds, "v2 不写 delivered")

    def test_poll_failed_keeps_ticket_and_no_cooldown(self):
        self._ticket("DS-DEV-991", "dev")
        with mock.patch.object(qm, "poll_role",
                               return_value={"role": "dev", "ok": False, "channel": "zcode_app", "detail": "host_unavailable"}):
            summary = qm.run_round(self.q.root, spawn=True)
        self.assertTrue(summary["polled"][0].get("failed"))
        # 票仍在 inbox
        self.assertEqual(len(qt.iter_tickets(self.q.inbox)), 1, "失败后票应留在 inbox")
        # 未写冷却 → ledger 无该 role key → 下一轮仍可投
        ledger = qm.load_ledger(self.q)
        self.assertNotIn("poll|dev", ledger, "失败不应写冷却")
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_failed", kinds)

    def test_cooldown_skips_and_logs(self):
        self._ticket("DS-DEV-992", "dev")
        # 预置冷却：最近刚投过
        ledger = {"poll|dev": qt.now_iso()}
        (self.q.state / "spawned.json").write_text(__import__("json").dumps(ledger), encoding="utf-8")
        called = []
        with mock.patch.object(qm, "poll_role", side_effect=lambda *a, **k: called.append(a) or {"ok": True}):
            qm.run_round(self.q.root, spawn=True)
        self.assertEqual(called, [], "冷却内不应再投")
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_cooldown", kinds)

    def test_message_has_no_tid(self):
        import re
        self.assertIsNone(re.search(r"[A-Z]{2,}-[A-Z]{2,}-\d+", qm.MSG_POLL),
                          "模板消息不得带单号")

    def test_poll_cooldown_floor_30min(self):
        self.assertGreaterEqual(qm.POLL_COOLDOWN_DEFAULT, 1800)

    def test_dry_run_no_write(self):
        self._ticket("DS-DEV-993", "dev")
        summary = qm.run_round(self.q.root, spawn=True, dry_run=True)
        self.assertEqual(len(summary["would_poll"]), 1)
        self.assertEqual(summary["polled"], [])
        self.assertEqual(self._log(), [], "dry-run 不写流水")

    def _log(self):
        p = sorted(self.q.log.glob("*.jsonl"))
        out = []
        for f in p:
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    import json as _j
                    out.append(_j.loads(line))
        return out


# --------------------------------------------------------------------------- #
# T2 · seal → advance 接缝
# --------------------------------------------------------------------------- #
class T2SealTest(_Base):
    def test_write_session_done_uses_ticket_stage_when_no_card(self):
        # 无卡片 → 用票上 stage；REPO_ROOT 指向沙箱，不写真实 sessions/
        with mock.patch.object(qt, "REPO_ROOT", self.tmp):
            p = qt._write_session_done("dev", "DS-DEV-995", "check")
            self.assertIsNotNone(p)
            text = Path(p).read_text(encoding="utf-8")
        self.assertIn("task_id: DS-DEV-995", text)
        self.assertIn("role: dev", text)
        self.assertIn("stage: check", text)
        self.assertIn("status: done", text)

    def test_card_stage_reads_tasks_json(self):
        # 在沙箱里造一张 advance 卡片，验证 _card_stage 读得到（路径=<REPO_ROOT>/orchestrator/v1/tasks）
        tdir = self.tmp / "orchestrator" / "v1" / "tasks" / "check"
        tdir.mkdir(parents=True)
        (tdir / "DS-DEV-996.json").write_text('{"state": "check"}', encoding="utf-8")
        with mock.patch.object(qt, "REPO_ROOT", self.tmp):
            self.assertEqual(qt._card_stage("DS-DEV-996"), "check")
            self.assertIsNone(qt._card_stage("DS-NOPE-000"))


# --------------------------------------------------------------------------- #
# T3 · cron 去 wakeup
# --------------------------------------------------------------------------- #
class T3CronTest(unittest.TestCase):
    def test_advance_cron_has_no_wakeup_call(self):
        text = (_REPO / "scripts" / "advance_cron.sh").read_text(encoding="utf-8")
        # 不应再以可执行形式调用 wakeup.py --once
        self.assertNotIn("wakeup.py\" --once", text)
        self.assertNotIn("$WAKEUP_SCRIPT\" --once", text)
        self.assertIn("wakeup", text.lower())  # 注释仍提及（已停用）

    def test_example_no_zcode_bin_hard_requirement(self):
        text = (_REPO / "orchestrator" / "v1" / "config" /
                "cron_queue_monitor.sh.example").read_text(encoding="utf-8")
        self.assertNotIn(': "${ZCODE_BIN:?', text, "v2 不应硬要求 ZCODE_BIN")
        self.assertIn("queue_monitor.py", text)


# --------------------------------------------------------------------------- #
# T4 · agents 领取条
# --------------------------------------------------------------------------- #
class T4AgentsTest(unittest.TestCase):
    ROLES = ("architect", "data-engineer", "developer", "gatekeeper", "pm", "supervisor", "tester")

    def test_all_seven_have_claim_bar(self):
        for n in self.ROLES:
            f = _REPO / "虚拟团队" / "agents" / f"{n}.md"
            self.assertTrue(f.is_file(), f"缺角色文件 {n}")
            self.assertIn("收到【待办盘】消息时", f.read_text(encoding="utf-8"),
                          f"{n}.md 缺【待办盘】领取条")
            self.assertIn("queue_ticket.py claim", f.read_text(encoding="utf-8"),
                          f"{n}.md 领取条未指向 queue_ticket claim")


if __name__ == "__main__":
    unittest.main()
