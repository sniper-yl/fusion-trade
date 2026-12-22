#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_m6_346.py —— DS-DEV-346 回归单测

锁定两件事（不写真实仓库状态、不碰任何纲领/索引/台账）：
  T1-T2 E4 生产侧活写入白名单的边界（zcode_app 活树 + crontab 日志纳入，
        本单真实泄漏路径不纳入）；
  T3   E4 对拍窗口内发生外部活写入仍 PASS、出现本单泄漏仍 FAIL（两层证据）；
  T4   E8 「repeat<3 不可取证」是设计口径（main rc=1 的门表来源，不是 flaky）。

运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from drill import m6_e2e_drill as drill  # noqa: E402

NOW = "2026-12-14T09:00:00Z"
LIVE = "orchestrator/v1/state/zcode_app/dev/resp.jsonl"
HISTORY = "orchestrator/v1/state/history.jsonl"
LEAK = "orchestrator/v1/state/m6_leak.jsonl"

# 返工单 §二 漏网清单 #1-#6（可收敛归类：按归属整类剔除，非逐文件名）
LEAK_BRIDGE = [
    "orchestrator/v1/state/bridge/heartbeat.json",
    "orchestrator/v1/state/bridge/watchdog_state.json",
    "orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md",
]
LEAK_HOLD = [
    "orchestrator/v1/state/hold/DS-DEV-346.md",
    "orchestrator/v1/state/hold/_resolved/DS-AR-070_20261207152521.md",
]
LEAK_TASKS_CHECK = "orchestrator/v1/state/tasks/check/DS-DEV-346.json"
# true-repair 泄漏：不得放宽（§四 B4）
TRUE_POLLUTION = [
    "orchestrator/v1/state/receipts/DONE_DS-LEAK.md",
    "orchestrator/v1/sessions/dev/DONE_LEAK.md",
    "虚拟团队/流转/05-台账.md",
    "orchestrator/v1/state/leak_dir/x.md",   # hold 之外的新目录
]


class LiveWriteExclusion(unittest.TestCase):
    def setUp(self):
        args = argparse.Namespace(repeat=3, keep=False, mode="explode",
                                  now="2026-12-14T09:00:00Z", root=None)
        self.d = drill.Drill(args, "explode", args.now)
        self.d.root = Path("/tmp/m6_346_virtual_root")
        self.d.e4_baseline = set()
        self.before = {}
        self.d.before = {}
        # DS-DEV-354 D-3（方案 α）：_external_hb 的类 B 依赖磁盘
        # `state/<host>/status.json`（读模块级 V1_ROOT，见 drill.m6_e2e_drill）。
        # 干净 worktree 无运行时产物时，类 B 无法识别适配器活状态树 →
        # LiveWriteExclusion 在隔离 worktree 误红（判据依赖了不该依赖的磁盘状态）。
        # 测试侧自落临时哨兵 status.json，tearDown 精确清理；PM 主仓已有真实
        # status.json 时不建、不覆盖 → 主仓行为零变化。**不放宽 _external_hb 判据**，
        # 只补环境依赖；TRUE_POLLUTION 与负向断言原样保留。
        self._status_sentinel = None
        _zcode = drill.V1_ROOT / "state" / "zcode_app"
        if not any(_zcode.rglob("status.json")):
            _hb = _zcode / "dev" / "status.json"
            _hb.parent.mkdir(parents=True, exist_ok=True)
            _hb.write_text('{"_ds_dev_354_fixture": true}\n', encoding="utf-8")
            self._status_sentinel = _hb
    def tearDown(self):
        # 仅清理本测试自建的哨兵，绝不触碰真实 status.json（PM 主仓）
        if self._status_sentinel is not None:
            try:
                self._status_sentinel.unlink()
            except FileNotFoundError:
                pass
    def test_t1_live_write_surfaces_excluded(self):
        for rel in (LIVE,
                    "orchestrator/v1/state/zcode_app/dev/status.json",
                    "orchestrator/v1/state/zcode_app/dev/events.jsonl",
                    "orchestrator/v1/state/zcode_app/deliver.jsonl",
                    "orchestrator/v1/state/zcode_app/dedup.json",
                    "orchestrator/v1/state/zcode_app/qa/req.jsonl",
                    HISTORY, "orchestrator/v1/state/wakeup.jsonl",
                    "orchestrator/v1/state/alarm.jsonl",
                    "orchestrator/v1/state/advance_cron.log.1",
                    "orchestrator/v1/state/advance_cron.last_rc",
                    "orchestrator/v1/state/escalations.jsonl",
                    "orchestrator/v1/tasks/done/DS-DEV-999.json",
                    "orchestrator/v1/tasks/archive/ds/DS-DEV-998.json"):
            with self.subTest(rel=rel):
                self.assertTrue(drill._external_hb(rel), rel)

    def test_t2_real_drill_write_paths_not_excluded(self):
        for rel in (LEAK, "orchestrator/v1/state/evil.jsonl",
                    "orchestrator/v1/sessions/dev/DONE_X.md",
                    "orchestrator/v1/tasks/test/X.json",
                    "虚拟团队/流转/00-任务闭环索引.md"):
            with self.subTest(rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)

    def test_t3_e4_live_write_ignored_but_leak_caught(self):
        """完全在 /tmp 假仓库里跑：外部活写入通过，本单泄漏被 E4 两层证据拦住。"""
        with tempfile.TemporaryDirectory(prefix="d346e4_") as t:
            root = Path(t)
            for rel in ("虚拟团队/流转", "orchestrator/v1/state/zcode_app/dev",
                        "orchestrator/v1/tasks/test", "orchestrator/v1/sessions/dev"):
                (root / rel).mkdir(parents=True, exist_ok=True)
            (root / LIVE).write_text("old\n", encoding="utf-8")
            paths = [root / "虚拟团队", root / "orchestrator/v1/state",
                     root / "orchestrator/v1/tasks", root / "orchestrator/v1/sessions"]
            d = drill.Drill(argparse.Namespace(repeat=3, keep=False), "explode", NOW)
            with mock.patch.object(drill, "REPO_ROOT", root):
                d.before = drill.snapshot(paths)
                d.e4_baseline = set()
                # 窗口内：守护进程追加 resp、crontab 新建 history（均为生产侧活写入）
                (root / LIVE).write_text("old\nnew\n", encoding="utf-8")
                (root / HISTORY).write_text("sync\n", encoding="utf-8")
                with mock.patch.object(d, "_e4_changed",
                                       return_value={LIVE, HISTORY}):
                    ok, detail = d.check_e4()
                self.assertTrue(ok, detail)
                # 窗口内又出现本单真实泄漏 → 必须 FAIL（没有把白名单放宽成"全放行"）
                (root / LEAK).write_text("drill leak\n", encoding="utf-8")
                with mock.patch.object(d, "_e4_changed",
                                       return_value={LIVE, HISTORY, LEAK}):
                    ok2, detail2 = d.check_e4()
                self.assertFalse(ok2, detail2)
                self.assertIn("m6_leak", detail2)

    def test_t4_repeat_below_three_is_by_design(self):
        for n in (1, 2):
            with self.subTest(repeat=n):
                d = drill.Drill(argparse.Namespace(repeat=n, keep=False), "explode", NOW)
                ok, detail = d.check_e8()
                self.assertFalse(ok)
                self.assertIn("≥3", detail)

    # ---------------- §四 B3：漏网清单 #1-#6 归类剔除后 PASS ----------------
    def test_b3_leak_paths_excluded(self):
        """返工单 §二 的 six 漏网路径，按归属整类剔除后不再命中 E4 主判据。"""
        leak_paths = LEAK_BRIDGE + LEAK_HOLD + [LEAK_TASKS_CHECK]
        before = {k: "old" for k in leak_paths}
        after = {k: "new" for k in leak_paths}
        with mock.patch.object(drill, "snapshot", return_value=after), \
             mock.patch.object(drill.Drill, "_e4_changed",
                               return_value=set(leak_paths)):
            ok, detail = self.d.check_e4()
        self.assertTrue(ok, detail)
        self.assertNotRegex(detail, "|".join(leak_paths))

    def test_b3_cron_tasks_check_excluded(self):
        """tasks/check/ 卡片态与 crontab 归档新增，均命中整棵白名单。"""
        for rel in ("orchestrator/v1/tasks/check/DS-DEV-999.json",
                    "orchestrator/v1/tasks/archive/ds/DS-DEV-998.json",
                    "orchestrator/v1/state/advance_cron.log.2"):
            with self.subTest(rel=rel):
                self.assertTrue(drill._external_hb(rel), rel)

    # ---------------- §四 B4：真泄漏仍 FAIL（负向回归） ----------------
    def test_b4_true_pollution_still_fails(self):
        """三类绝不放宽：receipts / sessions / 虚拟团队/hold-之外新目录仍 FAIL。"""
        for rel in TRUE_POLLUTION:
            with self.subTest(rel=rel):
                after = dict(self.before); after[rel] = "new"
                with mock.patch.object(drill, "snapshot", return_value=after), \
                     mock.patch.object(self.d, "_e4_changed", return_value={rel}):
                    ok, detail = self.d.check_e4()
                self.assertFalse(ok, rel)
                self.assertIn(rel, detail)


    # ============ 返工 v3（DS-DEV-346 返工单 §四 B3/B4 扩展）============
    # 返工后 _external_hb 从逐文件名枚举改为「语义类别 + 目录层级 + 命名模式」
    # 动态归类（类 A~D）。以下测试同时覆盖：
    #   B3-扩展：§二 #1-#7 全量漏网路径均 PASS
    #   B4-扩展：receipts / sessions / 虚拟团队 / hold-之外新目录 / 流转件 仍 FAIL
    #   B4-保守：sessions/dev/PENDING_*.md 与 tasks/inbox/*.json 仍 FAIL

    # 返工单 §二 全量 #1-#7（#7 待转发清单.md 为窄口径单文件族例外：
    # 其它会话并发写入；非整树放宽虚拟团队/，其余权威文件仍在 B4 FAIL）
    LEAK_ALL_SEVEN = (
        LEAK_BRIDGE + LEAK_HOLD
        + [LEAK_TASKS_CHECK, "虚拟团队/流转/待转发清单.md"]
    )

    TRUE_POLLUTION_EXTENDED = [
        "orchestrator/v1/state/receipts/DONE_DS-LEAK.md",
        "orchestrator/v1/sessions/dev/DONE_LEAK.md",
        "虚拟团队/流转/05-台账.md",
        "虚拟团队/流转/00-任务闭环索引.md",
        "orchestrator/v1/state/hold_dir_new/x.md",
        "orchestrator/v1/tasks/test/X.json",
        "orchestrator/v1/sessions/dev/PENDING_LEAK.md",
        "orchestrator/v1/tasks/inbox/DS-LEAK.json",
        "orchestrator/v1/state/leak_dir/x.md",
        "orchestrator/v1/state/evil.jsonl",
        "orchestrator/v1/state/m6_leak.jsonl",
        "虚拟团队/流转/交付-DS-LEAK-xxx.md",
        "虚拟团队/流转/派单-DS-LEAK-xxx.md",
        "虚拟团队/流转/复核报告-DS-QA-LEAK-xxx.md",
    ]

    TRUE_POLLUTION_T2_BASE = [
        "orchestrator/v1/state/m6_leak.jsonl",
        "orchestrator/v1/state/evil.jsonl",
        "orchestrator/v1/sessions/dev/DONE_X.md",
        "orchestrator/v1/tasks/test/X.json",
        "虚拟团队/流转/00-任务闭环索引.md",
    ]

    def test_b3_seven_leaks_excluded_v3(self):
        """B3-扩展：§二 #1-#7 全部 7 类漏网路径在 v3 动态归类后均 PASS。"""
        for rel in self.LEAK_ALL_SEVEN:
            with self.subTest(rel=rel):
                self.assertTrue(drill._external_hb(rel), rel)

    def test_b4_extended_true_pollution_still_fails_v3(self):
        """B4-扩展：保留原 T2 五条真泄漏为 assertFalse（必须），
        并新增 receipts / sessions/DONE / 流转件 / hold-外新目录 仍 FAIL。"""
        for rel in self.TRUE_POLLUTION_T2_BASE:
            with self.subTest(case="T2-base", rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)
        for rel in self.TRUE_POLLUTION_EXTENDED:
            with self.subTest(case="B4-extended", rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)

    def test_b4_receipts_still_protected_v3(self):
        """硬约束 2：state/receipts/** 必须保持受保护。"""
        for rel in ("orchestrator/v1/state/receipts/DONE_DS-LEAK.md",
                    "orchestrator/v1/state/receipts/DONE_DS-LEAK_20261220.md"):
            with self.subTest(rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)

    def test_b4_virtual_team_still_protected_v3(self):
        """硬约束 1：虚拟团队/ 不得整树放宽。"""
        # 注：待转发清单.md 是 §二 #7 的窄口径单文件族例外（其它会话
        # 并发写入），已在 LEAK_ALL_SEVEN 的 B3 组断言 PASS；此处只断言
        # 虚拟团队/ 其余权威文件仍 FAIL（证明非整树放宽）。
        for rel in ("虚拟团队/流转/00-任务闭环索引.md",
                    "虚拟团队/流转/05-台账.md",
                    "虚拟团队/流转/交付-DS-LEAK.md",
                    "虚拟团队/纲领/01-状态与流程定义.md"):
            with self.subTest(rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)

    def test_b4_sessions_still_protected_v3(self):
        """硬约束 1：sessions/ 不得整树放宽。"""
        for rel in ("orchestrator/v1/sessions/dev/DONE_X.md",
                    "orchestrator/v1/sessions/dev/PENDING_X.md",
                    "orchestrator/v1/sessions/qa/DONE_X.md",
                    "orchestrator/v1/sessions/pm/复核报告-X.md"):
            with self.subTest(rel=rel):
                self.assertFalse(drill._external_hb(rel), rel)

    def test_b3_cron_self_writes_all_excluded_v3(self):
        """B3-扩展：类 C crontab/守护自写全部 PASS（文件名模式覆盖）。"""
        for rel in ("orchestrator/v1/state/advance_cron.log.1",
                    "orchestrator/v1/state/advance_cron.log.2",
                    "orchestrator/v1/state/advance_cron.last_rc",
                    "orchestrator/v1/state/heartbeat.json",
                    "orchestrator/v1/state/history.jsonl",
                    "orchestrator/v1/state/wakeup.jsonl",
                    "orchestrator/v1/state/alarm.jsonl",
                    "orchestrator/v1/state/escalations.jsonl"):
            with self.subTest(rel=rel):
                self.assertTrue(drill._external_hb(rel), rel)

    def test_b3_status_json_any_level_v3(self):
        """B3-扩展：类 D 任意层级 status.json 均 PASS。"""
        for rel in ("orchestrator/v1/state/zcode_app/dev/status.json",
                    "orchestrator/v1/state/status.json",
                    "orchestrator/v1/status.json"):
            with self.subTest(rel=rel):
                self.assertTrue(drill._external_hb(rel), rel)



if __name__ == "__main__":
    unittest.main()
