#!/usr/bin/env python3
"""orchestrator/v1 · test_state_map.py —— E3 映射表单测 + C1 写守卫 + C3 漂移防线

运行：cd orchestrator/v1 && python3 -m unittest -v test_state_map
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import safeio
import state_map as sm
from safeio import REPO_ROOT, SafeWriteError


class TestMapping(unittest.TestCase):
    """E3：7 态↔受控六词映射表（立项单 §二）逐条断言。"""

    def test_six_words_match_project_charter(self):
        self.assertEqual(
            sm.CONTROLLED_WORDS,
            ["暂缓", "已派发", "执行中", "待复核", "复核通过", "结案"])

    def test_seven_states(self):
        self.assertEqual(sm.SKELETON_STATES,
                         ["inbox", "check", "dev", "pm-review", "test", "test-review", "done"])

    def test_state_to_word(self):  # 立项单 §二 表逐行（test-review 按 DS-DEV-356 F8 落 None）
        expect = {"inbox": "暂缓", "check": "已派发", "dev": "执行中",
                  "pm-review": None, "test": "待复核", "test-review": None, "done": "结案"}
        self.assertEqual(sm.STATE_TO_WORD, expect)

    def test_word_to_state_inverse(self):  # 六词反查唯一（内部态 key 为 None，不参与双向断言）
        for w, s in sm.WORD_TO_STATE.items():
            if sm.STATE_TO_WORD[s] is None:
                continue  # pm-review / test-review：骨架内部态，反向条目只服务索引→卡片对齐
            self.assertEqual(sm.STATE_TO_WORD[s], w, f"双向映射断裂：{w}<->{s}")
        # 内部态的索引→卡片方向仍必须可解析（事件 7「复核通过」推进 test → test-review）
        self.assertEqual(sm.state_for_word("复核通过"), "test-review")
        self.assertEqual(sm.STATE_TO_WORD["test-review"], None)

    def test_test_review_no_word_but_compatible(self):
        # DS-DEV-356 F8：test-review 期间索引持「复核通过」（事件 7 写回）或滞后「待复核」都不判 drift
        self.assertIsNone(sm.STATE_TO_WORD["test-review"])
        self.assertIsNone(sm.word_of("test-review"))
        self.assertTrue(sm.is_compatible("test-review", "复核通过"))
        self.assertTrue(sm.is_compatible("test-review", "待复核"))
        self.assertFalse(sm.is_compatible("test-review", "执行中"))
        self.assertFalse(sm.is_compatible("test-review", "结案"))

    def test_pm_review_no_word_but_compatible(self):
        self.assertIsNone(sm.STATE_TO_WORD["pm-review"])
        self.assertTrue(sm.is_compatible("pm-review", "执行中"))
        self.assertFalse(sm.is_compatible("pm-review", "待复核"))
        self.assertFalse(sm.is_compatible("pm-review", "结案"))

    def test_compatibility_all_mapped_states(self):
        for st, w in sm.STATE_TO_WORD.items():
            if w:
                self.assertTrue(sm.is_compatible(st, w))

    def test_invalid_word_rejected(self):
        for bad in ["闭环", "已交付", "✅", "🟢", "已结案·闭环", "复核单已派", ""]:
            with self.assertRaises(ValueError, msg=bad):
                sm.validate_word(bad)

    def test_level_order(self):
        self.assertEqual([sm.level(w) for w in
                          ["暂缓", "已派发", "执行中", "待复核", "复核通过", "结案"]],
                         [0, 1, 2, 3, 4, 5])

    def test_real_id_admitted(self):
        for tid in ["DS-DE-256", "DS-DEV-051", "DS-QA-184", "SL-DEV-052", "DS-AR-046"]:
            ok, _ = sm.id_allowed(tid)
            self.assertTrue(ok, tid)
        self.assertEqual(sm.line_section("SL-DEV-052"), "SL")
        self.assertEqual(sm.line_section("DS-DE-256"), "DS")
        self.assertEqual(sm.role_segment("DS-DEV-051"), "DEV")

    def test_proto_ids_rejected(self):
        ok, msg = sm.id_allowed("T-9001")
        self.assertFalse(ok)
        self.assertIn("废弃", msg)
        for bad in ["DS-XX-1", "DS-DEV", "PM-935", "DS-DE-256X", "SL-PM-01", "DS-DEV-5"]:
            self.assertFalse(sm.id_allowed(bad)[0], bad)


class TestAuthoritySelfCheck(unittest.TestCase):
    """C3：映射表漂移防线——真 01 原文必须一致；构造漂移样例必须报差。"""

    def test_selfcheck_passes_on_repo(self):
        p = REPO_ROOT / "虚拟团队" / "纲领" / "01-状态与流程定义.md"
        self.assertEqual(sm.selfcheck(p), [])

    def test_selfcheck_detects_drift(self):
        bad = Path(__file__).resolve().parent / "tests" / "fixtures" / "01-漂移样例-缺复核通过.md"
        diff = sm.selfcheck(bad)
        self.assertTrue(diff, "漂移样例未检出，防线失效")
        self.assertIn("复核通过", diff[0])


class TestSafeWriteGuard(unittest.TestCase):
    """C1：骨架写权契约（DS-DEV-312 后）——索引/流水按白名单放行（status_word/flow_water 更新），台账仍拒 + 留痕。"""

    def setUp(self):
        # DS-DEV-080：违规留痕写入沙箱，不污染实盘 state/violations.jsonl
        self._sandbox = Path(tempfile.mkdtemp(prefix="v1ut_sm_"))
        (self._sandbox / "state").mkdir(parents=True, exist_ok=True)
        self._patch = mock.patch.object(safeio, "V1_ROOT", self._sandbox)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        shutil.rmtree(self._sandbox, ignore_errors=True)

    def test_authority_files_forbidden(self):
        """DS-DEV-312 后写权契约对齐：索引/流水放行（白名单），台账仍拒写。"""
        # E1：05-台账.md 不在白名单——仍拒写（契约不变）
        with self.assertRaises(SafeWriteError):
            safeio.guard_write(REPO_ROOT / "虚拟团队/05-台账.md")
        # E2/E3：索引/流水在白名单——guard_write 返回路径、不抛 SafeWriteError
        for f in [REPO_ROOT / "虚拟团队/流转/00-任务闭环索引.md",
                  REPO_ROOT / "虚拟团队/流转/01-任务变更流水.md"]:
            p = safeio.guard_write(f, content=f.read_text(encoding="utf-8"))
            self.assertEqual(p, f.resolve())

    def test_authority_whitelist_boundary(self):
        """E4/R3：用途边界契约锁定——索引/流水仅 status_word/flow_water 更新可写。

        实现现状（显式标注「实现待加固」）：safeio.guard_write 仅按文件名放行
        （safeio.py:50-59），未校验写入内容是否确为 status_word/flow_water 更新；
        内容校验属行为变更，另立加固单（派单 §1.3）。本断言锁定白名单**成员边界**
        （恰为这两个文件放行、台账拒写），不依赖 safeio 当前实现细节，实现加固后
        本断言仍成立；不得据此放行越权写。
        """
        # 白名单成员边界：恰为索引/流水两文件放行
        for f in [REPO_ROOT / "虚拟团队/流转/00-任务闭环索引.md",
                  REPO_ROOT / "虚拟团队/流转/01-任务变更流水.md"]:
            p = safeio.guard_write(f, content=f.read_text(encoding="utf-8"))
            self.assertEqual(p, f.resolve())
        # 台账不在白名单：拒写
        with self.assertRaises(SafeWriteError):
            safeio.guard_write(REPO_ROOT / "虚拟团队/05-台账.md")

    def test_outside_v1_forbidden(self):
        for f in [REPO_ROOT / "src/backtest/engine.py",
                  Path("/tmp/x.json")]:
            with self.assertRaises(SafeWriteError):
                safeio.guard_write(f)

    def test_inside_v1_allowed(self):
        p = safeio.guard_write(safeio.V1_ROOT / "state/_guard_test.json")
        self.assertEqual(p.name, "_guard_test.json")

    def test_violation_logged(self):
        log = safeio.V1_ROOT / "state" / "violations.jsonl"
        before = log.stat().st_size if log.exists() else 0
        try:
            safeio.guard_write(REPO_ROOT / "虚拟团队/05-台账.md", op="unit_test")
        except SafeWriteError:
            pass
        self.assertGreater(log.stat().st_size, before, "违规未留痕")


if __name__ == "__main__":
    unittest.main(verbosity=2)
