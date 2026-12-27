#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev719_ledger_nul_clean.py —— DS-DEV-719 台账 NUL 清洗沙箱单测

覆盖派单 §二 T19-1..T19-4（全部在 tmp_path 沙箱假台账上跑，禁碰真实台账本体）：
  T19-1 默认只读：打印 NUL 数、行号区间、每处前 40 字节上下文（\\x00 转义）、建议动作，零写入
  T19-2 清洗可回滚：--apply 前强制 --backup / --backup-dir；备份缺失/写失败即中止，不动原文件
  T19-3 后置校验：sha256(before.replace(b"\\x00", b"")) == sha256(after) 且 NUL=0；
        失败用备份原子回滚并 exit != 0
  T19-4 沙箱四路径：只读 / 清洗 / 备份失败中止 / 校验失败回滚，字节级断言

运行：cd orchestrator/v1 && python3 -m pytest tests/test_dev719_ledger_nul_clean.py -v
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
_SCRIPT = _REPO / "scripts" / "ledger_nul_clean.py"
sys.path.insert(0, str(_REPO / "scripts"))
import ledger_nul_clean as lnc  # noqa: E402

FAKE_LEDGER = (
    b"# ledger\n"
    b"round-1 ok\n"
    b"PM-1 \x00\x00 bad\n"
    b"round-2 ok\n"
    b"PM-2 \x00 tail\n"
)


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *args],
        capture_output=True, text=True, cwd=_REPO,
    )


def _make_ledger(tmp_path: Path, data: bytes = FAKE_LEDGER) -> Path:
    p = tmp_path / "fake_ledger.md"
    p.write_bytes(data)
    return p


def test_t19_1_default_readonly_prints_scan_and_writes_nothing(tmp_path: Path) -> None:
    ledger = _make_ledger(tmp_path)
    bdir = tmp_path / "backup_should_not_exist"
    r = _run("--ledger", str(ledger), "--backup-dir", str(bdir))
    assert r.returncode == 0, r.stderr
    assert "NUL 字节数: 3" in r.stdout
    assert "所在行号区间: 3, 5" in r.stdout
    assert "\\x00" in r.stdout
    assert "ctx=" in r.stdout
    assert "建议动作" in r.stdout
    assert "\x00" not in r.stdout  # NUL 以转义形式显示
    assert ledger.read_bytes() == FAKE_LEDGER
    assert not bdir.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fake_ledger.md"]


def test_t19_2_t19_3_apply_with_explicit_backup(tmp_path: Path) -> None:
    ledger = _make_ledger(tmp_path)
    backup = tmp_path / "bk.md"
    r = _run("--ledger", str(ledger), "--apply", "--backup", str(backup))
    assert r.returncode == 0, r.stderr
    assert backup.read_bytes() == FAKE_LEDGER
    after = ledger.read_bytes()
    assert after == FAKE_LEDGER.replace(b"\x00", b"")
    assert after.count(b"\x00") == 0
    expected = hashlib.sha256(FAKE_LEDGER.replace(b"\x00", b"")).hexdigest()
    assert hashlib.sha256(after).hexdigest() == expected
    assert expected in r.stdout


def test_t19_2_apply_with_backup_dir(tmp_path: Path) -> None:
    ledger = _make_ledger(tmp_path)
    bdir = tmp_path / "bak"
    r = _run("--ledger", str(ledger), "--apply", "--backup-dir", str(bdir))
    assert r.returncode == 0, r.stderr
    baks = list(bdir.glob("fake_ledger.md.*.bak"))
    assert len(baks) == 1
    assert baks[0].read_bytes() == FAKE_LEDGER
    assert ledger.read_bytes() == FAKE_LEDGER.replace(b"\x00", b"")


def test_t19_2_apply_without_backup_aborts_untouched(tmp_path: Path) -> None:
    """无 --backup 时默认备份目录不可写 → 写失败即中止，不动原文件。"""
    ledger = _make_ledger(tmp_path)
    blocker = tmp_path / "blocker_file"
    blocker.write_bytes(b"not a dir")
    bad_dir = blocker / "nested"
    r = _run("--ledger", str(ledger), "--apply", "--backup-dir", str(bad_dir))
    assert r.returncode != 0
    assert "备份失败" in r.stderr
    assert ledger.read_bytes() == FAKE_LEDGER


def test_t19_2_existing_backup_target_aborts_untouched(tmp_path: Path) -> None:
    """备份目标已存在（拒绝覆盖既有备份）→ 中止，不动原文件。"""
    ledger = _make_ledger(tmp_path)
    backup = tmp_path / "existing.bak"
    backup.write_bytes(b"previous backup")
    r = _run("--ledger", str(ledger), "--apply", "--backup", str(backup))
    assert r.returncode != 0
    assert "已存在" in r.stderr
    assert ledger.read_bytes() == FAKE_LEDGER
    assert backup.read_bytes() == b"previous backup"


def test_t19_3_post_verify_failure_rolls_back_atomically(tmp_path: Path) -> None:
    """注入后置校验失败：必须用备份原子回滚，原文件逐字节恢复并 exit != 0。"""
    ledger = _make_ledger(tmp_path)
    backup = tmp_path / "bk.md"
    backup.write_bytes(FAKE_LEDGER)

    calls = {"n": 0}

    def broken_verify(before: bytes, after: bytes) -> tuple[bool, str]:
        """预校验放行，落盘后校验注入失败，逼出备份原子回滚路径。"""
        calls["n"] += 1
        if calls["n"] == 1:
            return lnc.post_verify(before, after)
        return False, "injected post-verify failure"

    rc, info = lnc.apply_clean(ledger, backup, verifier=broken_verify)
    assert calls["n"] == 2
    assert rc != 0
    assert info.get("rollback") is True
    assert "injected post-verify failure" in info["error"]
    assert ledger.read_bytes() == FAKE_LEDGER
    assert backup.read_bytes() == FAKE_LEDGER


def test_t19_4_scan_ranges_and_sha_helper(tmp_path: Path) -> None:
    info = lnc.scan_nul(FAKE_LEDGER)
    assert info["count"] == 3
    assert info["ranges"] == ["3", "5"]
    assert len(info["hits"]) == 3
    ok, msg = lnc.post_verify(FAKE_LEDGER, FAKE_LEDGER.replace(b"\x00", b""))
    assert ok and "sha256 一致" in msg
    ok2, _ = lnc.post_verify(FAKE_LEDGER, FAKE_LEDGER.replace(b"\x00", b"X"))
    assert not ok2
