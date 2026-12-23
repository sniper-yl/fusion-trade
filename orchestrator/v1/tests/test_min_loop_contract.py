"""最小闭环契约测试（用户 2026-12-11 裁决：先保证流程能正常运转，辅助能力后加）。

只验 4 条"流程能否正常运转"的底线，不引入任何新机制：
  K1 无真实交付件 → sign accept 必须被拒（闸门不能被跳过）
  K2 有真实交付件 → accept→review→r11→close 能走完到 done（主链通畅）
  K3 非闸门态（check/inbox/dev/test）→ sign 必须被拒（不存在"任意态签字"）
  K4 accept 后 pm_step 必须前进到 review，不能停在 accept（顺序不可压缩）

全部走真实 cmd_sign / cmd_advance 入口 + 沙箱路径注入，实盘 tasks/state/sessions 零触碰。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import orchestrator
import safeio
import v1bridge

THREE = ("数据口径声明：无\n指标来源声明：无\n未成交：无\n")

# D7（C-8）：`复核报告-*` 作为 QA 段交付件时，首行 + Evidence Matrix 七列都要在
# （与 `交付-*` 同一套规则，不放宽）。夹具给一份结构完整的报告模板。
_EVID = ("\n## Evidence Matrix\n\n"
         "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
         "|---|---|---|---|---|---|---|\n"
         "| E1 | `python3 -m unittest` | OK | flow/x.md | 2026-12-23 | 420 | ab12cd |\n")


def full_report(tid: str, verdict_line: str = "**PASS（放行）**", note: str = "") -> str:
    """结构完整的复核报告夹具（结论/三必答/Evidence Matrix 齐全）。

    R1 用例在结论后保留 FAIL/BLOCK 的**说明性**字样（测字面误拦），故 verdict 与
    说明文字分离成参，避免夹具自身缺项把用例意图淹没。
    """
    return (f"# 复核报告：{tid}\n\n## 结论\n\n{verdict_line}\n{note}\n\n"
            "## 三必答\n\n" + THREE + _EVID)

INDEX_TMPL = """# 索引

## 系统线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（样例） | **{word}** | {remark} |
"""


class MinLoopSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_minloop_")
        root = Path(self._tmp.name)
        self.root = root
        for d in ("tasks/inbox", "tasks/check", "tasks/dev", "tasks/pm-review",
                  "tasks/test", "tasks/test-review", "tasks/done", "tasks/archive",
                  "state/hold", "state/todo", "state/done_inbox", "state/receipts",
                  "sessions/qa", "sessions/dev", "sessions/pm", "flow"):
            (root / d).mkdir(parents=True, exist_ok=True)
        # 证据矩阵闸门 E4：把本夹具视为存量交付件（生效日设为极远未来 → 全部豁免），
        # 保持 K2 主链契约（夹具交付件不含 ## Evidence Matrix 表）不被新闸门误伤。
        (root / "config").mkdir(parents=True, exist_ok=True)
        (root / "config" / "EVIDENCE_GATE_SINCE").write_text("9999-01-01", encoding="utf-8")
        self.flow = root / "flow"
        self.index = root / "index.md"
        patches = [
            mock.patch.object(safeio, "V1_ROOT", root),
            mock.patch.object(orchestrator, "V1_ROOT", root),
            mock.patch.object(orchestrator, "TASKS", root / "tasks"),
            mock.patch.object(orchestrator, "STATE", root / "state"),
            mock.patch.object(orchestrator, "HOLD", root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", root / "sessions"),
            # v1bridge 有自己的模块级 SESSIONS/STATE/TASKS，不补丁会读实盘（隔离关键）
            mock.patch.object(v1bridge, "SESSIONS", root / "sessions"),
            mock.patch.object(v1bridge, "STATE", root / "state"),
            mock.patch.object(v1bridge, "TASKS", root / "tasks"),
            mock.patch.object(v1bridge, "V1_ROOT", root),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def make_card(self, tid="DS-QA-901", row=9901, word="待复核",
                  state="pm-review", pm_step="accept", remark="样例", ledger_word=None,
                  role="QA"):
        self.index.write_text(INDEX_TMPL.format(row=row, tid=tid, word=word, remark=remark),
                              encoding="utf-8")
        card = {"task_id": tid, "index_row": row, "role": role, "line": "DS",
                "title": "样例单", "state": state, "pm_step": pm_step,
                "created_at": "2026-12-11T00:00:00Z", "history": [], "pending_at": {},
                "index_override": str(self.index), "flow_override": str(self.flow)}
        if ledger_word:
            # 最小台账夹具：索引态与台账末判级一致，让三读门只验"证据一致"，不引入噪音
            (self.root / "ledger.md").write_text(
                f"# 台账\n\n## 回合 QA-9901 · 2026-12-11 · {tid} {ledger_word}\n",
                encoding="utf-8")
            card["ledger_override"] = str(self.root / "ledger.md")
        (self.root / "tasks" / state / f"{tid}.json").write_text(
            json.dumps(card, ensure_ascii=False), encoding="utf-8")
        return card

    def write_delivery(self, tid="DS-QA-901"):
        (self.flow / f"交付-{tid}-x.md").write_text(
            f"# 交付：{tid}\n\n正文\n\n{THREE}", encoding="utf-8")

    def sign(self, step, who="pm", reason=None, back_to=None, tid="DS-QA-901"):
        a = argparse.Namespace(id=tid, who=who, step=step, reason=reason,
                               back_to=back_to, verdict=None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = orchestrator.cmd_sign(a)
        return rc, out.getvalue()

    def card(self, tid="DS-QA-901"):
        for st in orchestrator.STATE_ORDER:
            p = self.root / "tasks" / st / f"{tid}.json"
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8"))
        return None


class TestMinLoop(MinLoopSandbox):
    def test_k1_no_delivery_blocks_accept(self):
        """K1：流转区无交付件 → accept 必须被拒（不得凭签字把空单推进）。"""
        self.make_card()
        rc, text = self.sign("accept")
        self.assertNotEqual(rc, 0, f"无交付件竟然放行：{text}")
        # 规范：受理检查不过 → 打回 dev（E5），不是留在 pm-review
        self.assertEqual(self.card()["state"], "dev", "交付件缺失应打回 dev")

    def test_k2_full_chain_reaches_done(self):
        """K2：有交付件时整条主链走得通，close 必须有真实复核报告（适用单）。"""
        self.make_card(remark="有代码改动，必派 R11")
        self.write_delivery()
        for step in ("accept", "review", "r11"):
            rc, text = self.sign(step, reason="自查通过")
            self.assertEqual(rc, 0, f"{step} 被误拒：{text}")
        card = self.card()
        # 规范：r11 = 派 QA 复核 → 转 test 等 DONE，不是直接进 test-review
        self.assertEqual(card["state"], "test", "r11 后应转 test 等 QA 复核")
        self.assertTrue((self.root / "sessions" / "qa" / "PENDING_DS-QA-901.md").exists(),
                        "适用单必须派 QA PENDING")
        # QA 独立产出复核报告 + DONE 落盘 → advance 进 test-review → close
        (self.flow / "复核报告-DS-QA-901-独立复核-测试质量.md").write_text(
            full_report("DS-QA-901"), encoding="utf-8")
        # advance 前把索引/台账同步为 test 态对应的受控词（待复核），模拟真实已记账链路
        self.index.write_text(INDEX_TMPL.format(row=9901, tid="DS-QA-901", word="待复核",
                                                remark="有代码改动，必派 R11"), encoding="utf-8")
        (self.root / "ledger.md").write_text(
            "# 台账\n\n## 回合 QA-9901 · 2026-12-11 · DS-QA-901 待复核\n", encoding="utf-8")
        card = self.card()
        card["ledger_override"] = str(self.root / "ledger.md")
        card.setdefault("pending_at", {})["test"] = time.time() - 5
        (self.root / "tasks" / "test" / "DS-QA-901.json").write_text(
            json.dumps(card, ensure_ascii=False), encoding="utf-8")
        done = self.root / "sessions" / "qa" / "DONE_DS-QA-901.md"
        done.write_text("---\ntask_id: DS-QA-901\nrole: qa\n---\n# DONE\n", encoding="utf-8")
        os.utime(done, None)
        with contextlib.redirect_stdout(io.StringIO()):
            orchestrator.cmd_advance(argparse.Namespace(only="DS-QA-901"))
        self.assertEqual(self.card()["state"], "test-review",
                         "QA 真实 DONE 后应由 advance 推进到 test-review")
        rc, text = self.sign("close", reason="复核通过")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.card()["state"], "done", "close 后应结案")

    def test_k2b_close_without_report_is_rejected(self):
        """K2b：适用单在 test-review 签字结案，但没有复核报告 → 必须拒（本轮修复点）。"""
        self.make_card(state="test-review", pm_step=None, remark="有代码改动，必派 R11",
                       word="复核通过")
        rc, text = self.sign("close", reason="无报告也想过")
        self.assertNotEqual(rc, 0, f"无复核报告竟结案：{text}")
        self.assertNotEqual(self.card()["state"], "done", "缺复核报告不得进 done")

    def test_k5_dispatched_must_move(self):
        """K5：索引「已派发」的单 advance 必须真会动（投 PENDING + hold），不许静默 rc=0。

        2026-12-11 修复前：check 既非执行阶段也非闸门态，advance 无分支 → 派单后永久不动、
        不报警、退出码 0，逼得 PM 用 move_task 硬推并推出假结案。
        """
        self.make_card(tid="DS-DEV-901", row=9905, word="已派发", state="check",
                       pm_step=None, remark="涉及代码改动，必派 R11",
                       ledger_word="已派发", role="DEV")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = orchestrator.cmd_advance(argparse.Namespace(only="DS-DEV-901"))
        text = out.getvalue()
        self.assertIn(rc, (0, 3), text)
        pend = self.root / "sessions" / "dev" / "PENDING_DS-DEV-901.md"
        self.assertTrue(pend.exists(), f"已派发单未投 PENDING（静默）：{text}")
        # 执行方按真实契约落盘 DONE（front-matter + 晚于 PENDING）→ 必须推进到受理检查
        # D5 落盘闸门：DONE 之外还要有在案且 >200B 的交付件（否则按 C-6 退回）
        (self.flow / "交付-DS-DEV-901-开发.md").write_text(
            "# 交付：DS-DEV-901\n\n" + "x" * 400, encoding="utf-8")
        done = self.root / "sessions" / "dev" / "DONE_DS-DEV-901.md"
        done.write_text("---\ntask_id: DS-DEV-901\nrole: dev\n---\n# DONE\n", encoding="utf-8")
        # mtime 严格晚于 pending_at 登记秒，避免贴边时钟误判 done_before_pending（DS-DEV-337 测试加固）
        os.utime(done, (time.time() + 60, time.time() + 60))
        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            orchestrator.cmd_advance(argparse.Namespace(only="DS-DEV-901"))
        card = self.card("DS-DEV-901")
        self.assertEqual(card["state"], "pm-review", f"DONE 到账未推进：{out2.getvalue()}")
        self.assertEqual(card.get("pm_step"), "accept", "受理检查子步应为 accept")

    def test_k3_sign_only_in_gate_states(self):
        """K3：check/dev/test 等非闸门态签字必须被拒。"""
        for st in ("check", "dev", "test", "inbox"):
            with self.subTest(state=st):
                self.make_card(state=st, pm_step=None, word="执行中")
                rc, text = self.sign("accept")
                self.assertNotEqual(rc, 0, f"{st} 态签字竟放行：{text}")

    def test_k4_accept_advances_step_order(self):
        """K4：accept 后子步必须变为 review，跳步签 r11 要被拒。"""
        self.make_card()
        self.write_delivery()
        rc, text = self.sign("accept", reason="受理通过")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.card()["pm_step"], "review", "accept 后应进入 review")
        rc, text = self.sign("r11")
        self.assertNotEqual(rc, 0, f"跳步签 r11 竟放行：{text}")

    def test_dsdev295_r1_pass_with_explanatory_fail_block_not_blocked(self):
        """R1 / #616 PM-1295：PASS 结论后，说明性 FAIL/BLOCK 字样不得触发字面误拦。"""
        tid = "DS-QA-901"
        self.make_card(tid=tid, state="test-review", pm_step=None,
                       remark="有代码改动，必派 R11", word="复核通过")
        self.write_delivery(tid)
        (self.flow / f"复核报告-{tid}-独立复核-测试质量.md").write_text(
            full_report(tid, note=(
                "说明性文字：FAIL/BLOCK 字样不表示本单结论为 FAIL 或 BLOCK；\n"
                "协议字段 PASS/FAIL/CAVEAT/blocked/exemption/evidence 均不抵扣，"
                "这里只是解释，不是失败或阻断判定。\n")),
            encoding="utf-8")
        rc, text = self.sign("close", reason="复核通过")
        self.assertEqual(rc, 0, f"PASS 结论后说明性 FAIL/BLOCK 字样被误拦：{text}")
        self.assertEqual(self.card(tid)["state"], "done")

    def test_dsdev295_r2_real_fail_or_block_verdict_is_blocked(self):
        """R2：结论字段明确为 FAIL / BLOCK 时，sign close 必须阻断且不得结案。"""
        for i, verdict in enumerate(("FAIL", "BLOCK"), start=902):
            with self.subTest(verdict=verdict):
                tid = f"DS-QA-{i}"
                self.make_card(tid=tid, row=9900 + i, state="test-review", pm_step=None,
                               remark="有代码改动，必派 R11", word="复核通过")
                self.write_delivery(tid)
                (self.flow / f"复核报告-{tid}-独立复核-测试质量.md").write_text(
                    f"# 复核报告：{tid}\n\n## 结论：**{verdict}**\n\n"
                    f"实际结论 {verdict}，不是说明性文字。\n",
                    encoding="utf-8")
                rc, text = self.sign("close", reason="尝试结案", tid=tid)
                self.assertNotEqual(rc, 0, f"{verdict} 结论竟放行：{text}")
                self.assertNotEqual(self.card(tid)["state"], "done", f"{verdict} 不得进 done")
                self.assertIn(verdict, text.upper())

    def test_dsdev295_r3_close_requires_delivery_and_review_evidence(self):
        """R3：close 目标缺交付件 / 复核件时明确拒绝，且不产生假结案。"""
        # 非免复核单：交付件与复核报告都缺失。
        tid = "DS-QA-910"
        self.make_card(tid=tid, row=9910, state="test-review", pm_step=None,
                       remark="有代码改动，必派 R11", word="复核通过")
        rc, text = self.sign("close", reason="无任何证据", tid=tid)
        self.assertNotEqual(rc, 0)
        self.assertIn("交付件缺失", text)
        self.assertIn("独立复核缺失", text)
        self.assertNotEqual(self.card(tid)["state"], "done")

        # 交付件在场但复核报告缺失。
        tid2 = "DS-QA-911"
        self.make_card(tid=tid2, row=9911, state="test-review", pm_step=None,
                       remark="有代码改动，必派 R11", word="复核通过")
        self.write_delivery(tid2)
        rc2, text2 = self.sign("close", reason="只有交付件", tid=tid2)
        self.assertNotEqual(rc2, 0)
        self.assertNotIn("交付件缺失", text2)
        self.assertIn("独立复核缺失", text2)
        self.assertNotEqual(self.card(tid2)["state"], "done")

        # 免复核单也不能缺交付件。
        tid3 = "DS-QA-912"
        self.make_card(tid=tid3, row=9912, state="test-review", pm_step=None,
                       remark="纯文档四段式，免复核", word="复核通过")
        rc3, text3 = self.sign("close", reason="无交付件", tid=tid3)
        self.assertNotEqual(rc3, 0)
        self.assertIn("交付件缺失", text3)
        self.assertNotEqual(self.card(tid3)["state"], "done")


if __name__ == "__main__":
    unittest.main()
