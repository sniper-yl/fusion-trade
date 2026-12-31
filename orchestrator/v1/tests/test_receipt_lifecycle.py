#!/usr/bin/env python3
"""DS-DEV-736 回执生命周期 + 租约续期 + 状态单一来源（沙箱票盘，零真盘写入）。"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))
sys.path.insert(0, str(_V1))
import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402
import ticket_bridge  # noqa: E402

MATRIX = """## Evidence Matrix
| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | pytest -q | 1 passed | out.txt | 1798704220 | 100 | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| E2 | pytest -q | 1 passed | out.txt | 1798704220 | 100 | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| E3 | pytest -q | 1 passed | out.txt | 1798704220 | 100 | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| E4 | pytest -q | 1 passed | out.txt | 1798704220 | 100 | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| E5 | pytest -q | 1 passed | out.txt | 1798704220 | 100 | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
"""
THREE = "数据口径声明\n指标来源声明\n未成交·未执行记录声明\n"


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="receipt_lifecycle_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.q = qt.Queue(self.tmp / "queue")
        for d in self.q.dirs():
            d.mkdir(parents=True, exist_ok=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()

    def claimed(self, tid="DS-QA-990", role="qa", stage="test", attempt=1, **extra):
        fm = {"tid": tid, "role": role, "stage": stage, "priority": "P1",
              "attempt": str(attempt), "pointer": "派单.md",
              "claimant": extra.pop("claimant", "hand@test"),
              "lease_until": extra.pop("lease_until", "2999-01-01T00:00:00+08:00")}
        fm.update(extra)
        p = self.q.claimed_role(role) / f"{tid}.{attempt}.md"
        qt.write_ticket(p, fm, "# 待办\n")
        return p

    def qa_doc(self, tid="DS-QA-990", attempt=1, body=None):
        d = self.q.outbox / f"{tid}.{attempt}"
        d.mkdir(parents=True, exist_ok=True)
        text = body if body is not None else (
            f"# 复核报告：{tid}\n\n结论：PASS\n{THREE}\n{MATRIX}\n" + "证据说明。\n" * 30)
        (d / f"复核报告-{tid}-测试.md").write_text(text, encoding="utf-8")
        return d

    def seal_args(self, tid="DS-QA-990", **kw):
        base = dict(queue_root=str(self.q.root), tid=tid, role=None, stage=None,
                    repo_root=str(self.repo), baseline=None, segment=None)
        base.update(kw)
        return SimpleNamespace(**base)

    def done_file(self, tid, attempt, stage="dev", role="dev", fm_attempt=True,
                  status="done", body="# DONE\n"):
        d = self.q.outbox / f"{tid}.{attempt}"
        d.mkdir(parents=True, exist_ok=True)
        fm = {"task_id": tid, "tid": tid, "role": role, "stage": stage,
              "status": status}
        if fm_attempt:
            fm["attempt"] = str(attempt)
        qt.write_ticket(d / f"DONE_{tid}.md", fm, body)
        return d


class SealLifecycle(Sandbox):
    def test_seal_success_archives_same_attempt_bad_and_old_receipt(self):
        self.claimed()
        d = self.qa_doc()
        (self.q.bad / "DS-QA-990.1.md").write_text("# 退件 旧\n", encoding="utf-8")
        qt.write_ticket(d / "DONE_DS-QA-990.md",
                        {"tid": "DS-QA-990", "role": "qa", "stage": "test",
                         "attempt": "0", "status": "done"}, "# 旧回执\n")
        self.assertEqual(qt.cmd_seal(self.seal_args()), 0)
        self.assertFalse((self.q.bad / "DS-QA-990.1.md").exists())
        arch = list((self.q.state / "archive" / "DS-QA-990.1").glob("*.md"))
        self.assertGreaterEqual(len(arch), 2)  # 退件 + 旧回执，保留审计不删
        fm, _ = qt.split_frontmatter((d / "DONE_DS-QA-990.md").read_text("utf-8"))
        self.assertEqual((fm["attempt"], fm["status"]), ("1", "done"))
        sess = self.repo / "orchestrator/v1/sessions/qa/DONE_DS-QA-990.md"
        sfm, _ = qt.split_frontmatter(sess.read_text("utf-8"))
        self.assertEqual(sfm["attempt"], "1")
        # 重复 seal 幂等：不再产生 bad，有效回执仍恰好一份在活动盘
        self.assertEqual(qt.cmd_seal(self.seal_args()), 0)
        self.assertFalse((self.q.bad / "DS-QA-990.1.md").exists())

    def test_seal_form_only_failure_not_counted(self):
        self.claimed()
        self.qa_doc(body=f"# 复核报告：DS-QA-990\n\n{MATRIX}\n" + "说明。\n" * 30)
        self.assertEqual(qt.cmd_seal(self.seal_args()), 1)  # 缺三必答=纯形式
        fm, _ = qt.split_frontmatter(
            (self.q.claimed_role("qa") / "DS-QA-990.1.md").read_text("utf-8"))
        self.assertEqual(fm.get("seal_fail_count", "0"), "0")

    def test_classify_form_vs_substance(self):
        form = [{"item": "三必答声明三字段", "ok": False, "detail": "缺"},
                {"item": "Evidence Matrix 七列(E1–E5)", "ok": False,
                 "detail": "Evidence Matrix 后无合规七列表头"}]
        subs = [{"item": "Evidence Matrix 七列(E1–E5)", "ok": False,
                 "detail": "E1 MD5 占位符：'TBD'"},
                {"item": "patch 可应用（基线 --check）", "ok": False, "detail": "rc=1"}]
        f, s = qt.split_form_substance(form + subs)
        self.assertEqual(len(f), 2)
        self.assertEqual(len(s), 2)


class RouteLifecycle(Sandbox):
    def _route(self, results):
        with mock.patch.object(qt, "check_delivery", return_value=results):
            return qm.route_round(self.q, self.repo, None, False)

    def test_form_only_route_accepted_not_bad(self):
        self.claimed(tid="DS-DEV-990", role="dev", stage="dev")
        self.done_file("DS-DEV-990", 1)
        out = self._route([{"item": "三必答声明三字段", "ok": False, "detail": "缺"}])
        self.assertTrue(out[0]["ok"])
        self.assertEqual(out[0]["form_failed"], ["三必答声明三字段"])
        self.assertFalse((self.q.bad / "DS-DEV-990.1.md").exists())

    def test_handwritten_done_substance_fail_held_then_bad_at_limit(self):
        claim = self.claimed(tid="DS-DEV-990", role="dev", stage="dev")
        self.done_file("DS-DEV-990", 1)  # 无 manifest/盖章标记 = 手写
        fail = [{"item": "patch 可应用（基线 --check）", "ok": False, "detail": "rc=1"}]
        for i in (1, 2):
            out = self._route(fail)
            self.assertTrue(out[0].get("held"), out)
            self.assertTrue(claim.exists())
            self.assertFalse((self.q.bad / "DS-DEV-990.1.md").exists())
        out = self._route(fail)  # 第 3 次达上限 → bad
        self.assertTrue((self.q.bad / "DS-DEV-990.1.md").exists())
        self.assertFalse(claim.exists())

    def test_sealed_substance_fail_still_bad(self):
        claim = self.claimed(tid="DS-DEV-990", role="dev", stage="dev")
        d = self.done_file("DS-DEV-990", 1)
        (d / ".accepted_manifest.json").write_text("[]", encoding="utf-8")
        out = self._route([{"item": "patch 可应用（基线 --check）",
                            "ok": False, "detail": "rc=1"}])
        self.assertFalse(out[0]["ok"])
        self.assertTrue((self.q.bad / "DS-DEV-990.1.md").exists())
        self.assertFalse(claim.exists())

    def test_route_skipped_alerts_not_silent(self):
        self.done_file("DS-DEV-990", 1)
        out = qm.route_round(self.q, None, None, False)
        self.assertTrue(out[0]["skipped"] and out[0]["alert"])
        log = "".join(p.read_text("utf-8") for p in self.q.log.glob("*.jsonl"))
        self.assertIn("route_skipped", log)
        self.assertIn("report_pm", log)

    def test_stale_outbox_does_not_void_newer_claimed(self):
        claim4 = self.claimed(tid="DS-DEV-990", role="dev", stage="dev", attempt=4)
        self.done_file("DS-DEV-990", 3)
        out = self._route([{"item": "mock", "ok": True, "detail": "ok"}])
        self.assertTrue(out[0].get("stale_receipt") and out[0]["alert"])
        self.assertTrue(claim4.exists())
        self.assertFalse((self.q.pm_inbox / "DS-DEV-990.md").exists())

    def test_unprovable_receipt_held_not_bad(self):
        claim = self.claimed(tid="DS-DEV-990", role="dev", stage="dev")
        self.done_file("DS-DEV-990", 1, fm_attempt=False)
        out = self._route([{"item": "mock", "ok": True, "detail": "ok"}])
        self.assertTrue(out[0].get("stale_receipt"))
        self.assertTrue(claim.exists())
        self.assertFalse((self.q.bad / "DS-DEV-990.1.md").exists())


class LeaseRenewal(Sandbox):
    def test_heartbeat_fresh_renews_expired_lease(self):
        state = self.tmp / "state"
        state.mkdir()
        (state / "qa-a1.heartbeat").write_text(f"{time.time():.6f}\n", encoding="utf-8")
        claim = self.claimed(claimant="sid-qa-a1",
                             lease_until="2020-01-01T00:00:00+08:00")
        with mock.patch.dict(os.environ, {"FT_CODEBUDDY_STATE_DIR": str(state)}):
            out = qm.lease_renew_round(self.q, dry_run=False)
            self.assertEqual(len(out), 1)
            fm, _ = qt.split_frontmatter(claim.read_text("utf-8"))
            self.assertGreater(fm["lease_until"], "2020-01-01")
            self.assertEqual(fm["lease_renew_count"], "1")
            # 心跳过期后不再续期
            (state / "qa-a1.heartbeat").write_text(
                f"{time.time() - qm.HEARTBEAT_TTL_S - 60:.6f}\n", encoding="utf-8")
            fm["lease_until"] = "2020-01-01T00:00:00+08:00"
            qt.write_ticket(claim, fm, "# 待办\n")
            self.assertEqual(qm.lease_renew_round(self.q, dry_run=False), [])


class StateSingleSource(Sandbox):
    def test_current_attempt_ignores_outbox_history(self):
        # SL-DE-155 形态：outbox .3 旧交付在案、无活动票 → 新轮次 .4
        self.done_file("SL-DE-990", 3, role="de")
        (self.q.bad / "SL-DE-990.1.md").write_text("# 退件\n", encoding="utf-8")
        self.assertEqual(
            ticket_bridge.current_attempt(self.q.root, "SL-DE-990", "dev"), 4)
        task = {"task_id": "SL-DE-990", "state": "dev", "role": "DE"}
        res = ticket_bridge.reconcile(
            self.q.root, task, "dev", role="de", pointer="派单.md",
            fixture=False, done_landed=False, blocked=False)
        self.assertTrue(res["issued"] and res["attempt"] == 4)
        self.assertTrue((self.q.inbox / "SL-DE-990.4.md").exists())
        # 活动票 .4 在案 → 当前轮次就是 .4，不被 outbox .3 拉回
        self.assertEqual(
            ticket_bridge.current_attempt(self.q.root, "SL-DE-990", "dev"), 4)

    def test_done_landed_current_attempt_aware(self):
        sess = self.tmp / "DONE_SL-DE-990.md"
        qt.write_ticket(sess, {"tid": "SL-DE-990", "stage": "dev",
                               "attempt": "3", "status": "done"}, "# 旧\n")
        # 无活动票：旧 DONE 不阻断新轮次
        self.assertFalse(ticket_bridge.done_landed_current(
            self.q.root, sess, "SL-DE-990", "dev"))
        self.claimed(tid="SL-DE-990", role="de", stage="dev", attempt=4)
        # 活动票 .4 + DONE .3：跨轮不算本轮交付
        self.assertFalse(ticket_bridge.done_landed_current(
            self.q.root, sess, "SL-DE-990", "dev"))
        qt.write_ticket(sess, {"tid": "SL-DE-990", "stage": "dev",
                               "attempt": "4", "status": "done"}, "# 本轮\n")
        self.assertTrue(ticket_bridge.done_landed_current(
            self.q.root, sess, "SL-DE-990", "dev"))


if __name__ == "__main__":
    unittest.main()
