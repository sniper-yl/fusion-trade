#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py —— DS-DEV-753 死 claimant 回收单测

覆盖派单 §三 判据 A1–A3：
  A1 根因：常驻会话自拟 claimant（dev-resident-* / de-main-*）此前不匹配
     SESSION_CLAIMANT_RE，落入「其它 claimant」分支且无同名心跳文件 → None
     （不可判→保留租约），死会话不被回收。
  A2 修复：probe_claimant 识别该形态并按「心跳 + 租约」判定（与 sid-*/codebuddy-* 同语义）：
     lease_until 过期→False；该 role 常驻心跳新鲜≤HEARTBEAT_TTL_S→True；
     心跳缺失/过期→False。三态契约不变：hand@*→None、sid-*/codebuddy-* 心跳+租约、
     pid-* cmdline、空 claimant None、其它未知 claimant 无心跳 None。
  A3 回收路径：模拟死会话（resident claimant + 无心跳/心跳过期 + 租约未到期）→
     reclaim_dead_round 把票退回 inbox（attempt 不变、清 claimant/lease 字段、留流水）；
     活会话（心跳新鲜）→ 不误回收。
全部用临时目录 + FT_CODEBUDDY_STATE_DIR 注入沙箱状态目录；不碰生产队列/状态/数据。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402


def _iso(delta_s: float) -> str:
    return (datetime.now(qt.TZ) + timedelta(seconds=delta_s)).isoformat(timespec="seconds")


def _inbox_ticket(q: qt.Queue, tid: str, role: str = "dev", attempt: int = 1,
                  stage: str = "check") -> Path:
    p = q.inbox / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, stage, "P1", attempt, pointer="指针-x", by="PM")
    qt.write_ticket(p, fm, f"# 待办：{tid}\n")
    return p


def _claim(q: qt.Queue, tid: str, claimant: str, role: str = "dev",
           attempt: int = 1, lease_s: float = 7200, stage: str = "check") -> Path:
    """把票从 inbox 搬到 claimed 并写 claimant/lease（等价 claim 落盘，沙箱）。"""
    src = q.inbox / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, stage, "P1", attempt, pointer="指针-x", by="PM")
    fm["claimant"] = claimant
    fm["claimed_at"] = qt.now_iso()
    fm["lease_until"] = _iso(lease_s)
    dst = q.claimed_role(role) / f"{tid}.{attempt}.md"
    qt.write_ticket(dst, fm, f"# 待办：{tid}\n")
    src.unlink(missing_ok=True)
    return dst


def _events(q: qt.Queue) -> list[dict]:
    out: list[dict] = []
    if not q.log.is_dir():
        return out
    for p in sorted(q.log.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


class Sandbox(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="ft753-")
        self.root = Path(self._tmp.name)
        self.q = qt.Queue(self.root / "_queue")
        self.state = self.root / "state" / "codebuddy_oneshot"
        self.state.mkdir(parents=True, exist_ok=True)
        self.cbhome = self.root / ".codebuddy"
        self._env = mock.patch.dict(os.environ, {
            "FT_CODEBUDDY_STATE_DIR": str(self.state),
            "FT_CODEBUDDY_HOME": str(self.cbhome),
        })
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def heartbeat(self, sid: str, ts: float | None = None) -> Path:
        p = self.state / f"{sid}.heartbeat"
        p.write_text(f"{time.time() if ts is None else ts:.6f}\n", encoding="utf-8")
        return p


# --------------------------------------------------------------------------- #
# A2 常驻自拟 claimant 判活：「心跳 + 租约」同语义
# --------------------------------------------------------------------------- #
class ResidentClaimantProbe(Sandbox):
    def test_resident_claimant_dead_no_heartbeat_is_false(self):
        """死会话（无心跳）：dev-resident-* → False（修复前返回 None）。"""
        self.assertIs(qm.probe_claimant("dev-resident-1516", _iso(7200)), False)

    def test_resident_claimant_stale_heartbeat_is_false(self):
        self.heartbeat("ft-dev-resident-20270102020102",
                       time.time() - qm.HEARTBEAT_TTL_S - 60)
        self.assertIs(qm.probe_claimant("dev-resident-1516", _iso(7200)), False)

    def test_resident_claimant_fresh_heartbeat_is_true(self):
        self.heartbeat("ft-dev-resident-20270102020102")
        self.assertIs(qm.probe_claimant("dev-resident-1516", _iso(7200)), True)

    def test_resident_claimant_lease_expired_is_false(self):
        self.heartbeat("ft-dev-resident-20270102020102")
        self.assertIs(qm.probe_claimant("dev-resident-1516", _iso(-60)), False)

    def test_de_main_claimant_recognized(self):
        """同形态的 de-main-* 也按 role 常驻心跳判定。"""
        self.heartbeat("ft-de-resident-20270101204844")
        self.assertIs(qm.probe_claimant("de-main-20270102", _iso(7200)), True)
        self.heartbeat("ft-de-resident-20270101204844",
                       time.time() - qm.HEARTBEAT_TTL_S - 60)
        self.assertIs(qm.probe_claimant("de-main-20270102", _iso(7200)), False)


# --------------------------------------------------------------------------- #
# A2 既有三态契约不变（逐条回归断言）
# --------------------------------------------------------------------------- #
class ContractUnchanged(Sandbox):
    def test_empty_claimant_none(self):
        self.assertIsNone(qm.probe_claimant(None))
        self.assertIsNone(qm.probe_claimant(""))
        self.assertIsNone(qm.probe_claimant("   "))

    def test_hand_claimant_is_none(self):
        self.assertIsNone(qm.probe_claimant("hand@pm", _iso(7200)))
        self.assertIsNone(qm.probe_claimant("hand@user"))

    def test_sid_heartbeat_lease_unchanged(self):
        self.heartbeat("qa-a1")
        self.assertIs(qm.probe_claimant("sid-qa-a1", _iso(7200)), True)
        self.assertIs(qm.probe_claimant("sid-qa-a1", _iso(-60)), False)
        self.heartbeat("qa-a2", time.time() - qm.HEARTBEAT_TTL_S - 60)
        self.assertIs(qm.probe_claimant("sid-qa-a2", _iso(7200)), False)
        self.assertIs(qm.probe_claimant("sid-qa-none", _iso(7200)), False)

    def test_codebuddy_claimant_unchanged(self):
        self.heartbeat("cb-1")
        self.assertIs(qm.probe_claimant("codebuddy-cb-1", _iso(7200)), True)

    def test_pid_cmdline_unchanged(self):
        proc = self.root / "proc"
        (proc / "4242").mkdir(parents=True)
        (proc / "4242" / "cmdline").write_bytes(b"zcode\x00serve\x00")
        with mock.patch.object(qm, "_proc_root", lambda: proc):
            self.assertIs(qm.probe_claimant("pid-4242"), True)
            self.assertIs(qm.probe_claimant("pid-4243"), False)

    def test_other_claimant_without_heartbeat_still_none(self):
        self.assertIsNone(qm.probe_claimant("some-random-claimant", _iso(7200)))


# --------------------------------------------------------------------------- #
# A3 回收路径：死会话被退回 inbox；活会话不误回收
# --------------------------------------------------------------------------- #
class DeadClaimantReclaim(Sandbox):
    def test_dead_resident_claimant_reclaimed_to_inbox(self):
        _inbox_ticket(self.q, "T-753-1")
        src = _claim(self.q, "T-753-1", claimant="dev-resident-1516")
        self.assertTrue(src.is_file())
        recs = qm.reclaim_dead_round(self.q, dry_run=False)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["tid"], "T-753-1")
        back = self.q.inbox / "T-753-1.1.md"
        self.assertTrue(back.is_file())
        fm, _ = qt.split_frontmatter(back.read_text(encoding="utf-8"))
        self.assertEqual(fm["attempt"], "1")
        self.assertNotIn("claimant", fm)
        self.assertNotIn("lease_until", fm)
        self.assertNotIn("claimed_at", fm)
        self.assertIn("return_dead_claimant", [e.get("kind") for e in _events(self.q)])

    def test_stale_heartbeat_resident_claimant_reclaimed(self):
        self.heartbeat("ft-dev-resident-20270102020102",
                       time.time() - qm.HEARTBEAT_TTL_S - 60)
        _inbox_ticket(self.q, "T-753-2")
        _claim(self.q, "T-753-2", claimant="dev-resident-1516")
        recs = qm.reclaim_dead_round(self.q, dry_run=False)
        self.assertEqual(len(recs), 1)
        self.assertTrue((self.q.inbox / "T-753-2.1.md").is_file())

    def test_live_resident_claimant_not_reclaimed(self):
        self.heartbeat("ft-dev-resident-20270102020102")
        _inbox_ticket(self.q, "T-753-3")
        src = _claim(self.q, "T-753-3", claimant="dev-resident-1516")
        recs = qm.reclaim_dead_round(self.q, dry_run=False)
        self.assertEqual(recs, [])
        self.assertTrue(src.is_file())
        fm, _ = qt.split_frontmatter(src.read_text(encoding="utf-8"))
        self.assertEqual(fm.get("claimant"), "dev-resident-1516")


# --------------------------------------------------------------------------- #
# 心跳新鲜先续期（与 sid-* 同语义）
# --------------------------------------------------------------------------- #
class LeaseRenewResident(Sandbox):
    def test_resident_claimant_heartbeat_fresh_renews_lease(self):
        self.heartbeat("ft-dev-resident-20270102020102")
        _inbox_ticket(self.q, "T-753-4")
        claim = _claim(self.q, "T-753-4", claimant="dev-resident-1516",
                       lease_s=-60)
        out = qm.lease_renew_round(self.q, dry_run=False)
        self.assertEqual(len(out), 1)
        fm, _ = qt.split_frontmatter(claim.read_text(encoding="utf-8"))
        self.assertGreater(fm["lease_until"], qt.now_iso())


if __name__ == "__main__":
    unittest.main()
