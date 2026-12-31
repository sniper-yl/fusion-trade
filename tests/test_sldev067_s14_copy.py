"""SL-DEV-067 A1/A2/A3/A5：s14.py 旧文案常量统一为 engine.UNVERIFIED_TEXT。

- A1：s14.UNVERIFIED 与 engine.UNVERIFIED_TEXT 恒等（引用同一对象， engine 改值即同步）
- A2：s14.py 源码中旧文案「未验证 · 仅供研究参考」0 残留（含 :13 文档串）
- A3：s14.py 全文 `UNVERIFIED` 出现次数 ≥ 5（:38 定义 1 + 4 处使用点）
- A5：s14 import 成功，且 try/except ImportError 双分支 import engine 结构保留
"""
import ast
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

S14 = REPO_ROOT / "src" / "scheduler" / "s14.py"
NEW_TEXT = "未校准，仅供研究"
OLD_TEXT = "未验证 · 仅供研究参考"


class TestSldev067S14Copy(unittest.TestCase):
    def test_a1_unverified_aliases_engine(self):
        from src.scheduler import s14
        from src.selection import engine

        self.assertEqual(engine.UNVERIFIED_TEXT, NEW_TEXT)
        self.assertIs(s14.UNVERIFIED, engine.UNVERIFIED_TEXT)

    def test_a2_old_copy_zero_residual(self):
        src = S14.read_text(encoding="utf-8")
        self.assertNotIn(OLD_TEXT, src)
        self.assertIn(NEW_TEXT, src)  # :38 引用 + :13 文档串

    def test_a3_unverified_used_at_all_sites(self):
        src = S14.read_text(encoding="utf-8")
        tree = ast.parse(src)
        refs = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "UNVERIFIED":
                refs += 1
            elif isinstance(node, ast.Attribute) and node.attr == "UNVERIFIED":
                refs += 1
        self.assertGreaterEqual(refs, 5)  # :38 定义 + :187/:201/:212/:261 使用

    def test_a5_import_branches_intact(self):
        src = S14.read_text(encoding="utf-8")
        self.assertIn("try:", src)
        self.assertIn("except ImportError:", src)
        self.assertGreaterEqual(src.count("from src.selection import engine as selection_engine"), 2)
        from src.scheduler import s14  # 可导入
        self.assertTrue(s14.UNVERIFIED)


if __name__ == "__main__":
    unittest.main()
