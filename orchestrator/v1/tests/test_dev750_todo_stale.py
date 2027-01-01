"""DS-DEV-750 · state/todo R11 滞留治理单测（全部沙箱，实盘零触碰）。

覆盖：
  - 结案即清理：close(done)/archive/rejected 迁移时 R11_<tid>.md（含 R 变体）移入 _done/，字节不变；
  - 活态保留：非终态迁移 / LIVE 卡在 --apply 下不被移动（live/keep）；
  - 扫描报告：STALE_DS / STALE_SL / LIVE 三段分类与 total 汇总；
  - 清扫：--apply --yes 只动 STALE_DS，写 manifest（记录数=移动数，含 MD5），SL/非 R11 零触碰；
  - fail-closed：--apply 缺 --yes 零移动 rc≠0。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "todo_stale_scan.py"
_V1_DIR = str(ROOT / "orchestrator" / "v1")
if _V1_DIR not in sys.path:
    sys.path.insert(0, _V1_DIR)

import orchestrator  # noqa: E402
import safeio  # noqa: E402


class OrchestratorCleanupTests(unittest.TestCase):
    """结案即清理：真实 move_task 入口 + 沙箱路径注入。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_750_")
        self.root = Path(self._tmp.name)
        for d in ("tasks/dev", "tasks/done", "tasks/archive", "tasks/rejected",
                  "tasks/test", "state/todo", "sessions/dev"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        self.patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def _card(self, tid, state="dev", role="dev"):
        p = self.root / "tasks" / state / f"{tid}.json"
        p.write_text(json.dumps({"task_id": tid, "state": state, "role": role, "history": []},
                                ensure_ascii=False), encoding="utf-8")
        return p

    def _todo(self, name, content="# R11 待办\n"):
        p = self.root / "state" / "todo" / name
        p.write_text(content, encoding="utf-8")
        return p

    def test_close_cleanup_moves_todo_to_done_bytes_unchanged(self):
        tid = "DS-DEV-901"
        self._card(tid, "dev")
        content = "# R11 待办：DS-DEV-901（样例）\n\n- 核对交付件\n"
        src = self._todo(f"R11_{tid}.md", content)
        orchestrator.move_task(tid, "done", event="close_review_passed")
        dst = self.root / "state" / "todo" / "_done" / f"R11_{tid}.md"
        self.assertTrue(dst.exists(), "close → done 后 R11 todo 应移入 _done/")
        self.assertEqual(dst.read_bytes(), content.encode("utf-8"), "内容字节须不变")
        self.assertFalse(src.exists(), "原位不得残留")
        self.assertTrue((self.root / "tasks" / "done" / f"{tid}.json").exists())

    def test_archive_cleanup_and_rejected_cleanup(self):
        for state, tid in (("archive", "DS-DEV-902"), ("rejected", "DS-DEV-903")):
            self._card(tid, "dev")
            self._todo(f"R11_{tid}.md", f"# R11 待办：{tid}\n")
            orchestrator.move_task(tid, state, event=f"to_{state}")
            dst = self.root / "state" / "todo" / "_done" / f"R11_{tid}.md"
            self.assertTrue(dst.exists(), f"{state} 迁移后应回收 R11 todo")
            self.assertFalse((self.root / "state" / "todo" / f"R11_{tid}.md").exists())

    def test_cleanup_r_variant_variant_name(self):
        tid = "DS-DEV-904"
        self._card(tid, "dev")
        self._todo(f"R11_{tid}R.md", "# R11 待办（R 变体）\n")
        orchestrator.move_task(tid, "done", event="close_review_passed")
        dst = self.root / "state" / "todo" / "_done" / f"R11_{tid}R.md"
        self.assertTrue(dst.exists(), "R 变体也应回收")

    def test_non_terminal_move_keeps_todo_live(self):
        tid = "DS-DEV-905"
        self._card(tid, "dev")
        self._todo(f"R11_{tid}.md", "# 保持在办\n")
        orchestrator.move_task(tid, "test", event="stage_done")
        self.assertTrue((self.root / "state" / "todo" / f"R11_{tid}.md").exists(),
                        "活态迁移不得清理 todo")
        self.assertFalse((self.root / "state" / "todo" / "_done").exists())


class ScanScriptTests(unittest.TestCase):
    """scripts/todo_stale_scan.py：报告 / 清扫 / fail-closed / manifest / SL 零触碰。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_750_scan_")
        self.root = Path(self._tmp.name)
        self.todo = self.root / "orchestrator" / "v1" / "state" / "todo"
        self.tasks = self.root / "orchestrator" / "v1" / "tasks"
        for d in ("done", "dev", "test"):
            (self.tasks / d).mkdir(parents=True, exist_ok=True)
        self.todo.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _card(self, tid, state):
        p = self.tasks / state / f"{tid}.json"
        p.write_text(json.dumps({"task_id": tid, "state": state, "role": "dev"}),
                     encoding="utf-8")

    def _todo(self, name, content="# R11 待办\n"):
        p = self.todo / name
        p.write_text(content, encoding="utf-8")
        return p

    def _run(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), *args],
                              capture_output=True, text=True)

    def _fixture_mix(self):
        # STALE_DS: 卡 done / 卡缺失
        self._card("DS-DEV-901", "done")
        self._todo("R11_DS-DEV-901.md", "ds done\n")
        self._todo("R11_DS-DEV-999.md", "ds missing\n")
        # STALE_SL: 卡 done（不动）
        self._card("SL-DEV-902", "done")
        self._todo("R11_SL-DEV-902.md", "sl done\n")
        self._card("SL-DEV-905", "done")
        self._todo("R11_SL-DEV-905.md", "sl done 2\n")
        # LIVE: 卡在办（不动）
        self._card("DS-DEV-903", "test")
        self._todo("R11_DS-DEV-903.md", "live ds\n")
        self._card("SL-DEV-904", "dev")
        self._todo("R11_SL-DEV-904.md", "live sl\n")
        # 非 R11 前缀 todo 文件（零触碰）
        self._todo("OTHER.md", "other\n")

    def test_scan_report_three_segments_and_summary(self):
        self._fixture_mix()
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("STALE_DS (2)", r.stdout)
        self.assertIn("STALE_SL (2)", r.stdout)
        self.assertIn("LIVE (2)", r.stdout)
        self.assertIn("total=6 stale_ds=2 stale_sl=2 live=2", r.stdout)
        # 报告模式只读：不得产生 _done/
        self.assertFalse((self.todo / "_done").exists())

    def test_apply_moves_only_stale_ds_and_keeps_live(self):
        self._fixture_mix()
        r = self._run("--apply", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        # STALE_DS 移入 _done/
        for name in ("R11_DS-DEV-901.md", "R11_DS-DEV-999.md"):
            self.assertTrue((self.todo / "_done" / name).exists(), f"{name} 应移入 _done/")
            self.assertFalse((self.todo / name).exists())
        # LIVE 留在原位
        self.assertTrue((self.todo / "R11_DS-DEV-903.md").exists())
        self.assertTrue((self.todo / "R11_SL-DEV-904.md").exists())
        # STALE_SL 只列出不动
        self.assertTrue((self.todo / "R11_SL-DEV-902.md").exists())
        # 非 R11 前缀零触碰
        self.assertTrue((self.todo / "OTHER.md").exists())
        self.assertIn("total=4 stale_ds=0 stale_sl=2 live=2", r.stdout)

    def test_apply_manifest_count_matches_and_has_md5(self):
        self._fixture_mix()
        r = self._run("--apply", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        manifests = list((self.todo / "_done").glob("sweep_manifest_*.json"))
        self.assertEqual(len(manifests), 1, "应恰好写一个 sweep_manifest")
        data = json.loads(manifests[0].read_text(encoding="utf-8"))
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["moved"], 2)
        self.assertTrue(data["verified"])
        entries = data["entries"]
        self.assertEqual(len(entries), data["moved"])
        import hashlib
        for e in entries:
            self.assertRegex(e["md5"], r"^[0-9a-f]{32}$")
            self.assertIn("card_state", e)
            self.assertIn("mtime", e)
            dst = self.todo / "_done" / Path(e["dest"]).name
            self.assertTrue(dst.exists())
            self.assertEqual(hashlib.md5(dst.read_bytes()).hexdigest(), e["md5"])
            self.assertTrue(e["moved"])
            self.assertTrue(e["verified"])
        # manifest 记录数 = 移动数 = _done 中 R11 文件数
        moved_r11 = [p for p in (self.todo / "_done").glob("R11_*.md")]
        self.assertEqual(len(moved_r11), data["moved"])

    def test_manifest_write_failure_zero_moves(self):
        self._fixture_mix()
        (self.todo / "_done").write_text("blocker", encoding="utf-8")  # _done 是文件 → mkdir 失败
        r = self._run("--apply", "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue((self.todo / "R11_DS-DEV-901.md").exists(), "manifest 写失败不得移动")
        self.assertTrue((self.todo / "R11_DS-DEV-999.md").exists())
        self.assertTrue((self.todo / "_done").is_file())

    def test_apply_without_yes_fail_closed_zero_moves(self):
        self._fixture_mix()
        r = self._run("--apply")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--yes", r.stderr)
        self.assertFalse((self.todo / "_done").exists(), "fail-closed 不得创建 _done/ 或移动")
        self.assertTrue((self.todo / "R11_DS-DEV-901.md").exists())

    def test_sl_todo_count_unchanged_and_keep_live(self):
        self._fixture_mix()
        before_sl = len(list(self.todo.glob("R11_SL-*.md")))
        before_live = len(list(self.todo.glob("R11_DS-903.md")))
        r = self._run("--apply", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        after_sl = len(list(self.todo.glob("R11_SL-*.md")))
        after_live = len(list(self.todo.glob("R11_DS-903.md")))
        self.assertEqual(before_sl, after_sl, "SL todo 数量不得变化")
        self.assertEqual(before_live, after_live, "LIVE 卡 todo 不得被移动")


if __name__ == "__main__":
    unittest.main()
