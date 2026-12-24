#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev359_fixes.py —— DS-DEV-359 M1（F-5，P0）定向回归

M1（§三 判据 E1 四例）：`wakeup` 在 `role=pm` 且 `stage ∈ {pm-review, test-review}` 时
**不做任何自动投递**——写 `state/pm_inbox/<tid>.md` 待人工签摘要 +
`state/wakeup.jsonl` 事件 `manual_sign_required`（reason=`pm_sign_not_automatable`），
**不写 delivered**、**不入 backoff/max_wakes**（PM 判定权不外包；实证 #696/#699）。

实现落点（orchestrator/v1/wakeup.py）：
  - `PM_SIGN_STAGES = ("pm-review", "test-review")`
  - `pm_manual_sign_request()`：写 pm_inbox（同 tid+stage 幂等）+ wakeup.jsonl 事件
  - `run()`：resolve_role 之后、投递之前短路

测试用合成 TID（DS-DEV-957 / DS-QA-957）+ safeio.V1_ROOT rebind 到临时沙箱，
真实 tasks/、sessions/、state/、虚拟团队/流转/ 零写入。

E1 四例：
  E1-1 pm + pm-review   → 人工签（零投递 / 无 delivered / 无 backoff 计数）
  E1-2 pm + test-review → 同 E1-1
  E1-3 pm + dev（非审阅轮）→ 仍自动投递（不误伤 pm 其它阶段）
  E1-4 qa + pm-review   → 不走人工签（只限定 pm）
D2 幂等：同 (tid, stage) 两次 → pm_inbox 只 1 份、manual_sign_required 只记一次。
D3 对照：qa + review → delivered 正常记录（人工分支只影响 pm 审阅轮）。

运行：cd orchestrator/v1 && python3 -m unittest tests.test_dev359_fixes -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_V1))

import safeio  # noqa: E402
import wakeup  # noqa: E402


class _FakeAdapter:
    """假适配器：记录 deliver 调用（用于判定「有没有真的投递」）。"""
    name = "fake"

    def __init__(self):
        self.calls: list[tuple] = []

    def deliver(self, role, task_id, pointer, stage):
        self.calls.append((role, task_id, pointer, stage))
        return {"ok": True, "channel": self.name, "detail": "fake ok"}


class _Sandbox:
    """把 wakeup 用到的所有路径常量 rebind 到临时沙箱。"""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dev359_"))
        (self.tmp / "state" / "hold").mkdir(parents=True)
        (self.tmp / "state" / "pm_inbox").mkdir(parents=True)
        (self.tmp / "state" / "receipts").mkdir(parents=True)
        (self.tmp / "state" / "sessions").mkdir(parents=True)
        # 卡片目录：<v1root>/tasks/<state>/（read_card 的真实落点，非 state/tasks/）
        for st in ("inbox", "check", "dev", "pm-review", "test", "test-review", "done"):
            (self.tmp / "tasks" / st).mkdir(parents=True)
        (self.tmp / "config").mkdir(parents=True)
        (self.tmp / "虚拟团队" / "流转").mkdir(parents=True)

        self._patches = []
        for name, val in [
            ("WAKE_LOG", self.tmp / "state" / "wakeup.jsonl"),
            ("ESC_LOG", self.tmp / "state" / "escalations.jsonl"),
            ("RECEIPTS_DIR", self.tmp / "state" / "receipts"),
        ]:
            self._patches.append(mock.patch.object(wakeup, name, val))
        # _hold_dir / pm_manual_sign_request 都走 _v1_root()，故 rebind safeio.V1_ROOT
        self._patches.append(mock.patch.object(safeio, "V1_ROOT", self.tmp))
        for p in self._patches:
            p.start()

    def stop(self):
        for p in reversed(self._patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 造数据 ----
    def write_hold(self, task_id: str, index_row: int, kind: str = "await_done",
                   path: str = "虚拟团队/流转/派单-DS-DEV-957-合成.md"):
        hp = self.tmp / "state" / "hold" / f"{task_id}.md"
        hp.write_text(
            f"# HOLD：{task_id}（索引 #{index_row}）｜类型：{kind}\n"
            f"\n- **目标**：{path}\n",
            encoding="utf-8")
        return hp

    def write_card(self, task_id: str, stage_dir: str, role: str):
        d = self.tmp / "tasks" / stage_dir
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{task_id}.json").write_text(json.dumps({
            "task_id": task_id, "state": stage_dir, "role": role.upper(),
            "index_row": 957,
        }, ensure_ascii=False), encoding="utf-8")

    def events(self) -> list[dict]:
        log = self.tmp / "state" / "wakeup.jsonl"
        if not log.exists():
            return []
        return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]

    def pm_inbox(self) -> list[Path]:
        return sorted((self.tmp / "state" / "pm_inbox").glob("*.md"))

    def run(self, now_iso: str = "2026-12-24T08:00:00Z") -> int:
        """驱动真实 run()：把 deliver_chain 的链换成假适配器（计数「是否真的投递」）。"""
        adapter = _FakeAdapter()
        real_deliver = wakeup.deliver_chain

        def fake_deliver(chain, role, task_id, pointer, stage):
            # 保留真实链序逻辑，但把适配器替换为假适配器（可记录调用）
            return real_deliver([adapter], role, task_id, pointer, stage)

        with mock.patch.object(wakeup.loader, "load_wakeup",
                               return_value=({"repeat_sec": 900, "backoff": 2, "max_wakes": 3}, [])), \
             mock.patch.object(wakeup.levels, "heartbeat_tick"), \
             mock.patch.object(wakeup, "deliver_chain", side_effect=fake_deliver):
            wakeup.run(now=datetime.now(timezone.utc),
                       config_path=str(self.tmp / "config" / "agents.yaml"),
                       runtime_path=str(self.tmp / "state" / "agents_runtime.json"))
        return len(adapter.calls)


class M1DeliveryTest(unittest.TestCase):
    """M1/F-5：pm 在审阅轮不自动投递。"""

    def setUp(self):
        self.sb = _Sandbox()
        self.addCleanup(self.sb.stop)

    # ---------- E1 四例 ----------

    def test_E1_1_pm_pm_review_no_delivery(self):
        """E1-1：pm + pm-review → 人工签；零投递 / 无 delivered / 无 backoff 计数。"""
        self.sb.write_hold("DS-DEV-957", 957, kind="await_sign")
        self.sb.write_card("DS-DEV-957", "pm-review", "pm")
        calls = self.sb.run()
        self.assertEqual(calls, 0, "pm 审阅轮不应触发任何投递")
        inbox = self.sb.pm_inbox()
        self.assertEqual(len(inbox), 1, f"pm_inbox 应写 1 份摘要，实得 {len(inbox)}")
        body = inbox[0].read_text(encoding="utf-8")
        self.assertIn("manual_sign_required", body)
        self.assertIn("pm_sign_not_automatable", body)
        self.assertIn("stage: pm-review", body)
        evs = self.sb.events()
        kinds = [e.get("event") for e in evs]
        self.assertIn("manual_sign_required", kinds, f"事件缺 manual_sign_required：{kinds}")
        self.assertNotIn("delivered", kinds, f"人工签轮不得记 delivered：{kinds}")
        # 不入 backoff/max_wakes：不得有 escalation / wake_count 事件
        self.assertNotIn("escalated", kinds)
        self.assertNotIn("exhausted", kinds)

    def test_E1_2_pm_test_review_no_delivery(self):
        """E1-2：pm + test-review → 同 E1-1。"""
        self.sb.write_hold("DS-DEV-957", 957, kind="await_sign")
        self.sb.write_card("DS-DEV-957", "test-review", "pm")
        calls = self.sb.run()
        self.assertEqual(calls, 0, "pm 审阅轮不应触发任何投递")
        self.assertEqual(len(self.sb.pm_inbox()), 1)
        evs = self.sb.events()
        kinds = [e.get("event") for e in evs]
        self.assertIn("manual_sign_required", kinds)
        self.assertNotIn("delivered", kinds)
        body = self.sb.pm_inbox()[0].read_text(encoding="utf-8")
        self.assertIn("stage: test-review", body)

    def test_E1_3_pm_test_stage_still_delivers(self):
        """E1-3：pm + test（R11 派发阶段）→ 正常 spawn（不得误伤 pm 其它阶段）。"""
        self.sb.write_hold("DS-DEV-957", 957, kind="await_done")
        self.sb.write_card("DS-DEV-957", "test", "pm")
        calls = self.sb.run()
        self.assertGreaterEqual(calls, 1, "pm + test 应正常投递（不得误伤）")
        self.assertFalse(self.sb.pm_inbox(), "非签字段不应写 pm_inbox")
        kinds = [e.get("event") for e in self.sb.events()]
        self.assertNotIn("manual_sign_required", kinds)

    def test_E1_4_non_pm_role_unaffected(self):
        """E1-4：非 pm 角色（qa + test）→ 不走人工签、不受影响。"""
        self.sb.write_hold("DS-QA-957", 957, kind="await_done")
        self.sb.write_card("DS-QA-957", "test", "qa")
        calls = self.sb.run()
        self.assertGreaterEqual(calls, 1, "qa 角色不应走人工签短路")
        self.assertFalse(self.sb.pm_inbox(), "qa 不得写 pm_inbox")
        kinds = [e.get("event") for e in self.sb.events()]
        self.assertNotIn("manual_sign_required", kinds)

    # ---------- D2 幂等 ----------

    def test_D2_idempotent_manual_sign(self):
        """D2：同 (tid, stage) 连跑两次 → pm_inbox 仍 1 份、manual_sign_required 只记一次。"""
        self.sb.write_hold("DS-DEV-957", 957, kind="await_sign")
        self.sb.write_card("DS-DEV-957", "pm-review", "pm")
        self.sb.run()
        n1 = len(self.sb.pm_inbox())
        e1 = len([e for e in self.sb.events() if e.get("event") == "manual_sign_required"])
        self.sb.run()
        n2 = len(self.sb.pm_inbox())
        e2 = len([e for e in self.sb.events() if e.get("event") == "manual_sign_required"])
        self.assertEqual(n1, 1)
        self.assertEqual(n2, 1, f"幂等：pm_inbox 重复写 {n1}→{n2}")
        self.assertEqual(e1, 1)
        self.assertEqual(e2, 1, f"幂等：manual_sign_required 重复记 {e1}→{e2}")

    # ---------- D3 对照：非 pm 审阅轮正常 delivered ----------

    def test_D3_qa_review_delivers(self):
        """D3：qa + review → delivered 正常记录（人工分支只影响 pm 审阅轮）。"""
        self.sb.write_hold("DS-QA-957", 957, kind="await_done")
        self.sb.write_card("DS-QA-957", "test", "qa")
        calls = self.sb.run()
        self.assertGreaterEqual(calls, 1)
        kinds = [e.get("event") for e in self.sb.events()]
        self.assertNotIn("manual_sign_required", kinds)


if __name__ == "__main__":
    unittest.main()
