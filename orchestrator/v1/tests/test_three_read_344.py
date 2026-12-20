#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_three_read_344.py —— 三读回退棘轮主语排除修复单测（DS-DEV-344）

覆盖派单 §三-A（正向 A1–A4）与 §三-B（反例 B1–B6）全部判据：
  A1/B1 他单回退不重置本单：SL-330 形态（标题本单是前置定语、正文删他单）→ False
  A2    本单真回退仍重置：标题本单 + 正文无引用 → True
  A3    标题省略主语 → 保守 True
  A4/B2 本单真回退不被正文他单引用行遮蔽（E1「作废依据：DS-QA-322 复核报告」）→ True
  A4b   他单行在前 + 本单行在后 → True（不被前一行提前否决）
  B3    标题/署名无回退词，仅正文含回退词 → False（同旧行为）
  B4    标题回退词前最近任务号是他单 → False
  B5    正文引用行无定论 + 标题省略主语 → 保守 True
  B6    任务名自身含回退词（「三读回退棘轮」）的派单回合 → False
  A6    零级联：subject_level / read_index / r11_exempt 输出不因本修复变化（对拍另见取证）

双向运行证据：
  - 基线 f9ba9b8（无 _is_genuine_rollback）→ 全部 FAIL（AttributeError / 行为不符）
  - 修复后（本单工作区）→ 全部 PASS

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_three_read_344
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import three_read  # noqa: E402

TID_OWN = "DS-DEV-344"
TID_PRE = "SL-AR-031"
TID_OTHER = "DS-QA-322"
TID_DE = "DS-DE-297"


def _rb(header: str, sign: str, lines: list[str], tid: str) -> bool:
    return three_read._is_genuine_rollback({
        "header": header, "sign": sign, "rollback_lines": lines,
    }, tid)


class TestThreeRead344(unittest.TestCase):
    """派单 §三-A / §三-B：A1–A4 + B1–B6。"""

    def test_a1_b1_other_rollback_not_reset(self):
        """SL-330 形态：标题本单是前置定语、正文删他单 → False。"""
        h = "## 回合 SL-330 · 2026-12-18 · SL-AR-031 前置数据链派单越权撤回 + 转 PM 派单需求（守门人）"
        s = "守门人（本会话） · 2026-12-18 · SL-330 · 越权撤回 + 转 PM"
        lines = ["- **撤回（已完成）**：删除派单文件、删除骨架 `orchestrator/v1/tasks/inbox/DS-DE-297.json`。三源一致恢复。"]
        self.assertFalse(_rb(h, s, lines, TID_PRE))

    def test_a2_own_rollback_reset(self):
        """标题本单真回退 + 正文无引用 → True。"""
        h = "## 回合 PM-9 · DS-DEV-344 方向作废"
        self.assertTrue(_rb(h, "", ["- 作废依据见上"], TID_OWN))

    def test_a3_omitted_subject_conservative(self):
        """标题省略主语（回退词前无任务号）→ 保守 True。"""
        self.assertTrue(_rb("## 回合 PM-9 · 回退", "", [], TID_OWN))

    def test_a4_b2_own_rollback_not_shadowed_by_reference(self):
        """E1：标题本单真回退 + 正文引用他单 → True（草案误判 False）。"""
        h = "## 回合 PM-9 · DS-DEV-344 方向作废"
        lines = [f"- 作废依据：{TID_OTHER} 复核报告"]
        self.assertTrue(_rb(h, "", lines, TID_OWN))

    def test_a4b_other_line_before_own_line(self):
        """他单行在前 + 本单行在后 → True（不被前一行提前否决）。"""
        h = "## 回合 PM-9 · DS-DEV-344 方向作废"
        lines = [f"- 依据 {TID_OTHER} 复核报告", f"- 本单 {TID_OWN} 已作废"]
        self.assertTrue(_rb(h, "", lines, TID_OWN))

    def test_b3_no_rollback_in_title_or_sign(self):
        """标题/署名无回退词，仅正文含引用回退词 → False（同旧行为）。"""
        h = "## 回合 PM-9 · DS-DEV-344 派单"
        lines = [f"- 作废依据：{TID_OTHER} 复核报告"]
        self.assertFalse(_rb(h, "", lines, TID_OWN))

    def test_b4_title_other_is_subject(self):
        """标题回退词前最近任务号是他单 → False。"""
        h = f"## 回合 PM-9 · {TID_DE} 撤销"
        self.assertFalse(_rb(h, "", [f"- 另：{TID_OWN} 不受影响"], TID_OWN))

    def test_b5_body_reference_title_omitted_subject(self):
        """正文引用行无定论 + 标题省略主语 → 保守 True。"""
        h = "## 回合 PM-9 · 回退"
        lines = [f"- 作废依据：{TID_OTHER} 复核报告"]
        self.assertTrue(_rb(h, "", lines, TID_OWN))

    def test_b6_task_name_contains_rollback_word(self):
        """任务名自身含回退词（三读回退棘轮）的派单回合 → False。"""
        h = "## 回合 PM-1468 · 2026-12-19 · DS-DEV-344 派单：三读回退棘轮主语排除修复（read_ledger 回退判定跨标题/正文对齐）"
        self.assertFalse(_rb(h, "", [], TID_OWN))

    def test_b6_dispatch_round_not_self_rollback(self):
        """本单派单回合：标题括号内「回退」+ 正文无本单任务号的描述行 → False（返工点 2.2）。"""
        h = ("## 回合 PM-1468 · 2026-12-19 · DS-DEV-344 派单："
             "三读回退棘轮主语排除修复（read_ledger 回退判定跨标题/正文对齐）")
        lines = ["- 回退误判无关", "- 回退词前最近任务号"]
        self.assertFalse(_rb(h, "", lines, TID_OWN))

    def test_a2_state_suffix_not_compound(self):
        """本单真回退含状态后缀（回退执行中 / 退回执行中 / 打回执行中）→ True（返工点 2.1）。"""
        for phrase in ("回退执行中返工", "退回执行中返工", "打回执行中返工", "驳回重做"):
            with self.subTest(phrase=phrase):
                self.assertTrue(_rb(f"## 回合 PM-1183 · DS-DEV-344 {phrase}", "", [], TID_OWN))

    def test_a2_rollback_re_covers_reject(self):
        """ROLLBACK_RE 含 打回/驳回：「回退重做」与「驳回」均触发（返工点 2.1）。"""
        self.assertTrue(_rb("## 回合 PM-1183 · DS-DEV-344 回退重做", "", [], TID_OWN))
        self.assertTrue(_rb("## 回合 PM-1183 · DS-DEV-344 驳回", "", [], TID_OWN))

    def test_c2_other_rollback_own_maintained(self):
        """C2：标题他单撤回 + 本单维持已派发，正文仅描述 → False（返工点 2.3）。"""
        h = f"## 回合 PM-9 · {TID_DE} 撤回越权派单；{TID_OWN} 维持已派发"
        lines = [f"- 撤回派单文件，{TID_OWN} 等后续单不受影响。"]
        self.assertFalse(_rb(h, "", lines, TID_OWN))

    def test_c3_body_rollback_without_own_tid(self):
        """C3：SL-330 形态，正文回退行不写他单号（本单未回退）→ False（返工点 2.3）。"""
        h = f"## 回合 PM-9 · {TID_PRE} 前置数据链派单越权撤回"
        lines = ["- 删除派单文件、删除骨架卡"]
        self.assertFalse(_rb(h, "", lines, TID_OWN))

    def test_a1_integration_sl_ar_031_evidence_level(self):
        """集成：read_ledger('SL-AR-031') 证据级 = 5，SL-330 rollback=False。"""
        r = three_read.read_ledger(TID_PRE)
        self.assertEqual(r["evidence_level"], 5)
        sl330 = [x for x in r["subject_rounds"] if "330" in str(x.get("round", ""))]
        self.assertTrue(sl330)
        self.assertFalse(sl330[0]["rollback"])


if __name__ == "__main__":
    unittest.main()
