#!/usr/bin/env python3
"""fingerprint_check.py — 派单/粗评「取件指纹」登记前置校验（G-4）。

背景（2026-12-27 三例同型缺陷）：
  * DS-QA-355 attempt 1 HOLD：派单登记了邻单 MD5 与旧版 size；
  * DS-QA-356：派单登记 patch `1753831b…` / DONE `44874f54…`，实物 `b983b229…` / `c9e6ad81…`；
  * PM-1677 粗评：起草时把 721 三个指纹写成未复算值，事后才覆盖。
共同根因＝**手抄/沿用手边旧值**。本工具把指纹从「人写」改成「机出 + 机核」。

用法：
  python3 scripts/fingerprint_check.py dump --tid DS-DEV-721
      → 列出该单所有 attempt 的 outbox 文件：路径 / size / mtime / md5（markdown 行，可直接粘进派单）
  python3 scripts/fingerprint_check.py verify 虚拟团队/流转/派单-xxx.md
      → 抽出文中所有 32 位小写 hex，逐个在 虚拟团队/流转/ 与 _queue/outbox/ 下查找同 MD5 文件；
        另抽取「<size> B / `md5`」相邻形态，核对 size 是否一致。
      → 全部命中且 size 一致 exit 0；有 MISSING/SIZE_MISMATCH exit 1。

约束：纯只读；不写库；不碰 data/。
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FLOW = REPO / "虚拟团队" / "流转"
OUTBOX = FLOW / "_queue" / "outbox"

HEX32 = re.compile(r"\b([0-9a-f]{32})\b")
SIZE_MD5 = re.compile(r"([\d,]{3,})\s*(?:B|字节)\s*[/／|]?\s*`?([0-9a-f]{32})`?")

# 取件指纹表行：`| `path` | size(B) | [mtime |] `md5` |`（mtime 列可选）
ROW_PATH = re.compile(r"^\|\s*`([^`]+)`\s*\|(.+)$")
ROW_SIZE = re.compile(r"(?<![\w.])([\d,]+)")
ROW_MD5 = re.compile(r"`([0-9a-f]{32})`")
SECTION = re.compile(r"取件指纹")


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_candidate_files() -> list[Path]:
    """候选文件域：流转根 + _queue/outbox 全量（不递归 _evidence 之外的大目录）。"""
    files: list[Path] = []
    if FLOW.is_dir():
        for p in FLOW.rglob("*"):
            if p.is_file() and p.suffix in {".md", ".patch", ".txt", ".json", ".log"}:
                files.append(p)
    return files


def cmd_dump(tid: str) -> int:
    dirs = sorted(OUTBOX.glob(f"{tid}.*")) if OUTBOX.is_dir() else []
    if not dirs:
        print(f"[dump] {tid}: outbox 无目录（{OUTBOX}）", file=sys.stderr)
        return 1
    print(f"# {tid} 取件指纹（机出，禁止手抄；共 {len(dirs)} 个 attempt 目录）\n")
    print("| 件 | size(B) | mtime | MD5 |")
    print("|---|---|---|---|")
    for d in dirs:
        for f in sorted(d.iterdir()):
            if not f.is_file() or f.name.startswith("."):
                continue
            st = f.stat()
            print(f"| `{f.relative_to(REPO)}` | {st.st_size} | {int(st.st_mtime)} | `{md5_of(f)}` |")
    return 0


def cmd_verify(path: Path) -> int:
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    hashes = sorted(set(HEX32.findall(text)))
    if not hashes:
        print(f"[verify] {path}: 文中未发现 32 位 MD5（无指纹可核）")
        return 0

    size_pairs = {m.group(2): int(m.group(1).replace(",", "")) for m in SIZE_MD5.finditer(text)}

    index: dict[str, list[tuple[Path, int]]] = {}
    for f in iter_candidate_files():
        try:
            st = f.stat()
        except OSError:
            continue
        index.setdefault(md5_of(f), []).append((f, st.st_size))

    bad = 0
    print(f"[verify] {path}：检出 {len(hashes)} 个 MD5")
    for h in hashes:
        hits = index.get(h, [])
        if not hits:
            print(f"  ✗ MISSING  {h}  （流转域内无同 MD5 文件；可能手抄/旧值/邻单）")
            bad += 1
            continue
        files = ", ".join(p.relative_to(REPO).as_posix() for p, _ in hits[:3])
        note = ""
        if h in size_pairs:
            sizes = {s for _, s in hits}
            if size_pairs[h] not in sizes:
                note = f"  ✗ SIZE_MISMATCH 声明 {size_pairs[h]}B，实物 {sorted(sizes)}"
                bad += 1
            else:
                note = f"  size={size_pairs[h]}B ✓"
        print(f"  ✓ {h}  → {files}{note}")

    if bad:
        print(f"[verify] FAIL：{bad} 处不符（须以 dump 输出重写后再派单）", file=sys.stderr)
        return 1
    print("[verify] PASS：全部 MD5 有实物、size 一致")
    return 0


def _parse_rows(text: str) -> list[tuple[str, int, str]]:
    """抽取取件指纹表行：(repo 相对路径, 声明 size, 声明 MD5)。

    兼容 3 列（path/size/md5）与 4 列（path/size/mtime/md5）；无表头的普通表格行
    （如「件 | size(B) | MD5」表头本身）不匹配，天然跳过。
    """
    rows: list[tuple[str, int, str]] = []
    for line in text.splitlines():
        m = ROW_PATH.match(line)
        if not m:
            continue
        rest = m.group(2)
        md5m = ROW_MD5.search(rest)
        if not md5m:
            continue
        tail = rest[: md5m.start()]
        sizem = ROW_SIZE.search(tail)
        if not sizem:
            continue
        rows.append((m.group(1).strip(), int(sizem.group(1).replace(",", "")),
                     md5m.group(1)))
    return rows


def verify_rows(path: Path, base: Path | None = None) -> int:
    """按「取件指纹」表行核验：路径必须存在、size 与 md5 必须一致。

    与 verify（全域 MD5 反查）的差别：只认表里显式登记了路径的行，不把正文引用的
    他处 MD5（data/ 证据、纲领文件等）当 MISSING，避免误拒。无表行 → SKIP（exit 0）。
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = _parse_rows(text)
    if not rows:
        print(f"[verify-dispatch] SKIP：{path.name} 无取件指纹表行（未登记=不校验）")
        return 0
    root = base or REPO
    bad = 0
    for rel, decl_size, md5_s in rows:
        f = Path(rel) if Path(rel).is_absolute() else root / rel
        if not f.is_file():
            print(f"  ✗ MISSING       {rel}")
            bad += 1
            continue
        real, real_size = md5_of(f), f.stat().st_size
        if real != md5_s:
            print(f"  ✗ MD5_MISMATCH  {rel}  声明 {md5_s} / 实物 {real}")
            bad += 1
        elif real_size != decl_size:
            print(f"  ✗ SIZE_MISMATCH {rel}  声明 {decl_size}B / 实物 {real_size}B")
            bad += 1
        else:
            print(f"  ✓ {rel}  {real_size}B / {md5_s}")
    if bad:
        print(
            f"[verify-dispatch] FAIL：{bad}/{len(rows)} 行不符"
            "（禁派单，须以 dump 输出重写）",
            file=sys.stderr,
        )
        return 1
    print(f"[verify-dispatch] PASS：{len(rows)} 行全部一致")
    return 0


def cmd_verify_dispatch(tid: str, flow: Path | None = None) -> int:
    """对某单的派单文件做表行指纹机核；找不到派单文件 = SKIP（不造单不阻断）。"""
    flow_dir = flow or FLOW
    files = sorted(flow_dir.glob(f"派单-{tid}-*.md"))
    if not files:
        print(f"[verify-dispatch] SKIP：{flow_dir} 下无 派单-{tid}-*.md")
        return 0
    base = flow_dir.parent.parent
    rc = 0
    for f in files:
        print(f"[verify-dispatch] {f.name}")
        rc = max(rc, verify_rows(f, base))
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="派单/粗评取件指纹登记前置校验")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("dump", help="列出某单 outbox 的 size/mtime/MD5")
    d.add_argument("--tid", required=True)

    v = sub.add_parser("verify", help="核验文中所登记 MD5 是否与实物一致")
    v.add_argument("path", type=Path)

    vd = sub.add_parser("verify-dispatch", help="按表行核验某单派单文件（路径/size/MD5）")
    vd.add_argument("--tid", required=True)
    vd.add_argument("--flow", type=Path, default=None, help="流转目录（缺省=仓库内）")

    args = ap.parse_args(argv)
    if args.cmd == "dump":
        return cmd_dump(args.tid)
    if args.cmd == "verify-dispatch":
        return cmd_verify_dispatch(args.tid, args.flow)
    return cmd_verify(args.path)


if __name__ == "__main__":
    sys.exit(main())
