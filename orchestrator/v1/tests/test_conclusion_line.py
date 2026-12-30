# -*- coding: utf-8 -*-
"""DS-DEV-735 C2/D2 单测：结论行识别（引用块/列表前缀 + 行首锚定反例）。"""
from __future__ import annotations

import unittest

import sign_gate


class TestConclusionLine(unittest.TestCase):
    def test_supported_forms(self):
        cases = (
            ("结论：PASS", "PASS"),
            ("**结论**：PASS", "PASS"),
            ("> **结论**：PASS_WITH_CAVEAT", "PASS_WITH_CAVEAT"),
            ("- 结论: PASS", "PASS"),
            ("  > 结论：FAIL（原因）", "FAIL（原因）"),
            ("> - 结论：BLOCK", "BLOCK"),
            ("+ **结论**: PASS", "PASS"),
        )
        for line, expected in cases:
            with self.subTest(line=line):
                info = sign_gate.conclusion_line(line)
                self.assertIsNotNone(info)
                self.assertEqual(info[0], 1)
                self.assertEqual(info[1], line)
                self.assertEqual(info[2], expected)
                self.assertEqual(sign_gate._conclusion_value(line), expected)

    def test_line_anchor_counterexamples(self):
        """R2：行首锚定；正文段落中出现「结论」不得识别。"""
        negatives = (
            "本节结论如下，详见下表。",
            "正文提到 结论：PASS 但并非结论行",
            "分析结果见结论：PASS",
            "## 结论段说明",
        )
        for line in negatives:
            with self.subTest(line=line):
                self.assertIsNone(sign_gate.conclusion_line(line))
                self.assertEqual(sign_gate._conclusion_value(line), "")

    def test_lineno_and_raw_output_and_blocking(self):
        text = "# 复核报告：DS-QA-370\n\n正文\n\n> **结论**：**PASS_WITH_CAVEAT**\n"
        info = sign_gate.conclusion_line(text)
        self.assertIsNotNone(info)
        self.assertEqual(info[0], 5)
        self.assertEqual(info[1], "> **结论**：**PASS_WITH_CAVEAT**")
        self.assertFalse(sign_gate.has_blocking_verdict(text))
        fail_text = text.replace("PASS_WITH_CAVEAT", "FAIL（证据缺口）")
        self.assertTrue(sign_gate.has_blocking_verdict(fail_text))
        self.assertEqual(sign_gate.conclusion_line(fail_text)[0], 5)

    def test_heading_section_priority_unchanged(self):
        text = "## 结论\n\nPASS_WITH_CAVEAT\n\n## 其它\n\n结论：FAIL\n"
        self.assertEqual(sign_gate._conclusion_value(text), "PASS_WITH_CAVEAT")
        self.assertFalse(sign_gate.has_blocking_verdict(text))


if __name__ == "__main__":
    unittest.main()
