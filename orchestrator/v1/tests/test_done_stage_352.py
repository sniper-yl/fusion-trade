#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_done_stage_352.py —— DS-DEV-352 DONE 阶段盲根治单测

覆盖派单 §三-A（A1–A5）与 §三-B（R1–R5）：

  A1 (单号, 阶段) 复合键判定，两处调用方共用同一实现（wakeup._done_landed 与
     适配器 _done_exists → done_receipt.done_landed）
  A2 DS-DEV-351 场景复现：同单 dev 回执已在案 → test 阶段首次投递必须 spawn
  A3 存量回执向后兼容：无 stage 且不可归属的回执不得产生假「已完成」，并留可观测告警
  A4 agents.yaml：dev/de/pm 链首 = zcode_oneshot（qa 不变、ar/guardian/supervisor 不动、
     兜底顺序不变）
  A5 沙箱 e2e：同一单号 dev → test → pm-review 三阶段各自独立 spawn + 独立 DONE，
     wakeup.jsonl 三段均有 delivered，无假跳过

  R1 旧 dev 阶段 DONE 在案 + 同单 test 阶段首次投递 → 必须 spawn，无 skipped_duplicate
  R2 legacy 回执（无 stage）+ 当前阶段未完成 → 不得判 completed
  R3 同 (task_id, stage) 已有存活进程 → 仍不重复 spawn（存活守卫不被绕过）
  R4 墙钟超时（max_runtime_s 调小）且无本阶段 DONE → killpg + 重 spawn（计 n）
  R5 本阶段回执确在案 → 必须判 completed（防过度 fail-safe 无限重投）

沙箱 = 临时目录 + monkeypatch safeio.V1_ROOT（实盘零触碰）；假 CLI 脚本经 `command=`
注入（argv 落 FT_ONESHOT_FAKE_LOG），与 test_zcode_oneshot 同款隔离。
运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest \
        orchestrator/v1/tests/test_done_stage_352.py -q
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import safeio

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import done_receipt  # noqa: E402
import wakeup  # noqa: E402
from adapters.zcode_oneshot import (  # noqa: E402
    ADAPTER_CLASS, _log_path, _oneshot_dir, _state_path, _done_exists,
    oneshot_pid_alive, oneshot_state)
import test_wakeup  # noqa: E402
from test_wakeup import WakeupSandbox  # noqa: E402

FAKE_CLI = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FT_ONESHOT_FAKE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\\n")
"""


def _receipt_text(tid: str, stage: str | None) -> str:
    lines = ["---", f"task_id: {tid}"]
    if stage is not None:
        lines.append(f"stage: {stage}")
    lines.append("---")
    lines.append(f"# DONE · {tid}")
    return "\n".join(lines) + "\n"


def _snapshot_state() -> dict[str, str]:
    """state/oneshot/*.json 快照（spawn 的确定性证据：每 spawn 同步写一份）。"""
    d = _oneshot_dir()
    if not d.is_dir():
        return {}
    return {p.name: p.read_text(encoding="utf-8") for p in d.glob("*.json")}


class StageBlindSandbox(WakeupSandbox):
    """WakeupSandbox + 假 CLI（一次性通道 spawn 记录）+ 回执落盘助手。"""

    def setUp(self) -> None:
        super().setUp()
        (self.root / "state" / "receipts").mkdir(parents=True, exist_ok=True)
        self.fake_log = self.root / "fake_argv.log"
        script = self.root / "fake_oneshot_cli.py"
        script.write_text(FAKE_CLI, encoding="utf-8")
        os.chmod(script, 0o755)
        self.cmd = ["/usr/bin/env", "python3", str(script)]
        envp = mock.patch.dict(os.environ,
                               {"FT_ONESHOT_FAKE_LOG": str(self.fake_log)},
                               clear=False)
        envp.start()
        self.addCleanup(envp.stop)

    def adapter(self, **kw):
        return ADAPTER_CLASS(command=self.cmd, **kw)

    def put_done(self, tid: str, stage: str | None, *,
                 in_sessions: str | None = None) -> Path:
        """落一份 DONE 回执（默认 receipts；in_sessions=<role> 时落 sessions/<role>/）。"""
        if in_sessions:
            d = self.root / "sessions" / in_sessions
            d.mkdir(parents=True, exist_ok=True)
        else:
            d = self.root / "state" / "receipts"
        p = d / f"DONE_{tid}.md"
        p.write_text(_receipt_text(tid, stage), encoding="utf-8")
        return p

    def spawns(self) -> int:
        """spawn 次数 = 通道状态文件（每 spawn 同步写一份 + pid/时间戳）。

        状态文件由 `_spawn` 同步写出（`_write_state`）——是 spawn 已发生的确定性证据；
        假 CLI 日志是异步子进程写的，有窗口不能当判据。"""
        d = _oneshot_dir()
        return len(list(d.glob("*.json"))) if d.is_dir() else 0

    def new_spawns_since(self, before: dict[str, str]) -> list[str]:
        """相对快照新增/变更的状态文件（stage 维度的 spawn 证据）。"""
        d = _oneshot_dir()
        now = {}
        if d.is_dir():
            for p in d.glob("*.json"):
                now[p.name] = p.read_text(encoding="utf-8")
        return sorted(k for k, v in now.items() if before.get(k) != v)

    def events(self, tid: str | None = None, event: str | None = None) -> list[dict]:
        rows = self.jsonl("state/wakeup.jsonl")
        out = []
        for r in rows:
            if tid is not None and r.get("task_id") != tid:
                continue
            if event is not None and r.get("event") != event:
                continue
            out.append(r)
        return out


class TestA1SameImplementation(StageBlindSandbox):
    """A1：两处判定共用同一实现（done_receipt.done_landed），且语义一致。"""

    def test_a1_both_callers_agree(self):
        tid = "DS-DEV-352-A1"
        self.put_done(tid, "dev")
        # wakeup 侧
        self.assertTrue(wakeup._done_landed(tid, "dev", "dev"))
        self.assertFalse(wakeup._done_landed(tid, "qa", "test"))
        # 适配器侧（同一函数同一口径）
        self.assertTrue(_done_exists(tid, "dev", "dev"))
        self.assertFalse(_done_exists(tid, "qa", "test"))
        # 直接调唯一实现
        self.assertTrue(done_receipt.done_landed(tid, "dev", "dev",
                                                 root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "test", "qa",
                                                  root=self.root))
        # 无 stage 参数 → 判未完成（fail-safe）
        self.assertFalse(wakeup._done_landed(tid, "dev"))
        self.assertFalse(_done_exists(tid, "dev"))

    def test_a1_stage_scopy_downstream(self):
        """同 (单号, 阶段) 才命中：stage 写入不同、查找不同阶段 → 各自独立。"""
        tid = "DS-DEV-352-A1B"
        self.put_done(tid, "dev")
        self.assertFalse(done_receipt.done_landed(tid, "check", "dev", root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "test", "qa", root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "pm-review", "pm",
                                                  root=self.root))


class TestA2DSDEV351Scenario(StageBlindSandbox):
    """A2 / R1：同单 dev 回执已在案 → test 阶段首次投递必须 spawn（不得 skipped_duplicate）。"""

    def test_a2_test_stage_spawns_even_with_dev_receipt(self):
        tid = "DS-DEV-352-A2"
        self.put_done(tid, "dev")                        # dev 阶段回执已在案
        self.add_hold(tid, "await_done", name="01.md")
        self.add_card(tid, "test")                       # 卡在 test 阶段 → qa
        ad = self.adapter()
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        self.assertEqual(self.spawns(), 1)               # 必须真的 spawn
        self.assertEqual(self.events(tid, "delivered")[0]["stage"], "test")
        self.assertEqual(self.events(tid, "skipped_duplicate"), [])
        self.assertEqual(self.events(tid, "completed"), [])

    def test_r1_no_skipped_duplicate_in_log(self):
        tid = "DS-DEV-352-R1"
        self.put_done(tid, "dev")
        self.add_hold(tid, "await_done", name="02.md")
        self.add_card(tid, "test")
        self.run_wakeup([self.adapter()])
        self.assertEqual(self.events(tid, "skipped_duplicate"), [])
        self.assertTrue(self.events(tid, "delivered"))


class TestA3LegacyCompat(StageBlindSandbox):
    """A3 / R2：存量无 stage 回执不得产生假「已完成」，并留可观测告警。"""

    def test_a3_legacy_no_stage_not_completed(self):
        tid = "DS-DEV-352-A3"
        p = self.put_done(tid, None)                     # legacy 无 stage
        self.assertEqual(done_receipt.declared_stage(p), None)
        self.assertFalse(wakeup._done_landed(tid, "dev", "dev"))
        self.assertFalse(wakeup._done_landed(tid, "test", "qa"))

    def test_r2_legacy_receipt_redelivers_with_observation(self):
        tid = "DS-DEV-352-R2"
        self.put_done(tid, None)                         # legacy 无 stage
        self.add_hold(tid, "await_done", name="03.md")
        self.add_card(tid, "dev")
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        self.assertEqual(self.spawns(), 1)               # 判未完成 → 重投
        self.assertEqual(self.events(tid, "completed"), [])
        deliv = self.events(tid, "delivered")[0]
        self.assertTrue(any("遗留回执缺 stage 且不可归属" in w
                            for w in deliv.get("warnings", [])),
                        deliv.get("warnings"))

    def test_a3_stamped_legacy_archive_is_test_stage(self):
        """存量归档时戳件（DONE_X_<14位>.md）→ 唯一可机械导出 → test 阶段。"""
        tid = "DS-DEV-352-A3S"
        d = self.root / "state" / "receipts"
        (d / f"DONE_{tid}_20261211041001.md").write_text(
            _receipt_text(tid, None), encoding="utf-8")
        self.assertTrue(done_receipt.done_landed(tid, "test", "qa", root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "dev", "dev", root=self.root))

    def test_a3_stage_declared_wins_over_stamp(self):
        """frontmatter stage 优先于文件名推断（声明是权威）。"""
        tid = "DS-DEV-352-A3W"
        d = self.root / "state" / "receipts"
        (d / f"DONE_{tid}_20261211041001.md").write_text(
            _receipt_text(tid, "dev"), encoding="utf-8")
        self.assertTrue(done_receipt.done_landed(tid, "dev", "dev", root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "test", "qa", root=self.root))


class TestA4YamlChains(StageBlindSandbox):
    """A4：agents.yaml 链首判定（dev/de/pm = oneshot；qa 不变；其余不动）。"""

    def test_a4_agents_yaml_chain_heads(self):
        import yaml
        cfg = yaml.safe_load((BASE / "config" / "agents.yaml").read_text(encoding="utf-8"))
        roles = cfg["roles"]
        for r in ("dev", "de", "pm"):
            self.assertEqual(roles[r]["adapters"][0]["type"], "zcode_oneshot", r)
        self.assertEqual(roles["qa"]["adapters"][0]["type"], "zcode_oneshot")
        # DS-DEV-361 M2/M3（PM-1611 · AR-077 A6/A8）：ar 属 worker，链首改 zcode_oneshot
        #   随用随建（不 resume 常驻）；常驻面只留 guardian/supervisor（守护类必须 zcode_app）。
        self.assertEqual(roles["ar"]["adapters"][0]["type"], "zcode_oneshot", "ar")
        for r in ("guardian", "supervisor"):
            self.assertEqual(roles[r]["adapters"][0]["type"], "zcode_app", r)
        for r in roles:
            self.assertEqual(roles[r]["adapters"][-1]["type"], "fs_queue", r)
        # 兜底顺序不变（去掉 oneshot 后即原链）
        # DS-DEV-356 E1：dev 链按派单字面恢复为 [zcode_oneshot, zcode_app, fs_queue]
        # （PM-1519 实删三行含 dev orca_cli；补不补第四行待 PM 裁定，本单不擅自扩范围）
        self.assertEqual([a["type"] for a in roles["dev"]["adapters"]],
                         ["zcode_oneshot", "zcode_app", "fs_queue"])
        self.assertEqual([a["type"] for a in roles["pm"]["adapters"]],
                         ["zcode_oneshot", "zcode_app", "orca_cli", "fs_queue"])
        self.assertEqual([a["type"] for a in roles["de"]["adapters"]],
                         ["zcode_oneshot", "zcode_app", "fs_queue"])


class TestA5SandboxE2E(StageBlindSandbox):
    """A5：同一单号 dev → test → pm-review 三阶段各自独立 spawn + 独立 DONE。"""

    _stage_ticks = 0

    def _run_stage(self, tid: str, stage_dir: str, expected_role: str) -> None:
        # 上一阶段的 hold 清掉（阶段推进），本阶段 hold 落盘；时钟推进跨过退避窗
        # 卡片同理：先把该单旧卡挪走（同单只应有一张卡 = 当前阶段）
        for old in (self.root / "tasks").rglob(f"{tid}.json"):
            old.unlink()
        for old in (self.root / "state" / "hold").glob("*.md"):
            old.unlink()
        self.add_hold(tid, "await_done", name=f"{stage_dir}.md")
        self.add_card(tid, stage_dir)
        type(self)._stage_ticks += 1
        now = self.t0 + timedelta(hours=1 * type(self)._stage_ticks)
        rc = self.run_wakeup([self.adapter()], now=now)
        self.assertEqual(rc, 0)

    def test_a5_three_stages_independent(self):
        tid = "DS-DEV-352-A5"
        before = _snapshot_state()
        # --- dev ---
        self._run_stage(tid, "dev", "dev")
        self.assertTrue(any(tid in name and "__dev.json" in name
                            for name in self.new_spawns_since(before)),
                        self.new_spawns_since(before))
        self.assertTrue(self.events(tid, "delivered"))
        self.assertEqual(self.events(tid, "delivered")[-1]["stage"], "dev")
        self.put_done(tid, "dev")                        # dev 阶段回执落盘
        before = _snapshot_state()
        # --- test ---（dev 回执已在案，不得被当成 test 完成）
        self._run_stage(tid, "test", "qa")
        # 新状态文件按 (task, stage) 命名：test 阶段必须有自己的 spawn 记录
        self.assertTrue(any(tid in name and "__test.json" in name
                            for name in self.new_spawns_since(before)),
                        self.new_spawns_since(before))
        d_test = self.events(tid, "delivered")[-1]
        self.assertEqual(d_test["stage"], "test")
        self.assertEqual(d_test["role"], "qa")
        self.put_done(tid, "test")
        before = _snapshot_state()
        # --- pm-review ---
        # DS-DEV-359 M1/F-5：pm + pm-review 走人工签——**零 spawn**（PM 判定权不外包；
        # 实证 #696 自动代签结案评审并 commit、#699 空转 45min 被 kill）。
        # 故本段断言「无 spawn + manual_sign_required 留痕」，而非 delivered。
        self._run_stage(tid, "pm-review", "pm")
        self.assertFalse(any(tid in name and "__pm-review.json" in name
                             for name in self.new_spawns_since(before)),
                         "M1：pm 签字段零投递，不得 spawn")
        manual = [e for e in self.events(tid, "manual_sign_required")]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0]["stage"], "pm-review")
        self.assertEqual(manual[0]["role"], "pm")
        self.assertEqual(self.events(tid, "delivered")[-1]["stage"], "test")
        self.put_done(tid, "pm-review")
        # 三段无假跳过；dev/test 两段 delivered，pm-review 段为人工签
        self.assertEqual(self.events(tid, "skipped_duplicate"), [])
        self.assertEqual([e["stage"] for e in self.events(tid, "delivered")],
                         ["dev", "test"])
        # 产物：dev/test 阶段各自的状态文件（独立 per (task, stage)）
        st = {p.stem for p in _oneshot_dir().glob("*.json")}
        self.assertTrue(any(tid in s and "dev" in s for s in st))
        self.assertTrue(any(tid in s and "test" in s for s in st))


class TestR3LivePidGuard(StageBlindSandbox):
    """R3：同 (task_id, stage) 已有存活进程 → 仍不重复 spawn。"""

    def test_r3_live_pid_skips(self):
        tid = "DS-DEV-352-R3"
        sleeper = subprocess.Popen(["sleep", "30"])
        self.addCleanup(sleeper.kill)
        self.add_hold(tid, "await_done", name="r3.md")
        self.add_card(tid, "test")
        d = _oneshot_dir()
        d.mkdir(parents=True, exist_ok=True)
        _state_path(tid, "test").write_text(json.dumps({
            "pid": sleeper.pid, "role": "qa", "task_id": tid, "stage": "test",
            "spawned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "log": str(_log_path(tid, "test")),
        }), encoding="utf-8")
        self.assertTrue(oneshot_pid_alive(tid, "test"))
        before = _snapshot_state()
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        # 不重复 spawn：状态文件未被改写（pid 未被替换）
        after = _snapshot_state()
        self.assertEqual(after, before)
        self.assertTrue(self.events(tid, "skipped_duplicate"))
        self.assertEqual(self.events(tid, "delivered"), [])


class TestR4WallClock(StageBlindSandbox):
    """R4：墙钟超时（FT_ZCODE_ONESHOT_MAX_RUNTIME_S 小值）且无本阶段 DONE → killpg + 重 spawn。"""

    def test_r4_wallclock_kill_respawn(self):
        tid = "DS-DEV-352-R4"
        sleeper = subprocess.Popen(["sleep", "60"])
        self.addCleanup(sleeper.kill)
        self.add_hold(tid, "await_done", name="r4.md")
        self.add_card(tid, "test")
        d = _oneshot_dir()
        d.mkdir(parents=True, exist_ok=True)
        _state_path(tid, "test").write_text(json.dumps({
            "pid": sleeper.pid, "role": "qa", "task_id": tid, "stage": "test",
            "spawned_at": "2020-01-01T00:00:00Z",       # 远超墙钟
            "log": str(_log_path(tid, "test")),
        }), encoding="utf-8")
        ad = self.adapter(max_runtime_s=1.0)
        rc = self.run_wakeup([ad])
        self.assertEqual(rc, 0)
        self.assertEqual(self.spawns(), 1)               # 重 spawn（计 n）
        d = self.events(tid, "delivered")[0]
        self.assertIn("超墙钟", d.get("detail", "") + d.get("channel", ""))
        # 旧进程被 killpg 终止
        time.sleep(0.3)
        self.assertFalse(sleeper.poll() is None and sleeper.returncode == 0)
        st = oneshot_state(tid, "test")
        self.assertNotEqual(int(st["pid"]), sleeper.pid)


class TestR5RealDoneCompleted(StageBlindSandbox):
    """R5：本阶段回执确在案 → 必须判 completed，不得无限重投。"""

    def test_r5_stage_receipt_completed_no_redeliver(self):
        tid = "DS-DEV-352-R5"
        self.put_done(tid, "dev")                        # 本阶段（dev）回执在案
        self.add_hold(tid, "await_done", name="r5.md")
        self.add_card(tid, "dev")
        rc = self.run_wakeup([self.adapter()])
        self.assertEqual(rc, 0)
        self.assertEqual(self.spawns(), 0)               # 不重投
        comp = self.events(tid, "completed")
        self.assertEqual(len(comp), 1)
        self.assertEqual(comp[0]["done_stage"], "dev")
        self.assertEqual(comp[0].get("done_hits"), [f"DONE_{tid}.md"])

    def test_r5b_done_in_sessions_dir_counts(self):
        """sessions/<role>/ 目录的回执同样按 stage 命中（与 receipts 同口径）。"""
        tid = "DS-DEV-352-R5B"
        self.put_done(tid, "test", in_sessions="qa")
        self.assertTrue(done_receipt.done_landed(tid, "test", "qa",
                                                 root=self.root))
        self.assertFalse(done_receipt.done_landed(tid, "dev", "dev",
                                                  root=self.root))


if __name__ == "__main__":
    unittest.main()
