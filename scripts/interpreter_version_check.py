#!/usr/bin/env python3
"""scripts/interpreter_version_check.py —— 证据矩阵 `解释器` 行机检 + 解释器约束自检（DS-DEV-729）

判据唯一源：`虚拟团队/流转/派单-DS-DEV-729-Python解释器版本不一致-开发.md` §一.1~§一.4。

一、证据矩阵 `解释器` 行机检（默认模式，<交付件路径>）：
  - 读交付件 `## Evidence Matrix` 表，必须含首列 `解释器` 的行；
  - 该行必须为七列格式（| 解释器 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |），
    命令/输出摘要非空，且命令不得裸调 `python`/`python3`（须 `.venv/bin/python`）；
  - 输出摘要须含完整版本号且为 `3.14.x`；非 3.14.x / 缺行 / 格式非法一律 FAIL（rc=2）。

二、唤醒环境验证（--verify-spawn-env）：
  - 调 `scripts/queue_monitor.py::_spawn_env(repo_root)` 构造 env，断言
    `PATH.split(os.pathsep)[0] == <repo>/.venv/bin`、
    `shutil.which('python3', path=env['PATH'])` 指向 `.venv/bin/python3`、
    `shutil.which('git', path=env['PATH'])` 仍可用；
  - 同时验证反例：覆写 PATH（非前置）会让 `git` 找不到。

三、硬约束落地审计（--audit-constraints）：
  - 检查 `dispatch_template.md`、7 份 `虚拟团队/agents/*.md`、
    `.workbuddy/STARTUP_INSTRUCTIONS.md` 均含硬约束及禁升系统 Python 条文，
    且无裸 `python`/`python3` 调用行。

用法：
  .venv/bin/python scripts/interpreter_version_check.py <交付件.md> [--json]
  .venv/bin/python scripts/interpreter_version_check.py --selftest
  .venv/bin/python scripts/interpreter_version_check.py --verify-spawn-env
  .venv/bin/python scripts/interpreter_version_check.py --audit-constraints [--root <仓库根>]
  .venv/bin/python scripts/interpreter_version_check.py --selftest-constraints

退出码：PASS=0，FAIL=2。只读，不写库、不碰 data/。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FAIL_RC = 2

# 完整版本号（x.y.z）；`3.14.x` 字面不算版本号，必须给出实值如 3.14.10
VERSION_TOKEN_RE = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")
VERSION_OK_RE = re.compile(r"^3\.14\.\d+$")
# 裸 python 调用（命令字段）：行首或分隔符后的 python/python3/py，且不是 .venv/bin/python
BARE_CMD_RE = re.compile(r"(?:^|[;&|]\s*)(?:python3?(?:\.\d+)?|py)(?:\s|$)")

TARGET_FILES = [
    "scripts/dispatch_template.md",
    "虚拟团队/agents/pm.md",
    "虚拟团队/agents/developer.md",
    "虚拟团队/agents/tester.md",
    "虚拟团队/agents/data-engineer.md",
    "虚拟团队/agents/architect.md",
    "虚拟团队/agents/gatekeeper.md",
    "虚拟团队/agents/supervisor.md",
    ".workbuddy/STARTUP_INSTRUCTIONS.md",
]
REQUIRED_MARKERS = [
    "一切 Python 调用必须写",
    "禁裸 `python3`",
    "禁升系统 Python",
    "apt-get",
    "update-alternatives",
    "/usr/bin/python3",
]
BARE_LINE_RE = re.compile(r"(?<![\w./-])(python3?|py)(?=\s)")


# --------------------------------------------------------------------------- #
# 一、证据矩阵 `解释器` 行机检
# --------------------------------------------------------------------------- #
def _split_row(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def check_deliverable_text(text: str) -> tuple[bool, str]:
    """返回 (是否通过, 判定说明)。只读纯函数，便于单测/自检复用。"""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.strip().startswith("## Evidence Matrix"):
            start = i
            break
    if start is None:
        return False, "缺 `## Evidence Matrix` 段，无法读取 `解释器` 行"

    row: list[str] | None = None
    for ln in lines[start + 1:]:
        s = ln.strip()
        if s.startswith("#"):
            break
        if not s.startswith("|"):
            continue
        cells = _split_row(s)
        if not cells:
            continue
        tag = cells[0].replace("`", "").replace("*", "").strip()
        if tag == "解释器":
            row = cells
            break
    if row is None:
        return False, "缺 `解释器` 行（证据矩阵须含一行首列 `解释器`）"
    if len(row) != 7:
        return False, f"`解释器` 行格式非法：列数 {len(row)} ≠ 7（须七列 E 表格式）"

    cmd, summary = row[1], row[2]
    if not cmd or not summary:
        return False, "`解释器` 行格式非法：命令或输出摘要为空"
    if BARE_CMD_RE.search(cmd) or "python --version" in cmd or "python3 --version" in cmd:
        return False, f"`解释器` 行命令未锁定 venv：{cmd!r}（须 .venv/bin/python 原文）"

    versions = VERSION_TOKEN_RE.findall(summary)
    if not versions:
        return False, f"`解释器` 行格式非法：输出摘要无完整版本号（须 3.14.x 实值）：{summary!r}"
    bad = [v for v in versions if not VERSION_OK_RE.match(v)]
    if bad:
        return False, f"解释器版本非 3.14.x：{', '.join(bad)}（实值须为 3.14.x）"
    return True, f"解释器行版本 {versions[0]}（3.14.x）"


def check_deliverable_file(path: Path) -> tuple[bool, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return False, f"交付件不可读：{path}（{exc}）"
    return check_deliverable_text(text)


def _emit(ok: bool, detail: str, as_json: bool) -> int:
    rc = 0 if ok else FAIL_RC
    if as_json:
        print(json.dumps({"verdict": "PASS" if ok else "FAIL", "rc": rc, "detail": detail},
                         ensure_ascii=False))
    else:
        print(f"VERDICT: {'PASS' if ok else 'FAIL'} - {detail}")
    return rc


# --------------------------------------------------------------------------- #
# 二、唤醒环境（PATH 前置）验证
# --------------------------------------------------------------------------- #
def verify_spawn_env(root: Path) -> int:
    root = root.resolve()
    scripts_dir = str(root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import queue_monitor as qm  # noqa: E402

    venv_bin = str(root / ".venv" / "bin")
    env = qm._spawn_env(root)
    path_head = env["PATH"].split(os.pathsep)[0]
    suffix = env["PATH"].split(os.pathsep, 1)[1] if os.pathsep in env["PATH"] else ""
    py3 = shutil.which("python3", path=env["PATH"])
    git = shutil.which("git", path=env["PATH"])

    failures: list[str] = []
    if path_head != venv_bin:
        failures.append(f"PATH 首段不是 .venv/bin：{path_head}")
    if suffix != os.environ.get("PATH", ""):
        failures.append("PATH 其余段未继承原 PATH")
    inherited_diff = [k for k, v in os.environ.items() if k != "PATH" and env.get(k) != v]
    if inherited_diff:
        failures.append(f"非 PATH 环境变量未继承：{inherited_diff[:5]}")
    py3_ok = False
    if py3:
        py3_path = Path(py3)
        py3_ok = py3_path.parent.resolve() == (root / ".venv" / "bin").resolve()
    if not py3_ok:
        failures.append(f"shutil.which('python3') 未指向 .venv/bin/python3：{py3}")
    if not git:
        failures.append("PATH 前置后 shutil.which('git') 不可用")

    print(f"[verify-spawn-env] repo_root={root}")
    print(f"PATH[0]           = {path_head}")
    print(f"PATH suffix match = {suffix == os.environ.get('PATH', '')}")
    print(f"which python3     = {py3}")
    print(f"which git         = {git}")
    if py3_ok:
        out = subprocess.run([py3, "-V"], capture_output=True, text=True, check=False)
        ver = (out.stdout or out.stderr).strip()
        print(f"python3 -V        = {ver}")
        if "3.14." not in ver:
            failures.append(f".venv/bin/python3 版本非 3.14.x：{ver}")

    # 反例 2：覆写 PATH（只留 venv_bin）→ git 找不到（证明「前置」而非「覆盖」）
    overwrite_env = dict(os.environ)
    overwrite_env["PATH"] = venv_bin
    git_overwrite = shutil.which("git", path=overwrite_env["PATH"])
    print(f"[counterexample PATH-overwrite] shutil.which('git', path=venv_bin) = {git_overwrite}")
    expected_overwrite_fail = git_overwrite is None
    if not expected_overwrite_fail:
        failures.append(f"反例未成立：venv_bin 内仍能找到 git（{git_overwrite}）")

    if failures:
        print("[verify-spawn-env] VERDICT: FAIL")
        for f in failures:
            print(f"  - {f}")
        return FAIL_RC
    print("[verify-spawn-env] VERDICT: PASS（PATH 前置生效、其余变量继承、git 仍可用；覆写 PATH 反例可检出）")
    return 0


# --------------------------------------------------------------------------- #
# 三、硬约束落地审计
# --------------------------------------------------------------------------- #
def audit_constraints(root: Path) -> tuple[bool, list[str]]:
    root = root.resolve()
    lines: list[str] = []
    failures: list[str] = []
    for rel in TARGET_FILES:
        p = root / rel
        if not p.is_file():
            failures.append(f"缺文件：{rel}")
            lines.append(f"FAIL {rel}: 文件不存在")
            continue
        text = p.read_text(encoding="utf-8")
        missing = [m for m in REQUIRED_MARKERS if m not in text]
        bare_hits: list[str] = []
        for no, ln in enumerate(text.splitlines(), 1):
            if BARE_LINE_RE.search(ln):
                bare_hits.append(f"L{no}: {ln.strip()[:100]}")
        if not missing and not bare_hits:
            lines.append(f"PASS {rel}: 硬约束/禁升系统 Python 条文在位，裸调用行 0")
        else:
            detail = []
            if missing:
                detail.append("缺条文 marker=" + "、".join(missing))
            if bare_hits:
                detail.append("裸 python 行=" + "; ".join(bare_hits[:3]))
            failures.append(f"{rel}: " + "；".join(detail))
            lines.append(f"FAIL {rel}: " + "；".join(detail))
    return (not failures), lines


def cmd_audit_constraints(root: Path) -> int:
    ok, lines = audit_constraints(root)
    for ln in lines:
        print(ln)
    print(f"[audit-constraints] root={root.resolve()} VERDICT: {'PASS' if ok else 'FAIL'}（{len(lines)} 件）")
    return 0 if ok else FAIL_RC


# --------------------------------------------------------------------------- #
# 自检（4 组证据矩阵用例 + 反例 1 约束审计）
# --------------------------------------------------------------------------- #
_MATRIX_HEAD = (
    "# 交付：示例\n\n## Evidence Matrix\n\n"
    "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
    "|---|---|---|---|---|---|---|\n"
    "| E1 | `.venv/bin/python -V` | Python 3.14.10 | `x` | 1 | 1 | `00000000000000000000000000000000` |\n"
)


def _doc_with_row(row: str) -> str:
    return _MATRIX_HEAD + row + "\n"


ROWS = {
    "3.14.10_PASS": "| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | `—` | — | — | — |",
    "3.12.3_FAIL": "| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.12.3 | `—` | — | — | — |",
    "missing_row_FAIL": "",
    "malformed_FAIL": "| 解释器 | 只有三列 | 3.14.10 |",
    "anti_example_no_version_FAIL": "| 解释器 | `python --version` | python --version | `—` | — | — | — |",
}


def cmd_selftest() -> int:
    expected = {
        "3.14.10_PASS": 0,
        "3.12.3_FAIL": FAIL_RC,
        "missing_row_FAIL": FAIL_RC,
        "malformed_FAIL": FAIL_RC,
        "anti_example_no_version_FAIL": FAIL_RC,
    }
    all_ok = True
    with tempfile.TemporaryDirectory(prefix="dsdev729_selftest_") as td:
        for name, row in ROWS.items():
            doc = Path(td) / f"{name}.md"
            doc.write_text(_doc_with_row(row) if row else _MATRIX_HEAD, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), str(doc)],
                capture_output=True, text=True, check=False)
            verdict = (proc.stdout.strip().splitlines() or [""])[-1]
            ok = proc.returncode == expected[name]
            all_ok = all_ok and ok
            print(f"[selftest] case={name} rc={proc.returncode} expect={expected[name]} "
                  f"{'OK' if ok else 'MISMATCH'} | {verdict}")
    print(f"[selftest] VERDICT: {'PASS' if all_ok else 'FAIL'}（4 组必测 + 反例 3，共 5 例）")
    return 0 if all_ok else FAIL_RC


def cmd_selftest_constraints() -> int:
    """反例 1：只改模板不改启动词/agents → 审计 FAIL；9 件齐备 → PASS。"""
    with tempfile.TemporaryDirectory(prefix="dsdev729_constraints_") as td:
        root = Path(td)
        for rel in TARGET_FILES:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if rel == "scripts/dispatch_template.md":
                dst.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")
            else:
                dst.write_text("# 旧启动词（未加 Python 解释器硬约束）\n", encoding="utf-8")
        ok_bad, _ = audit_constraints(root)
        print(f"[selftest-constraints] fixture=only_template_updated verdict={'PASS' if ok_bad else 'FAIL'} "
              f"(expect FAIL)")
        # 再把 9 件全部用仓库现文件填充 → 应 PASS
        for rel in TARGET_FILES:
            dst = root / rel
            dst.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")
        ok_good, _ = audit_constraints(root)
        print(f"[selftest-constraints] fixture=all_9_updated verdict={'PASS' if ok_good else 'FAIL'} "
              f"(expect PASS)")
        ok = (not ok_bad) and ok_good
    print(f"[selftest-constraints] VERDICT: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else FAIL_RC


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DEV-729 解释器版本/唤醒 PATH/硬约束机检")
    ap.add_argument("deliverable", nargs="?", help="交付件路径（默认模式：读证据矩阵 解释器 行）")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--selftest", action="store_true", help="证据矩阵解释器行 4 组用例 + 反例")
    ap.add_argument("--verify-spawn-env", action="store_true", help="验证 queue_monitor._spawn_env PATH 前置")
    ap.add_argument("--audit-constraints", action="store_true", help="审计 9 件硬约束条文落地")
    ap.add_argument("--selftest-constraints", action="store_true", help="反例 1 约束审计自检")
    ap.add_argument("--root", default=str(REPO), help="仓库根（配合 --audit-constraints / --verify-spawn-env）")
    a = ap.parse_args()
    root = Path(a.root)

    if a.selftest:
        return cmd_selftest()
    if a.selftest_constraints:
        return cmd_selftest_constraints()
    if a.verify_spawn_env:
        return verify_spawn_env(root)
    if a.audit_constraints:
        return cmd_audit_constraints(root)
    if not a.deliverable:
        ap.error("须给交付件路径，或使用 --selftest / --verify-spawn-env / --audit-constraints")
    ok, detail = check_deliverable_file(Path(a.deliverable))
    return _emit(ok, detail, a.json)


if __name__ == "__main__":
    sys.exit(main())
