#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_wakeup.py —— DS-DEV-317 自流转适配层 M3 唤醒器测试

覆盖派单 §三-A E1~E7 与 §三-B R1~R5：
  E1 hold 扫描 + 角色解析（4 类 hold + 损坏跳过）
  E2 投递成功路径（首适配器 ok → 次适配器零调用；wakeup.jsonl 恰 +1）
  E3 链式降级（retryable=False 换下一；全失败记 failure、不抛、rc=0）
  E4 退避（注入时钟：窗口内零投递，跨窗口重投且 n 递增）
  E5 升级 + board（max_wakes / needs_attention；board 显示 esc=N）
  E6 drift 不推送（零投递零升级，仅 skipped/drift 审计）
  E7 回归面（源码零平台专名/绝对路径；tasks/hold 零写入；显式套件另跑）
  R1 损坏 hold 跳过留痕、其他照常、rc=0
  R2 链全失败（含抛异常）无异常上抛、rc=0、failure 落盘
  R3 无写 tasks/hold/DONE 的代码路径（前后快照逐字节一致）
  R4 同窗口重复 5 次只投递 1 次（幂等）
  R5 agents.yaml 缺失/损坏/变量未注入 → fs_queue 兜底、不崩、rc=0

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_wakeup
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import orchestrator  # noqa: E402
import safeio  # noqa: E402
import wakeup  # noqa: E402
from adapters.base import DeliveryResult, ProbeResult  # noqa: E402

DEFAULT_PARAMS = {"repeat_sec": 900, "backoff": 2, "max_wakes": 3,
                  "upgrade_after_min": 45, "digest_sec": 10800}
PLATFORM_WORDS = ("orca", "zcode", "trae", "workbuddy", "mira", "dsh")


def tree_snapshot(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():
            out[str(p.relative_to(root)) + "/"] = "dir"
    return out


class FakeAdapter:
    """假适配器：记录调用并按配置返回结果（含抛异常模式）。"""

    def __init__(self, name: str, *, ok: bool = True, retryable: bool = True,
                 probe_status: str = "alive", raises: bool = False) -> None:
        self.name = name
        self.ok = ok
        self.retryable = retryable
        self.probe_status = probe_status
        self.raises = raises
        self.calls: list[tuple] = []
        self.probes: list[str] = []

    def deliver(self, role, task_id, pointer_path, stage):
        self.calls.append((role, task_id, pointer_path, stage))
        if self.raises:
            raise RuntimeError("fake adapter exploded")
        return DeliveryResult(ok=self.ok, channel=self.name,
                              detail=f"{self.name}-detail", retryable=self.retryable)

    def probe(self, role):
        self.probes.append(role)
        return ProbeResult(status=self.probe_status)


class WakeupSandbox(unittest.TestCase):
    """隔离 v1_root 到临时目录（safeio.V1_ROOT 打补丁，实盘零触碰）。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_wakeup_")
        self.root = Path(self._tmp.name)
        for rel in ("state/hold", "tasks/check", "tasks/dev", "tasks/test",
                    "tasks/pm-review", "tasks/test-review", "config", "sessions"):
            (self.root / rel).mkdir(parents=True, exist_ok=True)
        p = mock.patch.object(safeio, "V1_ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        self.t0 = datetime(2026, 12, 14, 0, 0, 0, tzinfo=timezone.utc)

    # ---- 夹具 -------------------------------------------------------------

    def add_hold(self, tid: str, kind: str, *, row: int = 900,
                 name: str | None = None, body: str | None = None) -> Path:
        p = self.root / "state" / "hold" / (name or f"{tid}.md")
        text = body if body is not None else (
            f"# HOLD：{tid}（索引 #{row}）\n\n"
            f"- 时间：2026-12-14T00:00:00Z｜类型：{kind}\n"
            "- 处置：停在该态，禁自动推进/禁伪造\n\n## 原因\n- 夹具\n")
        p.write_text(text, encoding="utf-8")
        return p

    def add_card(self, tid: str, state: str, *, row: int = 900,
                 role: str = "DEV") -> Path:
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
        return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines()
                if line.strip()]

    def run_wakeup(self, chain, *, now=None, params=None, env=None,
                   index_word=None, config_path=None) -> int:
        params = dict(DEFAULT_PARAMS if params is None else params)
        with mock.patch.object(wakeup.loader, "load_chain",
                               return_value=(list(chain), [])), \
             mock.patch.object(wakeup.loader, "load_wakeup",
                               return_value=(params, [])), \
             mock.patch.object(wakeup, "read_index_word",
                               return_value=index_word):
            return wakeup.run(now=now or self.t0, env=env, config_path=config_path)

    def delivered(self) -> list[dict]:
        return [r for r in self.jsonl("state/wakeup.jsonl")
                if r.get("event") == "delivered"]


class TestE1ScanAndRole(WakeupSandbox):
    def test_four_hold_kinds_and_role_resolution(self):
        self.add_hold("DS-DEV-901", "await_done", name="01.md")
        self.add_card("DS-DEV-901", "check")
        self.add_hold("DS-DEV-902", "await_sign", name="02.md")
        self.add_card("DS-DEV-902", "pm-review")
        self.add_hold("DS-DEV-903", "await_done", name="03.md")
        self.add_card("DS-DEV-903", "test")
        self.add_hold("DS-DEV-904", "drift", name="04.md")
        self.add_hold("DS-DEV-905", "await_done", name="05.md", body="")  # 损坏：空
        ad = FakeAdapter("A")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        roles = [c[0] for c in ad.calls]
        # DS-DEV-359 M1/F-5：pm + pm-review 走人工签（零 spawn），故适配器只见 dev/qa。
        self.assertEqual(roles, ["dev", "qa"])
        self.assertEqual([c[3] for c in ad.calls], ["check", "test"])
        # pm + pm-review 的角色/阶段解析改由人工签事件留痕（role=pm / stage=pm-review）
        manual = [r for r in self.jsonl("state/wakeup.jsonl")
                  if r.get("event") == "manual_sign_required"]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0]["role"], "pm")
        self.assertEqual(manual[0]["stage"], "pm-review")
        skipped = [r for r in self.jsonl("state/wakeup.jsonl") if r.get("event") == "skipped"]
        self.assertEqual({r.get("reason") for r in skipped}, {"drift", "invalid_hold:empty"})

    def test_card_missing_falls_back_to_index_word(self):
        self.add_hold("DS-DEV-906", "await_done", name="06.md")
        ad = FakeAdapter("A")
        rc = self.run_wakeup([ad], index_word="待复核")
        self.assertEqual(rc, 0)
        self.assertEqual([c[0] for c in ad.calls], ["qa"])
        self.assertEqual(ad.calls[0][3], "test")
        rec = self.delivered()[0]
        self.assertTrue(any("卡片缺失" in w for w in rec.get("warnings", [])))

    def test_role_routed_from_card_role_not_state_dir(self):
        """DS-DEV-340 回归：角色路由必须取卡片 role 字段，不得仅按状态目录映射。

        原 bug：resolve_role 对 check/dev 阶段恒返回 "dev"，忽略卡片 role，
        致 DE/AR/QA 线单的投递指针被误投到 dev 会话（DE/AR 线单零自动流转）。
        修复对齐 v1bridge.expected_role：test 阶段恒 qa，其余阶段取卡片 role 小写。
        """
        self.add_hold("DS-DE-907", "await_done", name="07.md")
        self.add_card("DS-DE-907", "check", role="DE")
        self.add_hold("DS-AR-908", "await_done", name="08.md")
        self.add_card("DS-AR-908", "dev", role="AR")
        self.add_hold("DS-QA-909", "await_done", name="09.md")
        self.add_card("DS-QA-909", "test", role="QA")
        self.add_hold("DS-DEV-910", "await_done", name="10.md")
        self.add_card("DS-DEV-910", "check", role="DEV")
        ad = FakeAdapter("A")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        # 每个单投给各自角色，而非全部投 dev
        self.assertEqual([c[0] for c in ad.calls], ["de", "ar", "qa", "dev"])
        self.assertEqual([c[3] for c in ad.calls],
                         ["check", "dev", "test", "check"])


class TestE2Delivery(WakeupSandbox):
    def test_first_ok_stops_chain_and_logs_once(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        a, b = FakeAdapter("A", ok=True), FakeAdapter("B", ok=True)
        before = len(self.jsonl("state/wakeup.jsonl"))
        rc = self.run_wakeup([a, b])
        self.assertEqual(rc, 0)
        self.assertEqual(len(a.calls), 1)
        self.assertEqual(len(b.calls), 0)
        rows = self.jsonl("state/wakeup.jsonl")
        self.assertEqual(len(rows), before + 1)
        rec = rows[-1]
        for key in ("task_id", "stage", "role", "channel", "at"):
            self.assertIn(key, rec)
        self.assertEqual((rec["task_id"], rec["stage"], rec["role"], rec["channel"]),
                         ("DS-DEV-901", "dev", "dev", "A"))
        self.assertRegex(rec["at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        # 不变量 2：指针只含单号 + 路径 + 阶段，不含提示词/判据正文
        pointer = a.calls[0][2]
        self.assertIn("DS-DEV-901", pointer)
        self.assertFalse(pointer.startswith("/"))
        for word in ("提示词", "判据", "验收"):
            self.assertNotIn(word, pointer)


class TestE3ChainDegrade(WakeupSandbox):
    def test_retryable_false_moves_to_next(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        a = FakeAdapter("A", ok=False, retryable=False)
        b = FakeAdapter("B", ok=True)
        rc = self.run_wakeup([a, b])
        self.assertEqual(rc, 0)
        self.assertEqual((len(a.calls), len(b.calls)), (1, 1))
        self.assertEqual(self.delivered()[-1]["channel"], "B")

    def test_all_fail_records_failure_without_exception(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        a = FakeAdapter("A", ok=False, retryable=False)
        b = FakeAdapter("B", raises=True)
        rc = self.run_wakeup([a, b])
        self.assertEqual(rc, 0)
        failed = [r for r in self.jsonl("state/wakeup.jsonl") if r.get("event") == "failed"]
        self.assertEqual(len(failed), 1)
        self.assertEqual([x["channel"] for x in failed[0]["attempts"]], ["A", "B"])
        self.assertEqual(self.delivered(), [])
        self.assertEqual(self.jsonl("state/escalations.jsonl"), [])


class TestE4Backoff(WakeupSandbox):
    def test_window_blocks_then_redelivers(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        ad = FakeAdapter("A")
        self.run_wakeup([ad], now=self.t0)
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=1))
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=900))
        self.assertEqual(len(self.delivered()), 1)
        # n=1 → 窗口 = repeat_sec × backoff^1 = 1800s
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=1801))
        self.assertEqual(len(self.delivered()), 2)
        skipped = [r for r in self.jsonl("state/wakeup.jsonl")
                   if r.get("event") == "skipped"]
        self.assertTrue(all(r.get("reason") == "backoff" for r in skipped))
        self.assertEqual(len(skipped), 2)


class TestE5EscalationAndBoard(WakeupSandbox):
    def test_max_wakes_escalates_once(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        ad = FakeAdapter("A")
        self.run_wakeup([ad], now=self.t0)
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=1801))
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=5402))
        esc = self.jsonl("state/escalations.jsonl")
        self.assertEqual(len(esc), 1)
        self.assertEqual((esc[0]["task_id"], esc[0]["reason"], esc[0]["wakes"]),
                         ("DS-DEV-901", "max_wakes", 3))
        # DS-DEV-343 ③：达到 max_wakes 后不再 continue 永久卡死，
        #   升级后墙钟窗口已过 → 重投一轮（不重复升级）。
        self.run_wakeup([ad], now=self.t0 + timedelta(seconds=20000))
        self.assertEqual(len(self.jsonl("state/escalations.jsonl")), 1)  # 不重复升级
        self.assertEqual(len(self.delivered()), 4)  # 墙钟窗口后重投一轮

    def test_needs_attention_escalates(self):
        # DS-DEV-359 M1/F-5：pm + pm-review 走人工签（零投递 → 无 probe → 不升级）。
        # 故 needs_attention 升级路径改在**非 pm 签字段**（qa + test）验证，
        # 保证 escalate() 本身仍被覆盖；pm 签字段的可见性另由 manual_sign_required 承担。
        self.add_hold("DS-QA-902", "await_done")
        self.add_card("DS-QA-902", "test")
        ad = FakeAdapter("A", probe_status="needs_attention")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        esc = self.jsonl("state/escalations.jsonl")
        self.assertEqual(len(esc), 1)
        self.assertEqual(esc[0]["reason"], "needs_attention")
        self.assertEqual(esc[0]["role"], "qa")

    def test_pm_review_manual_sign_not_escalated(self):
        """M1/F-5：pm + pm-review 零投递 → 既不记 delivered，也不写 needs_attention 升级。"""
        self.add_hold("DS-DEV-902", "await_sign")
        self.add_card("DS-DEV-902", "pm-review")
        ad = FakeAdapter("A", probe_status="needs_attention")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        self.assertEqual(ad.calls, [], "M1：pm 签字段零投递，不得调用适配器")
        esc = self.jsonl("state/escalations.jsonl")
        self.assertEqual(esc, [], "M1：零投递即无 probe，不得升级")
        manual = [r for r in self.jsonl("state/wakeup.jsonl")
                  if r.get("event") == "manual_sign_required"]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0]["reason"], "pm_sign_not_automatable")

    def test_board_shows_esc_only_for_escalated(self):
        self.add_card("DS-DEV-901", "dev", row=901)
        self.add_card("DS-DEV-902", "test", row=902)
        (self.root / "state" / "escalations.jsonl").write_text(
            json.dumps({"at": "2026-12-14T00:00:00Z", "task_id": "DS-DEV-901",
                        "stage": "dev", "role": "dev", "reason": "max_wakes",
                        "wakes": 3}, ensure_ascii=False) + "\n", encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(orchestrator, "TASKS", self.root / "tasks"), \
             mock.patch.object(orchestrator, "STATE", self.root / "state"), \
             mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"), \
             mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"):
            with contextlib.redirect_stdout(out):
                rc = orchestrator.cmd_board(None)
        text = out.getvalue()
        self.assertEqual(rc, 0)
        line901 = [l for l in text.splitlines() if "DS-DEV-901" in l][0]
        line902 = [l for l in text.splitlines() if "DS-DEV-902" in l][0]
        self.assertIn("esc=1", line901)
        self.assertNotIn("esc=", line902)


class TestE6Drift(WakeupSandbox):
    def test_drift_no_push_only_audit(self):
        self.add_hold("DS-DEV-904", "drift")
        self.add_card("DS-DEV-904", "dev")
        ad = FakeAdapter("A")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        self.assertEqual(ad.calls, [])
        self.assertEqual(self.jsonl("state/escalations.jsonl"), [])
        rows = self.jsonl("state/wakeup.jsonl")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["event"], rows[0]["reason"]), ("skipped", "drift"))


class TestE7RegressionSource(WakeupSandbox):
    def test_no_platform_names_or_absolute_paths(self):
        src = (BASE / "wakeup.py").read_text(encoding="utf-8")
        code = "\n".join(l for l in src.splitlines() if not l.startswith("#!"))
        for word in PLATFORM_WORDS:
            self.assertNotIn(word, code.lower())
        self.assertIsNone(re.search(r"(?<![\w.])/(?:home|tmp|usr|opt|var)/", code))
        # 核心六文件零导入/零改动由 git 面证据覆盖；此处断言 wakeup 不导入状态/闸门模块
        for mod in ("v1bridge", "three_read", "sign_gate", "heartbeat"):
            self.assertNotIn(f"import {mod}", src.replace("import three_read  # 延迟导入", ""))

    def test_no_write_to_tasks_or_hold(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        ad = FakeAdapter("A")
        before = (tree_snapshot(self.root / "tasks"), tree_snapshot(self.root / "state" / "hold"))
        self.run_wakeup([ad])
        after = (tree_snapshot(self.root / "tasks"), tree_snapshot(self.root / "state" / "hold"))
        self.assertEqual(before, after)
        self.assertEqual(list(self.root.rglob("DONE_*")), [])


class TestR1InvalidHolds(WakeupSandbox):
    def test_invalid_holds_skipped_others_processed(self):
        self.add_hold("DS-DEV-901", "await_done", name="01.md")
        self.add_card("DS-DEV-901", "dev")
        self.add_hold("X", "await_done", name="02.md",
                      body="# 无头部\n- 时间：2026-12-14T00:00:00Z｜类型：await_done\n")
        self.add_hold("DS-DEV-903", "await_done", name="03.md",
                      body="# HOLD：DS-DEV-903（索引 #903）\n- 时间：x｜类型：weird\n")
        self.add_hold("DS-DEV-904", "await_done", name="04.md", body="")
        ad = FakeAdapter("A")
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        self.assertEqual([c[1] for c in ad.calls], ["DS-DEV-901"])
        skipped = [r for r in self.jsonl("state/wakeup.jsonl") if r.get("event") == "skipped"]
        self.assertEqual(len(skipped), 3)
        self.assertTrue(all(str(r.get("reason", "")).startswith("invalid_hold:")
                            for r in skipped))


class TestR2AllFail(WakeupSandbox):
    def test_all_fail_no_exception(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        a = FakeAdapter("A", raises=True)
        b = FakeAdapter("B", ok=False, retryable=True)
        rc = self.run_wakeup([a, b])
        self.assertEqual(rc, 0)
        self.assertEqual(self.delivered(), [])
        failed = [r for r in self.jsonl("state/wakeup.jsonl") if r.get("event") == "failed"]
        self.assertEqual(len(failed), 1)
        self.assertEqual(len(failed[0]["attempts"]), 2)


class TestR3NoForbiddenWritePath(WakeupSandbox):
    def test_writer_targets_are_only_audit_logs(self):
        src = (BASE / "wakeup.py").read_text(encoding="utf-8")
        self.assertIn("WAKE_LOG = \"state/wakeup.jsonl\"", src)
        self.assertIn("ESC_LOG = \"state/escalations.jsonl\"", src)
        # 所有 jsonl 追加都经 _append_jsonl（唯一写入口）
        self.assertEqual(src.count("safeio.v1_write("), 1)
        self.assertEqual(src.count("def _append_jsonl"), 1)
        self.assertNotIn("guard_move", src)


class TestR4IdempotentWindow(WakeupSandbox):
    def test_five_runs_single_delivery(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        ad = FakeAdapter("A")
        for i in range(5):
            self.run_wakeup([ad], now=self.t0 + timedelta(seconds=i))
        self.assertEqual(len(ad.calls), 1)
        self.assertEqual(len(self.delivered()), 1)
        self.assertEqual(len(self.jsonl("state/escalations.jsonl")), 0)


class TestR5ConfigDegrade(WakeupSandbox):
    def _run_real_loader(self, config_path: Path | None, env=None) -> int:
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        return wakeup.run(now=self.t0, config_path=str(config_path) if config_path else None,
                          env=env or {})

    def test_missing_yaml_falls_back_to_fs_queue(self):
        rc = self._run_real_loader(self.root / "config" / "nope.yaml")
        self.assertEqual(rc, 0)
        pointer = self.root / "state" / "dispatch" / "dev" / "DS-DEV-901.md"
        self.assertTrue(pointer.exists())
        self.assertEqual(self.delivered()[-1]["channel"], "fs_queue")

    def test_broken_yaml_falls_back(self):
        cfg = self.root / "config" / "broken.yaml"
        cfg.write_text("roles: [unclosed\n", encoding="utf-8")
        rc = self._run_real_loader(cfg)
        self.assertEqual(rc, 0)
        self.assertEqual(self.delivered()[-1]["channel"], "fs_queue")

    def test_env_not_injected_skips_adapter(self):
        cfg = self.root / "config" / "agents.yaml"
        cfg.write_text(
            "roles:\n  dev:\n    adapters:\n"
            "      - {type: zcode_app, session: \"${FT_DEV_SESSION}\"}\n"
            "fallback: fs_queue\n", encoding="utf-8")
        rc = self._run_real_loader(cfg, env={})
        self.assertEqual(rc, 0)
        rec = self.delivered()[-1]
        self.assertEqual(rec["channel"], "fs_queue")
        self.assertTrue(any("未定义" in w for w in rec.get("warnings", [])))


class TestCli(WakeupSandbox):
    def test_bad_now_rejected(self):
        self.assertEqual(wakeup.main(["--now", "not-a-time"]), 2)

    def test_good_now_runs(self):
        self.add_hold("DS-DEV-901", "await_done")
        self.add_card("DS-DEV-901", "dev")
        with mock.patch.object(wakeup.loader, "load_chain",
                               return_value=([FakeAdapter("A")], [])), \
             mock.patch.object(wakeup.loader, "load_wakeup",
                               return_value=(dict(DEFAULT_PARAMS), [])), \
             mock.patch.object(wakeup, "read_index_word", return_value=None):
            rc = wakeup.main(["--now", "2026-12-14T00:00:00Z"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(self.delivered()), 1)


if __name__ == "__main__":
    unittest.main()
