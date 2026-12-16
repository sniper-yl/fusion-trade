#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_delivery_watch.py —— DS-DEV-336 投递失败兜底告警测试

覆盖派单 §一.2.2 五项实现要求 + §三判据 3/4：
  W1 连续 N=3 触发（2 轮不触发、3 轮触发）
  W2 中性事件不误报（backoff / drift / not_push_type 占比实测 74.7% 的来源，必须排除）
  W3 delivered 清零（恢复后旧片段不再告警；新片段可再告）
  W4 幂等（同一片段只告警一次，多跑若干轮不重复写）
  W5 告警内容五要素（单号/角色/轮数/错误摘要/建议动作）
  W6 no_adapter / no_role 计入连续失败
  W7 陈旧护栏（max_age 之外不告警）
  W8 只读性（scan 不产生任何写；main --dry-run 不落 alarm.jsonl）
  W9 端到端（临时根目录落 wakeup.jsonl → 非 dry-run 写 alarm.jsonl 恰 1 条）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_delivery_watch
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
import sys  # noqa: E402
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import delivery_watch as dw  # noqa: E402


def ev(task, event, at, *, stage="check", role="dev", reason=None, detail=None,
       channel=None, attempts=None):
    row = {"at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "task_id": task,
           "stage": stage, "role": role, "event": event}
    if reason is not None:
        row["reason"] = reason
    if detail is not None:
        row["detail"] = detail
    if channel is not None:
        row["channel"] = channel
    if attempts is not None:
        row["attempts"] = attempts
    return row


class _FrozenDateTime(datetime):
    """冻结 datetime.now() —— DS-DEV-338 去日期炸弹。

    scan()/main() 未传 now 时走 datetime.now(timezone.utc)，夹具却把
    事件钉在硬编码 t0，于是测试在 t0+6h 后必红。统一把时钟钉在
    t0+1h：默认片段可告警，W7 陈旧护栏测试仍各自传显式 now 判龄。
    """

    frozen = None

    @classmethod
    def now(cls, tz=None):
        base = cls.frozen or datetime.now(timezone.utc)
        return base if tz is None else base.astimezone(tz)


class WatchSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_dwatch_")
        self.root = Path(self._tmp.name)
        (self.root / "state").mkdir(parents=True, exist_ok=True)
        self.t0 = datetime(2026, 12, 16, 0, 0, 0, tzinfo=timezone.utc)
        _FrozenDateTime.frozen = self.t0 + timedelta(hours=1)
        self._orig_datetime = dw.datetime
        dw.datetime = _FrozenDateTime
        self.addCleanup(setattr, _FrozenDateTime, "frozen", None)
        self.addCleanup(setattr, dw, "datetime", self._orig_datetime)
        p = mock.patch.object(safeio, "V1_ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def now(self):
        """统一判龄时钟：t0+1h（落在 6h 窗口内，与 _FrozenDateTime 一致）。"""
        return self.t0 + timedelta(hours=1)

    def fail_run(self, task, k, *, start=None, **kw):
        """k 连败（每 5 分钟一轮）。"""
        start = start if start is not None else self.t0
        return [ev(task, "failed", start + timedelta(minutes=5 * i), **kw) for i in range(k)]

    def write_wake(self, rows):
        (self.root / "state" / "wakeup.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    def read_alarm(self):
        p = self.root / "state" / "alarm.jsonl"
        if not p.is_file():
            return []
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


class TestDeliveryWatch(WatchSandbox):

    # ---- W1 阈值 ----------------------------------------------------------
    def test_w1_threshold_three(self):
        for k, expect in ((1, 0), (2, 0), (3, 1), (5, 1)):
            with self.subTest(k=k):
                got = dw.scan(self.fail_run("DS-DEV-900", k), n=3, alarm_rows=[], now=self.now())
                self.assertEqual(len(got), expect, f"{k} 连败应命中 {expect}")
                if expect:
                    self.assertEqual(got[0]["count"], k)

    # ---- W2 中性事件 ------------------------------------------------------
    def test_w2_neutral_events_not_counted(self):
        rows = self.fail_run("DS-DEV-901", 2)
        for i, reason in enumerate(["backoff", "drift", "not_push_type", "dry_run"]):
            rows.append(ev("DS-DEV-901", "skipped", self.t0 + timedelta(minutes=5 * (3 + i)),
                           reason=reason))
        got = dw.scan(rows, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(got, [], "中性 skipped 不得计入连续失败（backoff 实测占 74.7%）")

    def test_w2b_pure_backoff_never_alerts(self):
        rows = [ev("DS-DEV-902", "skipped", self.t0 + timedelta(minutes=5 * i), reason="backoff")
                for i in range(12)]
        self.assertEqual(dw.scan(rows, n=3, alarm_rows=[], now=self.now()), [])

    def test_w2c_neutral_does_not_break_streak(self):
        """backoff 夹在失败之间时不切断片段（片段身份仍按首条失败）。"""
        rows = [ev("DS-DEV-903", "failed", self.t0, detail="x"),
                ev("DS-DEV-903", "skipped", self.t0 + timedelta(minutes=5), reason="drift"),
                ev("DS-DEV-903", "failed", self.t0 + timedelta(minutes=10), detail="y"),
                ev("DS-DEV-903", "failed", self.t0 + timedelta(minutes=15), detail="z")]
        got = dw.scan(rows, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["count"], 3)

    # ---- W3 清零 ----------------------------------------------------------
    def test_w3_delivered_resets(self):
        rows = self.fail_run("DS-DEV-904", 4)
        rows.append(ev("DS-DEV-904", "delivered", self.t0 + timedelta(minutes=20),
                       channel="zcode_app"))
        self.assertEqual(dw.scan(rows, n=3, alarm_rows=[], now=self.now()), [], "恢复后不得再告警")

    def test_w3b_new_episode_after_recovery_alerts_again(self):
        rows = self.fail_run("DS-DEV-905", 3)
        rows.append(ev("DS-DEV-905", "delivered", self.t0 + timedelta(minutes=15),
                       channel="zcode_app"))
        again = self.fail_run("DS-DEV-905", 3, start=self.t0 + timedelta(minutes=20))
        rows += again
        first_pass = dw.scan(rows[:3], n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(first_pass), 1)
        # 把第一次告警记入 alarm_rows（模拟已落盘），第二次应报「新片段」
        emitted = [{"task": first_pass[0]["task_id"], "reasons": first_pass[0]["reasons"]}]
        second = dw.scan(rows, n=3, alarm_rows=emitted, now=self.now())
        self.assertEqual(len(second), 1, "恢复后再劣化应产生新片段告警")
        self.assertNotEqual(second[0]["episode"], first_pass[0]["episode"])

    # ---- W4 幂等 ----------------------------------------------------------
    def test_w4_idempotent_single_alert(self):
        rows = self.fail_run("DS-DEV-906", 3)
        first = dw.scan(rows, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(first), 1)
        emitted = [{"task": "DS-DEV-906", "reasons": first[0]["reasons"]}]
        for extra in range(4):
            more = self.fail_run("DS-DEV-906", 3 + extra)
            got = dw.scan(more, n=3, alarm_rows=emitted, now=self.now())
            self.assertEqual(got, [], f"第 {extra} 次重跑不得重复告警")

    # ---- W5 告警内容 ------------------------------------------------------
    def test_w5_reason_fields(self):
        rows = self.fail_run("DS-DEV-907", 3,
                             detail="sessionNotFound：Session not found: sess_deadbeef")
        got = dw.scan(rows, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(got), 1)
        blob = "\n".join(got[0]["reasons"])
        for needle in ("DS-DEV-907", "role=dev", "连续无delivered≥3轮", "实测连续 3 轮",
                       "sessionNotFound", "建议动作"):
            self.assertIn(needle, blob, f"告警缺要素 {needle}：{blob}")
        # 首因必须带 @kind（避开 alarm_notify 的 ROUTINE_KINDS 静默跳过）
        self.assertIn("@", got[0]["reasons"][0])
        self.assertEqual(got[0]["reasons"][0].split("@")[0], "delivery_stalled")
        # 且片段身份必须落在前 80 字内（alarm_notify 按首因前 80 字去重且永不过期）
        # DS-DEV-338：身份串由 t0 推导，不再硬编码日期（去日期炸弹，断言语义不变）
        self.assertIn(self.t0.strftime("%Y%m%dT%H%M%SZ"), got[0]["reasons"][0][:80],
                      "片段身份超出 80 字会被内容去重吞掉后续事故")

    def test_w5b_first_reason_unique_per_episode(self):
        """同一片段首因稳定；不同片段首因必须不同（否则被 notify 永久去重吞掉）。"""
        a = dw.scan(self.fail_run("DS-DEV-908", 3), n=3, alarm_rows=[], now=self.now())
        a2 = dw.scan(self.fail_run("DS-DEV-908", 6), n=3, alarm_rows=[], now=self.now())
        self.assertEqual(a[0]["reasons"][0], a2[0]["reasons"][0],
                         "同一片段（同一起点）首因必须一致，避免重复轰炸")
        later = self.fail_run("DS-DEV-908", 3)
        later += [ev("DS-DEV-908", "delivered", self.t0 + timedelta(minutes=15), channel="zcode_app")]
        later += self.fail_run("DS-DEV-908", 3, start=self.t0 + timedelta(minutes=20))
        b = dw.scan(later, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(b), 1)
        self.assertNotEqual(a[0]["reasons"][0], b[0]["reasons"][0],
                            "不同片段首因必须不同，否则第二次事故被永久去重吞掉")

    # ---- W6 送不出去 ------------------------------------------------------
    def test_w6_no_adapter_no_role_counted(self):
        rows = [ev("DS-DEV-909", "skipped", self.t0, reason="no_adapter"),
                ev("DS-DEV-909", "skipped", self.t0 + timedelta(minutes=5), reason="no_role"),
                ev("DS-DEV-909", "failed", self.t0 + timedelta(minutes=10), detail="boom")]
        got = dw.scan(rows, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["count"], 3)

    # ---- W7 陈旧护栏 ------------------------------------------------------
    def test_w7_max_age_guard(self):
        rows = self.fail_run("DS-DEV-910", 3)
        self.assertEqual(dw.scan(rows, n=3, now=self.t0 + timedelta(hours=7),
                                 max_age_sec=6 * 3600, alarm_rows=[]), [],
                         "超龄片段不应告警")
        self.assertEqual(len(dw.scan(rows, n=3, now=self.t0 + timedelta(hours=1),
                                     max_age_sec=6 * 3600, alarm_rows=[])), 1)
        self.assertEqual(len(dw.scan(rows, n=3, now=self.t0 + timedelta(days=9),
                                     max_age_sec=0, alarm_rows=[])), 1, "max_age=0 表示不限制")

    def test_w7b_grouping_is_per_task_stage_role(self):
        rows = self.fail_run("DS-DEV-911", 2) + self.fail_run("DS-DEV-912", 2)
        self.assertEqual(dw.scan(rows, n=3, alarm_rows=[], now=self.now()), [], "跨单不得累加")
        rows2 = self.fail_run("DS-DEV-911", 3) + self.fail_run("DS-DEV-911", 2, stage="test")
        got = dw.scan(rows2, n=3, alarm_rows=[], now=self.now())
        self.assertEqual(len(got), 1, "同单不同 stage 应分别计")

    # ---- W8 只读性 --------------------------------------------------------
    def test_w8_scan_is_read_only(self):
        self.write_wake(self.fail_run("DS-DEV-913", 3))
        before = sorted(p.name for p in (self.root / "state").iterdir())
        with contextlib.redirect_stdout(io.StringIO()):
            rc = dw.main(["--dry-run"])
        after = sorted(p.name for p in (self.root / "state").iterdir())
        self.assertEqual(before, after, "dry-run 不得新增/改动任何文件")
        self.assertEqual(self.read_alarm(), [])
        self.assertEqual(rc, 0)

    # ---- W9 端到端 --------------------------------------------------------
    def test_w9_end_to_end_writes_alarm_once(self):
        self.write_wake(self.fail_run("DS-DEV-914", 3, role="qa", stage="test",
                                      detail="sessionNotFound"))
        with contextlib.redirect_stdout(io.StringIO()):
            rc = dw.main([])
        self.assertEqual(rc, 10, "有新告警应返回 10 供看门狗识别")
        alarm = self.read_alarm()
        self.assertEqual(len(alarm), 1)
        self.assertEqual(alarm[0]["task"], "DS-DEV-914")
        self.assertIn("role=qa", "\n".join(alarm[0]["reasons"]))
        self.assertIn("stage=test", "\n".join(alarm[0]["reasons"]))
        # 再跑一轮（劣化到 4 轮）→ 不重复写
        self.write_wake(self.fail_run("DS-DEV-914", 4, role="qa", stage="test",
                                      detail="sessionNotFound"))
        with contextlib.redirect_stdout(io.StringIO()):
            rc2 = dw.main([])
        self.assertEqual(rc2, 0)
        self.assertEqual(len(self.read_alarm()), 1, "同片段只告警一次")

    def test_w9b_real_alarm_channel_reuse(self):
        """不注入 alarm_fn 时必须走 orchestrator.alarm（复用既有通道，不新造）。"""
        self.write_wake(self.fail_run("DS-DEV-915", 3))
        with mock.patch.object(safeio, "V1_ROOT", self.root):
            import orchestrator
            with contextlib.redirect_stdout(io.StringIO()):
                rc = dw.main([])
        self.assertEqual(rc, 10)
        alarm = self.read_alarm()
        self.assertEqual(len(alarm), 1)
        # 与 alarm() 既有字段形状一致：{at, task, reasons}
        self.assertEqual(sorted(alarm[0].keys()), ["at", "reasons", "task"])

    def test_w9c_empty_and_missing_log(self):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = dw.main([])
        self.assertEqual(rc, 0, "无 wakeup.jsonl 时静默 rc=0")

    def test_w9d_malformed_lines_skipped(self):
        p = self.root / "state" / "wakeup.jsonl"
        rows = self.fail_run("DS-DEV-916", 3)
        p.write_text("\n".join([json.dumps(rows[0]), "{坏行", "[]", json.dumps(rows[1]),
                                json.dumps(rows[2])]) + "\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = dw.main(["--json"])
        self.assertEqual(rc, 10, "坏行不得影响判定")


if __name__ == "__main__":
    unittest.main()
