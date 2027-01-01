"""DS-DEV-746 · 遗留单自动建单机制测试（attempt 2：期限校验 + stdout 字面契约）。

覆盖派单 §三-A 验收门槛 A1–A3 与 §三-B 反例 R1–R3。
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "legacy_auto_issue.py"
sys.path.insert(0, str(REPO / "scripts"))


def run(legacy_dir: Path, qroot: Path, alerts: Path, cwd: Path = REPO,
        extra: list[str] | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--once",
           "--legacy-dir", str(legacy_dir),
           "--queue-root", str(qroot),
           "--alerts-file", str(alerts)]
    return subprocess.run(cmd + (extra or []), cwd=cwd, capture_output=True,
                          text=True, timeout=120)


def write_legacy(d: Path, name: str, tid: str, role: str = "开发",
                 cmd_line: str | None = ".venv/bin/python scripts/x.py",
                 due: str = "2027-02-01",
                 omit: tuple[str, ...] = ()) -> Path:
    p = d / name
    fields = {
        "遗留单号": tid,
        "来源单": "DS-DE-300",
        "遗留项": f"{tid} 遗留项",
        "验收命令": cmd_line,
        "关闭条件": "脚本就绪",
        "期限": due,
        "承接角色": role,
    }
    lines = [f"# 遗留 · {tid}", ""]
    for k, v in fields.items():
        if k in omit or v is None:
            continue
        lines.append(f"- {k}：{v}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def summary(out: str) -> dict[str, int]:
    line = [ln for ln in out.splitlines() if ln.startswith("SUMMARY ")][-1]
    return {k: int(v) for k, v in
            (kv.split("=") for kv in line.split()[1:])}


def test_a1_full_fixture_issues_exactly_one_ticket(tmp_path):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    write_legacy(legacy, "LEG-746-001.md", "LEG-746-001")

    r = run(legacy, qroot, alerts)
    assert r.returncode == 0, r.stderr
    assert summary(r.stdout) == {"scanned": 1, "issued": 1,
                                 "skipped": 0, "alerts": 0}
    issue_line = [ln for ln in r.stdout.splitlines() if ln.startswith("ISSUED ")]
    assert issue_line == [
        f"ISSUED LEG-746-001 -> {qroot / 'inbox' / 'LEG-746-001.1.md'}"]

    tickets = list((qroot / "inbox").glob("*.md"))
    assert [t.name for t in tickets] == ["LEG-746-001.1.md"]
    text = tickets[0].read_text(encoding="utf-8")
    assert text.startswith("---\ntid: LEG-746-001\n")
    assert "role: dev" in text and "stage: check" in text
    assert "priority: P1" in text and "attempt: 1" in text
    assert "created_at:" in text
    title_line = next(ln for ln in text.splitlines() if ln.startswith("#"))
    assert "遗留" in title_line
    for needle in ("来源单：DS-DE-300", "遗留项：LEG-746-001 遗留项",
                   "验收命令：", "关闭条件：脚本就绪",
                   "期限：2027-02-01", "承接角色：开发"):
        assert needle in text

    ledger = [json.loads(x) for x in
              (qroot / "_state" / "legacy_issued.jsonl").read_text().splitlines()]
    assert ledger[0]["legacy_id"] == "LEG-746-001"
    assert ledger[0]["ticket"] == "inbox/LEG-746-001.1.md"
    assert not alerts.exists()

    # 再跑一次：幂等，不再建票，stdout 字面契约为 SKIP_DUPLICATE <遗留单号>
    r2 = run(legacy, qroot, alerts)
    assert r2.returncode == 0
    assert summary(r2.stdout) == {"scanned": 1, "issued": 0,
                                  "skipped": 1, "alerts": 0}
    assert "SKIP_DUPLICATE LEG-746-001" in r2.stdout.splitlines()
    assert len(list((qroot / "inbox").glob("*.md"))) == 1


def test_a2_legacy_overdue_no_regression(tmp_path, monkeypatch):
    from queue_monitor import legacy_overdue
    from queue_ticket import Queue, TZ

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "OLD-001.md").write_text(
        "# 遗留 · OLD-001\n- 期限：2026-01-01\n", encoding="utf-8")
    (legacy / "FUTURE-001.md").write_text(
        "# 遗留 · FUTURE-001\n- 期限：2099-01-01\n", encoding="utf-8")
    monkeypatch.setenv("FT_LEGACY_DIR", str(legacy))
    overdue, total = legacy_overdue(Queue(tmp_path / "qroot"),
                                    now=datetime(2027, 1, 1, tzinfo=TZ))
    assert total == 2
    assert len(overdue) == 1


def test_a3_default_legacy_dir_production_empty(tmp_path):
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    cmd = [sys.executable, str(SCRIPT), "--once",
           "--queue-root", str(qroot), "--alerts-file", str(alerts)]
    r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert summary(r.stdout)["issued"] == 0
    assert not list((qroot / "inbox").glob("*.md"))


def test_r1_missing_acceptance_command_alerts_without_ticket(tmp_path):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    write_legacy(legacy, "LEG-746-002.md", "LEG-746-002", omit=("验收命令",))

    r = run(legacy, qroot, alerts)
    assert r.returncode == 0, r.stderr
    assert summary(r.stdout) == {"scanned": 1, "issued": 0,
                                 "skipped": 0, "alerts": 1}
    assert "ALERT LEG-746-002.md: missing=验收命令" in r.stdout.splitlines()
    assert not list((qroot / "inbox").glob("*.md"))
    rec = json.loads(alerts.read_text().splitlines()[-1])
    assert rec["missing"] == ["验收命令"]


@pytest.mark.parametrize("bad_due", ["下周五", "2027/01/08", "2027-02-30", "20270201"])
def test_r2_invalid_due_alerts_without_ticket(tmp_path, bad_due):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    write_legacy(legacy, "LEG-746-R2.md", "LEG-746-R2", due=bad_due)

    r = run(legacy, qroot, alerts)
    assert r.returncode == 0, r.stderr
    assert summary(r.stdout) == {"scanned": 1, "issued": 0,
                                 "skipped": 0, "alerts": 1}
    assert "ALERT LEG-746-R2.md: missing=期限" in r.stdout.splitlines()
    assert not list((qroot / "inbox").glob("*.md"))
    rec = json.loads(alerts.read_text().splitlines()[-1])
    assert rec["missing"] == ["期限"]


def test_r2_missing_role_rejected(tmp_path):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    write_legacy(legacy, "LEG-746-R2b.md", "LEG-746-R2b", omit=("承接角色",))
    r = run(legacy, qroot, alerts)
    assert r.returncode == 0
    assert summary(r.stdout)["issued"] == 0
    assert "承接角色" in r.stdout


def test_r3_mixed_batch_continues(tmp_path):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    write_legacy(legacy, "LEG-746-R3a.md", "LEG-746-R3a")
    write_legacy(legacy, "LEG-746-R3b.md", "LEG-746-R3b")
    write_legacy(legacy, "LEG-746-R3c.md", "LEG-746-R3c", due="not-a-date")

    r = run(legacy, qroot, alerts)
    assert r.returncode == 0
    assert summary(r.stdout) == {"scanned": 3, "issued": 2,
                                 "skipped": 0, "alerts": 1}
    names = sorted(p.name for p in (qroot / "inbox").glob("*.md"))
    assert names == ["LEG-746-R3a.1.md", "LEG-746-R3b.1.md"]


def test_existing_ticket_not_overwritten(tmp_path):
    legacy = tmp_path / "legacy"
    qroot = tmp_path / "qroot"
    alerts = tmp_path / "alerts.jsonl"
    legacy.mkdir()
    (qroot / "inbox").mkdir(parents=True)
    target = qroot / "inbox" / "LEG-746-009.1.md"
    target.write_text("已有的票，不得覆盖\n", encoding="utf-8")
    write_legacy(legacy, "LEG-746-009.md", "LEG-746-009")

    r = run(legacy, qroot, alerts)
    assert r.returncode == 0
    assert summary(r.stdout) == {"scanned": 1, "issued": 0,
                                 "skipped": 1, "alerts": 0}
    assert "SKIP_DUPLICATE LEG-746-009" in r.stdout.splitlines()
    assert target.read_text(encoding="utf-8") == "已有的票，不得覆盖\n"