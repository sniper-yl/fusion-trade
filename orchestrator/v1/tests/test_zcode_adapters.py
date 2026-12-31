#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_zcode_adapters.py —— DS-DEV-318 自流转适配层 M5 测试

覆盖派单 §三-A E1~E8 与 §三-B R1~R5（E2 的 git 面与 E8 的回归面另见交付件与取证脚本）：
  zcode_cli：投递 argv、指针消息四要素、sessionNotFound 降级、二进制缺失/非零/超时、
             probe 三态（E1/E3/E4/R1/R4）
  zcode_app：假 app-server 按实测协议应答（resume→send）、sessionNotFound、审批信号、
             崩溃/EOF/超时、probe 状态映射（E5/E6/R2）
  loader   ：真实类型注册、yaml binary 透传、缺 binary 落 fs_queue、坏配置仍告警（E7/R5）
  静态面   ：适配器源码零 DONE 写路径、平台专名只出现在 zcode_*.py、零绝对路径（E2/E8）

假夹具全部是标准库脚本，不依赖真实平台进程（测试注入点 = 环境变量替换命令）。
运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_zcode_adapters
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from adapters import loader  # noqa: E402
from adapters.base import UnimplementedAdapter  # noqa: E402
from adapters.fs_queue import FsQueueAdapter  # noqa: E402
from adapters.orca_cli import OrcaCliAdapter  # noqa: E402
from adapters.zcode_app import ZcodeAppAdapter  # noqa: E402
from adapters.zcode_app import ZcodeAppAdapter, _AppServerClient, _ProtocolError  # noqa: E402
from adapters.zcode_cli import ZcodeCliAdapter  # noqa: E402
import safeio  # noqa: E402

ADAPTERS_DIR = BASE / "adapters"
PLATFORM_WORDS = ("orca", "zcode", "trae", "workbuddy", "mira", "dsh")

FAKE_CLI = r'''#!/usr/bin/env python3
import json, os, sys, time
mode = os.environ.get("FT_FAKE_CLI_MODE", "ok")
log = os.environ.get("FT_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": sys.argv[1:]}, ensure_ascii=False) + "\n")
marker = os.environ.get("FT_FAKE_MARKER")
if mode == "version":
    print("zcode 9.9.9"); sys.exit(0)
if mode == "notfound":
    print("Error: Session not found: sess_fake (traceId: t-1)", file=sys.stderr); sys.exit(1)
if mode == "fail":
    print("boom", file=sys.stderr); sys.exit(3)
if mode == "slow":
    time.sleep(1.5)
    if marker:
        open(marker, "w").write("done")
    sys.exit(0)
print("ok"); sys.exit(0)
'''

FAKE_APP = r'''#!/usr/bin/env python3
import json, os, sys, time
MODE = os.environ.get("FT_FAKE_MODE", "ok")
LOG = os.environ.get("FT_FAKE_LOG")
SID = os.environ.get("FT_FAKE_SESSION", "sess_fake")
MARKER = os.environ.get("FT_FAKE_MARKER")
def log(obj):
    if LOG:
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n"); sys.stdout.flush()
def read():
    line = sys.stdin.readline()
    if not line:
        return None
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return {"bad": line}
def wait_answer(expected):
    while True:
        msg = read()
        if msg is None:
            return
        if "method" in msg:
            log({"client_request": msg}); continue
        log({"client_response": msg})
        if msg.get("id") == expected:
            return
def session_list():
    if MODE == "list_missing":
        return []
    status = "awaiting_approval" if MODE == "attention" else "idle"
    return [{"sessionId": SID, "status": status, "title": "fake",
             "workspace": {"workspaceKey": "/tmp/fake", "workspacePath": "/tmp/fake"}}]
while True:
    msg = read()
    if msg is None:
        break
    log({"client_request": msg})
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if method == "session/list":
        send({"id": mid, "result": {"sessions": session_list()}})
        continue
    if method == "session/resume":
        if MODE == "crash":
            os._exit(2)
        if MODE == "eof":
            sys.stdout.close(); os._exit(0)
        if MODE == "hang":
            time.sleep(30)
        if MODE == "notfound":
            send({"id": mid, "error": {"code": -32004,
                                       "message": "Session not found: " + str(params.get("sessionId"))}})
            continue
        send({"id": "server-1", "method": "session/requestRuntimePreferences",
              "params": {"sessionId": SID, "scope": "runtime-materialization"}})
        wait_answer("server-1")
        send({"id": mid, "result": {"session": {"sessionId": SID}, "messages": []}})
        continue
    if method == "session/send":
        if MODE == "sendcrash":
            os._exit(3)
        if MODE == "approval":
            send({"id": "server-2", "method": "interaction/requestPermission",
                  "params": {"sessionId": SID, "toolName": "Bash"}})
            wait_answer("server-2")
        send({"id": mid, "result": {"accepted": True, "sessionId": SID, "stateRevision": 1}})
        if MODE == "hold":
            # 模拟回合生命期：先 running，短暂运行后回到 idle（触发投递后存活窗口收尸）
            send({"method": "state.updated", "params": {
                "patch": {"status": "running"}, "reason": "prompt_started", "revision": 1,
                "scope": "session", "sessionId": SID}})
            time.sleep(0.6)
            send({"method": "state.updated", "params": {
                "patch": {"status": "idle"}, "reason": "prompt_completed", "revision": 2,
                "scope": "session", "sessionId": SID}})
            if MARKER:
                with open(MARKER, "a", encoding="utf-8") as fh:
                    fh.write("idle\n")
        continue
    send({"id": mid, "error": {"code": -32601, "message": "Method not found: " + str(method)}})
if MARKER:
    open(MARKER, "w").write("exited")
'''


def deliver_via_chain(chain, role, task_id, pointer, stage):
    """按 wakeup 语义走链：首个 ok 即止；retryable=False 也立即换下一适配器（不重试本通道）。"""
    results = []
    for ad in chain:
        r = ad.deliver(role, task_id, pointer, stage)
        results.append(r)
        if r.ok:
            return r, results
    return results[-1], results


class _Tmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_zcode_")
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        p = mock.patch.object(safeio, "V1_ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def script(self, name: str, body: str) -> Path:
        p = self.root / name
        p.write_text(body, encoding="utf-8")
        p.chmod(0o755)
        return p

    def log_path(self, name: str = "log.jsonl") -> Path:
        return self.root / name

    def read_log(self, name: str = "log.jsonl") -> list[dict]:
        p = self.log_path(name)
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class TestZcodeCli(_Tmp):
    """E1/E3/E4 + R1/R4。"""

    def make(self, mode="ok", timeout=5, session="sess_dev", **env):
        script = self.script("fake_cli.py", FAKE_CLI)
        e = {"FT_FAKE_CLI_MODE": mode, "FT_FAKE_LOG": str(self.log_path())}
        e.update(env)
        p = mock.patch.dict(os.environ, e, clear=False)
        p.start()
        self.addCleanup(p.stop)
        return ZcodeCliAdapter(session=session, command=[sys.executable, str(script)],
                               timeout=timeout, cwd=self.root)

    def test_e1_deliver_argv_pointer_only(self):
        ad = self.make()
        r = ad.deliver("dev", "DS-DEV-901", "/abs/派单-DS-DEV-901-开发.md", "dev")
        self.assertTrue(r.ok, r.detail)
        self.assertEqual(r.channel, "zcode_cli")
        argv = self.read_log()[0]["argv"]
        joined = " ".join(argv)
        self.assertIn("DS-DEV-901", joined)
        self.assertIn("/abs/派单-DS-DEV-901-开发.md", joined)
        self.assertIn("--resume", argv)
        self.assertIn("sess_dev", argv)
        self.assertIn("--cwd", argv)
        # 不变量 2：不含判据/提示词正文
        for word in ("判据", "验收", "身份：", "提示词"):
            self.assertNotIn(word, joined)
        # 指针消息只有四项：单号/路径/阶段/一行指令
        prompt = argv[argv.index("--prompt") + 1]
        self.assertIn("DS-DEV-901", prompt)
        self.assertIn("/abs/派单-DS-DEV-901-开发.md", prompt)
        self.assertIn("阶段：dev", prompt)
        self.assertEqual(prompt.count("\n"), 2, prompt)

    def test_e1_new_session_no_resume(self):
        ad = self.make(session=None)
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertTrue(r.ok, r.detail)
        argv = self.read_log()[0]["argv"]
        self.assertNotIn("--resume", argv)
        self.assertIn("new session", r.detail)

    def test_e3_session_not_found_permanent(self):
        ad = self.make(mode="notfound")
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertEqual((r.ok, r.retryable), (False, False), r.detail)
        self.assertIn("sessionNotFound", r.detail)

    def test_e3_chain_degrades_to_fs_queue(self):
        script = self.script("fake_cli.py", FAKE_CLI)
        cli = ZcodeCliAdapter(session="sess_dev",
                              command=[sys.executable, str(script)], timeout=5, cwd=self.root)
        fs = FsQueueAdapter(v1_root=self.root)
        with mock.patch.dict(os.environ, {"FT_FAKE_CLI_MODE": "notfound",
                                          "FT_FAKE_LOG": str(self.log_path())}):
            final, results = deliver_via_chain([cli, fs], "dev", "DS-DEV-901",
                                               "/abs/x.md", "dev")
        self.assertEqual([r.channel for r in results], ["zcode_cli", "fs_queue"])
        self.assertEqual(results[0].retryable, False)
        self.assertTrue(final.ok, final.detail)

    def test_e4_binary_missing_permanent(self):
        ad = ZcodeCliAdapter(session="sess_dev", timeout=2, cwd=self.root)
        with mock.patch.dict(os.environ, {"FT_ZCODE_CLI_CMD": "", "ZCODE_BIN": ""}):
            with mock.patch.object(shutil, "which", return_value=None):
                r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
                p = ad.probe("dev")
        self.assertEqual((r.ok, r.retryable), (False, False))
        self.assertIn("二进制不可用", r.detail)
        self.assertEqual(p.status, "dead")

    def test_e4_nonzero_retryable(self):
        ad = self.make(mode="fail")
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertEqual((r.ok, r.retryable), (False, True))
        self.assertIn("非零退出 3", r.detail)

    def test_r4_timeout_terminates_child(self):
        marker = self.root / "cli_marker.txt"
        ad = self.make(mode="slow", timeout=0.3, FT_FAKE_MARKER=str(marker))
        t0 = time.monotonic()
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        elapsed = time.monotonic() - t0
        self.assertEqual((r.ok, r.retryable), (False, True))
        self.assertLess(elapsed, 3.0, f"超时未按时终止：{elapsed:.2f}s")
        time.sleep(1.6)  # 若子进程未被终止，会在 1.5s 后写 marker
        self.assertFalse(marker.exists(), "超时子进程仍在运行（未被 terminate/kill）")

    def test_probe_alive_and_unknown(self):
        ad = self.make(mode="version")
        self.assertEqual(ad.probe("dev").status, "alive")
        slow = self.make(mode="slow", timeout=0.3)
        self.assertEqual(slow.probe("dev").status, "unknown")

    def test_e2_no_done_write_path(self):
        src = (ADAPTERS_DIR / "zcode_cli.py").read_text(encoding="utf-8")
        self.assertNotIn("DONE_", src)
        self.assertNotIn("done_path", src)
        # 实跑后 sessions/ 无新增 DONE 文件
        sessions = self.root / "sessions"
        sessions.mkdir()
        ad = self.make()
        self.assertTrue(ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev").ok)
        self.assertEqual(list(sessions.rglob("DONE_*")), [])


class TestZcodeApp(_Tmp):
    """E5/E6 + R2。"""

    def make(self, mode="ok", timeout=5, session="sess_fake"):
        script = self.script("fake_app.py", FAKE_APP)
        env = {"FT_FAKE_MODE": mode, "FT_FAKE_LOG": str(self.log_path()),
               "FT_FAKE_SESSION": session}
        p = mock.patch.dict(os.environ, env, clear=False)
        p.start()
        self.addCleanup(p.stop)
        ad = ZcodeAppAdapter(session=session, timeout=timeout, cwd=self.root,
                             command=[sys.executable, str(script)])
        return ad

    def test_e5_deliver_accepted(self):
        ad = self.make()
        r = ad.deliver("dev", "DS-DEV-901", "/abs/派单-DS-DEV-901-开发.md", "dev")
        self.assertTrue(r.ok, r.detail)
        self.assertEqual(r.channel, "zcode_app")
        self.assertIn("session/send accepted", r.detail)
        reqs = [x.get("client_request") for x in self.read_log() if "client_request" in x]
        methods = [q.get("method") for q in reqs]
        self.assertEqual(methods[:2], ["session/resume", "session/send"])
        send_params = reqs[1]["params"]
        self.assertEqual(send_params["sessionId"], "sess_fake")
        self.assertIn("DS-DEV-901", send_params["content"])
        self.assertIn("/abs/派单-DS-DEV-901-开发.md", send_params["content"])
        self.assertIn("dev", send_params["content"])
        # 无 jsonrpc 键（实测协议拒绝）
        for q in reqs:
            self.assertNotIn("jsonrpc", q)

    def test_e6_session_not_found_permanent(self):
        # DS-DEV-357 D9：not found 先尝试重建会话，重建仍失败 → ok=False retryable=True
        # 让 deliver_chain 降级下一适配器（不再 retryable=False 永久失败）。
        ad = self.make(mode="notfound")
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertEqual((r.ok, r.retryable), (False, True), r.detail)
        self.assertIn("sessionNotFound", r.detail)

    def test_e6_approval_signal(self):
        ad = self.make(mode="approval")
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertTrue(r.ok, r.detail)
        self.assertIn("needs_attention", r.detail)
        self.assertIn("interaction/requestPermission", r.detail)
        probe = self.make(mode="attention")
        self.assertEqual(probe.probe("dev").status, "needs_attention")

    def test_e6_crash_and_eof_retryable(self):
        for mode in ("crash", "eof", "sendcrash"):
            ad = self.make(mode=mode, timeout=3)
            r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
            self.assertEqual((r.ok, r.retryable), (False, True), (mode, r.detail))

    def test_r2_timeout_terminates_child(self):
        marker = self.root / "app_marker.txt"
        with mock.patch.dict(os.environ, {"FT_FAKE_MARKER": str(marker)}):
            ad = self.make(mode="hang", timeout=0.3)
            t0 = time.monotonic()
            r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
            elapsed = time.monotonic() - t0
        self.assertEqual((r.ok, r.retryable), (False, True), r.detail)
        self.assertLess(elapsed, 8.0, f"超时未按时终止：{elapsed:.2f}s")

    def test_hold_after_delivery_waits_for_idle(self):
        """投递后存活窗口应等到回合跑完（idle）再收尸，而不是 accepted 即关。"""
        marker = self.root / "app_marker.txt"
        with mock.patch.dict(os.environ, {"FT_FAKE_MARKER": str(marker)}):
            ad = self.make(mode="hold")
            r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertTrue(r.ok, r.detail)
        self.assertIn("session/send accepted", r.detail)
        self.assertIn("存活", r.detail)
        self.assertTrue(marker.exists(), "投递后存活窗口未等到回合结束，子进程被提前收尸")
        self.assertEqual(marker.read_text(encoding="utf-8").strip(), "idle")

    def test_hold_after_delivery_short_circuit_on_exit(self):
        """回合若秒完、进程已退出，存活窗口不得空等 HOLD_AFTER_DELIVERY_MAX。"""
        ad = self.make(mode="sendcrash")
        t0 = time.monotonic()
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        elapsed = time.monotonic() - t0
        self.assertFalse(r.ok, r.detail)
        self.assertLess(elapsed, 3.0, f"存活窗口未短路：{elapsed:.2f}s")

    def test_hold_after_delivery_max_is_bounded(self):
        """DS-DEV-337 T4 口径修订：观察窗有上限，且**到点不得 terminate 在途回合**。

        旧口径只测「≤20s」——那正是 PM-1416 投而不醒根因。新口径：
          · 仍受上限约束（不拖死 cron）；
          · 成功路径 detail 含「存活」；turn_state ∈ completed|pending|accepted；
          · 自然终态假服务应 completed 收尸（marker 非 in-flight 也可）。
        """
        marker = self.root / "app_marker.txt"
        with mock.patch.dict(os.environ, {"FT_FAKE_MARKER": str(marker)}):
            ad = self.make(mode="hold")
            t0 = time.monotonic()
            r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
            elapsed = time.monotonic() - t0
        self.assertLess(elapsed, ZcodeAppAdapter.HOLD_AFTER_DELIVERY_MAX + 2.0,
                        f"存活窗口超上限：{elapsed:.2f}s")
        self.assertTrue(r.ok, r.detail)
        self.assertIn("存活", r.detail)
        self.assertIn(getattr(r, "turn_state", "completed"),
                      ("completed", "pending", "accepted"), r.detail)

    def test_r3_inflight_turn_not_terminated_on_window_expiry(self):
        """§三-B R3 / T4：send 已受理、回合挂起超过观察窗、无 DONE →
        不得 terminate 杀回合；返回 pending/accepted 并如实标注不 terminate。"""
        slow = self.root / "slow_app.py"
        slow.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys, time\n"
            "def respond(mid, result):\n"
            "    sys.stdout.write(json.dumps({'id': mid, 'result': result}) + chr(10))"
            "; sys.stdout.flush()\n"
            "def notify(params):\n"
            "    sys.stdout.write(json.dumps({'method': 'session/stateUpdated', "
            "'params': params}) + chr(10)); sys.stdout.flush()\n"
            "while True:\n"
            "    line = sys.stdin.readline()\n"
            "    if not line: break\n"
            "    line = line.strip()\n"
            "    if not line: continue\n"
            "    try: obj = json.loads(line)\n"
            "    except json.JSONDecodeError: continue\n"
            "    if not isinstance(obj, dict): continue\n"
            "    rid, method = obj.get('id'), obj.get('method', '')\n"
            "    params = obj.get('params') or {}\n"
            "    if rid is None: continue\n"
            "    if method == 'session/resume':\n"
            "        respond(rid, {'ok': True, 'resumed': True})\n"
            "    elif method == 'session/send':\n"
            "        notify({'phase': 'turn.started', 'sessionId': params.get('sessionId')})\n"
            "        respond(rid, {'accepted': True, 'sessionId': params.get('sessionId'),"
            " 'stateRevision': 9})\n"
            "        time.sleep(120)\n"
            "        break\n"
            "    else:\n"
            "        respond(rid, {})\n",
            encoding="utf-8")
        with mock.patch.dict(os.environ, {
                "FT_ZCODE_APP_SERVER_CMD": f"{sys.executable} {slow}",
                "FT_ZCODE_HOLD_S": "1",
                "FT_ZCODE_MODE": "inline"}):
            ad = ZcodeAppAdapter(session="sess_slow")
            t0 = time.monotonic()
            r = ad.deliver("dev", "DS-DEV-SLOW", "/abs/x.md", "dev")
            elapsed = time.monotonic() - t0
        self.assertTrue(r.ok, r.detail)
        self.assertLess(elapsed, 6.0, f"观察窗失控：{elapsed:.1f}s")
        state = getattr(r, "turn_state", "")
        self.assertIn(state, ("pending", "accepted"), r.detail)
        self.assertIn("不 terminate", r.detail)
        self.assertNotEqual(state, "killed")

    def test_t4_output_sha_fingerprint_on_agent_message(self):
        """T4/§六 E4：短观察采到 agent_message → DeliveryResult.output_sha + detail 指纹。"""
        fp = self.root / "fp_app.py"
        fp.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            "def respond(mid, result):\n"
            "    sys.stdout.write(json.dumps({'id': mid, 'result': result}) + chr(10))"
            "; sys.stdout.flush()\n"
            "def notify(params):\n"
            "    sys.stdout.write(json.dumps({'method': 'session/stateUpdated', "
            "'params': params}) + chr(10)); sys.stdout.flush()\n"
            "while True:\n"
            "    line = sys.stdin.readline()\n"
            "    if not line: break\n"
            "    line = line.strip()\n"
            "    if not line: continue\n"
            "    try: obj = json.loads(line)\n"
            "    except json.JSONDecodeError: continue\n"
            "    if not isinstance(obj, dict): continue\n"
            "    rid, method = obj.get('id'), obj.get('method', '')\n"
            "    params = obj.get('params') or {}\n"
            "    if rid is None: continue\n"
            "    if method == 'session/resume':\n"
            "        respond(rid, {'ok': True})\n"
            "    elif method == 'session/send':\n"
            "        respond(rid, {'accepted': True, 'sessionId': params.get('sessionId'),"
            " 'stateRevision': 3})\n"
            "        notify({'kind': 'agent_message', 'text': 'hello deliver fingerprint'})\n"
            "        notify({'phase': 'turn.completed'})\n"
            "        break\n"
            "    else:\n"
            "        respond(rid, {})\n",
            encoding="utf-8")
        with mock.patch.dict(os.environ, {
                "FT_ZCODE_APP_SERVER_CMD": f"{sys.executable} {fp}",
                "FT_ZCODE_HOLD_S": "3",
                "FT_ZCODE_MODE": "inline"}):
            ad = ZcodeAppAdapter(session="sess_fp")
            r = ad.deliver("dev", "DS-DEV-FP", "/abs/x.md", "dev")
        self.assertTrue(r.ok, r.detail)
        self.assertEqual(getattr(r, "turn_state", ""), "completed", r.detail)
        sha = getattr(r, "output_sha", "")
        self.assertTrue(len(sha) >= 8 and all(c in "0123456789abcdef" for c in sha),
                        f"bad sha {sha!r}")
        self.assertIn("output_sha", r.detail)

    def test_no_session_or_binary_permanent(self):
        ad = ZcodeAppAdapter(session=None, timeout=2, cwd=self.root)
        r = ad.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertEqual((r.ok, r.retryable), (False, False))
        self.assertIn("无会话标识", r.detail)
        ad2 = ZcodeAppAdapter(session="sess_x", timeout=2, cwd=self.root)
        with mock.patch.dict(os.environ, {"FT_ZCODE_APP_SERVER_CMD": "",
                                          "ZCODE_APP_BIN": ""}):
            with mock.patch.object(shutil, "which", return_value=None):
                r2 = ad2.deliver("dev", "DS-DEV-901", "/abs/x.md", "dev")
                p2 = ad2.probe("dev")
        self.assertEqual((r2.ok, r2.retryable), (False, False))
        self.assertEqual(p2.status, "dead")

    # ---- 单读者分发架构（DS-DEV-340 root-cause fix）----------------------------

    def _make_client(self, body: str, timeout: float = 5.0):
        """启动假 app-server，返回 (proc, _AppServerClient)。"""
        script = self.script("fake_app.py", body)
        proc = subprocess.Popen([sys.executable, str(script)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, cwd=str(self.root))
        client = _AppServerClient(proc, timeout)
        self.addCleanup(client.close)
        self.addCleanup(proc.terminate)
        return proc, client

    def _sendcrash_app(self):
        # send 之后 os._exit(3)，模拟 app-server 秒完。
        return (r'''#!/usr/bin/env python3
import json, os, sys
def send(o): sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()
def read():
    line = sys.stdin.readline()
    if not line: return None
    try: return json.loads(line)
    except: return None
while True:
    msg = read()
    if msg is None: break
    mid = msg.get("id")
    if msg.get("method") == "session/send":
        os._exit(3)
    send({"id": mid, "result": {"ok": True}})
''')

    def test_single_reader_dispatch_by_id(self):
        """单读者分发：request 按 id 取响应，try_read 只拿通知。"""
        proc, client = self._make_client(r'''#!/usr/bin/env python3
import json, sys
def send(o): sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()
def read():
    line = sys.stdin.readline()
    if not line: return None
    try: return json.loads(line)
    except: return None
while True:
    msg = read()
    if msg is None: break
    mid = msg.get("id")
    if msg.get("method") == "session/resume":
        send({"id": mid, "result": {"ok": True}})
    elif msg.get("method") == "session/send":
        # 通知不带 id，避免被当作反向请求就地应答掉
        send({"method": "session/stateUpdated", "params": {"kind": "turn.running"}})
        send({"id": mid, "result": {"accepted": True}})
''')
        self.assertEqual(client.request("session/resume", {})["ok"], True)
        self.assertEqual(client.request("session/send", {})["accepted"], True)
        # 通知走 try_read，不走 request
        n = client.try_read(timeout=1.0)
        self.assertIsNotNone(n)
        self.assertEqual(n.get("params", {}).get("kind"), "turn.running")

    def test_reverse_request_answered(self):
        """服务端反向请求（method+id 无 result）须就地应答，不阻塞 request。"""
        proc, client = self._make_client(r'''#!/usr/bin/env python3
import json, sys
def send(o): sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()
def read():
    line = sys.stdin.readline()
    if not line: return None
    try: return json.loads(line)
    except: return None
while True:
    msg = read()
    if msg is None: break
    mid = msg.get("id")
    send({"id": "server-1", "method": "session/requestRuntimePreferences",
          "params": {"sessionId": "sess_fake", "scope": "runtime-materialization"}})
    send({"id": mid, "result": {"ok": True}})
''')
        self.assertEqual(client.request("session/resume", {})["ok"], True)

    def test_process_exit_wakes_pending_request(self):
        """app-server 秒完时，等待中的 request 不等满 timeout 即抛出（旧实现等 300s）。"""
        proc, client = self._make_client(self._sendcrash_app(), timeout=300.0)
        t0 = time.monotonic()
        with self.assertRaises(_ProtocolError) as cm:
            client.request("session/send", {})
        self.assertLess(time.monotonic() - t0, 3.0, "进程退出未唤醒等待中的 request")
        self.assertIn("已退出", str(cm.exception))

    def test_try_read_never_reads_fd_directly(self):
        """try_read 不直接读 fd —— 读者线程关闭后仍应安全返回 None。"""
        proc, client = self._make_client(r'''#!/usr/bin/env python3
import json, sys
def read():
    line = sys.stdin.readline()
    if not line: return None
    try: return json.loads(line)
    except: return None
while True:
    msg = read()
    if msg is None: break
''')
        client.close()
        self.assertIsNone(client.try_read(timeout=0.2))

    def test_probe_alive_and_dead(self):
        self.assertEqual(self.make().probe("dev").status, "alive")
        self.assertEqual(self.make(mode="list_missing").probe("dev").status, "dead")

    def test_e8_no_abs_paths_no_done(self):
        for f in ("zcode_cli.py", "zcode_app.py"):
            src = (ADAPTERS_DIR / f).read_text(encoding="utf-8")
            self.assertNotIn("/home/", src, f)
            self.assertNotIn("~", src, f)
            self.assertNotIn("DONE_", src, f)


class TestLoaderWiring(_Tmp):
    """E7 + R5：真实类型注册、binary 透传、降级。"""

    def setUp(self):
        super().setUp()
        self.cfg = self.root / "agents.yaml"
        self.reg = self.root / "agents_runtime.json"

    def chain(self, yaml_text, env=None, role="dev"):
        self.cfg.write_text(yaml_text, encoding="utf-8")
        return loader.load_chain(role, config_path=self.cfg, runtime_path=self.reg,
                                 env=env if env is not None else {})

    def test_e7_real_class_and_binary(self):
        ch, warns = self.chain(
            "roles:\n  dev:\n    adapters:\n"
            "      - {type: zcode_app, binary: \"${ZCODE_BIN}\", session: \"${FT_DEV_SESSION}\"}\n"
            "      - {type: fs_queue}\nfallback: fs_queue\n",
            env={"FT_DEV_SESSION": "sess_abc"})
        self.assertEqual([a.name for a in ch], ["zcode_app", "fs_queue"])
        self.assertIsInstance(ch[0], ZcodeAppAdapter)
        self.assertNotIsInstance(ch[0], UnimplementedAdapter)
        self.assertEqual(ch[0]._binary, "${ZCODE_BIN}")
        self.assertEqual(warns, [])

    def test_e7_real_config_file(self):
        """DS-DEV-330 P1-1（PM-1382 白名单授权）：pm/dev/qa 链 = zcode_app→orca_cli→fs_queue，
        其余四角色仍双段；binary 透传不展开。"""
        real = BASE / "config" / "agents.yaml"
        env = {f"FT_{r.upper()}_SESSION": f"sess_{r}"
               for r in ("pm", "dev", "qa", "ar", "de", "guardian", "supervisor")}
        env.update({f"FT_{r.upper()}_ORCA_SESSION": f"orca_{r}"
                    for r in ("pm", "dev", "qa")})
        env["ORCA_BIN"] = "orca-ide"
        from adapters.zcode_oneshot import ZcodeOneshotAdapter  # PM-1463 方案A 灰度
        from adapters.codebuddy_oneshot import CodebuddyOneshotAdapter  # DS-DEV-727 灰度
        for role in ("pm", "dev", "qa", "ar", "de", "guardian", "supervisor"):
            # DS-DEV-352 Gap-1：zcode_oneshot 前置 dev/de/pm（qa 保持）；
            # DS-DEV-357 D9（PM-1569 R7）：ar/guardian/supervisor 补 zcode_oneshot 兜底
            # （[zcode_app, zcode_oneshot, fs_queue]；回滚=删该行）。
            if role == "qa":
                # DS-DEV-727：qa 链首随 CodeBuddy 灰度改为 codebuddy_oneshot（测试期望
                #   随灰度更新，不是放宽守卫）；zcode_oneshot 仍在链内兜底。
                expect = ["codebuddy_oneshot", "zcode_oneshot", "zcode_app",
                          "orca_cli", "fs_queue"]
            elif role == "pm":
                expect = ["zcode_oneshot", "zcode_app", "orca_cli", "fs_queue"]
            elif role == "dev":
                # DS-DEV-356 E1：dev 按派单字面恢复三项（PM-1519 实删三行含 dev orca_cli；
                # 补不补第四行待 PM 裁定，本单不擅自扩范围）
                expect = ["zcode_oneshot", "zcode_app", "fs_queue"]
            elif role == "de":
                expect = ["zcode_oneshot", "zcode_app", "fs_queue"]
            elif role == "ar":
                # DS-DEV-361 M2/M3（PM-1611 · AR-077 A6/A8）：ar 属 worker，链首改 oneshot
                #   随用随建（不 resume 常驻），zcode_app 降为可选兜底。
                expect = ["zcode_oneshot", "zcode_app", "fs_queue"]
            else:
                expect = ["zcode_app", "zcode_oneshot", "fs_queue"]
            ch, warns = loader.load_chain(role, config_path=real,
                                          runtime_path=self.reg, env=env)
            self.assertEqual([a.name for a in ch], expect, role)
            first = {"zcode_oneshot": ZcodeOneshotAdapter,
                     "codebuddy_oneshot": CodebuddyOneshotAdapter,
                     "zcode_app": ZcodeAppAdapter}[ch[0].name]
            self.assertIsInstance(ch[0], first, role)
            self.assertEqual(warns, [], (role, warns))
            if role == "qa":
                # DS-DEV-727 灰度：链首 codebuddy_oneshot（binary 透传 ${CODEBUDDY_BIN}），
                #   zcode 链完整保留在后（zcode_oneshot → zcode_app → orca_cli）。
                self.assertEqual(ch[0]._binary, "${CODEBUDDY_BIN}")
                self.assertIsInstance(ch[1], ZcodeOneshotAdapter)
                self.assertEqual(ch[1]._binary, "${ZCODE_BIN}")
                self.assertIsInstance(ch[2], ZcodeAppAdapter)
                self.assertEqual(ch[2]._binary, "${ZCODE_BIN}")
                self.assertIsInstance(ch[3], OrcaCliAdapter)
                self.assertEqual(ch[3]._binary, "${ORCA_BIN}")
            else:
                self.assertEqual(ch[0]._binary, "${ZCODE_BIN}")
            if role == "pm":
                self.assertIsInstance(ch[1], ZcodeAppAdapter)
                self.assertEqual(ch[1]._binary, "${ZCODE_BIN}")
                self.assertIsInstance(ch[2], OrcaCliAdapter)
                self.assertEqual(ch[2]._binary, "${ORCA_BIN}")
            elif role == "dev":
                # DS-DEV-356 E1：dev 三项链（无 orca_cli）→ ch[2] 是链尾 fs_queue
                self.assertIsInstance(ch[1], ZcodeAppAdapter)
                self.assertEqual(ch[1]._binary, "${ZCODE_BIN}")
                self.assertIsInstance(ch[2], FsQueueAdapter)
            elif role == "de":
                self.assertIsInstance(ch[1], ZcodeAppAdapter)
                self.assertEqual(ch[1]._binary, "${ZCODE_BIN}")
            elif role == "ar":
                # DS-DEV-361 M2/M3：ar 三项链（oneshot 链首 + app 兜底 + fs_queue 链尾）
                self.assertIsInstance(ch[1], ZcodeAppAdapter)
                self.assertEqual(ch[1]._binary, "${ZCODE_BIN}")
                self.assertIsInstance(ch[2], FsQueueAdapter)

    def test_e7_missing_binary_falls_to_fs_queue(self):
        ch, _w = self.chain(
            "roles:\n  dev:\n    adapters:\n"
            "      - {type: zcode_app, session: \"${FT_DEV_SESSION}\"}\n"
            "      - {type: fs_queue}\nfallback: fs_queue\n",
            env={"FT_DEV_SESSION": "sess_abc"})
        with mock.patch.dict(os.environ, {"FT_ZCODE_APP_SERVER_CMD": "",
                                          "ZCODE_APP_BIN": ""}):
            with mock.patch.object(shutil, "which", return_value=None):
                final, results = deliver_via_chain(ch, "dev", "DS-DEV-901", "/abs/x.md", "dev")
        self.assertEqual([r.channel for r in results], ["zcode_app", "fs_queue"])
        self.assertFalse(results[0].retryable)
        self.assertTrue(final.ok)

    def test_r5_broken_yaml_still_fallback(self):
        ch, warns = self.chain("roles: [ { 坏语法")
        self.assertEqual([a.name for a in ch], ["fs_queue"])
        self.assertTrue(any("解析失败" in w for w in warns), warns)

    def test_r5_session_env_missing_skips_adapter(self):
        ch, warns = self.chain(
            "roles:\n  dev:\n    adapters:\n"
            "      - {type: zcode_app, binary: \"${ZCODE_BIN}\", session: \"${FT_NOPE}\"}\n")
        self.assertEqual([a.name for a in ch], ["fs_queue"])
        self.assertTrue(any("FT_NOPE" in w and "未定义" in w for w in warns), warns)

    def test_unknown_type_still_placeholder(self):
        """未注册且无同名模块的类型仍回落占位。DS-DEV-330 P1-1 起 orca_cli 已是
        真实注册通道（PM-1382），换用 never_registered 作未知样本。"""
        ch, _w = self.chain(
            "roles:\n  dev:\n    adapters:\n      - {type: never_registered}\nfallback: fs_queue\n")
        self.assertEqual([a.name for a in ch], ["unimplemented:never_registered", "fs_queue"])

    def test_e8_platform_names_only_in_zcode_modules(self):
        """静态面：adapters/ 下除 zcode_*.py 与 orca_cli.py 外，平台专名零命中（含 loader.py）。

        PM-1382 白名单授权：orca_cli 是合法注册通道（DS-DEV-330 P1-1），
        其模块含 "orca" 属预期；trae/workbuddy/mira/dsh 零命中守卫强度不降。
        """
        allow = {"zcode_cli.py", "zcode_app.py", "zcode_oneshot.py", "orca_cli.py"}
        for p in sorted(ADAPTERS_DIR.glob("*.py")):
            if p.name in allow:
                continue
            low = p.read_text(encoding="utf-8").lower()
            for w in PLATFORM_WORDS:
                self.assertNotIn(w, low, f"{p.name} 含平台专名 {w}")
        # 白名单模块仍须零命中其余平台专名（orca_cli.py 不得出现 trae 等）
        for p in (ADAPTERS_DIR / "orca_cli.py",):
            low = p.read_text(encoding="utf-8").lower()
            for w in PLATFORM_WORDS:
                if w == "orca":
                    continue
                self.assertNotIn(w, low, f"{p.name} 含平台专名 {w}")

    def test_e8_no_absolute_paths_in_adapters(self):
        for p in sorted(ADAPTERS_DIR.glob("*.py")):
            s = p.read_text(encoding="utf-8")
            self.assertNotIn("/home/", s, p.name)



if __name__ == "__main__":
    unittest.main(verbosity=2)
