#!/usr/bin/env python3
"""orchestrator/v1 · test_three_read_078.py —— 结论主语归属修复单测（DS-DEV-078）

覆盖（派单 §三-A / §三-B）：
  A. 本单作为结论对象：DS-DE-270 → 4（QA-202）、DS-DE-271 → 4（QA-203）、DS-AR-070 仍 5
     ——DS-DEV-084：本组三测改读**冻结夹具台账**（fixtures/ledger_078_real_snapshot.md，
       提取自实盘的历史判据回合），断言语义一字不改，不再随实盘补记回合漂移
  B. R1 反例：DS-DE-270 取样回合不得是 PM-998（该回合 5 级主语是 DS-DE-267）
  C. R2 反例：只有 4 级复核结论的单不得被「他单结案 + 本单受理」抬成 5
  D. 保留 DS-DEV-077 ②：后续单顺带提及不得把本单最高结论级拉低
  E. 确定性规则边界：括号内他单不算主语 / 单子句多主语 / `·` 切子句 / 受理·被取代不参与 /
     署名行同样按主语归属 / 本回合号（QA-7009 ↔ DS-QA-7009）
  F. 集成：夹具三源一致（复核通过 4 级）时 check() ok=true

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_three_read_078
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import three_read  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "dsdev078"
IDX = FIX / "索引样例-078.md"
LED = FIX / "台账样例-078.md"
FLOW = FIX / "flow"
# DS-DEV-084：实盘台账断言改读冻结夹具（提取时点与口径见文件头），不再耦合实盘台账
LED_REAL = (Path(__file__).resolve().parent / "fixtures" / "ledger_078_real_snapshot.md")


def _task(tid: str, row: int, role: str) -> dict:
    return {"task_id": tid, "index_row": row, "role": role,
            "index_override": str(IDX), "ledger_override": str(LED),
            "flow_override": str(FLOW)}


class TestSubjectOwnershipSnapshot(unittest.TestCase):
    """A / B：三单（270 / 271 / 070）判据回合。

    DS-DEV-084（用户裁决：立小单修夹具）：原 `TestRealLedgerSubjectOwnership`
    直读实盘台账做数据断言，PM-1158/1159 补结案回合（evidence 4→5）后翻红——
    断言前提被合法台账写入改变。改读冻结夹具 `ledger_078_real_snapshot.md`
    （提取自实盘台账的历史判据回合，逐字快照）；**测试方法名与断言语义一字未改**，
    只换数据源（read_ledger override，照 TestFixtureSubjectOwnership 的 LED 模式）。
    """

    def test_270_takes_qa202_level4_not_pm998(self):
        led = three_read.read_ledger("DS-DE-270", LED_REAL)
        self.assertEqual(led["evidence_level"], 4, led["subject_rounds"])
        self.assertIn("QA-202", led["last_judged_round"])
        # §三-B R1：污染回合（PM-998 的 5 级主语是 DS-DE-267）不得成为取样回合
        self.assertNotIn("PM-998", led["last_judged_round"])
        subject_rounds = [r["round"] for r in led["subject_rounds"]]
        self.assertFalse(any("PM-998" in r for r in subject_rounds), subject_rounds)

    def test_271_takes_qa203_level4(self):
        led = three_read.read_ledger("DS-DE-271", LED_REAL)
        self.assertEqual(led["evidence_level"], 4, led["subject_rounds"])
        self.assertIn("QA-203", led["last_judged_round"])

    def test_271_never_5(self):
        """§三-B R2：271 台账最高只有 4，修复不得凭空给 5。"""
        led = three_read.read_ledger("DS-DE-271", LED_REAL)
        self.assertLessEqual(led["evidence_level"], 4)
        self.assertEqual(led["peak_level"], 4)

    def test_ar070_still_5_by_own_subject(self):
        """PM-1101「DS-AR-070 裁定核对通过 → 结案」主语是 070 本单，不许被打回。"""
        led = three_read.read_ledger("DS-AR-070", LED_REAL)
        self.assertEqual(led["evidence_level"], 5)
        self.assertIn("PM-1101", led["last_judged_round"])


class TestFixtureSubjectOwnership(unittest.TestCase):
    """C / D / E：夹具确定性边界。"""

    def test_contaminating_round_not_subject(self):
        led = three_read.read_ledger("DS-DE-801", LED)
        # 他单结案（PM-7004：899 结案 + 801 受理）仍是「提及回合」，但不属于 801 的结论
        self.assertEqual(led["evidence_level"], 4, led["subject_rounds"])
        self.assertIn("QA-7003", led["last_judged_round"])
        judged = [r["round"] for r in led["judged_rounds"]]
        subject = [r["round"] for r in led["subject_rounds"]]
        self.assertTrue(any("PM-7004" in r for r in judged), "污染回合应仍在 judged_rounds")
        self.assertFalse(any("PM-7004" in r for r in subject), "污染回合不得进 subject_rounds")
        # peak_level 仍登记全量最高（透明可审计），但 evidence 只认主语回合
        self.assertEqual(led["peak_level"], 5)

    def test_later_mention_does_not_lower_peak(self):
        """保留 DS-DEV-077 ②：DEV-7005 交付（引 801 裁定）2 级不得把 801 拉低。"""
        led = three_read.read_ledger("DS-DE-801", LED)
        self.assertEqual(led["evidence_level"], 4)
        subject = {r["round"]: r["level"] for r in led["subject_rounds"]}
        self.assertFalse(any("DEV-7005" in r for r in subject))

    def test_acceptance_and_replaced_verbs_do_not_judge(self):
        # 801 在 PM-7004 只是「受理」，在 AR-7006 只是「被取代」→ 均不参与级别比较
        led = three_read.read_ledger("DS-DE-801", LED)
        judged_levels = [r["level"] for r in led["judged_rounds"]]
        self.assertIn(5, judged_levels)  # 旧口径会看到 5（污染源在 judged_rounds 里可见）
        subject_rounds = [r["round"] for r in led["subject_rounds"]]
        self.assertFalse(any("AR-7006" in r for r in subject_rounds), subject_rounds)

    def test_bracketed_other_task_is_not_subject(self):
        led = three_read.read_ledger("DS-AR-821", LED)
        self.assertIsNone(led["evidence_level"], led["subject_rounds"])

    def test_multi_subject_single_clause(self):
        for tid in ("DS-DE-811", "DS-DE-812"):
            led = three_read.read_ledger(tid, LED)
            self.assertEqual(led["evidence_level"], 5, (tid, led["subject_rounds"]))

    def test_dot_splits_clauses(self):
        self.assertEqual(three_read.read_ledger("DS-DE-852", LED)["evidence_level"], 5)
        self.assertEqual(three_read.read_ledger("DS-DE-853", LED)["evidence_level"], 2)

    def test_r2_only_4_stays_4(self):
        led = three_read.read_ledger("DS-DE-842", LED)
        self.assertEqual(led["evidence_level"], 4, led["subject_rounds"])
        self.assertIn("QA-7012", led["last_judged_round"])

    def test_sign_line_subject_ownership(self):
        """标题不含单号、结论只在署名行：同样按主语归属取证。"""
        led = three_read.read_ledger("DS-DE-861", LED)
        self.assertEqual(led["evidence_level"], 5, led["subject_rounds"])
        self.assertIn("PM-7013", led["last_judged_round"])

    def test_own_round_qa_task(self):
        """本回合号 QA-7009 ↔ DS-QA-7009：独立复核结论归该 QA 单（主语自证）。"""
        led = three_read.read_ledger("DS-QA-7009", LED)
        self.assertEqual(led["evidence_level"], 4, led["subject_rounds"])
        self.assertIn("QA-7009", led["last_judged_round"])

    def test_subject_level_helper_is_deterministic(self):
        self.assertEqual(
            three_read.subject_level("## 回合 PM-9 · DS-DE-901 结案 + DS-DE-902 受理",
                                      "DS-DE-901", "PM-9"), 5)
        self.assertIsNone(
            three_read.subject_level("## 回合 PM-9 · DS-DE-901 结案 + DS-DE-902 受理",
                                     "DS-DE-902", "PM-9"))
        self.assertIsNone(three_read.subject_level("## 回合 PM-9 · DS-DE-901 结案",
                                                   "DS-DE-902", "PM-9"))


class TestFixtureCheckIntegration(unittest.TestCase):
    """F：主语归属后的三源一致（复核通过 4 级）→ check ok=true。"""

    def test_subject_fixed_index_level_matches(self):
        res = three_read.check(_task("DS-DE-801", 9801, "DE"))
        self.assertTrue(res["ok"], res["reasons"])
        self.assertEqual(res["snapshot"]["ledger"]["evidence_level"], 4)
        self.assertEqual(res["snapshot"]["index"]["status_word"], "复核通过")

    def test_ar_line_subject_fixed(self):
        res = three_read.check(_task("DS-AR-802", 9802, "AR"))
        self.assertTrue(res["ok"], res["reasons"])
        self.assertTrue(any("降为二读" in w for w in res["warnings"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
