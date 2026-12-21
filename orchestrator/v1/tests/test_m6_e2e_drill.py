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
import re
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

# ---- DS-DEV-348 · 断言窗口与并发写入者归因（B1/B3） --------------------
# B1：真实 root 全量演练 stdout 远超 800B，门表位于尾部之前被 out[-800:] 截掉
#     → FAIL 时报「应全部通过」却看不到哪个门。改为从「----- 验收门 -----」
#     起截到输出尾（含 13 门结论 + 结论行），门名与该行取证随断言消息给出。
GATE_TABLE_HEADER = "----- 验收门 -----"

# 门表行：`  <门名 ljust24>  <PASS|FAIL ljust6>  <取证>`（print_table widths=[24,6,70]）
# 门名形如「E4 状态隔离」「R1 非法 --now」，取门号（E4/R1）作可判定标识。
_GATE_ROW = re.compile(r"^\s{2}((?:E|R)\d+)\s+\S.*?\s{2,}(PASS|FAIL)\s*(.*)$")
_MAX_RETRY = 3


def gate_window(out: str, tail: int = 4000) -> str:
    """断言消息窗口：门表段（含结论）优先；缺失时退回尾部 tail 字节。

    不把完整 stdout 塞进断言文本（报告体积可控），只取门表 + 结论。
    """
    i = out.rfind(GATE_TABLE_HEADER)
    if i >= 0:
        return out[i:]
    return out[-tail:]


def failed_gates(out: str) -> list[str]:
    """门表里结论为 FAIL 的门号（E4/R1…，按出现顺序）。"""
    return [m.group(1) for ln in out.splitlines()
            if (m := _GATE_ROW.match(ln)) and m.group(2) == "FAIL"]


def e4_fingerprint(out: str) -> list[str]:
    """E4 FAIL 证据里的全量 changed/hash_changed 路径（外部写入者指纹）。

    drill 自身写入经 --root 重定向到沙箱，E4 对拍的是 REPO_ROOT 四棵树，
    故 E4 报出的路径清单即「演练之外的进程写入」的可判定指纹。
    """
    paths: set[str] = set()
    for ln in out.splitlines():
        if "全量指纹(DS-DEV-348" not in ln:
            continue
        for seg in ("changed=", "hash_changed="):
            i = ln.find(seg)
            if i < 0:
                continue
            j = ln.find("]", i)
            if j < 0:
                continue
            for p in ln[i + len(seg) + 1:j].split(","):
                p = p.strip().strip("'\"")
                if p:
                    paths.add(p)
    return sorted(paths)


def run_with_attribution(run_once, max_retry: int = _MAX_RETRY):
    """B3：E4 单一 FAIL（外部写入者候选）时重跑 ≤max_retry 次并给出可判定标记。

    语义（派单 §三 B3）：
      - 仅当 FAIL 门恰为 E4 才重跑；非 E4 失败立即返回（不掩盖真缺陷）；
      - 任一次重跑 rc=0 → 标记「环境无效-外部写入者命中: <指纹>，第 N 次重跑通过」，
        不静默 PASS；
      - 重跑用尽仍 FAIL → 返回 FAIL 并附外部写入者指纹，不静默 skip。
    """
    attempts: list[str] = []
    last_rc = 1
    for attempt in range(1, max_retry + 1):
        rc, out = run_once()
        attempts.append(out)
        last_rc = rc
        if rc == 0:
            if attempt > 1:
                fp = sorted({p for o in attempts[:-1] for p in e4_fingerprint(o)})
                out += (f"\n[harness][DS-DEV-348 B3] 环境无效-外部写入者命中: {fp}"
                        f"，第 {attempt} 次重跑通过")
            return rc, out
        if failed_gates(out) != ["E4"]:
            return rc, out
    fp = sorted({p for o in attempts for p in e4_fingerprint(o)})
    return last_rc, (attempts[-1] +
                     f"\n[harness][DS-DEV-348] 重跑 {max_retry} 次用尽仍 FAIL，"
                     f"外部写入者指纹: {fp}")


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
        """带 DS-DEV-348 B3 归因重跑的入口：E4 单一 FAIL 时重跑 ≤3 次并给可判定标记。"""
        return run_with_attribution(lambda: self._run_once(mode, inject))

    def _run_once(self, mode: str, inject: list[dict] | None = None):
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

    @staticmethod
    def _gate_window(out: str) -> str:
        """DS-DEV-348 B1：断言消息只带门表段（含门名+取证），不再用 out[-800:]。"""
        return gate_window(out)

    def test_explode_keep_diagnostic_no_keyerror(self):
        rc, out = self._run("explode")
        self.assertEqual(rc, 0, self._gate_window(out))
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
        self.assertEqual(rc, 0, self._gate_window(out))
        self.assertNotIn("Traceback", out)
        line = self._diag_line(out)
        self.assertIn("(None, None, None)", line)
        self.assertIn("('T-BO', 'check', None)", line)
        self.assertIn("('T-DR', 'test', 'fs_queue')", line)

    # ---- DS-DEV-348 B1：失败可命名（断言窗口） --------------------------
    def test_b1_non_e4_failure_message_names_gate(self):
        """非 E4 门 FAIL 且 stdout > 800B 时，断言消息须点名失败门 + 该行取证。"""
        marker = "构造失败取证文本-XYZ348"
        with mock.patch.object(drill.Drill, "check_e7",
                               lambda self: (False, marker)):
            rc, out = self._run("fs_queue")
        self.assertGreater(len(out), 800,
                           "本场景须覆盖 stdout>800B 的截断风险（否则 B1 无意义）")
        self.assertEqual(rc, 1, self._gate_window(out))
        window = self._gate_window(out)
        self.assertIn("E7 回归", window, f"断言消息未点名失败门：{window}")
        self.assertIn(marker, window, f"断言消息未带该行取证：{window}")

    def test_b1_e4_failure_message_keeps_gate_name(self):
        """原 12/13 场景（E4 FAIL）报出的文本须含 E4 与外部写入者路径。"""
        sig = ("实盘文件内容变化：新增/删除=['虚拟团队/05-台账.md'] 哈希变化=[]"
               "｜全量指纹(DS-DEV-348 只读诊断，不参与判定)："
               "changed=['虚拟团队/05-台账.md'] hash_changed=[]")
        with mock.patch.object(drill.Drill, "check_e4",
                               lambda self: (False, sig)):
            rc, out = self._run("fs_queue")
        self.assertEqual(rc, 1, self._gate_window(out))
        window = self._gate_window(out)
        self.assertIn("E4", window, f"断言消息未含 E4 门名：{window}")
        self.assertIn("05-台账.md", window, f"断言消息未含外部写入者路径：{window}")


if __name__ == "__main__":
    unittest.main()
