#!/usr/bin/env python3
"""长任务单例锁 + checkpoint 续跑提示（纲领/05 §十六）。

全合成：假 /proc 进程登记、沙箱票盘；零真盘/生产库写入，不碰在跑会话。
"""
from __future__ import annotations

import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))
import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402
import task_singleton as ts  # noqa: E402


class TaskSingleton(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="task_singleton_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.reg = self.tmp / "registry"
        self.proc = self.tmp / "proc"
        self.proc.mkdir(parents=True)

    def fake_proc(self, pid: int, cmdline: str):
        d = self.proc / str(pid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "cmdline").write_bytes(cmdline.replace(" ", "\x00").encode())

    def test_acquire_registers_and_duplicate_rejected(self):
        self.fake_proc(1111, "python screen.py SL-DEV-990")
        got = ts.acquire(self.reg, "SL-DEV-990", pid=1111,
                         marker="screen.py", proc_root=self.proc)
        self.assertTrue(got["ok"])
        st = ts.status(self.reg, "SL-DEV-990", proc_root=self.proc)
        self.assertTrue(st["registered"] and st["alive"] and st["cmdline_match"])
        # 第二份（不同 pid）拒绝，且不覆盖原登记
        dup = ts.acquire(self.reg, "SL-DEV-990", pid=2222,
                         marker="screen.py", proc_root=self.proc)
        self.assertFalse(dup["ok"])
        self.assertTrue(dup["duplicate"])
        self.assertEqual(ts.read_record(self.reg, "SL-DEV-990")["pid"], 1111)

    def test_dead_pid_stale_record_overwritten(self):
        self.fake_proc(1111, "python screen.py SL-DEV-990")
        ts.acquire(self.reg, "SL-DEV-990", pid=1111, marker="screen.py",
                   proc_root=self.proc)
        shutil.rmtree(self.proc / "1111")  # 旧进程已死
        got = ts.acquire(self.reg, "SL-DEV-990", pid=2222,
                         marker="screen.py", proc_root=self.proc)
        self.assertTrue(got["ok"])
        self.assertEqual(ts.read_record(self.reg, "SL-DEV-990")["pid"], 2222)

    def test_kill_old_only_when_cmdline_matches(self):
        # 命令行含 tid → 可杀旧接管
        self.fake_proc(1111, "python screen.py SL-DEV-990")
        ts.acquire(self.reg, "SL-DEV-990", pid=1111, marker="screen.py",
                   proc_root=self.proc)
        killed = []

        def fake_kill(pid, sig):
            killed.append((pid, sig))
            shutil.rmtree(self.proc / str(pid), ignore_errors=True)

        got = ts.acquire(self.reg, "SL-DEV-990", pid=2222, marker="screen.py",
                         mode="kill_old", proc_root=self.proc,
                         kill_fn=fake_kill, kill_wait_s=1.0)
        self.assertTrue(got["ok"])
        self.assertEqual(got["killed"], 1111)
        self.assertEqual(killed, [(1111, signal.SIGTERM)])

        # pid 复用：命令行与 tid/marker 都无关 → 拒绝杀、拒绝启动
        self.fake_proc(3333, "python unrelated_job.py")
        ts.acquire(self.reg, "SL-DEV-991", pid=3333, marker="screen.py",
                   proc_root=self.proc)
        killed.clear()
        got = ts.acquire(self.reg, "SL-DEV-991", pid=4444, marker="screen.py",
                         mode="kill_old", proc_root=self.proc,
                         kill_fn=fake_kill, kill_wait_s=0.2)
        self.assertFalse(got["ok"])
        self.assertEqual(killed, [])  # 一次都没杀
        self.assertTrue((self.proc / "3333").exists())

    def test_heartbeat_and_release_pid_guard(self):
        self.fake_proc(1111, "python screen.py SL-DEV-990")
        ts.acquire(self.reg, "SL-DEV-990", pid=1111, marker="screen.py",
                   proc_root=self.proc)
        self.assertFalse(ts.heartbeat(self.reg, "SL-DEV-990", pid=9999)["ok"])
        self.assertTrue(ts.heartbeat(self.reg, "SL-DEV-990", pid=1111)["ok"])
        self.assertFalse(ts.release(self.reg, "SL-DEV-990", pid=9999)["ok"])
        self.assertTrue(ts.release(self.reg, "SL-DEV-990", pid=1111)["ok"])
        self.assertIsNone(ts.read_record(self.reg, "SL-DEV-990"))

    def _sandbox_queue_with_segments(self):
        q = qt.Queue(self.tmp / "queue")
        for d in q.dirs():
            d.mkdir(parents=True, exist_ok=True)
        outbox = q.outbox / "SL-DEV-990.1"
        outbox.mkdir(parents=True, exist_ok=True)
        for k in (1, 2, 4):  # 缺段 3：resume 只能到 2，不跳段
            (outbox / f"DONE_SL-DEV-990.p{k}.md").write_text(
                f"---\ntid: SL-DEV-990\nstatus: partial\n"
                f"segment: {k}/5\nattempt: 1\n---\n段{k}\n",
                encoding="utf-8")
        return q

    def test_resume_hint_generation_gap_not_skipped(self):
        q = self._sandbox_queue_with_segments()
        out = ts.resume_hint(q.root, "SL-DEV-990", attempt=1, role="dev",
                             repo_root=self.tmp / "repo")
        self.assertEqual((out["resume"], out["next_segment"]), (2, 3))
        self.assertIn("resume=2", out["hint"])
        self.assertIn("第 3/5 段", out["hint"])
        self.assertIn("缺段不跳段", out["hint"])
        self.assertIn("task_singleton", out["hint"])

    def test_claim_blocked_by_live_singleton_and_hint_injected(self):
        q = self._sandbox_queue_with_segments()
        fm = {"tid": "SL-DEV-990", "role": "dev", "stage": "dev",
              "priority": "P1", "attempt": "1", "pointer": "派单.md"}
        qt.write_ticket(q.inbox / "SL-DEV-990.1.md", fm, "# 待办\n")
        args = SimpleNamespace(queue_root=str(q.root), role="dev",
                               claimant="hand@test", lease_hours=2.0,
                               repo_root=str(self.tmp / "repo"), json=True)
        # 同单长进程活着（登记本进程 pid，真实 /proc）→ claim 跳过、票留 inbox
        ts.acquire(q.state / "task_singleton", "SL-DEV-990",
                   pid=os.getpid(), marker="test_task_singleton.py")
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(qt.cmd_claim(args), 0)
        self.assertEqual(json.loads(buf.getvalue().strip().splitlines()[-1])
                         ["status"], "idle")
        self.assertTrue((q.inbox / "SL-DEV-990.1.md").exists())
        # 释放后可领，且 json 带 resume_hint 显式续跑提示
        ts.release(q.state / "task_singleton", "SL-DEV-990", pid=os.getpid())
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(qt.cmd_claim(args), 0)
        rec = json.loads(buf.getvalue())
        self.assertEqual((rec["resume"], rec["next_segment"]), (2, 3))
        self.assertIn("checkpoint续跑", rec["resume_hint"])

    def test_run_wrapper_second_start_rejected_before_spawn(self):
        marker_file = self.tmp / "started.txt"
        cmd = [sys.executable, str(_REPO / "scripts" / "task_singleton.py"),
               "--registry-dir", str(self.reg), "run", "--tid", "SL-DEV-992",
               "--marker", "singleton_probe", "--",
               sys.executable, "-c",
               "import pathlib,time;"
               f"pathlib.Path({str(marker_file)!r}).write_text('x');"
               "time.sleep(30)"]
        first = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True)
        try:
            for _ in range(100):
                if marker_file.exists():
                    break
                time.sleep(0.05)
            self.assertTrue(marker_file.exists())
            second = subprocess.run(cmd, capture_output=True, text=True,
                                    timeout=20)
            self.assertEqual(second.returncode, ts.EXIT_DUPLICATE)
            self.assertIn("拒绝启动", second.stderr)
        finally:
            first.terminate()
            first.wait(timeout=10)
        # 包装进程退出后登记释放，可再次 acquire
        self.assertIsNone(ts.read_record(self.reg, "SL-DEV-992"))

    def test_wake_message_carries_resume_and_singleton_no_tid(self):
        msg = qm.msg_poll("dev")
        self.assertIn("resume", msg)
        self.assertIn("task_singleton", msg)
        self.assertIn("claim --role dev", msg)
        self.assertNotRegex(msg, r"(DS|SL|PM)-[A-Z]+-\d+")


if __name__ == "__main__":
    unittest.main()
