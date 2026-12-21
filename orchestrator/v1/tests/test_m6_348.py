#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_m6_348.py —— DS-DEV-348 并发写入者归因回归单测

锁定派单 §三 B2/B3（不放宽 `_external_hb`、不加 E4 第三态）：

  T0(B2 对照) 干净沙箱副本 → rc=0（13/13），证明沙箱 harness 本身不误报；
  T1(B2)      沙箱副本注入「drill 自身写 虚拟团队/流转/ 新文件」缺陷（monkeypatch
              生产代码，禁改生产文件）→ E4 必须 FAIL，且断言窗口点名泄漏路径；
              同时并发写「虚拟团队/流转/<随机>.md」+ 05-台账.md，E4 仍 FAIL
              （外部写入者不得成为豁免理由）；
  T2(B2 对照) 仅外部写入者（无 drill 泄漏）→ E4 同样 FAIL，证明白名单零放宽；
  T3(B3)      归因 harness 语义：持续外部写入者 → 重跑 ≤3 用尽仍 FAIL 且打印
              全量指纹；瞬时外部写入者 → 标记「第 N 次重跑通过」（非静默 PASS）；
              非 E4 失败 → 不重跑（不掩盖真缺陷）。

运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_m6_348.py -q
"""
from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent   # orchestrator/v1
REPO_ROOT = BASE.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # 直载同目录测试模块

from drill import m6_e2e_drill as drill  # noqa: E402
from test_m6_e2e_drill import (  # noqa: E402
    NOW, e4_fingerprint, failed_gates, gate_window, run_with_attribution)

LEAK_NAME = "m6_348_drill_leak.md"


def _sandbox_trees(root: Path) -> None:
    """E4 对拍的四棵树 + 05-台账.md + git 仓库（_e4_changed 需要）。"""
    for sub in ("虚拟团队/流转", "orchestrator/v1/state",
                "orchestrator/v1/tasks", "orchestrator/v1/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "虚拟团队" / "05-台账.md").write_text("# 沙箱台账\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)


class SandboxLeakTest(unittest.TestCase):
    """B2：沙箱副本注入 drill 自身写 虚拟团队/流转/ 缺陷 → E4 必须 FAIL。"""

    def setUp(self) -> None:
        self._saved_authority = dict(drill.three_read.AUTHORITY)
        self._saved_tempdir = tempfile.tempdir
        self._saved_repo_root = drill.REPO_ROOT
        self._tmp = tempfile.mkdtemp(prefix="dsdev348-test-")
        self.sandbox = Path(tempfile.mkdtemp(prefix="dsdev348-sandbox-"))
        _sandbox_trees(self.sandbox)
        drill.REPO_ROOT = self.sandbox

    def tearDown(self) -> None:
        drill.REPO_ROOT = self._saved_repo_root
        drill.three_read.AUTHORITY.clear()
        drill.three_read.AUTHORITY.update(self._saved_authority)
        tempfile.tempdir = self._saved_tempdir
        shutil.rmtree(self._tmp, ignore_errors=True)
        shutil.rmtree(self.sandbox, ignore_errors=True)

    def _run_sandbox(self, inject_leak: bool, concurrent: bool):
        orig_run = drill.Drill.run
        stop = threading.Event()

        def leaking_run(d, *a, **kw):
            res = orig_run(d, *a, **kw)
            if inject_leak:
                leak = drill.REPO_ROOT / "虚拟团队" / "流转" / LEAK_NAME
                leak.write_text("drill self-write leak (DS-DEV-348 B2)",
                                encoding="utf-8")
            return res

        def churn():
            # 持续写入：部分落在 enter() 前后快照之间 → E4 必报（外部写入者）
            while not stop.is_set():
                f = (drill.REPO_ROOT / "虚拟团队" / "流转" /
                     f"m6_348_concurrent_{uuid.uuid4().hex[:8]}.md")
                try:
                    f.write_text("external writer", encoding="utf-8")
                    with open(drill.REPO_ROOT / "虚拟团队" / "05-台账.md", "a",
                              encoding="utf-8") as fh:
                        fh.write("x")
                except OSError:
                    return
                time.sleep(0.02)

        argv = ["m6_e2e_drill.py", "--mode", "fs_queue", "--keep", "--repeat", "3",
                "--root", self._tmp, "--now", NOW]
        buf = io.StringIO()
        t = None
        with mock.patch.object(drill.Drill, "run", leaking_run), \
             mock.patch.object(sys, "argv", argv), \
             mock.patch.dict(drill.three_read.AUTHORITY, clear=False), \
             contextlib.redirect_stdout(buf):
            if concurrent:
                t = threading.Thread(target=churn, daemon=True)
                t.start()
                time.sleep(0.05)
            try:
                rc = drill.main()
            finally:
                stop.set()
                if t:
                    t.join(timeout=5)
        return rc, buf.getvalue()

    def test_t0_clean_sandbox_passes(self):
        """B2 对照：无泄漏、无并发写入 → rc=0（沙箱 harness 不误报）。"""
        rc, out = self._run_sandbox(inject_leak=False, concurrent=False)
        self.assertEqual(rc, 0, gate_window(out))
        self.assertEqual(failed_gates(out), [], gate_window(out))

    def test_t1_drill_leak_fails_with_concurrent_writer(self):
        """B2：drill 自身泄漏 + 并发外部写入者 → E4 必须 FAIL 且点名泄漏路径。"""
        rc, out = self._run_sandbox(inject_leak=True, concurrent=True)
        self.assertEqual(rc, 1, gate_window(out))
        self.assertEqual(failed_gates(out), ["E4"], gate_window(out))
        self.assertIn(LEAK_NAME, out,
                      "E4 失败证据须点名 drill 自身泄漏路径")
        self.assertNotEqual(e4_fingerprint(out), [],
                            "E4 失败须给出全量指纹（供 B3 归因）")

    def test_t2_external_writer_alone_fails(self):
        """B2 对照：仅外部写入者（无 drill 泄漏）→ E4 同样 FAIL（白名单零放宽）。"""
        rc, out = self._run_sandbox(inject_leak=False, concurrent=True)
        self.assertEqual(rc, 1, gate_window(out))
        self.assertEqual(failed_gates(out), ["E4"], gate_window(out))
        self.assertNotEqual(e4_fingerprint(out), [])


class AttributionHarnessTest(unittest.TestCase):
    """B3：归因 harness 语义（重跑 ≤3 / 可判定标记 / 不掩盖真缺陷）。"""

    @staticmethod
    def _runner(outcomes):
        seq = list(outcomes)
        calls: list[int] = []

        def run_once():
            calls.append(1)
            return seq.pop(0)

        return run_once, calls

    @staticmethod
    def _e4_fail_out(path: str = "虚拟团队/05-台账.md") -> str:
        detail = (f"实盘文件内容变化：新增/删除=['{path}'] 哈希变化=[]"
                  f"｜全量指纹(DS-DEV-348 只读诊断，不参与判定)："
                  f"changed=['{path}'] hash_changed=[]")
        return (f"----- 验收门 -----\n"
                f"  E4 状态隔离                  FAIL    {detail}\n"
                f"----- 结论 -----\n  FAIL（12/13 门通过）\n")

    @staticmethod
    def _pass_out() -> str:
        return ("----- 验收门 -----\n"
                "  E4 状态隔离                  PASS    沙箱子目录 sha256 逐文件一致\n"
                "----- 结论 -----\n  PASS（13/13 门通过）\n")

    def test_t3_persistent_e4_fail_exhausts_and_prints_fingerprint(self):
        """持续外部写入者：重跑上限固定 3，用尽仍 FAIL 且打印全量指纹。"""
        out = self._e4_fail_out()
        run_once, calls = self._runner([(1, out)] * 10)
        rc, res = run_with_attribution(run_once, max_retry=3)
        self.assertEqual(rc, 1)
        self.assertEqual(len(calls), 3, "重跑上限须固定 ≤3")
        self.assertIn("重跑 3 次用尽仍 FAIL", res)
        self.assertIn("虚拟团队/05-台账.md", res, "须打印外部写入者指纹")
        self.assertNotIn("环境无效-外部写入者命中", res)

    def test_t3_transient_e4_fail_marks_environment_invalid(self):
        """瞬时外部写入者：第 2 次重跑通过 → 标记环境无效，非静默 PASS。"""
        run_once, calls = self._runner([(1, self._e4_fail_out()), (0, self._pass_out())])
        rc, res = run_with_attribution(run_once)
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 2)
        self.assertIn("环境无效-外部写入者命中", res)
        self.assertIn("第 2 次重跑通过", res)

    def test_t3_non_e4_failure_not_retried(self):
        """非 E4 失败立即返回（不重跑、不掩盖真缺陷）。"""
        out = ("----- 验收门 -----\n"
               "  E7 回归                      FAIL    构造失败取证文本\n"
               "----- 结论 -----\n  FAIL（12/13 门通过）\n")
        run_once, calls = self._runner([(1, out)] * 5)
        rc, res = run_with_attribution(run_once)
        self.assertEqual(rc, 1)
        self.assertEqual(len(calls), 1, "非 E4 失败不得重跑")
        self.assertNotIn("重跑", res)


if __name__ == "__main__":
    unittest.main()
