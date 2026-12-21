#!/usr/bin/env python3
"""scripts/hold_cleanup_347.py —— DS-DEV-347 · _resolved/ 存量合并（幂等）

背景（派单 §一 事实1/事实4）：`resolve_hold` 旧版每轮归档新建
`{tid}_resolved_{ts}.md`，叠加 345/341 等 drift 不可解单的
write_hold→resolve_hold 每 5min 成对循环，`state/hold/_resolved/` 实测
24h 内积 2169+ 文件。代码侧已改 `{tid}_resolved_latest.md` 同名覆盖
（DS-DEV-347），本脚本负责把存量合并到每单号 ≤1 个并留汇总清单。

合并规则（按文件名时间戳，不动实盘活体 hold 卡片）：
  - 旧命名两类：`{tid}_resolved_{14位ts}.md`（resolve_hold 旧档）与
    `{tid}_{14位ts}.md`（write_hold 类型变更旧档）→ 同单号按 ts 保最新，
    rename 为 `{tid}_resolved_latest.md`，其余删除；
  - 若该单号已有 `{tid}_resolved_latest.md`（新规范件，由修复后代码或
    历次清理写入）→ 视为已收敛：canonical 为最新，旧 ts 件一律删除；
  - `CLEANUP_SUMMARY*` 与不匹配任何模式/非 .md 文件一律不删，仅在汇总
    登记（fail-safe，宁留不误删）；子目录同样只登记不动；
  - 幂等：全部 canonical 化后重跑 → 零动作、零错误，汇总仅追加一行
    「重跑块」；父目录 state/hold/*.md 永不触碰。

用法：
  python3 scripts/hold_cleanup_347.py --dry-run          # 只列计划
  python3 scripts/hold_cleanup_347.py                    # 实跑（默认实仓）
  python3 scripts/hold_cleanup_347.py --dir <路径>       # 指定 _resolved 目录
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

CANON_SUFFIX = "_resolved_latest.md"
# 先 `_resolved_{ts}` 再 `_{ts}`：顺序颠倒会把 tid 误吞进 `_resolved` 后缀
PAT_RESOLVED = re.compile(r"^(?P<tid>.+)_resolved_(?P<ts>\d{14})\.md$")
PAT_BARE = re.compile(r"^(?P<tid>.+)_(?P<ts>\d{14})\.md$")
# 宽松兜底（DS-DEV-347 实跑补充）：历史变体命名（expwin-/PM1345auto/stale_/
# 带T字时间戳等）无法按文件名 ts 排序，按单号前缀分组后用 mtime 判最新。
PAT_LOOSE = re.compile(r"^(?P<tid>DS-[A-Z]{2,4}-\d+)(?:_.*)?\.md$")
DEFAULT_DIR = (Path(__file__).resolve().parent.parent
               / "orchestrator" / "v1" / "state" / "hold" / "_resolved")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mtime_key(p: Path) -> str:
    """mtime → 14 位 UTC 串，与文件名 ts 同一排序空间。"""
    return datetime.fromtimestamp(p.stat().st_mtime,
                                  timezone.utc).strftime("%Y%m%d%H%M%S")


def plan(resolved: Path) -> tuple[dict, list[str], list[str]]:
    """扫描分组 → (groups, others, dirs)。

    groups[tid] = {"items": [(sort_key, Path), ...] 升序待合并, "canon": Path|None}
    sort_key：严格命名取文件名 ts；宽松变体取 mtime（同一空间可比）。
    others = 不删只登记的异常名；dirs = 子目录名（不动）。
    """
    groups: dict[str, dict] = {}
    others: list[str] = []
    dirs: list[str] = []
    for p in sorted(resolved.iterdir()):
        if p.is_dir():
            dirs.append(p.name)
            continue
        name = p.name
        if name.startswith("CLEANUP_SUMMARY"):
            continue  # 汇总清单自身
        if not name.endswith(".md"):
            others.append(name)
            continue
        if name.endswith(CANON_SUFFIX):
            tid = name[: -len(CANON_SUFFIX)]
            groups.setdefault(tid, {"items": [], "canon": None})["canon"] = p
            continue
        m = PAT_RESOLVED.match(name) or PAT_BARE.match(name)
        if m:
            g = groups.setdefault(m["tid"], {"items": [], "canon": None})
            g["items"].append((m["ts"], p))
            continue
        m = PAT_LOOSE.match(name)
        if m:
            g = groups.setdefault(m["tid"], {"items": [], "canon": None})
            g["items"].append((_mtime_key(p), p))
        else:
            others.append(name)
    for g in groups.values():
        g["items"].sort()
    return groups, others, dirs


def run(resolved: Path, dry_run: bool = False) -> dict:
    """执行合并，返回统计。dry_run 只计算不落盘。"""
    groups, others, dirs = plan(resolved)
    deleted: list[str] = []
    renamed: list[str] = []
    per_tid: dict[str, tuple[int, int]] = {}
    for tid, g in sorted(groups.items()):
        items, canon = g["items"], g["canon"]
        per_tid[tid] = (len(items) + (1 if canon else 0), 1)
        tgt = resolved / f"{tid}{CANON_SUFFIX}"
        if canon is not None:
            # canonical（新规范件）已是最新 → 该单号全部旧 ts 件删除
            for _, p in items:
                deleted.append(p.name)
                if not dry_run:
                    p.unlink()
            continue
        if not items:
            continue
        for _, p in items[:-1]:
            deleted.append(p.name)
            if not dry_run:
                p.unlink()
        keep = items[-1][1]
        if keep.name != tgt.name:
            renamed.append(f"{keep.name} -> {tgt.name}")
            if not dry_run:
                keep.rename(tgt)
    before = sum(b for b, _ in per_tid.values()) + len(others)
    after = sum(a for _, a in per_tid.values()) + len(others)
    return {"dir": str(resolved), "dry_run": dry_run, "at": now_iso(),
            "before": before, "after": after, "tids": len(groups),
            "deleted": deleted, "renamed": renamed,
            "others": others, "dirs": dirs, "per_tid": per_tid}


def write_summary(resolved: Path, st: dict) -> Path:
    """首跑建表；重跑只追加一行块（幂等，保留首跑 before/after 证据）。"""
    sp = resolved / "CLEANUP_SUMMARY_2026-12-20.md"
    noop = not st["deleted"] and not st["renamed"]
    lines = [f"- {st['at']}｜{'dry-run' if st['dry_run'] else 'run'}｜"
             f"before={st['before']}→after={st['after']}｜单号数={st['tids']}"
             f"｜删除={len(st['deleted'])}｜改名={len(st['renamed'])}"
             + ("｜重跑零动作（幂等）" if noop else "")]
    if sp.exists():
        with sp.open("a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return sp
    head = [f"# _resolved/ 清理汇总清单 · DS-DEV-347（{st['at']}）", "",
            "> 派单 §二：清理后留一份清单，记录各任务号 before/after 数量。",
            "> 幂等约定：首跑建表+全量块；重跑仅追加运行块，首跑证据不覆盖。", "",
            "## 运行记录", ""]
    table = ["", "## 各任务号 before→after", "",
             "| 任务号 | before | after |", "|---|---|---|"]
    table += [f"| {tid} | {b} | {a} |"
              for tid, (b, a) in sorted(st["per_tid"].items())]
    tail = ["", f"不删登记（others）：{', '.join(st['others']) or '无'}；"
            f"子目录（不动）：{', '.join(st['dirs']) or '无'}。", ""]
    sp.write_text("\n".join(head + lines + table + tail), encoding="utf-8")
    return sp


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="DS-DEV-347：_resolved/ 存量合并（幂等，只动归档目录）")
    ap.add_argument("--dry-run", action="store_true", help="只列计划，不落盘")
    ap.add_argument("--dir", default=None,
                    help="_resolved 目录（默认实仓 orchestrator/v1/state/hold/_resolved）")
    ap.add_argument("--no-summary", action="store_true",
                    help="不写汇总清单（测试/预演用）")
    args = ap.parse_args(argv)
    resolved = Path(args.dir) if args.dir else DEFAULT_DIR
    if not resolved.is_dir():
        print(f"ERROR: 目录不存在：{resolved}", file=sys.stderr)
        return 2
    st = run(resolved, dry_run=args.dry_run)
    if not args.dry_run and not args.no_summary:
        sp = write_summary(resolved, st)
        print(f"SUMMARY: {sp}")
    print(f"[{'DRY' if st['dry_run'] else 'RUN'}] {resolved.name}: "
          f"before={st['before']} after={st['after']} tids={st['tids']} "
          f"deleted={len(st['deleted'])} renamed={len(st['renamed'])} "
          f"others={len(st['others'])} dirs={len(st['dirs'])}")
    if st["others"] or st["dirs"]:
        print(f"  登记不删 others={st['others']} dirs={st['dirs']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
