#!/usr/bin/env python3
"""test_token_usage_report.py —— usage 采集 + 降幅门 + R4 混算拦截（DS-DEV-734）

覆盖 C3 与 R4：
  C3：解析 oneshot 日志输出 单/角色/阶段 input/output/total/request 表；
      --compare --gate 0.30 降幅 0.30 通过、0.29 不通过；
      无 usage 记录时打印「无 usage 记录」且不按 0 参与计算。
  R4：不同角色/阶段/单号混算、usage 缺失按 0 → 报错（rc=2），不得给出降幅数。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "token_usage_report.py"

USAGE_BLOCK = '''"usage": {
    "source": "provider",
    "modelRequestCount": 166,
    "inputTokens": 13933374,
    "outputTokens": 212889,
    "totalTokens": 14146263,
    "cacheReadTokens": 12356800,
    "cacheWriteTokens": 0,
    "reasoningTokens": 156106,
    "webFetchRequests": 0,
    "webSearchRequests": 0
  }'''


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True
    )


def _make_log(tmp_path: Path, name: str, usage: str | None = USAGE_BLOCK) -> Path:
    log = tmp_path / name
    body = "session text\n"
    if usage is not None:
        body += usage + "\n"
    log.write_text(body, encoding="utf-8")
    return log


def _write_json(tmp_path: Path, name: str, ticket: str, role: str, stage: str, inp: int | None) -> Path:
    obj: dict = {"ticket": ticket, "role": role, "stage": stage}
    if inp is not None:
        obj["usage"] = {"inputTokens": inp}
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


def test_c3_parse_reports_input_tokens(tmp_path):
    log = _make_log(tmp_path, "DS-QA-341__test-review.log")
    r = _run("--oneshot-dir", str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "13933374" in r.stdout
    assert "DS-QA-341" in r.stdout
    assert "测试质量" in r.stdout


def test_c3_gate_030_pass(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r", "s", 100)
    a = _write_json(tmp_path, "a.json", "T", "r", "s", 70)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "降幅 0.3000" in r.stdout


def test_c3_gate_029_fail(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r", "s", 100)
    a = _write_json(tmp_path, "a.json", "T", "r", "s", 71)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "降幅 0.2900" in r.stdout


def test_c3_no_usage_reported_not_zero(tmp_path):
    _make_log(tmp_path, "DS-X-001__test.log", usage=None)
    r = _run("--oneshot-dir", str(tmp_path))
    assert r.returncode == 1
    assert "无 usage 记录" in r.stdout


def test_c3_extract_writes_json(tmp_path):
    log = _make_log(tmp_path, "DS-QA-341__test-review.log")
    out = tmp_path / "out.json"
    r = _run("--extract", str(log), "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["ticket"] == "DS-QA-341"
    assert data["usage"]["inputTokens"] == 13933374


def test_r4_role_mix_rejected(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r1", "s", 100)
    a = _write_json(tmp_path, "a.json", "T", "r2", "s", 70)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 2
    assert "混算" in r.stdout


def test_r4_stage_mix_rejected(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r", "s", 100)
    a = _write_json(tmp_path, "a.json", "T", "r", "s2", 70)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 2
    assert "混算" in r.stdout


def test_r4_ticket_mix_rejected(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r", "s", 100)
    a = _write_json(tmp_path, "a.json", "T2", "r", "s", 70)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 2
    assert "混算" in r.stdout


def test_r4_missing_usage_rejected_not_zero(tmp_path):
    b = _write_json(tmp_path, "b.json", "T", "r", "s", 100)
    a = _write_json(tmp_path, "a.json", "T", "r", "s", None)
    r = _run("--compare", str(b), str(a), "--gate", "0.30")
    assert r.returncode == 2
    assert "无 usage 记录" in r.stdout
    assert "降幅" not in r.stdout
