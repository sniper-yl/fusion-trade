#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_m6_e2e_drill.py —— DS-DEV-326 诊断打印回归测试

覆盖派单 §三-A E1/E2/E5 与 §三-B R1/R2：
  test_explode_keep_diagnostic_no_keyerror : --keep --mode explode 复跑 rc=0，
      诊断打印含 skipped 记录（channel=None）且不抛 KeyError（R1/E1）
  test_diagnostic_missing_fields_tolerated: 注入 invalid_hold skipped（无 task_id/
      stage）+ 缺 channel + 全字段齐全三类记录，--keep 下诊断打印三类缺失全覆盖不抛
      KeyError（R2/E2）
  两测试均直接调用 main()（此前无测试覆盖 main()），并在 tearDown 恢复被演练
  进程内改写的全局量（three_read.AUTHORITY / tempfile.tempdir / sys.argv），
  沙箱落在 tmp 子目录且不触碰真实 orchestrator/v1/state。

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_m6_e2e_drill
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent   # orchestrator/v1
REPO_ROOT = BASE.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BASE))

from drill import m6_e2e_drill as drill  # noqa: E402

NOW = "2026-12-14T09:00:00Z"


class M6DiagnosticKeepTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="dsdev326-test-")
        self._saved_authority = dict(drill.three_read.AUTHORITY)
        self._saved_tempdir = tempfile.tempdir

    def tearDown(self) -> None:
        drill.three_read.AUTHORITY.clear()
        drill.three_read.AUTHORITY.update(self._saved_authority)
        tempfile.tempdir = self._saved_tempdir

    def _run(self, mode: str, inject: list[dict] | None = None):
        """在进程内跑一次 main()，捕获 stdout；可选在诊断打印前注入 skipped 记录。"""
        run_patch = contextlib.nullcontext()
        if inject is not None:
            orig_run = drill.Drill.run
            injected = {"done": False}

            def run_and_inject(d, *a, **kw):
                res = orig_run(d, *a, **kw)
                if not injected["done"]:
                    injected["done"] = True
                    p = d.root / "state" / "wakeup.jsonl"
                    with p.open("a", encoding="utf-8") as f:
                        for rec in inject:
                            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                return res

            run_patch = mock.patch.object(drill.Drill, "run", run_and_inject)

        argv = ["m6_e2e_drill.py", "--mode", mode, "--keep", "--repeat", "3",
                "--root", self._tmp, "--now", NOW]
        buf = io.StringIO()
        with run_patch, mock.patch.object(sys, "argv", argv), \
             mock.patch.dict(drill.three_read.AUTHORITY, clear=False), \
             contextlib.redirect_stdout(buf):
            rc = drill.main()
        return rc, buf.getvalue()

    @staticmethod
    def _diag_line(out: str) -> str:
        for line in out.splitlines():
            if "wakeup.jsonl delivered=" in line:
                return line
        return ""

    def test_explode_keep_diagnostic_no_keyerror(self):
        rc, out = self._run("explode")
        self.assertEqual(rc, 0, out[-800:])
        line = self._diag_line(out)
        self.assertTrue(line, "诊断打印缺失 wakeup.jsonl 行")
        self.assertNotIn("Traceback", out)
        # 诊断打印对缺失 channel 字段须以 None 安全呈现（修复前在此抛 KeyError）。
        # explode 模式下若 ExplodingAdapter 异常被捕获后 fs_queue 兜底成功，wakeup.jsonl
        #   只有 delivered(ch=fs_queue) 记录、无 skipped → 无 None 属合法输出；
        #   若出现无 channel 的 skipped，则必须显示为 None 而非 KeyError。
        if "skipped" in line:
            self.assertIn("None", line, f"skipped 记录缺 channel 应以 None 呈现：{line}")

    def test_diagnostic_missing_fields_tolerated(self):
        crafted = [
            {"event": "skipped", "why": "invalid_hold"},  # task_id/stage/channel 全缺
            {"event": "skipped", "why": "backoff", "task_id": "T-BO",
             "stage": "check"},                            # 仅缺 channel
            {"event": "skipped", "why": "drift", "task_id": "T-DR",
             "stage": "test", "channel": "fs_queue"},      # 字段齐全（不应误伤）
        ]
        rc, out = self._run("fs_queue", inject=crafted)
        self.assertEqual(rc, 0, out[-800:])
        self.assertNotIn("Traceback", out)
        line = self._diag_line(out)
        self.assertIn("(None, None, None)", line)
        self.assertIn("('T-BO', 'check', None)", line)
        self.assertIn("('T-DR', 'test', 'fs_queue')", line)


if __name__ == "__main__":
    unittest.main()
