#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_dev715_matrix_gate.py —— 矩阵闸门加固单测

覆盖：
  T1 正文/三必答先提及「Evidence Matrix」→ 不误判（PM-1644 加固目标）
  T2 无「Evidence Matrix」字样 → 失败
  T3 表格列数/列名不合规 → 失败（不误放行）
  T4 缺 E1–E5 行 → 失败
  DS-DEV-716 C：E1–E5 的 mtime/size/MD5 值机检（占位符 / 非整数 / 非 32 位 hex /
  负时间戳 / 空表），并验证校验只在 Evidence Matrix 段内生效。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_dev715_matrix_gate
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import queue_ticket as qt  # noqa: E402

MTIME = "1735296000"
SIZE = "1"
MD5 = "0123456789abcdef0123456789abcdef"


class TestMatrixGate(unittest.TestCase):
    HEAD = "| " + " | ".join(qt.MATRIX_HEADER) + " |"
    SEP = "|" + "---|" * 7
    ROWS = "\n".join(
        f"| E{k} | cmd | summary | path | {MTIME} | {SIZE} | {MD5} |"
        for k in range(1, 6)
    )
    BLOCK = f"## §六 Evidence Matrix\n\n{HEAD}\n{SEP}\n{ROWS}"

    def _row(self, k: int, mtime: str = MTIME, size: str = SIZE, md5: str = MD5) -> str:
        return f"| E{k} | cmd | summary | path | {mtime} | {size} | {md5} |"

    def _block_with(self, rows: list[str]) -> str:
        return f"## §六 Evidence Matrix\n\n{self.HEAD}\n{self.SEP}\n" + "\n".join(rows)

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
        text = f"## Evidence Matrix\n\n{self.HEAD}\n{self.SEP}\n" + self._row(1)
        ok, detail = qt._check_matrix(text)
        self.assertFalse(ok)
        self.assertIn("E2", detail)

    # ---- DS-DEV-716 C：值机检反例 ----

    def test_placeholder_mtime_fails(self):
        rows = [self._row(k) for k in range(1, 6)]
        rows[2] = self._row(3, mtime="TBD")
        ok, detail = qt._check_matrix(self._block_with(rows))
        self.assertFalse(ok)
        self.assertIn("E3", detail)
        self.assertIn("占位符", detail)

    def test_paren_placeholder_size_fails(self):
        rows = [self._row(k) for k in range(1, 6)]
        rows[0] = self._row(1, size="（占位）")
        ok, detail = qt._check_matrix(self._block_with(rows))
        self.assertFalse(ok)
        self.assertIn("E1", detail)

    def test_non_integer_size_fails(self):
        rows = [self._row(k) for k in range(1, 6)]
        rows[3] = self._row(4, size="1.5")
        ok, detail = qt._check_matrix(self._block_with(rows))
        self.assertFalse(ok)
        self.assertIn("E4", detail)
        self.assertIn("size 非整数", detail)

    def test_non_hex_md5_fails(self):
        rows = [self._row(k) for k in range(1, 6)]
        rows[4] = self._row(5, md5="md5")
        ok, detail = qt._check_matrix(self._block_with(rows))
        self.assertFalse(ok)
        self.assertIn("E5", detail)
        self.assertIn("MD5", detail)

    def test_negative_mtime_fails(self):
        rows = [self._row(k) for k in range(1, 6)]
        rows[1] = self._row(2, mtime="-1")
        ok, detail = qt._check_matrix(self._block_with(rows))
        self.assertFalse(ok)
        self.assertIn("E2", detail)

    def test_bad_rows_after_prose_before_next_heading_checked(self):
        """表后说明文字不打断表体界定：同段后续表格的坏 E 行仍应被拒。"""
        text = (
            self._block_with([self._row(k) for k in range(1, 6)])
            + "\n\n补充说明：以下为重复留档。\n\n"
            + self.HEAD + "\n" + self.SEP + "\n"
            + self._row(1, md5="zzzz")
            + "\n\n## 下一节\n"
        )
        ok, detail = qt._check_matrix(text)
        self.assertFalse(ok)
        self.assertIn("E1", detail)

    def test_rows_after_next_heading_not_checked(self):
        """下一标题之后的 E 行不属本矩阵段，不应被本段校验误伤。"""
        text = (
            self._block_with([self._row(k) for k in range(1, 6)])
            + "\n\n## 下一节\n\n"
            + self.HEAD + "\n" + self.SEP + "\n"
            + self._row(1, mtime="TBD")
        )
        ok, detail = qt._check_matrix(text)
        self.assertTrue(ok, detail)

    def test_header_only_no_rows_fails(self):
        text = f"## Evidence Matrix\n\n{self.HEAD}\n{self.SEP}\n"
        ok, detail = qt._check_matrix(text)
        self.assertFalse(ok)
        self.assertIn("缺行", detail)


if __name__ == "__main__":
    unittest.main()
