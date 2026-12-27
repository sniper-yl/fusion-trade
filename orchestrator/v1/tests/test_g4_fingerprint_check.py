#!/usr/bin/env python3
"""orchestrator/v1/tests/test_g4_fingerprint_check.py —— G-4 指纹登记前置校验单测

覆盖 `scripts/fingerprint_check.py`：
  1. dump：对存在的单号输出 size/mtime/MD5 表；不存在的单号 exit 1
  2. verify PASS：文中登记的 MD5 与实物一致 → exit 0
  3. verify MISSING：文中登记不存在的 MD5 → exit 1（防手抄/旧值）
  4. verify SIZE_MISMATCH：MD5 对但 size 声明错 → exit 1
全部在 tmp_path 沙箱里跑，只读真实仓库（不写任何文件）。
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
_SCRIPT = _REPO / "scripts" / "fingerprint_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("fpcheck", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


@pytest.fixture()
def mod():
    return _load()


def test_dump_existing_tid(mod, capsys):
    """dump 对真实存在的单号输出表头与 MD5 行（只读）。"""
    rc = mod.cmd_dump("DS-DEV-721")
    out = capsys.readouterr().out
    assert rc == 0
    assert "取件指纹" in out
    assert "| 件 | size(B) | mtime | MD5 |" in out
    assert "DS-DEV-721.1" in out


def test_dump_missing_tid(mod, capsys):
    rc = mod.cmd_dump("DS-DEV-000-NOPE")
    assert rc == 1
    assert "outbox 无目录" in capsys.readouterr().err


def test_verify_pass(mod, tmp_path, capsys):
    """文中 MD5 有实物、size 一致 → exit 0。"""
    txt = (
        "# 派单（沙箱）\n"
        "| 件 | 大小 | MD5 |\n"
        "|---|---|---|\n"
        f"| 交付件 | 4,727 B | `5e3a7637cfba180684882d34c4cc3f67` |\n"
    )
    f = tmp_path / "派单-沙箱.md"
    f.write_text(txt, encoding="utf-8")
    rc = mod.cmd_verify(f)
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "PASS" in out


def test_verify_missing(mod, tmp_path, capsys):
    """登记一个不存在的 MD5 → MISSING、exit 1。"""
    f = tmp_path / "派单-沙箱.md"
    f.write_text(f"交付件 4,727 B / `{_md5(b'sandbox-not-in-repo')}`\n", encoding="utf-8")
    rc = mod.cmd_verify(f)
    out = capsys.readouterr().out
    assert rc == 1, out
    assert "MISSING" in out


def test_verify_size_mismatch(mod, tmp_path, capsys):
    """MD5 真实但 size 声明错 → SIZE_MISMATCH、exit 1。"""
    f = tmp_path / "派单-沙箱.md"
    # 5e3a… 实物 4,727 B，这里故意写 5,238 B
    f.write_text("交付件 5,238 B / `5e3a7637cfba180684882d34c4cc3f67`\n", encoding="utf-8")
    rc = mod.cmd_verify(f)
    out = capsys.readouterr().out
    assert rc == 1, out
    assert "SIZE_MISMATCH" in out


def test_verify_no_hash_is_pass(mod, tmp_path, capsys):
    """无 MD5 文本 → 无指纹可核，exit 0（不误判）。"""
    f = tmp_path / "派单-沙箱.md"
    f.write_text("# 派单\n无指纹。\n", encoding="utf-8")
    assert mod.cmd_verify(f) == 0


def test_verify_matches_log_evidence(mod, tmp_path, capsys):
    """证据日志（.log 后缀）的 MD5 也应能命中——扫描域须覆盖 .log（真实在案回归：722 证据全为 .log）。"""
    # 用真实流转域内已存在的 .log 的 MD5 造一份派单文本，cmd_verify 应判 PASS
    logs = [p for p in mod.iter_candidate_files() if p.suffix == ".log"]
    assert logs, "扫描域未覆盖 .log 证据日志"
    sample = logs[0]
    h = mod.md5_of(sample)
    f = tmp_path / "派单-沙箱.md"
    f.write_text(f"证据 {sample.stat().st_size} B / `{h}`\n", encoding="utf-8")
    rc = mod.cmd_verify(f)
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "PASS" in out
