#!/usr/bin/env python3
"""orchestrator/v1 · test_done_guard.py —— DS-DEV-052 单测：DONE 禁写 + 校验矩阵 + 收取流

运行：cd orchestrator/v1 && python3 -m unittest -v test_done_guard
夹具单号 DS-DE-0521：带前导零 4 位段，仅骨架局部测试用，不与真实单号登记冲突（台账无此号）。
测试中「写 DONE」一律用 pathlib 直写（模拟执行方会话）——**不走 v1_write**，
以证明骨架唯一写入口天然拒绝 DONE_*（对照组）。用毕自清。
"""
from __future__ import annotations

import os
import shutil
import time
import unittest
from pathlib import Path

import safeio
import v1bridge
from safeio import V1_ROOT, SafeWriteError

TID = "DS-DE-0521"


def mk_task(stage: str = "dev", with_pending: bool = True) -> dict:
    t = {"task_id": TID, "index_row": 9999, "role": "DE", "state": stage,
         "pending_at": {stage: time.time() - 60} if with_pending else {}}
    return t


def write_done_as_executor(role_dir: str, fm_role: str, fm_task: str = TID,
                           mtime: float | None = None) -> Path:
    p = V1_ROOT / "sessions" / role_dir / f"DONE_{TID}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntask_id: {fm_task}\nrole: {fm_role}\nsession: sess_test\n---\n\n"
                 f"# 执行回执（测试模拟执行方落盘）\n", encoding="utf-8")
    if mtime:
        os.utime(p, (mtime, mtime))
    return p


class TestDoneWriteBan(unittest.TestCase):
    """§一.1/C1：骨架写 DONE 的代码路径=0（safeio 机械拒绝，含 v1 内部路径）。"""

    def test_v1_write_refuses_done_name(self):
        with self.assertRaises(SafeWriteError):
            safeio.v1_write("sessions/dev/DONE_X.md", "x")

    def test_guard_refuses_done_even_outside_v1(self):
        with self.assertRaises(SafeWriteError):
            safeio.guard_write(Path("/tmp/DONE_anything.md"))

    def test_pending_is_allowed(self):
        p = safeio.guard_write(V1_ROOT / "sessions" / "dev" / "PENDING_X.md")
        self.assertEqual(p.name, "PENDING_X.md")


class TestValidate(unittest.TestCase):
    """§一.2 校验矩阵：存在/单号/角色自证/mtime。"""

    def setUp(self):
        self.created: list[Path] = []

    def tearDown(self):
        for p in self.created:
            p.unlink(missing_ok=True)

    def test_good(self):
        p = write_done_as_executor("de", "de")
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertTrue(ok, reasons)

    def test_bad_fm_role(self):
        p = write_done_as_executor("de", "pm")
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("署名角色段" in r for r in reasons))

    def test_bad_dir_role(self):
        p = write_done_as_executor("test", "test")  # 错投目录（期望 dev）
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("角色自证" in r for r in reasons))

    def test_bad_task_id(self):
        p = write_done_as_executor("de", "de", fm_task="DS-DE-9999")
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("task_id" in r for r in reasons))

    def test_no_pending_record_rejected(self):
        p = write_done_as_executor("de", "de")
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(with_pending=False), p, "dev", None)
        self.assertFalse(ok)
        self.assertTrue(any("无 PENDING" in r for r in reasons))

    def test_early_mtime_rejected(self):
        p = write_done_as_executor("de", "de", mtime=time.time() - 3600)
        self.created.append(p)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("mtime 早于" in r for r in reasons))


class TestCollectFlow(unittest.TestCase):
    """§一.4：拒收不补写；收取成功只移动不生成。"""

    def setUp(self):
        self.state_dir = V1_ROOT / "state"
        self.backup = self.state_dir / "_ut_backup_0521"
        if self.backup.exists():
            shutil.rmtree(self.backup)
        self.snapshot_paths = [
            V1_ROOT / "sessions", V1_ROOT / "tasks" / "rejected",
            self.state_dir / "receipts", self.state_dir / "done_inbox",
            self.state_dir / f"rejected_{TID}.json",
        ]

    def tearDown(self):
        for p in self.snapshot_paths:
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
        if self.backup.exists():
            shutil.rmtree(self.backup)

    def test_rejected_keeps_skeleton_clean_of_writes(self):
        p = write_done_as_executor("de", "pm")  # 错署名
        task = mk_task()
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "rejected")
        self.assertFalse(p.exists(), "拒收后原 DONE 应被移走（只移动，不重写内容）")
        self.assertFalse((self.state_dir / "done_inbox" / f"{TID}.json").exists(),
                         "拒收绝不产生收取记录")
        rej = V1_ROOT / "tasks" / "rejected"
        self.assertTrue(any(rej.glob(f"DONE_{TID}*")))

    def test_accepted_moves_only(self):
        p = write_done_as_executor("de", "de")
        task = mk_task()
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "accepted")
        self.assertFalse(p.exists(), "收取 = 归档移动，原位置不留骨架重写的副本")
        # DS-DEV-054 E6：done_inbox 键改 (单号,阶段) 二元组——同单 dev/test 可并存
        rec = self.state_dir / "done_inbox" / f"{TID}__dev.json"
        self.assertTrue(rec.exists())

    def test_two_stage_keys_coexist(self):
        """E6：双阶段回执键并存不覆盖（dev 已收后再收 test，旧键不被顶掉）。"""
        t = mk_task("dev")
        p1 = write_done_as_executor("de", "de")  # dev 阶段执行方=de
        v1, _ = v1bridge.collect(t)
        self.assertEqual(v1, "accepted")
        t2 = mk_task("test")
        p2 = write_done_as_executor("qa", "qa")  # test 阶段执行方=qa
        v2, _ = v1bridge.collect(t2)
        self.assertEqual(v2, "accepted")
        inbox = self.state_dir / "done_inbox"
        self.assertTrue((inbox / f"{TID}__dev.json").exists())
        self.assertTrue((inbox / f"{TID}__test.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
