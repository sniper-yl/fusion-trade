#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_dev715_matrix_gate.py —— PM-1644 矩阵闸门加固单测

覆盖：
  T1 正文/三必答先提及「Evidence Matrix」→ 不误判（PM-1644 加固目标）
  T2 无「Evidence Matrix」字样 → 失败
  T3 表格列数/列名不合规 → 失败（不误放行）
  T4 缺 E1–E5 行 → 失败

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_dev715_matrix_gate
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import queue_ticket as qt  # noqa: E402


class TestMatrixGate(unittest.TestCase):
    HEAD = "| " + " | ".join(qt.MATRIX_HEADER) + " |"
    SEP = "|" + "---|" * 7
    ROWS = "\n".join(f"| E{k} | cmd | summary | path | mtime | 1 | md5 |" for k in range(1, 6))
    BLOCK = f"## §六 Evidence Matrix\n\n{HEAD}\n{SEP}\n{ROWS}"

    def test_prose_before_heading_does_not_false_fail(self):
        text = "# 交付：DS-DEV-715\n\n1. **指标来源声明**：见 §六 Evidence Matrix。\n\n" + self.BLOCK
        ok, detail = qt._check_matrix(text)
        self.assertTrue(ok, detail)
        self.assertIn("E1", detail)

    def test_no_heading_fails(self):
        ok, detail = qt._check_matrix("# 交付：DS-DEV-715\n\n无证据矩阵")
        self.assertFalse(ok)
        self.assertIn("无", detail)

    def test_bad_columns_fail(self):
        text = "## Evidence Matrix\n\n| a | b |\n|---|---|\n" + self.ROWS
        ok, _ = qt._check_matrix(text)
        self.assertFalse(ok)

    def test_missing_e_rows_fail(self):
        text = f"## Evidence Matrix\n\n{self.HEAD}\n{self.SEP}\n| E1 | cmd | summary | path | mtime | 1 | md5 |"
        ok, detail = qt._check_matrix(text)
        self.assertFalse(ok)
        self.assertIn("E2", detail)


if __name__ == "__main__":
    unittest.main()
