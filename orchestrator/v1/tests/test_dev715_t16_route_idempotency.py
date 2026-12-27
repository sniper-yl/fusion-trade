#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev715_t16_route_idempotency.py —— DS-DEV-715 T16 attempt 感知幂等

覆盖派单 §二 T16-2/T16-3：
  T16-2 沙箱两轮：①同一 attempt 已路由 → 再跑 route_round 跳过；
                   ②attempt 递增（返工）→ 重新路由并生成新摘要。
  T16-3 既有行为回归：路由成功后摘要字段 + claimed 槽释放不回归。

被测改动点（scripts/queue_monitor.py T16 段）：
  - `_routed_attempt(summary)` 解析 pm_inbox 摘要里的 attempt 值；
  - `route_round()` 幂等判断由「tid 存在即跳过」改为「attempt 感知」。

`qt.check_delivery` 为 713/714 已验证组件、非本单改动点，沙箱内 mock 为全 ok，
使 route_round 全链路（幂等判断 → 摘要写入 → claimed 释放）真实执行。

全部用临时沙箱（tempfile），真实 tasks/、虚拟团队/流转/、data/ 零写入。
运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev715_t16_route_idempotency.py -v
"""
from __future__ import annotations
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent

sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402
import queue_monitor  # noqa: E402


def _write_done(outbox_dir: Path, tid: str, attempt: int, stage: str = "check") -> None:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    (outbox_dir / f"DONE_{tid}.md").write_text(
        f"---\ntask_id: {tid}\ntid: {tid}\nrole: dev\nstage: {stage}\n"
        f"attempt: {attempt}\nstatus: done\n---\n# DONE · {tid}\n",
        encoding="utf-8",
    )
    # 交付主文件：首行前缀 + 结论行（_summary_fields 读取用）
    (outbox_dir / f"交付-{tid}-测试.md").write_text(
        f"# 交付：{tid} · 测试\n\n结论：交付完成\n", encoding="utf-8"
    )
    (outbox_dir / f"patch-{tid}-测试.patch").write_text(
        "diff --git a/x b/x\n--- a/x\n+++ b/x\n", encoding="utf-8"
    )


def _make_queue(tmp: Path) -> qt.Queue:
    q = qt.Queue(tmp)
    q.outbox.mkdir(parents=True, exist_ok=True)
    q.pm_inbox.mkdir(parents=True, exist_ok=True)
    q.bad.mkdir(parents=True, exist_ok=True)
    q.claimed.mkdir(parents=True, exist_ok=True)
    return q


_OK = [{"item": "mock", "ok": True, "detail": "mocked"}]


class T16AttemptAwareRouting(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev715_t16_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.q = _make_queue(self.tmp)

    def _route(self):
        with mock.patch.object(qt, "check_delivery", return_value=_OK):
            return queue_monitor.route_round(self.q, self.tmp, None, False)

    def test_routed_attempt_parses_attempt_value(self):
        # 摘要存在且含 attempt=n → 返回 n
        s = self.tmp / "DS-DEV-990.md"
        s.write_text("- stage：check（attempt=3）\n", encoding="utf-8")
        self.assertEqual(queue_monitor._routed_attempt(s), 3)

    def test_routed_attempt_missing_file_returns_none(self):
        self.assertIsNone(queue_monitor._routed_attempt(self.tmp / "nope.md"))

    def test_routed_attempt_no_attempt_field_returns_none(self):
        s = self.tmp / "DS-DEV-990.md"
        s.write_text("- stage：check\n", encoding="utf-8")
        self.assertIsNone(queue_monitor._routed_attempt(s))

    def test_same_attempt_already_routed_skips(self):
        """T16-2 轮①：attempt=1 已路由 → 再跑 route_round 跳过，摘要不变。"""
        _write_done(self.q.outbox / "DS-DEV-990.1", "DS-DEV-990", 1)
        summary = self.q.pm_inbox / "DS-DEV-990.md"
        summary.write_text("- stage：check（attempt=1）\n旧摘要\n", encoding="utf-8")
        before = summary.read_text(encoding="utf-8")

        out = self._route()

        self.assertEqual([o for o in out if o["tid"] == "DS-DEV-990"], [])
        self.assertEqual(summary.read_text(encoding="utf-8"), before)

    def test_newer_attempt_reroutes_and_rewrites_summary(self):
        """T16-2 轮②：attempt=2（返工）→ 重新路由，生成含 attempt=2 的新摘要。"""
        _write_done(self.q.outbox / "DS-DEV-990.2", "DS-DEV-990", 2)
        summary = self.q.pm_inbox / "DS-DEV-990.md"
        summary.write_text("- stage：check（attempt=1）\n旧摘要\n", encoding="utf-8")

        out = self._route()

        hits = [o for o in out if o["tid"] == "DS-DEV-990"]
        self.assertEqual(len(hits), 1)
        self.assertTrue(hits[0]["ok"])
        self.assertIn("summary", hits[0])
        text = summary.read_text(encoding="utf-8")
        self.assertIn("attempt=2", text)
        self.assertNotIn("旧摘要", text)

    def test_routing_releases_claimed_slot(self):
        """T16-3 回归：路由成功后 claimed 槽被释放。"""
        _write_done(self.q.outbox / "DS-DEV-990.1", "DS-DEV-990", 1)
        claim = self.q.claimed_role("dev") / "DS-DEV-990.1.md"
        claim.parent.mkdir(parents=True, exist_ok=True)
        claim.write_text("---\ntid: DS-DEV-990\nattempt: 1\n---\nclaimant=pid-1\n",
                         encoding="utf-8")

        self._route()

        self.assertFalse(claim.exists())


if __name__ == "__main__":
    unittest.main()
