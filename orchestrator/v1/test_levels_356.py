#!/usr/bin/env python3
"""orchestrator/v1 · test_levels_356.py —— DS-DEV-356 §九 分级 / 三类熔断 / 告警 / 幂等

覆盖派单 §二.6 / §三 E6、E7、E8：
  - L0–L4 各一次故障注入（按失败次数与滞留时长分级）
  - 单卡熔断（≥6 次）→ L4 停单 hold(stopped_l4)，**其余卡不受影响**（E7 隔离）；resume_card 解除
  - 角色熔断（同角色连续 3 张不同卡失败）→ 停该角色自动投递，他角色不受影响；record_success 恢复
  - 全局熔断（5 分钟内 ≥5 张不同卡失败 / heartbeat 停摆）→ 整体降级；窗口过期恢复
  - 告警幂等（E8）：同 (任务,阶段,级别,nonce) 窗口内不重复写；换 nonce 必写
  - heartbeat_tick / heartbeat_stalled

隔离：mock safeio.V1_ROOT → 临时目录，实盘 state/ 零触碰。
运行：cd orchestrator/v1 && python3 -m unittest -v test_levels_356
"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import levels
import safeio

T0 = datetime(2026, 12, 23, 0, 0, 0, tzinfo=timezone.utc)


class LevelsSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_levels_")
        self.root = Path(self._tmp.name)
        (self.root / "state" / "hold").mkdir(parents=True, exist_ok=True)
        (self.root / "config").mkdir(parents=True, exist_ok=True)
        self._p = mock.patch.object(safeio, "V1_ROOT", self.root)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        self._tmp.cleanup()

    def esc_lines(self) -> list[dict]:
        p = self.root / "state" / "escalations.jsonl"
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class TestClassifyL0toL4(LevelsSandbox):
    def test_levels_by_failure_count(self):
        # 依次注入失败：1→L0, 3→L1, 4→L3, 6→L4（CARD_L4_FAILS=6 / ROLE_STREAK=3 / UPGRADE=ROLE+1）
        got = {}
        for _ in range(6):
            r = levels.record_failure("DS-DEV-901", "dev", "dev", "wake_fail", now=T0)
            got[r["fails"]] = r["level"]
        self.assertEqual(got[1], "L0")
        self.assertEqual(got[2], "L0")
        self.assertEqual(got[3], "L1")
        self.assertEqual(got[4], "L3")
        self.assertEqual(got[5], "L3")
        self.assertEqual(got[6], "L4")

    def test_l0_backoff_grows(self):
        r1 = levels.record_failure("DS-DEV-901", "dev", "dev", "wake_fail", now=T0)
        self.assertEqual(r1["backoff_s"], 900)
        r2 = levels.record_failure("DS-DEV-901", "dev", "dev", "wake_fail", now=T0)
        self.assertEqual(r2["backoff_s"], 1800)

    def test_l3_by_elapsed(self):
        card = {"fails": 1, "first_at": "2026-12-23T00:00:00Z"}
        lv, _, _ = levels.classify(card, now=T0 + timedelta(seconds=int(levels.UPGRADE_AFTER_S)))
        self.assertEqual(lv, "L3")

    def test_l4_by_elapsed(self):
        card = {"fails": 1, "first_at": "2026-12-23T00:00:00Z"}
        lv, _, _ = levels.classify(card, now=T0 + timedelta(seconds=int(levels.L4_AFTER_S)))
        self.assertEqual(lv, "L4")


class TestCardBreakerE6E7(LevelsSandbox):
    def test_card_breaker_trigger_and_isolation_and_resume(self):
        for _ in range(levels.CARD_L4_FAILS):
            levels.record_failure("DS-DEV-901", "dev", "dev", "wake_fail", now=T0)
        hits = levels.check_breakers(T0)
        card_hits = [h for h in hits if h["kind"] == "card"]
        self.assertEqual(len(card_hits), 1)
        self.assertEqual(card_hits[0]["task_id"], "DS-DEV-901")

        # L4 停单：只给该卡写 hold（kind=stopped_l4），E7 隔离——别的卡不触发
        hp = levels.stop_card("DS-DEV-901", "dev", ["L4 停单"],
                              now=T0)
        self.assertTrue(hp.exists())
        txt = hp.read_text(encoding="utf-8")
        self.assertIn("stopped_l4", txt)
        self.assertIn("DS-DEV-901", txt)
        self.assertNotIn("DS-DEV-902", txt, "E7 隔离：只给停的单写 hold")

        # 单卡熔断不影响角色/全局抑制（其他在途卡继续）
        self.assertIsNone(levels.suppress_dispatch("dev", T0),
                          "单卡熔断只停该卡，不抑制同角色其他卡")

        # PM 显式 resume → 解除
        self.assertTrue(levels.resume_card("DS-DEV-901"))
        self.assertFalse(hp.exists())
        self.assertEqual([h for h in levels.check_breakers(T0) if h["kind"] == "card"], [])


class TestRoleBreaker(LevelsSandbox):
    def test_role_breaker_trigger_and_recover(self):
        levels.heartbeat_tick(T0)  # 确保 heartbeat 不触发全局
        for tid in ("DS-DEV-901", "DS-DEV-902", "DS-DEV-903"):
            levels.record_role_failure("dev", tid, now=T0)
        hits = levels.check_breakers(T0)
        self.assertTrue(any(h["kind"] == "role" and h.get("role") == "dev" for h in hits),
                        hits)
        self.assertEqual(levels.suppress_dispatch("dev", T0), "role")
        self.assertIsNone(levels.suppress_dispatch("qa", T0),
                          "角色熔断只停该角色，他角色不受影响")

        # 恢复：record_success 清空该角色连续失败链
        levels.record_success("DS-DEV-901", "dev", "dev", now=T0)
        self.assertIsNone(levels.suppress_dispatch("dev", T0))


class TestGlobalBreaker(LevelsSandbox):
    def test_global_breaker_five_cards_in_window_and_window_recover(self):
        levels.heartbeat_tick(T0)
        for i in range(levels.GLOBAL_CARDS):
            levels.record_failure(f"DS-DEV-90{i}", "dev", "dev", "wake_fail", now=T0)
        hits = levels.check_breakers(T0)
        self.assertTrue(any(h["kind"] == "global" and h.get("key") == "window" for h in hits),
                        hits)
        self.assertEqual(levels.suppress_dispatch("dev", T0), "global")
        self.assertEqual(levels.suppress_dispatch("qa", T0), "global",
                         "全局熔断抑制所有角色")

        # 恢复：5 分钟窗口过后 recent 清空（心跳续新防停摆误判）
        t_after = T0 + timedelta(seconds=int(levels.GLOBAL_WINDOW_S) + 1)
        levels.heartbeat_tick(t_after)
        self.assertIsNone(levels.suppress_dispatch("dev", t_after))

    def test_heartbeat_stall_global(self):
        levels.heartbeat_tick(T0)
        self.assertFalse(levels.heartbeat_stalled(T0 + timedelta(seconds=10)))
        t_stall = T0 + timedelta(seconds=int(levels.STALL_S) + 1)
        self.assertTrue(levels.heartbeat_stalled(t_stall))
        hits = levels.check_breakers(t_stall)
        self.assertTrue(any(h["kind"] == "global" and h.get("key") == "heartbeat_stall"
                            for h in hits), hits)
        # 心跳恢复 → 停摆解除
        levels.heartbeat_tick(t_stall)
        self.assertFalse(levels.heartbeat_stalled(t_stall))


class TestEscalateNonceIdempotency(LevelsSandbox):
    def test_escalate_fields_and_nonce_dedup(self):
        ok1 = levels.escalate("L3", "DS-DEV-901", "dev", "dev", "max_wakes", "升级",
                              action="人工介入", nonce="N1", now=T0)
        self.assertTrue(ok1)
        esc = self.esc_lines()
        self.assertEqual(len(esc), 1)
        rec = esc[0]
        for k in ("at", "level", "task_id", "stage", "kind", "detail", "action"):
            self.assertIn(k, rec, f"escalations.jsonl 缺字段 {k}（现有 schema 用 at 记时间）")
        self.assertEqual(rec["level"], "L3")
        self.assertEqual(rec["task_id"], "DS-DEV-901")

        # 同 nonce 窗口内 → 不重复写
        ok2 = levels.escalate("L3", "DS-DEV-901", "dev", "dev", "max_wakes", "升级",
                              action="人工介入", nonce="N1", now=T0 + timedelta(seconds=10))
        self.assertFalse(ok2)
        self.assertEqual(len(self.esc_lines()), 1)

        # 换 nonce → 换指纹 → 必写（E8）
        ok3 = levels.escalate("L3", "DS-DEV-901", "dev", "dev", "max_wakes", "升级",
                              action="人工介入", nonce="N2", now=T0 + timedelta(seconds=20))
        self.assertTrue(ok3)
        self.assertEqual(len(self.esc_lines()), 2)

        # 同 nonce 窗口已过 → 允许再写
        t_late = T0 + timedelta(seconds=int(levels.DEDUP_WINDOW_S) + 1)
        ok4 = levels.escalate("L3", "DS-DEV-901", "dev", "dev", "max_wakes", "升级",
                              action="人工介入", nonce="N1", now=t_late)
        self.assertTrue(ok4)
        self.assertEqual(len(self.esc_lines()), 3)

    def test_unknown_level_raises(self):
        with self.assertRaises(ValueError):
            levels.escalate("L9", "DS-DEV-901", "dev", "dev", "x", "d", now=T0)


if __name__ == "__main__":
    unittest.main()
