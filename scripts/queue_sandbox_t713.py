#!/usr/bin/env python3
"""DS-DEV-713 · T1–T7 沙箱真跑（禁动正式票盘；--queue-root 全在 /tmp；禁起真会话）。

值班员一律用 `--dry-run`（只算不投、不起进程），冷却用 `_state/spawned.json` 预置
「上一轮刚投过」来复现 30min 冷却窗口——这就是 T1 要判的那一秒。

用法：
  .venv/bin/python scripts/queue_sandbox_t713.py T1 T2 T3 ... [--evidence DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = REPO / ".venv" / "bin" / "python"
TZ = timezone(timedelta(hours=8))
ORCH = str(REPO / "orchestrator" / "v1" / "orchestrator.py")
QT = str(REPO / "scripts" / "queue_ticket.py")
MON = str(REPO / "scripts" / "queue_monitor.py")


def sh(cmd: list[str], env: dict | None = None, **kw) -> subprocess.CompletedProcess:
    e = None
    if env:
        e = {**os.environ, **env}
    return subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, env=e, **kw)


def qt(*args: str, root: Path) -> subprocess.CompletedProcess:
    return sh([str(PY), QT, "--queue-root", str(root), *args])


def orch(*args: str, root: Path) -> subprocess.CompletedProcess:
    return sh([str(PY), ORCH, *args, "--queue-root", str(root)])


def fresh_queue(name: str) -> Path:
    root = Path(tempfile.mkdtemp(prefix=f"ft713_{name}_"))
    r = qt("init", root=root)
    assert r.returncode == 0, r.stderr
    return root


def issue(root: Path, tid: str, role: str, stage: str = "check",
          attempt: int = 1, priority: str = "P0") -> None:
    r = qt("issue", "--tid", tid, "--role", role, "--stage", stage,
           "--attempt", str(attempt), "--priority", priority,
           "--pointer", "派单-x.md", root=root)
    assert r.returncode == 0, r.stdout + r.stderr


def monitor(root: Path) -> dict:
    """一轮值班员（dry-run：只算不投、不起会话）。"""
    r = sh([str(PY), MON, "--queue-root", str(root), "--repo-root", str(REPO),
            "--baseline", "HEAD", "--dry-run", "--json"])
    assert r.returncode == 0, r.stdout + r.stderr
    line = [l for l in r.stdout.splitlines() if l.strip().startswith("{")][-1]
    out = json.loads(line)
    out["_rc"] = r.returncode
    return out


def seed_cooldown(root: Path, role: str) -> None:
    """预置「该角色刚刚被投过」= 冷却窗口内（模拟上一轮 cron 已投）。"""
    p = root / "_state" / "spawned.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({f"poll|{role}": datetime.now(TZ).isoformat(timespec="seconds")},
                            ensure_ascii=False, indent=2), encoding="utf-8")


def log_entries(root: Path, kind: str) -> list[dict]:
    out = []
    for f in sorted((root / "_log").glob("*.jsonl")):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                if rec.get("kind") == kind:
                    out.append(rec)
    return out


def roles_polled(out: dict) -> list[str]:
    return [c["role"] for c in out.get("would_poll", [])]


# --------------------------------------------------------------------------- #
# D-1
# --------------------------------------------------------------------------- #
def T1() -> str:
    """同角色 2 张票：第 1 张已领取并收工（sealed），第 2 张在冷却窗口内的下一轮被唤醒。"""
    q = fresh_queue("t1")
    issue(q, "DS-DEV-901", "dev")
    issue(q, "DS-DEV-902", "dev")
    first = monitor(q)                      # 轮 1：无冷却 → 投 dev
    assert "dev" in roles_polled(first), first
    r = qt("claim", "--role", "dev", "--claimant", "pid-t1", root=q)  # 第 1 张被领走
    assert r.returncode == 0, r.stdout + r.stderr
    # 第 1 张收工（seal 写 DONE 件、票移出 claimed）→ 角色会话已结束
    ob = q / "outbox" / "DS-DEV-901.1"
    ob.mkdir(parents=True, exist_ok=True)
    (ob / "DONE_DS-DEV-901.md").write_text(
        "---\ntask_id: DS-DEV-901\nrole: dev\nstage: check\nstatus: done\n---\n",
        encoding="utf-8")
    (q / "claimed" / "dev" / "DS-DEV-901.1.md").unlink()
    seed_cooldown(q, "dev")                 # 冷却窗口内（上一轮刚投过）
    second = monitor(q)                     # 轮 2：≤1 分钟的下一轮 cron
    assert "dev" in roles_polled(second), f"T1 FAIL：第 2 张未被唤醒 {second}"
    bypass = log_entries(q, "poll_cooldown_bypass")
    assert any(e.get("role") == "dev" for e in bypass), "T1 FAIL：无穿透留痕"
    return (f"轮1 would_poll={roles_polled(first)}\n"
            f"轮2 would_poll={roles_polled(second)}（冷却窗口内仍投）\n"
            f"_log poll_cooldown_bypass={json.dumps(bypass, ensure_ascii=False)}")


def T2() -> str:
    """同角色 1 张票已 claim 未 seal：下一轮 cron 不再唤醒（不白起）。"""
    q = fresh_queue("t2")
    issue(q, "DS-DEV-911", "dev")
    issue(q, "DS-DEV-912", "dev")
    first = monitor(q)
    assert "dev" in roles_polled(first), first
    r = qt("claim", "--role", "dev", "--claimant", "pid-t2", root=q)
    assert r.returncode == 0, r.stdout + r.stderr
    seed_cooldown(q, "dev")
    second = monitor(q)                     # 轮 2：claimed 未 seal → 沉默
    assert "dev" not in roles_polled(second), f"T2 FAIL：白起 {second}"
    busy = [e for e in log_entries(q, "poll_claimed_busy") if e.get("role") == "dev"]
    assert busy, "T2 FAIL：无 poll_claimed_busy 留痕"
    return (f"轮1 would_poll={roles_polled(first)}\n"
            f"轮2 would_poll={roles_polled(second)}（claimed 未 seal → 不唤醒）\n"
            f"_log poll_claimed_busy={json.dumps(busy, ensure_ascii=False)}")


def T3() -> str:
    """单票场景与现状一致：票领走后无 inbox 余票 → 冷却内照旧跳过（poll_cooldown）。"""
    q = fresh_queue("t3")
    issue(q, "DS-DEV-921", "dev")
    first = monitor(q)
    assert "dev" in roles_polled(first), first
    r = qt("claim", "--role", "dev", "--claimant", "pid-t3", root=q)
    assert r.returncode == 0, r.stdout + r.stderr
    ob = q / "outbox" / "DS-DEV-921.1"
    ob.mkdir(parents=True, exist_ok=True)
    (ob / "DONE_DS-DEV-921.md").write_text(
        "---\ntask_id: DS-DEV-921\nrole: dev\nstage: check\nstatus: done\n---\n",
        encoding="utf-8")
    (q / "claimed" / "dev" / "DS-DEV-921.1.md").unlink()
    seed_cooldown(q, "dev")
    second = monitor(q)                     # 无票 → 无候选（不打扰）
    assert "dev" not in roles_polled(second), f"T3 FAIL：无票仍被投 {second}"
    return (f"轮1 would_poll={roles_polled(first)}\n"
            f"轮2 would_poll={roles_polled(second)}（inbox 已空 → 不打扰，原语义）\n"
            f"_log kinds={sorted({e.get('kind') for e in log_entries(q, 'poll_cooldown')})}")


# --------------------------------------------------------------------------- #
# D-2 / D-3（进程内沙箱：V1_ROOT / REPO_ROOT 全指 /tmp，禁写真实 tasks/ 与票盘）
# --------------------------------------------------------------------------- #
def _sandbox_v1(name: str):
    """进程内沙箱：复刻 test_dev362 的隔离口径，返回 (root, flow)。"""
    sys.path.insert(0, str(REPO / "orchestrator" / "v1"))
    import safeio  # noqa: E402
    import orchestrator as orch_mod  # noqa: E402
    import three_read  # noqa: E402

    root = Path(tempfile.mkdtemp(prefix=f"ft713_{name}_"))
    for rel in ("state/hold", "state/claims", "state/done_inbox", "state/todo",
                "tasks/inbox", "tasks/check", "tasks/dev", "tasks/test",
                "tasks/pm-review", "tasks/test-review", "tasks/done",
                "config", "sessions/dev", "sessions/qa", "sessions/de",
                "sessions/ar", "虚拟团队/流转"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    flow = root / "虚拟团队" / "流转"
    qroot = flow / "_queue"
    for rel in ("inbox", "outbox", "bad", "pm_inbox", "_log", "_state/void",
                "claimed/dev", "claimed/qa", "claimed/de", "claimed/ar"):
        (qroot / rel).mkdir(parents=True, exist_ok=True)
    auth = dict(three_read.AUTHORITY)
    auth["flow"] = flow
    patches = [
        mock.patch.object(safeio, "V1_ROOT", root),
        mock.patch.object(orch_mod, "V1_ROOT", root),
        mock.patch.object(orch_mod, "TASKS", root / "tasks"),
        mock.patch.object(orch_mod, "STATE", root / "state"),
        mock.patch.object(orch_mod, "HOLD", root / "state" / "hold"),
        mock.patch.object(orch_mod, "SESSIONS", root / "sessions"),
        mock.patch.object(orch_mod, "FLOW_DIR", flow),
        mock.patch.object(three_read, "AUTHORITY", auth),
        mock.patch.object(three_read, "REPO_ROOT", root),
    ]
    for p in patches:
        p.start()
    return root, flow, qroot, patches


def _add_card(root: Path, tid: str, state: str, role: str = "DEV", line: str = "DS", **extra):
    card = {"task_id": tid, "index_row": 963, "role": role, "line": line,
            "title": "", "state": state,
            "created_at": "2026-12-26T00:00:00Z",
            "history": [{"event": "create", "to": "inbox", "at": "2026-12-26T00:00:00Z"},
                        {"event": "sync", "to": state, "at": "2026-12-26T00:00:01Z"}],
            "pending_at": {}}
    card.update(extra)
    p = root / "tasks" / state / f"{tid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
    return card


def _inproc_sign(tid: str, step: str, qroot: Path):
    import orchestrator as orch_mod  # noqa: E402
    a = argparse.Namespace(id=tid, who="pm", step=step, reason="T 真跑",
                           verdict="pass", back_to=None, queue_root=str(qroot),
                           cmd="sign", role=None, stage=None, queue_root_=None)
    return orch_mod.cmd_sign(a)


def T4() -> str:
    """QA 卡在 pm-review 签 r11：不新增 QA 票、无 auto_issue、无 R11 todo。"""
    root, flow, qroot, patches = _sandbox_v1("t4")
    tid = "DS-QA-963"
    try:
        _add_card(root, tid, "pm-review", role="QA", line="DS", pm_step="r11")
        rc = _inproc_sign(tid, "r11", qroot)
        assert rc == 0, f"cmd_sign rc={rc}"
        ai = [e for e in log_entries(qroot, "auto_issue") if e.get("tid") == tid]
        assert not ai, f"T4 FAIL：仍自派 {ai}"
        inbox = sorted(p.name for p in (qroot / "inbox").glob(f"{tid}*"))
        assert not inbox, f"T4 FAIL：inbox 出现 {inbox}"
        todo = list((root / "state" / "todo").glob(f"R11_{tid}.md"))
        assert not todo, f"T4 FAIL：仍写 R11 todo {todo}"
        card = json.loads((root / "tasks" / "test" / f"{tid}.json").read_text(encoding="utf-8"))
        assert card["state"] == "test", card["state"]
        return (f"cmd_sign rc={rc}\n卡片 state={card['state']} pm_step={card.get('pm_step')}\n"
                f"inbox={inbox} auto_issue={ai} R11_todo={todo}")
    finally:
        for p in patches:
            p.stop()


def T5() -> str:
    """非 QA 卡（DEV）签 r11：行为不变，仍派 R11 票 + 转 test（回归）。"""
    root, flow, qroot, patches = _sandbox_v1("t5")
    tid = "DS-DEV-963"
    try:
        _add_card(root, tid, "pm-review", role="DEV", line="DS", pm_step="r11")
        rc = _inproc_sign(tid, "r11", qroot)
        assert rc == 0, f"cmd_sign rc={rc}"
        todo = list((root / "state" / "todo").glob(f"R11_{tid}.md"))
        assert todo, "T5 FAIL：DEV 单未写 R11 todo（回归破坏）"
        inbox = sorted(p.name for p in (qroot / "inbox").glob(f"{tid}*"))
        card = json.loads((root / "tasks" / "test" / f"{tid}.json").read_text(encoding="utf-8"))
        assert card["state"] == "test", card["state"]
        return (f"cmd_sign rc={rc}\n卡片 state={card['state']} "
                f"R11_todo={[p.name for p in todo]} inbox={inbox}")
    finally:
        for p in patches:
            p.stop()


def _sandbox_queue(name: str):
    """queue_ticket 沙箱：把 REPO_ROOT 指到 /tmp（_card_stage 才认沙箱卡片）。"""
    sys.path.insert(0, str(REPO / "scripts"))
    import queue_ticket as qtm  # noqa: E402
    root = Path(tempfile.mkdtemp(prefix=f"ft713_{name}_"))
    for rel in ("tasks/done", "tasks/dev", "tasks/test", "tasks/check",
                "tasks/pm-review", "tasks/test-review", "tasks/inbox"):
        (root / "orchestrator/v1" / rel).mkdir(parents=True, exist_ok=True)
    patch = mock.patch.object(qtm, "REPO_ROOT", root)
    patch.start()
    qroot = root / "q"
    qtm.Queue(qroot)
    for d in ("inbox", "outbox", "bad", "pm_inbox", "_log", "_state/void",
              "claimed/dev", "claimed/qa", "claimed/de", "claimed/ar"):
        (qroot / d).mkdir(parents=True, exist_ok=True)
    return root, qroot, qtm, patch


def _write_card(root: Path, tid: str, state: str) -> None:
    p = root / "orchestrator/v1/tasks" / state / f"{tid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"task_id": tid, "state": state}, ensure_ascii=False),
                 encoding="utf-8")


def T6() -> str:
    """对已 done 的卡片 return：直接落 _state/void/，inbox 空，无 poll_sent/唤醒。"""
    root, qroot, qtm, patch = _sandbox_queue("t6")
    tid = "DS-DEV-931"
    try:
        _write_card(root, tid, "done")
        issue(qroot, tid, "dev")
        r0 = qt("claim", "--role", "dev", "--claimant", "pid-t6", root=qroot)
        assert r0.returncode == 0, r0.stdout + r0.stderr
        a = argparse.Namespace(tid=tid, reason="T6 真跑", queue_root=str(qroot))
        rc = qtm.cmd_return(a)
        assert rc == 0, f"cmd_return rc={rc}"
        inbox = sorted(p.name for p in (qroot / "inbox").glob(f"{tid}*"))
        voids = sorted((qroot / "_state" / "void").glob(f"{tid}*"))
        assert not inbox, f"T6 FAIL：inbox 有票 {inbox}"
        assert voids, "T6 FAIL：_state/void 无票"
        text = voids[0].read_text(encoding="utf-8")
        assert "off_state:done" in text, f"T6 FAIL：void_reason 缺失\n{text}"
        mon = monitor(qroot)
        ps = log_entries(qroot, "poll_sent")
        assert not ps, "T6 FAIL：有 poll_sent"
        assert "dev" not in roles_polled(mon), mon
        return (f"cmd_return rc={rc}\nvoid 件={voids[0].name}\n"
                f"--- void 件 ---\n{text}\ninbox={inbox}；下一轮 would_poll={roles_polled(mon)}；"
                f"poll_sent={ps}")
    finally:
        patch.stop()


def T7() -> str:
    """test/dev 态卡片 return：仍按原语义重投 inbox（回归）。"""
    root, qroot, qtm, patch = _sandbox_queue("t7")
    tid = "DS-DEV-941"
    try:
        _write_card(root, tid, "dev")
        issue(qroot, tid, "dev")
        r0 = qt("claim", "--role", "dev", "--claimant", "pid-t7", root=qroot)
        assert r0.returncode == 0, r0.stdout + r0.stderr
        a = argparse.Namespace(tid=tid, reason="T7 真跑", queue_root=str(qroot))
        rc = qtm.cmd_return(a)
        assert rc == 0, f"cmd_return rc={rc}"
        inbox = sorted(p.name for p in (qroot / "inbox").glob(f"{tid}*"))
        assert inbox, "T7 FAIL：dev 态 return 未重投 inbox（回归破坏）"
        voids = sorted((qroot / "_state" / "void").glob(f"{tid}*"))
        assert not voids, f"T7 FAIL：dev 态被误作废 {voids}"
        return (f"cmd_return rc={rc}\ninbox={inbox}（attempt+1 重投，原语义）void={voids}")
    finally:
        patch.stop()


def monitor_move(root: Path, env: dict | None = None) -> dict:
    """一轮值班员（**真写**：`--no-spawn` 只收死 claimant/超时/收件，不投唤醒）。"""
    r = sh([str(PY), MON, "--queue-root", str(root), "--repo-root", str(REPO),
            "--baseline", "HEAD", "--no-spawn", "--json"], env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    line = [l for l in r.stdout.splitlines() if l.strip().startswith("{")][-1]
    out = json.loads(line)
    out["_rc"] = r.returncode
    return out


def _spawn_zcode_pid() -> subprocess.Popen:
    """造一个 cmdline 含 `zcode` 的真进程（argv[0] 伪装，不真起会话）。"""
    return subprocess.Popen(["bash", "-c", "exec -a zcode sleep 60"])


def T8() -> str:
    """D-4（T8）：claim 后 claimant 进程退出 → 下一轮退回 inbox、attempt 不变。"""
    q = fresh_queue("t8")
    tid = "DS-DEV-951"
    issue(q, tid, "dev")
    p = _spawn_zcode_pid()
    try:
        claimed = q / "claimed" / "dev" / f"{tid}.1.md"
        r = qt("claim", "--role", "dev", "--claimant", f"pid-{p.pid}", root=q)
        assert r.returncode == 0, r.stdout + r.stderr
        assert claimed.is_file(), "claim 后票应在 claimed"
        p.kill()
        p.wait()
        out = monitor_move(q)
        inbox = q / "inbox" / f"{tid}.1.md"
        assert not claimed.exists(), f"T8 FAIL：死 claimant 仍在 claimed\n{out}"
        assert inbox.is_file(), f"T8 FAIL：票未退回 inbox\n{out}"
        text = inbox.read_text(encoding="utf-8")
        assert "\nattempt: 1\n" in text, f"T8 FAIL：attempt 被改\n{text}"
        recs = log_entries(q, "return_dead_claimant")
        assert len(recs) == 1, f"T8 FAIL：return_dead_claimant 条数={len(recs)}"
        assert recs[0]["attempt"] == "1"
        return (f"claimant=pid-{p.pid}（kill 后已退出）\n"
                f"claimed={claimed.name} → inbox={inbox.name}（attempt 1 不变）\n"
                f"reclaimed={json.dumps(out.get('reclaimed'), ensure_ascii=False)}\n"
                f"return_dead_claimant={json.dumps(recs, ensure_ascii=False)}")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def T9() -> str:
    """D-4（T9）：claimant 是活 zcode 进程 → 票留 claimed，不写 return_dead_claimant。"""
    q = fresh_queue("t9")
    tid = "DS-DEV-952"
    issue(q, tid, "dev")
    p = _spawn_zcode_pid()
    try:
        claimed = q / "claimed" / "dev" / f"{tid}.1.md"
        r = qt("claim", "--role", "dev", "--claimant", f"pid-{p.pid}", root=q)
        assert r.returncode == 0, r.stdout + r.stderr
        assert claimed.is_file()
        out = monitor_move(q)
        assert claimed.is_file(), f"T9 FAIL：活 claimant 票被退回\n{out}"
        recs = log_entries(q, "return_dead_claimant")
        assert not recs, f"T9 FAIL：出现 return_dead_claimant {recs}"
        cmdline = Path(f"/proc/{p.pid}/cmdline").read_bytes().replace(b"\x00", b" ")
        return (f"claimant=pid-{p.pid}（存活，cmdline={cmdline.decode()!r}）\n"
                f"claimed={claimed.name} 保留\n"
                f"reclaimed={json.dumps(out.get('reclaimed'), ensure_ascii=False)}\n"
                f"return_dead_claimant={recs}")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def T10() -> str:
    """D-4（T10）：`/proc` 不可读 → 不可判，保持原租约不误收。"""
    q = fresh_queue("t10")
    tid = "DS-DEV-953"
    issue(q, tid, "dev")
    blocked = q.parent / f"{q.name}_proc_blocked"
    blocked.mkdir()
    blocked.chmod(0o000)
    try:
        r = qt("claim", "--role", "dev", "--claimant", "pid-999999", root=q)
        assert r.returncode == 0, r.stdout + r.stderr
        claimed = q / "claimed" / "dev" / f"{tid}.1.md"
        assert claimed.is_file()
        out = monitor_move(q, env={"FT_QUEUE_PROC_ROOT": str(blocked)})
        assert claimed.is_file(), f"T10 FAIL：不可判时误退\n{out}"
        recs = log_entries(q, "return_dead_claimant")
        assert not recs, f"T10 FAIL：不可判时写了 return_dead_claimant {recs}"
        return (f"FT_QUEUE_PROC_ROOT={blocked}（chmod 000，探不到 /proc）\n"
                f"claimant=pid-999999（本就无此进程，但根不可读 → 不可判）\n"
                f"claimed={claimed.name} 保留（不误收）\n"
                f"reclaimed={json.dumps(out.get('reclaimed'), ensure_ascii=False)}\n"
                f"return_dead_claimant={recs}")
    finally:
        blocked.chmod(0o700)


CASES = {"T1": T1, "T2": T2, "T3": T3, "T4": T4, "T5": T5, "T6": T6, "T7": T7,
         "T8": T8, "T9": T9, "T10": T10}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("case", nargs="+", choices=list(CASES))
    ap.add_argument("--evidence", default=None, help="证据输出目录（可选）")
    a = ap.parse_args()
    ev = Path(a.evidence) if a.evidence else None
    if ev:
        ev.mkdir(parents=True, exist_ok=True)
    rc = 0
    for c in a.case:
        print(f"\n===== {c} =====")
        try:
            body = CASES[c]()
            txt = f"# {c} PASS\n\n{body}\n"
        except AssertionError as e:
            txt = f"# {c} FAIL\n\n{e}\n"
            rc = 1
        except Exception as e:  # noqa: BLE001
            txt = f"# {c} ERROR\n\n{e!r}\n"
            rc = 1
        print(txt)
        if ev:
            (ev / f"{c}.md").write_text(txt, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
