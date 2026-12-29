#!/usr/bin/env python3
"""scripts/worktree_policy.py —— worktree 治理统一规范（DS-DEV-730）

唯一合法位置：`<repo>/.worktrees/<单号>`；禁止建在 `data/`、项目同级目录与 `/tmp`
长期滞留（`/tmp` 仅限一次性取证，用后即删）；结案即 `git worktree remove` + prune。

子命令：
  plan --tid <单号>
      输出唯一合法路径 `.worktrees/<单号>`；拒绝空单号 / 纯序号 / 不含单号格式。
  audit
      机出 `git worktree list --porcelain` 全量清单并逐件标注：
      是否合规路径 / 是否含单号 / 是否在 data/ / 是否项目同级 / 是否 /tmp 滞留
      （附存活天数与 mtime）/ 脏行数 / HEAD / 违规原因。`--json` 输出机器可读 JSON。
  remove --path <路径> --tid <单号> --confirmed [--confirm-file <JSON>] [--force]
      仅允许对确认清单（JSON manifest）里的路径执行；拒绝删主仓、拒绝删不在清单
      内的路径；脏 worktree 必须先在清单中登记完整归档证据（status.txt/diff.patch/
      head.txt）且带 --force 才允许删除；删除后自动 `git worktree prune`，输出
      before/after 清单差。
  check-close --tid <单号>
      结案评审核查：存在对应 worktree（`.worktrees/<单号>` 或违规位置）→ 打印点名
      `git worktree remove` + `git worktree prune` 指令并 rc=1；已清理 → PASS rc=0。

安全：本脚本只操作 git worktree 登记；不写业务库、不碰 data/ 文件内容。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_REPO = Path(__file__).resolve().parent.parent

# 单号格式：DS-DEV-730 / SL-DE-154 / DS-QA-364 / DA-SYS-05 等
TID_PATTERN = r"[A-Z][A-Z0-9]*-[A-Z][A-Z0-9]*-\d+"
TID_RE = re.compile(rf"^{TID_PATTERN}$")
_DOTTED_TID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{2,}-[A-Za-z]{2,}-\d+)(?![A-Za-z0-9])")
_FLAT_TID_RE = re.compile(r"(?<![A-Za-z0-9])(DS|SL|DA)-?(DEV|DE|QA|AR|SYS|PM)-?(\d+)(?![A-Za-z0-9])", re.I)

_ARCHIVE_REQUIRED = ("status.txt", "diff.patch", "head.txt")


def _is_valid_tid(tid: str | None) -> bool:
    return bool(tid and TID_RE.fullmatch(tid.strip()))


def _git(repo: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _worktree_entries(repo: Path) -> list[dict]:
    proc = _git(repo, "worktree", "list", "--porcelain")
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "git worktree list 失败").strip())
    entries: list[dict] = []
    cur: dict = {}
    for line in proc.stdout.splitlines():
        if line.strip() == "":
            if cur:
                entries.append(cur)
                cur = {}
            continue
        key, _, val = line.partition(" ")
        if key == "worktree":
            cur["path"] = val.strip()
        elif key == "HEAD":
            cur["head"] = val.strip()
        elif key == "branch":
            cur["branch"] = val.strip()
        elif key in ("detached", "bare", "locked"):
            cur[key] = True
        elif key == "prunable":
            cur["prunable"] = val.strip() or "prunable"
        else:
            cur.setdefault("extra", {})[key] = val
    if cur:
        entries.append(cur)
    return entries


def _tid_hint(path: Path) -> str | None:
    name = path.name
    m = _DOTTED_TID_RE.search(name)
    if m:
        return m.group(1).upper()
    m = _FLAT_TID_RE.search(name)
    if m:
        return f"{m.group(1).upper()}-{m.group(2).upper()}-{m.group(3)}"
    return None


def _dirty_lines(path: Path) -> list[str]:
    if not path.is_dir():
        return []
    proc = _git(path, "status", "--porcelain")
    if proc.returncode != 0:
        return []
    return [ln for ln in proc.stdout.splitlines() if ln.strip()]


def _classify(repo: Path, path: Path) -> dict:
    repo_r = repo.resolve()
    rp = path.resolve(strict=False)
    in_data = rp == (repo_r / "data") or str(rp).startswith(str(repo_r / "data") + os.sep)
    sibling = rp.parent == repo_r.parent
    under_repo = rp == repo_r or str(rp).startswith(str(repo_r) + os.sep)
    tmp_root = Path("/tmp").resolve()
    in_tmp = (rp == tmp_root or str(rp).startswith(str(tmp_root) + os.sep)) and not under_repo
    # 允许 .worktrees/<单号> 与既有约定 .worktrees/<单号>.<attempt>
    compliant = (
        rp.parent == (repo_r / ".worktrees").resolve()
        and bool(re.fullmatch(rf"{TID_PATTERN}(?:\.\d+)?", rp.name))
    )
    hint = _tid_hint(rp)
    return {
        "resolved": str(rp),
        "compliant": compliant,
        "contains_tid": hint is not None,
        "tid_hint": hint,
        "in_data": in_data,
        "sibling": sibling,
        "in_tmp": in_tmp,
        "under_repo": under_repo,
    }


def audit(repo: Path) -> dict:
    repo = Path(repo).resolve()
    entries = _worktree_entries(repo)
    items = []
    for e in entries:
        raw_path = e.get("path", "")
        p = Path(raw_path)
        rp = p.resolve(strict=False)
        cls = _classify(repo, p)
        exists = p.is_dir()
        head = e.get("head", "")
        branch = e.get("branch")
        detached = bool(e.get("detached"))
        prunable = e.get("prunable")
        st_mtime = None
        age_days = None
        if exists:
            try:
                st = p.stat()
                st_mtime = int(st.st_mtime)
                age_days = round(max(0.0, (time.time() - st.st_mtime) / 86400.0), 2)
            except OSError:
                pass
        dirty = _dirty_lines(p) if exists else []
        dirty_count = len(dirty) if exists else -1
        is_main = rp == repo
        violations: list[str] = []
        if not is_main:
            if not cls["compliant"]:
                violations.append("non_compliant_path")
            if not cls["contains_tid"]:
                violations.append("missing_ticket_number")
            if cls["in_data"]:
                violations.append("under_data")
            if cls["sibling"]:
                violations.append("project_sibling")
            if cls["in_tmp"]:
                violations.append("tmp_lingering")
            if prunable:
                violations.append("prunable")
            if not exists:
                violations.append("missing_dir")
        items.append({
            "path": raw_path,
            "resolved_path": str(rp),
            "is_main": is_main,
            "head": head,
            "branch": branch,
            "detached": detached,
            "prunable": prunable,
            "exists": exists,
            "compliant": cls["compliant"],
            "contains_tid": cls["contains_tid"],
            "tid_hint": cls["tid_hint"],
            "in_data": cls["in_data"],
            "sibling": cls["sibling"],
            "in_tmp": cls["in_tmp"],
            "age_days": age_days,
            "mtime": st_mtime,
            "dirty_count": dirty_count,
            "dirty_files": dirty[:20],
            "violations": violations,
        })
    non_main = [i for i in items if not i["is_main"]]
    return {
        "repo": str(repo),
        "total": len(items),
        "main_count": sum(1 for i in items if i["is_main"]),
        "non_main_count": len(non_main),
        "compliant_count": sum(1 for i in non_main if i["compliant"]),
        "violation_count": sum(1 for i in non_main if i["violations"]),
        "entries": items,
    }


def _print_audit_text(data: dict) -> None:
    print("=== worktree audit ===")
    print(f"repo={data['repo']}")
    print(f"total={data['total']} main={data['main_count']} "
          f"non_main={data['non_main_count']} compliant={data['compliant_count']} "
          f"violations={data['violation_count']}")
    for i, it in enumerate(data["entries"], 1):
        kind = "MAIN" if it["is_main"] else ("OK" if not it["violations"] else "VIOLATION")
        viol = ",".join(it["violations"]) or "-"
        age = f"{it['age_days']}d" if it["age_days"] is not None else "N/A"
        print(
            f"[{i}] {it['path']} | kind={kind} | compliant={it['compliant']} | "
            f"tid={it['tid_hint'] or '-'} | data={it['in_data']} | "
            f"sibling={it['sibling']} | tmp={it['in_tmp']} | age={age} | "
            f"mtime={it['mtime']} | dirty={it['dirty_count']} | "
            f"head={it['head'][:12] or '-'} | violations={viol}"
        )


def _resolve_input_path(repo: Path, raw: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        p = repo / p
    return p.resolve(strict=False)


def _load_manifest(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("确认清单格式非法：需要 JSON 对象且含 items 列表")
    return data


def _find_default_manifest(repo: Path, tid: str) -> Path | None:
    base = repo / "虚拟团队" / "流转" / "_queue" / "outbox"
    if not base.is_dir():
        return None
    hits = sorted(
        (p for p in base.glob(f"{tid}*/evidence/worktree-removal-confirmed.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return hits[0] if hits else None


def _archive_dir_for(repo: Path, item: dict) -> Path | None:
    raw = item.get("archive_dir") or item.get("archive")
    if not raw:
        return None
    p = Path(str(raw))
    if not p.is_absolute():
        p = repo / p
    return p.resolve(strict=False)


def remove_worktree(repo: Path, target_raw: str, tid: str, *,
                    confirmed: bool, confirm_file: Path | None = None,
                    force: bool = False) -> tuple[int, list[str]]:
    repo = Path(repo).resolve()
    out: list[str] = []
    if not _is_valid_tid(tid):
        return 2, [f"[remove] 拒绝：非法单号 {tid!r}（需形如 DS-DEV-730）"]
    if not confirmed:
        return 2, ["[remove] 拒绝：缺 --confirmed（未确认清单不得删除）"]
    manifest_path = confirm_file.resolve(strict=False) if confirm_file else _find_default_manifest(repo, tid)
    if manifest_path is None or not manifest_path.is_file():
        return 2, ["[remove] 拒绝：未找到 PM 确认清单（--confirm-file 或 outbox/<单号>*/evidence/worktree-removal-confirmed.json）"]
    try:
        manifest = _load_manifest(manifest_path)
    except Exception as exc:  # noqa: BLE001
        return 2, [f"[remove] 拒绝：确认清单不可读/非法：{exc}"]
    m_tid = manifest.get("tid")
    if m_tid and m_tid != tid:
        return 2, [f"[remove] 拒绝：确认清单 tid={m_tid!r} 与 --tid={tid!r} 不一致"]

    target = _resolve_input_path(repo, target_raw)
    main = repo.resolve()
    if target == main:
        return 2, [f"[remove] 拒绝：不得删除主仓 {main}"]
    if target == (repo / ".worktrees").resolve() or target == repo:
        return 2, [f"[remove] 拒绝：不得删除仓库根/工作树根目录 {target}"]

    item = None
    for it in manifest["items"]:
        if not isinstance(it, dict) or not it.get("path"):
            continue
        if _resolve_input_path(repo, str(it["path"])) == target:
            item = it
            break
    if item is None:
        return 2, [f"[remove] 拒绝：{target} 不在确认清单 {manifest_path} 内"]

    # 保留件/他单标准位置硬守卫：.worktrees/<他单号> 不允许被本单号删除
    wt_root = (repo / ".worktrees").resolve()
    if target.parent == wt_root:
        hint = _tid_hint(target)
        if hint and hint != tid:
            return 2, [f"[remove] 拒绝：{target} 属于 {hint}（保留件/他单 worktree），不得以 {tid} 删除"]

    entries = _worktree_entries(repo)
    entry = next((e for e in entries if Path(e.get("path", "")).resolve(strict=False) == target), None)
    if entry is None:
        return 2, [f"[remove] 拒绝：{target} 不在当前 git worktree 登记清单内"]
    if not target.is_dir():
        return 2, [f"[remove] 拒绝：{target} 目录不存在（先 clean/prune）"]

    dirty = _dirty_lines(target)
    if dirty:
        if not force:
            return 2, [
                f"[remove] 拒绝：脏 worktree（{len(dirty)} 行）需先归档 diff 并经 PM 确认后带 --force 删除"
            ]
        ad = _archive_dir_for(repo, item)
        if ad is None or not ad.is_dir():
            return 2, [
                f"[remove] 拒绝：脏 worktree 未归档（确认清单缺 archive_dir 或目录不存在）：{target}"
            ]
        missing = [f for f in _ARCHIVE_REQUIRED if not (ad / f).is_file()]
        if missing:
            return 2, [
                f"[remove] 拒绝：脏 worktree 归档证据不完整（缺 {', '.join(missing)}）：{ad}"
            ]
        out.append(f"[remove] 已核归档证据：{ad}（{', '.join(_ARCHIVE_REQUIRED)}）")

    before = _worktree_entries(repo)
    out.append(f"[remove] before={len(before)} worktrees")
    cmd = ["worktree", "remove"]
    if force:
        cmd.append("--force")
    cmd.extend(["--", str(target)])
    proc = _git(repo, *cmd)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        return 1, out + [f"[remove] git worktree remove 失败 rc={proc.returncode}: {err}"]
    out.append(f"[remove] git worktree remove {'--force ' if force else ''}{target} -> rc=0")
    prune = _git(repo, "worktree", "prune")
    if prune.returncode != 0:
        err = (prune.stderr or prune.stdout or "").strip()
        return 1, out + [f"[remove] git worktree prune 失败 rc={prune.returncode}: {err}"]
    out.append("[remove] git worktree prune -> rc=0")
    after = _worktree_entries(repo)
    before_paths = [e.get("path", "") for e in before]
    after_paths = [e.get("path", "") for e in after]
    removed = [p for p in before_paths if p not in after_paths]
    added = [p for p in after_paths if p not in before_paths]
    out.append(f"[remove] after={len(after)} worktrees；差集：removed={removed} added={added}")
    out.append("[remove] after list:")
    for e in after:
        out.append(f"  - {e.get('path', '')} {e.get('head', '')[:12]}")
    if target.exists():
        out.append(f"[remove] 警告：目录仍存在（git worktree remove 未清空）：{target}")
    return 0, out


def _path_matches_tid(path_text: str, tid: str) -> bool:
    """按 worktree 目录名匹配单号：全单号 / 扁平单号 / 单号数字段（如 wt729base）。"""
    name = Path(path_text).name.lower()
    tid_l = tid.lower()
    if re.search(rf"(?<![a-z0-9]){re.escape(tid_l)}(?![a-z0-9])", name):
        return True
    flat = tid.replace("-", "").replace("_", "").lower()
    if re.search(rf"(?<![a-z0-9]){re.escape(flat)}(?![0-9])", name):
        return True
    m = re.search(r"(\d+)$", tid)
    if m and re.search(rf"(?<![0-9]){re.escape(m.group(1))}(?![0-9])", name):
        return True
    return False


def find_matching_worktrees(repo: Path, tid: str) -> list[dict]:
    repo = Path(repo).resolve()
    hits = []
    seen = set()
    for e in _worktree_entries(repo):
        raw = e.get("path", "")
        # 主仓永不视为某单号的待清理 worktree（即使仓库目录名碰巧含数字）
        if not raw or Path(raw).resolve(strict=False) == repo:
            continue
        if _path_matches_tid(raw, tid):
            rp = str(Path(raw).resolve(strict=False))
            if rp not in seen:
                seen.add(rp)
                hits.append({"path": raw, "resolved": rp, **{k: v for k, v in e.items() if k != "path"}})
    # 标准位置目录存在但未登记的情况也阻断
    standard = (repo / ".worktrees" / tid)
    if standard.exists() and str(standard.resolve(strict=False)) not in seen:
        hits.append({"path": str(standard), "resolved": str(standard.resolve(strict=False)),
                     "unregistered": True})
    return hits


def check_close(repo: Path, tid: str) -> tuple[bool, list[str]]:
    repo = Path(repo).resolve()
    if not _is_valid_tid(tid):
        return False, [f"[worktree-check] FAIL：非法单号 {tid!r}（需形如 DS-DEV-730）"]
    hits = find_matching_worktrees(repo, tid)
    if not hits:
        return True, [f"[worktree-check] PASS：{tid} 无对应 worktree 登记（已清理）"]
    lines = [f"[worktree-check] FAIL：{tid} 仍存在 {len(hits)} 个对应 worktree（阻断结案评审）："]
    for h in hits:
        path = h["path"]
        extra = []
        if h.get("prunable"):
            extra.append("prunable")
        if h.get("unregistered"):
            extra.append("未登记目录")
        dirty = 0
        if Path(path).is_dir():
            dirty = len(_dirty_lines(Path(path)))
            if dirty:
                extra.append(f"dirty={dirty}")
        lines.append(f"  - {path}" + (f"（{', '.join(extra)}）" if extra else ""))
        force = "--force " if dirty else ""
        lines.append(f"    git worktree remove {force}{path}")
    lines.append("    git worktree prune")
    lines.append("请先执行上述点名清理指令，再重跑结案评审。")
    return False, lines


def cmd_plan(args) -> int:
    tid = (args.tid or "").strip()
    if not _is_valid_tid(tid):
        print(
            f"❌ plan: 非法单号 {tid!r}：必须形如 DS-DEV-730（含字母前缀与数字单号，"
            "拒绝空单号/纯序号/不匹配单号）",
            file=sys.stderr,
        )
        return 2
    print(f".worktrees/{tid}")
    return 0


def cmd_audit(args) -> int:
    repo = Path(args.repo_root).resolve()
    try:
        data = audit(repo)
    except Exception as exc:  # noqa: BLE001
        print(f"❌ audit 失败：{exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print_audit_text(data)
    return 0


def cmd_remove(args) -> int:
    repo = Path(args.repo_root).resolve()
    confirm = Path(args.confirm_file) if args.confirm_file else None
    rc, lines = remove_worktree(
        repo, args.path, args.tid, confirmed=bool(args.confirmed),
        confirm_file=confirm, force=bool(args.force),
    )
    for ln in lines:
        print(ln)
    return rc


def cmd_check_close(args) -> int:
    repo = Path(args.repo_root).resolve()
    ok, lines = check_close(repo, (args.tid or "").strip())
    for ln in lines:
        print(ln)
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="DS-DEV-730 worktree 治理规范工具")
    ap.add_argument("--repo-root", default=str(DEFAULT_REPO),
                    help="仓库根（默认脚本所在仓库）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan", help="输出唯一合法路径 .worktrees/<单号>")
    p_plan.add_argument("--tid", required=True)
    p_plan.set_defaults(func=cmd_plan)

    p_audit = sub.add_parser("audit", help="审计当前全部 worktree 并标注违规")
    p_audit.add_argument("--json", action="store_true", help="机器可读 JSON")
    p_audit.set_defaults(func=cmd_audit)

    p_rm = sub.add_parser("remove", help="仅按 PM 确认清单删除 worktree 并 prune")
    p_rm.add_argument("--path", required=True)
    p_rm.add_argument("--tid", required=True)
    p_rm.add_argument("--confirmed", action="store_true", help="确认已按 PM 确认清单执行")
    p_rm.add_argument("--confirm-file", default=None, help="确认清单 JSON 路径")
    p_rm.add_argument("--force", action="store_true", help="脏 worktree 已归档且 PM 确认时使用")
    p_rm.set_defaults(func=cmd_remove)

    p_cc = sub.add_parser("check-close", help="结案评审核查对应 worktree 是否已清理")
    p_cc.add_argument("--tid", required=True)
    p_cc.set_defaults(func=cmd_check_close)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
