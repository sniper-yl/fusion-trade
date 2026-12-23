#!/usr/bin/env python3
"""orchestrator/v1 · test_structure_gate_356.py —— DS-DEV-356 F7 结构门（E4）

覆盖派单 §二.4 / §三 E4：**只判结构、不判 PASS/FAIL**
  - 派单必含章节：§一 范围 / §四 约束；§十 四字段（标题或内容任一等价）
  - 交付件件数：派单写明几件就数几件；未写明只要求 ≥1 件 + 首行合规
  - 复核报告必含章节：结论 / 三必答 / 数据口径 / 指标来源 / Evidence Matrix
  - 不合格 → 返回 ok=False + missing 列表（**verdict 恒为 None**，无 PASS/FAIL）
  - 存量豁免：enforced() 默认 False（无 config/STRUCTURE_GATE_SINCE）→ 不退回

隔离：mock safeio.V1_ROOT → 临时目录（check_dispatch 不落盘；enforced 读 sandbox config）。
运行：cd orchestrator/v1 && python3 -m unittest -v test_structure_gate_356
"""
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import safeio
import structure_gate as sg

GOOD_DISPATCH = """# 派单：DS-DEV-901

## §一 范围
- 只做 X

## §四 约束
- 不碰 Y

## §十 Git 结案四字段
- 交付件：`虚拟团队/流转/交付-DS-DEV-901-x.md`
- patch：`虚拟团队/流转/patch-DS-DEV-901-x.patch`
- 基线：`abc1234`
"""

GOOD_REPORT = """# 复核报告：DS-QA-901

## 结论
PASS

## 三必答
数据口径声明：无
指标来源声明：无
未成交：无

## 数据口径
无

## 指标来源
无

## Evidence Matrix
| E 项 | 命令 |
"""


class StructureGateSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_sg_")
        self.root = Path(self._tmp.name)
        self._p = mock.patch.object(safeio, "V1_ROOT", self.root)
        self._p.start()
        (self.root / "config").mkdir(parents=True, exist_ok=True)
        (self.root / "flow").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._p.stop()
        self._tmp.cleanup()


class TestCheckDispatch(StructureGateSandbox):
    def test_valid_dispatch(self):
        p = self.root / "d.md"
        p.write_text(GOOD_DISPATCH, encoding="utf-8")
        g = sg.check_dispatch(p)
        self.assertTrue(g["ok"], g)
        self.assertEqual(g["missing"], [])
        self.assertIsNone(g["verdict"], "结构门不产 PASS/FAIL：verdict 恒 None")

    def test_missing_section_one(self):
        p = self.root / "d.md"
        p.write_text(GOOD_DISPATCH.replace("## §一 范围", "## 其它"), encoding="utf-8")
        g = sg.check_dispatch(p)
        self.assertFalse(g["ok"])
        self.assertTrue(any("§一" in m or "一 范围" in m for m in g["missing"]), g["missing"])

    def test_missing_section_four(self):
        p = self.root / "d.md"
        p.write_text(GOOD_DISPATCH.replace("## §四 约束", "## 其它"), encoding="utf-8")
        g = sg.check_dispatch(p)
        self.assertFalse(g["ok"])
        self.assertIsNone(g["verdict"])

    def test_missing_four_fields(self):
        text = GOOD_DISPATCH.replace("## §十 Git 结案四字段", "## 尾巴")
        text = text.replace("交付件：", "x：").replace("patch：", "y：").replace("基线：", "z：")
        p = self.root / "d.md"
        p.write_text(text, encoding="utf-8")
        g = sg.check_dispatch(p)
        self.assertFalse(g["ok"])
        self.assertTrue(any("四字段" in m for m in g["missing"]), g["missing"])

    def test_old_format_fields_without_heading(self):
        # 老格式派单无 §十 标题，但 交付件/patch/基线 三字段齐全 → 合规
        text = GOOD_DISPATCH.replace("## §十 Git 结案四字段", "## 其它")
        p = self.root / "d.md"
        p.write_text(text, encoding="utf-8")
        self.assertTrue(sg.check_dispatch(p)["ok"])

    def test_missing_file(self):
        g = sg.check_dispatch(self.root / "nope.md")
        self.assertFalse(g["ok"])
        self.assertIn("派单文件不存在", " ".join(g["missing"]))


class TestCheckDeliverables(StructureGateSandbox):
    def test_one_deliverable_ok(self):
        (self.root / "flow" / "交付-DS-DEV-901-x.md").write_text(
            "# 交付：DS-DEV-901\n\n## 一\n内容\n", encoding="utf-8")
        g = sg.check_deliverables(self.root / "flow", "DS-DEV-901")
        self.assertTrue(g["ok"], g)
        self.assertIsNone(g["verdict"])

    def test_no_deliverable(self):
        g = sg.check_deliverables(self.root / "flow", "DS-DEV-901")
        self.assertFalse(g["ok"])
        self.assertTrue(any("无交付件" in m for m in g["missing"]), g["missing"])

    def test_expected_count_not_met(self):
        (self.root / "flow" / "交付-DS-DEV-901-x.md").write_text(
            "# 交付：DS-DEV-901\n\n内容\n", encoding="utf-8")
        g = sg.check_deliverables(self.root / "flow", "DS-DEV-901",
                                  dispatch_text="交付件：2 件")
        self.assertFalse(g["ok"])
        self.assertTrue(any("2" in m or "件" in m for m in g["missing"]), g["missing"])

    def test_expected_count_met(self):
        for suf in ("a", "b"):
            (self.root / "flow" / f"交付-DS-DEV-901-{suf}.md").write_text(
                "# 交付：DS-DEV-901\n\n内容\n", encoding="utf-8")
        g = sg.check_deliverables(self.root / "flow", "DS-DEV-901",
                                  dispatch_text="交付件：2 件")
        self.assertTrue(g["ok"], g)

    def test_other_task_not_counted(self):
        (self.root / "flow" / "交付-DS-DEV-901-x.md").write_text(
            "# 交付：DS-DEV-901\n内容\n", encoding="utf-8")
        (self.root / "flow" / "交付-DS-DEV-9011-y.md").write_text(
            "# 交付：DS-DEV-9011\n内容\n", encoding="utf-8")
        g = sg.check_deliverables(self.root / "flow", "DS-DEV-901")
        # 前缀边界：DS-DEV-9011 不应被算作 DS-DEV-901 的交付件
        self.assertTrue(g["ok"])
        self.assertEqual(g.get("count", 1), 1)


class TestCheckReviewReport(StructureGateSandbox):
    def test_all_sections_present(self):
        rp = self.root / "flow" / "复核报告-DS-QA-901-x.md"
        rp.write_text(GOOD_REPORT, encoding="utf-8")
        # 隔离矩阵机检（只测结构门，不测 Evidence Matrix 七列本身）
        with mock.patch("orchestrator.validate_evidence_matrix", return_value=(True, [])):
            g = sg.check_review_report(rp)
        self.assertTrue(g["ok"], g)
        self.assertIsNone(g["verdict"])

    def test_missing_conclusion(self):
        rp = self.root / "flow" / "复核报告-DS-QA-901-x.md"
        text = GOOD_REPORT.replace("## 结论", "## 其它")
        rp.write_text(text, encoding="utf-8")
        with mock.patch("orchestrator.validate_evidence_matrix", return_value=(True, [])):
            g = sg.check_review_report(rp)
        self.assertFalse(g["ok"])
        self.assertTrue(any("结论" in m for m in g["missing"]), g["missing"])

    def test_missing_evidence_matrix(self):
        rp = self.root / "flow" / "复核报告-DS-QA-901-x.md"
        rp.write_text(GOOD_REPORT.replace("## Evidence Matrix", "## 其它"), encoding="utf-8")
        g = sg.check_review_report(rp)
        self.assertFalse(g["ok"])
        self.assertTrue(any("Evidence Matrix" in m for m in g["missing"]), g["missing"])
        self.assertIsNone(g["verdict"])


class TestEnforcedDefaultDormant(StructureGateSandbox):
    def test_enforced_false_without_config(self):
        # 无 config/STRUCTURE_GATE_SINCE → 默认 dormant（存量交付不受影响，§四-9）
        rp = self.root / "flow" / "复核报告-DS-QA-901-x.md"
        rp.write_text(GOOD_REPORT, encoding="utf-8")
        self.assertFalse(sg.enforced(rp))

    def test_enforced_true_when_since_set_and_file_newer(self):
        since = self.root / "config" / "STRUCTURE_GATE_SINCE"
        since.write_text("2026-01-01", encoding="utf-8")
        rp = self.root / "flow" / "复核报告-DS-QA-901-x.md"
        rp.write_text(GOOD_REPORT, encoding="utf-8")
        # 文件 mtime 明显晚于 2026-01-01 → enforced True
        import os
        ts = datetime(2026, 6, 1, tzinfo=timezone.utc).timestamp()
        os.utime(rp, (ts, ts))
        self.assertTrue(sg.enforced(rp))


if __name__ == "__main__":
    unittest.main()
