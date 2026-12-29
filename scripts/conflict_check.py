#!/usr/bin/env python3
"""scripts/conflict_check.py —— 派单冲突标注：解析 / 校验 / 冲突判定（SYS-10）

为什么有这个脚本：
  派单件头部原来只有文字字段，投递程序不知道两张单会写同一张表；SL-375 的并行硬约束
  （写库串行、外部源限速、工作区不重叠）全靠人记。本脚本把「冲突」变成机读事实：
  派单件带 `conflict:` 机读块 → `check` 校验格式 → `pair` 判定两单是否可并行。

机读块格式（新单必填，存量单豁免；见 scripts/dispatch_template.md §十三）：

    ```yaml
    conflict:
      writes_tables: []        # 写哪些表，只读单填空
      reads_tables: []         # 读哪些表（与他人 writes 冲突时串行）
      external_source: ""      # 外部数据源名，空=不用
      workspace_paths: []      # 会改的工作区路径前缀
      parallel_ok: true        # 派单人显式声明可并行
    ```

冲突判定（规格 §四.3）：
  两单冲突 = writes∩(writes∪reads) 非空，或 external_source 相同且非空，
  或 workspace_paths 前缀重叠；只读+只读不冲突；任一方 `parallel_ok: false` 即视为不可并行。

用法：
  conflict_check.py check  <派单文件>          # 存在性+格式校验；缺失/非法 → rc=2
  conflict_check.py pair   <派单A> <派单B>     # 可并行 rc=0 / 冲突 rc=1 / 非法 rc=2
  conflict_check.py scan   <目录>              # 批量校验该目录下 派单-*.md（默认全目录）
  conflict_check.py exempt <派单文件>          # 存量单豁免判据：无块且 git HEAD 已提交 → EXEMPT(rc=0)

本脚本只读，不写任何文件、不写库。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - 运行环境必装（requirements 已含 pyyaml）
    yaml = None

BLOCK_KEY = "conflict"
REQUIRED_KEYS = ("writes_tables", "reads_tables", "workspace_paths", "parallel_ok")
LIST_KEYS = ("writes_tables", "reads_tables", "workspace_paths")

_FENCE_RE = re.compile(r"```[ \t]*(?:ya?ml)?[ \t]*\n(.*?)```", re.DOTALL)


class ConflictError(Exception):
    """派单冲突块缺失或格式非法（fail-closed 用）。"""


# ---------------------------------------------------------------- 解析

def extract_block(text: str) -> str | None:
    """从派单正文取第一个含 `conflict:` 的围栏代码块；无则 None。

    兼容无围栏的裸块（`conflict:` 顶格 + 后续缩进），便于人肉补写。
    """
    for m in _FENCE_RE.finditer(text):
        body = m.group(1)
        if re.search(r"^conflict\s*:", body, re.M):
            return body
    # 裸块兜底：conflict: 起，到下一个顶格非缩进行为止
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^conflict\s*:", line):
            out = [line]
            for nxt in lines[i + 1:]:
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                out.append(nxt)
            return "\n".join(out)
    return None


def parse_block(block: str) -> dict[str, Any]:
    if yaml is None:
        raise ConflictError("环境缺 PyYAML，无法解析 conflict 块")
    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError as exc:
        raise ConflictError(f"YAML 解析失败：{exc}") from exc
    if not isinstance(data, dict) or BLOCK_KEY not in data:
        raise ConflictError(f"未找到 `{BLOCK_KEY}:` 顶层键")
    ann = data[BLOCK_KEY]
    if ann is None:
        ann = {}
    if not isinstance(ann, dict):
        raise ConflictError(f"`{BLOCK_KEY}:` 必须是映射（当前 {type(ann).__name__}）")
    return ann


def load_dispatch(path: str | Path) -> dict[str, Any]:
    """读派单文件 → 规范化标注 dict；缺失/非法抛 ConflictError。"""
    p = Path(path)
    if not p.is_file():
        raise ConflictError(f"派单文件不存在：{p}")
    text = p.read_text(encoding="utf-8", errors="replace")
    block = extract_block(text)
    if block is None:
        raise ConflictError(f"派单缺少机读 conflict 块：{p.name}")
    ann = parse_block(block)
    errors = validate(ann)
    if errors:
        raise ConflictError(f"{p.name} conflict 块格式非法：" + "；".join(errors))
    return normalize(ann)


def normalize(ann: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "writes_tables": _norm_tables(ann.get("writes_tables") or []),
        "reads_tables": _norm_tables(ann.get("reads_tables") or []),
        "external_source": str(ann.get("external_source") or "").strip(),
        "workspace_paths": [_norm_path(x) for x in (ann.get("workspace_paths") or []) if str(x).strip()],
        "parallel_ok": ann.get("parallel_ok", True),
    }
    return out


def _norm_tables(v: Any) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip().lower() for x in v if str(x).strip()]


def _norm_path(v: Any) -> str:
    s = str(v).strip().strip("`")
    while s.endswith("/") and len(s) > 1:
        s = s[:-1]
    return s


# ---------------------------------------------------------------- 校验

def validate(ann: dict[str, Any]) -> list[str]:
    """返回可读错误列表；空列表=合法。fail-closed：缺键也算非法。"""
    errors: list[str] = []
    if not isinstance(ann, dict):
        return [f"`{BLOCK_KEY}:` 必须是映射"]
    for key in REQUIRED_KEYS:
        if key not in ann:
            errors.append(f"缺键 `{key}`")
    for key in LIST_KEYS:
        if key in ann:
            v = ann[key]
            if v is None:
                continue
            if not isinstance(v, list):
                errors.append(f"`{key}` 必须是列表")
            elif any(not isinstance(x, (str, int)) for x in v):
                errors.append(f"`{key}` 元素必须是字符串")
    if "parallel_ok" in ann and not isinstance(ann["parallel_ok"], bool):
        errors.append("`parallel_ok` 必须是 true/false")
    if "external_source" in ann and ann["external_source"] is not None \
            and not isinstance(ann["external_source"], (str, int)):
        errors.append("`external_source` 必须是字符串")
    return errors


# ---------------------------------------------------------------- 判定

def _path_overlap(p1: str, p2: str) -> bool:
    if not p1 or not p2:
        return False
    if p1 == p2:
        return True
    return p1.startswith(p2 + "/") or p2.startswith(p1 + "/")


def pair_conflict(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """两单冲突原因列表；空=可并行。只读+只读不冲突。"""
    reasons: list[str] = []
    wa, ra = set(a["writes_tables"]), set(a["reads_tables"])
    wb, rb = set(b["writes_tables"]), set(b["reads_tables"])

    # 写-写 / 写-读（对称）
    for t in sorted(wa & (wb | rb)):
        reasons.append(f"表冲突：A 写 `{t}` 且 B 写或读同表")
    for t in sorted(wb & (wa | ra)):
        reasons.append(f"表冲突：B 写 `{t}` 且 A 写或读同表")
    # 去重（写-写会命中两次）
    reasons = list(dict.fromkeys(reasons))

    if a["external_source"] and a["external_source"] == b["external_source"]:
        reasons.append(f"外部源冲突：双方共用 `{a['external_source']}`（限速/配额串行）")

    for p1 in a["workspace_paths"]:
        for p2 in b["workspace_paths"]:
            if _path_overlap(p1, p2):
                reasons.append(f"工作区重叠：`{p1}` 与 `{p2}`")

    if a.get("parallel_ok") is False:
        reasons.append("A 显式声明不可并行（parallel_ok: false）")
    if b.get("parallel_ok") is False:
        reasons.append("B 显式声明不可并行（parallel_ok: false）")
    return reasons


def _git_toplevel(start: Path) -> Path | None:
    """返回 start 所在 git 仓库根；非 git 仓库 / git 不可用 → None。"""
    try:
        r = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=15,
        )
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip()).resolve()
    except Exception:
        pass
    return None


def _git_committed_set(repo: Path) -> set[str] | None:
    """返回 repo 的 HEAD 已提交文件集合（仓库相对路径）；失败 → None。"""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "-z", "HEAD"],
            capture_output=True, text=True, timeout=120,
        )
        if r.returncode != 0:
            return None
        return {x for x in r.stdout.split("\0") if x}
    except Exception:
        return None


def legacy_basis(path: str | Path, *, repo: Path | None = None,
                 committed: set[str] | None = None) -> str | None:
    """存量单豁免的「可核实历史依据」：派单文件已提交在 git HEAD（历史派单）。

    判定：文件位于 git 仓库内 且 其仓库相对路径出现在 HEAD 的已提交文件树中。
    非 git 仓库 / 未提交（身份不明）→ 返回 None（fail-closed，不放行）。
    """
    p = Path(path)
    if not p.is_file():
        return None
    if repo is None:
        repo = _git_toplevel(p.parent)
    if repo is None:
        return None
    try:
        rel = p.resolve().relative_to(repo).as_posix()
    except ValueError:
        return None
    if committed is None:
        try:
            r = subprocess.run(
                ["git", "-C", str(repo), "cat-file", "-e", f"HEAD:{rel}"],
                capture_output=True, text=True, timeout=15,
            )
            if r.returncode == 0:
                return f"git HEAD 已提交（{rel}）"
        except Exception:
            pass
        return None
    if rel in committed:
        return f"git HEAD 已提交（{rel}）"
    return None


def is_exempt(path: str | Path, *, repo: Path | None = None,
              committed: set[str] | None = None) -> bool:
    """存量单豁免判据（C5 收紧）：正文无 conflict 块 且 有可核实历史依据。

    - 无块 + git HEAD 已提交历史派单 → 豁免
    - 无块 + 未提交/非 git（身份不明）→ 不豁免（fail-closed，新单缺块被拒）
    - 有块 → 不豁免（走 load_dispatch 校验）
    """
    p = Path(path)
    if not p.is_file():
        return False
    text = p.read_text(encoding="utf-8", errors="replace")
    if extract_block(text) is not None:
        return False
    return legacy_basis(p, repo=repo, committed=committed) is not None


# ---------------------------------------------------------------- CLI

def _cmd_check(args: argparse.Namespace) -> int:
    try:
        ann = load_dispatch(args.path)
    except ConflictError as exc:
        print(f"[conflict-check] FAIL：{exc}")
        return 2
    print("[conflict-check] PASS：conflict 块存在且格式合法")
    print(f"  writes_tables  = {ann['writes_tables']}")
    print(f"  reads_tables   = {ann['reads_tables']}")
    print(f"  external_source= {ann['external_source'] or '(空)'}")
    print(f"  workspace_paths= {ann['workspace_paths']}")
    print(f"  parallel_ok    = {ann['parallel_ok']}")
    return 0


def _cmd_pair(args: argparse.Namespace) -> int:
    try:
        a = load_dispatch(args.a)
        b = load_dispatch(args.b)
    except ConflictError as exc:
        print(f"[conflict-check] FAIL：{exc}")
        return 2
    reasons = pair_conflict(a, b)
    if reasons:
        print("[conflict-check] CONFLICT：不可并行")
        for r in reasons:
            print(f"  - {r}")
        return 1
    print("[conflict-check] OK：两单无冲突，可并行")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.dir)
    if not root.is_dir():
        print(f"[conflict-check] FAIL：目录不存在 {root}")
        return 2
    files = sorted(root.glob(args.glob))
    repo = _git_toplevel(root) if files else None
    committed = _git_committed_set(repo) if repo is not None else None
    invalid, ok, exempt = [], 0, 0
    for f in files:
        try:
            load_dispatch(f)
            ok += 1
        except ConflictError as exc:
            if is_exempt(f, repo=repo, committed=committed):
                exempt += 1
                continue  # 存量单豁免（无块 + git HEAD 已提交历史依据）
            invalid.append((f.name, str(exc)))
    for name, err in invalid:
        print(f"[conflict-check] FAIL {name}：{err}")
    print(f"[conflict-check] 统计：合法 {ok} / 非法 {len(invalid)} / 存量豁免 {exempt}"
          f" / 扫描 {len(files)} 件")
    return 2 if invalid else 0


def _cmd_exempt(args: argparse.Namespace) -> int:
    p = Path(args.path)
    if not p.is_file():
        print(f"[conflict-check] FAIL：文件不存在 {p}")
        return 2
    text = p.read_text(encoding="utf-8", errors="replace")
    if extract_block(text) is None:
        basis = legacy_basis(p)
        if basis:
            print(f"[conflict-check] EXEMPT：无 conflict 块，存量依据={basis}")
            return 0
        print("[conflict-check] FAIL：无 conflict 块且无存量依据（身份不明，新单缺块 fail-closed）")
        return 2
    try:
        load_dispatch(p)
    except ConflictError as exc:
        print(f"[conflict-check] FAIL：{exc}")
        return 2
    print("[conflict-check] OK：conflict 块合法")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="派单冲突标注解析/校验/判定（SYS-10）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="校验单个派单的 conflict 块")
    p.add_argument("path")
    p.set_defaults(func=_cmd_check)

    p = sub.add_parser("pair", help="判定两单是否冲突")
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(func=_cmd_pair)

    p = sub.add_parser("scan", help="批量校验目录下的派单")
    p.add_argument("dir")
    p.add_argument("--glob", default="派单-*.md")
    p.set_defaults(func=_cmd_scan)

    p = sub.add_parser("exempt", help="存量单豁免判据（无块且 git HEAD 已提交历史依据）")
    p.add_argument("path")
    p.set_defaults(func=_cmd_exempt)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
