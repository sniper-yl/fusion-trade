# -*- coding: utf-8 -*-
"""DS-DEV-735 C3/D3 单测：免复核只认本单派单文件显式声明，不扫索引历史自由文本。

覆盖 DS-DEV-732（#751）场景：索引行历史含「不派 R11 / R11 仍适用（非免复核单）」
但派单无显式声明 → 仍走 R11（fail-closed）；显式声明 `r11: exempt` / `R11 豁免：是`
才免复核；默认不是「默认豁免」（R3）。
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
import three_read

INDEX_TMPL = """# 索引

## 系统线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（样例） | **待复核** | {remark} |
"""
DELIVERY = "# 交付：DS-DEV-732\n\n正文\n\n数据口径声明：无\n指标来源声明：无\n未成交：无\n"


class ExemptSourceSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_735_exempt_")
        self.root = Path(self._tmp.name)
        for d in ("state/hold", "tasks/pm-review", "tasks/test", "tasks/test-review",
                  "sessions/qa", "sessions/dev", "虚拟团队/流转"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        self.flow = self.root / "虚拟团队" / "流转"
        patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(orchestrator, "FLOW_DIR", self.flow),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def make_card(self, tid: str, remark: str, *, dispatch_text: str | None = None,
                  state: str = "pm-review", pm_step: str = "r11") -> dict:
        idx = self.root / "index.md"
        idx.write_text(INDEX_TMPL.format(row=751, tid=tid, remark=remark), encoding="utf-8")
        card = {"task_id": tid, "index_row": 751, "role": "DEV", "line": "DS",
                "title": "样例", "state": state, "pm_step": pm_step,
                "history": [], "pending_at": {},
                "index_override": str(idx), "flow_override": str(self.flow)}
        if dispatch_text is not None:
            dp = self.root / f"派单-{tid}-样例.md"
            dp.write_text(dispatch_text, encoding="utf-8")
            card["dispatch_override"] = str(dp)
        p = self.root / "tasks" / state / f"{tid}.json"
        p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        (self.flow / f"交付-{tid}-x.md").write_text(DELIVERY, encoding="utf-8")
        return card

    def sign_r11(self, tid: str) -> tuple[int, str]:
        a = argparse.Namespace(id=tid, who="pm", step="r11", reason=None,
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


class TestExemptSource(ExemptSourceSandbox):
    def test_c3_732_index_history_no_exempt(self):
        """732 场景：索引备注含「不派 R11」与「非免复核单」但无显式声明 → 仍走 R11。"""
        self.make_card("DS-DEV-732", "不派 R11；R11 仍适用（非免复核单）",
                       dispatch_text="# 派单：DS-DEV-732\n\n常规开发单，按 R11 适用处理。\n")
        rc, out = self.sign_r11("DS-DEV-732")
        self.assertEqual(rc, 0, out)
        card = self.card_on_disk("DS-DEV-732")
        self.assertEqual(card["state"], "test")
        self.assertFalse(any(h["event"] == "pm_r11_exempt" for h in card["history"]))
        self.assertTrue((self.root / "state" / "todo" / "R11_DS-DEV-732.md").is_file())

    def test_explicit_front_matter_field_exempt(self):
        """显式声明 `r11: exempt` → 免复核命中，直进 test-review。"""
        self.make_card("DS-DEV-733", "常规备注",
                       dispatch_text="---\ntid: DS-DEV-733\nr11: exempt\n---\n# 派单\n")
        rc, out = self.sign_r11("DS-DEV-733")
        self.assertEqual(rc, 0, out)
        card = self.card_on_disk("DS-DEV-733")
        self.assertEqual(card["state"], "test-review")
        self.assertTrue(any(h["event"] == "pm_r11_exempt" for h in card["history"]))
        self.assertIn("派单显式声明", card["history"][-1]["exempt_basis"])

    def test_explicit_chinese_field_exempt(self):
        """显式声明 `R11 豁免：是` → 免复核命中。"""
        self.make_card("DS-DEV-734", "常规备注",
                       dispatch_text="# 派单\n\nR11 豁免：是\n")
        rc, out = self.sign_r11("DS-DEV-734")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.card_on_disk("DS-DEV-734")["state"], "test-review")

    def test_free_narrative_in_dispatch_not_exempt(self):
        """派单正文自由叙述「不派 R11」「纯文档」不构成显式声明 → R11 适用（fail-closed）。"""
        self.make_card("DS-DEV-735", "不派 R11",
                       dispatch_text="# 派单\n\n本节说明：不派 R11，属于纯文档同步。\n")
        rc, out = self.sign_r11("DS-DEV-735")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.card_on_disk("DS-DEV-735")["state"], "test")

    def test_r3_no_dispatch_file_not_default_exempt(self):
        """R3：无派单文件（无显式声明）→ 默认 R11 适用，不默认豁免。"""
        self.make_card("DS-DEV-736", "不派 R11，核对即闭环", dispatch_text=None)
        # 移除 index_override 走生产路径（不触发 083 沙箱兼容）
        p = self.root / "tasks" / "pm-review" / "DS-DEV-736.json"
        card = json.loads(p.read_text(encoding="utf-8"))
        card.pop("index_override")
        p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        rc, out = self.sign_r11("DS-DEV-736")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.card_on_disk("DS-DEV-736")["state"], "test")
