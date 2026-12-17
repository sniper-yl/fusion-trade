#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_wakeup_pointer_stage.py —— DS-DEV-341 QA 阶段投递指针按 stage 选择

覆盖派单 §二：
  ① test 阶段存在 R11 派单件 → 返回 R11 件（排序末项）
  ② test 阶段无 R11 件 → 回退通用件
  ③ dev 阶段即使存在 R11 件也返回通用件（stage-blind 回归面）
  ④ glob 无命中仍返回可读模式串（不拼绝对路径）
  ⑤ test 阶段多个 R11 件 → 取排序末项

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_wakeup_pointer_stage
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import wakeup  # noqa: E402

TID = "DS-DEV-341"
GENERIC = "派单-DS-DEV-341-通用开发派单.md"  # CJK 排序在 R11 之后，模拟通用件为 glob 末项
R11 = "派单-DS-DEV-341-R11-独立复核-测试质量.md"
R11_ALT = "派单-DS-DEV-341-R11-独立复核-测试质量2.md"  # 排序在 R11 之后


class PointerStageSandbox(unittest.TestCase):
    """隔离 v1_root 到临时目录（safeio.V1_ROOT 打补丁，实盘零触碰）。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_ptrstage_")
        # 生产布局镜像：V1_ROOT=<repo>/orchestrator/v1，pointer_for 取
        # _v1_root().parent.parent 作 repo 根，故夹具按此两级搭建。
        self.v1 = Path(self._tmp.name) / "repo" / "orchestrator" / "v1"
        self.repo = self.v1.parent.parent
        flow = self.repo / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        p = mock.patch.object(safeio, "V1_ROOT", self.v1)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def _write(self, name: str) -> None:
        (self.repo / "虚拟团队" / "流转" / name).write_text("# fixture\n", encoding="utf-8")

    # ---- 派单 §二 用例 ------------------------------------------------------
    def test_01_test_stage_prefers_r11_pointer(self):
        """① test 阶段存在 R11 派单件 → 返回 R11 件。"""
        self._write(GENERIC)
        self._write(R11)
        got = wakeup.pointer_for(TID, "test")
        self.assertEqual(got, f"虚拟团队/流转/{R11}")

    def test_02_test_stage_without_r11_falls_back_to_generic(self):
        """② test 阶段无 R11 件 → 回退通用件。"""
        self._write(GENERIC)
        got = wakeup.pointer_for(TID, "test")
        self.assertEqual(got, f"虚拟团队/流转/{GENERIC}")

    def test_03_dev_stage_ignores_r11_pointer(self):
        """③ dev 阶段即使存在 R11 件也返回通用件（stage-blind 回归面）。"""
        self._write(GENERIC)
        self._write(R11)
        got = wakeup.pointer_for(TID, "dev")
        self.assertEqual(got, f"虚拟团队/流转/{GENERIC}")

    def test_04_no_hits_returns_readable_pattern(self):
        """④ glob 无命中仍返回可读模式串（不拼绝对路径）。"""
        got = wakeup.pointer_for("DS-DEV-999", "test")
        self.assertEqual(got, "虚拟团队/流转/派单-DS-DEV-999-*.md")
        self.assertNotIn(str(self._tmp.name), got)

    def test_05_test_stage_multiple_r11_takes_last_sorted(self):
        """⑤ test 阶段多个 R11 件 → 取排序末项。"""
        self._write(GENERIC)
        self._write(R11)
        self._write(R11_ALT)
        got = wakeup.pointer_for(TID, "test")
        self.assertEqual(got, f"虚拟团队/流转/{R11_ALT}")

    def test_06_default_stage_none_keeps_generic_behavior(self):
        """无 stage 形参（默认 None）行为与修复前一致：通用 glob 排序末项。"""
        self._write(GENERIC)
        self._write(R11)
        got = wakeup.pointer_for(TID)
        self.assertEqual(got, f"虚拟团队/流转/{GENERIC}")


if __name__ == "__main__":
    unittest.main()
