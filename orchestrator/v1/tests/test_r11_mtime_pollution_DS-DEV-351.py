#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_r11_mtime_pollution_DS-DEV-351.py —— R11.1 mtime 污染识别单测

覆盖派单 §三-B E1–E5（E6=全量 pytest，见交付件取证）：

  E1 报告已入库终稿 + 复核单未跟踪 + 复核单 mtime≈reset 时刻
     → ok=true，warning 含「元数据污染 / 非真实倒挂 / 报 PM 追核」，无 hold
  E2 报告 mtime 早于复核单，但无 reset 吻合（或报告未入库）
     → 仍 inverted → 名单外 hold（P1 不削弱）
  E3 真倒挂且 QA 在 justified_exceptions 名单内 → 仍 warning 不 hold（名单口径不变）
  E4 git 缺失 / sha 不匹配 → 回退原判据 hold（不得静默放行，不得抛异常）
  E5 报告 mtime 晚于复核单（正常序）→ ok=true，无新增 warning

全部 fixture 在 tempfile 临时 git 仓内构造（git init + commit + reset + os.utime），
不读也不改真实 80 工作区状态；check() 的索引/台账读入用 mock 隔离（只测 R11.1 分支）。

运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest \
        orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py -q
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import three_read  # noqa: E402

TID = "DS-DEV-999"
QA = "DS-QA-900"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args],
                          capture_output=True, text=True, check=True)


def _git_out(root: Path, *args: str) -> str:
    return _git(root, *args).stdout.strip()


class PollutionCaseBase(unittest.TestCase):
    """临时 git 仓 + 流转三件（报告/复核单/交付件）；全部在 tempfile 内。"""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev351-"))
        self.flow = self.tmp / "虚拟团队" / "流转"
        self.flow.mkdir(parents=True)
        self.report = self.flow / f"复核报告-{QA}-独立复核-{TID}-测试质量.md"
        self.order = self.flow / f"复核单-{QA}-独立复核-{TID}-测试质量.md"
        self.deliv = self.flow / f"交付-{TID}-开发.md"
        for p in (self.report, self.order, self.deliv):
            p.write_text(f"{p.name} body\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- git 夹具 ----

    def _init_repo(self) -> None:
        _git(self.tmp, "init", "-q")
        _git(self.tmp, "config", "user.email", "ut@test")
        _git(self.tmp, "config", "user.name", "ut")

    def _commit(self, *paths: Path) -> int:
        for p in paths:
            _git(self.tmp, "add", str(p))
        _git(self.tmp, "commit", "-qm", "fixture")
        return int(_git_out(self.tmp, "log", "-1", "--format=%ct"))

    def _reset_hard(self) -> int:
        _git(self.tmp, "reset", "--hard", "HEAD")
        line = _git_out(self.tmp, "reflog", "-1", "--date=unix")
        # 形如 `HEAD@{1797743742}: reset: moving to HEAD`
        return int(line.split("@{")[1].split("}")[0])

    # ---- check() 隔离：只让 R11.1 分支生效 ----

    def _check(self, exceptions: set[str] | None = None) -> dict:
        idx = {"found": True, "invalid_word": False, "tid_in_row": True,
               "status_word": "复核通过", "status_raw": "复核通过",
               "section": "DS", "remark": "", "reason": "", "row": 999}
        led = {"tid": TID, "evidence_level": 4, "last_judged_round": "PM-1",
               "rounds_mentioning": 1}
        with mock.patch.object(three_read, "read_index",
                               lambda *a, **k: idx), \
             mock.patch.object(three_read, "read_ledger",
                               lambda *a, **k: led), \
             mock.patch.object(three_read, "load_exceptions",
                               lambda: set(exceptions or ())):
            return three_read.check({"task_id": TID, "index_row": 999,
                                     "role": "DEV",
                                     "flow_override": str(self.flow)})

    def _pollution(self) -> dict:
        art = three_read.read_artifacts(TID, self.flow)
        return art["reports"][0].get("mtime_pollution") or {}

    # ---- 场景构造 ----

    def _polluted_fixture(self) -> tuple[int, int]:
        """E1 形态：报告入库后被 reset；复核单未跟踪且 mtime 落在 reset+2s。"""
        self._init_repo()
        t_commit = self._commit(self.report)
        t_reset = self._reset_hard()
        os.utime(self.report, (t_commit - 3600, t_commit - 3600))  # 入库前的旧 mtime
        os.utime(self.order, (t_reset + 2, t_reset + 2))           # 未跟踪件被重写
        return t_commit, t_reset


class TestE1PollutionDetected(PollutionCaseBase):
    def test_e1_report_in_git_order_untracked_reset_neighbour(self):
        t_commit, t_reset = self._polluted_fixture()
        pol = self._pollution()
        self.assertTrue(pol["polluted"], pol)
        self.assertTrue(pol["report_sha_matches_git"])
        self.assertTrue(pol["order_at_mtime_untracked"])
        self.assertEqual(pol["reset_match"]["delta_seconds"], 2)
        self.assertEqual(pol["report_git_epoch"], t_commit)

        res = self._check()
        self.assertTrue(res["ok"], res["reasons"])
        self.assertEqual(res["reasons"], [])
        joined = " ".join(res["warnings"])
        for kw in ("元数据污染", "非真实倒挂", "报 PM 追核"):
            self.assertIn(kw, joined)


class TestE2TrueInversionHeld(PollutionCaseBase):
    def test_e2a_no_reset_neighbour_still_inverted(self):
        """倒挂但复核单 mtime 不在 reset 邻域（reset 前 600s）→ 名单外 hold。"""
        self._init_repo()
        t_commit = self._commit(self.report)
        t_reset = self._reset_hard()
        os.utime(self.report, (t_reset - 7200, t_reset - 7200))
        os.utime(self.order, (t_reset - 600, t_reset - 600))
        pol = self._pollution()
        self.assertFalse(pol["polluted"], pol)
        self.assertIsNone(pol["reset_match"])
        res = self._check()
        self.assertFalse(res["ok"])
        self.assertTrue(any("R11.1 时序倒挂未在豁免名单" in x for x in res["reasons"]))
        self.assertEqual(res["warnings"], [])

    def test_e2b_report_not_in_git_still_inverted(self):
        """报告未入库（无首次 add 记录）→ 证据不足 → 回退原判据 hold。"""
        self._init_repo()
        self._commit(self.deliv)          # 只为让仓库有提交与 reflog
        t_reset = self._reset_hard()
        os.utime(self.report, (t_reset - 7200, t_reset - 7200))
        os.utime(self.order, (t_reset + 2, t_reset + 2))
        pol = self._pollution()
        self.assertFalse(pol["polluted"], pol)
        self.assertIn("报告未入库", pol["error"])
        self.assertFalse(self._check()["ok"])


class TestE3ExceptionsUnchanged(PollutionCaseBase):
    def test_e3_in_exception_list_warns_not_holds(self):
        """真倒挂 + QA 在名单 → warning 不 hold（原两向逐字保留）。"""
        self._init_repo()
        self._commit(self.report)
        t_reset = self._reset_hard()
        os.utime(self.report, (t_reset - 7200, t_reset - 7200))
        os.utime(self.order, (t_reset - 600, t_reset - 600))
        res = self._check(exceptions={QA})
        self.assertTrue(res["ok"], res["reasons"])
        self.assertTrue(any("既判豁免（名单内）" in x for x in res["warnings"]))


class TestE4EvidenceMissingFallsBack(PollutionCaseBase):
    def test_e4a_not_a_git_repo(self):
        """目录不在 git 仓内 → 证据缺失 → 回退 hold（不抛异常）。"""
        os.utime(self.report, (1_700_000_000, 1_700_000_000))
        os.utime(self.order, (1_700_000_100, 1_700_000_100))
        pol = self._pollution()
        self.assertFalse(pol["polluted"], pol)
        self.assertIn("不在 git 仓库内", pol["error"])
        res = self._check()
        self.assertFalse(res["ok"])
        self.assertTrue(any("时序倒挂未在豁免名单" in x for x in res["reasons"]))

    def test_e4b_sha_mismatch(self):
        """报告工作区内容已改（与首次入库 blob 不一致）→ 不得判污染 → hold。"""
        self._init_repo()
        t_commit = self._commit(self.report)
        t_reset = self._reset_hard()
        self.report.write_text("report body MUTATED after commit\n", encoding="utf-8")
        os.utime(self.report, (t_commit - 3600, t_commit - 3600))
        os.utime(self.order, (t_reset + 2, t_reset + 2))
        pol = self._pollution()
        self.assertFalse(pol["polluted"], pol)
        self.assertFalse(pol["report_sha_matches_git"])
        self.assertFalse(self._check()["ok"])

    def test_e4c_order_tracked_before_mtime_still_held(self):
        """复核单在其 mtime 之前已入库（mtime 不可能来自未跟踪重写）→ 维持原判 hold。"""
        self._init_repo()
        t_commit = self._commit(self.report, self.order)
        t_reset = self._reset_hard()
        os.utime(self.report, (t_commit - 3600, t_commit - 3600))
        os.utime(self.order, (t_reset + 2, t_reset + 2))  # > 首次入库 → 非未跟踪事实
        pol = self._pollution()
        self.assertFalse(pol["polluted"], pol)
        self.assertFalse(pol["order_at_mtime_untracked"])
        self.assertFalse(self._check()["ok"])


class TestE5NormalOrder(PollutionCaseBase):
    def test_e5_report_later_than_order(self):
        """正常序（报告 mtime 晚于复核单）→ ok=true，无污染/无倒挂告警。"""
        self._init_repo()
        t_commit = self._commit(self.report)
        os.utime(self.order, (t_commit - 3600, t_commit - 3600))
        os.utime(self.report, (t_commit + 10, t_commit + 10))
        art = three_read.read_artifacts(TID, self.flow)
        rep = art["reports"][0]
        self.assertEqual(rep["order_timing"], "ok")
        self.assertNotIn("mtime_pollution", rep)
        res = self._check()
        self.assertTrue(res["ok"], res["reasons"])
        self.assertEqual(res["warnings"], [])


if __name__ == "__main__":
    unittest.main()