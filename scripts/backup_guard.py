#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""磁盘备份防爆盘 · 统一备份入口 + 定时备份清理（顾问规格-磁盘备份防爆盘-MUSE.md）。

背景：2026-12-31 01:34 磁盘 100%，根因是多个定时任务整库复制 fusiontrader.db
（每份约 8.8G）且保留无上限，旧清理只认 data/ 顶层 backup_ 前缀，
replica_*/freshness_* 及各任务子目录里的整库副本全部漏网。

本模块三件事：
  1. 统一备份入口 guard_backup()：整库备份写前查剩余空间。
     可用 <150G（--min-free-gb），或备份后预计可用 <100G（--crit-gb），
     禁止整库备份：给了 --tables 改表级快照（db_snapshot.snapshot_tables），
     没给表清单则中止并告警（抛 BackupBlocked，CLI rc=3），不静默继续、不写残数。
  2. 定时备份清理 plan_cleanup()/apply_cleanup()：递归扫描 data/ 下全部
     backup_*/replica_*/freshness_* 命名（补齐旧清理漏网范围），
     每类（同目录 + 去时间戳后的同名族）只留最新 1 份，超 7 天的也进候选。
     默认 dry-run 只出清单，--apply 才删；删前逐文件复核红线与路径。
  3. 红线三库永不碰：store_str_minute_history.db / fusiontrader.db /
     store_sys_realtime.db（按文件名精确匹配，任何目录下都不进候选）。

判定口径（与规格一致，改口径先改规格）：
  - 「定时备份」= 名字带时间戳（_YYYYMMDD 或 _YYYYMMDD_HHMMSS）的
    backup_*/replica_*/freshness_* 文件/目录。无时间戳的（如 backup_dsde264
    目录、backup_before.db）视为任务单备份，沿用 weekly_backup_cleanup.py
    的既有规则（未结案全留、结案保留 7 天），本模块只列为「未分类跳过」，不删。
  - 候选 = 非同类最新 1 份，或年龄超 --keep-days（默认 7）天。
    即某类停产后，最后一份满 7 天也到期删除。
  - .db-wal/.db-shm/.manifest.json 是主 .db 的同伴文件，随主文件同进同退；
    主文件已没、只剩同伴的孤儿（如 dsde155/replica_*.db-wal）单独成组清理。

用法：
  python3 scripts/backup_guard.py check [--path data] [--src data/fusiontrader.db]
  python3 scripts/backup_guard.py backup --db data/fusiontrader.db \
      --out-dir data/dsde155 --prefix backup_dim_industry \
      --tables dim_industry --full-db-reason "定时整库备份" [--dry-run]
  python3 scripts/backup_guard.py cleanup [--root data]            # dry-run 出清单
  python3 scripts/backup_guard.py cleanup --apply                 # 真删候选
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_LOG = DATA / "guard_alerts.log"

# 红线三库：永不清理、永不作为清理候选（规格第 3 条）
REDLINE_NAMES = {
    "store_str_minute_history.db",
    "fusiontrader.db",
    "store_sys_realtime.db",
}

# 定时整库副本命名（规格第 3 条：补齐 replica_*/freshness_*/backup_*）
TIMED_PREFIXES = ("backup_", "replica_", "freshness_")

WARN_FREE_GB = 150.0   # 可用低于此值：预警 + 禁止整库备份
CRIT_FREE_GB = 100.0   # 可用低于此值：急报 + 自动清最老定时备份（disk_watch --apply）

_GB = 1024 ** 3
_TS_TAIL = re.compile(r"_\d{8}(_\d{6})?(_\d{2})?$")
_COMPANION_SUFFIXES = (".manifest.json", "-wal", "-shm")


class BackupBlocked(RuntimeError):
    """低空间拦截整库备份且无表级降级方案时抛出。调用方须中止写库，不得绕过。"""


# ── 告警（恒落日志；默认走 _net_guard 的 guard_alerts.log + NOTIFY_CMD 通道）──

def alert(severity: str, text: str, log_file: str | Path | None = None) -> None:
    if log_file is not None:
        p = Path(log_file)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a", encoding="utf-8") as f:
                f.write(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] [{severity}] "
                        f"[backup_guard] {text}\n")
        except OSError:
            pass
        return
    try:
        import _net_guard
        _net_guard.alert(severity, f"[backup_guard] {text}")
    except Exception:  # noqa: BLE001 告警通道故障不拖崩主流程，退回直写日志
        alert(severity, text, log_file=DEFAULT_LOG)


# ── 空间检查 ──────────────────────────────────────────────────────────────

def free_gb(path: str | Path) -> float:
    """path 所在文件系统可用空间（GiB）。path 不存在时向上找已存在的父目录。"""
    p = Path(path)
    while not p.exists() and p.parent != p:
        p = p.parent
    return shutil.disk_usage(p).free / _GB


def check_space(path: str | Path, src: str | Path | None = None,
                min_free_gb: float = WARN_FREE_GB,
                crit_gb: float = CRIT_FREE_GB) -> dict:
    """写前空间判定。blocked=True 表示禁止整库备份。

    两道闸：当前可用 < min_free_gb（规格 150G），或整库复制后预计可用
    < crit_gb（100G 急报线，避免一份备份直接把盘打进急报区）。
    """
    free = free_gb(path)
    src_gb = (Path(src).stat().st_size / _GB) if src and Path(src).is_file() else 0.0
    projected = free - src_gb
    reasons = []
    if free < min_free_gb:
        reasons.append(f"可用 {free:.1f}G < {min_free_gb:.0f}G 禁整库线")
    if src_gb and projected < crit_gb:
        reasons.append(f"整库备份后预计可用 {projected:.1f}G < {crit_gb:.0f}G 急报线")
    level = "CRIT" if free < crit_gb else ("WARN" if free < min_free_gb else "OK")
    return {"path": str(path), "free_gb": round(free, 2), "src_gb": round(src_gb, 2),
            "projected_free_gb": round(projected, 2), "level": level,
            "blocked": bool(reasons), "reasons": reasons,
            "min_free_gb": min_free_gb, "crit_gb": crit_gb}


# ── 统一备份入口 ──────────────────────────────────────────────────────────

def guard_backup(db_path: str | Path, out_dir: str | Path, prefix: str = "backup",
                 tables: list[str] | None = None, full_db_reason: str | None = None,
                 keep: int = 1, min_free_gb: float = WARN_FREE_GB,
                 crit_gb: float = CRIT_FREE_GB, dry_run: bool = False,
                 log_file: str | Path | None = None) -> dict:
    """所有定时/写库任务的统一备份入口。返回结果 dict。

    空间充足 → 整库快照（db_snapshot.snapshot，生成时轮转只留 keep 份，默认 1）。
    空间不足 + 给了 tables → 改表级快照（前缀加 _tables，避免与整库族互相轮转）+ 告警。
    空间不足 + 没给 tables → 告警并抛 BackupBlocked，调用方必须中止，不得写残数。
    dry_run=True 只做判定不出文件。
    """
    import db_snapshot

    db_path, out_dir = Path(db_path), Path(out_dir)
    if not db_path.is_file():
        raise FileNotFoundError(f"备份源不存在: {db_path}")
    chk = check_space(out_dir, src=db_path, min_free_gb=min_free_gb, crit_gb=crit_gb)
    result = {"check": chk, "mode": None, "snapshot": None, "dry_run": dry_run}

    if not chk["blocked"]:
        result["mode"] = "full"
        if dry_run:
            return result
        snap = db_snapshot.snapshot(db_path, out_dir, prefix=prefix, keep=keep,
                                    full_db_reason=full_db_reason)
        result["snapshot"] = str(snap)
        return result

    why = "；".join(chk["reasons"])
    if tables:
        result["mode"] = "table"
        alert("WARN", f"整库备份被拦（{why}），改表级快照 tables={tables} "
                      f"src={db_path} out={out_dir}", log_file)
        if dry_run:
            return result
        tprefix = prefix if prefix.endswith("_tables") else f"{prefix}_tables"
        snap = db_snapshot.snapshot_tables(db_path, tables, out_dir,
                                           prefix=tprefix, keep=keep)
        result["snapshot"] = str(snap)
        return result

    alert("CRIT", f"整库备份被拦且无表级降级（{why}），中止备份 "
                  f"src={db_path} out={out_dir} prefix={prefix}", log_file)
    raise BackupBlocked(f"可用空间不足，禁止整库备份：{why}。"
                        f"请改表级快照（--tables）或先清理定时备份后重试。")


# ── 定时备份扫描与清理 ────────────────────────────────────────────────────

def _split_companion(name: str) -> tuple[str, bool]:
    """文件名 → (主名, 是否同伴)。backup_x_20261231_010203.db-wal → (backup_x_...db, True)"""
    for suf in _COMPANION_SUFFIXES:
        if name.endswith(suf):
            return name[: -len(suf)], True
    return name, False


def _category(rel_dir: str, main_name: str) -> str | None:
    """主文件名 → 类别键（同目录+去时间戳族名）；无时间戳返回 None（非定时备份）。"""
    stem = main_name[:-3] if main_name.endswith(".db") else main_name
    m = _TS_TAIL.search(stem)
    if not m:
        return None
    family = stem[: m.start()]
    return f"{rel_dir}/{family}" if rel_dir else family


def _entry_size(p: Path) -> int:
    if p.is_dir() and not p.is_symlink():
        total = 0
        for q in p.rglob("*"):
            try:
                if q.is_file() and not q.is_symlink():
                    total += q.stat().st_size
            except OSError:
                continue
        return total
    try:
        return p.stat().st_size
    except OSError:
        return 0


def scan_timed_backups(root: str | Path = DATA) -> tuple[list[dict], list[dict]]:
    """递归扫描 root → (定时备份条目, 未分类跳过条目)。

    条目：{path, files[], size, mtime, category, orphan}
    红线三库、符号链接一律不进任何清单。
    """
    root = Path(root)
    groups: dict[str, dict] = {}   # 主路径字符串 → 条目（同伴合并）
    skipped: list[dict] = []
    if not root.is_dir():
        return [], skipped
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        # 不进符号链接目录；backup_* 等目录本身是条目时不下钻（防重复计数）
        keep_dirs = []
        for dn in dirnames:
            dp = d / dn
            if dp.is_symlink():
                continue
            if dn.lower().startswith(TIMED_PREFIXES):
                rel_dir = str(d.relative_to(root)) if d != root else ""
                cat = _category(rel_dir, dn)
                if cat is None:
                    skipped.append({"path": str(dp), "size": _entry_size(dp),
                                    "reason": "无时间戳，疑似任务单备份，沿用 weekly 规则跳过"})
                else:
                    groups[str(dp)] = {"path": str(dp), "files": [str(dp)],
                                       "size": _entry_size(dp),
                                       "mtime": dp.stat().st_mtime,
                                       "category": cat, "orphan": False, "is_dir": True}
                continue
            keep_dirs.append(dn)
        dirnames[:] = keep_dirs
        for fn in filenames:
            if fn in REDLINE_NAMES:
                continue
            main_name, is_companion = _split_companion(fn)
            if not main_name.lower().startswith(TIMED_PREFIXES):
                continue
            if not main_name.lower().endswith(".db"):
                continue  # freshness_*.json/.log 等非库文件不在清理范围,不进清单噪声
            fp = d / fn
            if fp.is_symlink():
                continue
            rel_dir = str(d.relative_to(root)) if d != root else ""
            cat = _category(rel_dir, main_name)
            if cat is None:
                if not is_companion:
                    skipped.append({"path": str(fp), "size": _entry_size(fp),
                                    "reason": "无时间戳，疑似任务单备份，沿用 weekly 规则跳过"})
                continue
            main_path = d / main_name
            key = str(main_path)
            entry = groups.setdefault(key, {"path": key, "files": [], "size": 0,
                                            "mtime": 0.0, "category": cat,
                                            "orphan": True, "is_dir": False})
            entry["files"].append(str(fp))
            entry["size"] += _entry_size(fp)
            try:
                mt = fp.stat().st_mtime
            except OSError:
                mt = 0.0
            if not is_companion:
                entry["orphan"] = False
                entry["mtime"] = mt
            elif entry["orphan"]:
                entry["mtime"] = max(entry["mtime"], mt)
    return list(groups.values()), skipped


def plan_cleanup(root: str | Path = DATA, keep_days: float = 7,
                 keep_per_category: int = 1, now: float | None = None) -> dict:
    """dry-run 清单：每类只留最新 keep_per_category 份，超 keep_days 天也进候选。"""
    now = now if now is not None else dt.datetime.now().timestamp()
    entries, skipped = scan_timed_backups(root)
    by_cat: dict[str, list[dict]] = {}
    for e in entries:
        by_cat.setdefault(e["category"], []).append(e)
    keep, cand = [], []
    for cat, items in by_cat.items():
        items.sort(key=lambda x: (x["mtime"], x["path"]), reverse=True)
        for rank, e in enumerate(items):
            age_days = (now - e["mtime"]) / 86400
            e = {**e, "age_days": round(age_days, 2),
                 "mtime_iso": dt.datetime.fromtimestamp(e["mtime"]).isoformat(
                     sep=" ", timespec="seconds")}
            reasons = []
            if rank >= keep_per_category:
                reasons.append(f"非同类最新{keep_per_category}份（第{rank + 1}新）")
            if age_days > keep_days:
                reasons.append(f"超{keep_days:g}天（{age_days:.1f}天）")
            if e["orphan"]:
                reasons.append("孤儿同伴文件（主.db已不存在）")
            if reasons and (rank >= keep_per_category or age_days > keep_days):
                e["reason"] = "；".join(reasons)
                cand.append(e)
            else:
                e["reason"] = "同类最新且未超期，保留"
                keep.append(e)
    cand.sort(key=lambda x: x["mtime"])          # 最老在前，急清时先删最老
    keep.sort(key=lambda x: x["category"])
    return {"root": str(root), "keep_days": keep_days,
            "keep_per_category": keep_per_category,
            "candidates": cand, "keep": keep, "skipped": skipped,
            "candidate_bytes": sum(c["size"] for c in cand),
            "candidate_gb": round(sum(c["size"] for c in cand) / _GB, 2)}


def _validate_victim(root: Path, p: Path) -> None:
    """删前逐文件复核：必须在 root 内、命名合规、非红线、非符号链接。"""
    if p.name in REDLINE_NAMES or _split_companion(p.name)[0] in REDLINE_NAMES:
        raise BackupBlocked(f"红线库拒删：{p}")
    if p.is_symlink():
        raise BackupBlocked(f"符号链接拒删：{p}")
    main_name, _ = _split_companion(p.name)
    if not main_name.lower().startswith(TIMED_PREFIXES):
        raise BackupBlocked(f"命名不在清理范围，拒删：{p}")
    try:
        p.resolve().relative_to(root.resolve())
    except ValueError:
        raise BackupBlocked(f"路径不在清理根目录内，拒删：{p}（root={root}）")


def apply_cleanup(plan: dict, root: str | Path = DATA,
                  max_free_target_gb: float | None = None,
                  log_file: str | Path | None = None) -> dict:
    """执行删除（仅 --apply 调用）。候选最老在前逐个删。

    max_free_target_gb 给定时（disk_watch 急清）：删到预计可用达标即停，不多删。
    """
    root = Path(root)
    removed, freed = [], 0
    for c in plan["candidates"]:
        if max_free_target_gb is not None and free_gb(root) >= max_free_target_gb:
            break
        for f in c["files"]:
            p = Path(f)
            _validate_victim(root, p)
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
        removed.append(c["path"])
        freed += c["size"]
    if removed:
        alert("WARN", f"定时备份清理已删 {len(removed)} 项，释放 {freed / _GB:.2f}G："
                      + "、".join(removed), log_file)
    return {"removed": removed, "freed_bytes": freed,
            "freed_gb": round(freed / _GB, 2)}


# ── CLI ───────────────────────────────────────────────────────────────────

def _print_plan(plan: dict) -> None:
    print(f"[backup_guard] 扫描根 {plan['root']}：保留 {len(plan['keep'])} 项 / "
          f"候选删除 {len(plan['candidates'])} 项（约 {plan['candidate_gb']}G）/ "
          f"未分类跳过 {len(plan['skipped'])} 项")
    for c in plan["candidates"]:
        print(f"  候选：{c['path']}（{c['size'] / _GB:.2f}G，{c['mtime_iso']}，"
              f"{c['age_days']}天，{c['reason']}）")
    for k in plan["keep"]:
        print(f"  保留：{k['path']}（{k['size'] / _GB:.2f}G，{k['mtime_iso']}，类={k['category']}）")
    for s in plan["skipped"]:
        print(f"  跳过：{s['path']}（{s['size'] / _GB:.2f}G，{s['reason']}）")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="统一备份入口 + 定时备份清理（防爆盘）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="只查空间判定，不写文件")
    p.add_argument("--path", default=str(DATA))
    p.add_argument("--src", default=None, help="预计整库复制的源库（算备份后可用）")
    p.add_argument("--min-free-gb", type=float, default=WARN_FREE_GB)
    p.add_argument("--crit-gb", type=float, default=CRIT_FREE_GB)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("backup", help="统一入口备份（低空间改表级或中止告警）")
    p.add_argument("--db", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--prefix", default="backup")
    p.add_argument("--tables", default=None, help="逗号分隔表名；低空间时改表级快照")
    p.add_argument("--full-db-reason", default=None)
    p.add_argument("--keep", type=int, default=1)
    p.add_argument("--min-free-gb", type=float, default=WARN_FREE_GB)
    p.add_argument("--crit-gb", type=float, default=CRIT_FREE_GB)
    p.add_argument("--dry-run", action="store_true", help="只判定，不出文件")
    p.add_argument("--log-file", default=None)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("cleanup", help="定时备份清理（默认 dry-run 只出清单）")
    p.add_argument("--root", default=str(DATA))
    p.add_argument("--keep-days", type=float, default=7)
    p.add_argument("--keep-per-category", type=int, default=1)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="只出清单（默认）")
    g.add_argument("--apply", action="store_true", help="真删候选")
    p.add_argument("--log-file", default=None)
    p.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)

    if args.cmd == "check":
        chk = check_space(args.path, src=args.src,
                          min_free_gb=args.min_free_gb, crit_gb=args.crit_gb)
        print(json.dumps(chk, ensure_ascii=False) if args.json else
              f"[backup_guard] 可用 {chk['free_gb']}G，等级 {chk['level']}，"
              f"整库备份{'禁止：' + '；'.join(chk['reasons']) if chk['blocked'] else '允许'}")
        return 3 if chk["blocked"] else 0

    if args.cmd == "backup":
        tables = [t.strip() for t in args.tables.split(",") if t.strip()] if args.tables else None
        try:
            res = guard_backup(args.db, args.out_dir, prefix=args.prefix, tables=tables,
                               full_db_reason=args.full_db_reason, keep=args.keep,
                               min_free_gb=args.min_free_gb, crit_gb=args.crit_gb,
                               dry_run=args.dry_run, log_file=args.log_file)
        except BackupBlocked as e:
            print(f"[backup_guard] 中止：{e}", file=sys.stderr)
            return 3
        print(json.dumps(res, ensure_ascii=False) if args.json else
              f"[backup_guard] mode={res['mode']} snapshot={res['snapshot']} "
              f"free={res['check']['free_gb']}G dry_run={res['dry_run']}")
        return 0

    if args.cmd == "cleanup":
        plan = plan_cleanup(args.root, keep_days=args.keep_days,
                            keep_per_category=args.keep_per_category)
        if args.json:
            print(json.dumps(plan, ensure_ascii=False))
        else:
            _print_plan(plan)
        if not args.apply:
            if not args.json:
                print("[backup_guard] dry-run：未删除任何文件。确认后加 --apply 执行。")
            return 0
        res = apply_cleanup(plan, root=args.root, log_file=args.log_file)
        print(f"[backup_guard] 已删除 {len(res['removed'])} 项，释放 {res['freed_gb']}G")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
