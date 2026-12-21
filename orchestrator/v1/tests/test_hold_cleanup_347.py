#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_hold_cleanup_347.py —— DS-DEV-347 回归单测

锁定四件事（全程 tempfile 沙箱 + monkeypatch，禁触碰实盘 state/hold/ 与
history.jsonl，隔离约定同 DS-DEV-081）：
  T1(B1) 成对循环不增长：模拟 advance 每轮 resolve_hold→write_hold ×10 →
         _resolved/ 恒 1 个（同名覆盖），活体 hold 卡片每轮在位（检测未削弱），
         log_event("hold_resolved") 每轮照记；
  T2(B4) 真倒退/类型变更仍触发：write_hold 仍生成卡片，旧卡以规范名入
         _resolved/，内容保持旧类型（留痕语义不变）；
  T3(B2/B3) 存量合并幂等：两类旧命名 + 已有 canonical + 异常名 + 子目录 +
         实盘活卡 → 每单号 ≤1、异常件登记不删、活卡不动、汇总留痕；
         重跑零动作；
  T4 dry-run 零落盘。

运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_hold_cleanup_347.py -q
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
if str(_V1) not in sys.path:
    sys.path.insert(0, str(_V1))

import orchestrator  # noqa: E402
import safeio  # noqa: E402

_HC_PATH = _V1.parent.parent / "scripts" / "hold_cleanup_347.py"
_spec = importlib.util.spec_from_file_location("hold_cleanup_347", _HC_PATH)
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)

TID = "DS-DEV-347UT"
TASK = {"task_id": TID, "index_row": 674, "state": "dev",
        "history": [], "pending_at": {}}
CANON = f"{TID}_resolved_latest.md"


class HoldArchiveSandbox(unittest.TestCase):
    """沙箱：临时 V1 根 + 临时 HOLD 目录（log_event 经 v1_write 也落沙箱）。"""

    def setUp(self):
        self._stack = ExitStack()
        self.root = Path(self._stack.enter_context(tempfile.TemporaryDirectory(
            prefix="v1ut_hold347_")))
        self.hold = self.root / "state" / "hold"
        self.resolved = self.hold / "_resolved"
        self.hold.mkdir(parents=True)
        self._stack.callback(self._stack.close)
        self._stack.enter_context(mock.patch.object(safeio, "V1_ROOT", self.root))
        self._stack.enter_context(mock.patch.object(orchestrator, "V1_ROOT", self.root))
        self._stack.enter_context(mock.patch.object(orchestrator, "HOLD", self.hold))

    def tearDown(self):
        self._stack.close()

    def _names(self, d: Path | None = None) -> list[str]:
        d = d or self.resolved
        return sorted(p.name for p in d.iterdir()) if d.is_dir() else []

    # ---------------- T1（§三 B1）成对循环不增长 ----------------
    def test_t1_pair_loop_no_growth(self):
        events: list[dict] = []
        with mock.patch.object(orchestrator, "log_event",
                               lambda **kw: events.append(kw)):
            for _ in range(10):
                orchestrator.resolve_hold(TID)  # 模拟 advance 先 resolve
                orchestrator.write_hold(dict(TASK), "index_regress",
                                        ["索引倒退"], idempotent=True)
        # 归档恒 1 个（同名覆盖，无时间戳新增）
        self.assertEqual(self._names(), [CANON])
        # 活体 hold 卡片每轮重建、末轮在位 → 检测未削弱
        self.assertTrue((self.hold / f"{TID}.md").exists())
        # hold_resolved 事件照记（首轮无卡 → 9 次）
        self.assertEqual(
            sum(1 for e in events if e.get("event") == "hold_resolved"), 9)

    # ---------------- T2（§三 B4）真倒退仍触发 + 类型变更仍归档留痕 ----------------
    def test_t2_type_change_still_archives(self):
        with mock.patch.object(orchestrator, "log_event", lambda **kw: None):
            orchestrator.write_hold(dict(TASK), "drift", ["漂移"], idempotent=True)
            orchestrator.write_hold(dict(TASK), "await_done", ["等DONE"],
                                    idempotent=True)
        # 活卡刷新为新类型
        self.assertEqual(orchestrator._hold_kind(self.hold / f"{TID}.md"),
                         "await_done")
        # 旧卡入 _resolved/（规范名，内容仍是旧类型——留痕语义不变）
        self.assertEqual(self._names(), [CANON])
        self.assertEqual(orchestrator._hold_kind(self.resolved / CANON), "drift")

    # ---------------- T3（§三 B2/B3）存量合并 + 幂等 ----------------
    def _build_existing(self):
        self.resolved.mkdir(parents=True)
        for name, body in [
            ("A_resolved_20260101000000.md", "a1"),
            ("A_resolved_20260102000000.md", "a2"),
            ("A_20260103000000.md", "a3"),           # bare 旧命名且 ts 最新
            ("B_resolved_20260101000001.md", "b1"),  # 单件
            ("C_resolved_latest.md", "canon-latest"),  # 已规范（新代码产物）
            ("C_resolved_20251231000000.md", "c-old"),  # canonical 存在 → 删
            ("WEIRD.txt", "weird"),                    # 非 .md → 登记不删
            ("not_a_task.md", "odd"),                  # 不匹配模式 → 登记不删
        ]:
            (self.resolved / name).write_text(body, encoding="utf-8")
        (self.resolved / "sub").mkdir()
        # 实盘活卡（父目录）——脚本绝不应触碰
        (self.hold / "DS-DEV-345.md").write_text("live-hold", encoding="utf-8")

    def test_t3_cleanup_merges_and_idempotent(self):
        self._build_existing()
        st = hc.run(self.resolved, dry_run=False)
        names = self._names()
        # 每单号收敛为 1 个规范名
        self.assertIn("A_resolved_latest.md", names)
        self.assertIn("B_resolved_latest.md", names)
        self.assertIn("C_resolved_latest.md", names)
        # A 保最新（bare 命名 ts 最大件）内容
        self.assertEqual((self.resolved / "A_resolved_latest.md").read_text(
            encoding="utf-8"), "a3")
        # canonical 优先：C 的旧 ts 删除、canonical 内容原样保留
        self.assertNotIn("C_resolved_20251231000000.md", names)
        self.assertEqual((self.resolved / "C_resolved_latest.md").read_text(
            encoding="utf-8"), "canon-latest")
        # 异常件登记不删；子目录不动
        self.assertIn("WEIRD.txt", names)
        self.assertIn("not_a_task.md", names)
        self.assertIn("sub", names)
        self.assertEqual(st["dirs"], ["sub"])
        # 实盘活卡不动
        self.assertEqual((self.hold / "DS-DEV-345.md").read_text(
            encoding="utf-8"), "live-hold")
        # before/after 计数：8 匹配件 → A1+B1+C1 + others2 = 5
        self.assertEqual(st["before"], 8)
        self.assertEqual(st["after"], 5)
        self.assertEqual(len(st["deleted"]), 3)  # a1 a2 c-old（b1 为改名非删除）
        self.assertEqual(len(st["renamed"]), 2)  # a3→canon、b1→canon
        # 首跑写汇总，before/after 留痕可核对
        sp = hc.write_summary(self.resolved, st)
        self.assertTrue(sp.exists())
        self.assertIn("before=8→after=5", sp.read_text(encoding="utf-8"))
        # B3 重跑：文件集不变、零动作、汇总只追加「重跑零动作」
        st2 = hc.run(self.resolved, dry_run=False)
        self.assertEqual(st2["deleted"], [])
        self.assertEqual(st2["renamed"], [])
        hc.write_summary(self.resolved, st2)
        expected_final = sorted(["sub", "WEIRD.txt", "not_a_task.md",
                                 "A_resolved_latest.md", "B_resolved_latest.md",
                                 "C_resolved_latest.md",
                                 "CLEANUP_SUMMARY_2026-12-20.md"])
        self.assertEqual(self._names(), expected_final)
        text = sp.read_text(encoding="utf-8")
        self.assertIn("重跑零动作（幂等）", text)
        self.assertIn("before=8→after=5", text)  # 首跑证据未被覆盖

    def test_t4_dry_run_touches_nothing(self):
        self._build_existing()
        names0 = self._names()
        bodies0 = {p.name: p.read_bytes() for p in self.resolved.iterdir()
                   if p.is_file()}
        st = hc.run(self.resolved, dry_run=True)
        self.assertEqual(self._names(), names0)
        self.assertEqual(
            {p.name: p.read_bytes() for p in self.resolved.iterdir()
             if p.is_file()}, bodies0)
        self.assertEqual(st["before"], 8)  # 计划计数照常给出
        self.assertTrue(st["deleted"])     # 计划里列了动作
        self.assertFalse((self.resolved / "CLEANUP_SUMMARY_2026-12-20.md").exists())

    # ------------- T5 历史变体命名（loose 分组，mtime 判最新） -------------
    def test_t5_loose_variants_merge(self):
        import os
        self.resolved.mkdir(parents=True)
        base = self.resolved
        # D：无 canonical 的变体 3 件（ts 命名不合法）→ 保 mtime 最新
        for name, mtd in [("DS-DEV-305_resolved_20261213T111501ZTPM1345.md", 20),
                          ("DS-DEV-305_stale_pre-PM1345reset.md", 10),
                          ("DS-DEV-305_resolved_20261213T200209PM1347.md", 30)]:
            p = base / name
            p.write_text(name, encoding="utf-8")
            os.utime(p, (1765600000 + mtd * 86400, 1765600000 + mtd * 86400))
        # E：变体单件且已有 canonical → canonical 优先，变体删
        (base / "DS-DE-291_resolved_latest.md").write_text("canon", encoding="utf-8")
        p = base / "DS-DE-291.md"
        p.write_text("bare-odd", encoding="utf-8")
        os.utime(p, (1765900000, 1765900000))  # 即便 mtime 更新也让位 canonical
        # F：变体单件无 canonical → 保 1 改名为 canonical
        (base / "DS-DE-244_expwin-20261210_2230.md").write_text("f1",
                                                                encoding="utf-8")
        st = hc.run(base, dry_run=False)
        names = self._names()
        self.assertEqual(sorted(names), sorted([
            "DS-DEV-305_resolved_latest.md", "DS-DE-291_resolved_latest.md",
            "DS-DE-244_resolved_latest.md"]))
        self.assertEqual((base / "DS-DEV-305_resolved_latest.md").read_text(
            encoding="utf-8"), "DS-DEV-305_resolved_20261213T200209PM1347.md")
        self.assertEqual((base / "DS-DE-291_resolved_latest.md").read_text(
            encoding="utf-8"), "canon")  # canonical 未被变体覆盖
        self.assertEqual(len(st["deleted"]), 3)  # 305 旧两件 + 291 变体一件
        self.assertEqual(len(st["renamed"]), 2)  # 305 最新 + 244 expwin
        # 幂等复跑
        st2 = hc.run(base, dry_run=False)
        self.assertEqual(st2["deleted"], [])
        self.assertEqual(st2["renamed"], [])


if __name__ == "__main__":
    unittest.main()
