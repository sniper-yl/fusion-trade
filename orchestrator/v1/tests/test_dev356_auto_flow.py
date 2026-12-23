#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_dev356_auto_flow.py —— DS-DEV-356 自动流转实现单测

覆盖派单 §三 验收门槛 E1–E9：
  E1 agents.yaml dev 链恢复为 [zcode_oneshot, zcode_app, fs_queue]（两行启用 + 恢复口径注释保留）
  E2 PENDING front-matter 含 pointer_path；解析不到派单 → 跳过该卡 + 告警「dispatch 待补」（不猜路径）
  E3 claims 三态：O_EXCL 创建 / ttl 7200 过期接管 / 心跳新鲜冲突跳过 / 同 nonce 续期
  E4 结构门：缺章节/缺件 → L2 退回，**不产 PASS/FAIL**（verdict 恒 None）
  E5 F8 单层判定：pm-review/test-review 卡片态不判 drift；冲突样本取卡片 stage（不 hold）
  E6 L0–L4 各 ≥1 次故障注入
  E7 单卡 L4 停单时其余在途卡继续推进（隔离实证）
  E8 幂等：nonce 生效（dedup 窗口内重投换指纹）；claim 心跳续期生效
  E9 零越权：受控六词 / R11 语义 / 三读一核 / sign / 索引写入分权 零改动（diff 可证）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_dev356_auto_flow
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import claims  # noqa: E402
import levels  # noqa: E402
import orchestrator  # noqa: E402
import safeio  # noqa: E402
import state_map as sm  # noqa: E402
import structure_gate  # noqa: E402
import three_read  # noqa: E402
import v1bridge  # noqa: E402
import wakeup  # noqa: E402
from adapters.base import DeliveryResult  # noqa: E402

T0 = datetime(2026, 12, 23, 0, 0, 0, tzinfo=timezone.utc)
# D1（C-2 测试隔离）：合成单号，禁与真实卡同字。
# 选 DS-DEV-956 而非 DS-TEST-356：state_map.TASK_ID_RE 只认 DS/SL + DE|DEV|QA|AR，
# `DS-TEST-*` 会被 TASK_ID_RE 拒（实测），故用合法且当前全仓零命中的 956。
TID = "DS-DEV-956"


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class FakeAdapter:
    """假适配器：记录调用，可配置 ok/retryable。"""

    def __init__(self, name: str, *, ok: bool = True, retryable: bool = True):
        self.name = name
        self.ok = ok
        self.retryable = retryable
        self.calls: list[tuple] = []

    def deliver(self, role, task_id, pointer_path, stage):
        self.calls.append((role, task_id, pointer_path, stage))
        return DeliveryResult(ok=self.ok, channel=self.name,
                              detail="fake", retryable=self.retryable)


class Sandbox(unittest.TestCase):
    """隔离 v1_root 到临时目录（safeio.V1_ROOT 打补丁，实盘零触碰）。

    D1（C-2）补丁：**只 patch safeio.V1_ROOT 不够** —— orchestrator / v1bridge 在
    import 期把 `V1_ROOT / "tasks" | "sessions" | "state"` 绑定成模块级常量，
    `orchestrator.V1_ROOT` 与 `three_read.AUTHORITY["flow"]` 同理。
    故 setUp 内把各模块的模块级常量一并 rebind 到沙箱，确保测试零真盘写入。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_d356_")
        self.root = Path(self._tmp.name)
        for rel in ("state/hold", "state/claims", "tasks/check", "tasks/dev",
                    "tasks/test", "tasks/pm-review", "tasks/test-review", "tasks/done",
                    "config", "sessions/dev", "sessions/qa",
                    "虚拟团队/流转"):
            (self.root / rel).mkdir(parents=True, exist_ok=True)
        flow = self.root / "虚拟团队" / "流转"
        # three_read.AUTHORITY 是模块级 dict（非动态解析），复制一份改 flow，避免改真值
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

    # ---- 夹具 -------------------------------------------------------------

    def add_hold(self, tid: str, kind: str = "await_done", *, name: str | None = None) -> Path:
        p = self.root / "state" / "hold" / (name or f"{tid}.md")
        p.write_text(f"# HOLD：{tid}（索引 #900）\n\n"
                     f"- 时间：2026-12-23T00:00:00Z｜类型：{kind}\n"
                     "- 处置：停在该态，禁自动推进/禁伪造\n\n## 原因\n- 夹具\n",
                     encoding="utf-8")
        return p

    def add_card(self, tid: str, state: str, *, row: int = 900, role: str = "DEV") -> Path:
        p = self.root / "tasks" / state / f"{tid}.json"
        p.write_text(json.dumps({
            "task_id": tid, "index_row": row, "role": role, "line": "DS",
            "title": "夹具", "state": state, "history": [],
            "last_check": {"index_word": "已派发"}, "pending_at": {},
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return p

    def jsonl(self, rel: str) -> list[dict]:
        p = self.root / rel
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    def run_wakeup(self, chain, *, now=None, env=None) -> int:
        params = {"repeat_sec": 900, "backoff": 2, "max_wakes": 3,
                  "upgrade_after_min": 45, "digest_sec": 10800}
        with mock.patch.object(wakeup.loader, "load_chain", return_value=(list(chain), [])), \
             mock.patch.object(wakeup.loader, "load_wakeup", return_value=(params, [])), \
             mock.patch.object(wakeup.loader, "probe_session_alive",
                               return_value=ProbeOk()), \
             mock.patch.dict("os.environ", env or {}, clear=False), \
             contextlib.redirect_stdout(io.StringIO()):
            return wakeup.run(now=now or T0)


class ProbeOk:
    status = "running"


# ---------------------------------------------------------------- E1
class TestE1DevChain(unittest.TestCase):
    """E1：agents.yaml dev 链 = [zcode_oneshot, zcode_app, fs_queue]，恢复口径注释保留。"""

    def test_dev_chain_restored(self):
        import yaml
        cfg = yaml.safe_load((BASE / "config" / "agents.yaml").read_text(encoding="utf-8"))
        types = [a["type"] for a in cfg["roles"]["dev"]["adapters"]]
        self.assertEqual(types, ["zcode_oneshot", "zcode_app", "fs_queue"])

    def test_restore_note_kept(self):
        txt = (BASE / "config" / "agents.yaml").read_text(encoding="utf-8")
        self.assertIn("恢复口径", txt)
        self.assertIn("已按口径恢复", txt)

    def test_other_chains_untouched(self):
        import yaml
        cfg = yaml.safe_load((BASE / "config" / "agents.yaml").read_text(encoding="utf-8"))
        for role in ("pm", "qa", "ar", "de", "guardian", "supervisor"):
            types = [a["type"] for a in cfg["roles"][role]["adapters"]]
            self.assertEqual(types[-1], "fs_queue", role)
        self.assertEqual([a["type"] for a in cfg["roles"]["pm"]["adapters"]],
                         ["zcode_oneshot", "zcode_app", "orca_cli", "fs_queue"])


# ---------------------------------------------------------------- E2
class TestE2PointerPath(Sandbox):
    """E2：PENDING front-matter 含 pointer_path；派单解析不到 → 跳过 + 告警，不猜路径。"""

    def _flow_with_dispatch(self, name: str) -> Path:
        flow = self.root / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        (flow / name).write_text("# 派单：x\n", encoding="utf-8")
        return flow

    def test_pending_has_pointer_path(self):
        flow = self._flow_with_dispatch(f"派单-{TID}-某单-开发.md")
        with mock.patch.object(orchestrator, "FLOW_DIR", flow), \
             mock.patch.object(safeio, "REPO_ROOT", self.root):
            task = {"task_id": TID, "state": "dev", "role": "DEV"}
            ok = orchestrator.ensure_pending(task, "dev")
        self.assertTrue(ok)
        p = self.root / "sessions" / "dev" / f"PENDING_{TID}.md"
        text = p.read_text(encoding="utf-8")
        self.assertIn("pointer_path:", text)
        self.assertIn(f"派单-{TID}-某单-开发.md", text)

    def test_missing_dispatch_leaves_pointer_empty_and_alarms(self):
        """骨架侧（两段判据①）：派单件未落盘 → 照旧投 PENDING，pointer_path 留空 + 告警待补。

        取件侧（两段判据②「PENDING 在但 pointer_path 取不到 → 跳过该卡 + L3」）
        见 test_take_side_pointer_missing_is_l3。
        """
        empty = self.root / "虚拟团队" / "流转"
        empty.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(orchestrator, "FLOW_DIR", empty), \
             mock.patch.object(safeio, "REPO_ROOT", self.root), \
             contextlib.redirect_stdout(io.StringIO()):
            ok = orchestrator.ensure_pending({"task_id": TID, "state": "dev", "role": "DEV"}, "dev")
        self.assertTrue(ok)                        # 照旧投 PENDING（既有契约 K5）
        p = self.root / "sessions" / "dev" / f"PENDING_{TID}.md"
        self.assertTrue(p.exists())
        text = p.read_text(encoding="utf-8")
        self.assertIn("pointer_path: \n", text)   # 字段在位但留空（取件侧据此判「字段缺失」）
        alarms = self.jsonl("state/alarm.jsonl")
        self.assertTrue(any("dispatch 待补" in a["reasons"][0] for a in alarms))

    def test_take_side_pointer_missing_is_l3(self):
        """取件侧（两段判据②）：PENDING 在但 pointer_path 缺失/指不到 → 不可取、不猜路径。"""
        p = self.root / "sessions" / "dev" / f"PENDING_{TID}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\ntask_id: " + TID + "\nstage: dev\nrole: dev\n---\n\n# 待执行\n",
                     encoding="utf-8")
        res = structure_gate.check_pending_pointer(p, repo_root=self.root)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "字段缺失")

        p.write_text("---\ntask_id: " + TID + "\npointer_path: 虚拟团队/流转/派单-x.md\n---\n",
                     encoding="utf-8")
        res2 = structure_gate.check_pending_pointer(p, repo_root=self.root)
        self.assertFalse(res2["ok"])
        self.assertEqual(res2["reason"], "路径不存在")

        good = self.root / "虚拟团队" / "流转" / "派单-x.md"
        good.parent.mkdir(parents=True, exist_ok=True)
        good.write_text("# 派单\n", encoding="utf-8")
        p.write_text("---\ntask_id: " + TID +
                     "\npointer_path: 虚拟团队/流转/派单-x.md\n---\n", encoding="utf-8")
        res3 = structure_gate.check_pending_pointer(p, repo_root=self.root)
        self.assertTrue(res3["ok"], res3)


# ---------------------------------------------------------------- E3
class TestE3Claims(Sandbox):
    """E3：claims 三态 —— O_EXCL 新建 / ttl 7200 过期接管 / 心跳新鲜冲突跳过 / 同 nonce 续期。"""

    def test_acquire_creates_with_o_excl(self):
        st, rec = claims.acquire(TID, "dev", "dev", session_id="s1")
        self.assertEqual(st, claims.ACQUIRED)
        p = self.root / "state" / "claims" / f"{TID}__dev.json"
        self.assertTrue(p.exists())
        data = json.loads(p.read_text(encoding="utf-8"))
        for k in ("task_id", "stage", "role", "claimant", "claimed_at",
                  "heartbeat_at", "ttl_s", "pointer_path", "nonce"):
            self.assertIn(k, data)
        self.assertEqual(data["ttl_s"], 7200)
        self.assertEqual(data["claimant"]["session_id"], "s1")

    def test_conflict_when_fresh(self):
        claims.acquire(TID, "dev", "dev", session_id="s1")
        st, rec = claims.acquire(TID, "dev", "dev", session_id="s2")
        self.assertEqual(st, claims.CONFLICT)
        self.assertEqual(rec["claimant"]["session_id"], "s1")

    def test_takeover_when_expired(self):
        claims.acquire(TID, "dev", "dev", session_id="s1", now=T0)
        later = T0 + timedelta(seconds=7201)
        st, rec = claims.acquire(TID, "dev", "dev", session_id="s2", now=later)
        self.assertEqual(st, claims.ACQUIRED)
        self.assertTrue((self.root / "state" / "claims" / f"{TID}__dev.json").exists())
        cur = claims.read(TID, "dev")
        self.assertEqual(cur["claimant"]["session_id"], "s2")
        self.assertTrue(cur.get("takeover"))

    def test_same_nonce_extends(self):
        n = "n1"
        claims.acquire(TID, "dev", "dev", session_id="s1", nonce=n, now=T0)
        st, rec = claims.acquire(TID, "dev", "dev", session_id="s1", nonce=n,
                                 now=T0 + timedelta(seconds=60))
        self.assertEqual(st, claims.EXTENDED)
        self.assertEqual(rec["nonce"], n)

    def test_heartbeat_renews(self):
        n = "n1"
        claims.acquire(TID, "dev", "dev", nonce=n, now=T0)
        ok = claims.heartbeat(TID, "dev", n, now=T0 + timedelta(seconds=300))
        self.assertTrue(ok)
        self.assertFalse(claims.heartbeat(TID, "dev", "other", now=T0))

    def test_heartbeat_cannot_revive_expired(self):
        n = "n1"
        claims.acquire(TID, "dev", "dev", nonce=n, now=T0)
        self.assertFalse(claims.heartbeat(TID, "dev", n, now=T0 + timedelta(seconds=7201)))

    def test_release_only_owner(self):
        n = "n1"
        claims.acquire(TID, "dev", "dev", nonce=n)
        self.assertFalse(claims.release(TID, "dev", "other"))
        self.assertTrue(claims.release(TID, "dev", n))
        self.assertIsNone(claims.read(TID, "dev"))


# ---------------------------------------------------------------- E4
class TestE4StructureGate(Sandbox):
    """E4：结构门只判结构、不判 PASS/FAIL；缺章节/缺件 → L2 退回。"""

    def _dispatch(self, *, with_sections=True, with_fields=True) -> Path:
        flow = self.root / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        body = ["# 派单：x", ""]
        if with_sections:
            body += ["## §一 范围", "- 范围", "", "## §四 约束", "- 约束", ""]
        if with_fields:
            body += ["## §十 Git 结案提交锁定", "- 交付件：2 件", "- patch：x.patch", "- 基线：abc", ""]
        p = flow / f"派单-{TID}-某单-开发.md"
        p.write_text("\n".join(body), encoding="utf-8")
        return p

    def test_dispatch_ok(self):
        res = structure_gate.check_dispatch(self._dispatch())
        self.assertTrue(res["ok"], res["missing"])

    def test_dispatch_missing_sections(self):
        res = structure_gate.check_dispatch(self._dispatch(with_sections=False))
        self.assertFalse(res["ok"])
        self.assertTrue(any("§一" in m or "§四" in m for m in res["missing"]))

    def test_dispatch_missing_fields(self):
        res = structure_gate.check_dispatch(self._dispatch(with_fields=False))
        self.assertFalse(res["ok"])
        self.assertTrue(any("四字段" in m for m in res["missing"]))

    def test_deliverable_count_mismatch(self):
        flow = self.root / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        (flow / f"交付-{TID}-一件-开发.md").write_text(f"# 交付：{TID}\n\n内容\n", encoding="utf-8")
        res = structure_gate.check_deliverables(flow, TID, dispatch_text="交付件：2 件",
                                                prefixes=("交付-",))
        self.assertFalse(res["ok"])
        self.assertEqual(res["expected"], 2)
        self.assertEqual(res["count"], 1)

    def test_never_emits_verdict(self):
        """结构门**不产 PASS/FAIL**（不越权替 R11/gate 下结论）。"""
        flow = self.root / "虚拟团队" / "流转"
        flow.mkdir(parents=True, exist_ok=True)
        res = structure_gate.check_deliverables(flow, TID)
        self.assertIsNone(res["verdict"])
        res2 = structure_gate.check_dispatch(self.root / "nope.md")
        self.assertIsNone(res2["verdict"])

    def test_review_report_structure(self):
        rp = self.root / "复核报告-x.md"
        rp.write_text("# 复核报告\n\n## 结论\nPASS\n\n## 三必答\n- a\n\n"
                      "## 数据口径\n- b\n\n## 指标来源\n- c\n\n"
                      "## Evidence Matrix\n\n| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
                      "|---|---|---|---|---|---|---|\n"
                      "| E1 | x | y | z | 1 | 2 | 3 |\n"
                      "| E2 | x | y | z | 1 | 2 | 3 |\n"
                      "| E3 | x | y | z | 1 | 2 | 3 |\n"
                      "| E4 | x | y | z | 1 | 2 | 3 |\n"
                      "| E5 | x | y | z | 1 | 2 | 3 |\n", encoding="utf-8")
        res = structure_gate.check_review_report(rp)
        self.assertTrue(res["ok"], res["missing"])

    def test_review_report_missing_sections(self):
        rp = self.root / "复核报告-x.md"
        rp.write_text("# 复核报告\n\n## 结论\nPASS\n", encoding="utf-8")
        res = structure_gate.check_review_report(rp)
        self.assertFalse(res["ok"])
        self.assertTrue(len(res["missing"]) >= 3)


# ---------------------------------------------------------------- E5
class TestE5SingleLayerJudge(Sandbox):
    """E5：F8 单层判定 —— 内部态不判 drift；冲突样本取卡片 stage（不 hold）。"""

    def test_internal_states_have_no_word(self):
        self.assertIsNone(sm.STATE_TO_WORD["pm-review"])
        self.assertIsNone(sm.STATE_TO_WORD["test-review"])
        self.assertIsNone(sm.word_of("pm-review"))
        self.assertIsNone(sm.word_of("test-review"))

    def test_test_review_compatible_with_review_pass(self):
        self.assertTrue(sm.is_compatible("test-review", "复核通过"))
        self.assertTrue(sm.is_compatible("test-review", "待复核"))

    def test_word_to_state_keeps_review_pass_direction(self):
        self.assertEqual(sm.state_for_word("复核通过"), "test-review")

    def test_advance_does_not_hold_on_internal_state(self):
        """卡片 test-review + 索引「复核通过」→ 不判 drift（内部态无对应词，不算三源不一致）。

        D1 更正：隔离修好后本用例才真正跑到卡。骨架语义是 test-review 属 gate 态 →
        写 `await_sign` hold 等签字（rc=3 属正常，非 drift）；用例真正要守的是
        「不把内部态误判成 drift」，故断言 hold 类型而非只看 rc。
        """
        self.add_card(TID, "test-review", row=901)
        with mock.patch.object(orchestrator, "three_read") as tr:
            tr.check.return_value = {
                "ok": True, "reasons": [], "warnings": [],
                "checked_at": "2026-12-23T00:00:00Z",
                "snapshot": {"index": {"status_word": "复核通过"}},
            }
            tr.AUTHORITY = {"state_def": Path("/nonexistent")}
            with mock.patch.object(sm, "selfcheck", return_value=[]), \
                 contextlib.redirect_stdout(io.StringIO()):
                rc = orchestrator.cmd_advance(mock.Mock(cmd="advance", only=TID))
        hold = self.root / "state" / "hold" / f"{TID}.md"
        self.assertIn(rc, (0, 3))  # 3 = gate 态 await_sign（正常），绝非 drift
        if hold.exists():
            self.assertIn("await_sign", hold.read_text(encoding="utf-8"))
            self.assertNotIn("drift", hold.read_text(encoding="utf-8"))

    def test_advance_conflict_takes_card_stage(self):
        """卡片 dev + 索引「已派发」（倒退）→ 取卡片 stage，不 hold、不倒退。

        D1 更正：原夹具用「结案」——那是**前进**方向（done 在 dev 之后），
        骨架按索引前推属既定语义，用例名与断言自相矛盾；改为真正倒退的词。
        """
        self.add_card(TID, "dev", row=902)
        with mock.patch.object(orchestrator, "three_read") as tr:
            tr.check.return_value = {
                "ok": True, "reasons": [], "warnings": [],
                "checked_at": "2026-12-23T00:00:00Z",
                "snapshot": {"index": {"status_word": "已派发"}},
            }
            tr.AUTHORITY = {"state_def": Path("/nonexistent")}
            with mock.patch.object(sm, "selfcheck", return_value=[]), \
                 contextlib.redirect_stdout(io.StringIO()):
                rc = orchestrator.cmd_advance(mock.Mock(cmd="advance", only=TID))
        self.assertNotEqual(rc, 3)
        # 卡片仍在 dev（未被 hold / 未被倒退）
        self.assertTrue((self.root / "tasks" / "dev" / f"{TID}.json").exists())


# ---------------------------------------------------------------- E6
class TestE6Levels(Sandbox):
    """E6：L0–L4 五级，各 ≥1 次故障注入。"""

    def test_l0_first_failure(self):
        r = levels.record_failure(TID, "dev", "dev", "deliver_failed", now=T0)
        self.assertEqual(r["level"], "L0")
        self.assertEqual(r["fails"], 1)
        self.assertEqual(r["backoff_s"], 900)

    def test_backoff_doubles(self):
        r1 = levels.record_failure(TID, "dev", "dev", "x", now=T0)
        r2 = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=1))
        r3 = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=2))
        self.assertEqual(r1["backoff_s"], 900)
        self.assertEqual(r2["backoff_s"], 1800)
        self.assertEqual(r3["backoff_s"], 3600)

    def test_l1_degrade(self):
        for i in range(3):
            r = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=i))
        self.assertEqual(r["level"], "L1")
        self.assertIn("降级", r["action"])

    def test_l3_escalate(self):
        for i in range(4):
            r = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=i))
        self.assertEqual(r["level"], "L3")
        self.assertTrue(levels.escalate("L3", TID, "dev", "dev", "deliver_failed",
                                        detail="d", action="a",
                                        nonce="n1", now=T0))
        rows = self.jsonl("state/escalations.jsonl")
        self.assertEqual(rows[-1]["level"], "L3")
        self.assertEqual(rows[-1]["source"], "levels")

    def test_l4_stop(self):
        for i in range(6):
            r = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=i))
        self.assertEqual(r["level"], "L4")
        p = levels.stop_card(TID, "dev", ["L4 停单"], now=T0)
        self.assertTrue(p.exists())
        self.assertIn("stopped_l4", p.read_text(encoding="utf-8"))

    def test_l4_by_stall(self):
        r = levels.record_failure(TID, "dev", "dev", "x", now=T0)
        self.assertEqual(r["level"], "L0")
        r2 = levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=7201))
        self.assertEqual(r2["level"], "L4")

    def test_l2_is_structure_back(self):
        """L2 = 结构退回（structure_gate.back_to），不判 PASS/FAIL。"""
        self.assertEqual(structure_gate.back_to("dispatch"), "dev")
        self.assertEqual(structure_gate.back_to("review_report"), "test")


# ---------------------------------------------------------------- E7
class TestE7Isolation(Sandbox):
    """E7：单卡 L4 停单时，其余在途卡继续推进（隔离实证）。"""

    def test_other_cards_keep_advancing(self):
        self.add_hold("DS-DEV-901")
        self.add_card("DS-DEV-901", "dev")
        self.add_hold("DS-DEV-902")
        self.add_card("DS-DEV-902", "dev")
        # 让 901 达到 L4
        for i in range(6):
            levels.record_failure("DS-DEV-901", "dev", "dev", "x", now=T0 + timedelta(seconds=i))
        levels.stop_card("DS-DEV-901", "dev", ["L4"], now=T0)
        self.assertTrue((self.root / "state" / "hold" / "DS-DEV-901.md").exists())
        # 902 不受影响：hold 仍在、卡片仍在 dev、无 stopped_l4
        self.assertTrue((self.root / "state" / "hold" / "DS-DEV-902.md").exists())
        self.assertTrue((self.root / "tasks" / "dev" / "DS-DEV-902.json").exists())
        self.assertNotIn("stopped_l4",
                         (self.root / "state" / "hold" / "DS-DEV-902.md").read_text(encoding="utf-8"))

    def test_resume_clears_l4(self):
        for i in range(6):
            levels.record_failure(TID, "dev", "dev", "x", now=T0 + timedelta(seconds=i))
        levels.stop_card(TID, "dev", ["L4"], now=T0)
        self.assertTrue(levels.resume_card(TID))
        self.assertFalse((self.root / "state" / "hold" / f"{TID}.md").exists())
        self.assertNotIn(TID, levels.status()["cards"])


# ---------------------------------------------------------------- E8
class TestE8Idempotency(Sandbox):
    """E8：nonce 幂等（窗口内重投跳过 / 换指纹放行）+ claim 心跳续期生效。"""

    def test_nonce_dedup_window(self):
        recs = [{"task_id": TID, "stage": "dev", "event": "delivered",
                 "nonce": "n1", "at": "2026-12-23T00:00:00Z"}]
        self.assertTrue(wakeup.nonce_seen(recs, TID, "dev", "n1", T0, 900))
        self.assertFalse(wakeup.nonce_seen(recs, TID, "dev", "n2", T0, 900))  # 换指纹放行
        self.assertFalse(wakeup.nonce_seen(recs, TID, "dev", "n1",
                                            T0 + timedelta(seconds=901), 900))  # 窗口外放行

    def test_claim_conflict_blocks_second_delivery(self):
        """他人持有（心跳新鲜）→ 第二轮 wakeup 跳过、不重试。"""
        self.add_hold(TID)
        self.add_card(TID, "dev")
        claims.acquire(TID, "dev", "dev", session_id="other", now=T0)
        ad = FakeAdapter("fake", ok=True)
        self.run_wakeup([ad], now=T0)
        self.assertEqual(ad.calls, [])                     # 未投递
        rows = self.jsonl("state/wakeup.jsonl")
        # D3（C-4）守卫前置后，认领冲突以 `skipped:guard`(guard=claim) 留痕；
        # 旧的 claim_conflict reason 保留兼容（二者都保证零投递）
        self.assertTrue(any(r.get("reason") in ("claim_conflict", "guard") for r in rows))
        self.assertTrue(any(r.get("guard") == "claim" for r in rows),
                        f"应有 guard=claim 记录：{rows}")

    def test_claim_released_after_delivery(self):
        """投递结束即释放认领（避免与 repeat_sec 重投语义冲突）。"""
        self.add_hold(TID)
        self.add_card(TID, "dev")
        ad = FakeAdapter("fake", ok=True)
        self.run_wakeup([ad], now=T0)
        self.assertEqual(len(ad.calls), 1)
        self.assertIsNone(claims.read(TID, "dev"))

    def test_heartbeat_extends_holder(self):
        n = "n1"
        claims.acquire(TID, "dev", "dev", nonce=n, now=T0)
        self.assertTrue(claims.heartbeat(TID, "dev", n, now=T0 + timedelta(seconds=100)))
        cur = claims.read(TID, "dev")
        self.assertEqual(cur["heartbeat_at"], "2026-12-23T00:01:40Z")


# ---------------------------------------------------------------- E9
class TestE9ZeroOverreach(Sandbox):
    """E9：零越权 —— 受控六词 / R11 / 三读一核 / sign / 索引写入分权 零改动。"""

    def setUp(self):
        super().setUp()
        self.auth = self.root / "虚拟团队"
        (self.auth / "流转").mkdir(parents=True, exist_ok=True)
        self.index = self.auth / "00-任务闭环索引.md"
        self.index.write_text("# 索引\n\n| 单号 | 状态 |\n|---|---|\n| DS-DEV-356 | 已派发 |\n",
                               encoding="utf-8")
        self.ledger = self.auth / "05-台账.md"
        self.ledger.write_text("# 台账\n", encoding="utf-8")
        self.flow = self.auth / "01-任务变更流水.md"
        self.flow.write_text("# 流水\n", encoding="utf-8")
        self.digest = {p.name: sha(p) for p in (self.index, self.ledger, self.flow)}

    def test_controlled_words_unchanged(self):
        self.assertEqual(sm.CONTROLLED_WORDS,
                         ["暂缓", "已派发", "执行中", "待复核", "复核通过", "结案"])

    def test_authoritative_files_untouched_by_new_modules(self):
        claims.acquire(TID, "dev", "dev")
        levels.record_failure(TID, "dev", "dev", "x", now=T0)
        levels.escalate("L3", TID, "dev", "dev", "x", detail="d", action="a",
                        nonce="n", now=T0)
        for p in (self.index, self.ledger, self.flow):
            self.assertEqual(sha(p), self.digest[p.name], p.name)

    def test_no_pass_fail_judgement_in_new_modules(self):
        """新模块不得产出 PASS/FAIL 判定（结构门/分级只判结构与级别）。"""
        src = (BASE / "structure_gate.py").read_text(encoding="utf-8")
        self.assertNotIn('"PASS"', src)
        self.assertNotIn('"FAIL"', src)
        self.assertIn('verdict', src)

    def test_sign_gate_semantics_untouched(self):
        """R11/三读一核/sign 语义未被改动：受控六词集合与 sign 三拒入口不变。"""
        import sign_gate
        self.assertTrue(hasattr(sign_gate, "gate_three_rejects"))
        self.assertTrue(hasattr(sign_gate, "has_blocking_verdict"))
        self.assertEqual(sm.WORD_LEVEL, {w: i for i, w in enumerate(sm.CONTROLLED_WORDS)})

    def test_readonly_modules_do_not_write_authority(self):
        """只读判定（state_map/structure_gate/three_read）不得写索引/台账/流水。"""
        before = {p.name: sha(p) for p in (self.index, self.ledger, self.flow)}
        structure_gate.check_dispatch(self.root / "nope.md")
        sm.is_compatible("test-review", "复核通过")
        sm.state_for_word("复核通过")
        after = {p.name: sha(p) for p in (self.index, self.ledger, self.flow)}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
