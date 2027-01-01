#!/usr/bin/env python3
"""常驻会话+自动唤醒+防重复出票（2027-01-01）定向单测。

覆盖：
  1. model_resolve.role_model 按角色解析不串模型，qa 行为不变（until 当日/次日）。
  2. codebuddy_resident：固定 sid --resume、bootstrap 前置角色文件、
     pid 存活不重 spawn、轮换阈值换 sid 并记 rotated_from。
  3. queue_monitor 指纹闸：同指纹冷却内不唤醒、累计 3 次停唤醒；
     遗留单超期扫描（期限字段 / mtime+默认天数）。
  4. ticket_bridge：已 accepted (tid,attempt) 不重派，reconcile 不出新 attempt。

运行：cd orchestrator/v1 && .venv/bin/python -m pytest tests/test_resident_dispatch.py -v
全部临时目录 + 假 CLI，不触真会话/真票盘。
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
REPO = BASE.parents[1]
TZ = ZoneInfo("Asia/Shanghai")

from adapters import codebuddy_resident as cr  # noqa: E402
from adapters.model_resolve import qa_model, role_model  # noqa: E402
import ticket_bridge  # noqa: E402

FAKE = """#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ["FT_RESIDENT_FAKE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
time.sleep(float(os.environ.get("FT_RESIDENT_FAKE_SLEEP", "0")))
"""


def load_queue_monitor():
    spec = importlib.util.spec_from_file_location(
        "queue_monitor_resident_test", REPO / "scripts/queue_monitor.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TempRepo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="resident_ut_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "orchestrator/v1/config").mkdir(parents=True)
        (self.root / "orchestrator/v1/state").mkdir(parents=True)
        (self.root / "config").mkdir(parents=True)
        (self.root / "config/resident_dispatch.yaml").write_text(
            "enabled: true\ngray_roles: [pm, dev, qa, de, ar, guardian, supervisor]\n"
            "max_wakes_per_fingerprint: 3\ncooldown_s: 1800\n"
            "rotate_after_age_days: 7\nrotate_after_wakes: 50\n", encoding="utf-8")
        env = {
            "FT_RESIDENT_STATE_DIR": str(self.root / "orchestrator/v1/state/resident"),
            "FT_AGENTS_RUNTIME": str(self.root / "orchestrator/v1/state/agents_runtime.json"),
            "FT_RESIDENT_FAKE_LOG": str(self.root / "fake.log"),
        }
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        fake = self.root / "fake.py"
        fake.write_text(FAKE, encoding="utf-8")
        self.command = [sys.executable, str(fake)]

    def write_agents(self, qa_model_name="qa-model", dev_model_name="dev-model"):
        (self.root / "orchestrator/v1/config/agents.yaml").write_text(
            "roles:\n"
            f"  qa:\n    adapters:\n      - {{type: codebuddy_resident, model: {qa_model_name}, "
            "model_until: \"2027-01-15\", model_after: after-model}\n"
            f"  dev:\n    adapters:\n      - {{type: codebuddy_resident, model: {dev_model_name}, "
            "model_until: \"2027-01-15\", model_after: after-model}\n",
            encoding="utf-8")

    def argv_log(self):
        p = self.root / "fake.log"
        if not p.is_file():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]


class TestRoleModel(TempRepo):
    def test_per_role_no_cross_and_qa_unchanged(self):
        self.write_agents()
        on = datetime(2027, 1, 15, 23, 0, tzinfo=TZ)
        after = datetime(2027, 1, 16, 0, 1, tzinfo=TZ)
        self.assertEqual(role_model(self.root, "qa", on), "qa-model")
        self.assertEqual(role_model(self.root, "dev", on), "dev-model")
        self.assertEqual(qa_model(self.root, on), "qa-model")
        self.assertEqual(qa_model(self.root, after), "after-model")
        self.assertEqual(role_model(self.root, "pm", on), "custom-local:never-stuck")


class TestResidentWake(TempRepo):
    def test_bootstrap_resume_and_pid_alive_no_respawn(self):
        self.write_agents()
        with mock.patch.dict(os.environ, {"FT_RESIDENT_FAKE_SLEEP": "5"}):
            info = cr.wake_resident("dev", "只回复已就绪", self.root, command=self.command)
            self.assertTrue(info["ok"], info)
            self.assertEqual(info["session_id"], "ft-dev-resident-20270101")
            time.sleep(0.5)
            again = cr.wake_resident("dev", "再唤醒", self.root, command=self.command)
            self.assertTrue(again["skipped_duplicate"], again)
        argv = self.argv_log()
        self.assertEqual(len(argv), 1, argv)
        self.assertIn("--resume", argv[0])
        self.assertIn("ft-dev-resident-20270101", argv[0])
        self.assertIn("--resume-create-missing", argv[0])
        self.assertIn("dev-model", argv[0])
        msg = argv[0][argv[0].index("-p") + 1]
        self.assertIn("虚拟团队/agents/developer.md", msg)
        st = cr.read_state(self.root, "dev")
        self.assertTrue(st["bootstrapped"])
        self.assertEqual(st["wake_count"], 1)

    def test_rotation_after_wakes(self):
        self.write_agents()
        (self.root / "config/resident_dispatch.yaml").write_text(
            "enabled: true\ngray_roles: [qa]\nrotate_after_wakes: 1\n"
            "rotate_after_age_days: 365\n", encoding="utf-8")
        cr.write_state(self.root, "qa", {
            "role": "qa", "session_id": "ft-qa-resident-20270101", "pid": 999999,
            "bootstrapped": True, "wake_count": 1,
            "created_at": datetime.now(TZ).isoformat(timespec="seconds")})
        info = cr.wake_resident("qa", "hi", self.root, command=self.command)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["rotated_from"], "ft-qa-resident-20270101")
        self.assertNotEqual(info["session_id"], "ft-qa-resident-20270101")
        self.assertEqual(cr.resident_sid(self.root, "qa"), info["session_id"])
        self.assertEqual(cr.read_state(self.root, "qa")["rotated_from"],
                         "ft-qa-resident-20270101")


class TestWakeGateAndLegacy(TempRepo):
    def test_fingerprint_gate_cooldown_and_max(self):
        qm = load_queue_monitor()
        q = SimpleNamespace(state=self.root / "_state", root=self.root)
        cfg = {"max_wakes_per_fingerprint": 3, "cooldown_s": 1800}
        now = datetime.now(TZ)
        fp = qm._fingerprint(["DS-QA-386.1"])
        self.assertTrue(qm.check_wake_gate(q, "qa", fp, now, cfg)[0])
        qm.record_wake_gate(q, "qa", fp, now, cfg)
        allow, reason, _ = qm.check_wake_gate(q, "qa", fp, now + timedelta(minutes=4), cfg)
        self.assertFalse(allow)
        self.assertEqual(reason, "cooldown")
        for i in (31, 62):
            qm.record_wake_gate(q, "qa", fp, now + timedelta(minutes=i), cfg)
        allow, reason, count = qm.check_wake_gate(q, "qa", fp, now + timedelta(hours=3), cfg)
        self.assertFalse(allow)
        self.assertEqual((reason, count), ("max_wakes", 3))
        # 指纹变化自动重置
        self.assertTrue(qm.check_wake_gate(q, "qa", qm._fingerprint(["DS-QA-387.1"]),
                                           now, cfg)[0])

    def test_legacy_overdue(self):
        qm = load_queue_monitor()
        legacy = self.root / "legacy"
        legacy.mkdir()
        (legacy / "old.md").write_text("# 遗留单\n期限：2026-12-20\n", encoding="utf-8")
        (legacy / "fresh.md").write_text("# 遗留单\n期限：2999-01-01\n", encoding="utf-8")
        q = SimpleNamespace(state=self.root / "_state", root=self.root)
        with mock.patch.dict(os.environ, {"FT_LEGACY_DIR": str(legacy)}):
            overdue, total = qm.legacy_overdue(q, datetime.now(TZ))
        self.assertEqual(total, 2)
        self.assertEqual([x["name"] for x in overdue], ["old.md"])


class TestAcceptedNoReissue(TempRepo):
    def setUp(self):
        super().setUp()
        self.qroot = self.root / "_queue"
        for rel in ("inbox", "outbox", "bad", "pm_inbox/_accepted", "_state/void",
                    "claimed/dev", "claimed/qa", "claimed/de", "claimed/ar"):
            (self.qroot / rel).mkdir(parents=True)
        out = self.qroot / "outbox/DS-DEV-963.1"
        out.mkdir(parents=True)
        (out / ".accepted_manifest.json").write_text("{}", encoding="utf-8")
        (out / "DONE_DS-DEV-963.md").write_text("done\n", encoding="utf-8")

    def test_ensure_same_attempt_blocked(self):
        res = ticket_bridge.ensure_ticket(
            self.qroot, tid="DS-DEV-963", role="dev", stage="dev", attempt=1,
            pointer="x.md")
        self.assertEqual(res["status"], "accepted_no_reissue")
        self.assertEqual(list((self.qroot / "inbox").glob("*.md")), [])
        rec = json.loads((self.qroot / "_state/auto_issue_idempotency.json")
                         .read_text(encoding="utf-8"))
        self.assertIn("DS-DEV-963|dev|1", rec)

    def test_reconcile_no_new_attempt_after_accepted(self):
        task = {"task_id": "DS-DEV-963", "state": "dev", "role": "DEV"}
        res = ticket_bridge.reconcile(
            self.qroot, task, "dev", role="dev", pointer="x.md",
            fixture=False, done_landed=False, blocked=False)
        self.assertFalse(res["issued"])
        self.assertEqual(res["status"], "accepted_no_reissue")
        self.assertEqual(list((self.qroot / "inbox").glob("*.md")), [])


if __name__ == "__main__":
    unittest.main()
