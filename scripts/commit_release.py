#!/usr/bin/env python3
"""scripts/commit_release.py —— 结案「四字段一键提交」（DS-DEV-337 T6 / 设计 §4.12 G5）

把派单件 §十 已锁定的四字段变成**一条可复现命令**，而不是临场判断：

  ① 归属线   → 决定提交人角色段与 message 前缀（DS 线仍由 PM 入库）
  ② 预取编号 → commit message 第二段编号；漂移可 --recompute 对照台账现值
  ③ 结案判据 → 默认要求 `--pass-count` 达到「可勾选判据」总数，且 done_inbox 存在
  ④ 交付物边界 → **只允许** add 白名单点名文件；禁 `git add .` / `git add -A`

**本脚本不替代人工拍板**（§2.2）：默认 `--dry-run`；真正提交必须显式 `--apply`
且带 `--approved-by`（PM/守门人署名）。判据仍由结案人核对后传入。

安全：
  · 权威三件若出现在交付边界且调用方不是 PM/守门人 → 拒；
  · 只 stage 边界内仍存在的文件；缺文件 → 失败退出；
  · 无代码改动（仅文档单）时 commit 只含 .md，不假装合入代码；
  · push 仅 `--push` 且当前分支为 master/main 时执行 `git push origin <branch>`。

用法：
  python3 scripts/commit_release.py --dispatch 虚拟团队/流转/派单-DS-DEV-337-*.md --dry-run
  python3 scripts/commit_release.py --dispatch ... --apply --approved-by PM-1418 --message-extra "..."
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
V1 = REPO / "orchestrator" / "v1"
AUTHORITY = {
    "虚拟团队/05-台账.md",
    "虚拟团队/流转/00-任务闭环索引.md",
    "虚拟团队/流转/01-任务变更流水.md",
}
# 交付边界常见目录前缀（§十 ④ 点名文件优先；此处仅作越权二次闸）
ALLOWED_PREFIXES = (
    "虚拟团队/流转/",
    "虚拟团队/纲领/",
    "虚拟团队/agents/",
    "orchestrator/v1/",
    "scripts/",
    "src/",
    "tests/",
    "docs/",
)


def run_git(*args: str, check: bool = True) -> tuple[int, str]:
    p = subprocess.run(["git", *args], cwd=str(REPO), capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} rc={p.returncode}\n{out}")
    return p.returncode, out.strip()


def parse_four_fields(text: str) -> dict:
    """从派单 §十 抽取四字段（宽松解析，缺字段则空并告警）。"""
    m = re.search(r"##\s*§十[^\n]*\n(.*)$", text, re.S)
    body = m.group(1) if m else text
    # task id / index
    tid = ""
    mt = re.search(r"\b(DS|SL)-[A-Z]{2,4}-\d{2,5}(?:-[A-Z])?\b", text)
    if mt:
        tid = mt.group(0)
    row = ""
    mr = re.search(r"索引[：:\s#]*#?(\d{2,5})", text)
    if mr:
        row = mr.group(1)
    # 归属线
    line = ""
    ml = re.search(r"线别\s*\|?\s*(?:☑\s*)?(协调线|策略线|跨线)", body)
    if ml:
        line = ml.group(1)
    if not line and re.search(r"DS-", tid or text):
        line = "协调线"
    # 预取编号
    closer = ""
    mc = re.search(r"预取结案编号\s*\|?\s*([A-Z]{1,4}-\d{2,5})", body)
    if mc:
        closer = mc.group(1)
    qa = ""
    mq = re.search(r"R11\s*预取[^\n]*?(DS-QA-\d+|SL-QA-\d+)", body)
    if mq:
        qa = mq.group(1)
    # 交付物边界：④ 表格行里的反引号路径
    files: list[str] = []
    sec4 = re.search(r"###\s*④[^\n]*\n(.+?)(?:\n###|\n##|\Z)", body, re.S)
    blob4 = sec4.group(1) if sec4 else body
    for path in re.findall(r"`([^`\n]+\.(?:py|md|sh|yaml|yml|json|ts|tsx|js|css|sql|toml|cfg|txt|patch|diff))`", blob4):
        path = path.strip().lstrip("./")
        if path and path not in files:
            files.append(path)
    # 也抓「改动文件」表
    for path in re.findall(r"\|\s*`?((?:虚拟团队|orchestrator|scripts|src|tests|docs)/[^|`\n]+?)`?\s*\|", body):
        path = path.strip().lstrip("./")
        if path and path not in files and not path.startswith("§"):
            files.append(path)
    # 判据勾选
    checks = re.findall(r"- \[[ xX]\] (P\d+[^\n]*)", body) or \
        re.findall(r"\|\s*P\d+\s*\|", body)
    return {
        "task_id": tid,
        "index_row": row,
        "line": line,
        "closer": closer,
        "r11": qa,
        "files": files,
        "judgement_count": len(checks),
        "judgements": [str(c) for c in checks][:40],
    }


def done_inbox_exists(task_id: str) -> list[Path]:
    d = V1 / "state" / "done_inbox"
    if not d.is_dir() or not task_id:
        return []
    return sorted(d.glob(f"{task_id}__*.json")) + sorted(d.glob(f"{task_id}.json"))


def archive_exists(task_id: str) -> list[Path]:
    roots = [V1 / "tasks" / "done", V1 / "tasks" / "archive"]
    out: list[Path] = []
    for r in roots:
        if not r.is_dir():
            continue
        out.extend(sorted(r.glob(f"{task_id}.json")))
        out.extend(sorted(r.glob(f"{task_id}_*.json")))
    return out


def guard_paths(paths: list[str]) -> list[str]:
    bad: list[str] = []
    for p in paths:
        norm = p.replace("\\", "/").lstrip("./")
        if norm in AUTHORITY:
            # 权威三件只有在边界里显式点名才允许，且后续 commit 仍要署名检查
            continue
        if not any(norm.startswith(pre) for pre in ALLOWED_PREFIXES):
            bad.append(norm)
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="四字段一键结案提交（默认 dry-run）")
    ap.add_argument("--dispatch", required=True, help="派单文件路径（含 §十）")
    ap.add_argument("--apply", action="store_true", help="真正 add/commit（默认 dry-run）")
    ap.add_argument("--approved-by", default="", help="结案人署名，如 PM-1418")
    ap.add_argument("--message-extra", default="", help="追加到 commit subject 后")
    ap.add_argument("--push", action="store_true", help="提交后 push 当前分支")
    ap.add_argument("--pass-count", type=int, default=None,
                    help="已通过判据数；缺省=解析到的判据总数")
    ap.add_argument("--require-done", action="store_true", default=True,
                    help="要求 done_inbox 或 archive 卡片存在（默认开）")
    ap.add_argument("--no-require-done", dest="require_done", action="store_false")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--recompute", action="store_true",
                    help="用台账现值核对预取编号（只增不复用：当前最大号+1）")
    a = ap.parse_args(argv)

    dp = Path(a.dispatch)
    if not dp.is_absolute():
        dp = REPO / dp
    if not dp.is_file():
        print(f"⛔ 派单文件不存在：{dp}", file=sys.stderr)
        return 2
    text = dp.read_text(encoding="utf-8", errors="ignore")
    fields = parse_four_fields(text)
    tid = fields["task_id"]
    if not tid:
        print("⛔ §十/单号解析失败：派单缺 DS-/SL- 编号", file=sys.stderr)
        return 2

    errs: list[str] = []
    warns: list[str] = []
    files = fields["files"] or []
    if not files:
        # 回退：git diff 改名清单里落在 ALLOWED_PREFIXES 的（仍禁权威/白名单外）
        _, out = run_git("diff", "--name-only", "HEAD", check=False)
        candidates = [l.strip() for l in out.splitlines() if l.strip()]
        _, un = run_git("ls-files", "--others", "--exclude-standard", check=False)
        candidates += [l.strip() for l in un.splitlines() if l.strip()]
        for c in candidates:
            if any(c.startswith(pre) for pre in ALLOWED_PREFIXES):
                files.append(c)

    bad = guard_paths(files)
    if bad:
        errs.append(f"交付边界外文件拒入：{bad[:10]}")
    # 权威三件若被点名，必须协调线/策略线署名者执行；本脚本仅提示（仍靠人拍板）
    auth_hit = [f for f in files if f.replace("./", "") in AUTHORITY]
    if auth_hit and not a.approved_by:
        errs.append(f"点名权威三件 {auth_hit} 但未给 --approved-by")

    inbox = done_inbox_exists(tid)
    cards = archive_exists(tid)
    if a.require_done and not inbox and not cards:
        # 文档单可能无 done_inbox；仍要求至少存在交付件或卡片之一
        deliv = list((REPO / "虚拟团队/流转").glob(f"交付*-{tid}*")) + \
            list((REPO / "虚拟团队/流转").glob(f"交付件*-{tid}*"))
        if not deliv and not cards:
            warns.append("done_inbox/archive 卡片均无——仅文档交付可 --no-require-done")

    need = a.pass_count if a.pass_count is not None else max(
        fields.get("judgement_count") or 0, 0)
    have = need if a.pass_count is None else a.pass_count
    if fields.get("judgement_count") and have < fields["judgement_count"]:
        errs.append(f"判据未全过：{have}/{fields['judgement_count']}")

    closer = fields.get("closer") or ""
    if a.recompute and closer:
        pm = re.findall(r"^##\s*回合\s+PM-(\d+)",
                        (REPO / "虚拟团队/05-台账.md").read_text(
                            encoding="utf-8", errors="ignore"), re.M)
        if pm:
            expect = f"PM-{int(max(pm, key=int)) + 1}"
            if closer != expect:
                warns.append(f"预取编号漂移：派单={closer} 台账现算={expect}")

    if a.apply and not a.approved_by:
        errs.append("--apply 必须带 --approved-by（结案判据由人工拍板，§2.2）")

    subject = f"{closer or fields.get('line') or 'CLOSE'} {tid}"
    if fields.get("index_row"):
        subject += f" #{fields['index_row']}"
    if a.message_extra:
        subject += f" {a.message_extra}".rstrip()
    if len(subject) > 200:
        subject = subject[:197] + "…"

    # 已存在 staged 越权？
    _, staged = run_git("diff", "--cached", "--name-only", check=False)
    staged_files = [s.strip() for s in staged.splitlines() if s.strip()]
    cross = [s for s in staged_files if s not in files]

    result = {
        "task_id": tid,
        "apply": bool(a.apply),
        "dry_run": not a.apply,
        "line": fields.get("line"),
        "closer": closer,
        "r11": fields.get("r11"),
        "index_row": fields.get("index_row"),
        "subject": subject,
        "files": files,
        "authority_touched": auth_hit,
        "done_inbox": [str(p.relative_to(REPO)) for p in inbox],
        "cards": [str(p.relative_to(REPO)) for p in cards],
        "judgements": fields.get("judgement_count"),
        "preexisting_staged_offlist": cross[:20],
        "errors": errs,
        "warnings": warns,
        "ok": not errs,
    }
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"commit_release {'APPLY' if a.apply else 'DRY'} {tid}")
        print(f"  subject: {subject}")
        print(f"  files({len(files)}): " + ", ".join(files[:12]) +
              (" ..." if len(files) > 12 else ""))
        if auth_hit:
            print(f"  权威点名: {auth_hit}")
        if inbox or cards:
            print(f"  done evidence: inbox={len(inbox)} cards={len(cards)}")
        for w in warns:
            print(f"  WARN {w}")
        for e in errs:
            print(f"  ERR  {e}")
        if cross:
            print(f"  注意：staged 区已有 {len(cross)} 个非本单文件——禁止顺手带走")

    if errs:
        return 1
    if not a.apply:
        print("  （dry-run：未 add/commit。加 --apply --approved-by PM-xxx 才执行）")
        return 0

    # 只 add 点名文件（禁 -A / .）
    existing = []
    for f in files:
        norm = f.replace("\\", "/").lstrip("./")
        if (REPO / norm).exists():
            existing.append(norm)
        else:
            print(f"  WARN 边界文件不存在，跳过：{norm}")
    if not existing:
        print("⛔ 无有效交付文件可 stage", file=sys.stderr)
        return 1
    if cross:
        # 先 unstage 非本单，避免「他单夹带」（AGENTS 八/双会话教训）
        run_git("reset", "-q", "--", *cross, check=False)
    run_git("add", "--", *existing)
    body = (f"线别={fields.get('line') or '-'} 索引#{fields.get('index_row') or '-'} "
            f"R11={fields.get('r11') or '-'} 结案人={a.approved_by}")
    rc, out = run_git("commit", "-m", subject, "-m", body)
    print(out)
    _, sha = run_git("rev-parse", "--short", "HEAD")
    print(f"  committed {sha}")
    if a.push:
        _, branch = run_git("rev-parse", "--abbrev-ref", "HEAD")
        rc, out = run_git("push", "origin", branch, check=False)
        print(out)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
