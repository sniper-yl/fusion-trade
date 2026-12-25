#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_dev362_auto_issue.py —— DS-DEV-362 阶段→待办票自动出票定向回归

覆盖派单 §三 验收门槛与反例：
  E1 全新隔离系统线模拟单：立卡→advance 首次执行 PENDING，**未预置票、未手工发票** →
     同轮次自动生成 1 张有效票（单号/角色/阶段/指针正确）；PENDING 在但票缺 → 下次 advance 补齐。
  E2 正常执行后退回返工 / 暂缓恢复：当前轮次各只 1 张；旧轮次记录保留（void），旧票不吞新轮次；
     同单两轮次可区分。
  E3 重复 advance / 并发 / 中断重入：同轮次仅 1 张有效票、1 个成功领取者；中断恢复不丢不重。
  E4 独立沙箱完整入口：骨架投 PENDING→自动出票→**真值班员 CLI** 发现→**隔离进程真 claim CLI** 领取。
  E5 票与真工具链兼容：自动出票的票可被真 `queue_ticket.py status/claim` 消费（格式/字段零漂移）。
  N1–N4 反例：审批段 / 终态 / 暂缓 / 夹具 / 无指针 / 开发卡冒充 QA，一律不出票。

运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev362_auto_issue.py -v
隔离：全部在临时根；显式 --queue-root 指向沙箱票盘，禁回落正式票盘。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import safeio  # noqa: E402
import orchestrator  # noqa: E402
import ticket_bridge  # noqa: E402
import three_read  # noqa: E402
import v1bridge  # noqa: E402

SCRIPTS = Path(safeio.REPO_ROOT) / "scripts"
TID = "DS-DEV-963"   # 合成单，全仓零命中
QA_TID = "DS-QA-963"


class Sandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_d362_")
        self.root = Path(self._tmp.name)
        for rel in ("state/hold", "state/claims", "state/done_inbox",
                    "tasks/inbox", "tasks/check", "tasks/dev", "tasks/test",
                    "tasks/pm-review", "tasks/test-review", "tasks/done",
                    "config", "sessions/dev", "sessions/qa", "sessions/de",
                    "sessions/ar", "虚拟团队/流转"):
            (self.root / rel).mkdir(parents=True, exist_ok=True)
        flow = self.root / "虚拟团队" / "流转"
        self.flow = flow
        # 沙箱票盘（六区 + claimed 各角色）
        self.qroot = flow / "_queue"
        for rel in ("inbox", "outbox", "bad", "pm_inbox", "_log", "_state/void",
                    "claimed/dev", "claimed/qa", "claimed/de", "claimed/ar"):
            (self.qroot / rel).mkdir(parents=True, exist_ok=True)
        auth = dict(three_read.AUTHORITY)
        auth["flow"] = flow
        patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(orchestrator, "FLOW_DIR", flow),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
            mock.patch.object(three_read, "AUTHORITY", auth),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)

    # ---- 夹具 ----
    def add_card(self, tid, state, role="DEV", line="DS", **extra):
        card = {
            "task_id": tid, "index_row": 963, "role": role, "line": line,
            "title": "", "state": state,
            "created_at": "2026-12-25T00:00:00Z",
            "history": [
                {"event": "create", "to": "inbox", "at": "2026-12-25T00:00:00Z"},
                {"event": "sync", "to": state, "at": "2026-12-25T00:00:01Z"},
            ],
            "pending_at": {},
        }
        card.update(extra)
        p = self.root / "tasks" / state / f"{tid}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        return p

    def add_dispatch(self, tid, suffix="夹具-开发"):
        p = self.flow / f"派单-{tid}-{suffix}.md"
        p.write_text(f"# 派单：{tid}\n\n夹具派单（仅指针解析用）。\n", encoding="utf-8")
        return p

    def qt(self):
        return ticket_bridge._qt()

    def inbox(self):
        return sorted((self.qroot / "inbox").glob("*.md"))

    def void(self, tid):
        return sorted((self.qroot / "_state" / "void").glob(f"{tid}.*.md"))

    def read(self, p):
        return self.qt().read_ticket(p)

    def advance(self, only=TID, **over):
        ns = mock.Mock(cmd="advance", only=only)
        ns.queue_root = str(self.qroot)
        for k, v in over.items():
            setattr(ns, k, v)
        with mock.patch.object(orchestrator, "three_read") as tr, \
             mock.patch.object(orchestrator.sm, "selfcheck", return_value=[]), \
             mock.patch.object(orchestrator.sm, "is_compatible", return_value=True):
            tr.check.return_value = {
                "ok": True, "reasons": [], "warnings": [],
                "checked_at": "2026-12-25T00:00:00Z",
                "snapshot": {},  # 无索引词；is_compatible 恒 True → 不做 index 对齐
            }
            tr.AUTHORITY = {"state_def": Path("/nonexistent")}
            return orchestrator.cmd_advance(ns)


# --------------------------------------------------------------------------- #
# E1 全新单自动出票 + gap-fill
# --------------------------------------------------------------------------- #
class TestE1AutoIssue(Sandbox):
    def test_e1_fresh_check_stage_issues_exactly_one_ticket(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.assertEqual(self.inbox(), [], "前置：未预置任何票")
        self.advance()
        files = self.inbox()
        self.assertEqual(len(files), 1, [f.name for f in files])
        t = self.read(files[0])
        self.assertEqual(t["tid"], TID)
        self.assertEqual(t["role"], "dev")
        self.assertEqual(t["stage"], "check")
        self.assertEqual(t["attempt"], "1")
        self.assertEqual(t["created_by"], "orchestrator")
        self.assertTrue(t["pointer"].endswith(f"派单-{TID}-夹具-开发.md"))
        # 骨架旧行为不变：PENDING 也照常投
        self.assertTrue((self.root / "sessions" / "dev" / f"PENDING_{TID}.md").is_file())

    def test_e1_gap_fill_pending_exists_without_ticket(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        pend = self.root / "sessions" / "dev" / f"PENDING_{TID}.md"
        pend.write_text(f"---\ntask_id: {TID}\nstage: check\nrole: dev\n---\n旧件\n",
                        encoding="utf-8")
        self.assertEqual(self.inbox(), [], "前置：只有 PENDING、没有票")
        self.advance()
        self.assertEqual(len(self.inbox()), 1, "PENDING 在但票缺 → 下次 advance 必须补票")


# --------------------------------------------------------------------------- #
# E2 返工 / 暂缓恢复的轮次切分
# --------------------------------------------------------------------------- #
class TestE2ReworkRounds(Sandbox):
    def test_e2_rework_new_round_old_voided(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.advance()
        first = self.read(self.inbox()[0])
        a1 = int(first["attempt"])
        # 真实退回入口：cmd_accept/cmd_sign 打回开发用的正是 move_task(..., "dev")
        orchestrator.move_task(TID, "dev", event="reject_back_to_dev")
        self.advance()
        files = self.inbox()
        self.assertEqual(len(files), 1, [f.name for f in files])
        second = self.read(files[0])
        self.assertEqual(second["stage"], "dev")
        self.assertGreater(int(second["attempt"]), a1, "返工必须是新轮次")
        voided = self.void(TID)
        self.assertEqual(len(voided), 1, "旧轮次票保留在 _state/void")
        self.assertEqual(self.read(voided[0])["status"], "void")
        self.assertIn("superseded_by_round", self.read(voided[0])["void_reason"])

    def test_e2b_suspend_voids_then_resume_new_round(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.advance()
        a1 = int(self.read(self.inbox()[0])["attempt"])
        # 暂缓：卡移回 inbox（派单 §零「卡 inbox、pending_at 空」）
        orchestrator.move_task(TID, "inbox", event="suspend")
        self.advance()
        self.assertEqual(self.inbox(), [], "暂缓后残留 inbox 票必须作废，不得被投递")
        self.assertEqual(len(self.void(TID)), 1)
        # 恢复：回 check → 新轮次
        orchestrator.move_task(TID, "check", event="resume")
        self.advance()
        files = self.inbox()
        self.assertEqual(len(files), 1)
        self.assertGreater(int(self.read(files[0])["attempt"]), a1, "恢复只新轮次有效")


# --------------------------------------------------------------------------- #
# E3 幂等 / 并发 / 中断重入
# --------------------------------------------------------------------------- #
class TestE3Idempotency(Sandbox):
    def test_e3_repeat_advance_no_duplicate(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.advance()
        self.advance()
        self.advance()
        self.assertEqual(len(self.inbox()), 1, "重复 advance 同轮次只 1 张")

    def test_e3_concurrent_ensure_only_one_wins(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        ptr = "虚拟团队/流转/派单-DS-DEV-963-夹具-开发.md"
        results = []

        def worker(i):
            results.append(ticket_bridge.ensure_ticket(
                self.qroot, tid=TID, role="dev", stage="check", attempt=1, pointer=ptr))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(len(self.inbox()), 1, "并发 8 次只应落 1 张（O_EXCL 原子去重）")
        self.assertEqual(sum(1 for r in results if r["status"] == "issued"), 1)

    def test_e3_interruption_after_pending_recovers_without_dup(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        # 模拟中断：PENDING 已投、票未出
        (self.root / "sessions" / "dev" / f"PENDING_{TID}.md").write_text(
            f"---\ntask_id: {TID}\nstage: check\nrole: dev\n---\n", encoding="utf-8")
        self.advance()  # 恢复：补票
        self.advance()  # 再跑：不重
        self.assertEqual(len(self.inbox()), 1)


# --------------------------------------------------------------------------- #
# E4 值班员真 CLI 发现 + 隔离进程真 claim
# --------------------------------------------------------------------------- #
class TestE4EndToEnd(Sandbox):
    def test_e4_monitor_detects_and_isolated_process_claims(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.advance()
        self.assertEqual(len(self.inbox()), 1)
        # ① 值班员（真 CLI，独立进程，--dry-run 只算不写）发现该角色有票
        mon = subprocess.run(
            [sys.executable, str(SCRIPTS / "queue_monitor.py"),
             "--queue-root", str(self.qroot), "--dry-run", "--json"],
            capture_output=True, text=True, cwd=str(self.root))
        self.assertEqual(mon.returncode, 0, mon.stderr)
        summary = json.loads(mon.stdout)
        roles = {w["role"] for w in summary.get("would_poll", [])}
        self.assertIn("dev", roles, f"值班员应发现 dev 有票：{summary}")
        # ② 隔离执行进程：真 claim CLI 领取（同盘 os.replace 原子）
        cl = subprocess.run(
            [sys.executable, str(SCRIPTS / "queue_ticket.py"),
             "--queue-root", str(self.qroot), "claim",
             "--role", "dev", "--claimant", "isolated-exec-362"],
            capture_output=True, text=True)
        self.assertEqual(cl.returncode, 0, cl.stderr)
        claimed = list((self.qroot / "claimed" / "dev").glob(f"{TID}.*.md"))
        self.assertEqual(len(claimed), 1, "真 claim 应把票移到 claimed/dev")
        logs = list((self.qroot / "_log").glob("*.jsonl"))
        self.assertTrue(logs, "_log 应有审计行")
        text = "\n".join(p.read_text(encoding="utf-8") for p in logs)
        self.assertIn('"claim"', text, "审计须记录 claim 行")


# --------------------------------------------------------------------------- #
# E5 票与真工具链兼容（自动出票可被真 CLI 消费）
# --------------------------------------------------------------------------- #
class TestE5ToolchainCompat(Sandbox):
    def test_e5_issued_ticket_consumable_by_real_status_and_claim(self):
        self.add_card(TID, "check")
        self.add_dispatch(TID)
        self.advance()
        # status 真 CLI 读到该票
        st = subprocess.run(
            [sys.executable, str(SCRIPTS / "queue_ticket.py"),
             "--queue-root", str(self.qroot), "status"],
            capture_output=True, text=True)
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertIn(TID, st.stdout)
        # claim 真 CLI 成功领取
        cl = subprocess.run(
            [sys.executable, str(SCRIPTS / "queue_ticket.py"),
             "--queue-root", str(self.qroot), "claim", "--role", "dev"],
            capture_output=True, text=True)
        self.assertEqual(cl.returncode, 0, cl.stderr)
        self.assertEqual(len(list((self.qroot / "claimed" / "dev").glob(f"{TID}.*.md"))), 1)


# --------------------------------------------------------------------------- #
# N1–N4 反例：一律不出票
# --------------------------------------------------------------------------- #
class TestN4NoTicketCases(Sandbox):
    def _assert_no_ticket(self):
        self.assertEqual(self.inbox(), [], "该场景不得出票")

    def test_n1_approval_stage_no_ticket(self):
        self.add_card(TID, "pm-review")
        self.add_dispatch(TID)
        self.advance()
        self._assert_no_ticket()

    def test_n2_terminal_done_no_ticket_and_voids_residual(self):
        self.add_card(TID, "done")
        self.add_dispatch(TID)
        # 预置一张残留 inbox 票 → 终态应作废
        fm = self.qt().make_ticket_fm(TID, "dev", "check", "P0", 1,
                                      "虚拟团队/流转/派单-DS-DEV-963-夹具-开发.md", "seed")
        self.qt().write_ticket(self.qroot / "inbox" / f"{TID}.1.md", fm, "seed")
        self.advance()
        self._assert_no_ticket()
        self.assertEqual(len(self.void(TID)), 1, "终态残留票应作废保留审计")

    def test_n3_fixture_task_no_ticket(self):
        self.add_card(TID, "check", index_override="tests/fixtures/DS-DEV-963.json")
        self.add_dispatch(TID)
        self.advance()
        self._assert_no_ticket()

    def test_n3b_suspended_inbox_no_ticket(self):
        self.add_card(TID, "inbox")
        self.add_dispatch(TID)
        self.advance()
        self._assert_no_ticket()

    def test_n4a_missing_dispatch_pointer_no_ticket(self):
        self.add_card(TID, "check")  # 无派单件
        self.advance()
        self._assert_no_ticket()

    def test_n4b_dev_card_at_test_stage_cannot_impersonate_qa(self):
        self.add_card(TID, "test", role="DEV")  # 开发卡走到 test（不该发生，防御）
        self.add_dispatch(TID, suffix="R11-夹具")
        self.advance()
        self._assert_no_ticket()


if __name__ == "__main__":
    unittest.main()
