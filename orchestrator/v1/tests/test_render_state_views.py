#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_render_state_views.py —— 影子对拍（DS-DEV-345 §一.2）

覆盖派单 §三-A S1~S5：
  S1  history.jsonl 的 `sync_from_index[<词>]` 投影为每任务卡推状态词
  S2  00-任务闭环索引.md 状态格提取（第 3 格），含策略线区块识别
  S3  --check 只读比对，输出逐行差异清单，不写任何文件
  S4  无参运行生成 state_views.json + state_views.md（运行时状态，不进 git）
  S5  真实索引/台账/流水零写入（md5 前后一致 + 源码无台账路径）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_render_state_views
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent.parent.parent  # repo root
sys.path.insert(0, str(BASE / "scripts"))  # render_state_views.py 所在目录（先于 import）

import safeio  # noqa: E402
import render_state_views as rsv  # noqa: E402

REAL_LEDGER = safeio.REPO_ROOT / "虚拟团队" / "05-台账.md"
REAL_INDEX = safeio.REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md"
REAL_FLOW = safeio.REPO_ROOT / "虚拟团队" / "流转" / "01-任务变更流水.md"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def argparse_ns(**kw):
    class A:
        pass
    a = A()
    for k, v in kw.items():
        setattr(a, k, v)
    return a


class ShadowRender(unittest.TestCase):
    """S1~S5：影子对拍，只读权威，仅写 state/ 下两个影子产物。"""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="v1ut_rsv_"))
        self.v1 = self.root / "orchestrator" / "v1"
        self.sessions = self.v1 / "sessions"
        self.tasks = self.v1 / "tasks"
        self.state = self.v1 / "state"
        (self.state).mkdir(parents=True)
        for st in ("check", "dev"):
            (self.tasks / st).mkdir(parents=True)
        (self.sessions / "dev").mkdir(parents=True)
        self.history = self.state / "history.jsonl"
        self.idx = self.root / "虚拟团队" / "流转" / "00-任务闭环索引.md"
        self.ledger0 = md5(REAL_LEDGER)
        self.index0 = md5(REAL_INDEX)
        self.flow0 = md5(REAL_FLOW)

        self.patches = [
            mock.patch.object(rsv, "HISTORY", str(self.history)),
            mock.patch.object(rsv, "INDEX", str(self.idx)),
            mock.patch.object(rsv, "V1_ROOT", str(self.v1)),
            mock.patch.object(rsv, "OUT_JSON", str(self.state / "state_views.json")),
            mock.patch.object(rsv, "OUT_MD", str(self.state / "state_views.md")),
            mock.patch.object(safeio, "V1_ROOT", self.root),
        ]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in reversed(self.patches)])
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def _write_index(self, *rows):
        lines = ["# 任务闭环索引\n", "", "## 系统线任务表（1–4999 · PM 专属维护）\n", "",
                 "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"]
        for r in rows:
            lines.append(f"| **{r['n']}** | **{r['tid']}**（{r['label']}） | "
                         f"**{r['word']}** | {r['note']} |\n")
        lines += ["\n## 策略线任务表（5001–9999 · 策略守门人专属维护）\n", "",
                  "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n",
                  "| **5001** | **SL-DEV-001**（策略单） | **执行中** | 策略备注 |\n"]
        self.idx.parent.mkdir(parents=True, exist_ok=True)
        self.idx.write_text("".join(lines), encoding="utf-8")

    def _write_history(self, *events):
        self.history.parent.mkdir(parents=True, exist_ok=True)
        self.history.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n"
                                        for e in events), encoding="utf-8")

    def _task(self, tid, index_row, stage="check"):
        p = self.tasks / stage / f"{tid}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"task_id": tid, "index_row": index_row,
                                 "role": "DEV", "line": "DS",
                                 "title": f"任务 {tid}", "state": stage,
                                 "created_at": "2026-12-19T00:00:00Z"},
                                ensure_ascii=False), encoding="utf-8")

    def test_s1_derive_from_history(self):
        self._write_history(
            {"at": "2026-12-19T10:00:00Z", "task": "DS-DEV-345", "event": "create"},
            {"at": "2026-12-19T10:01:00Z", "task": "DS-DEV-345",
             "event": "sync_from_index[已派发]", "to": "check"},
            {"at": "2026-12-19T10:02:00Z", "task": "DS-DEV-345", "event": "hold"},
            {"at": "2026-12-19T10:03:00Z", "task": "DS-DEV-345",
             "event": "sync_from_index[执行中]", "to": "dev"},
        )
        self.assertEqual(rsv.derive_from_history(rsv.load_history(), "DS-DEV-345"), "执行中")

    def test_s2_read_index_ds_and_sl(self):
        self._write_index({"n": 672, "tid": "DS-DEV-345", "label": "本单",
                           "word": "已派发", "note": "备注"})
        word, section, reason = rsv.read_index(672, "DS-DEV-345")
        self.assertEqual((word, section, reason), ("已派发", "DS", ""))
        word, section, reason = rsv.read_index(5001, "SL-DEV-001")
        self.assertEqual((word, section, reason), ("执行中", "SL", ""))

    def test_s2_row_not_found(self):
        self._write_index()
        _, _, reason = rsv.read_index(9999, "DS-DEV-999")
        self.assertIn("找不到", reason)

    def test_s3_check_only_reads(self):
        self._task("DS-DEV-345", 672)
        self._write_index({"n": 672, "tid": "DS-DEV-345", "label": "本单",
                           "word": "已派发", "note": "备注"})
        self._write_history({"at": "2026-12-19T10:00:00Z", "task": "DS-DEV-345",
                             "event": "sync_from_index[执行中]", "to": "dev"})
        with mock.patch.object(sys, "argv", ["render_state_views.py", "--check"]):
            rc = rsv.main()
        self.assertEqual(rc, 1)  # 有差异 → 非零
        self.assertFalse(self.state.joinpath("state_views.json").exists())
        self.assertFalse(self.state.joinpath("state_views.md").exists())
        self.assertEqual(md5(REAL_LEDGER), self.ledger0)
        self.assertEqual(md5(REAL_INDEX), self.index0)

    def test_s4_render_writes_two_files(self):
        self._task("DS-DEV-345", 672)
        self._write_index({"n": 672, "tid": "DS-DEV-345", "label": "本单",
                           "word": "执行中", "note": "备注"})
        self._write_history({"at": "2026-12-19T10:00:00Z", "task": "DS-DEV-345",
                             "event": "sync_from_index[执行中]", "to": "dev"})
        rc = rsv.main()
        self.assertEqual(rc, 0)
        rows = json.loads(self.state.joinpath("state_views.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["drift"])
        md_text = self.state.joinpath("state_views.md").read_text(encoding="utf-8")
        self.assertIn("影子对拍", md_text)

    def test_s5_no_ledger_or_flow_write(self):
        self._task("DS-DEV-345", 672)
        self._write_index({"n": 672, "tid": "DS-DEV-345", "label": "本单",
                           "word": "执行中", "note": "备注"})
        self._write_history({"at": "2026-12-19T10:00:00Z", "task": "DS-DEV-345",
                             "event": "sync_from_index[执行中]", "to": "dev"})
        rsv.main()
        self.assertEqual(md5(REAL_LEDGER), self.ledger0)
        self.assertEqual(md5(REAL_FLOW), self.flow0)
        src = (Path(__file__).resolve().parent.parent.parent.parent / "scripts"
               / "render_state_views.py").read_text(encoding="utf-8")
        self.assertNotIn("05-台账.md", src)


if __name__ == "__main__":
    unittest.main()
