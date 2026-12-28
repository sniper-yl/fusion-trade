"""DS-DEV-723（#735）：sign 回边白名单对齐回边表 + 回边同批写回索引/流水。

判据源：派单-DS-DEV-723 §二 T23-1/T23-2/T23-4、`纲领/01 §三` 回边表。

覆盖：
  T1 表外迁入态（check/test）→ E001 拒绝、卡片零移动
  T2 表外迁出态（check/inbox/dev）→ E001 拒绝
  T3 三行迁出态（pm-review/test/test-review）→ 成功，索引状态格=执行中、备注=必写词、流水+1
  T4 幂等：重复打回不重复写流水
  T5 写回失败 → 卡片零移动（fail-closed，索引与卡片同批）
  T6 打回不要求 --step（test 态无子步，不得被五步校验误拒）
"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import orchestrator
import safeio
import state_map as sm
import v1bridge

TID_DS = "DS-DEV-901"
TID_SL = "SL-DEV-901"
ROW = 9901

INDEX_TMPL = """# 索引

## 系统线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（样例） | **{word}** | 样例 |

## 策略线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{srow}** | **{stid}**（样例） | **{word}** | 样例 |
"""

FLOW_TMPL = """# 任务变更流水

| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |
|---|---|---|---|---|
"""


class BackToSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_dev723_")
        root = Path(self._tmp.name)
        self.root = root
        for d in ("tasks/inbox", "tasks/check", "tasks/dev", "tasks/pm-review",
                  "tasks/test", "tasks/test-review", "tasks/done", "tasks/archive",
                  "state/hold", "state/todo", "state/done_inbox", "state/receipts",
                  "sessions/qa", "sessions/dev", "sessions/pm", "flow"):
            (root / d).mkdir(parents=True, exist_ok=True)
        self.index = root / "index.md"
        self.flow_dir = root / "flow"
        self.index.write_text(
            INDEX_TMPL.format(row=ROW, tid=TID_DS, srow=ROW + 1, stid=TID_SL,
                              word="待复核"), encoding="utf-8")
        (self.flow_dir / "01-任务变更流水.md").write_text(FLOW_TMPL, encoding="utf-8")

        patches = [
            mock.patch.object(safeio, "V1_ROOT", root),
            mock.patch.object(orchestrator, "V1_ROOT", root),
            mock.patch.object(orchestrator, "TASKS", root / "tasks"),
            mock.patch.object(orchestrator, "STATE", root / "state"),
            mock.patch.object(orchestrator, "HOLD", root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", root / "sessions"),
            mock.patch.object(v1bridge, "SESSIONS", root / "sessions"),
            mock.patch.object(v1bridge, "STATE", root / "state"),
            mock.patch.object(v1bridge, "TASKS", root / "tasks"),
            mock.patch.object(v1bridge, "V1_ROOT", root),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    # ---------------------------------------------------------------- helpers
    def reset_cards(self, tid=TID_DS, word="待复核"):
        """清空所有任务目录并重置索引状态格（避免跨子用例残留卡片）。"""
        for st in orchestrator.STATE_ORDER:
            for p in (self.root / "tasks" / st).glob("*.json"):
                p.unlink()
        self.index.write_text(
            INDEX_TMPL.format(row=ROW, tid=TID_DS, srow=ROW + 1, stid=TID_SL,
                              word=word), encoding="utf-8")

    def make_card(self, tid=TID_DS, state="pm-review", pm_step="accept"):
        line = sm.line_section(tid)
        card = {"task_id": tid, "index_row": ROW if line == "DS" else ROW + 1,
                "role": "DEV", "line": line, "title": "样例单", "state": state,
                "pm_step": pm_step, "created_at": "2026-12-11T00:00:00Z",
                "history": [], "pending_at": {},
                "index_override": str(self.index),
                "flow_override": str(self.flow_dir)}
        (self.root / "tasks" / state / f"{tid}.json").write_text(
            json.dumps(card, ensure_ascii=False), encoding="utf-8")

    def card_state(self, tid=TID_DS):
        for st in orchestrator.STATE_ORDER:
            p = self.root / "tasks" / st / f"{tid}.json"
            if p.exists():
                return st
        return None

    def index_word(self, tid=TID_DS):
        for ln in self.index.read_text(encoding="utf-8").splitlines():
            if tid in ln and ln.strip().startswith("|"):
                cells = [c.strip().strip("*") for c in ln.strip().strip("|").split("|")]
                return cells[2] if len(cells) > 2 else ""
        return ""

    def flow_rows(self):
        return [ln for ln in (self.flow_dir / "01-任务变更流水.md")
                .read_text(encoding="utf-8").splitlines() if ln.strip().startswith("|")]

    def sign(self, tid=TID_DS, who="pm", step=None, reason="打回重做", back_to="dev",
             verdict=None):
        a = mock.Mock(id=tid, who=who, step=step, reason=reason, back_to=back_to,
                      verdict=verdict, round=None,
                      index_override=None, ledger_override=None,
                      flow_override=None, queue_root=None)
        out = io.StringIO()
        with redirect_stdout(out):
            rc = orchestrator.cmd_sign(a)
        return rc, out.getvalue()


class TestBackToWhitelist(BackToSandbox):
    def test_t1_table_external_target_rejected(self):
        """T23-1：迁入态仅 dev；check/test 等表外目标 E001，卡片零移动。"""
        for bad in ("check", "test"):
            with self.subTest(back_to=bad):
                self.reset_cards()
                self.make_card(state="pm-review")
                rc, text = self.sign(back_to=bad)
                self.assertEqual(rc, 2, text)
                self.assertIn("E001", text)
                self.assertEqual(self.card_state(), "pm-review", "卡片不得移动")

    def test_t2_table_external_source_rejected(self):
        """T23-1：迁出态仅 pm-review/test/test-review，表外一律 E001。"""
        for st in ("check", "inbox", "dev"):
            with self.subTest(state=st):
                self.reset_cards()
                self.make_card(state=st, pm_step=None)
                rc, text = self.sign(back_to="dev")
                self.assertEqual(rc, 2, text)
                self.assertIn("E001", text)
                self.assertEqual(self.card_state(), st, "卡片不得移动")

    def test_t3_three_source_states_write_back(self):
        """T23-2：三行迁出态均成功，索引写「执行中」+ 对应必写词 + 流水追加一行。"""
        cases = [("pm-review", "pm", "PM打回-回到执行中", "待复核"),
                 ("test", "qa", "QA打回-回到执行中", "待复核"),
                 ("test-review", "pm", "结案评审驳回", "复核通过")]
        for state, who, note, word in cases:
            with self.subTest(state=state):
                self.reset_cards(word=word)
                self.make_card(state=state)
                before = len(self.flow_rows())
                rc, out = self.sign(who=who)
                self.assertEqual(rc, 0, out)
                self.assertEqual(self.card_state(), "dev")
                self.assertEqual(self.index_word(), "执行中")
                rows = self.flow_rows()
                self.assertEqual(len(rows), before + 1, "流水须恰好追加一行")
                self.assertIn(note, rows[-1])
                self.assertIn("#9", rows[-1])

    def test_t4_idempotent_flow(self):
        """T23-2：重复打回不重复写流水（第二次无状态变化）。"""
        self.make_card(state="pm-review")
        rc, out = self.sign()
        self.assertEqual(rc, 0, out)
        before = len(self.flow_rows())
        # 卡片已回 dev：再次打回会被迁出态校验拒绝（表外迁出态）
        rc2, out2 = self.sign()
        self.assertEqual(rc2, 2, out2)
        self.assertEqual(len(self.flow_rows()), before, "不得重复写流水")

    def test_t5_writeback_failure_keeps_card(self):
        """T23-2 fail-closed：写回失败 → 卡片零移动。"""
        self.make_card(state="pm-review")
        with mock.patch.object(orchestrator.writeback, "writeback_state",
                               side_effect=RuntimeError("模拟写库失败")):
            rc, out = self.sign()
        self.assertEqual(rc, 1, out)
        self.assertIn("卡片未移动", out)
        self.assertEqual(self.card_state(), "pm-review")
        self.assertEqual(self.index_word(), "待复核")

    def test_t6_back_to_needs_no_step(self):
        """T23-1：test 态无子步，打回不得被五步校验误拒。"""
        self.make_card(state="test", pm_step=None)
        rc, out = self.sign(who="qa", step=None)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.card_state(), "dev")

    def test_t7_sl_line_back_to_writes_back(self):
        """T23-3：SL 行同走审计通道（策略线状态格可写回）。"""
        self.make_card(tid=TID_SL, state="pm-review")
        rc, out = self.sign(tid=TID_SL, who="gk")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.card_state(TID_SL), "dev")
        self.assertEqual(self.index_word(TID_SL), "执行中")
        self.assertIn("PM打回-回到执行中", self.flow_rows()[-1])

    def test_t8_reason_required(self):
        """T23-1：打回必须带 reason（C2）。"""
        self.make_card(state="pm-review")
        rc, out = self.sign(reason="")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.card_state(), "pm-review")

    def test_t9_no_cross_line_back_to(self):
        """T23-1：派单方打回按线别取人——DS 单不许 gk、SL 单不许 pm。"""
        self.make_card(state="pm-review")
        rc, out = self.sign(who="gk")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.card_state(), "pm-review", "DS 单被 gk 打回不得移动")

        self.reset_cards()
        self.make_card(tid=TID_SL, state="pm-review")
        rc, out = self.sign(tid=TID_SL, who="pm")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.card_state(TID_SL), "pm-review", "SL 单被 pm 打回不得移动")

    def test_t10_test_state_only_qa(self):
        """T23-1：test→dev 触发人限测试/质量，派单方 pm 不得直接打回。"""
        self.make_card(state="test", pm_step=None)
        rc, out = self.sign(who="pm")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.card_state(), "test")


if __name__ == "__main__":
    unittest.main()
