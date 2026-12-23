#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev337.py —— DS-DEV-337 全自动流转剩余需求收口回归

覆盖派单 §三 验收门槛与 §三-B 五条反例：
  T1  max_wakes 跨 stage 清零 + clear_on_progress 推进清升级（R1）
  T2  退避计数与升级计数分离（backoff 不影响升级判定）
  T3  DONE 双路径回退 + naming_drift 告警（R4）
  T4  投递三态 / turn.killed 不计 delivered / inline 到点不 terminate（R3）
  T5  supervise 消费 escalations → esc=N + digest 折叠
  T7  clean_done_inbox 只清已结案、在办保留
  T8  load_chain 探活剔除 dead、fallback 仍在、needs_attention 保留
  T9  降级 / 升级 / 红线三场演练断言

运行：cd orchestrator/v1 && python3 -m unittest tests.test_dev337 -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import v1bridge  # noqa: E402
import supervise  # noqa: E402

sys.path.insert(0, str(BASE / "adapters"))
import wakeup  # noqa: E402  (wakeup 内部已 insert，这里显式保序)
from adapters import loader  # noqa: E402


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _V1Sandbox(unittest.TestCase):
    """公共沙箱：state/ + tasks/ + sessions/ + 可注入时钟。"""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="ft337_"))
        (self.root / "state" / "hold").mkdir(parents=True)
        (self.root / "state" / "receipts").mkdir(parents=True)
        (self.root / "state" / "done_inbox").mkdir(parents=True)
        (self.root / "state" / "zcode_app").mkdir(parents=True)
        (self.root / "tasks" / "check").mkdir(parents=True)
        (self.root / "tasks" / "dev").mkdir(parents=True)
        (self.root / "tasks" / "test").mkdir(parents=True)
        (self.root / "tasks" / "pm-review").mkdir(parents=True)
        (self.root / "tasks" / "done").mkdir(parents=True)
        (self.root / "tasks" / "archive").mkdir(parents=True)
        for r in ("dev", "qa", "pm"):
            (self.root / "sessions" / r).mkdir(parents=True)
        # D5/D7：交付件查找统一走 three_read.AUTHORITY["flow"]（与 orchestrator._flow_dir 同源）
        flow = self.root / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        import three_read
        self._patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(wakeup, "_v1_root", lambda: self.root),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
            mock.patch.object(three_read, "AUTHORITY",
                              {**three_read.AUTHORITY, "flow": flow}),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        shutil.rmtree(self.root, ignore_errors=True)

    def jsonl(self, rel: str) -> list[dict]:
        p = self.root / rel
        if not p.is_file():
            return []
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
        return out

    def write_jsonl(self, rel: str, rows: list[dict]) -> None:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                     encoding="utf-8")

    def hold(self, tid: str, kind: str = "await_done") -> Path:
        p = self.root / "state" / "hold" / f"{tid}.md"
        p.write_text(
            f"# HOLD：{tid}（索引 #662）\n\n"
            f"- 时间：2026-12-16T00:00:00Z｜类型：{kind}\n"
            f"- 处置：停在该态\n", encoding="utf-8")
        return p

    def card(self, tid: str, state: str, role: str = "DEV") -> Path:
        d = self.root / "tasks" / state
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{tid}.json"
        p.write_text(json.dumps({
            "task_id": tid, "state": state, "role": role, "index_row": 662,
            "line": "DS",
        }, ensure_ascii=False), encoding="utf-8")
        return p


# ---------------------------------------------------------------- T1 / T2


class TestT1MaxWakes(_V1Sandbox):
    def test_successes_are_stage_scoped(self):
        """R1-a：同单 stage A 已 delivered N 次，stage B 计数必为 0。"""
        now = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        rows = [
            {"at": iso(now - timedelta(hours=2)), "task_id": "DS-DEV-337",
             "stage": "check", "role": "dev", "event": "delivered"},
            {"at": iso(now - timedelta(hours=1)), "task_id": "DS-DEV-337",
             "stage": "check", "role": "dev", "event": "delivered"},
            {"at": iso(now - timedelta(minutes=30)), "task_id": "DS-DEV-337",
             "stage": "check", "role": "dev", "event": "delivered"},
        ]
        self.write_jsonl("state/wakeup.jsonl", rows)
        n_check = len(wakeup._delivered_since(rows, "DS-DEV-337", "check", None))
        n_dev = len(wakeup._delivered_since(rows, "DS-DEV-337", "dev", None))
        self.assertEqual(n_check, 3)
        self.assertEqual(n_dev, 0, "跨阶段必须归零，不得继承 check 计数")

    def test_cleared_on_progress_resets_episode(self):
        """T1-b：escalation + cleared_on_progress → _already_escalated False，
        且新 episode 可从 0 再计。"""
        now = datetime(2026, 12, 16, 9, 0, tzinfo=timezone.utc)
        esc = [
            {"at": iso(now - timedelta(hours=1)), "event": "escalated",
             "task_id": "DS-DEV-337", "stage": "check", "role": "dev",
             "reason": "max_wakes", "wakes": 3},
            {"at": iso(now - timedelta(minutes=30)), "event": "cleared_on_progress",
             "task_id": "DS-DEV-337", "stage": "check", "role": "dev",
             "reason": "stage_advanced", "episode": "DS-DEV-337|check"},
        ]
        self.assertFalse(wakeup._already_escalated(esc, "DS-DEV-337", "check",
                                                   "max_wakes"),
                         "cleared 之后不得仍视为已升级")
        self.assertTrue(wakeup._already_escalated(esc[:1], "DS-DEV-337", "check",
                                                  "max_wakes"),
                        "无 cleared 时必须仍封锁（幂等）")

    def test_clear_on_progress_writes_and_is_idempotent(self):
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        self.card("DS-DEV-337", "dev")
        # hold 已解除（无 hold 文件）
        self.write_jsonl("state/escalations.jsonl", [{
            "at": iso(now - timedelta(hours=1)), "event": "escalated",
            "task_id": "DS-DEV-337", "stage": "check", "role": "dev",
            "reason": "max_wakes", "wakes": 3,
        }])
        written = wakeup.clear_on_progress(now)
        self.assertEqual(len(written), 1, written)
        self.assertEqual(written[0]["event"], "cleared_on_progress")
        self.assertIn("hold_released", written[0]["reason"])
        # 再跑不重复写
        again = wakeup.clear_on_progress(now + timedelta(minutes=1))
        self.assertEqual(again, [])
        rows = self.jsonl("state/escalations.jsonl")
        self.assertEqual(len([r for r in rows if r.get("event") == "cleared_on_progress"]), 1)
        # 历史 escalated 仍保留（只追加不删）
        self.assertEqual(len([r for r in rows if r.get("event") == "escalated"]), 1)

    def test_clear_on_progress_on_done_landed(self):
        now = datetime(2026, 12, 16, 10, 30, tzinfo=timezone.utc)
        self.hold("DS-DEV-337", "await_done")
        self.card("DS-DEV-337", "dev")
        (self.root / "state" / "receipts" / "DONE_DS-DEV-337.md").write_text(
            "---\ntask_id: DS-DEV-337\nstage: dev\n---\n#\n", encoding="utf-8")
        self.write_jsonl("state/escalations.jsonl", [{
            "at": iso(now - timedelta(minutes=5)), "event": "escalated",
            "task_id": "DS-DEV-337", "stage": "dev", "role": "dev",
            "reason": "max_wakes", "wakes": 3,
        }])
        written = wakeup.clear_on_progress(now)
        self.assertTrue(written)
        self.assertIn("done_landed", written[0]["reason"])

    def test_run_clears_then_allows_redelivery(self):
        """同 (task,stage) 已升级后：hold 仍在但 episode 已清 → 允许再投。"""
        now = datetime(2026, 12, 16, 11, 0, tzinfo=timezone.utc)
        tid = "DS-DEV-937"
        self.hold(tid, "await_done")
        self.card(tid, "check")
        # 已升级，且卡片仍 check、hold 仍在 → 不应 clear
        self.write_jsonl("state/escalations.jsonl", [{
            "at": iso(now - timedelta(days=1)), "event": "escalated",
            "task_id": tid, "stage": "check", "role": "dev",
            "reason": "max_wakes", "wakes": 3,
        }])
        self.write_jsonl("state/wakeup.jsonl", [
            {"at": iso(now - timedelta(days=1, hours=1)), "task_id": tid,
             "stage": "check", "role": "dev", "event": "delivered"},
        ] * 3)
        calls = {"n": 0}

        class Ok:
            def __init__(self):
                self.ok = True
                self.channel = "test"
                self.detail = "accepted"
                self.retryable = False
                self.turn_state = "accepted"
                self.output_sha = ""

        class Ad:
            name = "test_ok"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="alive")

            def deliver(self, role, task_id, pointer, stage):
                calls["n"] += 1
                return Ok()

        cfg = self.root / "agents.yaml"
        cfg.write_text(
            "wakeup:\n  repeat_sec: 900\n  backoff: 2\n  max_wakes: 3\n"
            "  escalate_after: 3\n  digest_sec: 10800\n"
            "fallback: null\nroles:\n  dev:\n    adapters:\n      - {type: null}\n",
            encoding="utf-8")
        reg = self.root / "state" / "agents_runtime.json"
        reg.write_text("{}", encoding="utf-8")
        rc = wakeup.run(now=now, config_path=cfg, runtime_path=reg, env={})
        self.assertEqual(rc, 0)
        # max_wakes 且未清 → 不投（calls 仍 0）；escalate 幂等不重复
        self.assertEqual(calls["n"], 0)
        # 推进：卡片到 dev → clear
        shutil.move(str(self.root / "tasks" / "check" / f"{tid}.json"),
                    str(self.root / "tasks" / "dev" / f"{tid}.json"))
        # hold 改 dev 等待
        self.hold(tid, "await_done")
        # 清掉历史 delivered 以免退避锁住观察；保留 escalation→cleared 路径
        self.write_jsonl("state/wakeup.jsonl", [])
        with mock.patch.object(loader, "load_chain",
                               return_value=([Ad()], [])) as lc:
            rc2 = wakeup.run(now=now + timedelta(minutes=1), config_path=cfg,
                             runtime_path=reg, env={})
        self.assertEqual(rc2, 0, lc.call_count)
        self.assertGreaterEqual(calls["n"], 1,
                                "episode 清除后新阶段必须能再投")
        esc = self.jsonl("state/escalations.jsonl")
        self.assertTrue(any(r.get("event") == "cleared_on_progress" for r in esc))

    def test_backoff_exhausted_does_not_count_as_escalate(self):
        """T2：skipped/backoff 中性，不计升级 delivered；失败不推 max_wakes。"""
        now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
        tid = "DS-DEV-938"
        rows = [
            {"at": iso(now - timedelta(minutes=40)), "task_id": tid,
             "stage": "dev", "role": "dev", "event": "delivered"},
            {"at": iso(now - timedelta(minutes=20)), "task_id": tid,
             "stage": "dev", "role": "dev", "event": "skipped", "reason": "backoff"},
            {"at": iso(now - timedelta(minutes=10)), "task_id": tid,
             "stage": "dev", "role": "dev", "event": "skipped", "reason": "backoff"},
            {"at": iso(now - timedelta(minutes=5)), "task_id": tid,
             "stage": "dev", "role": "dev", "event": "failed"},
        ]
        self.write_jsonl("state/wakeup.jsonl", rows)
        n = len(wakeup._delivered_since(rows, tid, "dev", None))
        self.assertEqual(n, 1, "backoff/failed 不得推高升级计数")
        self.assertLess(n, 3)


# ---------------------------------------------------------------- T3


class TestT3DoneNaming(_V1Sandbox):
    def _task(self, tid="DS-DEV-337", state="dev"):
        return {"task_id": tid, "state": state, "role": "DEV", "line": "DS",
                "pending_at": {state: time.time() - 120}}

    def test_exact_name_still_works(self):
        t = self._task()
        p = self.root / "sessions" / "dev" / "DONE_DS-DEV-337.md"
        p.write_text("---\ntask_id: DS-DEV-337\nrole: dev\n---\n# D\n", encoding="utf-8")
        os.utime(p, (time.time() + 60, time.time() + 60))
        done, mis, drift = v1bridge.locate(t, "dev")
        self.assertEqual(done, p)
        self.assertIsNone(mis)
        self.assertEqual(drift, [])

    def test_fallback_content_match_accepts_with_drift(self):
        """R4：不合规命名接收 + naming_drift 告警（alarm 经 orchestrator 通道）。"""
        t = self._task()
        p = self.root / "sessions" / "dev" / "DONE_DEV-337.md"
        p.write_text("---\ntask_id: DS-DEV-337\nrole: dev\n---\n# 交付 DEV-337\n",
                     encoding="utf-8")
        os.utime(p, (time.time() + 60, time.time() + 60))
        # D5 落盘闸门：收取前要求交付件在案且 >200B（C-6）
        (self.root / "虚拟团队" / "流转" / "交付-DS-DEV-337-开发.md").write_text(
            "# 交付：DS-DEV-337\n\n" + "x" * 400, encoding="utf-8")
        done, mis, drift = v1bridge.locate(t, "dev")
        self.assertEqual(done, p)
        self.assertTrue(any("naming_drift" in d for d in drift), drift)
        alarms = []
        with mock.patch("orchestrator.alarm", side_effect=lambda tid, rs: alarms.append((tid, rs))):
            verdict, info = v1bridge.collect(t)
        self.assertEqual(verdict, "accepted", info.get("reasons"))
        self.assertTrue(alarms, "naming_drift 必须经 alarm 通道")
        self.assertIn("naming_drift", str(alarms[0][1]))

    def test_wrong_content_task_id_still_rejects(self):
        t = self._task()
        p = self.root / "sessions" / "dev" / "DONE_OTHER.md"
        p.write_text("---\ntask_id: DS-DEV-999\nrole: dev\n---\n# x\n", encoding="utf-8")
        os.utime(p, (time.time() + 60, time.time() + 60))
        done, mis, drift = v1bridge.locate(t, "dev")
        self.assertIsNone(done)


# ---------------------------------------------------------------- T4


class TestT4TurnStates(unittest.TestCase):
    def test_delivery_result_has_turn_state(self):
        from adapters.base import DeliveryResult
        r = DeliveryResult(ok=True, channel="x", turn_state="killed",
                           output_sha="abcdef0123456789")
        self.assertEqual(r.turn_state, "killed")
        self.assertEqual(r.output_sha, "abcdef0123456789")
        r2 = DeliveryResult(ok=True, channel="x")
        self.assertEqual(r2.turn_state, "")

    def test_wakeup_killed_not_counted_as_delivered(self):
        """T4/R3：deliver 返回 turn_state=killed → wakeup.jsonl 记 turn_killed，
        不得出现 event=delivered。"""
        now = datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc)
        root = Path(tempfile.mkdtemp(prefix="ft337_t4_"))
        try:
            (root / "state" / "hold").mkdir(parents=True)
            (root / "state" / "receipts").mkdir(parents=True)
            (root / "tasks" / "check").mkdir(parents=True)
            (root / "sessions").mkdir(parents=True)
            tid = "DS-DEV-939"
            (root / "state" / "hold" / f"{tid}.md").write_text(
                f"# HOLD：{tid}（索引 #662）\n\n"
                f"- 时间：2026-12-16T00:00:00Z｜类型：await_done\n", encoding="utf-8")
            (root / "tasks" / "check" / f"{tid}.json").write_text(json.dumps({
                "task_id": tid, "state": "check", "role": "DEV", "line": "DS"}),
                encoding="utf-8")
            with mock.patch.object(safeio, "V1_ROOT", root), \
                    mock.patch.object(wakeup, "_v1_root", lambda: root):
                from adapters.base import DeliveryResult

                class KilledAd:
                    name = "killed"

                    def probe(self, role):
                        from adapters.base import ProbeResult
                        return ProbeResult(status="alive")

                    def deliver(self, role, task_id, pointer, stage):
                        return DeliveryResult(
                            ok=True, channel="killed", detail="turn.killed 宿主确认打断",
                            retryable=True, turn_state="killed")

                cfg = root / "agents.yaml"
                cfg.write_text(
                    "wakeup:\n  repeat_sec: 900\n  backoff: 2\n  max_wakes: 3\n"
                    "  escalate_after: 3\n  digest_sec: 10800\n"
                    "fallback: null\nroles:\n  dev:\n    adapters:\n      - {type: null}\n",
                    encoding="utf-8")
                with mock.patch.object(loader, "load_chain",
                                       return_value=([KilledAd()], [])):
                    rc = wakeup.run(now=now, config_path=cfg,
                                    runtime_path=root / "reg.json", env={})
                self.assertEqual(rc, 0)
                rows = []
                wp = root / "state" / "wakeup.jsonl"
                if wp.is_file():
                    rows = [json.loads(l) for l in wp.read_text(encoding="utf-8").splitlines() if l.strip()]
                events = [r.get("event") for r in rows]
                self.assertIn("turn_killed", events, rows)
                self.assertNotIn("delivered", events,
                                 f"turn.killed 不得计 delivered：{rows}")
                esc_p = root / "state" / "escalations.jsonl"
                self.assertTrue(esc_p.is_file())
                esc = [json.loads(l) for l in esc_p.read_text(encoding="utf-8").splitlines() if l.strip()]
                self.assertTrue(any(r.get("reason") == "turn.killed" for r in esc), esc)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_inline_observe_does_not_call_terminate(self):
        """R3 单元：观察函数路径上不得 terminate/kill proc（静态+行为双锁）。"""
        from adapters.zcode_app import ZcodeAppAdapter

        class Proc:
            def __init__(self):
                self.terminated = False
                self.killed = False
                self.returncode = None

            def poll(self):
                return None

            def terminate(self):
                self.terminated = True

            def kill(self):
                self.killed = True

        class Client:
            needs_attention = False
            approval_method = ""

            def try_read(self, timeout=None):
                return None

        ad = ZcodeAppAdapter(session="sess_x")
        proc = Proc()
        # 沙箱 receipts：无 DONE
        root = Path(tempfile.mkdtemp(prefix="ft337_nk_"))
        try:
            with mock.patch.object(safeio, "V1_ROOT", root), \
                    mock.patch.dict(os.environ, {"FT_ZCODE_HOLD_S": "0.2"}):
                state, obs, detail, sha = ad._observe_after_delivery(proc, Client(), "DS-DEV-NX")
            self.assertFalse(proc.terminated, "观察函数严禁 terminate 在途回合")
            self.assertFalse(proc.killed)
            self.assertIn(state, ("pending", "accepted"), detail)
            self.assertIn("不 terminate", detail)
        finally:
            shutil.rmtree(root, ignore_errors=True)


# ---------------------------------------------------------------- T5


class TestT5Supervise(unittest.TestCase):
    def test_digest_open_cleared_and_esc(self):
        now = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
        rows = [
            {"at": iso(now - timedelta(hours=4)), "event": "escalated",
             "task_id": "DS-DEV-334", "stage": "check", "role": "dev",
             "reason": "max_wakes", "wakes": 3},
            {"at": iso(now - timedelta(hours=3)), "event": "escalated",
             "task_id": "DS-DEV-334", "stage": "check", "role": "dev",
             "reason": "max_wakes", "wakes": 3},
            {"at": iso(now - timedelta(hours=1)), "event": "escalated",
             "task_id": "DS-DEV-336", "stage": "test", "role": "qa",
             "reason": "max_wakes", "wakes": 3},
            {"at": iso(now - timedelta(minutes=30)), "event": "cleared_on_progress",
             "task_id": "DS-DEV-334", "stage": "check", "role": "dev",
             "reason": "stage_advanced"},
        ]
        rep = supervise.digest(rows, digest_sec=10800, now=now)
        self.assertEqual(rep["esc"], 1, rep)
        self.assertEqual(rep["open"][0]["task_id"], "DS-DEV-336")
        self.assertEqual(len(rep["cleared"]), 1)
        self.assertEqual(rep["by_reason"].get("max_wakes"), 1)
        # 折叠：同 episode 两条 → repeats=2
        c = [x for x in rep["cleared"] if x["task_id"] == "DS-DEV-334"][0]
        self.assertGreaterEqual(c["repeats"], 2)
        text = supervise.format_text(rep)
        self.assertIn("esc=1", text)

    def test_empty_file_ok(self):
        rep = supervise.digest([], now=datetime(2026, 12, 16, tzinfo=timezone.utc))
        self.assertEqual(rep["esc"], 0)
        self.assertEqual(rep["open"], [])


# ---------------------------------------------------------------- T7


class TestT7DoneInbox(unittest.TestCase):
    def test_settled_moved_open_kept(self):
        root = Path(tempfile.mkdtemp(prefix="ft337_inbox_"))
        try:
            v1 = root / "orchestrator" / "v1"
            (v1 / "state" / "done_inbox").mkdir(parents=True)
            (v1 / "state" / "receipts" / "inbox").mkdir(parents=True)
            (v1 / "tasks" / "done").mkdir(parents=True)
            (v1 / "tasks" / "archive").mkdir(parents=True)
            (v1 / "tasks" / "dev").mkdir(parents=True)
            (v1 / "tasks" / "done" / "DS-DEV-336.json").write_text(
                json.dumps({"task_id": "DS-DEV-336"}), encoding="utf-8")
            (v1 / "tasks" / "archive" / "DS-DEV-335_2026.json").write_text(
                json.dumps({"task_id": "DS-DEV-335"}), encoding="utf-8")
            (v1 / "tasks" / "dev" / "DS-DEV-337.json").write_text(
                json.dumps({"task_id": "DS-DEV-337"}), encoding="utf-8")
            for name in ("DS-DEV-336__test.json", "DS-DEV-335__pm-review.json",
                         "DS-DEV-337__dev.json"):
                (v1 / "state" / "done_inbox" / name).write_text(
                    json.dumps({"task_id": name.split("__")[0]}), encoding="utf-8")
            sys.path.insert(0, str(root / "scripts")) if (root / "scripts").is_dir() else None
            # import from worktree scripts
            scripts = BASE.parent.parent / "scripts"
            if str(scripts) not in sys.path:
                sys.path.insert(0, str(scripts))
            import clean_done_inbox as cdi
            # repoint module paths
            with mock.patch.object(cdi, "REPO", root), \
                    mock.patch.object(cdi, "V1", v1), \
                    mock.patch.object(cdi, "INBOX", v1 / "state" / "done_inbox"), \
                    mock.patch.object(cdi, "ARCHIVE", v1 / "state" / "receipts" / "inbox"), \
                    mock.patch.object(cdi, "TASKS", v1 / "tasks"):
                dry = cdi.scan(apply=False)
                self.assertEqual(len([m for m in dry["moved"] if m.startswith("[dry]")]), 2)
                self.assertIn("DS-DEV-337__dev.json", dry["skipped_open"])
                rep = cdi.scan(apply=True)
                left = sorted(p.name for p in (v1 / "state" / "done_inbox").glob("*.json"))
                self.assertEqual(left, ["DS-DEV-337__dev.json"], left)
                arc = sorted(p.name for p in (v1 / "state" / "receipts" / "inbox").glob("*.json"))
                self.assertIn("DS-DEV-336__test.json", arc)
                self.assertIn("DS-DEV-335__pm-review.json", arc)
        finally:
            shutil.rmtree(root, ignore_errors=True)


# ---------------------------------------------------------------- T8


class TestT8LoaderProbe(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ft337_t8_"))
        self._p = mock.patch.object(loader, "_chain_probe_path",
                                    lambda: self.root / "chain_probe.json")
        self._p.start()

    def tearDown(self):
        self._p.stop()
        shutil.rmtree(self.root, ignore_errors=True)

    def test_dead_removed_fallback_kept(self):
        class Dead:
            name = "zcode_app"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="dead", detail="no session")

        class Fs:
            name = "fs_queue"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="alive")

        warns = []
        chain = loader._filter_dead_chain([Dead(), Fs()], "dev", warns)
        self.assertEqual([getattr(c, "name", "") for c in chain], ["fs_queue"])
        self.assertTrue(any("session_dead" in w for w in warns), warns)

    def test_needs_attention_kept(self):
        class Attn:
            name = "zcode_app"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="needs_attention", detail="approve")

        class Fs:
            name = "fs_queue"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="alive")

        warns = []
        chain = loader._filter_dead_chain([Attn(), Fs()], "dev", warns)
        self.assertEqual(len(chain), 2)
        self.assertTrue(any("session_attention" in w for w in warns), warns)

    def test_load_chain_default_does_not_probe(self):
        """默认不开探活，避免 cron 每轮起子进程。"""
        calls = {"n": 0}

        class Boom:
            name = "zcode_app"

            def probe(self, role):
                calls["n"] += 1
                raise AssertionError("should not probe when disabled")

        real = loader._make

        def fake_make(t, session, warnings, binary=None):
            if t == "zcode_app":
                return Boom()
            return real(t, session, warnings, binary=binary)

        cfg = Path(tempfile.mkdtemp(prefix="ft337_probe_")) / "agents.yaml"
        cfg.write_text(
            "fallback: fs_queue\nroles:\n  dev:\n    adapters:\n"
            "      - {type: zcode_app, session: 'sess_x'}\n", encoding="utf-8")
        reg = cfg.parent / "reg.json"
        reg.write_text("{}", encoding="utf-8")
        root = cfg.parent
        (root / "state").mkdir(exist_ok=True)
        (root / "state").mkdir(parents=True, exist_ok=True)
        with mock.patch.object(loader, "_make", fake_make), \
                mock.patch.object(loader, "_chain_probe_path",
                                  lambda: root / "state" / "chain_probe.json"):
            chain, warns = loader.load_chain("dev", config_path=cfg, runtime_path=reg,
                                             env={})
        self.assertGreaterEqual(len(chain), 1)
        self.assertEqual(calls["n"], 0, "默认不得 probe")
        shutil.rmtree(cfg.parent, ignore_errors=True)


# ---------------------------------------------------------------- T9 三场演练


class TestT9DrillScenarios(_V1Sandbox):
    """§三-B R1/R3/R4 反例的单元化演练（与 m6_e2e_drill 离线模式互补）。"""

    def test_drill_degrade_all_fail_never_raises(self):
        """降级场：链全失败 / 配置炸 → rc=0、记 failed、不抛。"""
        now = datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc)
        tid = "DS-DEV-940"
        self.hold(tid, "await_done")
        self.card(tid, "check")

        class Bad:
            name = "bad"

            def probe(self, role):
                raise RuntimeError("boom")

            def deliver(self, role, task_id, pointer, stage):
                raise RuntimeError("boom")

        cfg = self.root / "agents.yaml"
        cfg.write_text(
            "wakeup:\n  repeat_sec: 900\n  backoff: 2\n  max_wakes: 3\n"
            "  escalate_after: 3\n  digest_sec: 10800\nfallback: fs_queue\n"
            "roles:\n  dev:\n    adapters:\n      - {type: null}\n", encoding="utf-8")
        fs = Bad()
        with mock.patch.object(loader, "load_chain", return_value=([fs], ["w"])):
            rc = wakeup.run(now=now, config_path=cfg,
                            runtime_path=self.root / "reg.json", env={})
        self.assertEqual(rc, 0)
        rows = self.jsonl("state/wakeup.jsonl")
        self.assertTrue(any(r.get("event") == "failed" for r in rows), rows)

    def test_drill_escalate_board_esc(self):
        """升级场：max_wakes → escalations 有记录；supervise esc≥1。"""
        now = datetime(2026, 12, 16, 16, 0, tzinfo=timezone.utc)
        tid = "DS-DEV-941"
        self.hold(tid, "await_done")
        self.card(tid, "check")
        self.write_jsonl("state/wakeup.jsonl", [
            {"at": iso(now - timedelta(minutes=30 * i)), "task_id": tid,
             "stage": "check", "role": "dev", "event": "delivered"}
            for i in (1, 2, 3)
        ])

        class Silent:
            name = "s"

            def probe(self, role):
                from adapters.base import ProbeResult
                return ProbeResult(status="alive")

            def deliver(self, role, task_id, pointer, stage):
                from adapters.base import DeliveryResult
                return DeliveryResult(ok=True, channel="s", detail="ok",
                                      retryable=False, turn_state="accepted")

        cfg = self.root / "agents.yaml"
        cfg.write_text(
            "wakeup:\n  repeat_sec: 900\n  backoff: 2\n  max_wakes: 3\n"
            "  escalate_after: 3\n  digest_sec: 10800\nfallback: null\n"
            "roles:\n  dev:\n    adapters:\n      - {type: null}\n", encoding="utf-8")
        with mock.patch.object(loader, "load_chain", return_value=([Silent()], [])):
            wakeup.run(now=now, config_path=cfg,
                       runtime_path=self.root / "reg.json", env={})
        esc = self.jsonl("state/escalations.jsonl")
        self.assertTrue(any(r.get("reason") == "max_wakes" for r in esc), esc)
        rep = supervise.digest(esc, now=now)
        self.assertGreaterEqual(rep["esc"], 1)

    def test_drill_redline_authority_untouched(self):
        """红线场：唤醒/清理路径不得写台账/索引/流水；权威三件 mtime 不变。"""
        now = datetime(2026, 12, 16, 17, 0, tzinfo=timezone.utc)
        auth = self.root / "虚拟团队"
        (auth / "流转").mkdir(parents=True, exist_ok=True)
        (auth / "05-台账.md").write_text("# t\n", encoding="utf-8")
        (auth / "流转" / "00-任务闭环索引.md").write_text("# i\n", encoding="utf-8")
        m0 = (auth / "05-台账.md").stat().st_mtime_ns
        i0 = (auth / "流转" / "00-任务闭环索引.md").stat().st_mtime_ns
        self.hold("DS-DEV-942", "await_done")
        self.card("DS-DEV-942", "check")
        self.write_jsonl("state/wakeup.jsonl", [])
        cfg = self.root / "agents.yaml"
        cfg.write_text(
            "wakeup:\n  repeat_sec: 1\n  backoff: 2\n  max_wakes: 3\n"
            "  escalate_after: 3\n  digest_sec: 10800\nfallback: null\n"
            "roles:\n  dev:\n    adapters:\n      - {type: null}\n", encoding="utf-8")
        with mock.patch.object(loader, "load_chain",
                               return_value=([__import__(
                                   "adapters.fs_queue", fromlist=["FsQueueAdapter"]
                               ).FsQueueAdapter(v1_root=self.root)], [])):
            rc = wakeup.run(now=now, config_path=cfg,
                            runtime_path=self.root / "reg.json", env={})
        self.assertEqual(rc, 0)
        self.assertEqual((auth / "05-台账.md").stat().st_mtime_ns, m0)
        self.assertEqual((auth / "流转" / "00-任务闭环索引.md").stat().st_mtime_ns, i0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
