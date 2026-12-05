#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DE-275 三层防护公共模块单元测试（随仓库回归）。

覆盖：_net_guard 熔断开合/退避序列/备源切换、_disk_guard 阈值覆盖/原子写/WAL 工具、
_proc_lock 互斥跳过。全部隔离在 tmp_path，零生产依赖、零真实网络。
"""
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


@pytest.fixture
def guards(tmp_path, monkeypatch):
    """每用例独立状态文件/告警日志/锁目录。"""
    monkeypatch.setenv("NET_GUARD_STATE", str(tmp_path / "state.json"))
    monkeypatch.setenv("GUARD_ALERT_LOG", str(tmp_path / "alerts.log"))
    monkeypatch.setenv("GUARD_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setenv("NET_GUARD_COOLDOWN_S", "1800")
    for m in ("_net_guard", "_disk_guard", "_proc_lock"):
        sys.modules.pop(m, None)
    import _net_guard
    import _disk_guard
    import _proc_lock
    return _net_guard, _disk_guard, _proc_lock


def test_timeout_spec(guards):
    ng, _, _ = guards
    assert ng.REQUEST_TIMEOUT == (10, 30)   # 连接 10s / 读取 30s（派单 §P0-1）
    assert ng.BACKOFF_S == (5, 15, 45)      # 退避序列


def test_breaker_opens_after_threshold(guards, monkeypatch):
    ng, _, _ = guards
    monkeypatch.setattr(ng, "FAIL_THRESHOLD", 5)
    for _ in range(4):
        ng.record_fail("ep-x")
    assert not ng.breaker_open("ep-x")
    ng.record_fail("ep-x")
    assert ng.breaker_open("ep-x")          # 第 5 次 → 熔断开启
    assert ng.remaining_silence_s("ep-x") > 1700  # 约 30min 冷却


def test_guarded_call_fallback_on_open_breaker(guards, monkeypatch):
    ng, _, _ = guards
    monkeypatch.setattr(ng, "FAIL_THRESHOLD", 2)
    calls = {"primary": 0}

    def primary():
        calls["primary"] += 1
        raise ConnectionError("boom")

    for _ in range(2):
        try:
            ng.guarded_call("ep-y", primary, backoff=(), fallback=None)
        except ng.NetFailed:
            pass
    assert ng.breaker_open("ep-y")
    before = calls["primary"]
    out = ng.guarded_call("ep-y", primary, fallback=lambda: "BK")
    assert out == "BK" and calls["primary"] == before  # 熔断期主源零请求


def test_guarded_call_retries_then_fallback(guards):
    ng, _, _ = guards
    seq = {"n": 0}

    def flaky():
        seq["n"] += 1
        raise TimeoutError("t")

    t0 = time.time()
    out = ng.guarded_call("ep-z", flaky, backoff=(0, 0, 0),
                          fallback=lambda: "BK")
    assert out == "BK" and seq["n"] == 4    # 1 主 + 3 退避重试


def test_state_persisted_json(guards, tmp_path):
    ng, _, _ = guards
    ng.record_fail("ep-p", n=2)
    st = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert len(st["ep-p"]["fails"]) == 2


def test_disk_threshold_override_and_alert(guards, monkeypatch, tmp_path):
    _, dg, _ = guards
    monkeypatch.setenv("GUARD_MIN_FREE_MB", "999999999")  # 模拟盘满
    assert not dg.ensure_disk_space("unit-test")
    log = tmp_path / "alerts.log"
    assert log.exists() and "磁盘不足" in log.read_text(encoding="utf-8")
    monkeypatch.setenv("GUARD_MIN_FREE_MB", "1")          # 正常放行
    assert dg.ensure_disk_space("unit-test-ok")


def test_atomic_write(guards, tmp_path):
    _, dg, _ = guards
    target = tmp_path / "sub" / "f.json"
    dg.atomic_write_json(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}
    assert not list(tmp_path.glob("sub/*.tmp*"))          # 无残留临时文件


def test_wal_checkpoint_isolated(guards, tmp_path):
    _, dg, _ = guards
    db = tmp_path / "t.db"
    con = sqlite3.connect(str(db))
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t(x)")
    con.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(20000)])
    con.commit()
    assert dg.wal_size_bytes(db) > 0
    assert dg.checkpoint_if_wal_over(db, limit_bytes=1024)
    assert dg.wal_size_bytes(db) == 0
    con.close()


def test_proc_lock_acquire_ok(guards):
    """同进程持锁返回句柄（flock 语义下同进程二次 acquire 为锁转换，非生产场景；
    真实互斥语义由跨进程用例 test_proc_lock_busy_child_skips 验证）。"""
    _, _, pl = guards
    fh = pl.acquire("unit-demo", exit_on_busy=False)
    assert fh is not None


def test_proc_lock_busy_child_skips(guards, tmp_path):
    """子进程持锁 → 第二进程跳过 exit 0（验收判据 3 的进程间语义）。"""
    holder = tmp_path / "holder.py"
    holder.write_text(
        "import sys, time\n"
        f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
        "import _proc_lock as pl\n"
        f"import os; os.environ['GUARD_LOCK_DIR']={str(tmp_path / 'locks')!r}\n"
        "pl.acquire('xproc')\n"
        "print('H', flush=True)\n"
        "time.sleep(float(__import__('os').environ.get('HOLD_S', '5')))\n", encoding="utf-8")
    env = {"GUARD_LOCK_DIR": str(tmp_path / "locks"), "HOLD_S": "5", "PATH": "/usr/bin:/bin"}
    p1 = subprocess.Popen([sys.executable, str(holder)],
                          stdout=subprocess.PIPE, text=True, env=env)
    time.sleep(1.0)
    p2 = subprocess.run([sys.executable, str(holder)],
                        capture_output=True, text=True, timeout=20, env=env)
    p1.terminate(); p1.wait(timeout=10)
    assert p2.returncode == 0 and "已在跑，跳过" in p2.stdout
