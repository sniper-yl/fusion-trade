#!/usr/bin/env python3
"""test_dev724_g4_issue_gate.py —— G-4 取件指纹「发票前置校验」接线单测。

覆盖：
  1. verify_rows：表行全对 → 0；MD5 不符 → 1；size 不符 → 1；实物缺失 → 1；无表行 → 0（SKIP）
  2. cmd_verify_dispatch：无派单文件 → SKIP 0；有派单 → 逐文件核
  3. queue_ticket.py issue 接线（fail-closed）：
     - 派单表行与实物不符 → 拒绝发票（rc=2），票不落盘
     - 全部一致 → 正常发票（rc=0），日志带 fingerprint 字段
     - --skip-fingerprint → 豁免放行
     - 无派单文件 → SKIP 放行（沙箱/新单不阻断）

全部在 tmp 沙箱里跑，只读真实仓库脚本，不写仓库任何文件。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fp = _load("fingerprint_check_dev724", "fingerprint_check.py")


def _artifact(p: Path, data: bytes = b"hello-g4\n") -> tuple[int, str]:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p.stat().st_size, hashlib.md5(data).hexdigest()


def _dispatch(flow: Path, tid: str, rows: list[tuple[str, int, str]]) -> Path:
    lines = [f"# 派单：{tid} · 测试", "", "## §一 取件指纹", "",
             "| 件 | size(B) | mtime | MD5 |", "|---|---|---|---|"]
    for rel, size, md5 in rows:
        lines.append(f"| `{rel}` | {size} | 0 | `{md5}` |")
    p = flow / f"派单-{tid}-测试-开发.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _sandbox(tmp_path: Path, tid: str = "DS-DEV-999") -> tuple[Path, Path]:
    flow = tmp_path / "虚拟团队" / "流转"
    (flow / "_queue").mkdir(parents=True)
    return tmp_path, flow


def _issue(tmp_path: Path, tid: str, extra: list[str] | None = None):
    cmd = [sys.executable, str(SCRIPTS / "queue_ticket.py"),
           "--queue-root", str(tmp_path / "虚拟团队" / "流转" / "_queue"),
           "issue", "--tid", tid, "--stage", "dev", "--priority", "P2",
           "--pointer", "派单-测试.md"]
    cmd += extra or []
    return subprocess.run(cmd, capture_output=True, text=True)


# ---------------------------------------------------------------- verify_rows
def test_verify_rows_pass(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, md5 = _artifact(base / rel)
    d = _dispatch(flow, "DS-DEV-999", [(rel, size, md5)])
    assert fp.verify_rows(d, base) == 0


def test_verify_rows_md5_mismatch(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, _ = _artifact(base / rel)
    d = _dispatch(flow, "DS-DEV-999", [(rel, size, "0" * 32)])
    assert fp.verify_rows(d, base) == 1


def test_verify_rows_size_mismatch(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, md5 = _artifact(base / rel)
    d = _dispatch(flow, "DS-DEV-999", [(rel, size + 7, md5)])
    assert fp.verify_rows(d, base) == 1


def test_verify_rows_missing_file(tmp_path):
    base, flow = _sandbox(tmp_path)
    d = _dispatch(flow, "DS-DEV-999",
                  [("虚拟团队/流转/_queue/outbox/DS-DEV-999.1/nope.md", 12, "a" * 32)])
    assert fp.verify_rows(d, base) == 1


def test_verify_rows_no_table_is_skip(tmp_path):
    base, flow = _sandbox(tmp_path)
    d = flow / "派单-DS-DEV-999-无指纹-开发.md"
    d.write_text("# 派单\n\n无表行\n", encoding="utf-8")
    assert fp.verify_rows(d, base) == 0


def test_verify_rows_three_column_table(tmp_path):
    """3 列表（path/size/MD5，无 mtime 列）同样要能核验，不能因缺列静默 SKIP。"""
    base, flow = _sandbox(tmp_path)
    rel = "scripts/example.py"
    size, md5 = _artifact(base / rel)
    d = flow / "派单-DS-DEV-999-三列-开发.md"
    d.write_text(f"## §二 取件指纹\n\n| 件 | size(B) | MD5 |\n|---|---|---|\n"
                 f"| `{rel}` | {size} | `{md5}` |\n", encoding="utf-8")
    assert fp.verify_rows(d, base) == 0
    d.write_text(f"## §二 取件指纹\n\n| 件 | size(B) | MD5 |\n|---|---|---|\n"
                 f"| `{rel}` | {size} | `{'0' * 32}` |\n", encoding="utf-8")
    assert fp.verify_rows(d, base) == 1


# ------------------------------------------------------- cmd_verify_dispatch
def test_verify_dispatch_skip_when_no_dispatch(tmp_path):
    _, flow = _sandbox(tmp_path)
    assert fp.cmd_verify_dispatch("DS-DEV-998", flow) == 0


def test_verify_dispatch_checks_file(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, _ = _artifact(base / rel)
    _dispatch(flow, "DS-DEV-999", [(rel, size, "f" * 32)])
    assert fp.cmd_verify_dispatch("DS-DEV-999", flow) == 1


# ------------------------------------------------------------- issue 接线
def test_issue_blocked_on_mismatch(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, _ = _artifact(base / rel)
    _dispatch(flow, "DS-DEV-999", [(rel, size, "b" * 32)])
    r = _issue(tmp_path, "DS-DEV-999")
    assert r.returncode == 2, r.stderr
    assert "G-4" in r.stderr
    assert not (flow / "_queue" / "inbox" / "DS-DEV-999.1.md").exists()


def test_issue_pass_when_fingerprint_ok(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, md5 = _artifact(base / rel)
    _dispatch(flow, "DS-DEV-999", [(rel, size, md5)])
    r = _issue(tmp_path, "DS-DEV-999")
    assert r.returncode == 0, r.stderr
    assert (flow / "_queue" / "inbox" / "DS-DEV-999.1.md").exists()
    logs = list((flow / "_queue" / "_log").glob("*.jsonl"))
    recs = [json.loads(x) for x in logs[-1].read_text(encoding="utf-8").splitlines()]
    assert any(rec.get("kind") == "issue" and "fingerprint" in rec for rec in recs)


def test_issue_skip_fingerprint_flag(tmp_path):
    base, flow = _sandbox(tmp_path)
    rel = "虚拟团队/流转/_queue/outbox/DS-DEV-999.1/交付-x.md"
    size, _ = _artifact(base / rel)
    _dispatch(flow, "DS-DEV-999", [(rel, size, "c" * 32)])
    r = _issue(tmp_path, "DS-DEV-999", ["--skip-fingerprint"])
    assert r.returncode == 0, r.stderr
    assert "SKIP" in r.stdout


def test_issue_skip_when_no_dispatch(tmp_path):
    _, flow = _sandbox(tmp_path)
    r = _issue(tmp_path, "DS-DEV-999")
    assert r.returncode == 0, r.stderr
    assert (flow / "_queue" / "inbox" / "DS-DEV-999.1.md").exists()
