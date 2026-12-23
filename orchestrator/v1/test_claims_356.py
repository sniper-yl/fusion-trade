#!/usr/bin/env python3
"""orchestrator/v1 · test_claims_356.py —— DS-DEV-356 F4 认领（E3 + E8 心跳续期）

覆盖派单 §二.3 / §三 E3、E8：
  - 三态：acquired（新建）/ extended（同 nonce 续期）/ conflict（他人新鲜持有 → 冲突跳过）
  - 过期接管：now - heartbeat_at ≥ ttl_s → 允许 takeover（不冲突）
  - 心跳续期：同 nonce 刷新 heartbeat_at；错 nonce / 已过期 / 无认领 → False 且不复活
  - 释放：同 nonce 可释放；错 nonce 拒；缺省强制释放
  - 文件字段：task_id/stage/role/claimant{session_id,pid,host}/claimed_at/heartbeat_at/
    ttl_s/nonce/pointer_path；落点 `state/claims/<tid>__<stage>.json`

隔离：mock safeio.V1_ROOT → 临时目录，实盘 state/ 零触碰。
运行：cd orchestrator/v1 && python3 -m unittest -v test_claims_356
"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import claims
import safeio

T0 = datetime(2026, 12, 23, 0, 0, 0, tzinfo=timezone.utc)


class ClaimsSandbox(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_claims_")
        self.root = Path(self._tmp.name)
        self._patchers = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(safeio, "REPO_ROOT", self.root),
        ]
        for p in self._patchers:
            p.start()

    def tearDown(self):
        for p in reversed(self._patchers):
            p.stop()
        self._tmp.cleanup()


class TestAcquireThreeStates(ClaimsSandbox):
    def test_acquire_new(self):
        st, rec = claims.acquire("DS-DEV-901", "dev", "dev", session_id="s1", now=T0,
                                 pointer_path="虚拟团队/流转/派单-DS-DEV-901-x.md")
        self.assertEqual(st, claims.ACQUIRED)
        self.assertFalse(rec.get("takeover"))
        p = self.root / "state" / "claims" / "DS-DEV-901__dev.json"
        self.assertTrue(p.exists(), "claims 文件应落在 state/claims/<tid>__<stage>.json")
        on_disk = json.loads(p.read_text(encoding="utf-8"))
        # 字段契约（派单 §二.3）
        for k in ("task_id", "stage", "role", "claimant", "claimed_at",
                  "heartbeat_at", "ttl_s", "nonce", "pointer_path"):
            self.assertIn(k, on_disk, f"缺字段 {k}")
        self.assertEqual(on_disk["task_id"], "DS-DEV-901")
        self.assertEqual(on_disk["stage"], "dev")
        self.assertEqual(on_disk["ttl_s"], claims.TTL_S_DEFAULT)
        self.assertEqual(on_disk["ttl_s"], 7200)
        self.assertEqual(on_disk["claimant"]["session_id"], "s1")
        self.assertIn("pid", on_disk["claimant"])
        self.assertIn("host", on_disk["claimant"])
        self.assertEqual(on_disk["pointer_path"],
                         "虚拟团队/流转/派单-DS-DEV-901-x.md")

    def test_acquire_same_nonce_extends(self):
        st, rec = claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        self.assertEqual(st, claims.ACQUIRED)
        st2, rec2 = claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1",
                                   now=T0 + timedelta(seconds=600))
        self.assertEqual(st2, claims.EXTENDED)
        self.assertEqual(rec2["heartbeat_at"], "2026-12-23T00:10:00Z")
        self.assertEqual(rec2["nonce"], "N1")

    def test_acquire_other_nonce_conflict(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        st, rec = claims.acquire("DS-DEV-901", "dev", "dev", nonce="N2",
                                 now=T0 + timedelta(seconds=10))
        self.assertEqual(st, claims.CONFLICT)
        self.assertEqual(rec["nonce"], "N1", "冲突时返回原持有者，后来者跳过不抢占")

    def test_acquire_expired_takeover(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        # ttl=7200s：超过 7201s 后心跳不新鲜 → 可接管（takeover=True）
        t_late = T0 + timedelta(seconds=7201)
        st, rec = claims.acquire("DS-DEV-901", "dev", "dev", nonce="N2", now=t_late)
        self.assertEqual(st, claims.ACQUIRED)
        self.assertTrue(rec.get("takeover"))
        self.assertEqual(rec["nonce"], "N2")

    def test_acquire_exactly_ttl_is_fresh(self):
        # 边界：now - heartbeat_at == ttl_s 仍算新鲜（< ttl_s 才新鲜？按 is_fresh 实现判定）
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        t_edge = T0 + timedelta(seconds=7200)
        # 文档：心跳新鲜 = now - heartbeat_at < ttl_s；等于 TTL → 不新鲜 → 可接管
        self.assertFalse(claims.is_fresh(claims.read("DS-DEV-901", "dev"), now=t_edge))
        st, _ = claims.acquire("DS-DEV-901", "dev", "dev", nonce="N2", now=t_edge)
        self.assertEqual(st, claims.ACQUIRED)


class TestHeartbeatE8(ClaimsSandbox):
    def test_heartbeat_renews_same_nonce(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        ok = claims.heartbeat("DS-DEV-901", "dev", "N1", now=T0 + timedelta(seconds=600))
        self.assertTrue(ok)
        cur = claims.read("DS-DEV-901", "dev")
        self.assertEqual(cur["heartbeat_at"], "2026-12-23T00:10:00Z")
        # 续期后窗口从新心跳重算：距 T0+7200 的 600s 处仍新鲜
        self.assertTrue(claims.is_fresh(cur, now=T0 + timedelta(seconds=600) + timedelta(seconds=7199)))

    def test_heartbeat_wrong_nonce_rejected(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        self.assertFalse(claims.heartbeat("DS-DEV-901", "dev", "WRONG", now=T0))
        cur = claims.read("DS-DEV-901", "dev")
        self.assertEqual(cur["heartbeat_at"], "2026-12-23T00:00:00Z", "错 nonce 不得刷新")

    def test_heartbeat_after_expiry_does_not_revive(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        t_late = T0 + timedelta(seconds=7200)
        self.assertFalse(claims.heartbeat("DS-DEV-901", "dev", "N1", now=t_late),
                         "过期认领不得被心跳复活")
        self.assertIsNone(claims.holder("DS-DEV-901", "dev", now=t_late))

    def test_heartbeat_no_claim_false(self):
        self.assertFalse(claims.heartbeat("DS-NOPE", "dev", "N1", now=T0))


class TestRelease(ClaimsSandbox):
    def test_release_right_nonce(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        self.assertTrue(claims.release("DS-DEV-901", "dev", "N1"))
        self.assertIsNone(claims.read("DS-DEV-901", "dev"))

    def test_release_wrong_nonce_rejected(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        self.assertFalse(claims.release("DS-DEV-901", "dev", "N2"))
        self.assertIsNotNone(claims.read("DS-DEV-901", "dev"))

    def test_release_force_without_nonce(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        self.assertTrue(claims.release("DS-DEV-901", "dev"))
        self.assertIsNone(claims.read("DS-DEV-901", "dev"))

    def test_release_absent_false(self):
        self.assertFalse(claims.release("DS-NOPE", "dev", "N1"))


class TestPerStageIsolation(ClaimsSandbox):
    def test_same_tid_different_stage_independent(self):
        claims.acquire("DS-DEV-901", "dev", "dev", nonce="N1", now=T0)
        st, _ = claims.acquire("DS-DEV-901", "test", "qa", nonce="N2", now=T0)
        self.assertEqual(st, claims.ACQUIRED, "不同阶段认领互不干扰")
        paths = sorted(p.name for p in (self.root / "state" / "claims").glob("*.json"))
        self.assertEqual(paths, ["DS-DEV-901__dev.json", "DS-DEV-901__test.json"])


if __name__ == "__main__":
    unittest.main()
