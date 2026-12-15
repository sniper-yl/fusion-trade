#!/usr/bin/env python3
"""orchestrator/v1 · test_drift_hold_zombie_DSDEV331.py —— DS-DEV-331 漂移 hold 僵尸化根因修复

Bug（派单 §一）：cmd_advance 三读通过（res["ok"]=True）后，若任务不在 STAGE_ROLES / 闸门态，
代码落入 continue 之后的逻辑，既不调用 move_task（内部 resolve_hold），也不调用 write_hold
（自动清旧 hold）。上一轮创建的 drift hold 因此永远滞留在 HOLD/ 目录，形成"僵尸 hold"——
每轮 advance 重复扫描、重复投递，且 hold 清单永远无法清零。

修复（orchestrator.py L337）：three_check 通过后显式调用 resolve_hold(tid)。

覆盖（派单 §三-A 正向门槛 + §三-B 反例 N1~N3 + §三-D E2 双轮循环）：
  E1 三读通过 + 预置 drift hold → advance 后 hold 被清（N2：三读一致时必须清理）
  E2 三读通过 + 无 hold → _resolved 无残留（幂等；N1：推进链不破坏）
  E3 三读通过 + STAGE_ROLES（dev）卡 → 修复行先清残留 hold 再进阶段处理（N2）
  E4 三读不通过 + 预置 drift hold → hold 留存（drift 机制正常，不误清）
  E5 done 终态卡（永不触发 move_task/write_hold）+ 预置 drift hold → 仅修复行能清
     （派单 §一/§三-A 点名的 done 状态卡片场景）
  E6 派单 §三-D 双轮循环：第一轮三读不一致（cmd_advance 自写 drift hold）→ 第二轮
     三读一致 → hold 从 hold/ 移入 _resolved/ 且无重复实例（N3）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_drift_hold_zombie_DSDEV331
"""
from __future__ import annotations

import argparse
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import orchestrator
import safeio
import v1bridge

INDEX_TMPL = """# 索引

## 系统线

| # | 单号 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（样例） | **{word}** | {note} |
"""

LEDGER_TMPL = """# 台账

## 回合 DEV-9901 · 2026-12-15 · {tid} {ledger_word}
"""


class DriftHoldZombieSandbox(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_dz331_")
        root = Path(self._tmp.name)
        self.root = root
        for d in ("tasks/inbox", "tasks/check", "tasks/dev", "tasks/pm-review",
                  "tasks/test", "tasks/test-review", "tasks/done", "tasks/archive",
                  "state/hold", "state/todo", "state/done_inbox", "state/receipts",
                  "sessions/qa", "sessions/dev", "sessions/pm", "flow"):
            (root / d).mkdir(parents=True, exist_ok=True)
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
            mock.patch.object(v1bridge, "SESSIONS", root / "sessions"),
            mock.patch.object(v1bridge, "STATE", root / "state"),
            mock.patch.object(v1bridge, "TASKS", root / "tasks"),
            mock.patch.object(v1bridge, "V1_ROOT", root),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    def make_card(self, tid="DS-DEV-931", row=93101, word="执行中",
                  state="pm-review", pm_step="accept", ledger_word="执行中", role="DEV",
                  note="样例"):
        self.index.write_text(INDEX_TMPL.format(row=row, tid=tid, word=word, note=note),
                              encoding="utf-8")
        (self.root / "ledger.md").write_text(
            LEDGER_TMPL.format(tid=tid, ledger_word=ledger_word), encoding="utf-8")
        card = {"task_id": tid, "index_row": row, "role": role, "line": "DS",
                "title": "样例单", "state": state, "pm_step": pm_step,
                "created_at": "2026-12-15T00:00:00Z", "history": [], "pending_at": {},
                "index_override": str(self.index), "flow_override": str(self.flow),
                "ledger_override": str(self.root / "ledger.md")}
        (self.root / "tasks" / state / f"{tid}.json").write_text(
            json.dumps(card, ensure_ascii=False), encoding="utf-8")
        return card

    def write_drift_hold(self, tid="DS-DEV-931"):
        """在 HOLD/ 目录预置一张 drift hold 文件（模拟上一轮漂移检测残留）。"""
        hold_path = self.root / "state" / "hold" / f"{tid}.md"
        hold_path.write_text(
            f"# HOLD：{tid}（样例 drift hold，模拟上一轮残留）\n"
            f"｜类型：drift\n", encoding="utf-8")


class TestE1DriftHoldResolvedAfterThreeCheckPass(DriftHoldZombieSandbox):
    """E1：三读通过 + 预置 drift hold → advance 后 hold 应被 resolve（移入 _resolved）。"""

    def test_hold_moved_to_resolved_after_advance(self):
        tid = "DS-DEV-931"
        # inbox + 暂缓：三读通过、不触发 index sync / move_task / write_hold
        # → 唯一清 hold 路径就是本次修复新增的 resolve_hold(tid)
        self.make_card(tid=tid, word="暂缓", state="inbox", ledger_word="暂缓")
        self.write_drift_hold(tid=tid)

        rc = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc, 0, "三读通过且无新 hold → exit 0")

        hold_path = self.root / "state" / "hold" / f"{tid}.md"
        resolved_dir = self.root / "state" / "hold" / "_resolved"
        self.assertFalse(hold_path.exists(), "hold 文件应被 resolve 移除")
        self.assertTrue(resolved_dir.is_dir())
        resolved_files = list(resolved_dir.glob("*.md"))
        self.assertTrue(any(f.stem.startswith(tid) for f in resolved_files),
                        f"_resolved 中应有 {tid} 的 resolve 记录")


class TestE2NoHoldResidueAfterAdvance(DriftHoldZombieSandbox):
    """E2：三读通过 + 无 hold → advance 后 _resolved 不应有残留（幂等）。"""

    def test_no_hold_no_residue(self):
        tid = "DS-DEV-932"
        self.make_card(tid=tid, state="dev", ledger_word="执行中")

        rc = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc, 0)

        resolved_dir = self.root / "state" / "hold" / "_resolved"
        self.assertEqual(len(list(resolved_dir.glob("*.md"))), 0,
                         "无 hold 时 _resolved 不应有残留")


class TestE3StageRoleClearsHold(DriftHoldZombieSandbox):
    """E3：三读通过 + STAGE_ROLES（dev）卡 → 修复行（L337）先清残留 hold，再进阶段处理。

    dev 卡 + 索引对齐 + 无 done_inbox：首轮 advance 走 ensure_pending 投 PENDING，
    既不 move_task 也不写新 hold——若无修复行，预置 drift hold 将原样残留。
    """

    def test_stage_role_clears_hold(self):
        tid = "DS-DEV-933"
        self.make_card(tid=tid, state="dev", ledger_word="执行中")
        self.write_drift_hold(tid=tid)

        rc = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc, 0)

        resolved_dir = self.root / "state" / "hold" / "_resolved"
        self.assertTrue(any(f.stem.startswith(tid) for f in resolved_dir.glob("*.md")),
                        "三读通过后残留 drift hold 应被修复行清入 _resolved")


class TestE4ThreeCheckFailKeepsHold(DriftHoldZombieSandbox):
    """E4：三读不通过 + 预置 drift hold → advance 后 hold 应留存（非僵尸化，由 drift hold 机制保证）。"""

    def test_drift_hold_persists_when_three_check_fails(self):
        tid = "DS-DEV-934"
        self.make_card(tid=tid, state="pm-review", ledger_word="待复核")
        self.write_drift_hold(tid=tid)

        rc = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc, 3, "三读不通过 → exit 3（HOLD 汇总）")

        hold_path = self.root / "state" / "hold" / f"{tid}.md"
        self.assertTrue(hold_path.exists(),
                        "三读不通过时 hold 应留存（drift hold 机制正常）")


class TestE5DoneCardClearsHold(DriftHoldZombieSandbox):
    """E5：done 终态卡 + 预置 drift hold → 仅修复行能清（派单 §一/§三-A 点名场景）。

    done 卡 cur==tgt 永不触发 move_task，也不进 STAGE_ROLES / 闸门态——
    派单 §二「本单漏洞」正落在此处；只有三读通过后的显式 resolve_hold(tid) 能清。
    """

    def test_done_card_resolves_preexisting_hold(self):
        tid = "DS-DEV-935"
        # done+结案（level 5）：三读要求流转区有交付件；备注命中「不派 R11」
        # → 复核报告要求按 05 §四 免复核口径降为二读（缺报告仅警告，不停单）
        self.make_card(tid=tid, word="结案", state="done", ledger_word="结案",
                       note="样例 · 不派 R11")
        (self.flow / f"交付-{tid}-样例交付.md").write_text(
            f"# 交付-{tid}-样例交付\n\nE5 夹具交付件。\n", encoding="utf-8")
        self.write_drift_hold(tid=tid)

        rc = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc, 0, "三读通过且无新 hold → exit 0")

        hold_path = self.root / "state" / "hold" / f"{tid}.md"
        resolved_dir = self.root / "state" / "hold" / "_resolved"
        self.assertFalse(hold_path.exists(), "done 卡三读通过后 drift hold 应被清除")
        self.assertEqual(
            len([f for f in resolved_dir.glob("*.md") if f.stem.startswith(tid)]), 1,
            "_resolved 恰好一条本次 resolve 记录（N3 无重复实例）")


class TestE6HoldWrittenThenResolvedCycle(DriftHoldZombieSandbox):
    """E6：派单 §三-D 双轮循环——hold 自写自清（write_hold → 三读一致 → resolve_hold）。

    第一轮：索引结案(5) ≠ 台账已派发(1) → 三读不一致，cmd_advance 自写 drift hold。
    第二轮：台账证据级改回结案 → 三读一致 → 修复行把 hold 从 hold/ 移入 _resolved/。
    """

    def test_hold_written_round1_resolved_round2(self):
        tid = "DS-DEV-936"
        self.make_card(tid=tid, word="结案", state="done", ledger_word="已派发",
                       note="样例 · 不派 R11")
        (self.flow / f"交付-{tid}-样例交付.md").write_text(
            f"# 交付-{tid}-样例交付\n\nE6 夹具交付件。\n", encoding="utf-8")

        # ── 第一轮：三读不一致 → cmd_advance 自写 drift hold ──
        rc1 = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc1, 3, "第一轮三读不一致 → exit 3（HOLD 汇总）")
        hold_path = self.root / "state" / "hold" / f"{tid}.md"
        self.assertTrue(hold_path.exists(), "第一轮应产生 drift hold")

        # ── 第二轮：台账证据级与索引对齐 → 三读一致 → 修复行清 hold ──
        (self.root / "ledger.md").write_text(
            LEDGER_TMPL.format(tid=tid, ledger_word="结案"), encoding="utf-8")
        rc2 = orchestrator.cmd_advance(argparse.Namespace(only=tid))
        self.assertEqual(rc2, 0, "第二轮三读一致且无新 hold → exit 0")
        self.assertFalse(hold_path.exists(), "hold/ 中不应再有残留")
        resolved_dir = self.root / "state" / "hold" / "_resolved"
        self.assertEqual(
            len([f for f in resolved_dir.glob("*.md") if f.stem.startswith(tid)]), 1,
            "_resolved 恰好一条 resolve 记录（N3 无重复旧实例）")


if __name__ == "__main__":
    unittest.main()