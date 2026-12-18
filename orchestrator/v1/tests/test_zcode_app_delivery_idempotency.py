#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_zcode_app_delivery_idempotency.py
—— DS-DEV-342 zcode_app 投递可靠性收尾（缺陷① -32010 自动重试 / 缺陷② 发送端幂等）

覆盖派单 §二.3：
  ① -32010 → 一次 `session/lifecycle/restart` + 重投一次成功；
     重投仍失败 / restart 失败 → 降级 ok=False（retryable=True），**有界不循环**；
     非 -32010 的 `_ProtocolError` 原样上抛（fail-closed 分流不被放宽）。
  ② 同 (role, task_id, sha256(content)) 第二次投递 → `skipped_duplicate=True` 且
     **不再发 session/send**；不同内容 / 不同 role / 不同 task → 正常发送；
     失败投递不记指纹（否则后续合法补投被误抑制）。

全部用例强制 `FT_ZCODE_MODE=inline`（免受 shell 里 FT_ZCODE_MODE=host 的环境泄漏影响），
并把 `safeio.V1_ROOT` 指到临时目录（dedup.json / deliver.jsonl 落在沙箱，不污染生产 state）。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_zcode_app_delivery_idempotency
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent      # orchestrator/v1
sys.path.insert(0, str(BASE))

import safeio                                       # noqa: E402
from adapters import zcode_app                      # noqa: E402
from adapters.base import DeliveryResult            # noqa: E402
from adapters.zcode_app import (ZcodeAppAdapter,    # noqa: E402
                                _ProtocolError, _dedup_hit, _dedup_load,
                                _dedup_record, _is_prompt_running,
                                _send_with_32010_retry)

# ---- ①：假 client（纯内存，不拉进程）----------------------------------------


class _FakeClient:
    """按脚本回放 request 结果：值为 Exception 则抛出，否则作为响应返回。"""

    def __init__(self, script: list) -> None:
        self.script = list(script)
        self.calls: list[tuple[str, dict]] = []

    def request(self, method: str, params: dict, timeout=None) -> dict:
        self.calls.append((method, dict(params)))
        if not self.script:
            raise AssertionError(f"脚本已用尽但被调用：{method}")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def methods(self) -> list[str]:
        return [m for m, _ in self.calls]


OK_SEND = {"accepted": True, "sessionId": "s1", "stateRevision": 7}
ERR_32010 = _ProtocolError(-32010, "A prompt is already running for this session")
ERR_32010_TEXT = _ProtocolError(None, "-32010: A prompt is already running for this session")
ERR_NOT_FOUND = _ProtocolError(-32001, "Session not found: s1")


class TestPromptRunningDetect(unittest.TestCase):
    """-32010 识别：错误码优先、消息串兜底；不得误吞 session_not_found。"""

    def test_a01_code_match(self):
        self.assertTrue(_is_prompt_running(ERR_32010))

    def test_a02_message_only_match(self):
        """实测宿主把码拼进 message、code 为 None（见 state/zcode_app/dev/resp.jsonl）。"""
        self.assertTrue(_is_prompt_running(ERR_32010_TEXT))

    def test_a03_not_found_is_not_prompt_running(self):
        self.assertFalse(_is_prompt_running(ERR_NOT_FOUND))

    def test_a04_other_code_not_matched(self):
        self.assertFalse(_is_prompt_running(_ProtocolError(-320101, "unrelated")))
        self.assertFalse(_is_prompt_running(_ProtocolError(None, "timeout")))


class TestSendWith32010Retry(unittest.TestCase):
    """缺陷①：有界自愈（最多 restart 1 次 + 重投 1 次），失败不伪造 accepted。"""

    def test_b01_first_send_ok_no_restart(self):
        c = _FakeClient([OK_SEND])
        resp, note = _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(resp, OK_SEND)
        self.assertEqual(note, "")
        self.assertEqual(c.methods(), ["session/send"])

    def test_b02_restart_then_resend_ok(self):
        c = _FakeClient([ERR_32010, {"ok": True}, OK_SEND])
        resp, note = _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(resp, OK_SEND)
        self.assertIn("成功", note)
        self.assertEqual(c.methods(),
                         ["session/send", "session/lifecycle/restart", "session/send"])
        self.assertEqual(c.calls[1][1], {"sessionId": "s1"})

    def test_b03_message_only_error_also_retries(self):
        c = _FakeClient([ERR_32010_TEXT, {"ok": True}, OK_SEND])
        resp, note = _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(resp, OK_SEND)
        self.assertIn("-32010", note)

    def test_b04_resend_still_fails_is_bounded(self):
        """重投仍 -32010 → ({}, note)，且**不再第二次 restart**（有界）。"""
        c = _FakeClient([ERR_32010, {"ok": True}, ERR_32010])
        resp, note = _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(resp, {})
        self.assertIn("仍失败", note)
        self.assertEqual(c.methods(),
                         ["session/send", "session/lifecycle/restart", "session/send"])
        self.assertEqual(c.methods().count("session/lifecycle/restart"), 1)

    def test_b05_restart_failure_degrades(self):
        c = _FakeClient([ERR_32010, ConnectionError("EOF")])
        resp, note = _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(resp, {})
        self.assertIn("ConnectionError", note)
        self.assertEqual(c.methods(), ["session/send", "session/lifecycle/restart"])

    def test_b06_non_32010_re_raises_unchanged(self):
        """非 -32010 原样上抛：调用方 fail-closed 分流（永久/降级）不被放宽。"""
        c = _FakeClient([ERR_NOT_FOUND])
        with self.assertRaises(_ProtocolError) as ctx:
            _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(ctx.exception.code, -32001)
        self.assertEqual(c.methods(), ["session/send"])

    def test_b07_timeout_error_re_raises(self):
        c = _FakeClient([_ProtocolError(None, "timeout")])
        with self.assertRaises(_ProtocolError):
            _send_with_32010_retry(c, "s1", "内容A")
        self.assertEqual(c.methods(), ["session/send"])


# ---- ②：dedup 指纹表（小状态文件）-------------------------------------------


class _Sandbox(unittest.TestCase):
    """把 V1_ROOT 指到临时目录 + 强制 inline，避免读/写生产 state 与宿主通道。"""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="d342_"))
        p = mock.patch.object(safeio, "V1_ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        e = mock.patch.dict(os.environ, {"FT_ZCODE_MODE": "inline",
                                         "FT_ZCODE_DEDUP_S": "600",
                                         "FT_ZCODE_HOLD_S": "0.2"}, clear=False)
        e.start()
        self.addCleanup(e.stop)
        self.dedup_file = self.root / "state" / "zcode_app" / "dedup.json"


class TestDedupStore(_Sandbox):

    def test_c01_record_then_hit(self):
        self.assertIsNone(_dedup_hit("dev", "DS-DEV-342", "内容A"))
        _dedup_record("dev", "DS-DEV-342", "内容A", stage="check",
                      turn_state="accepted", via="inline")
        hit = _dedup_hit("dev", "DS-DEV-342", "内容A")
        self.assertIsNotNone(hit)
        self.assertEqual(hit["turn_state"], "accepted")
        self.assertEqual(hit["via"], "inline")
        self.assertTrue(self.dedup_file.exists())

    def test_c02_key_dims_are_independent(self):
        _dedup_record("dev", "T1", "内容A", stage="check", turn_state="accepted")
        self.assertIsNone(_dedup_hit("dev", "T1", "内容B"))   # 内容不同
        self.assertIsNone(_dedup_hit("qa", "T1", "内容A"))    # role 不同
        self.assertIsNone(_dedup_hit("dev", "T2", "内容A"))   # task 不同
        self.assertIsNotNone(_dedup_hit("dev", "T1", "内容A"))

    def test_c03_window_expiry_reopens_delivery(self):
        _dedup_record("dev", "T1", "内容A", stage="check", turn_state="accepted")
        obj = json.loads(self.dedup_file.read_text(encoding="utf-8"))
        for rec in obj["entries"].values():
            rec["at"] = rec["at"] - 700            # 越过 600s 窗口
        self.dedup_file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertIsNone(_dedup_hit("dev", "T1", "内容A"))

    def test_c04_zero_window_disables_dedup(self):
        """FT_ZCODE_DEDUP_S=0 → 立即可重投（逃生阀，运维不用改代码即可关幂等）。"""
        with mock.patch.dict(os.environ, {"FT_ZCODE_DEDUP_S": "0"}):
            _dedup_record("dev", "T1", "内容A", stage="check", turn_state="accepted")
            rec = _dedup_load()[next(iter(_dedup_load()))]
            rec["at"] = rec["at"] - 1
            self.dedup_file.write_text(json.dumps({"version": 1, "entries": _dedup_load()}),
                                       encoding="utf-8")
            self.assertIsNone(_dedup_hit("dev", "T1", "内容A"))

    def test_c05_corrupt_or_missing_file_is_not_fatal(self):
        self.assertIsNone(_dedup_hit("dev", "T1", "内容A"))   # 文件不存在
        self.dedup_file.parent.mkdir(parents=True, exist_ok=True)
        self.dedup_file.write_text("{坏 json", encoding="utf-8")
        self.assertIsNone(_dedup_hit("dev", "T1", "内容A"))
        _dedup_record("dev", "T1", "内容A", stage="check", turn_state="accepted")
        self.assertIsNotNone(_dedup_hit("dev", "T1", "内容A"))  # 坏文件被重建

    def test_c06_entries_are_bounded(self):
        with mock.patch.object(zcode_app, "DEDUP_MAX_ENTRIES", 3):
            for i in range(6):
                _dedup_record("dev", f"T{i}", f"内容{i}", stage="check",
                              turn_state="accepted")
            entries = _dedup_load()
        self.assertLessEqual(len(entries), 3)
        self.assertIsNotNone(_dedup_hit("dev", "T5", "内容5"))   # 最新保留

    def test_c07_no_db_or_minute_library_touched(self):
        """状态只落 state/zcode_app/dedup.json（禁写生产库 / 禁扫分钟线库）。"""
        _dedup_record("dev", "T1", "内容A", stage="check", turn_state="accepted")
        files = sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                       if p.is_file())
        self.assertEqual(files, [str(Path("state") / "zcode_app" / "dedup.json")])


# ---- 集成：假 app-server 真走 inline 通道 ------------------------------------

FAKE_342 = r'''#!/usr/bin/env python3
import json, os, sys
MODE = os.environ.get("FT_FAKE_MODE", "ok")   # ok|prompt_running|prompt_running_stuck|notfound
LOG = os.environ.get("FT_FAKE_LOG")
SID = os.environ.get("FT_FAKE_SESSION", "sess_fake")
state = {"restarts": 0}
def log(obj):
    if LOG:
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
def out(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n"); sys.stdout.flush()
while True:
    line = sys.stdin.readline()
    if not line:
        break
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        break
    mid, method = msg.get("id"), msg.get("method")
    if "method" not in msg:
        continue
    log({"method": method, "params": msg.get("params") or {}})
    if mid is None:
        continue
    if method in ("initialize", "session/start", "session/resume", "session/status",
                  "session/interrupt", "host/features"):
        if method == "session/resume" and MODE == "notfound":
            out({"id": mid, "error": {"code": -32001, "message": "Session not found: x"}})
        else:
            out({"id": mid, "result": {"ok": True, "sessionId": SID, "protocol": "zcode/v1"}})
        continue
    if method == "session/lifecycle/restart":
        state["restarts"] += 1
        out({"id": mid, "result": {"ok": True, "restarted": True}})
        continue
    if method == "session/send":
        if MODE == "prompt_running" and state["restarts"] == 0:
            out({"id": mid, "error": {"code": -32010,
                 "message": "A prompt is already running for this session"}})
            continue
        if MODE == "prompt_running_stuck":
            out({"id": mid, "error": {"code": -32010,
                 "message": "A prompt is already running for this session"}})
            continue
        out({"id": mid, "result": {"accepted": True, "sessionId": SID, "stateRevision": 1}})
        continue
    out({"id": mid, "result": {}})
'''


class TestInlineIntegration(_Sandbox):

    def setUp(self) -> None:
        super().setUp()
        self.script = self.root / "fake_app342.py"
        self.script.write_text(FAKE_342, encoding="utf-8")
        self.log = self.root / "app_log.jsonl"
        self.sent = lambda: [r["method"] for r in self.reads() if r.get("method")]
        self.reads = lambda: [json.loads(x) for x in
                              self.log.read_text(encoding="utf-8").splitlines()
                              if x.strip()] if self.log.exists() else []

    def make(self, mode: str) -> ZcodeAppAdapter:
        e = mock.patch.dict(os.environ, {"FT_FAKE_MODE": mode,
                                         "FT_FAKE_LOG": str(self.log),
                                         "FT_FAKE_SESSION": "sess_fake"}, clear=False)
        e.start()
        self.addCleanup(e.stop)
        return ZcodeAppAdapter(session="sess_fake", timeout=5, cwd=self.root,
                               command=[sys.executable, str(self.script)])

    def test_d01_32010_recovers_end_to_end(self):
        ad = self.make("prompt_running")
        r = ad.deliver("dev", "DS-DEV-342", "虚拟团队/流转/派单-DS-DEV-342-x.md", "check")
        self.assertTrue(r.ok, r.detail)
        self.assertNotEqual(r.turn_state, "killed")
        self.assertIn("-32010", r.detail)                 # 自愈留痕在回执里
        self.assertEqual(self.sent().count("session/send"), 2)
        self.assertEqual(self.sent().count("session/lifecycle/restart"), 1)

    def test_d02_stuck_32010_degrades_without_fake_accept(self):
        ad = self.make("prompt_running_stuck")
        r = ad.deliver("dev", "DS-DEV-342", "虚拟团队/流转/派单-DS-DEV-342-x.md", "check")
        self.assertFalse(r.ok)                            # 禁置假 accepted
        self.assertTrue(r.retryable)                      # → 降级 fs_queue
        self.assertIn("-32010", r.detail)
        self.assertEqual(self.sent().count("session/send"), 2)
        self.assertEqual(self.sent().count("session/lifecycle/restart"), 1)  # 有界

    def test_d03_same_content_second_delivery_not_sent(self):
        ad = self.make("ok")
        pointer = "虚拟团队/流转/派单-DS-DEV-342-x.md"
        first = ad.deliver("dev", "DS-DEV-342", pointer, "check")
        self.assertTrue(first.ok, first.detail)
        self.assertFalse(first.skipped_duplicate)
        self.assertEqual(self.sent().count("session/send"), 1)
        second = ad.deliver("dev", "DS-DEV-342", pointer, "check")
        self.assertTrue(second.ok)
        self.assertTrue(second.skipped_duplicate)
        self.assertIn("不再发 session/send", second.detail)
        self.assertEqual(self.sent().count("session/send"), 1)   # 关键：没再发

    def test_d04_different_content_still_sent(self):
        ad = self.make("ok")
        self.assertTrue(ad.deliver("dev", "DS-DEV-342",
                                   "虚拟团队/流转/派单-DS-DEV-342-x.md", "check").ok)
        r = ad.deliver("dev", "DS-DEV-342",
                       "虚拟团队/流转/派单-DS-DEV-342-y.md", "check")
        self.assertTrue(r.ok)
        self.assertFalse(r.skipped_duplicate)
        self.assertEqual(self.sent().count("session/send"), 2)

    def test_d05_duplicate_skipped_survives_new_process(self):
        """指纹落盘 → 新实例（下一次 cron 进程）仍能判重。"""
        ad1 = self.make("ok")
        pointer = "虚拟团队/流转/派单-DS-DEV-342-x.md"
        self.assertTrue(ad1.deliver("dev", "DS-DEV-342", pointer, "check").ok)
        ad2 = self.make("ok")
        r = ad2.deliver("dev", "DS-DEV-342", pointer, "check")
        self.assertTrue(r.skipped_duplicate)
        self.assertEqual(self.sent().count("session/send"), 1)

    def _sent_send(self) -> list[str]:
        """只数 session/send 调用（排除握手如 session/resume）。"""
        return [r["method"] for r in self.reads()
                if r.get("method") == "session/send"]

    def test_d06_failed_delivery_not_fingerprinted(self):
        """失败不记指纹：同内容下次仍会真投递（否则卡死在判重上）。"""
        broken = self.make("notfound")
        r1 = broken.deliver("dev", "DS-DEV-900", "虚拟团队/流转/派单-DS-DEV-900-x.md", "check")
        self.assertFalse(r1.ok)
        self.assertEqual(self._sent_send(), [])                 # 连 send 都没发生
        good = self.make("ok")
        r2 = good.deliver("dev", "DS-DEV-900", "虚拟团队/流转/派单-DS-DEV-900-x.md", "check")
        self.assertTrue(r2.ok, r2.detail)
        self.assertFalse(r2.skipped_duplicate)
        self.assertEqual(self._sent_send().count("session/send"), 1)

    def test_d07_dedup_event_is_logged(self):
        """判重不得静默：state/zcode_app/deliver.jsonl 有 dedup_skip 留痕。"""
        ad = self.make("ok")
        pointer = "虚拟团队/流转/派单-DS-DEV-342-x.md"
        ad.deliver("dev", "DS-DEV-342", pointer, "check")
        ad.deliver("dev", "DS-DEV-342", pointer, "check")
        events = self.root / "state" / "zcode_app" / "deliver.jsonl"
        self.assertTrue(events.exists())
        kinds = [json.loads(x)["kind"] for x in
                 events.read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertIn("dedup_skip", kinds)


class TestResultShape(unittest.TestCase):
    """DeliveryResult 新字段默认值不破既有构造（旧通道零改动兼容）。"""

    def test_e01_skipped_duplicate_defaults_false(self):
        r = DeliveryResult(ok=True, channel="zcode_app")
        self.assertFalse(r.skipped_duplicate)

    def test_e02_positional_compat(self):
        r = DeliveryResult(True, "zcode_app", "d", False)
        self.assertEqual((r.ok, r.channel, r.detail, r.retryable),
                         (True, "zcode_app", "d", False))
        self.assertFalse(r.skipped_duplicate)


if __name__ == "__main__":
    unittest.main()
