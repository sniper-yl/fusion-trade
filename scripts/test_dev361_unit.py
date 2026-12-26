#!/usr/bin/env python3
"""scripts/test_dev361_unit.py —— DS-DEV-361 自流转 v2（常驻轮询唤醒）定向回归

覆盖：
  T1 queue_monitor 去 spawn 改投轮询：无票不投 / 投递成功 poll_sent / 失败 poll_failed 不计 attempt /
     同角色冷却（DS-DEV-713 D-1 起：inbox 余票穿透冷却 poll_cooldown_bypass；claimed 未 seal 不唤醒 poll_claimed_busy）/ 消息不带单号 / spawn_role 已删除。
  T2 queue_ticket seal → sessions/<role>/DONE_<tid>.md 接缝：stage 取卡（或票）/ status=done。
  T3 advance_cron.sh 无 wakeup 调用 / cron_queue_monitor.sh.example 无 ZCODE_BIN 硬前置。
  T4 agents/*.md（7 份）均含【待办盘】领取条。

全部用临时沙箱（tempfile），真实 tasks/、虚拟团队/流转/、data/ 零写入。
投轮询一律 mock 掉 zcode_app（不拉起真实会话、不连 app-server）。

运行：python3 scripts/test_dev361_unit.py -v
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import yaml

_SCRIPTS = Path(__file__).resolve().parent
_REPO = _SCRIPTS.parent
sys.path.insert(0, str(_SCRIPTS))

import queue_ticket as qt  # noqa: E402
import queue_monitor as qm  # noqa: E402


# --------------------------------------------------------------------------- #
# 沙箱辅助
# --------------------------------------------------------------------------- #
class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dev361_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.q = qt.Queue(self.tmp / "q")
        self.q.dirs() if hasattr(self.q, "dirs") else None
        for d in (self.q.inbox, self.q.claimed, self.q.outbox, self.q.bad,
                  self.q.pm_inbox, self.q.log, self.q.state):
            d.mkdir(parents=True, exist_ok=True)
        # 通道 env 隔离：M2 后 poll_role 先走 oneshot，继承到真实 ZCODE_BIN 会真起会话
        for k in ("ZCODE_BIN", "FT_ZCODE_MODE", "FT_ZCODE_ONESHOT_MODE",
                  "FT_QUEUE_ROLE_TIMEOUT_S"):
            if k in os.environ:
                self.addCleanup(os.environ.__setitem__, k, os.environ[k])
                del os.environ[k]
            else:
                self.addCleanup(os.environ.pop, k, None)

    def _ticket(self, tid, role, stage="dev", attempt=1):
        fm = {"task_id": tid, "tid": tid, "role": role, "stage": stage,
              "attempt": str(attempt), "created_at": qt.now_iso()}
        qt.write_ticket(self.q.inbox / f"{tid}.{attempt}.md", fm, f"# {tid}\n")


# --------------------------------------------------------------------------- #
# T1 · 去 spawn 改投轮询
# --------------------------------------------------------------------------- #
class T1PollTest(_Base):
    def test_spawn_role_removed(self):
        self.assertFalse(hasattr(qm, "spawn_role"), "v2 应删除 spawn_role")

    def test_no_ticket_no_poll(self):
        """无票不打扰：inbox 空 → 不投任何角色。"""
        called = []
        with mock.patch.object(qm, "poll_role", side_effect=lambda *a, **k: called.append(a) or {"ok": True, "channel": "oneshot"}):
            qm.run_round(self.q.root, spawn=True)
        self.assertEqual(called, [], "无票不应投轮询")

    def test_poll_sent_on_success(self):
        self._ticket("DS-DEV-990", "dev")
        with mock.patch.object(qm, "poll_role",
                               return_value={"role": "dev", "ok": True, "channel": "zcode_app", "detail": ""}):
            summary = qm.run_round(self.q.root, spawn=True)
        self.assertEqual(len(summary["polled"]), 1)
        self.assertFalse(summary["polled"][0].get("failed"))
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_sent", kinds, "投递成功应落 poll_sent")
        self.assertNotIn("delivered", kinds, "v2 不写 delivered")

    def test_poll_failed_keeps_ticket_and_no_cooldown(self):
        self._ticket("DS-DEV-991", "dev")
        with mock.patch.object(qm, "poll_role",
                               return_value={"role": "dev", "ok": False, "channel": "zcode_app", "detail": "host_unavailable"}):
            summary = qm.run_round(self.q.root, spawn=True)
        self.assertTrue(summary["polled"][0].get("failed"))
        # 票仍在 inbox
        self.assertEqual(len(qt.iter_tickets(self.q.inbox)), 1, "失败后票应留在 inbox")
        # 未写冷却 → ledger 无该 role key → 下一轮仍可投
        ledger = qm.load_ledger(self.q)
        self.assertNotIn("poll|dev", ledger, "失败不应写冷却")
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_failed", kinds)

    def test_cooldown_skips_and_logs(self):
        """DS-DEV-713 D-1（T1）：冷却内**还有未领的票** → 穿透冷却照常投（原「冷却内一律跳过」
        已被 D-1 取代：冷却只防同角色重复打扰，不防该角色确实还有未领的票）。"""
        self._ticket("DS-DEV-992", "dev")
        # 预置冷却：最近刚投过
        ledger = {"poll|dev": qt.now_iso()}
        (self.q.state / "spawned.json").write_text(__import__("json").dumps(ledger), encoding="utf-8")
        called = []
        with mock.patch.object(qm, "poll_role", side_effect=lambda *a, **k: called.append(a) or {"ok": True, "channel": "oneshot"}):
            qm.run_round(self.q.root, spawn=True)
        self.assertEqual(len(called), 1, "冷却内仍有未领票 → 应穿透冷却投")
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_cooldown_bypass", kinds)

    def test_cooldown_busy_when_claimed_unsealed(self):
        """DS-DEV-713 D-1（T2）：该角色有 claimed 且未 seal（正在干活）→ 不重复唤醒。"""
        self._ticket("DS-DEV-994", "dev")
        cdir = self.q.claimed / "dev"
        cdir.mkdir(parents=True, exist_ok=True)
        fm = {"task_id": "DS-DEV-995", "tid": "DS-DEV-995", "role": "dev",
              "stage": "dev", "attempt": "1", "created_at": qt.now_iso()}
        qt.write_ticket(cdir / "DS-DEV-995.1.md", fm, "# DS-DEV-995\n")
        ledger = {"poll|dev": qt.now_iso()}
        (self.q.state / "spawned.json").write_text(__import__("json").dumps(ledger), encoding="utf-8")
        called = []
        with mock.patch.object(qm, "poll_role", side_effect=lambda *a, **k: called.append(a) or {"ok": True, "channel": "oneshot"}):
            qm.run_round(self.q.root, spawn=True)
        self.assertEqual(called, [], "claimed 未 seal（正在干活）→ 不应再唤醒")
        kinds = [r["kind"] for r in self._log()]
        self.assertIn("poll_claimed_busy", kinds)

    def test_message_has_no_tid(self):
        import re
        self.assertIsNone(re.search(r"[A-Z]{2,}-[A-Z]{2,}-\d+", qm.MSG_POLL),
                          "模板消息不得带单号")

    def test_message_has_no_role_placeholder(self):
        """§十五 R7 / X6：不得留 <你的角色> 占位符；按角色生成具体 claim 参数。"""
        self.assertNotIn("<你的角色>", qm.MSG_POLL)
        self.assertIn("claim --role qa", qm.msg_poll("qa"))
        self.assertIn("claim --role dev", qm.msg_poll("dev"))
        self.assertNotIn("<你的角色>", qm.msg_poll("qa"))
        self.assertNotIn("<你的角色>", qm.msg_poll("dev"))

    def test_poll_cooldown_floor_30min(self):
        self.assertGreaterEqual(qm.POLL_COOLDOWN_DEFAULT, 1800)

    def test_dry_run_no_write(self):
        self._ticket("DS-DEV-993", "dev")
        summary = qm.run_round(self.q.root, spawn=True, dry_run=True)
        self.assertEqual(len(summary["would_poll"]), 1)
        self.assertEqual(summary["polled"], [])
        self.assertEqual(self._log(), [], "dry-run 不写流水")

    def _log(self):
        p = sorted(self.q.log.glob("*.jsonl"))
        out = []
        for f in p:
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    import json as _j
                    out.append(_j.loads(line))
        return out


# --------------------------------------------------------------------------- #
# T2 · seal → advance 接缝
# --------------------------------------------------------------------------- #
class T2SealTest(_Base):
    def test_write_session_done_uses_ticket_stage_when_no_card(self):
        # 无卡片 → 用票上 stage；REPO_ROOT 指向沙箱，不写真实 sessions/
        with mock.patch.object(qt, "REPO_ROOT", self.tmp):
            p = qt._write_session_done("dev", "DS-DEV-995", "check")
            self.assertIsNotNone(p)
            text = Path(p).read_text(encoding="utf-8")
        self.assertIn("task_id: DS-DEV-995", text)
        self.assertIn("role: dev", text)
        self.assertIn("stage: check", text)
        self.assertIn("status: done", text)

    def test_card_stage_reads_tasks_json(self):
        # 在沙箱里造一张 advance 卡片，验证 _card_stage 读得到（路径=<REPO_ROOT>/orchestrator/v1/tasks）
        tdir = self.tmp / "orchestrator" / "v1" / "tasks" / "check"
        tdir.mkdir(parents=True)
        (tdir / "DS-DEV-996.json").write_text('{"state": "check"}', encoding="utf-8")
        with mock.patch.object(qt, "REPO_ROOT", self.tmp):
            self.assertEqual(qt._card_stage("DS-DEV-996"), "check")
            self.assertIsNone(qt._card_stage("DS-NOPE-000"))


# --------------------------------------------------------------------------- #
# T3 · cron 去 wakeup
# --------------------------------------------------------------------------- #
class T3CronTest(unittest.TestCase):
    def test_advance_cron_has_no_wakeup_call(self):
        text = (_REPO / "scripts" / "advance_cron.sh").read_text(encoding="utf-8")
        # 不应再以可执行形式调用 wakeup.py --once
        self.assertNotIn("wakeup.py\" --once", text)
        self.assertNotIn("$WAKEUP_SCRIPT\" --once", text)
        self.assertIn("wakeup", text.lower())  # 注释仍提及（已停用）

    def test_example_no_zcode_bin_hard_requirement(self):
        text = (_REPO / "orchestrator" / "v1" / "config" /
                "cron_queue_monitor.sh.example").read_text(encoding="utf-8")
        self.assertNotIn(': "${ZCODE_BIN:?', text, "v2 不应硬要求 ZCODE_BIN")
        self.assertIn("queue_monitor.py", text)


# --------------------------------------------------------------------------- #
# T4 · agents 领取条
# --------------------------------------------------------------------------- #
class T4AgentsTest(unittest.TestCase):
    ROLES = ("architect", "data-engineer", "developer", "gatekeeper", "pm", "supervisor", "tester")

    def test_all_seven_have_claim_bar(self):
        for n in self.ROLES:
            f = _REPO / "虚拟团队" / "agents" / f"{n}.md"
            self.assertTrue(f.is_file(), f"缺角色文件 {n}")
            self.assertIn("收到【待办盘】消息时", f.read_text(encoding="utf-8"),
                          f"{n}.md 缺【待办盘】领取条")
            self.assertIn("queue_ticket.py claim", f.read_text(encoding="utf-8"),
                          f"{n}.md 领取条未指向 queue_ticket claim")


# --------------------------------------------------------------------------- #
# T5 · §十二 R7 M1：poll_role 注入 per-role 注册表会话（V5 非 mock）
# --------------------------------------------------------------------------- #
class T5SessionInjectionTest(_Base):
    """V5：拦截 ZcodeAppAdapter 构造参数，断言 session 非空且来自注册表（非硬编码）。

    注册表 `state/agents_runtime.json` 是运行时文件、不入 git：一律用沙箱注册表，
    避免在干净 worktree（R11 常见形态）里因缺文件误红。
    """

    def _reg(self, mapping: dict):
        loader = qm._import_loader()
        td = tempfile.mkdtemp(prefix="dev361_reg_")
        self.addCleanup(__import__("shutil").rmtree, td, True)
        p = Path(td) / "agents_runtime.json"
        p.write_text(json.dumps(mapping), encoding="utf-8")
        return mock.patch.object(loader, "default_runtime_path", return_value=p)

    def test_session_injected_from_registry(self):
        zc = qm._import_zcode_app()
        expected = "sess_test_qa_r7"
        captured = {}

        class _Spy:
            def __init__(self, **kw):
                captured.update(kw)

            def _deliver_via_host(self, *a, **k):
                return type("R", (), {"ok": True, "channel": "zcode_app", "detail": "spy"})()

        orig = zc.ZcodeAppAdapter
        zc.ZcodeAppAdapter = _Spy
        try:
            with self._reg({"qa": {"zcode_app": expected}}):
                info = qm.poll_role("qa", self.q, _REPO)
        finally:
            zc.ZcodeAppAdapter = orig
        self.assertTrue(info["ok"], info)
        self.assertTrue(captured.get("session"), "poll_role 未把 session 传给 ZcodeAppAdapter")
        self.assertEqual(captured["session"], expected, "session 应来自注册表而非硬编码")

    def test_unknown_role_detail_no_registry(self):
        info = qm.poll_role("__nobody_role__", self.q, _REPO)
        self.assertFalse(info["ok"])
        self.assertEqual(info["detail"], "no_registry")

    def test_no_session_detail(self):
        loader = qm._import_loader()
        with tempfile.TemporaryDirectory() as td:
            reg = Path(td) / "agents_runtime.json"
            reg.write_text(json.dumps({"ghost": {"zcode_app": ""}}), encoding="utf-8")
            with mock.patch.object(loader, "default_runtime_path", return_value=reg):
                info = qm.poll_role("ghost", self.q, _REPO)
        self.assertFalse(info["ok"])
        self.assertEqual(info["detail"], "no_session")

    def test_inline_mode_detail(self):
        zc = qm._import_zcode_app()

        class _Stub:
            def __init__(self, **kw):
                pass

            def _deliver_via_host(self, *a, **k):
                return None

        orig = zc.ZcodeAppAdapter
        zc.ZcodeAppAdapter = _Stub
        try:
            with self._reg({"qa": {"zcode_app": "sess_sandbox_qa"}}), \
                    mock.patch.dict(os.environ, {"FT_ZCODE_MODE": "inline"}):
                info = qm.poll_role("qa", self.q, _REPO)
        finally:
            zc.ZcodeAppAdapter = orig
        self.assertFalse(info["ok"])
        self.assertEqual(info["detail"], "mode_inline")

    def test_host_start_failed_detail(self):
        zc = qm._import_zcode_app()

        class _Stub:
            def __init__(self, **kw):
                pass

            def _deliver_via_host(self, *a, **k):
                return type("R", (), {"ok": False, "channel": "zcode_app",
                                      "detail": "常驻宿主不可用（FT_ZCODE_MODE=host）"})()

        orig = zc.ZcodeAppAdapter
        zc.ZcodeAppAdapter = _Stub
        try:
            with self._reg({"qa": {"zcode_app": "sess_sandbox_qa"}}):
                info = qm.poll_role("qa", self.q, _REPO)
        finally:
            zc.ZcodeAppAdapter = orig
        self.assertFalse(info["ok"])
        self.assertEqual(info["detail"], "host_start_failed")


# --------------------------------------------------------------------------- #
# T7 · M2（AR-077 A6/A7/A8）：唤醒通道改回 oneshot（随用随建）+ 链式降级
# --------------------------------------------------------------------------- #
class T7OneshotChannelTest(_Base):
    def _fake_bin(self):
        """假 zcode 二值：把 argv 落盘后退出（真 Popen + 真 setsid，不是 mock）。"""
        out = self.tmp / "argv.txt"
        p = self.tmp / "fake-zcode"
        p.write_text('#!/bin/sh\nprintf \'%s\\n\' "$@" > ' + str(out) + "\n",
                     encoding="utf-8")
        p.chmod(0o755)
        return p, out

    def _wait_argv(self, path, n=120):
        for _ in range(n):
            if path.exists() and path.stat().st_size:
                return path.read_text(encoding="utf-8").splitlines()
            time.sleep(0.05)
        self.fail(f"oneshot 未落地：{path}")

    def test_oneshot_primary_without_ft_zcode_mode(self):
        """W1/W6：缺省 env（FT_ZCODE_MODE 未设）→ 链首 oneshot 真投，不依赖 host 模式。"""
        zb, out = self._fake_bin()
        with mock.patch.dict(os.environ, {"ZCODE_BIN": str(zb)}):
            os.environ.pop("FT_ZCODE_MODE", None)
            info = qm.poll_role("qa", self.q, _REPO)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "zcode_oneshot")
        self.assertEqual([a["channel"] for a in info["attempts"]], ["zcode_oneshot"])
        argv = self._wait_argv(out)
        self.assertEqual(argv[argv.index("--prompt") + 1], qm.msg_poll("qa"))
        self.assertEqual(argv[argv.index("--mode") + 1], "guarded")
        self.assertIn("--json", argv)
        # W4：prompt 不带单号
        self.assertNotRegex(qm.msg_poll("qa"), r"(DS|SL|PM)-[A-Z]+-\d+")

    def test_oneshot_not_short_circuited_by_inline_mode(self):
        """W6：FT_ZCODE_MODE=inline 也不得回落 app 短路（M2 第 6 条）。"""
        zb, out = self._fake_bin()
        with mock.patch.dict(os.environ, {"ZCODE_BIN": str(zb),
                                          "FT_ZCODE_MODE": "inline"}):
            info = qm.poll_role("dev", self.q, _REPO)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "zcode_oneshot")
        self._wait_argv(out)

    def test_fallback_to_app_when_no_zcode_bin(self):
        """W5 前半：缺 ZCODE_BIN → 降级 zcode_app 通道（不静默成功、不伪造）。"""
        calls = []

        def fake_app(role, content, repo_root):
            calls.append((role, content))
            return {"role": role, "ok": True, "channel": "zcode_app", "detail": "host_ok"}

        with mock.patch.object(qm, "_poll_via_app", side_effect=fake_app):
            info = qm.poll_role("qa", self.q, _REPO)
        self.assertTrue(info["ok"])
        self.assertEqual(info["channel"], "zcode_app")
        self.assertEqual(calls, [("qa", qm.msg_poll("qa"))])
        self.assertEqual(info["attempts"][0]["channel"], "zcode_oneshot")
        self.assertEqual(info["attempts"][0]["detail"], "no_zcode_bin")
        self.assertEqual(len(info["attempts"]), 2)

    def test_all_channels_fail_poll_failed_ticket_kept(self):
        """W3：全链失败 → 落 poll_failed、票留 inbox、不计 attempt。"""
        self._ticket("DS-DEV-996", "dev")
        with mock.patch.object(qm, "_poll_via_app",
                               return_value={"role": "dev", "ok": False,
                                             "channel": "zcode_app",
                                             "detail": "no_registry"}):
            summary = qm.run_round(self.q.root, spawn=True)
        self.assertEqual([p["ok"] for p in summary["polled"]], [False])
        self.assertEqual(summary["polled"][0]["detail"], "no_registry")
        self.assertTrue((self.q.inbox / "DS-DEV-996.1.md").exists(), "票必须留 inbox")
        self.assertFalse((self.q.claimed / "DS-DEV-996.1.md").exists())
        logs = list(self.q.log.glob("*.jsonl"))
        text = "".join(p.read_text(encoding="utf-8") for p in logs)
        self.assertIn("poll_failed", text)
        self.assertNotIn("poll_sent", text)

    def test_worker_chains_head_oneshot_resident_only_pm_guardian(self):
        """A6/A7：worker 角色链首 oneshot；常驻 zcode_app 只留 PM/守门人（本单改 ar）。"""
        cfg = yaml.safe_load((_REPO / "orchestrator" / "v1" / "config" / "agents.yaml")
                             .read_text(encoding="utf-8"))
        roles = cfg["roles"]
        for r in ("dev", "qa", "de", "ar"):
            types = [a["type"] for a in roles[r]["adapters"]]
            self.assertEqual(types[0], "zcode_oneshot", f"{r} 链首须 oneshot：{types}")
            self.assertIn("zcode_app", types, f"{r} 应保留 app 作可选兜底（A7）：{types}")
        self.assertEqual(roles["guardian"]["adapters"][0]["type"], "zcode_app",
                         "守门人是常驻面")
        self.assertEqual(roles["supervisor"]["adapters"][0]["type"], "zcode_app",
                         "监督者是常驻面（M3 要求：guardian/supervisor 必须仍是 zcode_app）")
        # pm 链首为 oneshot 系 #352 D1 修复（非本单范围）

    def test_m1_session_resolution_not_regressed(self):
        """M1 不回退：app 通道仍走 loader 正路解析 per-role 会话（无硬编码）。"""
        with mock.patch.object(qm, "_resolve_role_session",
                               return_value=(None, "no_registry")) as m:
            info = qm._poll_via_app("qa", qm.msg_poll("qa"), _REPO)
        self.assertEqual(info["detail"], "no_registry")
        m.assert_called_once_with("qa")
        self.assertFalse(hasattr(qm, "spawn_role"), "v1 spawn_role 名不复用（v2 契约）")


# --------------------------------------------------------------------------- #
# W7 · 端到端半成品（§十四 M3-3：沙箱一轮 造票 → 投轮询 → claim 领走）
# --------------------------------------------------------------------------- #
class W7EndToEndTest(_Base):
    """沙箱内跑完「投轮询 → poll_sent → claim」闭环，不碰真实 _queue / 真实会话。"""

    def _log_recs(self):
        recs = []
        for p in sorted(self.q.log.glob("*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    recs.append(json.loads(line))
        return recs

    def test_round_poll_then_claim_loop(self):
        tid = "DS-DEV-997"
        self._ticket(tid, "dev")
        ok = {"role": "dev", "ok": True, "channel": "zcode_oneshot",
              "detail": "mock", "attempts": []}
        with mock.patch.object(qm, "poll_role", return_value=ok):
            qm.run_round(self.q.root, spawn=True)
        # 1) 投轮询落 poll_sent；票仍留 inbox（投轮询不领活、不计 attempt）
        self.assertIn("poll_sent", [r["kind"] for r in self._log_recs()])
        inbox_ticket = self.q.inbox / f"{tid}.1.md"
        self.assertTrue(inbox_ticket.exists())
        # 2) 角色会话按模板消息 claim → 原子移入 claimed/dev，票名 attempt 不变
        import argparse
        rc = qt.cmd_claim(argparse.Namespace(
            queue_root=str(self.q.root), role="dev", claimant="pid-w7",
            lease_hours=2.0, json=False))
        self.assertEqual(rc, 0)
        claimed_ticket = self.q.claimed_role("dev") / f"{tid}.1.md"
        self.assertTrue(claimed_ticket.exists())
        self.assertFalse(inbox_ticket.exists())
        # 3) _log 有 claim 行，带 claimant / lease_until
        claims = [r for r in self._log_recs() if r["kind"] == "claim"]
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["tid"], tid)
        self.assertEqual(claims[0]["claimant"], "pid-w7")
        self.assertTrue(claims[0]["lease_until"])


# --------------------------------------------------------------------------- #
# T8–T10 · D-4（DS-DEV-713 / PM-1632 §7.3）：claimed 探 claimant 存活，死则退回 inbox
# --------------------------------------------------------------------------- #
class T8ReclaimDeadClaimantTest(_Base):
    def _log_recs(self):
        out = []
        for f in sorted(self.q.log.glob("*.jsonl")):
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    out.append(json.loads(line))
        return out

    def _claim(self, tid, role, claimant):
        self._ticket(tid, role)
        rc = qt.main(["--queue-root", str(self.q.root), "claim", "--role", role,
                      "--claimant", claimant])
        self.assertEqual(rc, 0, f"claim 失败: tid={tid} claimant={claimant}")

    def test_probe_claimant_non_pid_is_indeterminate(self):
        """T1/T2 沙箱用的 `pid-t1` 类 claimant 不是真 pid → 不可判（不误退）。"""
        self.assertIsNone(qm.probe_claimant("pid-t1"))
        self.assertIsNone(qm.probe_claimant(""))
        self.assertIsNone(qm.probe_claimant(None))

    def test_dead_claimant_returned(self):
        """T8：claim 后进程退出 → 下一轮退回 inbox、attempt 不变、留 return_dead_claimant。"""
        import subprocess
        p = subprocess.Popen(["bash", "-c", "exec -a zcode sleep 30"])
        try:
            self._claim("DS-DEV-995", "dev", f"pid-{p.pid}")
            self.assertTrue((self.q.claimed / "dev" / "DS-DEV-995.1.md").is_file())
            p.kill()
            p.wait()
            qm.run_round(self.q.root, spawn=False)
            self.assertFalse((self.q.claimed / "dev" / "DS-DEV-995.1.md").exists(),
                             "死 claimant 应离开 claimed")
            self.assertTrue((self.q.inbox / "DS-DEV-995.1.md").is_file(),
                            "死 claimant 应退回 inbox")
            fm, _ = qt.split_frontmatter(
                (self.q.inbox / "DS-DEV-995.1.md").read_text(encoding="utf-8"))
            self.assertEqual(fm.get("attempt"), "1", "attempt 不得递增")
            self.assertNotIn("claimant", fm)
            hits = [r for r in self._log_recs() if r["kind"] == "return_dead_claimant"]
            self.assertEqual(len(hits), 1, f"应留 return_dead_claimant 日志: {self._log_recs()}")
            self.assertEqual(int(hits[0]["attempt"]), 1)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()

    def test_live_claimant_kept(self):
        """T9：claimant 是活 zcode 进程 → 票留在 claimed，不写 return_dead_claimant。"""
        import subprocess
        p = subprocess.Popen(["bash", "-c", "exec -a zcode sleep 30"])
        try:
            self.assertTrue(qm.probe_claimant(f"pid-{p.pid}"))
            self._claim("DS-DEV-996", "dev", f"pid-{p.pid}")
            qm.run_round(self.q.root, spawn=False)
            self.assertTrue((self.q.claimed / "dev" / "DS-DEV-996.1.md").is_file(),
                            "活 claimant 不得退回")
            kinds = [r["kind"] for r in self._log_recs()]
            self.assertNotIn("return_dead_claimant", kinds)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()

    def test_proc_unreadable_kept(self):
        """T10：`/proc` 不可读 → 不可判，保持原租约不误收。"""
        blocked = self.tmp / "proc_blocked"
        blocked.mkdir()
        blocked.chmod(0o000)
        self.addCleanup(blocked.chmod, 0o700)
        old = os.environ.get("FT_QUEUE_PROC_ROOT")
        os.environ["FT_QUEUE_PROC_ROOT"] = str(blocked)
        self.addCleanup(lambda: os.environ.__setitem__("FT_QUEUE_PROC_ROOT", old)
                        if old is not None else os.environ.pop("FT_QUEUE_PROC_ROOT", None))
        self.assertIsNone(qm.probe_claimant("pid-999999"))
        self._claim("DS-DEV-997", "dev", "pid-999999")
        qm.run_round(self.q.root, spawn=False)
        self.assertTrue((self.q.claimed / "dev" / "DS-DEV-997.1.md").is_file(),
                        "不可判不得退回（保留租约）")
        kinds = [r["kind"] for r in self._log_recs()]
        self.assertNotIn("return_dead_claimant", kinds)


# --------------------------------------------------------------------------- #
# T11 · D-4 修复（DS-DEV-713）：默认 claimant 必须是会话宿主，不能是 claim 进程
# --------------------------------------------------------------------------- #
class T11SessionClaimantTest(unittest.TestCase):
    def _proc_chain(self, root, chain):
        """chain = [(pid, ppid, cmdline)]，在假 /proc 根下造 stat + cmdline。"""
        for pid, ppid, cmdline in chain:
            d = root / str(pid)
            d.mkdir(parents=True, exist_ok=True)
            (d / "stat").write_bytes(f"{pid} (x) S {ppid} 0 0 0\n".encode())
            (d / "cmdline").write_bytes(cmdline.encode() + b"\x00")

    def test_default_claimant_is_topmost_zcode_ancestor(self):
        """claim 进程自身会退出；默认 claimant 必须指向最外层 zcode 会话宿主。"""
        root = Path(tempfile.mkdtemp(prefix="ft713_proc_"))
        try:
            self._proc_chain(root, [
                (100, 200, ".venv/bin/python scripts/queue_ticket.py claim"),
                (200, 300, "/usr/bin/bash -c ... /home/u/.zcode/cli/exec/snapshot.sh"),
                (300, 400, "zcode-cli"),
                (400, 1, "timeout 3600 /home/u/.zcode/server/bin/zcode --prompt x"),
            ])
            self.assertEqual(qt._session_claimant(proc_root=str(root), start_pid=100),
                             "pid-400")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_fallback_to_self_when_no_zcode_ancestor(self):
        """非 zcode 环境（如人工终端）找不到会话宿主 → 退回 claim 进程 pid。"""
        root = Path(tempfile.mkdtemp(prefix="ft713_proc2_"))
        try:
            self._proc_chain(root, [(500, 501, "python claim.py"), (501, 1, "bash")])
            self.assertEqual(qt._session_claimant(proc_root=str(root), start_pid=500),
                             "pid-500")
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
