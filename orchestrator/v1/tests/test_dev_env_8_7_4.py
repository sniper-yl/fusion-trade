#!/usr/bin/env python3
"""test_dev_env_8_7_4.py —— 开发环境项 8/7/4 定向单测（2027-01-01 用户批准直做）。

8 唤醒冷却：可行动立即唤醒（绕冷却）、指纹变化绕冷却、进展绕上限并重置计数、
  max_wakes 仍防空转、非可行动旧口径不变、并行同票冷却可行动穿透。
4 SYS-11×单常驻：dev 并行两票合并一次主进程唤醒（content 列票+子代理指令），
  第二票不逐票 spawn/不过闸；subagent_dispatch fake 并行回收/失败标红。
7 safe_commit：tmp git 仓实测私有暂存区（别人暂存不夹带不堵单、同名异版保留、
  目录/通配拒绝、dry-run 不动暂存、hook 拦截、中文路径）。
全沙箱 fake，不触真会话/真票盘/生产库。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402

TZ = ZoneInfo("Asia/Shanghai")
CFG = {"max_wakes_per_fingerprint": 3, "cooldown_s": 1800}


def _gate_q(tmp_path):
    return SimpleNamespace(state=tmp_path / "_state", root=tmp_path)


# ---------------------------------------------------------------- 8 冷却
def test_gate_actionable_bypasses_cooldown(tmp_path):
    q = _gate_q(tmp_path)
    now = datetime.now(TZ)
    fp = qm._fingerprint(["DS-DEV-901.1"])
    qm.record_wake_gate(q, "dev", fp, now, CFG)
    # 非可行动旧口径：冷却内挡
    allow, reason, _ = qm.check_wake_gate(q, "dev", fp, now + timedelta(minutes=4), CFG)
    assert (allow, reason) == (False, "cooldown")
    # 可行动：立即唤醒
    allow, _, _ = qm.check_wake_gate(q, "dev", fp, now + timedelta(minutes=4),
                                     CFG, actionable=True)
    assert allow


def test_gate_max_still_blocks_idle_spin(tmp_path):
    q = _gate_q(tmp_path)
    now = datetime.now(TZ)
    fp = qm._fingerprint(["DS-DEV-901.1"])
    for i in range(3):
        qm.record_wake_gate(q, "dev", fp, now + timedelta(minutes=i), CFG)
    allow, reason, count = qm.check_wake_gate(
        q, "dev", fp, now + timedelta(minutes=5), CFG, actionable=True)
    assert (allow, reason, count) == (False, "max_wakes", 3)


def test_gate_progress_bypasses_max_and_resets(tmp_path):
    q = _gate_q(tmp_path)
    now = datetime.now(TZ)
    fp = qm._fingerprint(["DS-DEV-901.1"])
    for i in range(3):
        qm.record_wake_gate(q, "dev", fp, now + timedelta(minutes=i), CFG)
    allow, _, count = qm.check_wake_gate(
        q, "dev", fp, now + timedelta(minutes=5), CFG,
        actionable=True, progress=True)
    assert allow and count == 0
    assert qm.record_wake_gate(q, "dev", fp, now + timedelta(minutes=6),
                               CFG, reset=True) == 1


def test_gate_fingerprint_change_bypasses(tmp_path):
    q = _gate_q(tmp_path)
    now = datetime.now(TZ)
    fp_old = qm._fingerprint(["pm-review/SL-QA-171.json"])
    for i in range(3):
        qm.record_wake_gate(q, "guardian", fp_old, now + timedelta(minutes=i), CFG)
    # 阶段流转 pm-review→test-review：指纹变（旧版只认文件名不变，挡签字）
    fp_new = qm._fingerprint(["test-review/SL-QA-171.json"])
    assert fp_new != fp_old
    assert qm.check_wake_gate(q, "guardian", fp_new, now, CFG)[0]


def _mk_queue(tmp_path):
    qroot = tmp_path / "queue"
    for sub in ("inbox", "claimed/dev", "claimed/qa", "outbox", "bad",
                "pm_inbox", "_log", "_state"):
        (qroot / sub).mkdir(parents=True, exist_ok=True)
    return qt.Queue(qroot)


def _dispatch(path, paths):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# 派单\n\n```yaml\nconflict:\n"
                    "  writes_tables: []\n  reads_tables: []\n"
                    "  external_source: \"\"\n"
                    f"  workspace_paths: [{', '.join(repr(p) for p in paths)}]\n"
                    "  parallel_ok: true\n```\n", encoding="utf-8")
    return path


def _inbox(q, tid, role, pointer):
    p = q.inbox / f"{tid}.1.md"
    fm = qt.make_ticket_fm(tid, role, "dev", "P1", 1,
                           pointer=str(pointer), by="PM")
    qt.write_ticket(p, fm, f"# 待办：{tid}\n")
    return p


def _pcfg(gray=("dev",)):
    return {"enabled": True, "gray_roles": list(gray),
            "limits": {"dev": 2, "qa": 2, "de": 2, "ar": 1,
                       "pm": 0, "guardian": 0, "supervisor": 0},
            "inbox_multi_threshold": 1}


def test_plan_parallel_actionable_bypasses_ticket_cooldown(tmp_path):
    q = _mk_queue(tmp_path)
    _inbox(q, "DS-DEV-901", "dev", _dispatch(tmp_path / "d1.md", ["ws/a1/"]))
    _inbox(q, "DS-DEV-902", "dev", _dispatch(tmp_path / "d2.md", ["ws/a2/"]))
    ledger = {"poll|dev|DS-DEV-901|1": qt.now_iso(),
              "poll|dev|DS-DEV-902|1": qt.now_iso()}
    now = qt.parse_iso(qt.now_iso())
    cands, _ = qm.plan_round(q, ledger, 1800, now, no_spawn=False,
                             parallel_cfg=_pcfg())
    assert {c["ticket"]["tid"] for c in cands} == {"DS-DEV-901", "DS-DEV-902"}


# ---------------------------------------------------------------- 4 子代理
def test_dev_parallel_batch_single_main_wake(tmp_path, monkeypatch):
    q = _mk_queue(tmp_path)
    _inbox(q, "DS-DEV-901", "dev", _dispatch(tmp_path / "d1.md", ["ws/a1/"]))
    _inbox(q, "DS-DEV-902", "dev", _dispatch(tmp_path / "d2.md", ["ws/a2/"]))
    monkeypatch.setattr(qm, "load_parallel_config", lambda *a, **k: _pcfg())
    calls = []

    def fake_poll(role, q_, repo, content=None, tid=None, attempt=None):
        calls.append({"role": role, "tid": tid, "content": content})
        return {"ok": True, "channel": "codebuddy_resident"}

    monkeypatch.setattr(qm, "poll_role", fake_poll)
    summary = qm.run_round(q.root, spawn=True, dry_run=False)
    assert len(calls) == 1, calls  # 单常驻只唤醒一次
    assert "DS-DEV-901" in calls[0]["content"]
    assert "DS-DEV-902" in calls[0]["content"]
    assert "subagent_dispatch.py" in calls[0]["content"]
    polled = {p["tid"]: p for p in summary["polled"]}
    assert set(polled) == {"DS-DEV-901", "DS-DEV-902"}
    assert all(p["ok"] for p in polled.values())
    assert any(p.get("dispatched_via") == "dev_main_batch"
               for p in polled.values())


def test_subagent_dispatch_parallel_collect(tmp_path):
    fake = tmp_path / "fake_cb.py"
    fake.write_text(
        "import os, sys, time\n"
        "tid=os.environ['FT_SUBAGENT_TID']\n"
        "d=os.environ['FT_FAKE_DIR']\n"
        "open(os.path.join(d,tid+'.running'),'w').write('1')\n"
        "time.sleep(0.5)\n"
        "peak=len([f for f in os.listdir(d) if f.endswith('.running')])\n"
        "open(os.path.join(d,tid+'.peak'),'w').write(str(peak))\n"
        "os.unlink(os.path.join(d,tid+'.running'))\n"
        "sys.exit(3) if tid.endswith('FAIL') else None\n"
        "open(os.environ['FT_SUBAGENT_RESULT'],'w').write('done '+tid)\n",
        encoding="utf-8")
    fake_dir = tmp_path / "fake"
    fake_dir.mkdir()
    env = dict(os.environ, FT_SUBAGENT_RESULTS_DIR=str(tmp_path / "results"),
               FT_FAKE_DIR=str(fake_dir))
    t0 = time.time()
    r = subprocess.run(
        [sys.executable, str(_REPO / "scripts/subagent_dispatch.py"),
         "--ticket", "DS-DEV-901", "--ticket", "DS-DEV-902", "--limit", "2",
         "--command", f"{sys.executable} {fake}",
         "--repo-root", str(tmp_path)],
        capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout.strip().splitlines()[-1])
    assert summary["ok"] and summary["count"] == 2
    peaks = [int((fake_dir / f"{t}.peak").read_text())
             for t in ("DS-DEV-901", "DS-DEV-902")]
    assert max(peaks) == 2 and time.time() - t0 < 1.0  # 真并行
    assert all(Path(x["result"]).is_file() for x in summary["results"])
    # 失败回收标红
    r2 = subprocess.run(
        [sys.executable, str(_REPO / "scripts/subagent_dispatch.py"),
         "--ticket", "DS-DEV-FAIL",
         "--command", f"{sys.executable} {fake}",
         "--repo-root", str(tmp_path)],
        capture_output=True, text=True, env=env, timeout=60)
    assert r2.returncode == 1
    assert not json.loads(r2.stdout.strip().splitlines()[-1])["ok"]


# ---------------------------------------------------------------- 7 提交
def _git(repo, *args, check=True):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True,
                          text=True, check=check)


def test_safe_commit_private_index(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "master")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    for name in ("a.txt", "b.txt", "c.txt"):
        (repo / name).write_text("base\n", encoding="utf-8")
    _git(repo, "add", "a.txt", "b.txt", "c.txt")
    _git(repo, "commit", "-qm", "PM-1 base")
    sc = str(_REPO / "scripts/safe_commit.sh")
    # 别人暂存 b，本次只提交 a：不夹带、不堵单、b 暂存保留、a 无幻影暂存
    (repo / "b.txt").write_text("other\n", encoding="utf-8")
    _git(repo, "add", "b.txt")
    (repo / "a.txt").write_text("mine\n", encoding="utf-8")
    r = subprocess.run(["bash", sc, "-m", "PM-2 only a", "--", "a.txt"],
                       cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(repo, "diff", "--name-only", "HEAD~1", "HEAD").stdout.split() == ["a.txt"]
    assert _git(repo, "diff", "--cached", "--name-only").stdout.split() == ["b.txt"]
    # 同名异版：别人暂存 c=v2，工作区 c=v3，提交 v3，暂存 v2 保留
    (repo / "c.txt").write_text("v2\n", encoding="utf-8")
    _git(repo, "add", "c.txt")
    (repo / "c.txt").write_text("v3\n", encoding="utf-8")
    r = subprocess.run(["bash", sc, "-m", "PM-3 c", "--", "c.txt"],
                       cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(repo, "show", "HEAD:c.txt").stdout == "v3\n"
    assert _git(repo, "show", ":c.txt").stdout == "v2\n"
    # 目录/通配/绝对路径拒绝
    (repo / "d").mkdir()
    for bad in ("d", "d/*", "/etc/hosts", "../x"):
        r = subprocess.run(["bash", sc, "-m", "PM-4 bad", "--", bad],
                           cwd=repo, capture_output=True, text=True)
        assert r.returncode != 0, bad
    # dry-run 不提交、不动共享暂存
    (repo / "a.txt").write_text("change\n", encoding="utf-8")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    r = subprocess.run(["bash", sc, "-m", "PM-5 dry", "--dry-run", "--", "a.txt"],
                       cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head
    assert "a.txt" not in _git(repo, "diff", "--cached", "--name-only").stdout.split()
    # pre-commit hook 拦截（私有 index 环境）
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    r = subprocess.run(["bash", sc, "-m", "PM-6 hook", "--", "a.txt"],
                       cwd=repo, capture_output=True, text=True)
    assert r.returncode != 0
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head
    hook.unlink()
    # 中文路径 + 新文件
    cn = repo / "虚拟团队"
    cn.mkdir()
    (cn / "纲领.md").write_text("z\n", encoding="utf-8")
    r = subprocess.run(["bash", sc, "-m", "PM-7 cn", "--",
                        "虚拟团队/纲领.md", "a.txt"],
                       cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    names = _git(repo, "-c", "core.quotepath=false", "diff",
                 "--name-only", "HEAD~1", "HEAD").stdout
    assert "纲领" in names and "a.txt" in names
