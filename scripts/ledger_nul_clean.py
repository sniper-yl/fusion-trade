#!/usr/bin/env python3
"""scripts/ledger_nul_clean.py —— DS-DEV-719 台账 NUL 字节只读扫描 + 可回滚清洗。

设计要点（派单 DS-DEV-719 §二 T19-1..T19-4）：
  * 默认只读：统计 NUL 字节数、所在行号区间、每处前 40 字节上下文（NUL 转义为 \\x00）、建议动作；
    不写任何文件。
  * --apply 前强制备份（--backup <路径> 或 --backup-dir <目录>，默认 虚拟团队/.backup/）；
    备份缺失/写失败/校验不一致即中止，不动原文件。
  * 清洗后自检 sha256(before.replace(b"\\x00", b"")) == sha256(after) 且 after 无 NUL；
    任一不成立用备份原子回滚并 exit != 0。
  * 本脚本只写脚本自身，不代改台账本体——清洗执行由 PM 在验收后手动跑（人闸）。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = REPO_ROOT / "虚拟团队" / "05-台账.md"
DEFAULT_BACKUP_DIR = REPO_ROOT / "虚拟团队" / ".backup"
CONTEXT_BYTES = 40


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def escape_nul(data: bytes) -> str:
    """把字节转义为单行可读文本，NUL 显示为字面 \\x00（非真实 NUL）。"""
    return (data.decode("utf-8", "backslashreplace")
            .replace("\x00", "\\x00")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t"))


def scan_nul(data: bytes) -> dict:
    """返回 NUL 统计：总数、行号区间、每处前 40 字节上下文。"""
    hits: list[tuple[int, int, bytes]] = []  # (line_no, byte_offset, preceding_40_bytes)
    seen_nl = 0
    scan_from = 0
    pos = data.find(b"\x00")
    while pos != -1:
        seen_nl += data.count(b"\n", scan_from, pos)
        scan_from = pos + 1
        ln = seen_nl + 1
        hits.append((ln, pos, data[max(0, pos - CONTEXT_BYTES):pos]))
        pos = data.find(b"\x00", pos + 1)

    ranges: list[str] = []
    if hits:
        start = prev = hits[0][0]
        for ln, _, _ in hits[1:]:
            if ln > prev + 1:
                ranges.append(f"{start}-{prev}" if start != prev else str(start))
                start = ln
            prev = ln
        ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return {"count": data.count(b"\x00"), "ranges": ranges, "hits": hits}


def clean_bytes(before: bytes) -> bytes:
    """唯一的清洗口径：逐字节剔除 NUL，其余字节序保持不变。"""
    return before.replace(b"\x00", b"")


def post_verify(before: bytes, after: bytes) -> tuple[bool, str]:
    """T19-3 后置校验：哈希等价 + 零 NUL。"""
    if after.count(b"\x00") != 0:
        return False, f"清洗后仍含 {after.count(b'\x00')} 个 NUL 字节"
    expected = sha256(before.replace(b"\x00", b""))
    actual = sha256(after)
    if expected != actual:
        return False, f"sha256 不一致：expected={expected} actual={actual}"
    return True, f"sha256 一致 ({actual})，NUL=0"


def atomic_write(target: Path, data: bytes) -> None:
    """同目录临时文件 + fsync + os.replace，保证写入原子性。"""
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        try:
            Path(tmp_name).unlink(missing_ok=True)
        except OSError:
            pass
        raise


def prepare_backup(ledger: Path, backup_arg: str | None,
                   backup_dir_arg: str | None, now: _dt.datetime | None = None) -> Path:
    """T19-2：在动原文件前生成并校验备份；失败即抛异常，不动原文件。"""
    if backup_arg:
        backup = Path(backup_arg).expanduser().resolve()
    else:
        bdir = Path(backup_dir_arg).expanduser().resolve() if backup_dir_arg else DEFAULT_BACKUP_DIR
        bdir.mkdir(parents=True, exist_ok=True)
        ts = (now or _dt.datetime.now()).strftime("%Y%m%d_%H%M%S")
        backup = bdir / f"{ledger.name}.{ts}_{os.getpid()}.bak"
    if backup.exists():
        raise RuntimeError(f"备份目标已存在，拒绝覆盖：{backup}")
    backup.parent.mkdir(parents=True, exist_ok=True)
    before = ledger.read_bytes()
    atomic_write(backup, before)
    if backup.read_bytes() != before:
        backup.unlink(missing_ok=True)
        raise RuntimeError(f"备份回读校验失败：{backup}")
    return backup


def apply_clean(ledger: Path, backup: Path, *,
                cleaner=clean_bytes, verifier=post_verify) -> tuple[int, dict]:
    """执行清洗；返回 (exit_code, info)。任何校验失败用备份原子回滚并返回 1。"""
    before = ledger.read_bytes()
    backup_bytes = backup.read_bytes()
    if backup_bytes != before:
        return 1, {"error": "备份内容与当前台账不一致，拒绝清洗"}
    if b"\x00" not in before:
        return 0, {"unchanged": True, "nul_before": 0, "backup": str(backup)}

    cleaned = cleaner(before)
    ok, msg = verifier(before, cleaned)
    if not ok:
        return 1, {"error": f"清洗结果预校验失败（原文件未改动）：{msg}"}

    atomic_write(ledger, cleaned)
    after = ledger.read_bytes()
    ok2, msg2 = verifier(before, after)
    if not ok2:
        atomic_write(ledger, backup_bytes)
        after_rollback = ledger.read_bytes()
        if after_rollback != before:
            return 1, {"error": f"后置校验失败且回滚校验失败：{msg2}", "rollback": False}
        return 1, {"error": f"后置校验失败，已用备份原子回滚：{msg2}", "rollback": True}

    return 0, {"nul_before": before.count(b"\x00"), "nul_after": after.count(b"\x00"),
               "backup": str(backup), "verify": msg2}


def print_scan(ledger: Path, before: bytes) -> dict:
    info = scan_nul(before)
    print(f"[ledger_nul_clean] mode=只读(scan) target={ledger}")
    print(f"NUL 字节数: {info['count']}")
    print(f"所在行号区间: {', '.join(info['ranges']) if info['ranges'] else '无'}")
    print("每处前 40 字节上下文（NUL 转义为 \\x00）:")
    for ln, offset, ctx in info["hits"]:
        print(f"  L{ln} offset={offset} ctx={escape_nul(ctx)}\\x00")
    if info["count"]:
        print("建议动作: 由 PM 人闸执行 `python3 scripts/ledger_nul_clean.py --apply "
              "--backup <路径>`（或 --backup-dir <目录>），备份校验通过后才清洗并后置校验；"
              "校验失败自动用备份原子回滚。")
    else:
        print("建议动作: 无 NUL 字节，无需清洗。")
    return info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="台账 NUL 字节只读扫描 + 可回滚清洗")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="台账文件路径（默认 虚拟团队/05-台账.md）")
    ap.add_argument("--apply", action="store_true", help="执行清洗（默认只读，不写任何文件）")
    ap.add_argument("--backup", help="--apply 前备份到指定路径（单文件，已存在则中止）")
    ap.add_argument("--backup-dir", help="--apply 前备份到指定目录（默认 虚拟团队/.backup/）")
    args = ap.parse_args(argv)

    ledger = Path(args.ledger).expanduser().resolve()
    if not ledger.is_file():
        print(f"[ERROR] 台账不存在：{ledger}", file=sys.stderr)
        return 2

    before = ledger.read_bytes()
    if not args.apply:
        print_scan(ledger, before)
        return 0

    try:
        backup = prepare_backup(ledger, args.backup, args.backup_dir)
    except Exception as e:
        print(f"[ERROR] 备份失败，已中止且未改动原文件：{e}", file=sys.stderr)
        return 1
    print(f"[backup] 已生成并校验备份：{backup}")
    rc, info = apply_clean(ledger, backup)
    if rc != 0:
        print(f"[ERROR] {info.get('error')}", file=sys.stderr)
        return rc
    if info.get("unchanged"):
        print("[apply] 无 NUL 字节，台账未改动")
    else:
        print(f"[apply] 清洗完成：NUL {info['nul_before']} → {info['nul_after']}；{info['verify']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
