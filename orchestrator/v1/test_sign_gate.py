#!/usr/bin/env python3
"""orchestrator/v1 · test_sign_gate.py —— DS-DEV-054 单测（E2 三拒 / E4 五步映射 / E5 受理 / E7 豁免两向）

运行：cd orchestrator/v1 && python3 -m unittest -v test_sign_gate
E4 对照源 = 仓库真 纲领/01-状态与流程定义.md §三（活文对照，非硬编码副本）。
E7 用 monkeypatch 注名单（不写真配置文件——PM 维护权）。
"""
from __future__ import annotations

import unittest
from pathlib import Path

import safeio
import sign_gate
import three_read
from safeio import REPO_ROOT


class TestGateThreeRejects(unittest.TestCase):
    """E2：闸门三拒——C1 无 who（argparse required，此处验签者归属）/ C2 打回无 reason / C3 非闸门态。"""

    def test_c2_back_to_without_reason_rejected(self):
        r = sign_gate.gate_three_rejects(state="pm-review", line="DS", who="pm",
                                        reason="", back_to="dev")
        self.assertIsNotNone(r)
        self.assertEqual(r[0], 2)
        self.assertIn("打回无 reason", r[1])

    def test_c2_back_to_with_reason_passes(self):
        r = sign_gate.gate_three_rejects(state="pm-review", line="DS", who="pm",
                                        reason="实测不通过", back_to="dev")
        self.assertIsNone(r)

    def test_c3_done_state_rejected(self):
        r = sign_gate.gate_three_rejects(state="done", line="DS", who="pm",
                                        reason="x", back_to=None)
        self.assertIsNotNone(r)
        self.assertIn("已结案不可重复 sign", r[1])

    def test_c3_non_gate_state_rejected(self):
        for st in ("inbox", "check", "dev", "test"):
            r = sign_gate.gate_three_rejects(state=st, line="DS", who="pm",
                                            reason="x", back_to=None)
            self.assertIsNotNone(r, st)
            self.assertIn("不在闸门态", r[1])

    def test_signer_must_be_pm_for_ds(self):
        r = sign_gate.gate_three_rejects(state="pm-review", line="DS", who="qa",
                                        reason="x", back_to=None)
        self.assertIsNotNone(r)
        self.assertIn("须由派单方 pm 签字", r[1])

    def test_signer_gk_for_sl(self):
        self.assertEqual(sign_gate.expected_signer("SL"), "gk")
        self.assertIsNone(sign_gate.gate_three_rejects(
            state="pm-review", line="SL", who="gk", reason="x", back_to=None))


class TestFiveStepMapping(unittest.TestCase):
    """E4：五步映射 ↔ 纲领01 §三 流程链逐节点一致（活文对照）。"""

    def test_flow_chain_map_covers_all_nodes(self):
        self.assertEqual(set(sign_gate.FLOW_CHAIN_MAP), set("①②③④⑤⑥⑦"))

    def test_selfcheck_passes_on_real_authority(self):
        text = (REPO_ROOT / "虚拟团队" / "纲领" / "01-状态与流程定义.md").read_text(encoding="utf-8")
        self.assertEqual(sign_gate.five_step_selfcheck(text), [],
                         "五步映射与纲领01 §三 流程链不一致")

    def test_selfcheck_detects_missing_node(self):
        bad = ("## 三、标准流转链\n\n```\n① 派单 PM 开具任务单\n"
               "② 执行 承接角色干活\n```\n")
        diffs = sign_gate.five_step_selfcheck(bad)
        self.assertTrue(diffs, "缺节点漂移未检出")
        self.assertTrue(any("缺节点" in d for d in diffs))

    def test_selfcheck_detects_wrong_label(self):
        bad = ("## 三、标准流转链\n\n```\n"
               "① 派单 PM 开具任务单\n"
               "② 执行 承接角色干活\n"
               "③ 受理检查 派单方查流程合规\n"
               "④ 评审 派单方判结果对错\n"          # 标签漂移：粗评→评审
               "⑤ 独立复核 测试质量自己重跑\n"
               "⑥ 结案评审 派单方查测试结论可信\n"
               "⑦ 结案 验收通过可提交\n```\n")
        diffs = sign_gate.five_step_selfcheck(bad)
        self.assertTrue(any("不含映射标签" in d for d in diffs),
                        f"标签漂移未检出：{diffs}")

    def test_pm_steps_order_locked(self):
        self.assertEqual(sign_gate.PM5_STEPS, ("accept", "review", "r11"))


class TestAcceptCheck(unittest.TestCase):
    """E5：受理检查——首行 # 交付 + 三必答。"""

    GOOD = ("# 交付：DS-DEV-9999 · 任务名\n\n"
            "数据口径声明：…\n指标来源声明：…\n未成交/未执行记录：…\n")

    def test_good_passes(self):
        ok, fails = sign_gate.validate_deliverable(self.GOOD)
        self.assertTrue(ok, fails)

    def test_bad_first_line_rejected(self):
        ok, fails = sign_gate.validate_deliverable("派单拷贝…\n数据口径声明…")
        self.assertFalse(ok)
        self.assertTrue(any("首行非" in f for f in fails))

    def test_missing_markers_rejected(self):
        ok, fails = sign_gate.validate_deliverable("# 交付：X\n\n只有一句话")
        self.assertFalse(ok)
        self.assertEqual(len(fails), 3)  # 首行过 + 缺 3 个必答

    def test_empty_rejected(self):
        ok, _ = sign_gate.validate_deliverable("")
        self.assertFalse(ok)


class TestR11Verdict(unittest.TestCase):
    """DS-DEV-295：只读取约定结论字段/段落，不对正文做 FAIL/BLOCK 字面扫描。"""

    def test_pass_with_post_conclusion_explanation_not_blocking(self):
        text = (
            "# 复核报告：DS-QA-999\n\n"
            "## 结论：**PASS（放行）**\n\n"
            "说明性文字：FAIL/BLOCK 只是协议字段名；"
            "PASS/FAIL/CAVEAT/blocked/exemption/evidence 均不抵扣，并非本单失败。\n"
        )
        self.assertFalse(sign_gate.has_blocking_verdict(text))

    def test_explicit_fail_or_block_verdict_is_blocking(self):
        for verdict in ("FAIL", "BLOCK"):
            with self.subTest(verdict=verdict):
                text = f"## 结论：**{verdict}**\n\n后文说明。\n"
                self.assertTrue(sign_gate.has_blocking_verdict(text))

    def test_fail_or_block_outside_verdict_is_not_blocking(self):
        text = "# 复核报告\n\n正文提到 FAIL / BLOCK，但没有结论字段。\n"
        self.assertFalse(sign_gate.has_blocking_verdict(text))


class TestExceptionsTwoWay(unittest.TestCase):
    """E7：R11.1 倒挂两向——名单内→警告；名单外→hold。"""

    TASK = {"task_id": "DS-DE-9990", "index_row": 1, "role": "DE"}

    def _patch_report(self, inverted: bool, qa: str = "DS-QA-175"):
        orig = three_read.read_artifacts
        three_read.read_artifacts = lambda tid, flow_override=None: {
            "tid": tid, "flow_dir": "x",
            "deliverables": [], "reports": [{
                "name": f"复核报告-{qa}-x-测试质量.md", "qa_order": qa,
                "order_file": "复核单-x.md",
                "order_timing": "inverted" if inverted else "ok"}]}
        self.addCleanup(setattr, three_read, "read_artifacts", orig)

    def test_in_list_is_warning(self):
        self._patch_report(inverted=True)
        three_read.load_exceptions = lambda: {"DS-QA-175"}
        self.addCleanup(setattr, three_read, "load_exceptions",
                        three_read.load_exceptions)
        res = three_read.check(self.TASK)
        inv = [r for r in res["reasons"] if "倒挂" in r]
        warn = [w for w in res["warnings"] if "既判豁免" in w]
        self.assertEqual(len(inv), 0)
        self.assertEqual(len(warn), 1)

    def test_out_of_list_is_hold(self):
        self._patch_report(inverted=True)
        three_read.load_exceptions = lambda: set()
        self.addCleanup(setattr, three_read, "load_exceptions",
                        three_read.load_exceptions)
        res = three_read.check(self.TASK)
        inv = [r for r in res["reasons"] if "倒挂未在豁免名单" in r]
        self.assertEqual(len(inv), 1)

    def test_ok_timing_neither(self):
        self._patch_report(inverted=False)
        three_read.load_exceptions = lambda: set()
        self.addCleanup(setattr, three_read, "load_exceptions",
                        three_read.load_exceptions)
        res = three_read.check(self.TASK)
        self.assertFalse(any("倒挂" in r for r in res["reasons"]))
        self.assertFalse(any("倒挂" in w for w in res["warnings"]))


class TestPlaceholderGate(unittest.TestCase):
    """PM-1633：占位残留不得过受理（骨架件＝假交付），但规则引述不误杀。"""

    GOOD = ("# 交付：DS-DEV-9999 · 任务名\n\n"
            "数据口径声明：…\n指标来源声明：…\n未成交/未执行记录：…\n")

    def test_skeleton_table_cell_rejected(self):
        t = (self.GOOD + "\n## Evidence Matrix\n"
             "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
             "|---|---|---|---|---|---|---|\n"
             "| E1 | T1 | （占位） | x | y | z | w |\n")
        ok, fails = sign_gate.validate_deliverable(t, role="DEV")
        self.assertFalse(ok)
        self.assertTrue(any("占位残留" in f for f in fails), fails)

    def test_placeholder_whole_line_rejected(self):
        ok, fails = sign_gate.validate_deliverable(self.GOOD + "\n（占位）\n", role="DEV")
        self.assertFalse(ok)
        self.assertTrue(any("占位残留" in f for f in fails), fails)

    def test_literal_marker_rejected(self):
        ok, fails = sign_gate.validate_deliverable(
            self.GOOD + "\nMD5: need to compute after final\n", role="DEV")
        self.assertFalse(ok)
        self.assertTrue(any("占位残留" in f for f in fails), fails)

    def test_prose_reference_not_rejected(self):
        """真实在案件有「占位残留『（占位）』：否（PASS）」这类规则引述，不得误杀。"""
        ok, fails = sign_gate.validate_deliverable(
            self.GOOD + "\n占位残留「（占位）」：否（PASS）\n", role="DEV")
        self.assertTrue(ok, fails)


if __name__ == "__main__":
    unittest.main(verbosity=2)
