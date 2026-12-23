#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_zcode_oneshot.py —— PM-1463 方案A 一次性（非常驻）投递通道

覆盖：
  A. 适配器语义：detached spawn（argv 无 --resume）、进程存活守卫（skipped_duplicate
     不重复 spawn）、DONE 判据（receipts + sessions/{role} 双路径）、死进程重投、
     二进制缺失（retryable=False 链式降级）、墙钟护栏（超时 killpg + 重投计 n）、probe。
  B. wakeup 消费：skipped_duplicate → 记 skipped_duplicate 事件、**不计 n**（防长任务
     每退避窗重查把 n 推到 max_wakes 假升级）；spawn → 正常 delivered 计 n；
     DONE 在 receipts → completed（既有 343 语义不变）。

沙箱沿用 WakeupSandbox（safeio.V1_ROOT 打补丁，实盘零触碰）；假 CLI 经
`command=` 注入（argv 落 FT_FAKE_LOG），与 test_zcode_adapters 同款隔离。

运行：cd /home/super/workbuddy/fusion-trade/orchestrator/v1 && python3.14 -m unittest tests.test_zcode_oneshot -v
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
from adapters.zcode_oneshot import (
    ADAPTER_CLASS, ZcodeOneshotAdapter, _log_path, _oneshot_dir, _state_path,
    oneshot_pid_alive, oneshot_state)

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
time.sleep(60)
"""


def _fake_script(tmp: Path, body: str) -> list[str]:
    p = tmp / "fake_oneshot_cli.py"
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
            out.append([str(x) for x in v])
    return out


class OneshotSandbox(WakeupSandbox):
    """WakeupSandbox + 假 CLI 日志路径。"""

    def fake(self, body: str = FAKE_CLI, **kw) -> tuple[list[str], Path]:
        cmd = _fake_script(self.root, body)
        logp = self.root / "fake_argv.log"
        env = dict(os.environ, FT_ONESHOT_FAKE_LOG=str(logp))
        self._env_patch = mock.patch.dict(os.environ, env, clear=False)
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)
        return cmd, logp

    def adapter(self, cmd: list[str] | None = None, **kw) -> ZcodeOneshotAdapter:
        return ADAPTER_CLASS(command=cmd if cmd is not None else self._cmd, **kw)

    def setUp(self):
        super().setUp()
        self._cmd, self._argv_log = self.fake()
        (self.root / "state" / "receipts").mkdir(parents=True, exist_ok=True)
        self.add_task = self.add_card


class TestAdapterSpawn(OneshotSandbox):
    def test_t1_spawn_ok_no_resume(self):
        ad = self.adapter()
        r = ad.deliver("qa", "DS-TEST-1", "虚拟团队/流转/派单-X.md", "check")
        self.assertTrue(r.ok)
        self.assertEqual(r.turn_state, "accepted")
        self.assertFalse(r.skipped_duplicate)
        st = oneshot_state("DS-TEST-1", "check")
        self.assertIsNotNone(st)
        self.assertGreater(int(st["pid"]), 0)
        self.assertTrue(st.get("log", "").endswith("DS-TEST-1__check.log"))

    def test_t2_live_pid_skips(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self._write_state_pid("DS-TEST-2", "check", sleeper.pid)
        r = self.adapter().deliver("qa", "DS-TEST-2", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertTrue(r.skipped_duplicate)
        self.assertEqual(r.turn_state, "accepted")
        self.assertIn("存活", r.detail)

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
        self.assertFalse(r.skipped_duplicate)  # 死 pid 必须重投，不得 skip
        self.assertEqual(r.turn_state, "accepted")
        self.assertNotEqual(oneshot_state("DS-TEST-4", "check")["pid"], sleeper.pid)

    def test_t5_binary_missing_permanent(self):
        ad = ADAPTER_CLASS(binary="/nonexistent/nope", command=None)
        r = ad.deliver("qa", "DS-TEST-5", "p.md", "check")
        self.assertFalse(r.ok)
        self.assertFalse(r.retryable)  # 永久失败 → 链式降级

    def test_t5b_literal_binary_authoritative_no_env_fallback(self):
        # DS-TEST-5 事故回归：显式**字面** binary 为权威，缺失 = 永久失败，
        # 禁止回落 $ZCODE_BIN 真 spawn（事故现场 ZCODE_BIN 指向真实 zcode，
        # test_t5 因此静默拉起真实会话）。${ENV} 占位仍走解析链（生产 yaml 写法）。
        with mock.patch.dict(os.environ, {"ZCODE_BIN": sys.executable}):
            ad = ADAPTER_CLASS(binary="/nonexistent/nope", command=None)
            self.assertIsNone(ad._resolve_binary())
            r = ad.deliver("qa", "DS-TEST-5B", "p.md", "check")
            self.assertFalse(r.ok)
            self.assertFalse(r.retryable)
            self.assertIsNone(oneshot_state("DS-TEST-5B", "check"))  # 零 spawn 痕迹
            ph = ADAPTER_CLASS(binary="${ZCODE_BIN}", command=None)
            self.assertEqual(ph._resolve_binary(), sys.executable)

    def test_t6_wallclock_kill_respawn(self):
        sleeper = subprocess.Popen(["sleep", "60"])
        self.addCleanup(sleeper.kill)
        ad = self.adapter(max_runtime_s=1.0)
        # 预置：存活 pid + 陈旧 spawned_at（远超墙钟）
        self._write_state_pid("DS-TEST-6", "check", sleeper.pid,
                              spawned_at="2020-01-01T00:00:00Z")
        self.assertTrue(_pid_alive := oneshot_pid_alive("DS-TEST-6", "check"))
        r = ad.deliver("qa", "DS-TEST-6", "p.md", "check")
        self.assertTrue(r.ok)
        self.assertFalse(r.skipped_duplicate)  # 重投计 n
        self.assertIn("超墙钟", r.detail)
        self.assertIn("killpg", r.detail)
        time.sleep(0.3)
        self.assertFalse(oneshot_pid_alive("DS-TEST-6", "check") and
                         oneshot_state("DS-TEST-6", "check").get("pid") == sleeper.pid)

    def test_t7_probe(self):
        self.assertEqual(self.adapter().probe("qa").status, "alive")
        self.assertEqual(ADAPTER_CLASS(binary="/nonexistent/nope", command=None)
                         .probe("qa").status, "dead")


class TestWakeupOneshot(OneshotSandbox):
    """wakeup 消费语义：skipped_duplicate 不计 n；spawn 计 n；DONE → completed。"""

    def test_w1_live_pid_skipped_no_n(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self.add_hold("DS-TEST-W1", "await_done")
        self.add_card("DS-TEST-W1", "check")
        # 预置存活进程状态（模拟上一轮 spawn 后仍在跑）
        self._write_state_pid("DS-TEST-W1", "check", sleeper.pid)
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        events = [r["event"] for r in self.jsonl("state/wakeup.jsonl")]
        self.assertIn("skipped_duplicate", events)
        self.assertNotIn("delivered", events)
        self.assertNotIn("turn_killed", events)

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


# ---- 夹具辅助 ----
def _write_state_pid(self, tid: str, stage: str, pid: int, *,
                     spawned_at: str | None = None) -> None:
    d = _oneshot_dir()
    d.mkdir(parents=True, exist_ok=True)
    _state_path(tid, stage).write_text(json.dumps({
        "pid": pid, "role": "qa", "task_id": tid, "stage": stage,
        "spawned_at": spawned_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "log": str(_log_path(tid, stage)),
    }), encoding="utf-8")


OneshotSandbox._write_state_pid = _write_state_pid


import unittest

if __name__ == "__main__":
    unittest.main()
