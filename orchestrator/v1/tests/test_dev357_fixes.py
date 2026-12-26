#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev357_fixes.py —— DS-DEV-357 修复批定向回归

D7（C-8）QA 交付件优先级与证据矩阵同一套规则：
  T1  accept_prefixes(QA) = ("复核报告-", "交付-")；three_read.ARTIFACT_GLOBS 含复核报告
  T2  复核报告与交付指针并存 → find_deliverable 取复核报告（显式前缀优先级）
  T3  指针件单独存在 → 不被当作「复核报告在案」，证据矩阵不过
  T4  复核报告缺矩阵 / 完整矩阵 → 七列规则不放宽
D4（C-5）派单指针兜底：
  T5  仅复核单-* → 命中；派单-* 与复核单-* 并存 → 派单优先
D5（C-6）oneshot response 诊断留痕：
  T6  finalize_response 落 state/oneshot/<tid>__<stage>.resp.md 且幂等

隔离：合成 TID（DS-QA-957 / DS-DEV-957）+ 全部路径常量 rebind 到临时沙箱，
真实 tasks/、sessions/、虚拟团队/流转/ 零写入。

运行：cd orchestrator/v1 && python3 -m unittest tests.test_dev357_fixes -v
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
if str(_V1) not in sys.path:
    sys.path.insert(0, str(_V1))

import adapters.zcode_oneshot as oneshot  # noqa: E402
import orchestrator  # noqa: E402
import safeio  # noqa: E402
import structure_gate  # noqa: E402
import three_read  # noqa: E402
import v1bridge  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
import wakeup  # noqa: E402


def _full_report(tid: str) -> str:
    return (
        f"# 复核报告：{tid} · 独立复核 · 测试质量\n\n"
        "## Evidence Matrix\n\n"
        "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| E1 | `python3 -m unittest discover` | 全绿 | `/tmp/x/out.txt` | 2026-12-23T18:00:00Z | 123 | abc123 |\n"
        "| E2 | `python3 -c \"print(1)\"` | ok | `/tmp/x/out2.txt` | 2026-12-23T18:00:00Z | 45 | def456 |\n"
        "| E3 | `python3 -c \"print(2)\"` | ok | `/tmp/x/out3.txt` | 2026-12-23T18:00:00Z | 67 | 789abc |\n"
        "| E4 | `python3 -c \"print(3)\"` | ok | `/tmp/x/out4.txt` | 2026-12-23T18:00:00Z | 89 | bcd012 |\n"
        "| E5 | `python3 -c \"print(4)\"` | ok | `/tmp/x/out5.txt` | 2026-12-23T18:00:00Z | 90 | efg345 |\n"
        "\n## 结论\n- 夹具\n"
    )


class _Sandbox(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ds357_t_"))
        self.flow = self.root / "虚拟团队" / "流转"
        self.flow.mkdir(parents=True)
        (self.root / "state" / "oneshot").mkdir(parents=True)
        auth = dict(three_read.AUTHORITY)
        auth["flow"] = self.flow
        self._patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(orchestrator, "FLOW_DIR", self.flow),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
            mock.patch.object(three_read, "AUTHORITY", auth),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        shutil.rmtree(self.root, ignore_errors=True)

    def _write(self, name: str, text: str) -> Path:
        p = self.flow / name
        p.write_text(text, encoding="utf-8")
        return p


class TestD7QaArtifacts(_Sandbox):
    def test_t1_accept_prefixes_and_globs(self):
        self.assertEqual(orchestrator.accept_prefixes("QA"), ("复核报告-", "交付-"))
        self.assertEqual(orchestrator.accept_prefixes("AR"), ("裁定-", "架构判定-", "交付-"))
        self.assertEqual(orchestrator.accept_prefixes("DEV"), ("交付-",))
        self.assertIn("复核报告-*.md", three_read.ARTIFACT_GLOBS)

    def test_t2_review_report_preferred_over_pointer(self):
        tid = "DS-QA-957"
        self._write(f"交付-{tid}-复核指针.md", f"# 交付：{tid}\n\n指针件\n")
        rep = self._write(f"复核报告-{tid}-独立复核.md", _full_report(tid))
        task = {"task_id": tid, "role": "QA", "state": "test-review"}
        got = orchestrator.find_deliverable(task, tid, "QA")
        self.assertIsNotNone(got)
        self.assertEqual(got.name, rep.name)

    def test_t3_pointer_alone_not_report(self):
        tid = "DS-QA-957"
        self._write(f"交付-{tid}-复核指针.md", f"# 交付：{tid}\n\n指针件（无复核报告）\n")
        task = {"task_id": tid, "role": "QA", "state": "test-review"}
        got = orchestrator.find_deliverable(task, tid, "QA")
        self.assertTrue(got is None or not got.name.startswith("复核报告-"))
        gd = structure_gate.check_deliverables(
            self.flow, tid, prefixes=orchestrator.accept_prefixes("QA"))
        em_ok, _ = (orchestrator.validate_evidence_matrix(got) if got else (False, ["缺件"]))
        self.assertFalse(gd["ok"] and em_ok)

    def test_t4_review_report_same_matrix_rules(self):
        tid = "DS-QA-957"
        bad = self._write(f"复核报告-{tid}-缺矩阵.md", f"# 复核报告：{tid}\n\n无矩阵\n")
        ok, reasons = orchestrator.validate_evidence_matrix(bad)
        self.assertFalse(ok)
        self.assertTrue(reasons)
        bad.unlink()
        good = self._write(f"复核报告-{tid}-完整.md", _full_report(tid))
        ok2, reasons2 = orchestrator.validate_evidence_matrix(good)
        self.assertTrue(ok2, reasons2)
        self.assertTrue(orchestrator.validate_deliverable_head(good, tid))


class TestD4PointerFallback(_Sandbox):
    def test_t5_review_order_fallback(self):
        tid = "DS-DEV-957"
        rv = self._write(f"复核单-{tid}-R11.md", "# 复核单\n")
        got = orchestrator.resolve_dispatch_pointer(tid, "test")
        self.assertIsNotNone(got)
        self.assertTrue(got.endswith(rv.name))
        disp = self._write(f"派单-{tid}-修复.md", "# 派单\n")
        got2 = orchestrator.resolve_dispatch_pointer(tid, "dev")
        self.assertTrue(got2.endswith(disp.name))


class TestD5OneshotResponse(_Sandbox):
    def test_t6_finalize_response_idempotent(self):
        tid, stage = "DS-DEV-957", "dev"
        log = self.root / "state" / "oneshot" / f"{tid}__{stage}.log"
        log.write_text('{"response": "DONE 已落盘，摘要正文"}\n', encoding="utf-8")
        p1 = oneshot.finalize_response(tid, stage)
        self.assertIsNotNone(p1)
        self.assertTrue(p1.is_file())
        self.assertEqual(p1, self.root / "state" / "oneshot" / f"{tid}__{stage}.resp.md")
        text = p1.read_text(encoding="utf-8")
        self.assertIn("DONE 已落盘，摘要正文", text)
        before = text
        p2 = oneshot.finalize_response(tid, stage)
        self.assertIsNone(p2)
        self.assertEqual(p1.read_text(encoding="utf-8"), before)
        # 无日志 → 不落盘、不抛
        self.assertIsNone(oneshot.finalize_response("DS-DEV-957", "qa"))


class _FakeClient:
    def __init__(self, resume_errors=None, new_res=None):
        self.calls: list[tuple[str, dict]] = []
        self.resume_errors = list(resume_errors or [])
        self.new_res = new_res or {"sessionId": "sess_new"}

    def request(self, method: str, params: dict):
        self.calls.append((method, dict(params)))
        if method == "session/resume":
            if self.resume_errors:
                err = self.resume_errors.pop(0)
                if err is not None:
                    raise err
            return {"ok": True}
        if method == "session/new":
            return self.new_res
        return {}


def _hist(root: Path):
    import json as _json
    p = root / "state" / "history.jsonl"
    if not p.exists():
        return []
    return [_json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class TestD9ResumeHeal(_Sandbox):
    def test_t7_not_ready_bounded_retry(self):
        import adapters.zcode_app as zca
        err = zca._ProtocolError(-32004, "Session runtime is not ready")
        cli = _FakeClient(resume_errors=[err, err, None])
        sid = zca._resume_with_heal(cli, "sess_ar", "ar", backoff=0,
                                    sleep=lambda s: None,
                                    task_id="DS-AR-957", stage="dev")
        self.assertEqual(sid, "sess_ar")
        methods = [m for m, _ in cli.calls]
        self.assertEqual(methods.count("session/resume"), 3)
        self.assertNotIn("session/new", methods)   # 零重建/零 spawn 新会话
        ev = _hist(self.root)
        retries = [e for e in ev if e.get("event") == "app_resume_retry"]
        self.assertEqual(len(retries), 2)
        self.assertEqual(retries[-1].get("attempt"), 2)

    def test_t8_not_found_rebuilds_session(self):
        import adapters.zcode_app as zca
        err = zca._ProtocolError(-32004, "Session not found")
        cli = _FakeClient(resume_errors=[err, None],
                          new_res={"sessionId": "sess_rebuilt"})
        sid = zca._resume_with_heal(cli, "sess_old", "ar", cwd="/tmp/ws",
                                    backoff=0, sleep=lambda s: None,
                                    task_id="DS-AR-957", stage="dev")
        self.assertEqual(sid, "sess_rebuilt")
        new_calls = [c for c in cli.calls if c[0] == "session/new"]
        self.assertEqual(len(new_calls), 1)
        self.assertEqual(new_calls[0][1].get("role"), "ar")
        self.assertEqual(new_calls[0][1].get("workspacePath"), "/tmp/ws")
        ev = [e for e in _hist(self.root) if e.get("event") == "app_session_rebuilt"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0].get("new_session"), "sess_rebuilt")

    def test_t9_exhausted_raises_and_chain_downgraded_logged(self):
        import json as _json
        import adapters.zcode_app as zca
        import wakeup
        from adapters.base import DeliveryResult

        class _Fail:
            name = "zcode_app"

            def deliver(self, *a):
                return DeliveryResult(ok=False, channel="zcode_app",
                                      detail="turn killed（模拟常驻全灭）",
                                      retryable=True, turn_state="killed")

        class _Ok:
            name = "zcode_oneshot"

            def deliver(self, *a):
                return DeliveryResult(ok=True, channel="zcode_oneshot",
                                      detail="ok", retryable=False,
                                      turn_state="completed")

        err = zca._ProtocolError(-32004, "Session runtime is not ready")
        cli = _FakeClient(resume_errors=[err, err, err])
        with self.assertRaises(zca._ProtocolError):
            zca._resume_with_heal(cli, "sess_x", "ar", retries=2, backoff=0,
                                  sleep=lambda s: None)
        res, ad, attempts = wakeup.deliver_chain([_Fail(), _Ok()], "ar",
                                                 "DS-AR-957", "p.md", "dev")
        self.assertIsNotNone(res)
        self.assertEqual(ad.name, "zcode_oneshot")
        self.assertEqual(len(attempts), 2)
        wakeup._log_downgraded("DS-AR-957", "dev", "ar", attempts)
        p = self.root / "state" / "wakeup.jsonl"
        lines = [_json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        dg = [x for x in lines if x.get("event") == "downgraded"]
        self.assertEqual(len(dg), 1)
        self.assertEqual((dg[0].get("from"), dg[0].get("to")),
                         ("zcode_app", "zcode_oneshot"))

    def test_t10_ar_guardian_supervisor_chains_include_oneshot(self):
        import yaml
        cfg_path = _V1 / "config" / "agents.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        for role in ("guardian", "supervisor"):
            types = [a.get("type") for a in cfg["roles"][role]["adapters"]]
            self.assertEqual(types, ["zcode_app", "zcode_oneshot", "fs_queue"], role)
        # ar 属 worker（AR-077 A6/A8 · DS-DEV-361 M2）→ 链首 oneshot，app 降可选兜底
        self.assertEqual([a.get("type") for a in cfg["roles"]["ar"]["adapters"]],
                         ["zcode_oneshot", "zcode_app", "fs_queue"], "ar")



class TestD3GuardEpochCompat(unittest.TestCase):
    """6 例 D3 守卫兼容性测试：_epoch_or_iso_threshold 转换 + 两条守卫整体行为。

    对应 §八 R7：wakeup.py 阶段只改读端（reading-end），写入端 time.time() 保持不变。
    epoch float（生产真实口径）与 ISO8601（历史/测试卡）两种输入都必须可解析。
    """

    def _mk_sandbox(self, done_mtime_offset=None, artifact_name=None):
        import os
        import tempfile
        root = Path(tempfile.mkdtemp(prefix="dsdev357_d3_"))
        sd = root / "sessions" / "dev"
        sd.mkdir(parents=True)
        flow = root / "flow"
        flow.mkdir()
        if done_mtime_offset is not None:
            done = sd / "DONE_DS-DEV-357.md"
            done.write_text("# DONE\n", encoding="utf-8")
            mt = time.time() + done_mtime_offset
            os.utime(done, (mt, mt))
        if artifact_name is not None:
            art = flow / artifact_name
            art.write_text("# 产物\n", encoding="utf-8")
            mt = self._artifact_mtime
            os.utime(art, (mt, mt))
        return root, flow

    def _patch_root(self, root):
        return mock.patch.object(safeio, "V1_ROOT", root)

    def test_t11_epoch_float_hit(self):
        """epoch float（生产口径，time.time() 直接写入）晚于阈值 → 命中。"""
        root, flow = self._mk_sandbox(done_mtime_offset=-10)  # DONE mtime = now-10
        with self._patch_root(root):
            # pending_at = now-100（投递时刻更早），DONE mtime(now-10) > pending → 命中
            res = wakeup._done_any_stage_mtime_after(
                "DS-DEV-357", "dev", {"dev": time.time() - 100})
        self.assertIsNotNone(res, "epoch float late → guard should hit")
        self.assertEqual(res.name, "DONE_DS-DEV-357.md")

    def test_t12_epoch_float_not_block_when_done_older(self):
        """epoch float 投递时刻晚于 DONE → 旧 DONE 不挡（正常路径）。"""
        root, flow = self._mk_sandbox(done_mtime_offset=-100)  # DONE mtime = now-100
        with self._patch_root(root):
            # pending_at = now-10（投递时刻更晚），DONE mtime(now-100) < pending → 不挡
            res = wakeup._done_any_stage_mtime_after(
                "DS-DEV-357", "dev", {"dev": time.time() - 10})
        self.assertIsNone(res, "old DONE before pending → should not block")

    def test_t13_iso_string_hit(self):
        """ISO 字符串（历史口径）晚于阈值 → 命中（对照）。"""
        root, flow = self._mk_sandbox(done_mtime_offset=-10)
        iso = (datetime.now(timezone.utc) - timedelta(seconds=100)) \
            .isoformat().replace("+00:00", "Z")
        with self._patch_root(root):
            res = wakeup._done_any_stage_mtime_after(
                "DS-DEV-357", "dev", {"dev": iso})
        self.assertIsNotNone(res, "ISO string late → guard should hit")

    def test_t14_iso_string_not_block_when_done_older(self):
        """ISO 字符串投递时刻晚于 DONE → 不挡（对照）。"""
        root, flow = self._mk_sandbox(done_mtime_offset=-100)
        iso = (datetime.now(timezone.utc) - timedelta(seconds=10)) \
            .isoformat().replace("+00:00", "Z")
        with self._patch_root(root):
            res = wakeup._done_any_stage_mtime_after(
                "DS-DEV-357", "dev", {"dev": iso})
        self.assertIsNone(res, "old DONE before ISO pending → should not block")

    def test_t15_artifact_guard_epoch_float_hit(self):
        """产物守卫：epoch float 口径，产物晚于 pending → 命中。"""
        import os
        import tempfile
        root = Path(tempfile.mkdtemp(prefix="dsdev357_d3a_"))
        (root / "sessions" / "dev").mkdir(parents=True)
        flow = root / "flow"
        flow.mkdir()
        art = flow / "交付-DS-DEV-357-验证.md"
        art.write_text("# 交付\n", encoding="utf-8")
        mt = time.time() - 10
        os.utime(art, (mt, mt))
        with self._patch_root(root):
            with mock.patch.object(three_read, "AUTHORITY",
                                   dict(three_read.AUTHORITY, flow=flow)):
                res = wakeup._artifact_after_pending(
                    "DS-DEV-357", "dev", {"dev": time.time() - 100},
                    {"flow_override": str(flow)})
        self.assertIsNotNone(res, "epoch float artifact late → guard should hit")

    def test_t16_artifact_guard_epoch_float_old_artifact_not_block(self):
        """产物守卫：旧产物（早于 pending）不挡。"""
        import os
        import tempfile
        root = Path(tempfile.mkdtemp(prefix="dsdev357_d3b_"))
        (root / "sessions" / "dev").mkdir(parents=True)
        flow = root / "flow"
        flow.mkdir()
        art = flow / "交付-DS-DEV-357-旧.md"
        art.write_text("# 旧交付\n", encoding="utf-8")
        mt = time.time() - 100
        os.utime(art, (mt, mt))
        with self._patch_root(root):
            res = wakeup._artifact_after_pending(
                "DS-DEV-357", "dev", {"dev": time.time() - 10},
                {"flow_override": str(flow)})
        self.assertIsNone(res, "old artifact before pending → should not block")

if __name__ == "__main__":
    unittest.main()
