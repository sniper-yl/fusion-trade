#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_accept_routing_079.py —— DS-DEV-079 AR 段受理/校验类型分流

覆盖派单 §三-A / §三-B：
  - validate_deliverable 类型分流：`# 裁定` / `# 架构判定` 仅 AR 段免三必答；`# 交付` 照旧校验；
    非 AR 段误用裁定件首行 → 拒（R3）；
  - 受理 glob 前缀白名单：AR 段 {裁定-,架构判定-,交付-}，其他线仅 交付-*；禁 *.md 全匹配（R1）；
  - cmd_sign accept 集成：AR 裁定卡（无三必答）受理通过；DE 交付卡缺三必答仍打回（R2/R3）。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_accept_routing_079
"""
from __future__ import annotations

import argparse
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import orchestrator  # noqa: E402
import sign_gate  # noqa: E402

THREE = "数据口径声明：无\n指标来源声明：无\n未成交/未执行记录：无\n"
RULING = "# 裁定：DS-AR-099 样例\n\n结论：Path A。\n"


def _write_flow(files: list[str]) -> Path:
    d = Path(tempfile.mkdtemp(prefix="v1ut_flow079_"))
    for name in files:
        (d / name).write_text("# x\n", encoding="utf-8")
    return d


class TestValidateDeliverableRouting(unittest.TestCase):
    def test_ar_ruling_passes_without_three_markers(self):
        ok, fails = sign_gate.validate_deliverable(RULING, role="AR")
        self.assertTrue(ok, fails)

    def test_ar_arch_ruling_passes(self):
        ok, fails = sign_gate.validate_deliverable("# 架构判定：DS-AR-099\n\n结论…\n", role="AR")
        self.assertTrue(ok, fails)

    def test_ar_ruling_needs_first_line_marker(self):
        ok, fails = sign_gate.validate_deliverable("结论：Path A\n", role="AR")
        self.assertFalse(ok)
        self.assertTrue(any("首行非" in f for f in fails))

    def test_non_ar_ruling_rejected(self):
        """R3：仅 AR 段分流，DE/DEV 线不得用裁定件首行免三必答。"""
        for role in ("DE", "DEV", "QA", None, "DS", "SL"):
            ok, fails = sign_gate.validate_deliverable(RULING, role=role)
            self.assertFalse(ok, f"role={role} 不得通过裁定分流")
            self.assertTrue(any("不得走裁定分流" in f for f in fails), fails)

    def test_de_delivery_still_needs_three_markers(self):
        ok, fails = sign_gate.validate_deliverable("# 交付：DS-DE-099\n\n只有一句话\n", role="DE")
        self.assertFalse(ok)
        self.assertEqual(len(fails), 3)  # 首行过 + 缺 3 个必答（R2：不因分流而放松）

    def test_de_delivery_passes_with_markers(self):
        ok, fails = sign_gate.validate_deliverable("# 交付：DS-DE-099\n\n" + THREE, role="DE")
        self.assertTrue(ok, fails)

    def test_empty_and_bad_first_line(self):
        self.assertFalse(sign_gate.validate_deliverable("")[0])
        ok, fails = sign_gate.validate_deliverable("派单拷贝…\n" + THREE, role="AR")
        self.assertFalse(ok)
        self.assertTrue(any("首行非" in f for f in fails))


class TestAcceptPrefixWhitelist(unittest.TestCase):
    def test_prefix_sets(self):
        self.assertEqual(orchestrator.accept_prefixes("AR"),
                         ("裁定-", "架构判定-", "交付-"))
        self.assertEqual(orchestrator.accept_prefixes("DE"), ("交付-",))
        self.assertEqual(orchestrator.accept_prefixes(None), ("交付-",))

    def test_ar_prefers_ruling_over_dispatch_and_review(self):
        d = _write_flow(["派单-DS-AR-071-x.md", "粗评-DS-AR-071-x.md",
                         "裁决-DS-AR-071-x.md", "裁定-DS-AR-071-x.md"])
        try:
            p = orchestrator.find_deliverable({"flow_override": str(d)}, "DS-AR-071", "AR")
            self.assertIsNotNone(p)
            self.assertEqual(p.name, "裁定-DS-AR-071-x.md")
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)

    def test_non_ar_ignores_ruling_and_arch_ruling(self):
        d = _write_flow(["裁定-DS-DE-071-x.md", "架构判定-DS-DE-071-x.md"])
        try:
            p = orchestrator.find_deliverable({"flow_override": str(d)}, "DS-DE-071", "DE")
            self.assertIsNone(p, "非 AR 段不得把裁定件当交付件")
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)

    def test_ar_never_falls_back_to_full_md_glob(self):
        d = _write_flow(["派单-DS-AR-072-x.md", "粗评-DS-AR-072-x.md"])
        try:
            p = orchestrator.find_deliverable({"flow_override": str(d)}, "DS-AR-072", "AR")
            self.assertIsNone(p, "R1：禁 *.md 全匹配，派单-/粗评- 不得误当交付件")
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)


class TestCmdSignAcceptIntegration(unittest.TestCase):
    """J4：走**真实 cmd_sign 入口**的 e2e——任务卡 line 为真线别（DS/SL），
    AR 裁定件必须被受理；DE 缺三必答件必须打回。沙箱卡，不碰实盘。

    粗评 FAIL 教训：早前版本硬编码 line="AR" 喂给纯函数，测了函数没测接线——
    生产路径 `line = task.get("line") or sm.line_section(tid)` 取的是线别 DS/SL，
    与 "AR" 永不相等，裁定分流成死代码。故本类一律用真线别建卡。
    """

    def _run_accept(self, tid: str, flow: Path):
        card = Path(tempfile.mkdtemp(prefix="v1ut_card079_")) / f"{tid}.json"
        # 真线别（DS/SL）+ 真角色段（DE/DEV/QA/AR）——不再手工塞 "AR"
        task = {"task_id": tid, "role": orchestrator.sm.role_segment(tid),
                "line": orchestrator.sm.line_section(tid),
                "state": "pm-review", "pm_step": "accept",
                "flow_override": str(flow)}
        card.write_text(__import__("json").dumps(task, ensure_ascii=False), encoding="utf-8")
        a = argparse.Namespace(id=tid, who="pm", step="accept", reason=None,
                               back_to=None, verdict=None)
        moved = []
        out = io.StringIO()
        with mock.patch.object(orchestrator, "task_path", lambda _t: card), \
             mock.patch.object(orchestrator, "move_task",
                               lambda t, st, **kw: moved.append((t, st))), \
             mock.patch.object(orchestrator, "log_event", lambda **kw: None), \
             contextlib.redirect_stdout(out):
            rc = orchestrator.cmd_sign(a)
        import shutil
        shutil.rmtree(card.parent, ignore_errors=True)
        return rc, out.getvalue(), moved

    def test_ar_ruling_accept_passes_on_real_line_ds(self):
        """粗评 FAIL 回归锁：卡 line="DS"（非 "AR"）时 AR 裁定件仍须受理通过。
        修复前此测必红（受理只会 glob 交付-*，报「交付件缺失」）。"""
        d = _write_flow([])
        (d / "裁定-DS-AR-071-x.md").write_text(RULING, encoding="utf-8")
        try:
            rc, text, moved = self._run_accept("DS-AR-071", d)
            self.assertEqual(rc, 0, text)
            self.assertIn("受理检查通过", text)
            self.assertEqual(moved, [("DS-AR-071", "pm-review")])
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)

    def test_ar_ruling_passes_without_three_markers(self):
        d = _write_flow([])
        (d / "架构判定-DS-AR-075-x.md").write_text("# 架构判定 · DS-AR-075\n\n结论…\n",
                                                   encoding="utf-8")
        try:
            rc, text, moved = self._run_accept("DS-AR-075", d)
            self.assertEqual(rc, 0, text)
            self.assertEqual(moved, [("DS-AR-075", "pm-review")])
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)

    def test_de_delivery_without_markers_sent_back(self):
        d = _write_flow([])
        (d / "交付-DS-DE-071-x.md").write_text("# 交付：DS-DE-071\n\n只有一句话\n", encoding="utf-8")
        try:
            rc, text, moved = self._run_accept("DS-DE-071", d)
            self.assertEqual(rc, 1, text)
            self.assertIn("受理检查不过", text)
            self.assertEqual(moved, [("DS-DE-071", "dev")])
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)

    def test_ar_without_deliverable_sent_back(self):
        d = _write_flow(["派单-DS-AR-073-x.md"])
        try:
            rc, text, moved = self._run_accept("DS-AR-073", d)
            self.assertEqual(rc, 1, text)
            self.assertIn("交付件缺失", text)
            self.assertEqual(moved, [("DS-AR-073", "dev")])
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
