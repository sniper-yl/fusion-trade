"""遗留单自动建单 · 调度包装（scripts/legacy_auto_issue_cron.sh）测试。

覆盖：空目录零票、合法遗留单发 1 票且复跑幂等、缺字段报警不建票、
失败隔离（包装恒 exit 0、rc 留痕日志，不阻断主流程）。
全部在 tmp_path 沙箱跑，不触生产 legacy/ 与 _queue/。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WRAPPER = REPO / "scripts" / "legacy_auto_issue_cron.sh"


def write_legacy(d: Path, name: str, tid: str, omit: tuple[str, ...] = ()) -> Path:
    fields = {
        "遗留单号": tid,
        "来源单": "DS-DE-300",
        "遗留项": f"{tid} 遗留项",
        "验收命令": ".venv/bin/python scripts/x.py",
        "关闭条件": "脚本就绪",
        "期限": "2027-02-01",
        "承接角色": "开发",
    }
    lines = [f"# 遗留 · {tid}", ""]
    for k, v in fields.items():
        if k not in omit:
            lines.append(f"- {k}：{v}")
    p = d / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def run_wrapper(tmp_path: Path, legacy: Path, qroot: Path,
                alerts: Path) -> tuple[subprocess.CompletedProcess, str]:
    log = tmp_path / "legacy_auto_issue.log"
    env = {
        **os.environ,
        "LEGACY_AUTO_ISSUE_REPO": str(REPO),
        "LEGACY_AUTO_ISSUE_PYTHON": sys.executable,
        "LEGACY_AUTO_ISSUE_LOG": str(log),
        "LEGACY_AUTO_ISSUE_LOCK": str(tmp_path / "legacy.lock"),
    }
    r = subprocess.run(
        ["bash", str(WRAPPER),
         "--legacy-dir", str(legacy),
         "--queue-root", str(qroot),
         "--alerts-file", str(alerts)],
        capture_output=True, text=True, timeout=120, env=env)
    return r, log.read_text(encoding="utf-8") if log.exists() else ""


def test_empty_dir_zero_tickets(tmp_path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / ".gitkeep").write_text("", encoding="utf-8")
    qroot, alerts = tmp_path / "qroot", tmp_path / "alerts.jsonl"
    r, log = run_wrapper(tmp_path, legacy, qroot, alerts)
    assert r.returncode == 0
    assert "SUMMARY scanned=0 issued=0 skipped=0 alerts=0" in log
    assert "legacy_auto_issue end rc=0" in log
    assert not list((qroot / "inbox").glob("*.md")) if (qroot / "inbox").exists() else True
    assert not alerts.exists()


def test_valid_issues_one_then_idempotent(tmp_path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    write_legacy(legacy, "LEG-CRON-001.md", "LEG-CRON-001")
    qroot, alerts = tmp_path / "qroot", tmp_path / "alerts.jsonl"

    r1, log1 = run_wrapper(tmp_path, legacy, qroot, alerts)
    assert r1.returncode == 0
    assert "ISSUED LEG-CRON-001" in log1
    assert "SUMMARY scanned=1 issued=1 skipped=0 alerts=0" in log1
    assert [p.name for p in (qroot / "inbox").glob("*.md")] == ["LEG-CRON-001.1.md"]

    r2, log2 = run_wrapper(tmp_path, legacy, qroot, alerts)
    assert r2.returncode == 0
    assert "SKIP_DUPLICATE LEG-CRON-001" in log2
    assert "SUMMARY scanned=1 issued=0 skipped=1 alerts=0" in log2
    assert [p.name for p in (qroot / "inbox").glob("*.md")] == ["LEG-CRON-001.1.md"]


def test_missing_field_alerts_without_ticket(tmp_path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    write_legacy(legacy, "LEG-CRON-002.md", "LEG-CRON-002", omit=("验收命令",))
    qroot, alerts = tmp_path / "qroot", tmp_path / "alerts.jsonl"
    r, log = run_wrapper(tmp_path, legacy, qroot, alerts)
    assert r.returncode == 0
    assert "ALERT LEG-CRON-002.md: missing=验收命令" in log
    assert "SUMMARY scanned=1 issued=0 skipped=0 alerts=1" in log
    assert not list((qroot / "inbox").glob("*.md")) if (qroot / "inbox").exists() else True
    rec = json.loads(alerts.read_text(encoding="utf-8").splitlines()[-1])
    assert rec["missing"] == ["验收命令"]


def test_failure_isolated_exit_zero_rc_logged(tmp_path):
    # 遗留目录不存在 → 机制本体 rc=2；包装恒 exit 0 且日志留痕，不阻断主流程
    legacy = tmp_path / "no_such_dir"
    qroot, alerts = tmp_path / "qroot", tmp_path / "alerts.jsonl"
    r, log = run_wrapper(tmp_path, legacy, qroot, alerts)
    assert r.returncode == 0
    assert "legacy_auto_issue end rc=2" in log
