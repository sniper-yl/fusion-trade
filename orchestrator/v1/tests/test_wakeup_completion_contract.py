#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_wakeup_completion_contract.py
—— DS-DEV-343 自动闭环投递全链路可靠性（完成契约 + 路由 + parked 出口）

覆盖派单 §二.1–3：
  ① 完成契约：DONE 文件为唯一完成判据；投递成功后立即查 DONE 文件；
     DONE 已落盘 → completed 事件（不递增 n）；DONE 未落盘 → delivered + 墙钟超时重投
     （DONE_TIMEOUT_S=3600，取值依据见 wakeup.py 注释：2×idle_s=1800 / 4×repeat_sec=900）。
     turn_state 降级为提示：completed 事件只认 DONE 文件，不认 turn_state='completed'。
  ② 路由修复：resolve_role 的 check/dev 阶段按卡片 role 字段路由（DE→de、AR→ar、
     QA→qa），非默认角色留痕 warning；卡片 role 缺失时回退 STATE_ROLE。
  ③ parked 出口：max_wakes 升级后墙钟窗口（PARKED_REDELIVER_S=3600）已过 → 重投一轮
     （不 continue 永久卡死）；未到窗口 → 跳过本轮；墙钟窗口与退避计数分离。

测试沙箱沿用 tests/test_wakeup.py 的 WakeupSandbox（真实文件读写，不 mock _read_jsonl）：
episode 计数依赖 wakeup.jsonl / escalations.jsonl 跨轮累积，mock 读路径会破坏计数语义。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_wakeup_completion_contract
"""
from __future__ import annotations

import sys
import unittest
from datetime import timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import wakeup  # noqa: E402
from adapters.base import DeliveryResult  # noqa: E402
from tests.test_wakeup import (  # noqa: E402
    DEFAULT_PARAMS, FakeAdapter, WakeupSandbox,
)


def _write_done(sb: WakeupSandbox, task_id: str, *, role: str | None = None,
                stage: str = "dev") -> None:
    """在沙箱 state/receipts/ 落 DONE 文件（完成契约的判据来源）。

    DS-DEV-352 D1：DONE 判定改为 (单号, 阶段) 复合键，回执须带 frontmatter `stage:`
    才算本阶段完成——夹具默认写 `stage: dev`（本文件场景卡片均在 dev 阶段）。"""
    receipts = sb.root / "state" / "receipts"
    receipts.mkdir(parents=True, exist_ok=True)
    name = f"DONE_{role}_{task_id}.md" if role else f"DONE_{task_id}.md"
    (receipts / name).write_text(
        f"---\ntask_id: {task_id}\nstage: {stage}\n---\n\n# DONE · {task_id}\n",
        encoding="utf-8")


class FakeAdapterTurn(FakeAdapter):
    """turn_state 可控的假适配器（DS-DEV-343 ①：turn_state 只用于提示）。"""

    def __init__(self, name: str, turn_state: str, **kw) -> None:
        super().__init__(name, **kw)
        self.turn_state = turn_state

    def deliver(self, role, task_id, pointer_path, stage):
        super().deliver(role, task_id, pointer_path, stage)
        return DeliveryResult(ok=True, channel=self.name, detail="done",
                              retryable=False, turn_state=self.turn_state)


class TestResolveRoleRouting(WakeupSandbox):
    """② 角色映射与卡阶段目录映射对齐（直接验证 resolve_role 纯函数面）。"""

    def _resolve(self, tid: str, hold_kind: str, card_state: str,
                  card_role: str | None = "DEV"):
        self.add_hold(tid, hold_kind)
        hold, why = wakeup.parse_hold(self.root / "state" / "hold" / f"{tid}.md")
        self.assertIsNotNone(hold, why)
        card = {"role": card_role} if card_role is not None else {}
        warnings: list[str] = []
        role, stage = wakeup.resolve_role(hold, card_state, card, warnings)
        return role, stage, warnings

    def test_a01_dev_stage_card_de_routes_to_de(self):
        role, stage, warns = self._resolve("DS-DEV-910", "await_done", "dev", "DE")
        self.assertEqual((role, stage), ("de", "dev"))
        self.assertTrue(any("卡片 role=de" in w for w in warns))

    def test_a02_dev_stage_card_dev_no_warning(self):
        role, stage, warns = self._resolve("DS-DEV-911", "await_done", "dev", "DEV")
        self.assertEqual((role, stage), ("dev", "dev"))
        self.assertEqual(warns, [])

    def test_a03_check_stage_card_de_routes_to_de(self):
        role, stage, warns = self._resolve("DS-DEV-912", "await_done", "check", "DE")
        self.assertEqual((role, stage), ("de", "check"))
        self.assertTrue(any("卡片 role=de" in w for w in warns))

    def test_a04_check_stage_card_ar_routes_to_ar(self):
        role, stage, warns = self._resolve("DS-DE-913", "await_done", "check", "AR")
        self.assertEqual((role, stage), ("ar", "check"))
        self.assertTrue(any("卡片 role=ar" in w for w in warns))

    def test_a05_test_stage_ignores_card_role_always_qa(self):
        role, stage, warns = self._resolve("DS-DEV-914", "await_sign", "test", "DE")
        self.assertEqual((role, stage), ("qa", "test"))
        self.assertEqual(warns, [])

    def test_a06_pm_review_and_test_review_always_pm(self):
        for i, stage in enumerate(("pm-review", "test-review")):
            role, got_stage, warns = self._resolve(
                f"DS-DEV-91{i}", "await_done", stage, "DE")
            self.assertEqual((role, got_stage), ("pm", stage))
            self.assertEqual(warns, [])

    def test_a07_card_role_missing_falls_back_to_state_role(self):
        role, stage, warns = self._resolve("DS-DEV-916", "await_done", "dev", None)
        self.assertEqual((role, stage), ("dev", "dev"))
        self.assertEqual(warns, [])

    def test_a08_dev_stage_card_qa_routes_qa(self):
        role, stage, warns = self._resolve("DS-DEV-917", "await_done", "dev", "QA")
        self.assertEqual((role, stage), ("qa", "dev"))
        self.assertTrue(any("卡片 role=qa" in w for w in warns))


class TestDoneFileCompletion(WakeupSandbox):
    """① 完成契约：completed 只认 DONE 文件；turn_state 不参与完成判定。"""

    def _setup(self, tid: str) -> None:
        self.add_hold(tid, "await_done")
        self.add_card(tid, "dev")

    def test_b01_done_landed_records_completed_not_delivered(self):
        tid = "DS-DEV-920"
        self._setup(tid)
        _write_done(self, tid)
        self.run_wakeup([FakeAdapter("fake")], now=self.t0)
        events = self.jsonl("state/wakeup.jsonl")
        completed = [e for e in events if e.get("event") == "completed"]
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0]["task_id"], tid)
        self.assertTrue(completed[0].get("done_file"))
        self.assertFalse([e for e in events if e.get("event") == "delivered"])

    def test_b02_no_done_records_delivered(self):
        tid = "DS-DEV-921"
        self._setup(tid)
        self.run_wakeup([FakeAdapter("fake")], now=self.t0)
        events = self.jsonl("state/wakeup.jsonl")
        delivered = [e for e in events if e.get("event") == "delivered"]
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0]["turn_state"], "accepted")
        self.assertFalse([e for e in events if e.get("event") == "completed"])

    def test_b03_turn_state_completed_not_used_for_completion(self):
        tid = "DS-DEV-922"
        self._setup(tid)
        self.run_wakeup([FakeAdapterTurn("fake", "completed")], now=self.t0)
        events = self.jsonl("state/wakeup.jsonl")
        self.assertFalse([e for e in events if e.get("event") == "completed"])
        delivered = [e for e in events if e.get("event") == "delivered"]
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0]["turn_state"], "completed")
        self.assertNotIn("done_file", delivered[0])
class TestParkedExit(WakeupSandbox):
    """③ parked 出口：max_wakes 升级后按墙钟窗口重投，不再永久 continue。"""

    def _escalations(self, tid: str) -> list[dict]:
        return [e for e in self.jsonl("state/escalations.jsonl")
                if e.get("task_id") == tid and e.get("reason") == "max_wakes"]

    def _parked_events(self) -> list[dict]:
        return [e for e in self.jsonl("state/wakeup.jsonl")
                if e.get("event") == "parked_redeliver"]

    def _run_episode(self, tid: str, adapter, params: dict) -> None:
        self.add_hold(tid, "await_done")
        self.add_card(tid, "dev")
        self.run_wakeup([adapter], now=self.t0, params=params)
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=1801),
                       params=params)
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=5402),
                       params=params)

    def test_c01_max_wakes_then_redeliver_after_window(self):
        tid = "DS-DEV-930"
        params = dict(DEFAULT_PARAMS, max_wakes=3)
        adapter = FakeAdapter("fake")
        self._run_episode(tid, adapter, params)
        self.assertEqual(len(adapter.calls), 3)
        self.assertEqual(len(self._escalations(tid)), 1)

        # 升级后墙钟窗口未过：跳过本轮（continue），不重投也不重复升级
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=6402),
                       params=params)
        self.assertEqual(len(adapter.calls), 3)
        self.assertEqual(self._parked_events(), [])
        self.assertEqual(len(self._escalations(tid)), 1)

        # 墙钟窗口已过：重投一轮，不重复升级
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=20000),
                       params=params)
        self.assertEqual(len(adapter.calls), 4)
        self.assertEqual(len(self._parked_events()), 1)
        self.assertEqual(len(self._escalations(tid)), 1)

    def test_c02_max_wakes_then_skip_before_window(self):
        tid = "DS-DEV-931"
        params = dict(DEFAULT_PARAMS, max_wakes=3)
        adapter = FakeAdapter("fake")
        self._run_episode(tid, adapter, params)
        # 升级后墙钟窗口内多轮 cron 均跳过；与退避计数分离（不重置 n、不重复升级）
        for sec in (1000, 2000, 3500):
            self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=5402 + sec),
                           params=params)
        self.assertEqual(len(adapter.calls), 3)
        self.assertEqual(self._parked_events(), [])
        self.assertEqual(len(self._escalations(tid)), 1)
class TestWallClockTimeout(WakeupSandbox):
    """① 墙钟超时回收：DONE 未落盘且超过 DONE_TIMEOUT_S → timeout_redeliver。"""

    def test_d01_timeout_redeliver(self):
        tid = "DS-DEV-940"
        self.add_hold(tid, "await_done")
        self.add_card(tid, "dev")
        adapter = FakeAdapter("fake")
        self.run_wakeup([adapter], now=self.t0)
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=3601))
        events = self.jsonl("state/wakeup.jsonl")
        timeouts = [e for e in events if e.get("event") == "timeout_redeliver"]
        self.assertEqual(len(timeouts), 1)
        self.assertEqual(timeouts[0]["task_id"], tid)
        delivered = [e for e in events if e.get("event") == "delivered"]
        self.assertEqual(len(delivered), 2)

    def test_d02_done_file_prevents_timeout_redeliver(self):
        tid = "DS-DEV-941"
        self.add_hold(tid, "await_done")
        self.add_card(tid, "dev")
        adapter = FakeAdapter("fake")
        self.run_wakeup([adapter], now=self.t0)
        _write_done(self, tid)
        self.run_wakeup([adapter], now=self.t0 + timedelta(seconds=3601))
        events = self.jsonl("state/wakeup.jsonl")
        self.assertEqual(len([e for e in events if e.get("event") == "completed"]), 1)
        self.assertEqual([e for e in events if e.get("event") == "timeout_redeliver"], [])
        self.assertEqual(len([e for e in events if e.get("event") == "delivered"]), 1)


if __name__ == "__main__":
    unittest.main()
