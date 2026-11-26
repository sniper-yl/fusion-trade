#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DEV-022 · de065-bmonitor Linux 兼容 + 冻结闸（monitor-only）单元测试。

覆盖派单 §二 R-1/R-2/R-3：
  ① 冻结时：探测成功且连续达标，也不调用 start_b_family / kill_b_family / 进程探测；
  ② 解冻时：连续恢复达标后调用一次 start_b_family；
  ③ Linux 进程形态：start_b_family 用 start_new_session 建独立进程组，
     kill_b_family 走 os.killpg(os.getpgid(pid), SIGTERM)；
  ④ 冻结判定优先级：env → freeze_state.json → 默认 true（文件缺失/损坏 fail-closed）。

不依赖 baostock 网络：probe/进度读取全部注入 mock。
写法用 stdlib unittest（本机 .venv 无 pytest；pytest 仍可直接收集本文件）。
"""
import json
import os
import signal
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scripts.de065_baostock_monitor as S  # noqa: E402


DONE_FROZEN = 305_840   # DS-DE-090 冻结水位（88.19%），恒 < TOTAL_JOBS


def _fresh_state():
    return {
        "started_at": "2026-11-26T00:00:00+08:00",
        "mode": "probe",
        "frozen": False,
        "consec_fail": 0,
        "consec_ok": 0,
        "abnormal_marked": False,
        "abnormal_since": None,
        "b_pid": None,
        "b_started_at": None,
        "b_restarts": 0,
        "last_probe_detail": None,
        "last_done": None,
        "stall_rounds": 0,
        "last_round_at": "2026-11-26T00:00:00+08:00",
        "completed": False,
    }


@contextmanager
def no_side_effects():
    """禁掉真实日志/状态落盘（不写 data/de065）。"""
    with mock.patch.object(S, "log_write", lambda msg: None), \
            mock.patch.object(S, "save_state", lambda st: None):
        yield


class _Recorder:
    def __init__(self, ret=None):
        self.calls = []
        self.ret = ret

    def __call__(self, *a, **kw):
        self.calls.append((a, kw))
        return self.ret


def _run_round(st, frozen, *, ok=True, done=DONE_FROZEN,
               starter=None, killer=None, running_probe=None):
    starter = starter or _Recorder(ret=4242)
    killer = killer or _Recorder()
    running_probe = running_probe or _Recorder(ret=False)
    stop = S.run_round(
        st, frozen,
        probe=lambda: (ok, "ok pubDate=2025-03-30"),
        done_reader=lambda: (done, {}),
        running_probe=running_probe,
        starter=starter,
        killer=killer,
    )
    return stop, starter, killer, running_probe


# ---------------------------------------------------------------------------
# ① 冻结：只探测不续跑
# ---------------------------------------------------------------------------
class TestFrozenNoAction(unittest.TestCase):
    def test_frozen_never_starts_b_family(self):
        st = _fresh_state()

        def _forbidden_probe(pid):
            raise AssertionError("冻结时不得探测 B 族进程")

        starter, killer = _Recorder(ret=4242), _Recorder()
        with no_side_effects():
            for _ in range(5):  # 远超 RECOVER_NEED，仍不得拉起
                S.run_round(
                    st, True,
                    probe=lambda: (True, "ok"),
                    done_reader=lambda: (DONE_FROZEN, {}),
                    running_probe=_forbidden_probe,
                    starter=starter,
                    killer=killer,
                )

        self.assertEqual(starter.calls, [])
        self.assertEqual(killer.calls, [])
        self.assertIsNone(st["b_pid"])
        self.assertEqual(st["b_restarts"], 0)
        self.assertEqual(st["consec_ok"], 5)
        # 冻结期间探测/进度仍照常更新，供 de152/人工观察
        self.assertEqual(st["last_done"], DONE_FROZEN)
        self.assertEqual(st["last_probe_detail"], "ok")

    def test_frozen_still_records_failures(self):
        st = _fresh_state()
        with no_side_effects():
            for _ in range(S.FAIL_MARK):
                _run_round(st, True, ok=False)
        self.assertTrue(st["abnormal_marked"])
        self.assertEqual(st["consec_fail"], S.FAIL_MARK)


# ---------------------------------------------------------------------------
# ② 解冻：恢复达标后拉起一次
# ---------------------------------------------------------------------------
class TestUnfrozenStarts(unittest.TestCase):
    def test_unfrozen_starts_once_after_recover(self):
        st = _fresh_state()
        starter, killer = _Recorder(ret=4242), _Recorder()
        with no_side_effects():
            for _ in range(S.RECOVER_NEED - 1):
                _run_round(st, False, starter=starter, killer=killer)
            self.assertEqual(starter.calls, [])   # 未达恢复阈值不拉起

            _run_round(st, False, starter=starter, killer=killer)
        self.assertEqual(len(starter.calls), 1)   # 达标后拉起一次
        self.assertEqual(st["b_pid"], 4242)
        self.assertEqual(st["b_restarts"], 1)
        self.assertEqual(killer.calls, [])

    def test_unfrozen_probe_fail_never_starts(self):
        st = _fresh_state()
        starter = _Recorder(ret=4242)
        with no_side_effects():
            for _ in range(5):
                _run_round(st, False, ok=False, starter=starter)
        self.assertEqual(starter.calls, [])


# ---------------------------------------------------------------------------
# ③ Linux 进程形态：start_new_session / killpg
# ---------------------------------------------------------------------------
@unittest.skipIf(os.name == "nt", reason="POSIX 专属断言")
class TestPosixProcessControl(unittest.TestCase):
    def test_start_b_family_uses_new_session(self):
        captured = {}

        class _FakePopen:
            pid = 777

            def __init__(self, args, **kwargs):
                captured["args"] = args
                captured["kwargs"] = kwargs

        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(S, "B_TASKLOG", str(Path(td) / "b_task.log")), \
                mock.patch.object(S.subprocess, "Popen", _FakePopen):
            self.assertEqual(S.start_b_family(), 777)

        self.assertEqual(captured["args"][1:], ["-u", S.B_SCRIPT])
        self.assertIs(captured["kwargs"].get("start_new_session"), True)
        self.assertNotIn("creationflags", captured["kwargs"])

    def test_linux_has_no_create_new_process_group(self):
        """回归：Linux 上不得解析 subprocess.CREATE_NEW_PROCESS_GROUP（AttributeError 根因）。"""
        self.assertFalse(hasattr(S.subprocess, "CREATE_NEW_PROCESS_GROUP"))

    def test_kill_b_family_uses_killpg(self):
        calls = {}
        with mock.patch.object(S.os, "getpgid", lambda pid: 9000 + pid), \
                mock.patch.object(S.os, "killpg",
                                  lambda pgid, sig: calls.update(pgid=pgid, sig=sig)):
            S.kill_b_family(123)
        self.assertEqual(calls, {"pgid": 9123, "sig": signal.SIGTERM})

    def test_b_process_running_posix(self):
        with mock.patch.object(S.os, "kill", lambda pid, sig: None):
            self.assertTrue(S.b_process_running(123))
        self.assertFalse(S.b_process_running(None))

        def _gone(pid, sig):
            raise ProcessLookupError

        with mock.patch.object(S.os, "kill", _gone):
            self.assertFalse(S.b_process_running(123))


# ---------------------------------------------------------------------------
# ④ 冻结判定优先级：env → file → 默认 true（fail-closed）
# ---------------------------------------------------------------------------
def _env_without_freeze_var():
    return {k: v for k, v in os.environ.items() if k != "DE065_B_FAMILY_FROZEN"}


class TestResolveFreeze(unittest.TestCase):
    def test_default_frozen_when_nothing(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, _env_without_freeze_var(), clear=True), \
                mock.patch.object(S, "FREEZE", str(Path(td) / "missing.json")):
            self.assertEqual(S.resolve_freeze(), (True, "DS-DE-090", "default"))

    def test_file_unfrozen(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, _env_without_freeze_var(), clear=True):
            p = Path(td) / "freeze_state.json"
            p.write_text(json.dumps({"frozen": False, "reason": "USER-UNFREEZE"}),
                         encoding="utf-8")
            with mock.patch.object(S, "FREEZE", str(p)):
                self.assertEqual(S.resolve_freeze(), (False, "USER-UNFREEZE", "file"))

    def test_env_overrides_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "freeze_state.json"
            p.write_text(json.dumps({"frozen": True, "reason": "DS-DE-090"}),
                         encoding="utf-8")
            with mock.patch.object(S, "FREEZE", str(p)), \
                    mock.patch.dict(os.environ, {"DE065_B_FAMILY_FROZEN": "0"}):
                frozen, reason, source = S.resolve_freeze()
                self.assertFalse(frozen)
                self.assertEqual(source, "env")
            with mock.patch.object(S, "FREEZE", str(p)), \
                    mock.patch.dict(os.environ, {"DE065_B_FAMILY_FROZEN": "1"}):
                self.assertTrue(S.resolve_freeze()[0])

    def test_malformed_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, _env_without_freeze_var(), clear=True):
            p = Path(td) / "freeze_state.json"
            p.write_text("{not json", encoding="utf-8")
            with mock.patch.object(S, "FREEZE", str(p)):
                self.assertEqual(S.resolve_freeze(), (True, "DS-DE-090", "default"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
