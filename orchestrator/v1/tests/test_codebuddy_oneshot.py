#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_codebuddy_oneshot.py —— DS-DEV-727 CodeBuddy 一次性投递通道

覆盖（与 tests/test_zcode_oneshot.py 同口径，适配器换 CodeBuddy）：
  A. 适配器语义：detached spawn（argv 含 -p/--session-id，无 --resume）、
     进程存活守卫（skipped_duplicate 不重复 spawn）、DONE 判据（receipts + sessions 双路径）、
     死进程重投、二进制缺失（retryable=False 链式降级）、墙钟护栏（超时 killpg + 重投计 n）、
     session-id 合法性（反例 3：非字母/数字开头拒绝）、probe。
  A8. spawned_at 按 UTC 解析回归（PM-1463 教训：time.mktime 会算早 8h 误触发墙钟）。
  B. wakeup 消费：skipped_duplicate 记事件、delivered 计 n、completed 不记 n。

与 test_zcode_oneshot 同款隔离（safeio.V1_ROOT 指临时目录、不触真 CLI，
假 CLI 记录 argv 到 FT_ONESHOT_FAKE_LOG）。

运行：cd /home/super/workbuddy/fusion-trade/orchestrator/v1 && python3 -m unittest tests.test_codebuddy_oneshot -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import safeio
from adapters.codebuddy_oneshot import (
    ADAPTER_CLASS, CodebuddyOneshotAdapter, _log_path, _oneshot_dir, _state_path,
    _valid_session_id, oneshot_pid_alive, oneshot_state)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_wakeup import WakeupSandbox  # noqa: E402

FAKE_CLI = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FT_ONESHOT_FAKE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
"""

FAKE_CLI_SLEEP = """#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ["FT_ONESHOT_FAKE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
time.sleep(30)
"""


def _fake_script(root: Path, body: str) -> list[str]:
    p = root / "fake_codebuddy.py"
    p.write_text(body, encoding="utf-8")
    os.chmod(p, 0o755)
    return ["/usr/bin/env", "python3", str(p)]


def _read_argv_log(logp: Path) -> list[list[str]]:
    """假 CLI 按 JSON 行记录 argv（prompt 含换行，不能按行数计）。"""
    if not logp.is_file():
        return []
    out: list[list[str]] = []
    for ln in logp.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            v = json.loads(ln)
        except ValueError:
            continue
        if isinstance(v, list):
            out.append(v)
    return out


class OneshotSandbox(WakeupSandbox):
    """WakeupSandbox + 假 CodeBuddy CLI 日志路径。"""

    def fake(self, body: str = FAKE_CLI, **kw) -> tuple[list[str], Path]:
        cmd = _fake_script(self.root, body)
        logp = self.root / "fake_argv.log"
        env = dict(os.environ, FT_ONESHOT_FAKE_LOG=str(logp))
        self._env_patch = mock.patch.dict(os.environ, env, clear=False)
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)
        return cmd, logp

    def adapter(self, cmd: list[str] | None = None, **kw) -> CodebuddyOneshotAdapter:
        return ADAPTER_CLASS(command=cmd if cmd is not None else self._cmd, **kw)

    def setUp(self):
        super().setUp()
        self._cmd, self._argv_log = self.fake()
        (self.root / "state" / "receipts").mkdir(parents=True, exist_ok=True)

    # ---- 断言辅助 ----
    def argv(self) -> list[list[str]]:
        return _read_argv_log(self._argv_log)

    def wait_argv(self, timeout: float = 3.0) -> list[list[str]]:
        """spawn 是 detached，假 CLI 写日志异步；轮询等待至少一条 argv。"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            rows = _read_argv_log(self._argv_log)
            if rows:
                return rows
            time.sleep(0.05)
        return _read_argv_log(self._argv_log)

    def _write_state_pid(self, tid: str, stage: str, pid: int, *,
                         spawned_at: str | None = None) -> None:
        d = _oneshot_dir()
        d.mkdir(parents=True, exist_ok=True)
        _state_path(tid, stage).write_text(json.dumps({
            "pid": pid, "role": "qa", "task_id": tid, "stage": stage,
            "attempt": 1,
            "spawned_at": spawned_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "session_id": f"{tid}-1",
            "log": str(_log_path(tid, stage)), "mode": "oneshot",
        }, ensure_ascii=False), encoding="utf-8")


class TestAdapter(OneshotSandbox):

    def test_t1_detached_spawn(self):
        r = self.adapter().deliver("qa", "DS-TEST-1", "虚拟团队/流转/派单-X.md", "check")
        self.assertTrue(r.ok)
        self.assertEqual(r.turn_state, "accepted")
        self.assertFalse(r.skipped_duplicate)
        st = oneshot_state("DS-TEST-1", "check")
        self.assertIsNotNone(st)
        self.assertGreater(int(st["pid"]), 0)
        self.assertTrue(st.get("log"))
        # argv：-p + 位置 prompt + -y + --model + --session-id；无 --resume
        argv = self.wait_argv()[0]
        self.assertIn("-p", argv)
        self.assertIn("-y", argv)
        self.assertIn("--model", argv)
        self.assertIn("custom-local:never-stuck", argv)
        self.assertIn("--session-id", argv)
        self.assertNotIn("--resume", argv)
        # prompt 为位置参数，紧跟 -p
        pi = argv.index("-p")
        self.assertIn("DS-TEST-1", argv[pi + 1])
        self.assertIn("check", argv[pi + 1])
        # session-id 形如 <单号>-<attempt>
        sid = argv[argv.index("--session-id") + 1]
        self.assertEqual(sid, "DS-TEST-1-1")

    def test_t2_alive_guard_no_respawn(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self._write_state_pid("DS-TEST-2", "check", sleeper.pid)
        r = self.adapter().deliver("qa", "DS-TEST-2", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertTrue(r.skipped_duplicate)
        self.assertEqual(r.turn_state, "pending")
        self.assertIn("仍在跑", r.detail)
        self.assertEqual(self.argv(), [])  # 零 spawn

    def test_t3_done_receipts(self):
        (self.root / "state" / "receipts" / "DONE_DS-TEST-3.md").write_text(
            "---\ntask_id: DS-TEST-3\nstage: check\n---\nx", encoding="utf-8")
        r = self.adapter().deliver("qa", "DS-TEST-3", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertEqual(r.turn_state, "completed")
        self.assertTrue(r.skipped_duplicate)

    def test_t3b_done_in_sessions_role(self):
        d = self.root / "sessions" / "qa"
        d.mkdir(parents=True, exist_ok=True)
        (d / "DONE_qa_DS-TEST-3B.md").write_text(
            "---\ntask_id: DS-TEST-3B\nstage: check\n---\nx", encoding="utf-8")
        r = self.adapter().deliver("qa", "DS-TEST-3B", "p.md", "check")
        self.assertEqual(r.turn_state, "completed")
        self.assertTrue(r.skipped_duplicate)

    def test_t4_dead_pid_respawns(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self._write_state_pid("DS-TEST-4", "check", sleeper.pid)
        sleeper.kill()
        sleeper.wait(timeout=5)
        time.sleep(0.3)
        self.assertFalse(oneshot_pid_alive("DS-TEST-4", "check"))
        r = self.adapter().deliver("qa", "DS-TEST-4", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertFalse(r.skipped_duplicate)
        self.assertEqual(len(self.wait_argv()), 1)

    def test_t5_binary_missing_not_retryable(self):
        ad = ADAPTER_CLASS(binary="/nonexistent/nope", command=None)
        r = ad.deliver("qa", "DS-TEST-5", "p.md", "check")
        self.assertFalse(r.ok)
        self.assertFalse(r.retryable)
        self.assertIsNone(oneshot_state("DS-TEST-5", "check"))

    def test_t5b_literal_binary_authoritative_no_env_fallback(self):
        with mock.patch.dict(os.environ, {"CODEBUDDY_BIN": sys.executable}):
            ad = ADAPTER_CLASS(binary="/nonexistent/nope", command=None)
            r = ad.deliver("qa", "DS-TEST-5B", "p.md", "check")
            self.assertFalse(r.ok)
            self.assertFalse(r.retryable)
            self.assertIsNone(oneshot_state("DS-TEST-5B", "check"))
            ph = ADAPTER_CLASS(binary="${CODEBUDDY_BIN}", command=None)
            self.assertEqual(ph._resolve_binary(), sys.executable)

    def test_t6_wallclock_kill_respawn(self):
        sleeper = subprocess.Popen(["sleep", "60"])
        self.addCleanup(sleeper.kill)
        ad = self.adapter(max_runtime_s=1.0)
        # 预置：存活 pid + 陈旧 spawned_at（远超墙钟）
        self._write_state_pid("DS-TEST-6", "check", sleeper.pid,
                              spawned_at="2020-01-01T00:00:00Z")
        self.assertTrue(oneshot_pid_alive("DS-TEST-6", "check"))
        r = ad.deliver("qa", "DS-TEST-6", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertFalse(r.skipped_duplicate)  # 重投计 n
        self.assertIn("墙钟", r.detail)
        time.sleep(0.3)
        self.assertFalse(oneshot_pid_alive("DS-TEST-6", "check"))
        self.assertEqual(len(self.wait_argv()), 1)  # 重投 1 次

    def test_t7_session_id_invalid_rejected(self):
        # 反例 3：session-id 须字母/数字开头；单号以连字符开头 → 提交前拒绝，不交 CLI。
        ad = self.adapter()
        r = ad._deliver("qa", "-DS-BAD", "p.md", "check")
        self.assertFalse(r.ok)
        self.assertFalse(r.retryable)
        self.assertIn("session-id 非法", r.detail)
        self.assertEqual(self.argv(), [])

    def test_t8_spawned_at_parsed_as_utc(self):
        # 回归 PM-1463：spawned_at 是 UTC（Z），须按 UTC 解析。用 time.mktime 会在
        # CST 机器上把「刚 spawn」算成 -8h → age≈8h，误触发墙钟重投。这里预置
        # 刚 spawn 的存活进程（age≈0 < 墙钟），期望 skipped_duplicate 不重投。
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._write_state_pid("DS-TEST-8", "check", sleeper.pid, spawned_at=now_utc)
        r = self.adapter().deliver("qa", "DS-TEST-8", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertTrue(r.skipped_duplicate)  # 未超墙钟 → 不重投
        self.assertIn("仍在跑", r.detail)
        self.assertEqual(self.argv(), [])

    def test_t9_probe(self):
        pr = self.adapter().probe("qa")
        self.assertIn(pr.status, ("alive", "needs_attention", "dead", "unknown"))


class TestWakeupConsume(OneshotSandbox):

    def test_w1_skipped_duplicate_event(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self.add_hold("DS-TEST-W1", "await_done")
        self.add_card("DS-TEST-W1", "check")
        self._write_state_pid("DS-TEST-W1", "check", sleeper.pid)
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        events = [r["event"] for r in self.jsonl("state/wakeup.jsonl")]
        self.assertIn("skipped_duplicate", events)
        self.assertNotIn("delivered", events)

    def test_w2_spawn_counts_n(self):
        self.add_hold("DS-TEST-W2", "await_done")
        self.add_card("DS-TEST-W2", "check")
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        events = [r["event"] for r in self.jsonl("state/wakeup.jsonl")]
        self.assertIn("delivered", events)
        self.assertNotIn("skipped_duplicate", events)

    def test_w3_done_receipts_completed_no_n(self):
        self.add_hold("DS-TEST-W3", "await_done")
        self.add_card("DS-TEST-W3", "check")
        (self.root / "state" / "receipts" / "DONE_DS-TEST-W3.md").write_text(
            "---\ntask_id: DS-TEST-W3\nstage: check\n---\nx", encoding="utf-8")
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        events = [r["event"] for r in self.jsonl("state/wakeup.jsonl")]
        self.assertIn("completed", events)
        self.assertNotIn("delivered", events)


if __name__ == "__main__":
    import unittest
    unittest.main()