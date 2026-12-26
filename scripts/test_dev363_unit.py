#!/usr/bin/env python3
"""scripts/test_dev363_unit.py —— DS-DEV-363 单测（隔离沙箱夹具，不碰正式盘）

覆盖 E1 单号视图完整 / E2 活跃度与停滞提示 / E4 只读与 --all。
所有夹具都建在临时目录内（含临时 git worktree），跑完删除。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import task_progress as tp

TID = "DS-DEV-900"


def _iso(delta_s: float) -> str:
    dt = datetime.now(timezone.utc) + timedelta(seconds=delta_s)
    return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")


def _write(path: Path, text: str, age_s: float = 0.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if age_s:
        ts = time.time() - age_s
        os.utime(path, (ts, ts))
    return path


def _make_git_worktree(repo: Path, wt: Path) -> None:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _write(repo / "README.md", "seed\n")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "seed"],
                   check=True, env={**os.environ, **env})
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", str(wt), "HEAD"],
                   check=True, env={**os.environ, **env})


def build_sandbox(root: Path, *, tid: str = TID, card_state: str = "check",
                  index_status: str = "已派发", hold_type: str | None = "await_done",
                  inbox_age_s: float = 0.0, claim_age_s: float = 60.0,
                  lease_delta_s: float = 3600.0, claimed_at_s: float | None = None,
                  wt_file_age_s: float = 0.0, poll_log_age_s: float = 0.0,
                  make_worktree: bool = True, extra_cards: dict | None = None) -> dict:
    repo = root / "repo"
    _write(repo / "orchestrator/v1/tasks/check" / f"{tid}.json", json.dumps({
        "task_id": tid, "index_row": 710, "role": "DEV", "line": "DS",
        "state": card_state, "pm_step": "accept",
        "last_check": {"ok": False, "index_word": index_status},
        "pending_at": {"check": time.time()},
        "history": [
            {"event": "create", "to": "inbox", "at": "2026-12-26T00:00:00Z"},
            {"event": "sync_from_index", "to": "check", "at": "2026-12-26T00:01:00Z"},
            {"event": "dispatch", "to": "check", "at": "2026-12-26T00:02:00Z"},
        ],
    }, ensure_ascii=False), age_s=5)
    _write(repo / "虚拟团队/流转/00-任务闭环索引.md",
           "| 编号 | 单号 | 状态 | 备注 |\n|---|---|---|---|\n"
           f"| **710** | **{tid}**（沙箱夹具） | **{index_status}** | 备注文字 |\n")
    if hold_type:
        _write(repo / "orchestrator/v1/state/hold" / f"{tid}.md",
               f"# HOLD：{tid}（索引 #710）\n\n- 时间：2026-12-26T04:40:02Z｜类型：{hold_type}\n"
               "- 处置：停在该态\n\n## 原因\n- 沙箱夹具原因首行\n", age_s=5)
    _write(repo / "虚拟团队/流转/_queue/inbox" / f"{tid}.1.md",
           f"---\ntid: {tid}\nrole: dev\nstage: check\nattempt: 1\n---\n# 待办\n",
           age_s=inbox_age_s)
    claimed_at = _iso(-claimed_at_s if claimed_at_s is not None else -claim_age_s)
    _write(repo / "虚拟团队/流转/_queue/claimed/dev" / f"{tid}.2.md",
           f"---\ntid: {tid}\nrole: dev\nstage: check\nattempt: 2\n"
           f"claimant: pid-1\nclaimed_at: {claimed_at}\n"
           f"lease_until: {_iso(lease_delta_s)}\n---\n# 待办\n", age_s=5)
    _write(repo / "虚拟团队/流转/_queue/outbox" / f"{tid}.2" / f"交付-{tid}-沙箱.md",
           f"# 交付：{tid}\n\n沙箱夹具\n", age_s=5)
    _write(repo / "虚拟团队/流转/_queue/_log" / "poll-dev-20261226T120000.log",
           "(node:1) ExperimentalWarning: SQLite is an experimental feature\n"
           "poll round start\nclaim moved\n", age_s=poll_log_age_s)
    _write(repo / "虚拟团队/流转/_queue/_log/2026-12-26.jsonl",
           json.dumps({"ts": _iso(-60), "kind": "claim", "tid": tid,
                       "role": "dev", "attempt": "2"}) + "\n")
    _write(repo / "orchestrator/v1/sessions/dev" / f"PENDING_{tid}.md",
           f"# PENDING {tid}\n", age_s=5)
    _write(repo / "虚拟团队/流转" / f"派单-{tid}-沙箱-开发.md",
           f"# 派单：{tid}\n", age_s=30)
    for extra_tid, state in (extra_cards or {}).items():
        _write(repo / "orchestrator/v1/tasks/done" / f"{extra_tid}.json",
               json.dumps({"task_id": extra_tid, "state": state}), age_s=5)
    wt = root / "fix-wt"
    if make_worktree:
        _make_git_worktree(repo, wt)
        _write(wt / f"notes-{tid}.md", "sandbox change\n", age_s=wt_file_age_s)
    return {"repo": repo, "wt": wt}


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    import contextlib
    with redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = tp.main(argv)
    return rc, out.getvalue(), err.getvalue()


class SandboxCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="t363_", dir="/tmp"))
        self.extra_env = {}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestE1SingleView(SandboxCase):
    def test_json_contains_t1_t2_fields(self):
        box = build_sandbox(self.tmp)
        rc, out, _ = run_main([TID, "--repo-root", str(box["repo"]), "--json"])
        self.assertEqual(rc, 0)
        v = json.loads(out)
        self.assertEqual(v["tid"], TID)
        self.assertTrue(v["T1"]["cards"], "应有卡片")
        card = v["T1"]["cards"][0]["card"]
        self.assertEqual(card["state"], "check")
        self.assertEqual(card["pm_step"], "accept")
        self.assertEqual(card["last_check"]["index_word"], "已派发")
        self.assertIn("check", card["pending_at"])
        self.assertEqual(len(card["history"][-3:]), 3)
        self.assertEqual(v["T1"]["index"]["status"], "已派发")
        self.assertLessEqual(len(v["T1"]["index"]["note_tail"]), 120)
        self.assertEqual(v["T1"]["hold"]["type"], "await_done")
        self.assertEqual(v["T1"]["hold"]["reason_first_line"], "沙箱夹具原因首行")
        areas = {t["area"] for t in v["T1"]["tickets"]}
        self.assertIn("inbox", areas)
        self.assertIn("claimed/dev", areas)
        self.assertIn("outbox", areas)
        claimed = [t for t in v["T1"]["tickets"] if t["area"] == "claimed/dev"][0]
        self.assertEqual(claimed["attempt"], "2")
        self.assertEqual(claimed["claimant"], "pid-1")
        self.assertEqual(claimed["lease_status"], "active")
        self.assertIsInstance(claimed["lease_remaining_s"], int)
        self.assertTrue(v["T1"]["receipts"]["sessions"])
        self.assertTrue(v["T1"]["log_records"])
        wts = {w["path"]: w for w in v["T2"]["worktrees"]}
        self.assertIn(str(box["wt"].resolve()), wts)
        w = wts[str(box["wt"].resolve())]
        self.assertTrue(w["related"])
        self.assertLessEqual(len(w["recent_files"]), 5)
        self.assertIn("notes-" + TID, w["recent_files"][0]["path"])
        self.assertTrue(v["T2"]["worker_logs"])
        self.assertEqual(v["T2"]["worker_logs"][0]["role"], "dev")
        self.assertTrue(v["T2"]["worker_logs"][0]["last_lines"])
        self.assertTrue(v["T2"]["related_recent"])

    def test_human_output_has_sections(self):
        box = build_sandbox(self.tmp)
        rc, out, _ = run_main([TID, "--repo-root", str(box["repo"])])
        self.assertEqual(rc, 0)
        for sec in ("T1 卡片", "T1 索引", "T1 hold", "T1 票盘",
                    "T2 执行活跃度", "T3 停滞/风险"):
            self.assertIn(sec, out)


class TestE2Warnings(SandboxCase):
    def _kinds(self, box, stale_min="10"):
        rc, out, _ = run_main([TID, "--repo-root", str(box["repo"]),
                               "--json", "--stale-min", stale_min])
        self.assertEqual(rc, 0)
        return [w["kind"] for w in json.loads(out)["T3"]["warnings"]], json.loads(out)

    def test_lease_expired(self):
        box = build_sandbox(self.tmp, lease_delta_s=-600, claim_age_s=30)
        kinds, _ = self._kinds(box)
        self.assertIn("lease_expired", kinds)

    def test_inbox_stale(self):
        box = build_sandbox(self.tmp, inbox_age_s=3600)
        kinds, _ = self._kinds(box)
        self.assertIn("inbox_stale", kinds)

    def test_workspace_idle(self):
        box = build_sandbox(self.tmp, wt_file_age_s=7200, claim_age_s=60,
                            lease_delta_s=3600)
        kinds, _ = self._kinds(box)
        self.assertIn("workspace_idle", kinds)

    def test_worker_log_stale(self):
        box = build_sandbox(self.tmp, poll_log_age_s=7200)
        kinds, _ = self._kinds(box)
        self.assertIn("worker_log_stale", kinds)

    def test_claim_timeout(self):
        box = build_sandbox(self.tmp, claimed_at_s=3 * 3600, lease_delta_s=600)
        kinds, _ = self._kinds(box)
        self.assertIn("claim_timeout", kinds)

    def test_hold_drift_is_warn(self):
        box = build_sandbox(self.tmp, hold_type="drift")
        kinds, v = self._kinds(box)
        self.assertIn("hold_drift", kinds)
        lvl = [w["level"] for w in v["T3"]["warnings"] if w["kind"] == "hold_drift"][0]
        self.assertEqual(lvl, "warn")

    def test_await_done_not_warning(self):
        box = build_sandbox(self.tmp, hold_type="await_done")
        kinds, v = self._kinds(box)
        self.assertIn("hold_await_done", kinds)
        warn_kinds = [w["kind"] for w in v["T3"]["warnings"] if w["level"] == "warn"]
        self.assertEqual(warn_kinds, [])

    def test_not_found(self):
        box = build_sandbox(self.tmp)
        rc, out, _ = run_main(["DS-DEV-999", "--repo-root", str(box["repo"]),
                               "--json", "--stale-min", "10"])
        self.assertEqual(rc, 0)
        kinds = [w["kind"] for w in json.loads(out)["T3"]["warnings"]]
        self.assertIn("not_found", kinds)
        rc2, human, _ = run_main(["DS-DEV-999", "--repo-root", str(box["repo"])])
        self.assertEqual(rc2, 0)
        self.assertIn("未找到", human)


class TestE4ReadOnlyAndAll(SandboxCase):
    def _snapshot(self, *roots: Path) -> dict:
        snap = {}
        for root in roots:
            for p in sorted(root.rglob("*")):
                if not p.is_file():
                    continue
                if ".git" in p.parts:
                    continue
                st = p.stat()
                snap[str(p)] = (st.st_mtime_ns, st.st_size,
                                hashlib.md5(p.read_bytes()).hexdigest())
        return snap

    def test_read_only_no_writes(self):
        box = build_sandbox(self.tmp)
        before = self._snapshot(box["repo"], box["wt"])
        rc, _, _ = run_main([TID, "--repo-root", str(box["repo"]), "--json"])
        self.assertEqual(rc, 0)
        rc2, _, _ = run_main(["--all", "--repo-root", str(box["repo"]), "--json"])
        self.assertEqual(rc2, 0)
        after = self._snapshot(box["repo"], box["wt"])
        self.assertEqual(before, after, "只读工具不得改动任何文件")

    def test_all_lists_only_inflight(self):
        box = build_sandbox(self.tmp, extra_cards={"DS-DEV-901": "done"})
        rc, out, _ = run_main(["--all", "--repo-root", str(box["repo"]), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        tids = [r["tid"] for r in data["inflight"]]
        self.assertIn(TID, tids)
        self.assertNotIn("DS-DEV-901", tids)

    def test_timeout_source_declared(self):
        box = build_sandbox(self.tmp)
        rc, out, _ = run_main([TID, "--repo-root", str(box["repo"]), "--json"])
        self.assertEqual(rc, 0)
        self.assertIn("timeout_source", json.loads(out))

    def test_bad_args_exit_2(self):
        rc, _, err = run_main(["--repo-root", str(self.tmp)])
        self.assertEqual(rc, 2)
        self.assertIn("需要", err)
        rc2, _, err2 = run_main([TID, "--repo-root", str(self.tmp / "nope")])
        self.assertEqual(rc2, 2)
        self.assertIn("不存在", err2)


run_main = run_main  # 明确模块级可调用

if __name__ == "__main__":
    unittest.main(verbosity=2)
