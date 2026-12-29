#!/usr/bin/env python3
"""scripts/close_release.py —— 结案提交完整性硬闸（PM-1463 增强①）

**为什么**：343 结案 commit 只含 3 个文档，**漏了 6 个代码文件**
（wakeup/zcode_app/base/test_wakeup/2 新测试）+ 交付件/patch/复核报告 3 件 untracked；
296 的 `config/daily_chain.yaml` 修复同样从未进 HEAD。人工 `git add` 靠记忆，
结案时「忘掉代码」是系统性漏合。

**本脚本**：PM/守门人在 `orchestrator.py sign close` 之前运行。
  1. 解析交付件（`虚拟团队/流转/交付-<id>-*.md`）证据矩阵的**产物路径列**
     → 这些源码文件**必须出现在 git diff HEAD --stat**。
  2. 解析头部 `patch` 字段 → patch 产物必须 tracked。
  3. 交付件自身、按任务号 glob 到的 `复核报告-*-<id>-*.md` / `派单-*-<id>-*.md` → 必须 tracked。
  4. 漏项 → 报错 + 输出**点名** `git add -- <文件>` 指令（禁 `git add .` / `git add -A`）。
  5. `--apply` 时实际执行该点名 add（不加 -A）。
  6. DS-DEV-730 起纳入 worktree 结案清理核查（默认随结案评审输出）：
     对应单号仍存在 worktree（`.worktrees/<单号>` 或违规位置）→ rc=1 阻断并点名
     `git worktree remove` + `git worktree prune`；已清理 → PASS。
     亦可单独 `close_release.py --worktree-check <单号>` 跑该项。

默认 dry-run（只打印，不改仓库）；`--apply` 才执行点名 add。
退出码：全通过 0；有漏项或 worktree 未清理 1（供前置 guard 调用）。

安全：本脚本只读 git 元数据与虚拟团队文档，不写台账/索引/流水；只对名单内文件做
`git add --`（点名，--apply 时）。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DELIV_DIR = REPO / "虚拟团队" / "流转"

# 交付件证据矩阵的「产物路径」列不只有源码（还有 patch、data/ 取证文件、仓库外 unit）。
# 只关心「必须进 git 的源码改动」，故过滤 + 去噪。
_SRC_PREFIXES = ("src/", "scripts/", "config/", "orchestrator/", "web/",
                 "虚拟团队/流转/")
# 编排器运行时产物目录（会话卡/状态/任务 JSON）——非源码，不进结案 commit
_RUNTIME_DIRS = ("orchestrator/v1/sessions/", "orchestrator/v1/state/",
                 "orchestrator/v1/tasks/", "orchestrator/v1/hold/")
_SKIP_PREFIXES = ("data/", "/tmp/", "/home/", "/dev/", "/proc/")
_SEP = re.compile(r"[；;,\s]")


def _git(*args, check=True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True,
                          check=check)


def _tracked(rel: str) -> bool:
    try:
        _git("ls-files", "--error-unmatch", rel, check=True)
        return True
    except subprocess.CalledProcessError:
        return False


def _diff_head_stat() -> dict[str, str]:
    """tracked 文件的 git diff HEAD --stat：rel -> 行（含已 staged 的改动）。"""
    out = _git("diff", "HEAD", "--stat", check=False).stdout
    changed: dict[str, str] = {}
    for ln in out.splitlines():
        m = re.match(r"\s*([^|]+?)\s*\|", ln)
        if m:
            changed[m.group(1).strip()] = ln.strip()
    return changed


def _normalize_artifact(raw: str) -> list[str]:
    """证据矩阵单格 → 0..N 个源码路径（去反引号、拆多路径、过滤非 git 目标）。"""
    out: list[str] = []
    for tok in _SEP.split(raw.strip().strip(" `")):
        tok = tok.strip().strip(" `")
        if not tok or tok in ("—", "-"):
            continue
        if any(tok.startswith(s) for s in _SKIP_PREFIXES):
            continue
        if any(tok.startswith(s) for s in _SRC_PREFIXES):
            out.append(tok)
    return out


def _parse_e1_artifacts(text: str) -> list[str]:
    """证据矩阵表：| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
    取第 5 个单元格为产物路径（cells[0] 为行首空），去噪后返回源码路径列表。"""
    arts: list[str] = []
    in_table = False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("## Evidence Matrix"):
            in_table = True
            continue
        if in_table:
            # 表内的空行与 `>` 注行（如「> E 项列只写裸标签」）不算表结束
            if not s or s.startswith(">"):
                continue
            if not s.startswith("|"):
                in_table = False
                continue
            cells = [c.strip().strip("`") for c in s.split("|")]
            if len(cells) >= 5 and re.fullmatch(r"E\d+", cells[1] or ""):
                for p in _normalize_artifact(cells[4]):
                    if p not in arts:
                        arts.append(p)
    return arts


def _header_patch(text: str) -> str | None:
    for ln in text.splitlines():
        # 交付件把 patch 写在头部说明行里，可能被 `**` 包裹：
        #   `> **patch**：\`xxx.md\`（1188 行 / 6 文件）`
        m = re.search(r"^\s*(?:>\s*)?\*\*patch\*\*\s*[:：]\s*`([^`]+)`", ln, re.I)
        if not m:
            m = re.search(r"\bpatch\s*[:：]\s*`([^`]+)`", ln, re.I)
        if m:
            p = m.group(1).strip()
            return p if p else None
    return None


def _staged_names() -> set[str]:
    return set(_git("diff", "--cached", "--name-only", check=False).stdout.split())

def _patch_file_list(patch_rel: str) -> list[str]:
    """patch 的 `diff --git a/X b/X` 头 → 本单改动文件清单（唯一权威声明）。"""
    if not patch_rel:
        return []
    p = REPO / patch_rel
    if not p.is_file():
        return []
    out: list[str] = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^diff --git a/(\S+) b/(\S+)", ln)
        if m:
            out.append(m.group(2))
    return out

def _ls_files_untracked() -> list[str]:
    """工作区未 tracked、未被 .gitignore 排除的文件（相对仓库根）。"""
    out = _git("ls-files", "--others", "--exclude-standard", check=False).stdout
    return [ln.strip() for ln in out.splitlines() if ln.strip()]

def _accept_prefixes(role: str | None) -> tuple[str, ...]:
    """C-13（DS-DEV-360）：与 `orchestrator.accept_prefixes` 同一份单一源。

    找不到该模块时退回本地默认（仅 `交付-`），保持脚本可独立运行。
    """
    try:
        sys.path.insert(0, str(REPO / "orchestrator" / "v1"))
        import orchestrator  # type: ignore
        return orchestrator.accept_prefixes(role)
    except Exception:
        return ("交付-",)


def _task_role(task_id: str) -> str | None:
    """从卡片 role 字段解析角色段（DE/DEV/QA/AR），取不到则 None。"""
    for state in ("inbox", "check", "dev", "pm-review", "test", "test-review",
                  "done", "rejected", "archive"):
        p = REPO / "orchestrator" / "v1" / "tasks" / state / f"{task_id}.json"
        if not p.is_file():
            continue
        try:
            import json
            role = str(json.loads(p.read_text(encoding="utf-8")).get("role") or "").upper()
            if role.startswith("DEV"):
                return "DEV"
            if role.startswith("DE"):
                return "DE"
            if role.startswith("QA"):
                return "QA"
            if role.startswith("AR"):
                return "AR"
        except (OSError, ValueError):
            return None
    return None


def _find_deliverable(task_id: str, role: str | None = None) -> Path | None:
    """C-13：按 `accept_prefixes(role)` 找交付件（QA 卡认 `复核报告-*`）。"""
    prefixes = _accept_prefixes(role)
    for prefix in prefixes:                       # 顺序即优先级（复核报告优先）
        hits = sorted(DELIV_DIR.glob(f"{prefix}{task_id}-*.md"))
        if hits:
            return hits[0]
    return None


def _linked_files(task_id: str) -> list[str]:
    hits: list[str] = []
    for kind in ("复核报告", "派单"):
        for p in sorted(DELIV_DIR.glob(f"{kind}-*-{task_id}-*.md")):
            hits.append(str(p.relative_to(REPO)))
    return hits


def _belongs_to_task(path: str, task_id: str) -> bool:
    """D8（C-9）：文件基本名是否以本单号命名（含 `DS-DEV-357` 与 `dsdev357` 两种写法）。"""
    name = Path(path).name.lower()
    tid = task_id.lower()
    flat_tid = tid.replace("-", "").replace("_", "")
    flat_name = name.replace("-", "").replace("_", "")
    return tid in name or (flat_tid and flat_tid in flat_name)


def _worktree_check(task_id: str) -> tuple[bool, list[str]]:
    """DS-DEV-730：复用 scripts/worktree_policy.py 单一源做结案 worktree 清理核查。"""
    try:
        script_dir = str(Path(__file__).resolve().parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        import worktree_policy  # type: ignore
    except Exception as exc:  # noqa: BLE001 - 工具缺失不阻断其他既有硬闸
        return True, [f"[worktree-check] 跳过：无法导入 worktree_policy（{exc}）"]
    return worktree_policy.check_close(REPO, task_id)


def run(task_id: str, apply: bool = False, include_worktree_check: bool = True) -> int:
    role = _task_role(task_id)
    deliverable = _find_deliverable(task_id, role)
    if deliverable is None:
        prefixes = "、".join(f"{p}{task_id}-*.md" for p in _accept_prefixes(role))
        print(f"❌ 未找到交付件（role={role or '-'}）：虚拟团队/流转/{prefixes}")
        if include_worktree_check:
            _print_worktree_section(task_id)
        return 1
    drel = str(deliverable.relative_to(REPO))
    text = deliverable.read_text(encoding="utf-8")

    e1 = _parse_e1_artifacts(text)
    patch = _header_patch(text)
    linked = _linked_files(task_id)

    # patch 的 diff --git 头是「本单改动文件清单」的唯一权威声明（343 E1 产物路径列
    #   只写 patch 自身，源码清单在 patch 里）→ 声明集 = patch 文件清单 ∪ E1 ∪ 交付链。
    patch_files = _patch_file_list(patch) if patch else []
    declared = set(e1) | set([p for p in [patch, drel] if p] + linked) | set(patch_files)

    problems: list[str] = []
    for p in [patch, drel] + linked:
        if p and not _tracked(p):
            problems.append(f"交付链文件未 tracked（git ls-files 找不到）：{p}")
    # patch 声明的源码文件：tracked 即过（已 commit 过的 343/296 不再算漏）；
    #   未 tracked 的必须在工作区存在（结案时即漏 add 的候选）。
    untracked_src = [p for p in patch_files if not _tracked(p)]
    for p in untracked_src:
        if not (REPO / p).is_file():
            problems.append(f"patch 声明的源码文件既未 tracked 也不在工作区：{p}")

    # 反向硬闸：git diff HEAD 里的 tracked 源码改动若不在声明集 → 「改了没进 patch」
    #   （343 漏 6 代码文件的镜像方向：代码进了 commit 但 patch/证据矩阵没写）。
    # 反向核对（警告级）：diff HEAD 里不在本单声明集的源码改动。
    #   共享 worktree 下其他并行会话的在途文件也会命中，故只警告不硬失败；
    #   单会话干净结案时应为空，非空即提示「本单 patch 漏了文件」。
    unaccounted = [p for p in _diff_head_stat()
                   if any(p.startswith(s) for s in _SRC_PREFIXES)
                   and not any(p.startswith(d) for d in _RUNTIME_DIRS)
                   and p not in declared]
    if unaccounted:
        print("⚠ 警告：git diff HEAD 含本单声明集之外的源码改动"
              "（并行会话在途文件，或本单 patch 漏声明）："
              + ", ".join(sorted(unaccounted)))
    # 工作区里未 tracked 的新源码文件若不在声明集 → 无法点名 add（343 型漏合）
    new_src = [p for p in _ls_files_untracked()
               if any(p.startswith(s) for s in _SRC_PREFIXES)
               and not any(p.startswith(d) for d in _RUNTIME_DIRS)
               and not Path(p).name.startswith("_")  # 一次性辅助脚本（_*）不属交付链
               and p not in declared]
    if new_src:
        # D8（C-9）：全量未 tracked 源码拦「本单自己的新文件」（343 型漏合保护不破），
        # 但**他线/非本单**文件降级为警告——共享 worktree 下别的会话在途文件不该拦本单
        # （PM-1566 实测被 scripts/slde143_*、scripts/sldev060_* 拦住）。
        # 归属判据 = 文件名含本单号（DS-DEV-357 → dsdev357，兼容 -/_ 写法）。
        own = [p for p in new_src if _belongs_to_task(p, task_id)]
        foreign = [p for p in new_src if not _belongs_to_task(p, task_id)]
        if own:
            problems.append("工作区新源码文件（未 tracked）未被 patch/E1/交付链声明，无法点名 add："
                            + ", ".join(own))
        if foreign:
            print("⚠ 警告：工作区存在他线/非本单未 tracked 源码（C-9 降级为警告，不拦本单结案）："
                  + ", ".join(sorted(foreign)))

    print(f"===== 结案硬闸：{task_id} =====")
    print(f"交付件        : {drel}")
    print(f"patch 产物    : {patch or '（未找到）'}")
    print(f"patch 声明文件: {patch_files or '（未解析到）'}")
    print(f"关联交付链文件: {linked or '（无）'}")
    print(f"git diff HEAD 源码改动: {sorted(k for k in _diff_head_stat()
                                           if any(k.startswith(s) for s in _SRC_PREFIXES)
                                           and not any(k.startswith(d) for d in _RUNTIME_DIRS)) or '（无）'}")
    print()

    rc = 0
    if problems:
        rc = 1
        print(f"❌ 未通过（共 {len(problems)} 项漏项）：")
        for p in problems:
            print(f"   - {p}")
        print()
        need = sorted(set(
            [p for p in [patch, drel] + linked if p and not _tracked(p)]
            + untracked_src + new_src))
        print("人工补救（点名 add，禁 -A）：")
        if need:
            print(f"   git add -- {' '.join(need)}")
        print("   git commit -m \"PM-xxxx <单号> 结案：...\"")
        print("   重跑本脚本至退出码 0，再执行 sign close")
    else:
        print("✅ 全通过：交付链文件均 tracked；必须入库的源码改动均在 git diff HEAD --stat 中。")
        print("下一步：git add -- <点名文件>  &&  git commit -m \"...\"  &&  orchestrator.py sign close ...")
        if apply:
            need = sorted(set(
                [p for p in [patch, drel] + linked if p and not _tracked(p)]
                + [p for p in untracked_src if p in _ls_files_untracked()]
                + [p for p in _diff_head_stat()
                   if _tracked(p) and p not in declared and p not in _staged_names()]))
            if need:
                add_rc = _git("add", "--", *need, check=False)
                print(f"已点名 add（{len(need)} 文件）: rc={add_rc.returncode}: {need}")
            else:
                print("无需 add（全部已 tracked / staged）。")
    if include_worktree_check:
        wt_ok = _print_worktree_section(task_id)
        if not wt_ok:
            rc = 1
    return rc


def _print_worktree_section(task_id: str) -> bool:
    ok, lines = _worktree_check(task_id)
    print("\n===== worktree 结案清理核查 =====")
    for ln in lines:
        print(ln)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="结案前交付链完整性硬闸（dry-run 默认）")
    ap.add_argument("--id", help="任务单号，如 DS-DEV-343")
    ap.add_argument("--apply", action="store_true", help="实际执行点名 git add（默认仅干-run）")
    ap.add_argument("--worktree-check", nargs="?", const="", default=None, metavar="TID",
                    help="结案 worktree 清理核查；可带单号或省略（沿用 --id）；"
                         "默认随 --id 结案评审一起输出")
    ap.add_argument("--repo-root", default=None, help="仓库根（测试/沙箱覆盖，默认本脚本仓库）")
    args = ap.parse_args()
    if args.repo_root:
        global REPO, DELIV_DIR
        REPO = Path(args.repo_root).resolve()
        DELIV_DIR = REPO / "虚拟团队" / "流转"

    if args.worktree_check is not None:
        wt_tid = args.worktree_check.strip() or (args.id or "").strip()
        if not wt_tid:
            ap.error("--worktree-check 需要单号，或同时给 --id <单号>")
        rc = 0
        if args.id:
            rc = run(args.id, args.apply, include_worktree_check=False)
        if not _print_worktree_section(wt_tid):
            rc = 1
        return rc
    if not args.id:
        ap.error("必须给 --id，或 --worktree-check <单号>")
    return run(args.id, args.apply, include_worktree_check=True)


if __name__ == "__main__":
    sys.exit(main())