#!/usr/bin/env python3
"""test_resident_singleflight.py —— 常驻唤醒单飞修复单测（2027-01-01 双 PM 事故）。

覆盖：
  1. per-role 锁 fail-closed：锁被存活进程持有 → skipped_duplicate 不 spawn。
  2. 并发双唤醒只起一个（线程并发 + fake command 慢启动）。
  3. 陈旧锁（锁主 pid 已死）可接管，正常 spawn。
  4. pytest 进程禁止真实 spawn（command=None 直接 skipped，不写 state）。
  5. state 已登记存活 pid → already_running 且 state 不被覆盖。
  6. worktree 与主树 state_dir 同一来源（git common dir 锚定）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

_V1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_V1))

from adapters import codebuddy_resident as cr  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    state = tmp_path / "state" / "resident"
    state.mkdir(parents=True)
    monkeypatch.setenv("FT_RESIDENT_STATE_DIR", str(state))
    monkeypatch.setenv("FT_AGENTS_RUNTIME", str(tmp_path / "agents_runtime.json"))
    monkeypatch.setenv("FT_RESIDENT_LOCK_WAIT_S", "0.3")
    marker = tmp_path / "spawned.txt"
    fake = tmp_path / "fake_codebuddy.py"
    fake.write_text(
        "import sys, time\n"
        f"open({str(marker)!r}, 'a').write('spawn\\n')\n"
        "time.sleep(2)\n", encoding="utf-8")
    return root, state, marker, [sys.executable, str(fake)]


def _spawns(marker: Path) -> int:
    return marker.read_text(encoding="utf-8").count("spawn") if marker.exists() else 0


def test_lock_busy_fail_closed_no_spawn(env):
    root, state, marker, command = env
    # 锁主 = 本测试进程（存活）→ 不得偷锁、不得无锁 spawn
    (state / "pm.lock").write_text(f"{os.getpid()} other-token 0\n", encoding="utf-8")
    info = cr.wake_resident("pm", "hi", root, command=command)
    assert info["ok"] is True and info["skipped_duplicate"] is True
    assert "lock_busy" in info["detail"]
    time.sleep(0.2)
    assert _spawns(marker) == 0
    assert not (state / "pm.json").exists()  # state 未被写


def test_concurrent_double_wake_single_spawn(env):
    root, state, marker, command = env
    results: list[dict] = []
    threads = [threading.Thread(
        target=lambda: results.append(
            cr.wake_resident("pm", "hi", root, command=command)))
        for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert len(results) == 2
    spawned = [r for r in results if not r.get("skipped_duplicate")]
    skipped = [r for r in results if r.get("skipped_duplicate")]
    assert len(spawned) == 1 and len(skipped) == 1, results
    time.sleep(0.3)
    assert _spawns(marker) == 1
    st = json.loads((state / "pm.json").read_text(encoding="utf-8"))
    assert st["pid"] == spawned[0]["pid"] and st["wake_count"] == 1


def test_stale_lock_dead_owner_takeover(env):
    root, state, marker, command = env
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (state / "pm.lock").write_text(f"{dead.pid} dead-token 0\n", encoding="utf-8")
    info = cr.wake_resident("pm", "hi", root, command=command)
    assert info["ok"] is True and not info.get("skipped_duplicate"), info
    time.sleep(0.3)
    assert _spawns(marker) == 1


def test_pytest_real_spawn_blocked(env):
    root, state, marker, _command = env
    info = cr.wake_resident("pm", "hi", root)  # command=None = 真二进制路径
    assert info["ok"] is True and info["skipped_duplicate"] is True
    assert "pytest_no_spawn" in info["detail"]
    assert not (state / "pm.json").exists()


def test_alive_pid_state_not_overwritten(env):
    root, state, marker, command = env
    before = {"role": "pm", "session_id": "ft-pm-resident-20270101",
              "pid": os.getpid(), "bootstrapped": True, "wake_count": 7}
    (state / "pm.json").write_text(json.dumps(before), encoding="utf-8")
    info = cr.wake_resident("pm", "hi", root, command=command)
    assert info["skipped_duplicate"] is True
    assert "already_running" in info["detail"]
    assert json.loads((state / "pm.json").read_text(encoding="utf-8")) == before
    time.sleep(0.2)
    assert _spawns(marker) == 0


def test_worktree_state_dir_anchored_to_main(tmp_path, monkeypatch):
    monkeypatch.delenv("FT_RESIDENT_STATE_DIR", raising=False)
    monkeypatch.delenv("FT_AGENTS_RUNTIME", raising=False)
    main = tmp_path / "main"
    main.mkdir()
    def git(*args, cwd=main):
        return subprocess.run(["git", "-C", str(cwd), *args],
                              capture_output=True, text=True, timeout=30)
    if git("init", "-q").returncode != 0:
        pytest.skip("git 不可用")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    (main / "f.txt").write_text("x\n", encoding="utf-8")
    git("add", "f.txt")
    assert git("commit", "-qm", "init").returncode == 0
    wt = tmp_path / "wt"
    assert git("worktree", "add", "-q", str(wt)).returncode == 0
    assert cr.state_dir(wt) == cr.state_dir(main)
    assert cr.registry_path(wt) == cr.registry_path(main)
    assert str(main) in str(cr.state_dir(wt))
