#!/usr/bin/env python3
"""orchestrator/v1 · test_three_read_077.py —— DS-DEV-077 四项修正单测

覆盖（派单 §三-A 六项之「新增单测」）：
  ① 免复核关键词集（模块级常量 + 确定性文本命中）
     ★2026-12-11 口径变更：删除「DS-AR- 单号段整体豁免」（05 §四"按性质不按角色"），
       免复核只能由索引备注的确定性关键词声明；本文件旧断言已按新口径反向。
  ② 末判回合取最高结论级（含「后续单顺带提及」反例夹具）
  ③ 交付件三前缀兼容读取（交付- / 裁定- / 架构判定-）
  ④ HOLD 必须可见（汇总行 + 退出码 3）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_three_read_077
（tests/ 下无 __init__.py 时用 `python3 -m unittest -v test_three_read_077`，见 run_evidence_077.sh）
"""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import orchestrator  # noqa: E402
import three_read  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "dsdev077"
IDX = FIX / "索引样例-077.md"
LED = FIX / "台账样例-077.md"
FLOW = FIX / "flow"


def _task(tid: str, row: int, role: str) -> dict:
    return {"task_id": tid, "index_row": row, "role": role,
            "index_override": str(IDX), "ledger_override": str(LED),
            "flow_override": str(FLOW)}


class TestExemptKeywordSet(unittest.TestCase):
    """① 05 §四 免复核口径 = 代码常量（改口径必改此表 + 单测）。"""

    def test_constant_is_single_module_level_source(self):
        self.assertEqual(
            set(three_read.R11_EXEMPT_KEYWORDS),
            {"不派 R11", "不派R11", "核对即闭环", "核对闭环", "纯文档",
             "取代", "裁定终止", "裁定终结"})
        # 2026-12-11：前缀豁免已废除，锁定"不得再按角色段自动免复核"（防回归）
        self.assertFalse(hasattr(three_read, "R11_EXEMPT_ID_PREFIX"),
                         "DS-AR- 前缀自动豁免已被 05 §四 纠正删除，不得恢复")

    def test_each_keyword_is_deterministic_hit(self):
        for kw in three_read.R11_EXEMPT_KEYWORDS:
            ok, why = three_read.r11_exempt({"remark": f"夹具前缀 {kw} 夹具后缀"}, "DS-DE-901")
            self.assertTrue(ok, f"关键词未命中：{kw}")
            self.assertIn(kw, why)

    def test_ar_segment_not_exempt_without_remark(self):
        """2026-12-11 反向：AR 单号段不再自动免复核（05 §四 按性质不按角色）。"""
        ok, why = three_read.r11_exempt({"remark": ""}, "DS-AR-904")
        self.assertFalse(ok, "AR 单无声明却免复核 → 违反 05 §四")
        self.assertEqual(why, "")

    def test_ar_segment_exempt_with_declared_keyword(self):
        """正向对照：AR 单在索引备注显式声明「不派 R11」→ 免复核成立。"""
        ok, why = three_read.r11_exempt({"remark": "纯文档同步，不派 R11"}, "DS-AR-904")
        self.assertTrue(ok)
        self.assertIn("不派 R11", why)

    def test_plain_row_not_exempt(self):
        ok, why = three_read.r11_exempt({"remark": "常规结案，已派 R11"}, "DS-DE-903")
        self.assertFalse(ok)
        self.assertEqual(why, "")


class TestCheckFourItems(unittest.TestCase):
    """①②③ 组合：check() 在夹具三源上的判定。"""

    def test_keyword_exempt_row_passes(self):
        res = three_read.check(_task("DS-DE-901", 9001, "DE"))
        self.assertTrue(res["ok"], res["reasons"])
        self.assertTrue(any("降为二读" in w for w in res["warnings"]))

    def test_verification_closed_loop_keyword_passes(self):
        res = three_read.check(_task("DS-DEV-902", 9002, "DEV"))
        self.assertTrue(res["ok"], res["reasons"])
        self.assertTrue(res["snapshot"]["index"]["remark"].find("核对即闭环") >= 0,
                        res["snapshot"]["index"])


    def test_ar_line_exempt_row_passes(self):
        res = three_read.check(_task("DS-AR-904", 9004, "AR"))
        self.assertTrue(res["ok"], res["reasons"])
        self.assertEqual({d["prefix"] for d in res["snapshot"]["artifacts"]["deliverables"]},
                         {"交付-", "裁定-", "架构判定-"})

    def test_no_keyword_no_report_still_holds(self):
        res = three_read.check(_task("DS-DEV-903", 9003, "DEV"))
        self.assertFalse(res["ok"])
        self.assertTrue(any("复核报告-*DS-DEV-903*" in r for r in res["reasons"]),
                        res["reasons"])


class TestLedgerMaxLevel(unittest.TestCase):
    """② 证据级 = 最高 level；同 level 取最晚；反例=后续单顺带提及。"""

    def test_contamination_fixture_takes_highest_level(self):
        led = three_read.read_ledger("DS-DE-901", LED)
        # 交付(2) → 结案(5) → 顺带提及 交付(2)；旧口径 levels[-1] 会取 2
        self.assertEqual([r["level"] for r in led["judged_rounds"]], [2, 5, 2])
        self.assertEqual(led["evidence_level"], 5)
        self.assertTrue(led["last_judged_round"].startswith("回合 PM-9003"), led["last_judged_round"])
        self.assertEqual(led["peak_level"], 5)

    def test_real_ar070_pm1101_beats_later_dev068(self):
        """实盘反例：DS-AR-070 结案(PM-1101,5) 之后有 DEV-068 交付(2)。"""
        led = three_read.read_ledger("DS-AR-070")
        self.assertEqual(led["evidence_level"], 5)
        self.assertIn("PM-1101", led["last_judged_round"])


class TestArtifactPrefixes(unittest.TestCase):
    """③ 三前缀并存读取（照现状，不改命名口径）。"""

    def test_three_prefixes_found(self):
        art = three_read.read_artifacts("DS-AR-904", FLOW)
        self.assertEqual({d["prefix"] for d in art["deliverables"]},
                         {"交付-", "裁定-", "架构判定-"})

    def test_prefix_constant(self):
        # D7（C-8）：增 `复核报告-*.md`——只用于读③存在性，R11 配对逻辑不变
        self.assertEqual(three_read.ARTIFACT_GLOBS,
                         ("交付-*.md", "裁定-*.md", "架构判定-*.md", "复核报告-*.md"))


class TestHoldVisible(unittest.TestCase):
    """④ 有 HOLD → 汇总行 + 退出码 3；无 HOLD → 0。"""

    def test_no_hold_returns_zero(self):
        self.assertEqual(orchestrator.report_holds([]), 0)

    def test_hold_summary_and_nonzero_exit(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = orchestrator.report_holds(
                [("DS-DE-270", "index_regress"), ("DS-DE-271", "drift")])
        self.assertEqual(code, 3)
        self.assertIn("HOLD 2 张: DS-DE-270,DS-DE-271", buf.getvalue())

    def test_advance_returns_report_holds(self):
        """cmd_advance 的返回值必须来自 report_holds（防回退成 return 0）。"""
        import inspect
        src = inspect.getsource(orchestrator.cmd_advance)
        self.assertIn("return report_holds(holds)", src)
        self.assertNotIn("    return 0\n\n\ndef _tid_pat", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
