#!/usr/bin/env python3
"""orchestrator/v1 · test_done_guard.py —— DS-DEV-052 单测：DONE 禁写 + 校验矩阵 + 收取流

运行：cd orchestrator/v1 && python3 -m unittest -v test_done_guard
夹具单号 DS-DE-0521：带前导零 4 位段，仅骨架局部测试用，不与真实单号登记冲突（台账无此号）。
测试中「写 DONE」一律用 pathlib 直写（模拟执行方会话）——**不走 v1_write**，
以证明骨架唯一写入口天然拒绝 DONE_*（对照组）。用毕自清。

DS-DEV-080 隔离修复：所有会写/删文件系统的用例一律在 `tempfile` 沙箱内运行——
经 monkeypatch 把 `safeio.V1_ROOT` 与 `v1bridge.{V1_ROOT,SESSIONS,STATE,TASKS}` 指向沙箱根，
**绝不再对实盘 `orchestrator/v1/sessions|state|tasks` 做 rmtree / unlink / 覆写**。
生产代码（safeio/v1bridge）语义零改动，仅测试侧注入路径。
"""
from __future__ import annotations

import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import safeio
import v1bridge
from safeio import SafeWriteError

TID = "DS-DE-0521"


def mk_task(stage: str = "dev", with_pending: bool = True) -> dict:
    t = {"task_id": TID, "index_row": 9999, "role": "DE", "state": stage,
         "pending_at": {stage: time.time() - 60} if with_pending else {}}
    return t


def _make_sandbox() -> Path:
    root = Path(tempfile.mkdtemp(prefix="v1ut_done_"))
    for sub in ("sessions", "state", "state/receipts", "state/done_inbox",
                "tasks", "tasks/rejected", "虚拟团队/流转"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


class SandboxCase(unittest.TestCase):
    """把 v1 状态路径整体指向 tempfile 沙箱；tearDown 只删沙箱句柄。

    D5/D7（C-6/C-8）补丁：`three_read.AUTHORITY["flow"]` 与 `orchestrator.FLOW_DIR`
    是模块级常量，一并 rebind 到沙箱流转区，避免收取器在真实流转区找交付件。
    """

    def setUp(self):
        self.sandbox = _make_sandbox()
        import three_read  # 延迟导入，保持本文件既有的模块级导入风格
        auth = dict(three_read.AUTHORITY)
        auth["flow"] = self.sandbox / "虚拟团队" / "流转"
        self._patches = [
            mock.patch.object(safeio, "V1_ROOT", self.sandbox),
            mock.patch.object(v1bridge, "V1_ROOT", self.sandbox),
            mock.patch.object(v1bridge, "SESSIONS", self.sandbox / "sessions"),
            mock.patch.object(v1bridge, "STATE", self.sandbox / "state"),
            mock.patch.object(v1bridge, "TASKS", self.sandbox / "tasks"),
            mock.patch.object(three_read, "AUTHORITY", auth),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        shutil.rmtree(self.sandbox, ignore_errors=True)


def write_artifact(name: str = f"交付-{TID}-测试.md", size: int = 400,
                   root: Path | None = None) -> Path:
    """D5 落盘闸门用：沙箱流转区放一个 >200B 的交付件（默认名带单号）。"""
    base = (root if root is not None else _make_sandbox()) / "虚拟团队" / "流转"
    base.mkdir(parents=True, exist_ok=True)
    p = base / name
    p.write_text("# 交付：夹具\n\n" + "x" * size, encoding="utf-8")
    return p


def write_done_as_executor(role_dir: str, fm_role: str, fm_task: str = TID,
                           mtime: float | None = None) -> Path:
    """在**当前生效的 V1_ROOT（沙箱）**内模拟执行方落盘，绝不写实盘。"""
    p = safeio.V1_ROOT / "sessions" / role_dir / f"DONE_{TID}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntask_id: {fm_task}\nrole: {fm_role}\nsession: sess_test\n---\n\n"
                 f"# 执行回执（测试模拟执行方落盘）\n", encoding="utf-8")
    if mtime:
        os.utime(p, (mtime, mtime))
    return p


class TestDoneWriteBan(SandboxCase):
    """§一.1/C1：骨架写 DONE 的代码路径=0（safeio 机械拒绝，含 v1 内部路径）。
    DS-DEV-327：拒绝路径也会写 violations.jsonl，必须继承 SandboxCase 把
    safeio.V1_ROOT 指向 tempfile 沙箱——真实 state/violations.jsonl 零写入。"""

    def test_v1_write_refuses_done_name(self):
        with self.assertRaises(SafeWriteError):
            safeio.v1_write("sessions/dev/DONE_X.md", "x")

    def test_guard_refuses_done_even_outside_v1(self):
        with self.assertRaises(SafeWriteError):
            safeio.guard_write(Path("/tmp/DONE_anything.md"))

    def test_pending_is_allowed(self):
        p = safeio.guard_write(safeio.V1_ROOT / "sessions" / "dev" / "PENDING_X.md")
        self.assertEqual(p.name, "PENDING_X.md")


class TestValidate(SandboxCase):
    """§一.2 校验矩阵：存在/单号/角色自证/mtime。全部在沙箱落盘。"""

    def test_good(self):
        p = write_done_as_executor("de", "de")
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertTrue(ok, reasons)

    def test_bad_fm_role(self):
        p = write_done_as_executor("de", "pm")
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("署名角色段" in r for r in reasons))

    def test_bad_dir_role(self):
        p = write_done_as_executor("test", "test")  # 错投目录（期望 dev）
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("角色自证" in r for r in reasons))

    def test_bad_task_id(self):
        p = write_done_as_executor("de", "de", fm_task="DS-DE-9999")
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("task_id" in r for r in reasons))

    def test_no_pending_record_rejected(self):
        p = write_done_as_executor("de", "de")
        ok, reasons, _ = v1bridge.validate(mk_task(with_pending=False), p, "dev", None)
        self.assertFalse(ok)
        self.assertTrue(any("无 PENDING" in r for r in reasons))

    def test_early_mtime_rejected(self):
        p = write_done_as_executor("de", "de", mtime=time.time() - 3600)
        ok, reasons, _ = v1bridge.validate(mk_task(), p, "dev", time.time() - 60)
        self.assertFalse(ok)
        self.assertTrue(any("mtime 早于" in r for r in reasons))


class TestCollectFlow(SandboxCase):
    """§一.4：拒收不补写；收取成功只移动不生成。全部在沙箱内。"""

    def test_rejected_keeps_skeleton_clean_of_writes(self):
        p = write_done_as_executor("de", "pm")  # 错署名
        task = mk_task()
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "rejected")
        self.assertFalse(p.exists(), "拒收后原 DONE 应被移走（只移动，不重写内容）")
        self.assertFalse((self.sandbox / "state" / "done_inbox" / f"{TID}.json").exists(),
                         "拒收绝不产生收取记录")
        rej = self.sandbox / "tasks" / "rejected"
        self.assertTrue(any(rej.glob(f"DONE_{TID}*")))

    def test_accepted_moves_only(self):
        write_artifact(root=self.sandbox)  # D5：交付件在案且 >200B
        p = write_done_as_executor("de", "de")
        task = mk_task()
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "accepted")
        self.assertFalse(p.exists(), "收取 = 归档移动，原位置不留骨架重写的副本")
        # DS-DEV-054 E6：done_inbox 键改 (单号,阶段) 二元组——同单 dev/test 可并存
        rec = self.sandbox / "state" / "done_inbox" / f"{TID}__dev.json"
        self.assertTrue(rec.exists())

    def test_two_stage_keys_coexist(self):
        """E6：双阶段回执键并存不覆盖（dev 已收后再收 test，旧键不被顶掉）。"""
        t = mk_task("dev")
        write_artifact(root=self.sandbox)  # D5：交付件在案且 >200B
        write_done_as_executor("de", "de")  # dev 阶段执行方=de
        v1, _ = v1bridge.collect(t)
        self.assertEqual(v1, "accepted")
        t2 = mk_task("test")
        write_done_as_executor("qa", "qa")  # test 阶段执行方=qa
        v2, _ = v1bridge.collect(t2)
        self.assertEqual(v2, "accepted")
        inbox = self.sandbox / "state" / "done_inbox"
        self.assertTrue((inbox / f"{TID}__dev.json").exists())
        self.assertTrue((inbox / f"{TID}__test.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
