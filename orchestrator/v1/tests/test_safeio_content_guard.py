#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_safeio_content_guard.py —— DS-DEV-328 safeio 白名单内容守卫测试

只测本单新增契约；所有违规留痕均被 safeio.V1_ROOT 沙箱截获，绝不写真实
orchestrator/v1/state/violations.jsonl。
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
REPO_ROOT = BASE.parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402

IDX = REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md"
FLOW = REPO_ROOT / "虚拟团队" / "流转" / "01-任务变更流水.md"
LEDGER = REPO_ROOT / "虚拟团队" / "05-台账.md"


class TestSafeIoContentGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev328_guard_"))
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        p = mock.patch.object(safeio, "V1_ROOT", self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def _idx(self, text: str) -> Path:
        f = self.tmp / "00-任务闭环索引.md"
        f.write_text(text, encoding="utf-8")
        return f

    def _flow(self, text: str) -> Path:
        f = self.tmp / "01-任务变更流水.md"
        f.write_text(text, encoding="utf-8")
        return f

    def test_e1_index_single_status_change_allowed(self):
        old = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 待复核 | x |\n"
        new = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 结案 | x |\n"
        f = self._idx(old)
        self.assertEqual(safeio.guard_write(f, op="write-back", content=new), f.resolve())

    def test_e2_missing_content_fails_closed(self):
        f = self._idx("line\nline\n")
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(f, op="advance")
        self.assertIn("fail closed", str(ctx.exception))

    def test_e3_flow_exact_tail_append_allowed(self):
        old = "| 回合 | 日期 | 任务编号 | 动作 | 执行方 |\n|---|---|---|---|---|\n| **1371** | 2026-12-14 | **DS-DEV-319** | 结案 | PM |\n"
        new = old + "| **1372** | 2026-12-14 | **DS-DEV-328** | 结案 | DEV |\n"
        f = self._flow(old)
        self.assertEqual(safeio.guard_write(f, op="write-back", content=new), f.resolve())

    def test_e4_idempotent_noop_allowed(self):
        idx_old = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 待复核 | x |\n"
        i = self._idx(idx_old)
        self.assertEqual(safeio.guard_write(i, op="advance", content=idx_old), i.resolve())
        flow_old = "| 回合 | 日期 | 任务编号 | 动作 | 执行方 |\n|---|---|---|---|---|\n| **1371** | 2026-12-14 | **DS-DEV-328** | 结案 | PM |\n"
        f = self._flow(flow_old)
        self.assertEqual(safeio.guard_write(f, op="write-back", content=flow_old), f.resolve())

    def test_e5_real_authority_files_untouched_and_pass_noop(self):
        for path in (IDX, FLOW):
            text = path.read_text(encoding="utf-8")
            safeio.guard_write(path, op="write-back", content=text)
            self.assertEqual(path.read_text(encoding="utf-8"), text)
        self.assertFalse((self.tmp / "state" / "violations.jsonl").exists())

    def test_r1_missing_target_rejects(self):
        missing = self.tmp / "00-任务闭环索引.md"
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(missing, op="advance", content="anything\n")
        self.assertIn("目标文件不存在或不可读", str(ctx.exception))

    def test_r2_index_noncontrolled_status_rejects(self):
        old = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 待复核 | x |\n"
        new = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 复核报告 | x |\n"
        f = self._idx(old)
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(f, op="write-back", content=new)
        self.assertIn("索引状态值非法或非状态格变化", str(ctx.exception))

    def test_r2b_flow_malformed_columns_rejects(self):
        # R2：流水尾部追加 4 列 / 6 列行（非五列）均拒，文件零改动
        flow = self._flow("# 流水\n\n| PM-9 | t | 结案 | x | y |\n")
        base = flow.read_text(encoding="utf-8")
        for bad in (
            "| PM-10 | t | 结案 | x |\n",           # 4 列
            "| PM-10 | t | 结案 | x | y | z |\n",   # 6 列
        ):
            with self.assertRaises(safeio.SafeWriteError, msg=bad):
                safeio.guard_write(flow, op="advance", content=base + bad)
            self.assertEqual(flow.read_text(encoding="utf-8"), base)

    def test_r2c_index_nonstatus_cell_change_rejects(self):
        # R1：索引行数不变、状态格不变，但其他字节变（备注格）→ 拒
        idx = self._idx("| DS-DEV-328 | 已派发 | 备注A |\n")
        tampered = "| DS-DEV-328 | 已派发 | 备注B |\n"
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(idx, op="advance", content=tampered)
        self.assertIn("非状态格变化", str(ctx.exception))
        self.assertEqual(idx.read_text(encoding="utf-8"),
                         "| DS-DEV-328 | 已派发 | 备注A |\n")

    def test_r3_index_row_count_change_rejects(self):
        old = "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n| 653 | **DS-DEV-328** | 待复核 | x |\n"
        new = old + "| 654 | **DS-DEV-329** | 已派发 | y |\n"
        f = self._idx(old)
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(f, op="advance", content=new)
        self.assertIn("索引行数变化", str(ctx.exception))

    def test_r4_flow_extra_tail_rows_rejects(self):
        old = "| 回合 | 日期 | 任务编号 | 动作 | 执行方 |\n|---|---|---|---|---|\n| **1371** | 2026-12-14 | **DS-DEV-319** | 结案 | PM |\n"
        new = old + "| **1372** | 2026-12-14 | **DS-DEV-328** | 结案 | DEV |\n| **1373** | 2026-12-14 | **DS-DEV-329** | 已派发 | DEV |\n"
        f = self._flow(old)
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(f, op="write-back", content=new)
        self.assertIn("流水追加超过一行", str(ctx.exception))

    def test_r5_flow_existing_row_modification_rejects(self):
        old = "| 回合 | 日期 | 任务编号 | 动作 | 执行方 |\n|---|---|---|---|---|\n| **1371** | 2026-12-14 | **DS-DEV-319** | 结案 | PM |\n"
        new = old.replace("结案 | PM", "执行中 | PM")
        f = self._flow(old)
        with self.assertRaises(safeio.SafeWriteError):
            safeio.guard_write(f, op="write-back", content=new)

    def test_r6_ledger_forbidden_and_violations_sandboxed(self):
        with self.assertRaises(safeio.SafeWriteError):
            safeio.guard_write(LEDGER, op="write-back", content=LEDGER.read_text(encoding="utf-8"))
        v = self.tmp / "state" / "violations.jsonl"
        self.assertTrue(v.exists())
        last = json.loads(v.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["op"], "write-back")          # 留痕含 op
        self.assertIn("05-台账.md", last["target"])
        self.assertTrue(last["guard"].strip())              # 留痕含 reason（guard 字段）

    def test_r7_nonwhitelist_outside_v1_rejects(self):
        outside = self.tmp.parent / "dsdev328_outside_v1.md"
        outside.write_text("x\n", encoding="utf-8")
        self.addCleanup(outside.unlink, missing_ok=True)
        with self.assertRaises(safeio.SafeWriteError) as ctx:
            safeio.guard_write(outside, op="write", content="x\n")
        self.assertIn("越界写目标", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
