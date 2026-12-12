#!/usr/bin/env python3
"""orchestrator/v1 · test_three_read_085_shorthand.py —— 简写单号展开单测

背景：台账回合标题常写 `DS-DEV-291/292` 简写，旧解析器只认完整前缀 `DS-DEV-292`，
导致该单在该回合被判「非主语」→ 证据级偏低 → 与索引不一致 → 误报三源不一致 drift。

覆盖：
  A. 展开：一级 / 多级 / SL 线
  B. 不误伤：`/#行号`、日期、已写全形式、普通文本
  C. 集成：subject_level 对简写回合正确判级（DS-DEV-291/292 派 R11 → 292 得 3）
  D. 回归：完整写法与既有规则（括号内他单不算主语）不受影响

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_three_read_085_shorthand
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import three_read  # noqa: E402


class TestExpandShorthand(unittest.TestCase):
    """A. 展开规则。"""

    def test_single_level(self):
        self.assertEqual(
            three_read.expand_shorthand("DS-DEV-291/292 派 R11"),
            "DS-DEV-291 DS-DEV-292 派 R11")

    def test_multi_level(self):
        self.assertEqual(
            three_read.expand_shorthand("DS-DE-044/047/048/049/050 五单合并"),
            "DS-DE-044 DS-DE-047 DS-DE-048 DS-DE-049 DS-DE-050 五单合并")

    def test_sl_line(self):
        self.assertEqual(
            three_read.expand_shorthand("SL-DEV-054/055 未完成"),
            "SL-DEV-054 SL-DEV-055 未完成")

    def test_qa_line(self):
        self.assertEqual(
            three_read.expand_shorthand("DS-QA-261/262 的 R11 派单件已补出"),
            "DS-QA-261 DS-QA-262 的 R11 派单件已补出")


class TestNoFalseExpansion(unittest.TestCase):
    """B. 不误伤。"""

    def test_row_number_not_expanded(self):
        # `/#613` 是索引行号，不是单号
        s = "DS-DEV-293/#613 派 R11"
        self.assertEqual(three_read.expand_shorthand(s), s)

    def test_date_not_expanded(self):
        s = "2026-12-10 · DS-DEV-291 受理"
        self.assertEqual(three_read.expand_shorthand(s), s)

    def test_already_full_not_duplicated(self):
        s = "DS-DEV-291 与 DS-DEV-292 分别受理"
        self.assertEqual(three_read.expand_shorthand(s), s)

    def test_plain_text_untouched(self):
        s = "本轮无单号，只有数字 291/292"
        self.assertEqual(three_read.expand_shorthand(s), s)

    def test_empty(self):
        self.assertEqual(three_read.expand_shorthand(""), "")


class TestSubjectLevelWithShorthand(unittest.TestCase):
    """C. 集成：展开后能正确归主语、判级。"""

    LINE = "## 回合 PM-1257 · 2026-12-10 · DS-DEV-291/292 派 R11 + DS-DEV-293 维持打回（等待重落 DONE）"

    def test_second_shorthand_id_gets_level3(self):
        rid = three_read._round_id(self.LINE)
        self.assertEqual(three_read.subject_level(self.LINE, "DS-DEV-292", rid), 3)

    def test_first_id_still_level3(self):
        rid = three_read._round_id(self.LINE)
        self.assertEqual(three_read.subject_level(self.LINE, "DS-DEV-291", rid), 3)

    def test_unmentioned_id_returns_none(self):
        # DS-DEV-290 不在该回合 → 不得被展开波及
        rid = three_read._round_id(self.LINE)
        self.assertIsNone(three_read.subject_level(self.LINE, "DS-DEV-290", rid))

    def test_bracket_sibling_still_not_subject(self):
        # 回归：括号内他单不算主语（DS-DEV-078 规则不得被本次改动破坏）
        line = "## 回合 DEV-068 · 2026-12-10 · DS-DEV-072 交付（DS-AR-070 裁定落地）"
        rid = three_read._round_id(line)
        self.assertEqual(three_read.subject_level(line, "DS-DEV-072", rid), 2)
        self.assertIsNone(three_read.subject_level(line, "DS-AR-070", rid))

    def test_full_form_unchanged(self):
        # 已写全的回合不受展开影响
        line = "## 回合 PM-1258 · 2026-12-10 · DS-DEV-293/#613 派 R11 DS-QA-263·DS-DEV-291/#611 与 DS-DEV-292/#612 待复核"
        rid = three_read._round_id(line)
        for tid in ("DS-DEV-293", "DS-DEV-291", "DS-DEV-292"):
            self.assertEqual(three_read.subject_level(line, tid, rid), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
