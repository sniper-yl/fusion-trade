#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""历史备份保留策略 · 每周清理机制（顾问规格-历史备份保留策略-MUSE.md 第 4 条）。

流程：清单 → PM 确认 → 删除 → 台账（规格第 4 条）。

判定口径（规格第 1 条，唯一源=本文件头部，改口径先改规格）：
  1. 未结案单备份：全留，不删；
  2. 结案单备份：保留 7 天回滚窗口（--keep-days，默认 7），超期才进入候选；
  3. 同任务多份 attempt 备份：结案超期即整单进入候选（不按「每单留最后一份」剔除，
     否则超期单备份会因「唯一一份」被永久保护，与第 2 条冲突）；
  4. 引用保护只作用于**在办单**：候选被 `虚拟团队/流转/` 中属于「已派发/执行中/待复核」
     任务的派单或交付件引用时跳过（防误删在案件）；被结案单交付件引用仅注记，
     不阻断删除（否则结案单备份永远不会到期）。
  5. 红线永不进清理范围：store_str_minute_history.db（82G 分钟线）、
     fusiontrader.db 主库、store_sys_realtime.db 实时库，及 data/ 下直接存放的 `.db`。

磁盘监控（用户指令）：可用低于 150G 预警（WARN）、低于 100G 急报（CRIT）。
定时备份（2026-12-31 防爆盘规格）：backup_*/replica_*/freshness_* 带时间戳的整库副本
（含各任务子目录）由 scripts/backup_guard.py cleanup 统一清理（每类只留最新 1 份、
超 7 天删，默认 dry-run）；本脚本 --list 时附带打印其 dry-run 摘要，不在此删除。
无时间戳的任务单备份仍按上面 1-5 条走本脚本。磁盘监控见 scripts/disk_watch.py。

安全默认：dry-run 只产清单，不删任何文件。删除须 `--apply --confirm <确认串> --round <回合号>`，
确认串须与 `--confirm-token` 一致、回合号必填、且要求清单内候选非空，杜绝裸 `--apply` 误删。
apply 前会重跑一次判定，只删「此刻仍是结案超期且无在办引用」的项。

用法：
  python3 scripts/weekly_backup_cleanup.py --list              # 只产清单 + 磁盘监控，不删
  python3 scripts/weekly_backup_cleanup.py --list --days 7     # 指定回滚窗口天数
  python3 scripts/weekly_backup_cleanup.py --apply --confirm <TOKEN> --confirm-token <TOKEN> --round PM-1714
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _net_guard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FLOW = ROOT / "虚拟团队" / "流转"
LEDGER = ROOT / "虚拟团队" / "05-台账.md"
INDEX = FLOW / "00-任务闭环索引.md"
REPO = ROOT
GUARD_LOG = DATA / "guard_alerts.log"

# 备份件须以 backup_ 开头：纯 dsde/slde/de 前缀目录是工作副本（AGENTS 硬规矩6），保守保留
BACKUP_ENTRY_PREFIX = "backup_"

# 红线主库文件名：永不清理
REDLINE_NAMES = {
    "store_str_minute_history.db",   # 82G 分钟线，全球一份
    "store_sys_realtime.db",         # 实时库
    "fusiontrader.db",               # 主库
}

# 磁盘阈值（用户指令），GB
WARN_FREE_GB = 150.0
CRIT_FREE_GB = 100.0


# ── 任务状态读取（唯一权威=任务表状态列，受控六词）────────────────────────

def load_task_status() -> dict[str, str]:
    """解析任务闭环索引里的任务表行 → {任务号: 状态词}。状态只认受控六词。

    不按标题区间切分：索引里「索引变更流水」段落历史上被插在策略线任务表中间，
    按 section 切会漏掉其后的半张表（SL-DE-143/145 因此被误判「索引无该单」）。
    改为逐行判定：行号是数字、任务列含 DS-/SL- 单号、状态列是受控词。变更流水行
    （`2026-12-01 | #5001 | 已派发→已交付（待 R11） | ...`）第三列非受控词，天然排除。
    """
    valid = {"已派发", "执行中", "待复核", "复核通过", "结案", "暂缓", "作废"}
    out: dict[str, str] = {}
    if not INDEX.is_file():
        return out
    for ln in INDEX.read_text(encoding="utf-8").splitlines():
        if not ln.startswith("|"):
            continue
        cols = [c.strip().strip("*") for c in ln.strip().strip("|").split("|", 3)]
        if len(cols) < 4 or not re.fullmatch(r"\d+(?:-\d+)?", cols[0]):
            continue
        if cols[2] not in valid:
            continue
        for tok in re_find_tokens(cols[1]):
            out.setdefault(tok, cols[2])
    return out


def re_find_tokens(text: str) -> list[str]:
    """从一行任务描述里提取 DS-/SL- 开头的任务号。"""
    return re.findall(r"\b((?:DS|SL)-(?:DE|DEV|QA|AR|SYS)-\d{1,4})\b", text or "")


def citing_files(name: str) -> list[str]:
    """候选名在 `虚拟团队/流转/` 里的引用文件（文件名或正文命中）。"""
    hits: list[str] = []
    if not FLOW.is_dir():
        return hits
    for p in FLOW.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in (".md", ".txt", ".csv", ".json"):
            continue
        if p.name.startswith("备份清理清单-"):   # 本工具自己产出的清单不算引用
            continue
        try:
            if name in p.name or name in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(str(p.relative_to(REPO)))
        except OSError:
            continue
    return hits


def cited_by_open_task(name: str, status: dict[str, str]) -> list[str]:
    """候选被「在办单」流转件引用时返回这些文件；结案/复核通过单的历史引用不算。"""
    hits: list[str] = []
    for rel in citing_files(name):
        m = re.search(r"((?:DS|SL)-(?:DE|DEV|QA|AR|SYS)-\d{1,4})", Path(rel).name)
        if m and status.get(m.group(1)) not in ("结案", "复核通过"):
            hits.append(rel)
    return hits


# ── 任务号归一：从备份文件/目录名反推所属单号 ────────────────────────────

def infer_task_ids(name: str) -> list[str]:
    """备份名/目录名 → 候选任务号。如 dsde218→DS-DE-218、slde152→SL-DE-152。"""
    base = name
    m = re.search(r"(dsde|slde)(?:[a-z]*?)\d{2,4}", base, re.IGNORECASE)
    if not m:
        return []
    frag = m.group(1).lower()
    if frag.startswith("dsde"):
        family = "DE"
        line = "DS"
    elif frag.startswith("slde"):
        family = "DE"
        line = "SL"
    else:
        return []
    num = re.search(r"(dsde|slde)[a-z]*?(\d{2,4})", base, re.IGNORECASE)
    if not num:
        return []
    return [f"{line}-{family}-{int(num.group(2))}"]


# ── 磁盘监控 ────────────────────────────────────────────────────────────

def disk_monitor() -> dict:
    """返回挂载点可用空间 + 预警/急报结论，并按阈值落告警日志。"""
    try:
        out = subprocess.check_output(["df", "-BG", str(DATA)], text=True).splitlines()
        row = out[-1]
        parts = row.split()
        avail_str = parts[3]  # 第4列：可用
        avail_gb = float(avail_str.rstrip("G"))
    except (subprocess.CalledProcessError, ValueError, IndexError):
        return {"avail_gb": None, "level": "UNKNOWN", "msg": "磁盘读取失败"}
    level = "OK"
    if avail_gb < CRIT_FREE_GB:
        level = "CRIT"
    elif avail_gb < WARN_FREE_GB:
        level = "WARN"
    note = f"备份清理磁盘监控：可用 {avail_gb:.1f}G（阈值 WARN<{WARN_FREE_GB:.0f}G / CRIT<{CRIT_FREE_GB:.0f}G）→ {level}"
    if level in ("WARN", "CRIT"):
        sev = "CRIT" if level == "CRIT" else "WARN"
        _net_guard.alert(sev, note)
    return {"avail_gb": avail_gb, "level": level, "msg": note}


# ── 候选收集 ────────────────────────────────────────────────────────────

def dir_size(d: Path) -> int:
    """目录递归总字节数（与 du --bytes 同口径；不跟随符号链接）。"""
    total = 0
    for p in d.rglob("*"):
        try:
            if p.is_file() and not p.is_symlink():
                total += p.stat().st_size
        except OSError:
            continue
    return total


def newest_content_mtime(d: Path) -> float | None:
    """目录备份的内容最新 mtime（目录 mtime 会被追加文件污染，用内容文件判定）。"""
    best = None
    for p in d.rglob("*"):
        if p.is_file() and not p.is_symlink():
            try:
                t = p.stat().st_mtime
            except OSError:
                continue
            if best is None or t > best:
                best = t
    return best


def collect_candidates(keep_days: int, status: dict) -> tuple[list[dict], list[dict]]:
    """扫描 data/ → (保留清单, 候选删除清单)。dry-run 只产候选，不删。"""
    now = dt.datetime.now().timestamp()
    keep: list[dict] = []
    cand: list[dict] = []
    if not DATA.is_dir():
        return keep, cand
    for entry in DATA.iterdir():
        name = entry.name
        if entry.is_symlink():
            continue
        # 红线主库直接存放的 .db 一律跳过
        if entry.is_file() and name in REDLINE_NAMES:
            continue
        # 工作副本（纯 dsde/slde/de 前缀，非 backup_）：AGENTS 硬规矩6，保守保留，不进清理候选
        if not name.lower().startswith(BACKUP_ENTRY_PREFIX):
            continue
        try:
            st = entry.stat()
            mtime = st.st_mtime
        except OSError:
            continue
        # 目录备份：目录 mtime 会被内容追加污染，以内容文件最新 mtime 为准；
        # 大小也必须递归累加，否则清单里 7.6G 的目录只报 4096 字节（du 口径）
        if entry.is_dir():
            mtime = newest_content_mtime(entry)
            if mtime is None:
                keep.append({"name": name, "size": 0, "task": "", "reason": "空备份目录，保守保留"})
                continue
            size = dir_size(entry)
        else:
            size = st.st_size
        # 归属任务号
        tids = infer_task_ids(name)
        owner_status = status.get(tids[0]) if tids else None
        keep_reason = ""
        if not tids:
            keep_reason = "任务号无法识别"
        elif owner_status is None:
            keep_reason = "索引无该单（保守保留）"
        elif owner_status != "结案":
            keep_reason = f"任务未结案（{owner_status}）全留"
        elif (now - mtime) < keep_days * 86400:
            keep_reason = f"结案未满 {keep_days} 天回滚窗口"
        if keep_reason:
            keep.append({"name": name, "size": size, "task": tids[0] if tids else "",
                         "reason": keep_reason})
            continue
        # 结案且超期 → 候选；只有被在办单引用才拦下（结案单历史引用仅注记）
        cited = cited_by_open_task(name, status)
        if cited:
            keep.append({"name": name, "size": size, "task": tids[0],
                         "reason": "在办单引用跳过：" + "、".join(cited)})
            continue
        cand.append({"name": name, "size": size, "task": tids[0],
                     "mtime": dt.datetime.fromtimestamp(mtime).isoformat(sep=" ", timespec="seconds"),
                     "age_days": round((now - mtime) / 86400, 1),
                     "cited": citing_files(name)})
    # 不按「每单留最后一份」剔除：结案超期即整单进候选（否则唯一一份会被永久保护）
    return keep, cand


# ── 清单产物 ────────────────────────────────────────────────────────────

def write_manifest(candidates: list[dict], keep: list[dict], disk: dict, date_str: str,
                   suffix: str = "") -> Path:
    stem = f"备份清理清单-{date_str}{suffix}"
    lines = [
        f"{stem}.txt",
        f"# 生成：{dt.datetime.now():%Y-%m-%d %H:%M:%S}  规格第4条：清单→PM确认→删除→台账",
        f"# 磁盘：{disk['msg']}",
        f"# 保留项数 {len(keep)}；候选删除项数 {len(candidates)}（结案且超期即入候选，无按单剔除）",
        "",
        "候选删除清单（待 PM 确认，--apply 才执行）",
        "size\ttask\tmtime\tage_days\tname\t引用注记",
    ]
    for c in sorted(candidates, key=lambda x: (x["task"], x["mtime"])):
        cited = "、".join(c.get("cited") or []) or "-"
        lines.append(f"{c['size']}\t{c['task']}\t{c['mtime']}\t{c['age_days']}\t{c['name']}\t{cited}")
    lines += ["", "保留清单（不删）", "size\ttask\treason\tname"]
    for k in sorted(keep, key=lambda x: x["name"]):
        lines.append(f"{k['size']}\t{k['task']}\t{k['reason']}\t{k['name']}")
    manifest = FLOW / f"{stem}.txt"
    # 执行前清单不可覆盖：已存在且带候选时，另存 -已执行 副本再写，保留审计链
    if suffix == "" and manifest.exists() and candidates:
        old = manifest.read_text(encoding="utf-8", errors="ignore")
        if "候选删除清单" in old and not old.startswith(f"{stem}-已执行"):
            archive = FLOW / f"{stem}-已执行.txt"
            if not archive.exists():
                archive.write_text(old, encoding="utf-8")
    # 当日清单已含执行结果时不再覆盖（保留删除前快照与执行证据）
    if suffix == "" and manifest.exists() and not candidates:
        old = manifest.read_text(encoding="utf-8", errors="ignore")
        if "执行结果（" in old:
            return manifest
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest


def record_execution(manifest: Path, candidates: list[dict], removed: int, round_id: str) -> None:
    """在清单尾部追加执行结果，形成「清单→确认→删除」闭环证据。"""
    freed = sum(c["size"] for c in candidates) / 1e9
    block = [
        "",
        f"执行结果（{round_id}）",
        f"- 执行时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- 确认方式：--apply --confirm/--confirm-token 一致 + --round {round_id}",
        f"- 实删 {removed} 项 / 释放 {freed:.2f}G",
        "- 明细：" + "、".join(f"`{c['name']}`" for c in candidates),
    ]
    with manifest.open("a", encoding="utf-8") as f:
        f.write("\n".join(block) + "\n")


def apply_delete(candidates: list[dict], date_str: str) -> int:
    """确认后删除。返回成功删除数；删失败即报错，不静默。"""
    removed = 0
    for c in candidates:
        p = DATA / c["name"]
        if p.name in REDLINE_NAMES:
            _net_guard.alert("CRIT", f"备份清理拒绝删除红线库：{p.name}")
            raise SystemExit(f"红线库拒删：{p.name}")
        try:
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            removed += 1
        except OSError as e:
            _net_guard.alert("CRIT", f"备份清理删除失败：{c['name']}：{e}")
            raise
    return removed


def append_ledger(candidates: list[dict], date_str: str, removed: int, round_id: str) -> None:
    """删除后台账登记（规格第 4 条留痕，格式对齐台账既有 PM 回合）。"""
    freed = sum(c["size"] for c in candidates) / 1e9
    body = [
        f"\n## 回合 {round_id} · {dt.date.today():%Y-%m-%d} · 历史备份每周清理（规格第 4 条）· 删除 {removed} 项 / 释放 {freed:.2f}G\n",
        "",
        "- 依据《顾问规格-历史备份保留策略-MUSE.md》第 4 条执行「清单 → PM 确认 → 删除 → 台账」；"
        "清单件 `虚拟团队/流转/备份清理清单-" + date_str + ".txt`。",
        "- 删除明细：",
    ]
    for c in candidates:
        body.append(f"  - `{c['name']}`（{c['task']}，mtime {c['mtime']}，"
                    f"{c['age_days']} 天，{round(c['size']/1e9, 2)}G）")
    body += [
        "- 判定口径：未结案全留；结案保留 7 天回滚窗口；结案超期即入候选；被在办单流转件引用的跳过；"
        "红线三库与工作副本不在扫描范围。",
        "- 红线三库（`store_str_minute_history.db` / `fusiontrader.db` / `store_sys_realtime.db`）未进清理范围。",
        f"\n*PM（本会话） · {dt.date.today():%Y-%m-%d} · {round_id} · 备份每周清理自动留痕*\n",
    ]
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write("\n".join(body))


def main() -> int:
    ap = argparse.ArgumentParser(description="历史备份保留策略·每周清理（规格第4条）")
    ap.add_argument("--list", action="store_true", help="只产清单 + 磁盘监控，不删（默认行为）")
    ap.add_argument("--apply", action="store_true", help="执行删除（须配合 --confirm/--confirm-token）")
    ap.add_argument("--confirm", default="", help="确认串（须与 --confirm-token 一致）")
    ap.add_argument("--confirm-token", default="", help="确认令牌（须与 --confirm 一致）")
    ap.add_argument("--days", type=int, default=7, help="结案回滚窗口天数（默认 7）")
    ap.add_argument("--round", default="", help="台账回合号（apply 必填，如 PM-1714）")
    args = ap.parse_args()

    status = load_task_status()
    keep, cand = collect_candidates(args.days, status)
    disk = disk_monitor()
    date_str = dt.date.today().strftime("%Y%m%d")
    manifest = write_manifest(cand, keep, disk, date_str)

    print(f"[备份清理] 磁盘：{disk['msg']}")
    print(f"[备份清理] 保留 {len(keep)} 项 / 候选删除 {len(cand)} 项；清单 {manifest.relative_to(ROOT)}")
    for c in sorted(cand, key=lambda x: (x["task"], x["mtime"])):
        print(f"  候选删除：{c['name']}（{c['task']}，{c['age_days']}天，{round(c['size']/1e9,2)}G）")

    # 定时备份 dry-run 摘要（防爆盘规格：replica_*/freshness_*/backup_* 递归扫描，
    # 每类只留最新 1 份、超 7 天候选；此处只报不删，删除走 backup_guard cleanup --apply）
    try:
        import backup_guard
        plan = backup_guard.plan_cleanup(DATA)
        print(f"[定时备份] 保留 {len(plan['keep'])} 项 / 候选 {len(plan['candidates'])} 项"
              f"（约 {plan['candidate_gb']}G）/ 未分类跳过 {len(plan['skipped'])} 项；"
              f"明细：.venv/bin/python scripts/backup_guard.py cleanup")
    except Exception as e:  # noqa: BLE001 摘要失败不阻断既有清单流程
        print(f"[定时备份] 摘要失败（不影响上方清单）：{e}", file=sys.stderr)

    if not args.apply:
        print("[备份清理] 仅产清单，未删除。确认后用 --apply --confirm <TOKEN> --confirm-token <TOKEN> 执行。")
        return 0

    # apply 必须有强确认：确认串与令牌一致、候选非空、回合号已给
    if not args.confirm or args.confirm != args.confirm_token:
        print("[备份清理] 拒绝删除：--confirm 与 --confirm-token 必须一致且非空。", file=sys.stderr)
        return 2
    if not args.round:
        print("[备份清理] 拒绝删除：--apply 必须带 --round <台账回合号>（如 PM-1714）。", file=sys.stderr)
        return 2
    if not cand:
        print("[备份清理] 无候选，无需删除。", file=sys.stderr)
        return 0

    # apply 前二次判定：清单→确认之间状态可能变化，只删「此刻仍是结案超期且无在办引用」的
    _, fresh = collect_candidates(args.days, load_task_status())
    allowed = {c["name"] for c in fresh}
    cand = [c for c in cand if c["name"] in allowed]
    if not cand:
        print("[备份清理] 二次判定后无候选（状态已变），未删除。", file=sys.stderr)
        return 0

    removed = apply_delete(cand, date_str)
    append_ledger(cand, date_str, removed, args.round)
    record_execution(manifest, cand, removed, args.round)
    print(f"[备份清理] 已删除 {removed} 项并登记台账（{args.round}），清单 {manifest.name} 已追加执行结果。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
