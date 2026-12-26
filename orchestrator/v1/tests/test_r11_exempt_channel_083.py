"""DS-DEV-083 单测：v1 骨架免 R11 单闭环通道（sign r11 豁免直进 test-review）。

E2E 双向（派单 §二 J1/J2 主判据，全部走**真实 cmd_sign 入口** + 沙箱路径注入，
实盘 tasks/、state/、sessions/ 零触碰）：
  J1 正向：备注带免复核关键词的样例单 accept→review→r11 直进 test-review
     （零 R11 todo、零 QA PENDING），sign close → done=结案；全程零复核件。
  J2 负向：无关键词样例单 sign r11 仍走老路（todo 卡 + 转 test + 投 QA PENDING）。
J3 红绿双向：HEAD（修复前）副本跑 J1 场景必翻红——见 data/dsdev083/。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import orchestrator
import safeio

THREE = ("数据口径声明：无\n指标来源声明：无\n未成交：无\n")
DELIVERY = "# 交付：DS-QA-901\n\n正文\n\n" + THREE

INDEX_TMPL = """# 索引

## 系统线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（样例） | **执行中** | {remark} |
"""


class E2ESandbox(unittest.TestCase):
    """沙箱：临时 V1 根（tasks/state/sessions）+ 临时索引/流转目录；monkeypatch 注入。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_083_")
        root = Path(self._tmp.name)
        self.root = root
        for d in ("tasks/pm-review", "state", "sessions/qa", "sessions/dev", "flow"):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / "虚拟团队" / "流转").mkdir(parents=True)
        # 证据矩阵闸门 E4：本夹具视为存量交付件（生效日极远未来 → 全部豁免），
        # 保持 J1「close 结案」契约不被新闸门误伤（夹具交付件不含 ## Evidence Matrix 表）。
        (root / "config").mkdir(parents=True, exist_ok=True)
        (root / "config" / "EVIDENCE_GATE_SINCE").write_text("9999-01-01", encoding="utf-8")
        self.flow = root / "flow"
        self.index = root / "index.md"
        patches = [
            # 关键：v1_write/guard_write 内部用 safeio.V1_ROOT——必须一并补丁，
            # 否则 log_event/save_task 等会写进实盘（首轮试跑已踩坑并清理）。
            mock.patch.object(safeio, "V1_ROOT", root),
            mock.patch.object(orchestrator, "V1_ROOT", root),
            mock.patch.object(orchestrator, "TASKS", root / "tasks"),
            mock.patch.object(orchestrator, "STATE", root / "state"),
            mock.patch.object(orchestrator, "HOLD", root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", root / "sessions"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def make_card(self, tid: str, row: int, remark: str, state: str = "pm-review",
                  pm_step: str | None = "accept"):
        self.index.write_text(INDEX_TMPL.format(row=row, tid=tid, remark=remark),
                              encoding="utf-8")
        card = {"task_id": tid, "index_row": row, "role": "QA", "line": "DS",
                "title": "样例单", "state": state, "pm_step": pm_step,
                "created_at": "2026-12-08T00:00:00Z", "history": [], "pending_at": {},
                "index_override": str(self.index),
                "flow_override": str(self.flow)}
        p = self.root / "tasks" / state / f"{tid}.json"
        p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        (self.flow / f"交付-{tid}-x.md").write_text(DELIVERY, encoding="utf-8")
        return p

    def sign(self, tid: str, step: str, reason: str | None = None) -> tuple[int, str]:
        a = argparse.Namespace(id=tid, who="pm", step=step, reason=reason,
                               back_to=None, verdict=None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = orchestrator.cmd_sign(a)
        return rc, out.getvalue()

    def card_on_disk(self, tid: str) -> dict | None:
        for st in orchestrator.STATE_ORDER:
            p = self.root / "tasks" / st / f"{tid}.json"
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8"))
        return None

    def run_to_r11(self, tid: str) -> list[tuple[int, str]]:
        r = [self.sign(tid, "accept"),
             self.sign(tid, "review", reason="自查通过"),
             self.sign(tid, "r11")]
        return r


class TestJ1ExemptChannel(E2ESandbox):
    def test_exempt_keyword_goes_straight_to_test_review_then_close(self):
        """J1 正向：备注「不派 R11」→ r11 直进 test-review，零 todo 零 QA PENDING，close 结案。"""
        self.make_card("DS-QA-901", 9901, "不派 R11，PM 核对闭环")
        for rc, text in self.run_to_r11("DS-QA-901"):
            self.assertEqual(rc, 0, text)
        card = self.card_on_disk("DS-QA-901")
        self.assertEqual(card["state"], "test-review", "r11 后必须直进 test-review")
        self.assertIsNone(card.get("pm_step"))
        self.assertFalse((self.root / "state" / "todo" / "R11_DS-QA-901.md").exists(),
                         "免复核单不得生成 R11 todo")
        self.assertFalse((self.root / "sessions" / "qa" / "PENDING_DS-QA-901.md").exists(),
                         "免复核单不得投 QA PENDING")
        self.assertTrue(any(h["event"] == "pm_r11_exempt" for h in card["history"]))
        self.assertIn("不派 R11", card["history"][-1].get("exempt_basis", ""))
        # close → done=结案
        rc, text = self.sign("DS-QA-901", "close", reason="PM 核对通过")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.card_on_disk("DS-QA-901")["state"], "done")

    def test_ar_segment_requires_keyword(self):
        """J1 边界（2026-12-11 口径变更）：AR 单号段不再自动免复核，须备注声明。

        原断言「DS-AR- 无关键词也命中」按 05 §四"按性质不按角色"已废除；
        此处改为：无声明 → 走标准 R11（转 test + todo + QA PENDING）。
        """
        self.make_card("DS-AR-901", 9902, "无关键词")
        for rc, text in self.run_to_r11("DS-AR-901"):
            self.assertEqual(rc, 0, text)
        card = self.card_on_disk("DS-AR-901")
        self.assertEqual(card["state"], "test", "AR 无声明应走标准 R11 转 test")
        self.assertTrue((self.root / "state" / "todo" / "R11_DS-AR-901.md").exists())

    def test_ar_segment_exempt_with_keyword(self):
        """正向：AR 单备注声明「不派 R11」→ 仍走免复核直进通道。"""
        self.make_card("DS-AR-903", 9904, "纯口径登记，不派 R11")
        for rc, text in self.run_to_r11("DS-AR-903"):
            self.assertEqual(rc, 0, text)
        card = self.card_on_disk("DS-AR-903")
        self.assertEqual(card["state"], "test-review")
        self.assertIn("不派 R11", card["history"][-1].get("exempt_basis", ""))


class TestJ2NoRegression(E2ESandbox):
    def test_no_keyword_keeps_old_path(self):
        """J2 负向：无关键词 → 老路一字不改（todo 卡 + 转 test + 投 QA PENDING）。

        DS-DEV-713 D-2 起：**QA 单（本卡即 R11 单）签 r11 不再派第二张票**（见 T4），
        故「老路不变」的样本改用非 QA 卡（DS-DEV-902）——AR/DEV 无声明仍走老路。
        """
        self.make_card("DS-DEV-902", 9903, "正常单，必派 R11")
        for rc, text in self.run_to_r11("DS-DEV-902"):
            self.assertEqual(rc, 0, text)
        card = self.card_on_disk("DS-DEV-902")
        self.assertEqual(card["state"], "test", "无关键词必须仍转 test 等 QA")
        self.assertTrue((self.root / "state" / "todo" / "R11_DS-DEV-902.md").exists(),
                        "无关键词必须生成 R11 todo")
        self.assertTrue((self.root / "sessions" / "qa" / "PENDING_DS-DEV-902.md").exists(),
                        "无关键词必须投 QA PENDING")
        self.assertFalse(any(h["event"] == "pm_r11_exempt" for h in card["history"]))
        self.assertIn("pm_r11_dispatched", [h["event"] for h in card["history"]])


if __name__ == "__main__":
    unittest.main()