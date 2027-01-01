#!/usr/bin/env python3
"""orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py —— DS-DEV-733 CodeBuddy 唤醒三件套加固单测

覆盖派单 §三 判据 C1–C4 与 §三-B 反例 R1–R5（单元级，真实代码路径，全沙箱）：
  C1  存活判定：心跳新鲜 + lease 未过期 → 活；心跳过期/lease 过期 → 死；
      `hand@*` 不可判保留；`pid-*` 旧 zcode 判据不回退。
  C2  seal 失败退避：base*2^(n-1)（1m/2m/4m）；退避期内 plan_round 不唤醒不重投；
      达 SEAL_FAIL_MAX_COUNT=3 → 票移 bad/ + `seal_fail_isolated` + `report_pm`。
  C3  同一票单飞锁：同角色 claimed 有在飞会话 → plan_round 拒绝唤醒（`poll_single_flight`）。
  C4  会话自动清理：已 seal / 已回盘 / 孤儿 claimant / 无票退出 → 归档（manifest + 清心跳 +
      摘登记）；在飞会话不归档。
  R1  CodeBuddy 会话在跑、cmdline 无 zcode、心跳新鲜 → 判活，票不回 inbox、不重唤醒。
  R2  心跳过期且无 DONE/seal → 判死回盘（attempt 不变），允许一次重唤醒。
  R3  seal_fail_count=1 后立刻下一轮 poll → 退避期内不唤醒；达上限隔离 bad/。
  R4  同票 claimed 未释放时并发第二次 poll → 单飞锁拒绝，不产生第二个会话。
  R5  在飞 / 常驻会话进入清理扫描 → 不归档、不删除。

全部用临时目录（tempfile）+ `FT_CODEBUDDY_STATE_DIR` 注入沙箱状态目录；
真实 `虚拟团队/`、`data/`、`~/.codebuddy` 零写入（`FT_CODEBUDDY_HOME` 也指向沙箱）。
运行：`.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q`
或：  `.venv/bin/python orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py`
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
    """相对现在的 ISO 串（带时区，与票面 lease_until 同口径）。"""
    return (datetime.now(qt.TZ) + timedelta(seconds=delta_s)).isoformat(timespec="seconds")


def _inbox_ticket(q: qt.Queue, tid: str, role: str = "qa", attempt: int = 1,
                  stage: str = "dev") -> Path:
    p = q.inbox / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, stage, "P1", attempt, pointer="指针-x", by="PM")
    qt.write_ticket(p, fm, f"# 待办：{tid}\n")
    return p


def _claim(q: qt.Queue, tid: str, role: str = "qa", attempt: int = 1,
           claimant: str = "", lease_s: float = 7200,
           stage: str = "dev", extra: dict | None = None) -> Path:
    """把票从 inbox 搬到 claimed 并写 claimant/lease（等价 claim 落盘）。"""
    src = q.inbox / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, stage, "P1", attempt, pointer="指针-x", by="PM")
    fm["claimant"] = claimant
    fm["claimed_at"] = qt.now_iso()
    fm["lease_until"] = _iso(lease_s)
    if extra:
        fm.update({k: str(v) for k, v in extra.items()})
    dst = q.claimed_role(role) / f"{tid}.{attempt}.md"
    qt.write_ticket(dst, fm, f"# 待办：{tid}\n")
    src.unlink(missing_ok=True)
    return dst


def _sealed(q: qt.Queue, tid: str, attempt: int = 1) -> None:
    d = q.outbox / f"{tid}.{attempt}"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"DONE_{tid}.md").write_text("done\n", encoding="utf-8")


def _events(q: qt.Queue) -> list[dict]:
    """读值班员流水 `_log/<date>.jsonl`（log_line 唯一落点）。"""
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


def _event_names(q: qt.Queue) -> list[str]:
    return [e.get("kind") for e in _events(q)]


class Sandbox(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="ft733-")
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

    # -- helpers ---------------------------------------------------------- #
    def heartbeat(self, sid: str, ts: float | None = None) -> Path:
        p = self.state / f"{sid}.heartbeat"
        p.write_text(f"{time.time() if ts is None else ts:.6f}\n", encoding="utf-8")
        return p

    def registry(self, sid: str, *, tid: str | None, attempt: int | None = None,
                 role: str = "qa", pid: int | None = None) -> None:
        qm._session_registry_append({
            "ts": qt.now_iso(), "session_id": sid, "role": role,
            "tid": tid, "attempt": attempt, "pid": pid,
        })


# --------------------------------------------------------------------------- #
# C1 存活判定
# --------------------------------------------------------------------------- #
class C1Liveness(Sandbox):
    def test_c1_fresh_heartbeat_valid_lease_is_alive(self):
        self.heartbeat("qa-a1")
        self.assertTrue(qm.probe_claimant("sid-qa-a1", _iso(7200)))

    def test_c1_stale_heartbeat_is_dead(self):
        self.heartbeat("qa-a2", time.time() - qm.HEARTBEAT_TTL_S - 60)
        self.assertFalse(qm.probe_claimant("sid-qa-a2", _iso(7200)))

    def test_c1_lease_expired_is_dead_even_with_fresh_heartbeat(self):
        self.heartbeat("qa-a3")
        self.assertFalse(qm.probe_claimant("sid-qa-a3", _iso(-60)))

    def test_c1_missing_heartbeat_is_dead(self):
        self.assertFalse(qm.probe_claimant("sid-qa-none", _iso(7200)))

    def test_c1_hand_claimant_is_undecidable(self):
        self.assertIsNone(qm.probe_claimant("hand@pm", _iso(7200)))
        self.assertIsNone(qm.probe_claimant("hand@user"))

    def test_c1_legacy_pid_zcode_still_alive(self):
        proc = self.root / "proc"
        (proc / "4242").mkdir(parents=True)
        (proc / "4242" / "cmdline").write_bytes(b"zcode\x00serve\x00")
        with mock.patch.object(qm, "_proc_root", lambda: proc):
            self.assertTrue(qm.probe_claimant("pid-4242"))

    def test_c1_legacy_pid_no_zcode_is_dead(self):
        proc = self.root / "proc"
        (proc / "4243").mkdir(parents=True)
        (proc / "4243" / "cmdline").write_bytes(b"bash\x00-c\x00sleep\x00")
        with mock.patch.object(qm, "_proc_root", lambda: proc):
            self.assertFalse(qm.probe_claimant("pid-4243"))

    def test_r1_codebuddy_cmdline_without_zcode_but_fresh_heartbeat_is_alive(self):
        """R1：CodeBuddy 会话在跑、cmdline 无 zcode、心跳新鲜 → 判活。"""
        proc = self.root / "proc"
        (proc / "5151").mkdir(parents=True)
        (proc / "5151" / "cmdline").write_bytes(b"node\x00codebuddy\x00-p\x00hi\x00")
        self.heartbeat("qa-poll-1")
        with mock.patch.object(qm, "_proc_root", lambda: proc):
            self.assertTrue(qm.probe_claimant("sid-qa-poll-1", _iso(7200)))

    def test_c1_lease_active_helper(self):
        self.assertIs(qm._lease_active(_iso(7200), time.time()), True)
        self.assertIs(qm._lease_active(_iso(-1), time.time()), False)
        self.assertIsNone(qm._lease_active(None, None))


# --------------------------------------------------------------------------- #
# C2 seal 失败退避 + 上限隔离
# --------------------------------------------------------------------------- #
class C2SealFailBackoff(Sandbox):
    def test_c2_backoff_progression(self):
        self.assertEqual(qt.SEAL_FAIL_BASE_S, 60)
        self.assertEqual(qt.SEAL_FAIL_MAX_COUNT, 3)
        self.assertEqual([qt._seal_fail_backoff_s(n) for n in (1, 2, 3, 4)],
                         [60, 120, 240, 480])

    def test_c2_failed_seal_writes_backoff_clock(self):
        p = _claim(self.q, "T-C2-1", claimant="sid-x")
        before = time.time()
        self.assertTrue(qt._note_seal_fail_on_ticket(p, ["交付文件不存在"]))
        fm, _ = qt.split_frontmatter(p.read_text(encoding="utf-8"))
        self.assertEqual(fm["seal_fail_count"], "1")
        self.assertIn("交付文件不存在", fm["last_seal_fail"])
        self.assertGreaterEqual(float(fm["seal_fail_at"]), before)
        self.assertGreater(qt.seal_fail_backoff_remaining(fm), 0)

    def test_c2_passing_seal_clears_backoff(self):
        p = _claim(self.q, "T-C2-2", claimant="sid-x")
        qt._note_seal_fail_on_ticket(p, ["x"])
        qt._note_seal_fail_on_ticket(p, None)
        fm, _ = qt.split_frontmatter(p.read_text(encoding="utf-8"))
        self.assertEqual(fm["seal_fail_count"], "0")
        self.assertEqual(fm["last_seal_fail"], "")
        self.assertNotIn("seal_fail_at", fm)
        self.assertEqual(qt.seal_fail_backoff_remaining(fm), 0)

    def test_c2_plan_round_skips_during_backoff(self):
        """R3：seal_fail_count=1 后立刻下一轮 poll → 退避期内不唤醒、不重投。"""
        _inbox_ticket(self.q, "T-C2-3")
        _inbox_ticket(self.q, "T-C2-3B")
        _claim(self.q, "T-C2-3", claimant="sid-qa-live",
               extra={"seal_fail_count": 1, "seal_fail_at": time.time()})
        self.heartbeat("qa-live")
        cands, _ = qm.plan_round(self.q, {}, 1800, datetime.now(qt.TZ), no_spawn=False)
        self.assertEqual(cands, [])
        names = _event_names(self.q)
        self.assertIn("poll_seal_backoff", names)
        self.assertNotIn("poll_single_flight", names)

    def test_c2_backoff_expires_then_wakeup_allowed(self):
        """C2：退避期过后（count=1 → 60s）允许唤醒。"""
        _inbox_ticket(self.q, "T-C2-6")
        _claim(self.q, "T-C2-6", claimant="sid-qa-live2",
               extra={"seal_fail_count": 1,
                      "seal_fail_at": time.time() - qt.SEAL_FAIL_BASE_S - 5})
        self.heartbeat("qa-live2")
        blocked, remain, _ = qm._seal_backoff_block(self.q, "qa")
        self.assertFalse(blocked)
        self.assertEqual(remain, 0.0)

    def test_c2_isolate_at_max_count(self):
        """C2：达上限 → 票移 bad/ + 日志 + 不再出现在唤醒候选。"""
        _inbox_ticket(self.q, "T-C2-4")
        p = _claim(self.q, "T-C2-4", claimant="sid-qa-bad",
                   extra={"seal_fail_count": qt.SEAL_FAIL_MAX_COUNT,
                          "seal_fail_at": time.time()})
        self.heartbeat("qa-bad")
        self.registry("qa-bad", tid="T-C2-4", attempt=1)
        out = qm._seal_fail_isolate_round(self.q)
        self.assertEqual(len(out), 1)
        self.assertTrue((self.q.bad / p.name).is_file())
        self.assertFalse(p.exists())
        names = _event_names(self.q)
        self.assertIn("seal_fail_isolated", names)
        self.assertIn("report_pm", names)
        # 会话随隔离归档，侧边栏不留死会话
        self.assertFalse((self.state / "qa-bad.heartbeat").exists())
        cands, _ = qm.plan_round(self.q, {}, 1800, datetime.now(qt.TZ), no_spawn=False)
        self.assertEqual(cands, [])

    def test_c2_isolate_dry_run_does_not_move(self):
        _inbox_ticket(self.q, "T-C2-5")
        p = _claim(self.q, "T-C2-5", claimant="sid-qa-dry",
                   extra={"seal_fail_count": 3})
        out = qm._seal_fail_isolate_round(self.q, dry_run=True)
        self.assertEqual(len(out), 1)
        self.assertTrue(p.exists())
        self.assertFalse((self.q.bad / p.name).exists())


# --------------------------------------------------------------------------- #
# C3 同一票单飞锁
# --------------------------------------------------------------------------- #
class C3SingleFlight(Sandbox):
    def test_c3_live_claim_blocks_second_wakeup(self):
        """R4：同票 claimed 未释放 + 新票进 inbox → 第二次 poll 被单飞锁拒绝。"""
        _inbox_ticket(self.q, "T-C3-1")
        _inbox_ticket(self.q, "T-C3-1B")
        _claim(self.q, "T-C3-1", claimant="sid-qa-flying")
        self.heartbeat("qa-flying")
        cands, _ = qm.plan_round(self.q, {}, 1800, datetime.now(qt.TZ), no_spawn=False)
        self.assertEqual(cands, [])
        self.assertIn("poll_single_flight", _event_names(self.q))

    def test_c3_dead_claimant_allows_rewake(self):
        """R2：心跳过期 → 判死 → 允许一次重唤醒（票仍在 inbox）。"""
        _inbox_ticket(self.q, "T-C3-2")
        _claim(self.q, "T-C3-2", claimant="sid-qa-dead")
        self.heartbeat("qa-dead", time.time() - qm.HEARTBEAT_TTL_S - 60)
        recs = qm.reclaim_dead_round(self.q, dry_run=False)
        self.assertEqual(len(recs), 1)
        self.assertIn("return_dead_claimant", _event_names(self.q))
        # 回盘后票在 inbox，单飞锁不再拦
        cands, _ = qm.plan_round(self.q, {}, 1800, datetime.now(qt.TZ), no_spawn=False)
        self.assertEqual([c["role"] for c in cands], ["qa"])
        self.assertNotIn("poll_single_flight", _event_names(self.q))

    def test_c3_reclaim_keeps_attempt_and_clears_claim_fields(self):
        _inbox_ticket(self.q, "T-C3-3", attempt=2)
        _claim(self.q, "T-C3-3", attempt=2, claimant="sid-qa-dead2")
        self.heartbeat("qa-dead2", time.time() - qm.HEARTBEAT_TTL_S - 60)
        qm.reclaim_dead_round(self.q, dry_run=False)
        back = self.q.inbox / "T-C3-3.2.md"
        self.assertTrue(back.is_file())
        fm, _ = qt.split_frontmatter(back.read_text(encoding="utf-8"))
        self.assertEqual(fm["attempt"], "2")
        self.assertNotIn("claimant", fm)
        self.assertNotIn("lease_until", fm)


# --------------------------------------------------------------------------- #
# C4 会话自动清理
# --------------------------------------------------------------------------- #
class C4SessionCleanup(Sandbox):
    def test_c4_sealed_session_archived(self):
        _inbox_ticket(self.q, "T-C4-1")
        _claim(self.q, "T-C4-1", claimant="sid-qa-s1")
        self.heartbeat("qa-s1")
        self.registry("qa-s1", tid="T-C4-1", attempt=1)
        _sealed(self.q, "T-C4-1")
        (self.q.claimed_role("qa") / "T-C4-1.1.md").unlink()
        out = qm.cleanup_round(self.q)
        self.assertEqual([r["reason"] for r in out], ["ticket_sealed"])
        self.assertFalse((self.state / "qa-s1.heartbeat").exists())
        man = (self.state / "archive_manifest.jsonl").read_text(encoding="utf-8")
        entry = json.loads(man.strip().splitlines()[-1])
        self.assertEqual(entry["session_id"], "qa-s1")
        self.assertEqual(entry["tid"], "T-C4-1")
        self.assertEqual(entry["reason"], "ticket_sealed")
        self.assertIn("removed", entry)

    def test_c4_in_flight_session_not_archived(self):
        """R5：在飞会话进入清理扫描 → 不归档、不删。"""
        _inbox_ticket(self.q, "T-C4-2")
        _claim(self.q, "T-C4-2", claimant="sid-qa-fly2")
        self.heartbeat("qa-fly2")
        self.registry("qa-fly2", tid="T-C4-2", attempt=1)
        out = qm.cleanup_round(self.q)
        self.assertEqual(out, [])
        self.assertTrue((self.state / "qa-fly2.heartbeat").exists())

    def test_c4_orphan_claimant_archived(self):
        """C4：票仍在 claimed 但 claimant 已换人 → 旧会话归档。"""
        _inbox_ticket(self.q, "T-C4-3")
        _claim(self.q, "T-C4-3", claimant="sid-qa-new")
        self.heartbeat("qa-old", time.time() - (qm.HEARTBEAT_TTL_S + 60))
        self.registry("qa-old", tid="T-C4-3", attempt=1, pid=999998)
        out = qm.cleanup_round(self.q)
        self.assertEqual([r["reason"] for r in out], ["orphan_claimant"])
        self.assertFalse((self.state / "qa-old.heartbeat").exists())
        self.assertTrue((self.state / "qa-new.heartbeat").exists() is False)

    def test_c4_live_pid_not_archived_even_if_ticket_missing(self):
        """R5：会话进程仍在跑（票未 seal）→ 不归档，哪怕票已离开 claimed。"""
        _inbox_ticket(self.q, "T-C4-5")
        self.heartbeat("qa-live5")
        self.registry("qa-live5", tid="T-C4-5", attempt=1, pid=os.getpid())
        out = qm.cleanup_round(self.q)
        self.assertEqual(out, [])
        self.assertTrue((self.state / "qa-live5.heartbeat").exists())

    def test_c4_no_ticket_session_archived_after_grace(self):
        """C4：无票轮询会话进程已退 + 心跳超 grace → 归档（R5 的反向）。"""
        self.heartbeat("qa-poll-20260101T000000-999", time.time() - (qm.HEARTBEAT_TTL_S + 60))
        self.registry("qa-poll-20260101T000000-999", tid=None, pid=999999)
        out = qm.cleanup_round(self.q, no_ticket_grace_s=60)
        self.assertEqual([r["reason"] for r in out], ["no_ticket_exit"])
        self.assertFalse((self.state / "qa-poll-20260101T000000-999.heartbeat").exists())

    def test_c4_running_no_ticket_session_kept(self):
        """R5：无票但进程仍在跑（常驻/在飞）→ 保留。"""
        sid = "qa-poll-20260101T000001-1"
        self.heartbeat(sid, time.time() - (qm.HEARTBEAT_TTL_S + 60))
        self.registry(sid, tid=None, pid=os.getpid())
        out = qm.cleanup_round(self.q, no_ticket_grace_s=60)
        self.assertEqual(out, [])
        self.assertTrue((self.state / f"{sid}.heartbeat").exists())

    def test_c4_archive_removes_codebuddy_session_file(self):
        """C4：CodeBuddy 会话记录文件按 session_id 精确删除。"""
        _inbox_ticket(self.q, "T-C4-4")
        _claim(self.q, "T-C4-4", claimant="sid-qa-s4")
        self.heartbeat("qa-s4")
        self.registry("qa-s4", tid="T-C4-4", attempt=1)
        _sealed(self.q, "T-C4-4")
        (self.q.claimed_role("qa") / "T-C4-4.1.md").unlink()
        proj = self.cbhome / "projects" / "-home-super-demo"
        proj.mkdir(parents=True)
        target = proj / "qa-s4.jsonl"
        target.write_text("{}\n", encoding="utf-8")
        other = proj / "qa-s4-other.jsonl"
        other.write_text("{}\n", encoding="utf-8")
        qm.cleanup_round(self.q)
        self.assertFalse(target.exists())
        self.assertTrue(other.exists(), "只删精确匹配，不误删同前缀会话")
        entry = json.loads((self.state / "archive_manifest.jsonl")
                           .read_text(encoding="utf-8").strip().splitlines()[-1])
        self.assertEqual(entry["removed"], [str(target)])


# --------------------------------------------------------------------------- #
# 集成：一轮 run_round 的隔离/归档接线
# --------------------------------------------------------------------------- #
class RunRoundWiring(Sandbox):
    def test_run_round_isolates_and_archives(self):
        _inbox_ticket(self.q, "T-RR-1")
        _claim(self.q, "T-RR-1", claimant="sid-qa-rr",
               extra={"seal_fail_count": 3, "seal_fail_at": time.time()})
        self.heartbeat("qa-rr")
        self.registry("qa-rr", tid="T-RR-1", attempt=1)
        res = qm.run_round(self.q.root, spawn=False, dry_run=False)
        self.assertEqual(len(res["seal_isolated"]), 1)
        self.assertEqual(res["archived"], [])
        self.assertTrue((self.q.bad / "T-RR-1.1.md").is_file())
        self.assertFalse((self.state / "qa-rr.heartbeat").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
