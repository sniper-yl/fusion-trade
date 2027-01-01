#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev748_qa_timeout_alignment.py —— DS-DEV-748 qa 超时与心跳窗口对齐 7200

覆盖派单 §三 判据 A1–A3 与 R1：
  A1 三处 qa 超时（queue_monitor / task_progress / codebuddy_resident）与双处
     HEARTBEAT_TTL_S（queue_monitor / queue_ticket）同为 7200。
  A2 真实投递/唤醒路径：`_codebuddy_spawn(role="qa")` 与 `wake_resident(role="qa")`
     默认墙钟 7200；`FT_QUEUE_ROLE_TIMEOUT_S` 覆盖仍优先。
  A3 心跳窗口边界：租约有效 + 心跳年龄 3700s 判活；年龄 TTL+60 判死；
     租约过期 + 心跳新鲜仍判死。
  R1 其它角色取值、LEASE_HOURS=2.0、oneshot DEFAULT_MAX_RUNTIME_S=7200.0 不动。

全部用临时沙箱 + mock Popen（不真实 spawn、零生产写入）。
运行：cd orchestrator/v1 && ../../.venv/bin/python -m pytest tests/test_dev748_qa_timeout_alignment.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if str(ROOT / "orchestrator" / "v1") not in sys.path:
    sys.path.insert(0, str(ROOT / "orchestrator" / "v1"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402
import task_progress as tp  # noqa: E402
from adapters import codebuddy_oneshot as co  # noqa: E402
from adapters import codebuddy_resident as cr  # noqa: E402


class _FakeProc:
    def __init__(self, argv, **_kw):
        self.argv = list(argv)
        self.pid = 424242


class Dev748QaTimeoutAlignmentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev748_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    # ---------------- A1 常量对齐 ----------------
    def test_a1_qa_timeout_and_heartbeat_ttl_aligned(self):
        self.assertEqual(qm.ROLE_TIMEOUT["qa"], 7200)
        self.assertEqual(tp.LOCAL_ROLE_TIMEOUT["qa"], 7200)
        self.assertEqual(cr.ROLE_TIMEOUT["qa"], 7200)
        self.assertEqual(qm.HEARTBEAT_TTL_S, 7200)
        self.assertEqual(qt.HEARTBEAT_TTL_S, 7200)

    # ---------------- R1 其它角色/租约不受波及 ----------------
    def test_r1_other_roles_and_lease_untouched(self):
        for tbl in (qm.ROLE_TIMEOUT, cr.ROLE_TIMEOUT):
            self.assertEqual(tbl["dev"], 7200)
            self.assertEqual(tbl["de"], 7200)
            self.assertEqual(tbl["ar"], 1800)
            self.assertEqual(tbl["pm"], 3600)
            self.assertEqual(tbl["guardian"], 3600)
            self.assertEqual(tbl["supervisor"], 3600)
        self.assertEqual(tp.LOCAL_ROLE_TIMEOUT, {"dev": 7200, "qa": 7200, "de": 7200, "ar": 1800})
        self.assertEqual(qt.LEASE_HOURS, 2.0)
        self.assertEqual(co.DEFAULT_MAX_RUNTIME_S, 7200.0)

    # ---------------- A2 CodeBuddy 投递路径墙钟 ----------------
    def test_a2_codebuddy_spawn_qa_wallclock_default_and_override(self):
        fake_cb = self.tmp / "codebuddy"
        fake_cb.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_cb.chmod(0o755)
        q = qt.Queue(self.tmp / "queue")
        q.log.mkdir(parents=True, exist_ok=True)
        repo = self.tmp / "repo"
        (repo / "orchestrator" / "v1" / "config").mkdir(parents=True)
        captured: list[list[str]] = []

        def fake_popen(argv, **_kw):
            captured.append(list(argv))
            return _FakeProc(argv)

        base_env = {
            "CODEBUDDY_BIN": str(fake_cb),
            "FT_CODEBUDDY_STATE_DIR": str(self.tmp / "cb_state"),
            "PATH": os.environ.get("PATH", ""),
        }
        with mock.patch.dict(os.environ, base_env, clear=True), \
                mock.patch("subprocess.Popen", side_effect=fake_popen):
            info = qm._codebuddy_spawn("qa", "恢复", q, repo)
        self.assertTrue(info.get("ok"), info)
        self.assertEqual(captured[-1][captured[-1].index("timeout") + 1], "7200")

        with mock.patch.dict(os.environ, {**base_env, "FT_QUEUE_ROLE_TIMEOUT_S": "777"},
                             clear=True), \
                mock.patch("subprocess.Popen", side_effect=fake_popen):
            info = qm._codebuddy_spawn("qa", "恢复", q, repo)
        self.assertTrue(info.get("ok"), info)
        self.assertEqual(captured[-1][captured[-1].index("timeout") + 1], "777")

    # ---------------- A2 常驻唤醒路径墙钟 ----------------
    def test_a2_wake_resident_qa_wallclock_default_and_override(self):
        captured: list[list[str]] = []

        def fake_popen(argv, **_kw):
            captured.append(list(argv))
            return _FakeProc(argv)

        base_env = {
            "FT_RESIDENT_STATE_DIR": str(self.tmp / "res_state"),
            "FT_AGENTS_RUNTIME": str(self.tmp / "runtime"),
            "FT_RESIDENT_ALLOW_PYTEST_SPAWN": "1",
        }
        with mock.patch.dict(os.environ, base_env, clear=True), \
                mock.patch.object(cr, "_resolve_binary", return_value="/fake/codebuddy"), \
                mock.patch("subprocess.Popen", side_effect=fake_popen):
            res = cr.wake_resident("qa", "hello", self.tmp, log_path=self.tmp / "wake.log")
        self.assertTrue(res.get("ok"), res)
        self.assertEqual(captured[-1][0], "timeout")
        self.assertEqual(captured[-1][1], "7200")

        with mock.patch.dict(os.environ, {**base_env, "FT_QUEUE_ROLE_TIMEOUT_S": "777"},
                             clear=True), \
                mock.patch.object(cr, "_resolve_binary", return_value="/fake/codebuddy"), \
                mock.patch("subprocess.Popen", side_effect=fake_popen):
            res = cr.wake_resident("qa", "hello", self.tmp, log_path=self.tmp / "wake.log")
        self.assertTrue(res.get("ok"), res)
        self.assertEqual(captured[-1][1], "777")

    # ---------------- A3 心跳窗口边界 ----------------
    def test_a3_heartbeat_window_boundaries(self):
        now = time.time()
        future_lease = "2099-01-01T00:00:00+08:00"
        past_lease = "2000-01-01T00:00:00+08:00"
        self.assertTrue(qm._lease_active(future_lease, now - 3700))
        self.assertFalse(qm._lease_active(future_lease, now - (qm.HEARTBEAT_TTL_S + 60)))
        self.assertFalse(qm._lease_active(past_lease, now))

    # ---------------- 3 处过期心跳模拟改 TTL 相对 ----------------
    def test_a3_hardening_stale_heartbeat_mocks_ttl_relative(self):
        p = ROOT / "orchestrator" / "v1" / "tests" / "test_codebuddy_wakeup_hardening.py"
        text = p.read_text(encoding="utf-8")
        self.assertNotIn("time.time() - 3600", text)
        self.assertGreaterEqual(text.count("qm.HEARTBEAT_TTL_S + 60"), 3)


if __name__ == "__main__":
    unittest.main()
