#!/usr/bin/env python3
"""orchestrator/v1 · test_dev740_skeleton_noise.py —— DS-DEV-740 骨架噪音治本单测

覆盖派单 §三 验收 C1–C5 + 反例 R1–R4：
  C1/R1 读③兼容 QA 单号命名：`派单-<QA号>-*<被审单号>*` 反解 QA 号计入 reports
  C2    action_for role 映射会话名（dev/qa/ar/pm，无硬编码）
  C3/R2 check 态已认领 → 等 DONE（不再列「转发 PENDING」）
  C4/R3 inbox 态与索引兼容 → 不列「注册推进」
  C5/R4 零回归：正常路径行为不变

运行：cd <worktree> && <repo>/.venv/bin/python -m pytest orchestrator/v1/tests/test_dev740_skeleton_noise.py -q
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]                     # orchestrator/v1
SCRIPTS = BASE.parents[1] / "scripts"                          # <repo>/scripts
for p in (str(BASE), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import three_read  # noqa: E402
import _pending_digest as pd  # noqa: E402


def _mk(root: Path, name: str, content: str = "x\n") -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


class TestReadArtifactsQAReverse(unittest.TestCase):
    """C1 + R1：读③ 兼容 QA 单号命名。"""

    def test_qa_named_report_reverse_lookup(self):
        with tempfile.TemporaryDirectory() as td:
            flow = Path(td)
            _mk(flow, "交付-SL-AR-041-架构裁定-架构.md")
            _mk(flow, "派单-SL-QA-147-独立复核-SL-AR-041-架构-测试质量.md")
            _mk(flow, "复核报告-SL-QA-147-龙虎榜席位历史回补口径裁定-测试质量.md")
            art = three_read.read_artifacts("SL-AR-041", flow_override=td)
            # R1：报告按 QA 单号命名也应计入 reports，不得因「无 复核报告-*SL-AR-041*」判空
            self.assertGreaterEqual(len(art["reports"]), 1)
            self.assertEqual(art["reports"][0]["qa_order"], "SL-QA-147")

    def test_no_dispatch_no_reverse(self):
        # 无对应复核派单时，他单 QA 命名报告不被误吞（反解需派单名同时含 QA 号与被审单号）
        with tempfile.TemporaryDirectory() as td:
            flow = Path(td)
            _mk(flow, "复核报告-SL-QA-999-某某-测试质量.md")
            art = three_read.read_artifacts("SL-AR-041", flow_override=td)
            self.assertEqual(art["reports"], [])

    def test_direct_name_still_matches(self):
        # 零回归：报告名直接含被审单号时仍匹配（不依赖反解）
        with tempfile.TemporaryDirectory() as td:
            flow = Path(td)
            _mk(flow, "复核报告-SL-AR-041-某某-测试质量.md")
            art = three_read.read_artifacts("SL-AR-041", flow_override=td)
            self.assertEqual(len(art["reports"]), 1)
            self.assertIsNone(art["reports"][0]["qa_order"])


class _BoardBase(unittest.TestCase):
    """把 _pending_digest 的 FLOW/ORCH/INDEX 重定向到临时沙箱。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.flow = root / "流转"
        self.orch = root / "orchestrator" / "v1"
        (self.flow / "_queue" / "claimed").mkdir(parents=True, exist_ok=True)
        (self.orch / "sessions").mkdir(parents=True, exist_ok=True)
        (self.orch / "state" / "hold").mkdir(parents=True, exist_ok=True)
        self.index = self.flow / "00-任务闭环索引.md"
        self.index.write_text(
            "# 索引\n\n"
            "| 序号 | 单号 | 状态词 | 描述 |\n"
            "|---|---|---|---|\n"
            "| **1** | **SL-DEV-065** | **暂缓** | inbox 已对齐（兼容） |\n"
            "| **2** | **SL-DEV-099** | **已派发** | inbox 未对齐（不兼容） |\n",
            encoding="utf-8",
        )
        self._saved = {k: getattr(pd, k) for k in ("FLOW", "ORCH", "INDEX")}
        pd.FLOW = str(self.flow)
        pd.ORCH = str(self.orch)
        pd.INDEX = str(self.index)

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(pd, k, v)
        self._tmp.cleanup()

    def _pend(self, tid: str, role_dir: str = "dev") -> None:
        _mk(self.orch / "sessions" / role_dir, f"PENDING_{tid}.md")

    def _claim(self, role: str, name: str) -> None:
        _mk(self.flow / "_queue" / "claimed" / role, name)


class TestActionForRoleMapping(_BoardBase):
    """C2：check 态按 role 映射会话名，无硬编码。"""

    def test_dev_maps_dev_session(self):
        self._pend("SL-DEV-066")
        act, detail = pd.action_for({"id": "SL-DEV-066", "state": "check"})
        self.assertEqual(act, "转发 PENDING")
        self.assertIn("开发会话", detail)

    def test_qa_maps_qa_session(self):
        self._pend("SL-QA-147", "qa")
        act, detail = pd.action_for({"id": "SL-QA-147", "state": "check"})
        self.assertIn("测试/质量会话", detail)

    def test_ar_maps_arch_session(self):
        self._pend("SL-AR-041", "ar")
        act, detail = pd.action_for({"id": "SL-AR-041", "state": "check"})
        self.assertIn("架构会话", detail)

    def test_no_pend_maps_session(self):
        # 无 PENDING 时「转发派单提示词」也按 role 映射会话名
        act, detail = pd.action_for({"id": "SL-AR-041", "state": "check"})
        self.assertEqual(act, "转发派单提示词")
        self.assertIn("架构会话", detail)


class TestActionForClaimed(_BoardBase):
    """C3 + R2：已认领不再出「转发 PENDING」。"""

    def test_check_claimed_goes_wait_done(self):
        self._pend("SL-DEV-066")
        self._claim("dev", "SL-DEV-066.1.md")
        act, detail = pd.action_for({"id": "SL-DEV-066", "state": "check"})
        self.assertEqual(act, "等 DONE")
        self.assertNotEqual(act, "转发 PENDING")
        self.assertIn("SL-DEV-066.1.md", detail)

    def test_dev_claimed_goes_wait_done(self):
        self._claim("dev", "SL-DEV-066.2.md")
        act, detail = pd.action_for({"id": "SL-DEV-066", "state": "dev"})
        self.assertEqual(act, "等 DONE")

    def test_check_unclaimed_still_forwards(self):
        # R2 反例：未认领时仍应转发
        self._pend("SL-DEV-066")
        act, _ = pd.action_for({"id": "SL-DEV-066", "state": "check"})
        self.assertEqual(act, "转发 PENDING")


class TestActionForInbox(_BoardBase):
    """C4 + R3：inbox 兼容则不列「注册推进」。"""

    def test_inbox_compatible_silent(self):
        act, detail = pd.action_for({"id": "SL-DEV-065", "state": "inbox"})
        self.assertEqual(act, "—")
        self.assertEqual(detail, "")

    def test_inbox_incompatible_registers(self):
        act, _ = pd.action_for({"id": "SL-DEV-099", "state": "inbox"})
        self.assertEqual(act, "注册推进")

    def test_inbox_unknown_word_registers(self):
        # 索引无该单 → 视为未对齐，仍列注册推进（宁可多报，不漏）
        act, _ = pd.action_for({"id": "SL-DEV-777", "state": "inbox"})
        self.assertEqual(act, "注册推进")


class TestZeroRegression(_BoardBase):
    """R4：无缺陷场景行为不变。"""

    def test_check_de_session_unchanged(self):
        self._pend("DS-DE-276", "de")
        act, detail = pd.action_for({"id": "DS-DE-276", "state": "check"})
        self.assertEqual(act, "转发 PENDING")
        self.assertIn("数据工程会话", detail)

    def test_dev_pending_unchanged(self):
        self._pend("SL-DEV-066")
        act, _ = pd.action_for({"id": "SL-DEV-066", "state": "dev"})
        self.assertEqual(act, "催 DONE 回执")

    def test_dev_hold_unchanged(self):
        _mk(self.orch / "state" / "hold", "SL-DEV-066.md", "await_done\n")
        act, _ = pd.action_for({"id": "SL-DEV-066", "state": "dev"})
        self.assertEqual(act, "处理 hold")


if __name__ == "__main__":
    unittest.main()
