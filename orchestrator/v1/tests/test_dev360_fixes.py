#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev360_fixes.py —— DS-DEV-360 自流转维护批次二定向回归

覆盖：M2 data_copy_sweep / M3 v1bridge 阶段映射（选 B）/ M4 K-1 禁改路径（只补测）/
      M5 expire 租约校验 + --force / M6 timed_out 流水行 /
      C-12 证据矩阵表头同义集合 / C-13 preclose 找件同源 / C-14 首行角色分流 /
      C-15 queue_monitor 缺 repo-root 不误判死。

全部用临时沙箱（tempfile），真实 tasks/、虚拟团队/流转/、data/ 零写入。

运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev360_fixes.py -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_V1))
sys.path.insert(0, str(_REPO / "scripts"))

import orchestrator  # noqa: E402
import queue_ticket as qt  # noqa: E402


# ══════════════════════════ M2 · data_copy_sweep ══════════════════════════

class M2SweepTest(unittest.TestCase):
    """M2：N=2 / 只删超期 / 未被引用 / dry-run 默认 / 顶层主库红线。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="m2_"))
        self.data = self.tmp / "data"
        self.sub = self.data / "dsde999"
        self.sub.mkdir(parents=True)
        self.now = datetime.now(timezone.utc).astimezone()

    def _mk(self, name: str, days_old: float) -> Path:
        p = self.sub / name
        p.write_text("x", encoding="utf-8")
        ts = (self.now - timedelta(days=days_old)).timestamp()
        os.utime(p, (ts, ts))
        return p

    def test_requirement_1_keep_n2(self):
        """要求①：同目录同前缀只留最新 2 份。"""
        import data_copy_sweep as m
        for i, d in enumerate(range(1, 7), start=1):
            self._mk(f"keep_a_2026010{i}.db", days_old=float(7 - i))
        plan = m.pick_sweep(self.data, keep_days=0, ref_text="", now=self.now)
        self.assertEqual(sorted(p.name for p in plan["keep"]),
                         ["keep_a_20260105.db", "keep_a_20260106.db"])
        self.assertEqual(len(plan["delete"]), 4)

    def test_requirement_2_only_expired(self):
        """要求②：只删超期（--keep-days 之外的太新 → 不删）。"""
        import data_copy_sweep as m
        self._mk("x_20260101.db", days_old=10)   # 超期
        self._mk("x_20260102.db", days_old=9)    # 超期
        self._mk("x_20260103.db", days_old=8)    # 超期
        self._mk("x_20260104.db", days_old=0.1)  # 太新（保留集内）
        self._mk("x_20260105.db", days_old=0.1)  # 太新（保留集内）
        plan = m.pick_sweep(self.data, keep_days=7, ref_text="", now=self.now)
        # 保留 = 最新 2 份（004/005）；超期的 001/002/003 才可能删；太新的不删
        self.assertEqual(sorted(p.name for p in plan["keep"]),
                         ["x_20260104.db", "x_20260105.db"])
        self.assertEqual(sorted(p.name for p in plan["delete"]),
                         ["x_20260101.db", "x_20260102.db", "x_20260103.db"])
        # 太新件不得出现在任何删除/跳过删除集合中
        self.assertNotIn("x_20260104.db", [p.name for p in plan["delete"]])
        self.assertNotIn("x_20260105.db", [p.name for p in plan["delete"]])

    def test_requirement_2_fresh_files_never_deleted(self):
        """要求②反向：超期件删、保留集（最新 2）不删、太新件不删。"""
        import data_copy_sweep as m
        # 001..004 都超期（mtime 依次递增），005 极新
        for i in range(1, 5):
            self._mk(f"w_2026010{i}.db", days_old=float(40 - i))
        self._mk("w_20260105.db", days_old=0.0)
        plan = m.pick_sweep(self.data, keep_days=7, ref_text="", now=self.now)
        # 保留 = 最新 2（004 比 001-003 新，005 最新）
        self.assertEqual(sorted(p.name for p in plan["keep"]),
                         ["w_20260104.db", "w_20260105.db"])
        # 001/002/003 超期 → 删
        self.assertEqual(sorted(p.name for p in plan["delete"]),
                         ["w_20260101.db", "w_20260102.db", "w_20260103.db"])

    def test_requirement_3_referenced_skipped(self):
        """要求③：被引用件跳过并打印。"""
        import data_copy_sweep as m
        self._mk("y_20260101.db", days_old=10)
        self._mk("y_20260102.db", days_old=9)
        self._mk("y_20260103.db", days_old=8)
        self._mk("y_20260104.db", days_old=1)
        self._mk("y_20260105.db", days_old=1)
        plan = m.pick_sweep(self.data, keep_days=3, ref_text="证据见 y_20260101.db\n", now=self.now)
        self.assertEqual([p.name for p, _ in plan["skip_referenced"]], ["y_20260101.db"])
        self.assertNotIn("y_20260101.db", [p.name for p in plan["delete"]])

    def test_requirement_4_dry_run_deletes_nothing(self):
        """要求④：dry-run 默认不删任何文件。"""
        import data_copy_sweep as m
        for i in range(1, 6):
            self._mk(f"z_2026010{i}.db", days_old=float(10 - i))
        before = sorted(p.name for p in self.sub.glob("*.db"))
        m.run(self.data, keep_days=0, apply=False, now=self.now, ref_text="")
        after = sorted(p.name for p in self.sub.glob("*.db"))
        self.assertEqual(before, after, "dry-run 不得删除任何文件")

    def test_redline_top_level_db_never_swept(self):
        """红线：data/ 顶层 .db 绝不进候选。"""
        import data_copy_sweep as m
        top = self.data / "fusiontrader.db"
        top.write_text("MAIN", encoding="utf-8")
        os.utime(top, (0, 0))                       # 极旧
        self._mk("a_20260101.db", days_old=20)
        self._mk("a_20260102.db", days_old=19)
        self._mk("a_20260103.db", days_old=18)
        plan = m.pick_sweep(self.data, keep_days=1, ref_text="", now=self.now)
        self.assertNotIn("fusiontrader.db", [p.name for p in plan["delete"]])
        self.assertNotIn("fusiontrader.db", [p.name for p in plan["keep"]])
        m.run(self.data, keep_days=1, apply=True, now=self.now, ref_text="")
        self.assertTrue(top.exists(), "红线违反：顶层主库被删")

    def test_apply_deletes_and_keeps_referenced(self):
        """验收：--apply 后实删 2、被引用件仍在、顶层假主库仍在。"""
        import data_copy_sweep as m
        top = self.data / "fusiontrader.db"
        top.write_text("MAIN", encoding="utf-8")
        for i, d in enumerate(range(1, 6), start=1):
            self._mk(f"keep_a_2026010{i}.db", days_old=float(6 - i) + 3)
        ref = "证据见 keep_a_20260103.db\n"
        plan = m.run(self.data, keep_days=1, apply=True, now=self.now, ref_text=ref)
        remaining = sorted(p.name for p in self.sub.glob("*.db"))
        self.assertEqual(remaining, ["keep_a_20260103.db", "keep_a_20260104.db", "keep_a_20260105.db"])
        self.assertTrue(top.exists())


# ══════════════════════════ M3 · v1bridge 阶段映射（选 B）══════════════════════════

class M3StageCarryoverTest(unittest.TestCase):
    """M3：回执 stage 等于本卡「曾处」阶段 → 不判 stage_mismatch。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="m3_"))
        self.tasks = self.tmp / "tasks"
        for st in ("inbox", "check", "dev", "pm-review", "test", "test-review", "done"):
            (self.tasks / st).mkdir(parents=True)
        self._p = mock.patch.object(orchestrator.v1bridge, "TASKS", self.tasks)
        self._p.start()
        self.addCleanup(self._p.stop)

    def _card(self, tid: str, state: str, pending_at: dict) -> dict:
        card = {"task_id": tid, "state": state, "role": "DEV", "pending_at": pending_at}
        (self.tasks / state / f"{tid}.json").write_text(json.dumps(card), encoding="utf-8")
        return card

    def _done(self, tid: str, stage: str) -> Path:
        p = self.tmp / f"DONE_{tid}.md"
        p.write_text(f"---\ntask_id: {tid}\nstage: {stage}\nrole: dev\n---\n\n# 完成回执\n",
                     encoding="utf-8")
        return p

    def test_case1_card_dev_receipt_check_accepted(self):
        """①卡在 dev、回执写 check（本卡曾在 check）→ 收取成功。"""
        card = self._card("DS-DEV-901", "dev", {"check": 100.0, "dev": 200.0})
        import v1bridge
        ok, note = v1bridge.stage_carryover(card, self._done("DS-DEV-901", "check"), "check", "dev")
        self.assertTrue(ok, note)

    def test_case2_card_dev_receipt_test_rejected(self):
        """②卡在 dev、回执写 test（从未处过）→ 仍拒收。"""
        card = self._card("DS-DEV-902", "dev", {"check": 100.0, "dev": 200.0})
        import v1bridge
        ok, note = v1bridge.stage_carryover(card, self._done("DS-DEV-902", "test"), "test", "dev")
        self.assertFalse(ok)

    def test_case3_normal_stage_not_regressed(self):
        """③既有正常用例（stage 一致）不回归：carryover 不应介入。"""
        card = self._card("DS-DEV-903", "dev", {"dev": 200.0})
        import v1bridge
        ok, note = v1bridge.stage_carryover(card, self._done("DS-DEV-903", "dev"), "dev", "dev")
        # 一致阶段：carryover 明确返回 (False, "") 让主路径照常收取
        self.assertFalse(ok)
        self.assertEqual(note, "")


# ══════════════════════════ M4 · K-1 禁改路径（只补测）══════════════════════════

class M4ForbiddenDomainTest(unittest.TestCase):
    """M4：K-1 禁改路径 grep（不改实现，只补测）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="m4_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def _refs(self, text: str):
        p = self.tmp / "artifact.md"
        p.write_text(text, encoding="utf-8")
        return qt._forbidden_domain_refs([p])

    def test_case1_data_path_blocked(self):
        """①patch 含 data/ 路径 → 检查不过。"""
        self.assertTrue(self._refs("证据：data/fusiontrader.db 已写\n"))

    def test_case2_sl_ticket_blocked(self):
        """②含 SL-* → 不过。"""
        self.assertTrue(self._refs("关联 SL-AR-032 的裁定\n"))

    def test_case3_gangling_blocked(self):
        """③含 纲领/0[0-8]- → 不过。"""
        self.assertTrue(self._refs("参见 虚拟团队/纲领/04-红线与约束.md\n"))

    def test_case4_clean_patch_passes(self):
        """④干净 patch → 过（零命中）。"""
        self.assertEqual(self._refs("证据：orchestrator/v1/wakeup.py 已改\n"), [])


# ══════════════════════════ M5 · expire 租约校验 ══════════════════════════

class M5ExpireLeaseTest(unittest.TestCase):
    """M5：cmd_expire 未到期拒绝 / --force 强回盘 / 坏 lease 回盘并留痕。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="m5_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.q = qt.Queue(self.tmp)
        for d in (self.q.inbox, self.q.claimed, self.q.outbox, self.q.bad,
                  self.q.pm_inbox, self.q.log):
            d.mkdir(parents=True, exist_ok=True)

    def _issue_claimed(self, tid: str, lease: str) -> Path:
        """按真实布局造一张 claimed 票：claimed/<role>/<tid>.<attempt>.md。"""
        d = self.q.claimed / "dev"
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{tid}.1.md"
        p.write_text(
            f"---\ntask_id: {tid}\nrole: dev\nclaimant: tester\nattempt: 1\n"
            f"lease_until: {lease}\n---\n\nbody\n", encoding="utf-8")
        return p

    def _log_text(self) -> str:
        if not self.q.log.is_dir():
            return ""
        return "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                         for p in self.q.log.glob("*.jsonl"))

    def test_case1_active_lease_rejected(self):
        """①未到期 → 拒绝 rc≠0、票仍在 claimed。"""
        future = (datetime.now(timezone.utc).astimezone() + timedelta(hours=1)).isoformat()
        p = self._issue_claimed("DS-DEV-951", future)
        args = mock.Mock(queue_root=str(self.tmp), tid="DS-DEV-951", force=False)
        rc = qt.cmd_expire(args)
        self.assertNotEqual(rc, 0)
        self.assertTrue(p.exists(), "拒绝时不得动票")

    def test_case2_force_returns_to_inbox(self):
        """②--force → 回盘成功。"""
        future = (datetime.now(timezone.utc).astimezone() + timedelta(hours=1)).isoformat()
        p = self._issue_claimed("DS-DEV-952", future)
        args = mock.Mock(queue_root=str(self.tmp), tid="DS-DEV-952", force=True)
        rc = qt.cmd_expire(args)
        self.assertEqual(rc, 0)
        self.assertFalse(p.exists(), "--force 应回盘")

    def test_case3_bad_lease_returns_and_logs(self):
        """③坏 lease_until（not-a-date）→ 回盘并落流水。"""
        self._issue_claimed("DS-DEV-953", "not-a-date")
        args = mock.Mock(queue_root=str(self.tmp), tid="DS-DEV-953", force=False)
        rc = qt.cmd_expire(args)
        self.assertEqual(rc, 0)
        self.assertIn("lease_unknown", self._log_text(),
                      f"流水缺 lease_unknown：{self._log_text()[:400]}")


# ══════════════════════════ M6 · timed_out 流水行 ══════════════════════════

class M6TimedOutLogTest(unittest.TestCase):
    """M6：queue_monitor 因租约超时回盘时流水落 kind=timed_out。"""

    def test_expire_round_logs_timed_out(self):
        import queue_monitor as qm
        src = (Path(qm.__file__)).read_text(encoding="utf-8")
        self.assertIn("timed_out", src, "queue_monitor 未落 timed_out 流水")
        # 语义核：expire_round 内应有 timed_out 的 log_line 调用
        idx = src.index("def expire_round")
        body = src[idx:idx + 4000]
        self.assertIn("timed_out", body)


# ══════════════════════════ C-12 · 证据矩阵表头同义集合 ══════════════════════════

class C12EvidenceHeaderSynonymsTest(unittest.TestCase):
    """C-12：表头同义集合匹配；缺任一语义列仍不过。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c12_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def _doc(self, header: str) -> Path:
        p = self.tmp / "交付-DS-DEV-960-x.md"
        rows = "\n".join(
            f"| E{n} | 命令{n} | 摘要{n} | 路径{n} | 2026-12-24 | 100 | abc{n} |"
            for n in range(1, 6))
        p.write_text(f"# 交付：DS-DEV-960\n\n## Evidence Matrix\n\n{header}\n"
                     f"|---|---|---|---|---|---|---|\n{rows}\n", encoding="utf-8")
        return p

    def test_synonym_header_passes(self):
        """同义表头（证据/操作/摘要/路径/修改时间/大小/哈希）→ 通过。"""
        ok, reasons = orchestrator.validate_evidence_matrix(
            self._doc("| 证据 | 操作 | 摘要 | 路径 | 修改时间 | 大小 | 哈希 |"))
        self.assertTrue(ok, reasons)

    def test_canonical_header_still_passes(self):
        """原规范表头 → 仍通过（不回归）。"""
        ok, reasons = orchestrator.validate_evidence_matrix(
            self._doc("| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |"))
        self.assertTrue(ok, reasons)

    def test_missing_md5_column_fails(self):
        """缺 MD5 语义列 → 不过。"""
        ok, reasons = orchestrator.validate_evidence_matrix(
            self._doc("| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | 备注 |"))
        self.assertFalse(ok)
        self.assertTrue(any("MD5" in r for r in reasons), reasons)


# ══════════════════════════ C-13 · preclose 找件同源 ══════════════════════════

class C13AcceptPrefixesTest(unittest.TestCase):
    """C-13：close_release._find_deliverable 按 accept_prefixes(role) 找件。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c13_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        sys.path.insert(0, str(_REPO / "scripts"))
        import close_release
        self.cr = close_release

    def test_qa_role_finds_review_report(self):
        """QA 卡 + 只有 复核报告-* → 能找到。"""
        flow = self.tmp / "flow"
        flow.mkdir()
        (flow / "复核报告-DS-QA-970-x.md").write_text("# 复核报告：DS-QA-970\n", encoding="utf-8")
        with mock.patch.object(self.cr, "DELIV_DIR", flow):
            hit = self.cr._find_deliverable("DS-QA-970", "QA")
        self.assertIsNotNone(hit)
        self.assertIn("复核报告-", hit.name)

    def test_dev_role_ignores_review_report(self):
        """dev 卡 + 只有 复核报告-* → 找不到（角色隔离）。"""
        flow = self.tmp / "flow2"
        flow.mkdir()
        (flow / "复核报告-DS-DEV-971-x.md").write_text("# 交付：DS-DEV-971\n", encoding="utf-8")
        with mock.patch.object(self.cr, "DELIV_DIR", flow):
            hit = self.cr._find_deliverable("DS-DEV-971", "DEV")
        self.assertIsNone(hit)

    def test_accept_prefixes_single_source(self):
        """accept_prefixes 与 orchestrator 同一份（单一源）。"""
        self.assertEqual(self.cr._accept_prefixes("QA"), orchestrator.accept_prefixes("QA"))
        self.assertEqual(self.cr._accept_prefixes("DEV"), orchestrator.accept_prefixes("DEV"))


# ══════════════════════════ C-14 · 首行角色分流 ══════════════════════════

class C14HeadRoleBranchTest(unittest.TestCase):
    """C-14：QA 认 # 复核报告 / # 交付；其余只认 # 交付；AR 另认 # 裁定。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c14_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def _doc(self, name: str, first_line: str) -> Path:
        p = self.tmp / name
        p.write_text(first_line + "\n\nbody\n", encoding="utf-8")
        return p

    def test_qa_review_report_head_accepted(self):
        self.assertTrue(orchestrator.validate_deliverable_head(
            self._doc("复核报告-DS-QA-980-x.md", "# 复核报告：DS-QA-980"), "DS-QA-980"))

    def test_qa_deliverable_head_accepted(self):
        """QA 卡若交付件名为 交付-*，首行 # 交付 也应过（C-14 要求「或」）。"""
        self.assertTrue(orchestrator.validate_deliverable_head(
            self._doc("交付-DS-QA-981-x.md", "# 交付：DS-QA-981"), "DS-QA-981"))

    def test_dev_deliverable_with_review_report_head_rejected(self):
        """dev 卡：交付件名为 交付-*，首行写成 # 复核报告 → 不过（角色隔离）。

        注：dev 卡的可找件前缀只有 `交付-`，故「dev + 复核报告 首行」在真实路径上
        只会以「交付-* 文件 + 错误首行」的形态出现，此处正是该形态。
        """
        self.assertFalse(orchestrator.validate_deliverable_head(
            self._doc("交付-DS-DEV-982-x.md", "# 复核报告：DS-DEV-982"), "DS-DEV-982"))

    def test_ar_ruling_head_accepted(self):
        self.assertTrue(orchestrator.validate_deliverable_head(
            self._doc("裁定-DS-AR-983-x.md", "# 裁定：DS-AR-983"), "DS-AR-983"))


# ══════════════════════════ C-15 · monitor 缺 repo-root 不误判死 ══════════════════════════

class C15MonitorRepoRootTest(unittest.TestCase):
    """C-15：route_round 缺 repo_root 且需校验 patch → skipped（不 failed）+ exit≠0。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c15_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        sys.path.insert(0, str(_REPO / "scripts"))
        import queue_monitor
        self.qm = queue_monitor
        self.q = qt.Queue(self.tmp)
        self.q.outbox.mkdir(parents=True, exist_ok=True)
        self.q.pm_inbox.mkdir(parents=True, exist_ok=True)
        self.q.bad.mkdir(parents=True, exist_ok=True)

    def test_skipped_not_failed_when_repo_root_missing(self):
        # 造一张已盖章的 dev 票
        d = self.q.outbox / "DS-DEV-990.1"
        d.mkdir(parents=True)
        (d / "DONE_DS-DEV-990.md").write_text(
            "---\ntask_id: DS-DEV-990\nstage: dev\nrole: dev\n---\n\n# 完成\n",
            encoding="utf-8")
        (d / "patch-DS-DEV-990-x.patch").write_text("diff --git a/x b/x\n", encoding="utf-8")

        recs = self.qm.route_round(self.q, None, None, dry_run=True)
        self.assertEqual(len(recs), 1)
        self.assertTrue(recs[0].get("skipped"), recs[0])
        self.assertIsNone(recs[0]["ok"], "skipped 不应判 ok=True/False")
        self.assertIn("repo-root", recs[0].get("note", ""))

    def test_main_returns_nonzero_on_skipped(self):
        # main() 在缺 repo-root 且有待体检票时 exit≠0
        d = self.q.outbox / "DS-DEV-991.1"
        d.mkdir(parents=True)
        (d / "DONE_DS-DEV-991.md").write_text(
            "---\ntask_id: DS-DEV-991\nstage: dev\nrole: dev\n---\n\n# 完成\n",
            encoding="utf-8")
        (d / "patch-DS-DEV-991-x.patch").write_text("diff --git a/x b/x\n", encoding="utf-8")
        rc = self.qm.main(["--queue-root", str(self.tmp), "--no-spawn", "--dry-run"])
        self.assertNotEqual(rc, 0, "缺 repo-root 跳过 patch 校验时应 exit≠0 告警")


if __name__ == "__main__":
    unittest.main()