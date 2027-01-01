#!/usr/bin/env python3
"""模型熔断自动切换单测（2027-01-01 紧急修复代码化）。

背景：qa/pm 通道 deepseek-v4.1-flash 免费额度 429（重置 2027-01-02 10:04），
DS-QA-387 无人认领；手动切 trusted-exec 后 poll 冷却 1800s 仍挡重试。

覆盖：
  1. 合成 429 日志 → 熔断开启、state 落字段、下次唤醒改用 trusted-exec；
     plan_round 并行+单飞两处绕过 poll 冷却；指纹闸绕过冷却、上限放宽到 5。
  2. 无失败 → 不熔断、冷却正常（指纹闸 cooldown / plan 冷却跳过）。
  3. 熔断关闭恢复：成功唤醒（更新的干净日志）/ claim 成功 → 关闭、
     model_override 清空、恢复配置模型；旧 429 日志不重复触发。
  4. pid 存活不触发熔断（不干扰在跑会话）。

运行：cd orchestrator/v1 && ../../.venv/bin/python -m pytest tests/test_model_circuit.py -v
全部临时目录 + 假 CLI，不触真会话/真票盘/不烧 token。
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
REPO = BASE.parents[1]
sys.path.insert(0, str(REPO / "scripts"))
TZ = ZoneInfo("Asia/Shanghai")

from adapters import codebuddy_resident as cr  # noqa: E402
import queue_ticket as qt  # noqa: E402

FAKE = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FT_RESIDENT_FAKE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
print("fake wake ok")
"""

LOG_429 = ("429 您的使用量已超出频率限制，将在 2027-01-02 10:04:38 UTC+8 "
           "重置，您也可以切换其他模型继续使用。 (x/ft-qa-resident-20270101)\n")


def load_queue_monitor():
    spec = importlib.util.spec_from_file_location(
        "queue_monitor_circuit_test", REPO / "scripts/queue_monitor.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CircuitRepo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="circuit_ut_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "orchestrator/v1/config").mkdir(parents=True)
        (self.root / "config").mkdir(parents=True)
        (self.root / "config/resident_dispatch.yaml").write_text(
            "enabled: true\ngray_roles: [pm, dev, qa, de, ar, guardian, supervisor]\n"
            "max_wakes_per_fingerprint: 3\ncooldown_s: 1800\n", encoding="utf-8")
        (self.root / "orchestrator/v1/config/agents.yaml").write_text(
            "roles:\n"
            "  qa:\n    adapters:\n"
            "      - {type: codebuddy_resident, model: deepseek-v4.1-flash, "
            "model_until: \"2027-01-15\", model_after: after-model}\n",
            encoding="utf-8")
        self.qroot = self.root / "_queue"
        for sub in ("inbox", "claimed/qa", "claimed/dev", "claimed/de",
                    "claimed/ar", "outbox", "bad", "pm_inbox", "_log", "_state"):
            (self.qroot / sub).mkdir(parents=True)
        self.q = qt.Queue(self.qroot)
        env = {
            "FT_RESIDENT_STATE_DIR": str(self.root / "orchestrator/v1/state/resident"),
            "FT_AGENTS_RUNTIME": str(self.root / "orchestrator/v1/state/agents_runtime.json"),
            "FT_RESIDENT_FAKE_LOG": str(self.root / "fake.log"),
        }
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        fake = self.root / "fake.py"
        fake.write_text(FAKE, encoding="utf-8")
        self.command = [sys.executable, str(fake)]

    def argv_log(self, wait_s=5.0):
        p = self.root / "fake.log"
        deadline = time.time() + wait_s
        while time.time() < deadline:
            if p.is_file() and p.read_text(encoding="utf-8").strip():
                break
            time.sleep(0.05)
        if not p.is_file():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]

    def write_poll_log(self, role, text, stamp="20270101T152902"):
        p = self.q.log / f"poll-{role}-{stamp}.log"
        p.write_text(text, encoding="utf-8")
        return p

    def seed_state(self, role="qa", log=None, pid=None, **extra):
        st = {"role": role, "session_id": f"ft-{role}-resident-20270101",
              "pid": pid, "bootstrapped": True, "wake_count": 1,
              "created_at": datetime.now(TZ).isoformat(timespec="seconds"),
              "model": "deepseek-v4.1-flash",
              "log": str(log) if log else None}
        st.update(extra)
        cr.write_state(self.root, role, st)
        return st

    def inbox_ticket(self, tid, role="qa", parallel_ok=False):
        dispatch = self.root / f"dispatch-{tid}.md"
        dispatch.write_text(
            "# 派单\n\n```yaml\nconflict:\n"
            f"  writes_tables: ['{tid.lower()}']\n  reads_tables: []\n"
            "  external_source: ''\n  workspace_paths: []\n"
            f"  parallel_ok: {'true' if parallel_ok else 'false'}\n```\n",
            encoding="utf-8")
        p = self.q.inbox / f"{tid}.1.md"
        fm = qt.make_ticket_fm(tid, role, "dev", "P1", 1,
                               pointer=str(dispatch), by="PM")
        qt.write_ticket(p, fm, f"# 待办：{tid}\n")
        return p


class TestCircuitOpenAndSwitch(CircuitRepo):
    def test_429_log_opens_circuit_and_wake_uses_fallback(self):
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log)
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log,
                                      persist=True)
        self.assertTrue(circuit["circuit_open"], circuit)
        self.assertEqual(circuit["model_override"], "custom-local:trusted-exec")
        self.assertIn("429", circuit["circuit_reason"])
        st = cr.read_state(self.root, "qa")
        self.assertTrue(st["circuit_open"])
        self.assertEqual(st["model_override"], "custom-local:trusted-exec")
        self.assertTrue(st["circuit_opened_at"])
        # 下次唤醒自动改用兜底模型（配置模型仍是 deepseek-v4.1-flash）
        info = cr.wake_resident("qa", "claim", self.root, command=self.command,
                                log_path=self.q.log / "poll-qa-20270101T160000.log")
        self.assertTrue(info["ok"], info)
        self.assertTrue(info["circuit_open"])
        argv = self.argv_log()
        self.assertEqual(argv[0][argv[0].index("--model") + 1],
                         "custom-local:trusted-exec")

    def test_invalid_completion_and_state_failure_open_circuit(self):
        log = self.write_poll_log(
            "qa", "Error: model provider invalid completion\n")
        self.seed_state(log=log)
        self.assertTrue(cr.evaluate_circuit(
            self.root, "qa", log_dir=self.q.log)["circuit_open"])
        # state 记录失败（无日志）同样熔断
        self.seed_state(log=None, last_error="429 rate limit exceeded")
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.root / "none")
        self.assertTrue(circuit["circuit_open"], circuit)

    def test_pid_alive_does_not_trigger(self):
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log, pid=os.getpid())
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log)
        self.assertFalse(circuit["circuit_open"], circuit)


class TestCooldownBypass(CircuitRepo):
    def test_fingerprint_gate_bypass_and_cap_5(self):
        qm = load_queue_monitor()
        q = SimpleNamespace(state=self.qroot / "_state", root=self.qroot)
        cfg = {"max_wakes_per_fingerprint": 3, "cooldown_s": 1800}
        now = datetime.now(TZ)
        fp = qm._fingerprint(["DS-QA-387.1"])
        qm.record_wake_gate(q, "qa", fp, now, cfg)
        # 无熔断：冷却内不唤醒（正常）
        allow, reason, _ = qm.check_wake_gate(q, "qa", fp,
                                              now + timedelta(minutes=4), cfg)
        self.assertEqual((allow, reason), (False, "cooldown"))
        # 熔断：绕过冷却
        allow, _, _ = qm.check_wake_gate(q, "qa", fp,
                                         now + timedelta(minutes=4), cfg,
                                         circuit_open=True)
        self.assertTrue(allow)
        # 累计上限放宽到 5，达 5 仍停（防风暴）
        for i in range(4):
            qm.record_wake_gate(q, "qa", fp, now + timedelta(minutes=5 + i), cfg)
        allow, reason, count = qm.check_wake_gate(
            q, "qa", fp, now + timedelta(minutes=10), cfg, circuit_open=True)
        self.assertEqual((allow, reason, count), (False, "max_wakes", 5))

    def test_plan_parallel_cooldown_bypass_on_429(self):
        qm = load_queue_monitor()
        self.inbox_ticket("DS-QA-387", parallel_ok=True)
        self.inbox_ticket("DS-QA-388", parallel_ok=True)
        pcfg = {"enabled": True, "gray_roles": ["qa"],
                "limits": {"qa": 2}, "inbox_multi_threshold": 2}
        now = datetime.now(TZ)
        ledger = {f"poll|qa|{tid}|1": now.isoformat(timespec="seconds")
                  for tid in ("DS-QA-387", "DS-QA-388")}
        # 项 8（2027-01-01）：冷却只防空转，可行动票无熔断也绕同票冷却立即投
        cands, _ = qm.plan_round(self.q, ledger, 1800, now, no_spawn=False,
                                 parallel_cfg=pcfg, repo_root=self.root)
        self.assertEqual(sorted(c["ticket"]["tid"] for c in cands),
                         ["DS-QA-387", "DS-QA-388"])
        # 合成 429 日志 → 熔断绕过冷却，两票都成候选
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log)
        cands, _ = qm.plan_round(self.q, ledger, 1800, now, no_spawn=False,
                                 parallel_cfg=pcfg, repo_root=self.root)
        self.assertEqual(sorted(c["ticket"]["tid"] for c in cands),
                         ["DS-QA-387", "DS-QA-388"])

    def test_plan_single_flight_cooldown_bypass_on_429(self):
        qm = load_queue_monitor()
        self.inbox_ticket("DS-QA-387")
        # claimed 未 seal 且 claimant 已死（常驻 pid 不存活）→ 单飞冷却挡投
        claimed = self.q.claimed_role("qa") / "DS-QA-386.1.md"
        fm = qt.make_ticket_fm("DS-QA-386", "qa", "dev", "P1", 1,
                               pointer="x.md", by="PM")
        fm["claimant"] = "sid-ft-qa-resident-20270101"
        fm["claimed_at"] = (datetime.now(TZ) - timedelta(hours=1)).isoformat(
            timespec="seconds")
        fm["lease_until"] = (datetime.now(TZ) + timedelta(hours=1)).isoformat(
            timespec="seconds")
        qt.write_ticket(claimed, fm, "# claimed\n")
        pcfg = {"enabled": False, "gray_roles": [], "limits": {},
                "inbox_multi_threshold": 2}
        now = datetime.now(TZ)
        ledger = {"poll|qa": now.isoformat(timespec="seconds")}
        self.seed_state(log=None)
        cands, _ = qm.plan_round(self.q, ledger, 1800, now, no_spawn=False,
                                 parallel_cfg=pcfg, repo_root=self.root)
        self.assertEqual(cands, [])  # 无熔断：冷却+claimed 未 seal → 不投
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log)
        cands, _ = qm.plan_round(self.q, ledger, 1800, now, no_spawn=False,
                                 parallel_cfg=pcfg, repo_root=self.root)
        self.assertEqual([c["ticket"]["tid"] for c in cands], ["DS-QA-387"])


class TestCircuitClose(CircuitRepo):
    def test_success_log_closes_and_restores_config_model(self):
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log)
        opened = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log,
                                     persist=True)
        self.assertTrue(opened["circuit_open"])
        # 兜底唤醒成功：更新的干净日志
        ok_log = self.write_poll_log("qa", "已认领 DS-QA-387，开始复核\n",
                                     stamp="20270101T160500")
        future = time.time() + 5
        os.utime(ok_log, (future, future))
        self.seed_state(log=ok_log, circuit_open=True,
                        model_override="custom-local:trusted-exec",
                        circuit_opened_at=opened["circuit_opened_at"],
                        circuit_reason=opened["circuit_reason"])
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log,
                                      persist=True)
        self.assertFalse(circuit["circuit_open"], circuit)
        self.assertIsNone(circuit["model_override"])
        st = cr.read_state(self.root, "qa")
        self.assertFalse(st["circuit_open"])
        self.assertTrue(st["circuit_closed_at"])
        # 恢复配置模型唤醒
        info = cr.wake_resident("qa", "claim", self.root, command=self.command,
                                log_path=self.q.log / "poll-qa-20270101T161000.log")
        self.assertTrue(info["ok"], info)
        self.assertFalse(info["circuit_open"])
        argv = self.argv_log()
        self.assertEqual(argv[0][argv[0].index("--model") + 1],
                         "deepseek-v4.1-flash")

    def test_claim_success_closes_and_old_429_not_retrigger(self):
        log = self.write_poll_log("qa", LOG_429)
        self.seed_state(log=log)
        opened = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log,
                                     persist=True)
        self.assertTrue(opened["circuit_open"])
        claim_ts = datetime.now(TZ) + timedelta(minutes=1)
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log,
                                      persist=True, claim_ts=claim_ts)
        self.assertFalse(circuit["circuit_open"], circuit)
        # 旧 429 日志仍是最新，但已处置 → 不重复熔断
        again = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log)
        self.assertFalse(again["circuit_open"], again)

    def test_no_failure_no_circuit(self):
        log = self.write_poll_log("qa", "正常完成，token 用量 4290\n")
        self.seed_state(log=log)
        circuit = cr.evaluate_circuit(self.root, "qa", log_dir=self.q.log)
        self.assertFalse(circuit["circuit_open"], circuit)


if __name__ == "__main__":
    unittest.main()
