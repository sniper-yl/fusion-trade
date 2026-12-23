#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_080_isolation_guard.py —— DS-DEV-080 J5 隔离护栏

作用：把「测试绝不可删实盘状态」做成机器判据。
  G1 沙箱根 ≠ 实盘 V1_ROOT（隔离目标正确）；
  G2 复现修复前 tearDown 语义：对「V1_ROOT 子路径」rmtree 会删除其下回执（证明删除动作真实存在）；
  G3 在沙箱内跑一次 collect（含移动/归档/写 done_inbox），实盘 receipts / done_inbox 的
     文件名集合与 md5 逐份不变——即 J1/J2/J3 的机械化自证。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_080_isolation_guard
"""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import safeio
import three_read
import v1bridge

REAL_V1 = Path(__file__).resolve().parent.parent  # orchestrator/v1


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def _seed(root: Path) -> None:
    for sub in ("sessions/de", "state/receipts", "state/done_inbox",
                "tasks/rejected"):
        (root / sub).mkdir(parents=True, exist_ok=True)


def _snapshot(dirs: list[Path]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for d in dirs:
        if d.is_dir():
            out[str(d)] = {p.name: _md5(p) for p in sorted(d.glob("*")) if p.is_file()}
    return out


class TestIsolationGuard(unittest.TestCase):
    def test_g1_sandbox_root_is_never_real_v1(self):
        root = Path(tempfile.mkdtemp(prefix="v1ut_iso_"))
        try:
            _seed(root)
            self.assertNotEqual(root.resolve(), REAL_V1.resolve())
            self.assertNotIn(REAL_V1.resolve(), root.resolve().parents)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_g2_old_teardown_semantics_would_delete_receipts(self):
        """修复前 tearDown 直接 rmtree(V1_ROOT 子路径)：证明该删除动作真实存在。"""
        root = Path(tempfile.mkdtemp(prefix="v1ut_old_"))
        try:
            _seed(root)
            sentinel = root / "state" / "receipts" / "DONE_X.md"
            sentinel.write_text("x", encoding="utf-8")
            snapshot = [root / "sessions", root / "tasks" / "rejected",
                        root / "state" / "receipts", root / "state" / "done_inbox"]
            for p in snapshot:
                if p.is_dir():
                    shutil.rmtree(p)
                elif p.exists():
                    p.unlink()
            self.assertFalse(sentinel.exists(), "旧清理语义必然删除其根下回执")
            self.assertFalse((root / "sessions").exists())
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_g3_sandbox_collect_leaves_real_state_intact(self):
        targets = [REAL_V1 / "state" / "receipts", REAL_V1 / "state" / "done_inbox"]
        before = _snapshot(targets)
        root = Path(tempfile.mkdtemp(prefix="v1ut_iso2_"))
        _seed(root)
        patches = [
            mock.patch.object(safeio, "V1_ROOT", root),
            mock.patch.object(v1bridge, "V1_ROOT", root),
            mock.patch.object(v1bridge, "SESSIONS", root / "sessions"),
            mock.patch.object(v1bridge, "STATE", root / "state"),
            mock.patch.object(v1bridge, "TASKS", root / "tasks"),
            mock.patch.object(three_read, "AUTHORITY", {**three_read.AUTHORITY,
                                                        "flow": root / "虚拟团队" / "流转"}),
        ]
        try:
            for p in patches:
                p.start()
            # D5（C-6）：落盘闸门要求交付件在案且 >200B（沙箱流转区，不触实盘）
            flow = root / "虚拟团队" / "流转"
            flow.mkdir(parents=True, exist_ok=True)
            (flow / "交付-DS-DE-9000-夹具.md").write_text(
                "# 交付：夹具\n\n" + "x" * 400, encoding="utf-8")
            d = safeio.V1_ROOT / "sessions" / "de" / "DONE_DS-DE-9000.md"
            d.write_text("---\ntask_id: DS-DE-9000\nrole: de\n---\n\n# t\n", encoding="utf-8")
            task = {"task_id": "DS-DE-9000", "role": "DE", "state": "dev",
                    "pending_at": {"dev": 0}}
            verdict, _ = v1bridge.collect(task)
            self.assertEqual(verdict, "accepted")
            self.assertTrue((root / "state" / "done_inbox" / "DS-DE-9000__dev.json").exists())
        finally:
            for p in reversed(patches):
                p.stop()
            shutil.rmtree(root, ignore_errors=True)
        after = _snapshot(targets)
        self.assertEqual(before, after, "沙箱 collect 不得改动实盘 receipts/done_inbox")


if __name__ == "__main__":
    unittest.main(verbosity=2)
