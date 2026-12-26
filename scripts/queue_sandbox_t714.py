#!/usr/bin/env python3
"""DS-DEV-714 · D-5（T15-1..T15-4）沙箱真跑（禁动正式票盘；队列根全在 /tmp；禁起真会话）。

用法：
  .venv/bin/python scripts/queue_sandbox_t714.py T15-1 T15-2 T15-3 T15-4 \
      [--repo /tmp/HEAD+713+D5树] [--evidence DIR]

--repo 缺省 = 本仓库；测「修复前」时指向 HEAD+713 树，测「修复后」时指向 HEAD+713+D-5 树。
值班员用 `--no-spawn --json` 真写一轮（只收死 claimant / 超时 / 收件，不投唤醒）。
seal 成功态由 outbox/<tid>.<attempt>/DONE_<tid>.md 在盘上复现（与 qt seal 通过后产物一致）。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = Path(sys.executable)


def sh(cmd: list[str], env: dict | None = None) -> subprocess.CompletedProcess:
    e = os.environ.copy()
    e.update(env or {})
    return subprocess.run(cmd, capture_output=True, text=True, env=e)


def qt(repo: Path, root: Path, *args: str) -> subprocess.CompletedProcess:
    return sh([str(PY), str(repo / "scripts" / "queue_ticket.py"),
               "--queue-root", str(root), *args])


def monitor_move(repo: Path, root: Path, env: dict | None = None) -> dict:
    """一轮值班员（真写、--no-spawn：不投唤醒、不起会话）。"""
    r = sh([str(PY), str(repo / "scripts" / "queue_monitor.py"),
            "--queue-root", str(root), "--repo-root", str(repo),
            "--baseline", "HEAD", "--no-spawn", "--json"], env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    line = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("{")][-1]
    return json.loads(line)


def log_entries(root: Path, kind: str, tid: str | None = None) -> list[dict]:
    out = []
    for f in sorted((root / "_log").glob("*.jsonl")):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            rec = json.loads(ln)
            if rec.get("kind") == kind and (tid is None or rec.get("tid") == tid):
                out.append(rec)
    return out


def fresh_queue(name: str, repo: Path = REPO) -> Path:
    root = Path(tempfile.mkdtemp(prefix=f"ft714_{name}_"))
    r = qt(repo, root, "init")
    assert r.returncode == 0, r.stdout + r.stderr
    return root


def issue(root: Path, tid: str, role: str, stage: str = "check", repo: Path = REPO) -> None:
    r = qt(repo, root, "issue", "--tid", tid, "--role", role, "--stage", stage,
           "--attempt", "1", "--priority", "P0", "--pointer", "派单-x.md")
    assert r.returncode == 0, r.stdout + r.stderr


def claim(root: Path, role: str, claimant: str, repo: Path = REPO) -> None:
    r = qt(repo, root, "claim", "--role", role, "--claimant", claimant)
    assert r.returncode == 0, r.stdout + r.stderr


def _spawn_zcode_pid() -> subprocess.Popen:
    """造一个 cmdline 含 `zcode` 的真进程（argv[0] 伪装，不真起会话）。"""
    return subprocess.Popen(["bash", "-c", "exec -a zcode sleep 60"])


def write_sealed_outbox(root: Path, tid: str, role: str, stage: str = "check") -> None:
    """复现 seal 成功产物：outbox/<tid>.1/DONE_<tid>.md + 合法交付件（qa 角色）。"""
    ob = root / "outbox" / f"{tid}.1"
    ob.mkdir(parents=True, exist_ok=True)
    rows = "\n".join(
        f"| E{i} | `true` | 摘要{i} | outbox/{tid}.1 | 2026-12-26 | 1 | d41d8cd98f00b204e9800998ecf8427e |"
        for i in range(1, 6))
    doc = (
        f"# 复核报告：{tid}\n\n"
        "## 三必答\n\n"
        "- 数据口径声明：沙箱不碰库，无口径变更。\n"
        "- 指标来源声明：沙箱真跑输出。\n"
        "- 未成交·未执行记录声明：无成交无执行，沙箱只读写 /tmp 队列根。\n\n"
        "## Evidence Matrix\n\n"
        "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
        "|---|---|---|---|---|---|---|\n"
        f"{rows}\n\n"
        + "填充说明：" + "x" * 200 + "\n")
    (ob / f"复核报告-{tid}-测试质量.md").write_text(doc, encoding="utf-8")
    (ob / f"DONE_{tid}.md").write_text(
        f"---\ntask_id: {tid}\ntid: {tid}\nrole: {role}\nstage: {stage}\n"
        f"attempt: 1\nstatus: done\ncreated_at: 2026-12-26T20:00:00+08:00\n"
        f"done_at: 2026-12-26T20:00:00+08:00\n---\n"
        f"# DONE · {tid} · 第 1 次\n\n> 机械体检通过，盖章。stage={stage} status=done\n",
        encoding="utf-8")


def _sealed_ticket(root: Path, tid: str, role: str, stage: str = "check",
                   repo: Path = REPO) -> subprocess.Popen:
    """issue → claim（假 zcode 进程）→ seal 产物落盘 → 杀进程，返回已死进程。"""
    issue(root, tid, role, stage, repo=repo)
    p = _spawn_zcode_pid()
    try:
        claim(root, role, f"pid-{p.pid}", repo=repo)
    finally:
        pass
    write_sealed_outbox(root, tid, role, stage)
    p.kill()
    p.wait()
    return p


# --------------------------------------------------------------------------- #
# T15
# --------------------------------------------------------------------------- #
def T15_1(repo: Path) -> str:
    """已 seal 的 claimed 票不被 return_dead_claimant 回盘，票进收件（route）流程。"""
    q = fresh_queue("t15_1", repo)
    tid = "DS-QA-901"
    _sealed_ticket(q, tid, "qa", repo=repo)
    out = monitor_move(repo, q)
    claimed = q / "claimed" / "qa" / f"{tid}.1.md"
    inbox = q / "inbox" / f"{tid}.1.md"
    pm_in = q / "pm_inbox" / f"{tid}.md"
    recs = log_entries(q, "return_dead_claimant", tid)
    rel = log_entries(q, "release_sealed_claimant", tid)
    lines = [
        f"queue={q}",
        f"monitor out={json.dumps(out, ensure_ascii=False)}",
        f"return_dead_claimant={json.dumps(recs, ensure_ascii=False)}",
        f"release_sealed_claimant={json.dumps(rel, ensure_ascii=False)}",
        f"claimed_exists={claimed.exists()} inbox_exists={inbox.exists()} pm_inbox_exists={pm_in.exists()}",
    ]
    assert not recs, f"T15-1 FAIL：已盖章票仍被回盘 {recs}"
    assert not claimed.exists(), "T15-1 FAIL：claimed 槽未释放"
    assert not inbox.exists(), "T15-1 FAIL：已盖章票被退回 inbox"
    assert pm_in.is_file(), "T15-1 FAIL：票未进收件（route）流程"
    lines.append("T15-1 PASS：无 return_dead_claimant、claimed 槽释放、pm_inbox 摘要已生成")
    return "\n".join(lines)


def T15_2(repo: Path) -> str:
    """未 seal 的死 claimant 仍按 D-4 回盘（回归）。"""
    q = fresh_queue("t15_2", repo)
    tid = "DS-DEV-902"
    issue(q, tid, "dev", repo=repo)
    p = _spawn_zcode_pid()
    claim(q, "dev", f"pid-{p.pid}", repo=repo)
    p.kill()
    p.wait()
    out = monitor_move(repo, q)
    recs = log_entries(q, "return_dead_claimant", tid)
    inbox = q / "inbox" / f"{tid}.1.md"
    lines = [
        f"queue={q}",
        f"monitor out={json.dumps(out, ensure_ascii=False)}",
        f"return_dead_claimant={json.dumps(recs, ensure_ascii=False)}",
        f"inbox_exists={inbox.exists()}",
    ]
    assert recs, "T15-2 FAIL：未 seal 的死 claimant 未回盘"
    assert inbox.is_file(), "T15-2 FAIL：票未退回 inbox"
    fm = {}
    for ln in inbox.read_text(encoding="utf-8").splitlines():
        if ln.startswith("attempt:"):
            fm["attempt"] = ln.split(":", 1)[1].strip()
    assert fm.get("attempt") == "1", f"T15-2 FAIL：attempt 变化 {fm}"
    lines.append("T15-2 PASS：return_dead_claimant 正常、attempt 仍为 1")
    return "\n".join(lines)


def T15_3(repo: Path) -> str:
    """同一票从 seal 到 accepted 之间，_log 里 claim 次数必须为 1。"""
    q = fresh_queue("t15_3", repo)
    tid = "DS-QA-903"
    _sealed_ticket(q, tid, "qa", repo=repo)
    before = len(log_entries(q, "claim", tid))
    monitor_move(repo, q)
    # 复现事故：若票被退回 inbox，下一轮唤醒会再领一次（本次事故 claim=2）
    inbox = q / "inbox" / f"{tid}.1.md"
    reclaimed_again = False
    if inbox.is_file():
        claim(q, "qa", "pid-999998", repo=repo)
        reclaimed_again = True
    monitor_move(repo, q)   # 再跑一轮，确认不重复唤醒
    claims = log_entries(q, "claim", tid)
    pm_in = q / "pm_inbox" / f"{tid}.md"
    lines = [
        f"queue={q}",
        f"claim_before_monitor={before} re_claimed={reclaimed_again} claim_after={len(claims)}",
        f"claims={json.dumps(claims, ensure_ascii=False)}",
        f"pm_inbox_exists={pm_in.is_file()}",
    ]
    assert before == 1, f"T15-3 FAIL：seal 前 claim 次数 {before}"
    assert len(claims) == 1, f"T15-3 FAIL：seal 到 accepted 之间 claim 次数={len(claims)}"
    lines.append("T15-3 PASS：seal 到 accepted 之间 _log 中 claim 次数 = 1")
    return "\n".join(lines)


def T15_4(repo: Path) -> str:
    """/proc 不可读保守：不可判 → 不回盘（不误收）。"""
    q = fresh_queue("t15_4", repo)
    tid = "DS-DEV-904"
    issue(q, tid, "dev", repo=repo)
    blocked = q.parent / f"{q.name}_proc_blocked"
    blocked.mkdir()
    blocked.chmod(0o000)
    try:
        claim(q, "dev", "pid-999999", repo=repo)
        out = monitor_move(repo, q, env={"FT_QUEUE_PROC_ROOT": str(blocked)})
    finally:
        blocked.chmod(0o700)
    claimed = q / "claimed" / "dev" / f"{tid}.1.md"
    recs = log_entries(q, "return_dead_claimant", tid)
    lines = [
        f"queue={q}",
        f"monitor out={json.dumps(out, ensure_ascii=False)}",
        f"return_dead_claimant={json.dumps(recs, ensure_ascii=False)}",
        f"claimed_exists={claimed.is_file()}",
    ]
    assert claimed.is_file(), "T15-4 FAIL：/proc 不可读时误收"
    assert not recs, f"T15-4 FAIL：不可判时写了 return_dead_claimant {recs}"
    lines.append("T15-4 PASS：/proc 不可读 → 票保留 claimed、无回盘记录")
    return "\n".join(lines)


TESTS = {
    "T15-1": (T15_1, "已 seal 的 claimed 票不被 return_dead_claimant 回盘，票进收件流程"),
    "T15-2": (T15_2, "未 seal 的死 claimant 仍按 D-4 回盘（回归）"),
    "T15-3": (T15_3, "seal 到 accepted 之间 claim 次数 = 1"),
    "T15-4": (T15_4, "/proc 不可读保守，不回盘"),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tests", nargs="*", default=["T15-1", "T15-2", "T15-3", "T15-4"])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--evidence", default=None)
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    ev = Path(a.evidence) if a.evidence else None
    if ev:
        ev.mkdir(parents=True, exist_ok=True)
    rc = 0
    for name in a.tests:
        fn, desc = TESTS[name]
        try:
            body = fn(repo)
            ok = True
        except AssertionError as e:
            body = f"ASSERT: {e}"
            ok = False
            rc = 1
        head = (f"# {name} · {desc}\n\n"
                f"- repo={repo}\n- 跑于 2026-12-26\n\n"
                f"## 输出\n\n```\n{body}\n```\n")
        print(f"[{name}] {'PASS' if ok else 'FAIL'}")
        print(body)
        if ev:
            (ev / f"{name}.md").write_text(head, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
