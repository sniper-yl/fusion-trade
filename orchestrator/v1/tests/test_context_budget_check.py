#!/usr/bin/env python3
"""test_context_budget_check.py —— context_budget_check 四模式 + 指纹核复用（DS-DEV-734）

覆盖 C2 与 C5：
  C2：model_tier 缺失/非法 → rc≠0；无「执行所需上下文」节 → rc≠0；--lines 列 7 份；
      --ratio 对瘦身后判 ≤1/3 通过、对瘦身前基线判不通过。
  C5：指纹核调用 `scripts/fingerprint_check.py`（不重写 MD5 复算）。
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "context_budget_check.py"
FINGERPRINT = REPO / "scripts" / "fingerprint_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("context_budget_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


DISPATCH_OK = """# 派单
> **model_tier**：`strong`（机制改造）
## 执行所需上下文
- 目标：xxx
"""


def test_c2_model_tier_missing(tmp_path):
    d = tmp_path / "dispatch.md"
    d.write_text("# 派单\n## 执行所需上下文\n- x\n", encoding="utf-8")
    r = _run(tmp_path, "--dispatch", str(d))
    assert r.returncode == 1
    assert "model_tier" in r.stdout


def test_c2_model_tier_invalid(tmp_path):
    d = tmp_path / "dispatch.md"
    d.write_text(
        "# 派单\n> **model_tier**：`turbo`\n## 执行所需上下文\n- x\n", encoding="utf-8"
    )
    r = _run(tmp_path, "--dispatch", str(d))
    assert r.returncode == 1
    assert "不在 {cheap,standard,strong}" in r.stdout


def test_c2_context_section_missing(tmp_path):
    d = tmp_path / "dispatch.md"
    d.write_text("# 派单\n> **model_tier**：`cheap`\n", encoding="utf-8")
    r = _run(tmp_path, "--dispatch", str(d))
    assert r.returncode == 1
    assert "执行所需上下文" in r.stdout


def test_c2_dispatch_ok(tmp_path):
    d = tmp_path / "dispatch.md"
    d.write_text(DISPATCH_OK, encoding="utf-8")
    r = _run(tmp_path, "--dispatch", str(d))
    assert r.returncode == 0, r.stdout + r.stderr


def test_c2_lines_lists_seven_agents(tmp_path):
    r = _run(tmp_path, "--lines")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "共 7 份启动词" in r.stdout
    for name in ("tester.md", "pm.md", "developer.md"):
        assert name in r.stdout


def test_c2_ratio_slim_pass_baseline_fail(tmp_path):
    slim = tmp_path / "slim.md"
    slim.write_bytes(b"x" * 2000)
    base = tmp_path / "base.md"
    base.write_bytes(b"x" * 7421)

    r_slim = _run(
        tmp_path, "--ratio", "0.33", "--baseline", "7421", "--file", str(slim)
    )
    assert r_slim.returncode == 0, r_slim.stdout
    assert "PASS" in r_slim.stdout

    r_base = _run(
        tmp_path, "--ratio", "0.33", "--baseline", "7421", "--file", str(base)
    )
    assert r_base.returncode == 1, r_base.stdout
    assert "FAIL" in r_base.stdout


def test_c5_fingerprint_calls_fingerprint_check(monkeypatch):
    """C5：指纹核必须调用 scripts/fingerprint_check.py，不复制 MD5 复算。"""
    mod = _load()
    calls: list[list[str]] = []

    def fake_call(cmd):
        calls.append(cmd)
        return 0

    monkeypatch.setattr(mod.subprocess, "call", fake_call)
    rc = mod.check_fingerprint("DS-DEV-734")
    assert rc == 0
    assert len(calls) == 1
    cmd = calls[0]
    assert any("fingerprint_check.py" in str(c) for c in cmd)
    assert "verify-dispatch" in cmd
    assert "DS-DEV-734" in cmd
