"""DS-DEV-081 单测：hold 文件类型陈旧修复（write_hold idempotent 态变不刷新）。

覆盖派单 §三 J1~J3：
  J1 类型变更刷新：先 drift 后 await_done → 头部类型为 await_done，旧件入 _resolved/；
  J2 同型幂等保留：同 kind 连写两次 → mtime 不变、_resolved/ 无新增；
  J3 非幂等路径与解除路径行为不变。

隔离约定（DS-DEV-080）：全程 tempfile 沙箱 + monkeypatch，禁触碰实盘 state/hold/。
负向自证（J4）：修复前（HEAD）副本上 J1 用例必翻红——见 data/dsdev081/。
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

import orchestrator
import safeio


class HoldSandbox(unittest.TestCase):
    """沙箱：临时 V1 根 + 临时 HOLD 目录；tearDown 只删沙箱句柄。"""

    def setUp(self):
        self._stack = ExitStack()
        self.root = Path(self._stack.enter_context(tempfile.TemporaryDirectory(
            prefix="v1ut_hold081_")))
        self.hold = self.root / "state" / "hold"
        self.hold.mkdir(parents=True)
        self._stack.callback(self._stack.close)
        self._stack.enter_context(mock.patch.object(safeio, "V1_ROOT", self.root))
        self._stack.enter_context(mock.patch.object(orchestrator, "V1_ROOT", self.root))
        self._stack.enter_context(mock.patch.object(orchestrator, "HOLD", self.hold))
        self.task = {"task_id": "DS-DEV-081", "index_row": 597,
                     "state": "dev", "history": [], "pending_at": {}}

    def tearDown(self):
        self._stack.close()

    def write1(self, kind, **kw):
        return orchestrator.write_hold(self.task, kind, ["原因·" + kind], **kw)

    def kind_of(self):
        text = (self.hold / "DS-DEV-081.md").read_text(encoding="utf-8")
        for line in text.splitlines()[:6]:
            if "｜类型：" in line:
                return line.split("｜类型：", 1)[1].strip()
        return None


class TestJ1TypeChangeRefresh(HoldSandbox):
    def test_type_change_refreshes_and_archives_old(self):
        """J1：drift → await_done（均 idempotent=True）：新件类型=await_done，旧 drift 件入 _resolved/。"""
        self.write1("drift", idempotent=True)
        self.write1("await_done", idempotent=True)
        self.assertEqual(self.kind_of(), "await_done")
        resolved = sorted((self.hold / "_resolved").glob("DS-DEV-081_*.md"))
        self.assertEqual(len(resolved), 1, f"_resolved 应恰有 1 份旧件：{resolved}")
        self.assertIn("｜类型：drift", resolved[0].read_text(encoding="utf-8"))

    def test_type_change_from_unparseable_old_file_refreshes(self):
        """旧件缺类型行（历史/损坏件）→ 视为类型不同，照样刷新留档。"""
        p = self.hold / "DS-DEV-081.md"
        p.write_text("# HOLD：DS-DEV-081\n\n（无类型头的陈旧件）\n", encoding="utf-8")
        self.write1("await_sign", idempotent=True)
        self.assertEqual(self.kind_of(), "await_sign")
        self.assertTrue((self.hold / "_resolved").is_dir())

    def test_idempotent_false_path_unchanged(self):
        """J1 边界：idempotent=False 旧行为不变——任何已存在件都 rename 留档后重写。"""
        self.write1("drift")  # 非幂等
        m1 = (self.hold / "DS-DEV-081.md").stat().st_mtime_ns
        time.sleep(0.01)
        self.write1("drift")  # 同型 + 非幂等 → 仍重写
        self.assertNotEqual(m1, (self.hold / "DS-DEV-081.md").stat().st_mtime_ns)
        self.assertEqual(len(list((self.hold / "_resolved").glob("*.md"))), 1)


class TestJ2IdempotentSameKind(HoldSandbox):
    def test_same_kind_twice_no_rewrite_no_archive(self):
        """J2：同 kind 连写两次 → mtime 不变、_resolved/ 无新增。"""
        first = self.write1("await_done", idempotent=True)
        self.assertIsNotNone(first)
        m1 = first.stat().st_mtime_ns
        time.sleep(0.01)
        second = self.write1("await_done", idempotent=True)
        self.assertIsNone(second, "同型第二次应返回 None（幂等）")
        self.assertEqual(m1, first.stat().st_mtime_ns, "同型第二次不得重写（mtime 必须不变）")
        self.assertFalse((self.hold / "_resolved").exists(), "_resolved 不得有新增")

    def test_same_kind_many_rounds_still_single_file(self):
        """await_done 逐轮 advance 场景：10 轮同型 → 文件 1 份、_resolved 0 份。"""
        for _ in range(10):
            self.write1("await_done", idempotent=True)
        self.assertEqual(self.kind_of(), "await_done")
        resolved = self.hold / "_resolved"
        self.assertFalse(resolved.exists() and any(resolved.iterdir()),
                         "同型多轮不得产生 _resolved 留档")


class TestJ3NoTouchElse(HoldSandbox):
    def test_resolve_hold_semantics_unchanged(self):
        """hold 解除路径语义不变：resolve_hold 仍把现件 rename 入 _resolved/。"""
        self.write1("await_sign", idempotent=True)
        orchestrator.resolve_hold("DS-DEV-081")
        self.assertFalse((self.hold / "DS-DEV-081.md").exists())
        resolved = list((self.hold / "_resolved").glob("DS-DEV-081_resolved_*.md"))
        self.assertEqual(len(resolved), 1)

    def test_kind_helper(self):
        self.write1("drift", idempotent=True)
        self.assertEqual(orchestrator._hold_kind(self.hold / "DS-DEV-081.md"), "drift")
        self.assertIsNone(orchestrator._hold_kind(self.hold / "不存在.md"))
        bad = self.hold / "bad.md"
        bad.write_text("无类型\n", encoding="utf-8")
        self.assertIsNone(orchestrator._hold_kind(bad))


if __name__ == "__main__":
    unittest.main()