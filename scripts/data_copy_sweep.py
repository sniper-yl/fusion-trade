#!/usr/bin/env python3
"""DS-DEV-360 M2 · data_copy_sweep.py — `data/` 副本清理（F-5 命令层）

背景（PM-1577 根因）：`data/` 从 321G 涨回 540G，根因是**不同前缀/子目录**使
「保留最新 N 份」轮转失效——旧脚本按「目录内全部 .db」保留 N 份，于是每个新前缀
各自生成的新副本都会挤掉别人，滚雪球式膨胀。

本脚本实现四项（缺一即不合格，见 DS-DEV-360 派单 §二 M2）：
  1. **保留 N=2**：同一目录 + 同一前缀（`<base>_<YYYYMMDD>[_<suffix>]` 归一后）
     只留 mtime 最新的 2 份，其余进候选；
  2. **只删超期**：仅 mtime 早于 `--keep-days`（默认 7）的候选才可能被删；
  3. **未被引用**：候选件文件名在 `虚拟团队/流转/` 与 `虚拟团队/05-台账.md`
     中 grep 零命中才准删（被引用 → 跳过并打印）；
  4. **dry-run 默认**：不带 `--apply` 只打印计划，不删任何文件。

红线（不得违反）：
  - 顶层主库（`data/fusiontrader.db`、`data/store_str_minute_history.db`
    及 `data/` 下**直接**存放的任何 `.db`）**绝不进候选**；
  - 不递归进 `.git`；不跟随符号链接；
  - 只删文件与空目录，不 `PRAGMA`、不 `VACUUM`、不压缩、不改任何库内容。

用法：
  python scripts/data_copy_sweep.py                      # dry-run（默认）
  python scripts/data_copy_sweep.py --apply              # 真删
  python scripts/data_copy_sweep.py --keep-days 3 --apply
  python scripts/data_copy_sweep.py --data-root /tmp/x   # 沙箱/验收
  python scripts/data_copy_sweep.py --selftest           # 自带验收（沙箱造数）
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_ROOT = REPO_ROOT / "data"
FLOW_DIR = REPO_ROOT / "虚拟团队" / "流转"
LEDGER = REPO_ROOT / "虚拟团队" / "05-台账.md"

KEEP_N = 2
KEEP_DAYS_DEFAULT = 7

# 候选前缀归一：`<base>_<YYYYMMDD>[_<suffix>].db` → base（去日期与后缀）
_DATE_RE = re.compile(r"_\d{8}(?:_|$)")
_SUFFIX_RE = re.compile(r"_\d{8}_.*$")


def normalize_prefix(name: str) -> str:
    """把 `foo_20260101_a.db` / `foo_20260101.db` 归一为 `foo`。"""
    stem = Path(name).stem
    stem = _SUFFIX_RE.sub("", stem)
    stem = _DATE_RE.sub("_", stem).rstrip("_")
    return stem or Path(name).stem


def now_tz() -> datetime:
    return datetime.now(timezone.utc).astimezone()


def is_top_level_db(path: Path, data_root: Path) -> bool:
    """`data/` 下**直接**存放的 .db 一律是主库/大库 → 绝不进候选。"""
    try:
        parent = path.parent.resolve()
        root = data_root.resolve()
    except OSError:
        return False
    return parent == root


def collect_db_files(data_root: Path) -> list[Path]:
    """收集候选 .db：仅 `data/` 的**一层子目录**内；跳过 .git 与符号链接。"""
    out: list[Path] = []
    if not data_root.is_dir():
        return out
    for entry in sorted(data_root.iterdir()):
        if entry.name.startswith(".") or entry.name == ".git":
            continue
        if entry.is_symlink() or not entry.is_dir():
            continue
        for sub in sorted(entry.rglob("*.db")):
            if sub.name.startswith(".") or ".git" in sub.parts:
                continue
            if sub.is_symlink():
                continue
            if is_top_level_db(sub, data_root):
                continue
            out.append(sub)
    return out


def build_reference_text() -> str:
    """被引用检查语料：`虚拟团队/流转/` 全部文本 + 台账全文。"""
    chunks: list[str] = []
    if FLOW_DIR.is_dir():
        for p in sorted(FLOW_DIR.rglob("*.md")):
            try:
                chunks.append(p.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
    if LEDGER.is_file():
        try:
            chunks.append(LEDGER.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    return "\n".join(chunks)


def group_by_dir_prefix(files: list[Path]) -> dict[tuple[str, str], list[Path]]:
    """按 (目录, 归一前缀) 分组。"""
    groups: dict[tuple[str, str], list[Path]] = {}
    for f in files:
        key = (str(f.parent), normalize_prefix(f.name))
        groups.setdefault(key, []).append(f)
    return groups


def pick_sweep(
    data_root: Path,
    keep_days: int,
    ref_text: str,
    now: datetime | None = None,
) -> dict:
    """计算保留/删除/跳过计划。返回可序列化的计划字典。"""
    now = now or now_tz()
    cutoff = now - timedelta(days=keep_days)
    files = collect_db_files(data_root)
    groups = group_by_dir_prefix(files)

    keep: list[Path] = []
    delete: list[Path] = []
    skip_referenced: list[tuple[Path, str]] = []
    skip_too_new: list[Path] = []

    for (dirpath, prefix), group in sorted(groups.items()):
        # 按 mtime 降序（最新在前）
        ordered = sorted(group, key=lambda p: p.stat().st_mtime, reverse=True)
        # 1) 保留最新 N=2（无条件保留，不判超期）
        keep.extend(ordered[:KEEP_N])
        for cand in ordered[KEEP_N:]:
            # 2) 只删超期
            if cand.stat().st_mtime > cutoff.timestamp():
                skip_too_new.append(cand)
                continue
            # 3) 未被引用才准删
            if cand.name in ref_text:
                skip_referenced.append((cand, "被流转/台账引用"))
                continue
            delete.append(cand)

    return {
        "keep": keep,
        "delete": delete,
        "skip_referenced": skip_referenced,
        "skip_too_new": skip_too_new,
        "total_bytes": sum(p.stat().st_size for p in delete if p.exists()),
    }


def _fmt_size(n: int) -> str:
    gb = n / (1024 ** 3)
    if gb >= 0.01:
        return f"{gb:.2f} GB"
    return f"{n / (1024 ** 2):.1f} MB"


def run(data_root: Path, keep_days: int, apply: bool,
        now: datetime | None = None,
        ref_text: str | None = None) -> dict:
    """执行清理。`ref_text` 仅供验收注入引用语料（生产缺省读真实流转/台账）。"""
    if ref_text is None:
        ref_text = build_reference_text()
    plan = pick_sweep(data_root, keep_days, ref_text, now)
    deleted: list[Path] = []
    if apply:
        for p in plan["delete"]:
            try:
                p.unlink()
                deleted.append(p)
            except OSError as exc:
                print(f"  ! 删除失败 {p}: {exc}", file=sys.stderr)
        # 只删空目录（不含任何剩余文件的目录），不递归删非空目录
        for d in sorted({p.parent for p in plan["delete"]}, key=lambda x: -len(x.parts)):
            try:
                if d.is_dir() and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass
    plan["deleted"] = deleted
    return plan


def print_plan(plan: dict, apply: bool) -> None:
    tag = "已删除" if apply else "将删除"
    print(f"=== data_copy_sweep（{'APPLY' if apply else 'DRY-RUN'}）===")
    print(f"保留 N={KEEP_N} 份（每目录每前缀）：{len(plan['keep'])} 个")
    print(f"{tag}：{len(plan['deleted'] if apply else plan['delete'])} 个，"
          f"合计 {_fmt_size(plan['total_bytes'])}")
    for p in (plan["deleted"] if apply else plan["delete"]):
        print(f"  {'DEL' if apply else '  del'} {p}")
    print(f"跳过（被引用）：{len(plan['skip_referenced'])} 个")
    for p, why in plan["skip_referenced"]:
        print(f"  skip {p}（{why}）")
    print(f"跳过（未超期 {KEEP_DAYS_DEFAULT} 天）：{len(plan['skip_too_new'])} 个")


def log_run(plan: dict, apply: bool, data_root: Path, keep_days: int) -> None:
    """追加一行日志到 `data/_cleanup_log_<YYYYMMDD>.md`（不删任何库内容）。"""
    log = data_root / f"_cleanup_log_{now_tz():%Y%m%d}.md"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write(f"| {now_tz():%Y-%m-%d %H:%M:%S} | "
                     f"{'APPLY' if apply else 'dry-run'} | keep_days={keep_days} | "
                     f"del={len(plan['deleted'] if apply else plan['delete'])} | "
                     f"{_fmt_size(plan['total_bytes'])} | skip_ref={len(plan['skip_referenced'])} |\n")
    except OSError as exc:
        print(f"  ! 日志写入失败 {log}: {exc}", file=sys.stderr)


def selftest() -> int:
    """沙箱验收：造 5 个假副本（2 个被引用）+ 1 个顶层假主库。

    期望（`--keep-days 1`，5 份全超期）：
      - 保留 2（最新 004/005）、删 2（001/002）、跳过 1（003 被引用）；
      - dry-run 后一个都不删；`--apply` 后实删 2；
      - 被引用件仍在；顶层假主库仍在。
    """
    tmp = Path(tempfile.mkdtemp(prefix="sweep_selftest_"))
    data = tmp / "data"
    sub = data / "dsde999"
    sub.mkdir(parents=True)
    top = data / "fusiontrader.db"                      # 顶层假主库（红线）
    top.write_text("FAKE TOP-LEVEL DB — MUST SURVIVE", encoding="utf-8")

    # 5 个同前缀假副本 keep_a_20260101..005，mtime 从旧到新
    files = []
    now = now_tz()
    for i, day in enumerate(range(1, 6), start=1):
        p = sub / f"keep_a_2026010{day}.db"
        p.write_text(f"fake db {i}", encoding="utf-8")
        ts = (now - timedelta(days=(6 - i) + 3)).timestamp()
        os.utime(p, (ts, ts))
        files.append(p)

    # 引用语料：让 003 / 004 命中（004 本就在保留集，003 是「该删但被引用」）
    ref_text = "证据见 keep_a_20260103.db 与 keep_a_20260104.db\n"

    # 1) 计划（dry-run 语义）
    plan = pick_sweep(data, keep_days=1, ref_text=ref_text, now=now)
    keep_names = sorted(p.name for p in plan["keep"])
    skip_names = sorted(p.name for p, _ in plan["skip_referenced"])
    del_names = sorted(p.name for p in plan["delete"])
    print(f"[selftest] keep={keep_names}")
    print(f"[selftest] delete={del_names}")
    print(f"[selftest] skip_referenced={skip_names}")
    assert keep_names == ["keep_a_20260104.db", "keep_a_20260105.db"], keep_names
    assert del_names == ["keep_a_20260101.db", "keep_a_20260102.db"], del_names
    assert skip_names == ["keep_a_20260103.db"], skip_names
    print("[selftest] ✔ N=2 保留 / 超期过滤 / 被引用跳过 三项符合预期")

    # 2) dry-run 不删
    assert sorted(p.name for p in sub.glob("*.db")) == sorted(f.name for f in files)
    print("[selftest] ✔ dry-run 未删任何文件")

    # 3) --apply 真删（注入同一引用语料）
    plan2 = run(data, keep_days=1, apply=True, now=now, ref_text=ref_text)
    remaining = sorted(p.name for p in sub.glob("*.db"))
    print(f"[selftest] apply 后剩余：{remaining}")
    assert remaining == ["keep_a_20260103.db", "keep_a_20260104.db", "keep_a_20260105.db"], remaining
    assert (sub / "keep_a_20260101.db").exists() is False
    assert (sub / "keep_a_20260102.db").exists() is False
    print("[selftest] ✔ --apply 实删 2、被引用件仍在")

    # 4) 顶层假主库必须仍在（红线）
    assert top.exists(), "红线违反：顶层主库被删！"
    print("[selftest] ✔ 顶层假主库仍在（红线保持）")

    shutil.rmtree(tmp, ignore_errors=True)
    print("[selftest] ALL PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="data/ 副本清理（默认 dry-run）")
    ap.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT))
    ap.add_argument("--keep-days", type=int, default=KEEP_DAYS_DEFAULT,
                    help=f"只删 mtime 早于 N 天的候选（默认 {KEEP_DAYS_DEFAULT}）")
    ap.add_argument("--apply", action="store_true", help="真删（默认只打印计划）")
    ap.add_argument("--selftest", action="store_true", help="沙箱验收")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    data_root = Path(args.data_root)
    if not data_root.is_dir():
        print(f"✘ data root 不存在：{data_root}", file=sys.stderr)
        return 2
    plan = run(data_root, args.keep_days, args.apply)
    print_plan(plan, args.apply)
    log_run(plan, args.apply, data_root, args.keep_days)
    return 0


if __name__ == "__main__":
    sys.exit(main())