#!/usr/bin/env python3
"""scripts/form_precheck.py —— 交付件形式件 seal 前机检（DS-DEV-734，attempt 4 返工）

按 2026-12-30 用户新口径（纲领/05 §十二 + 派单 §三-C）三档处理，不再 fail-closed：

  档1 可自动补正（自动改写交付件副本 + 打印「补正项 + 改前/改后」，补正后该项 PASS）：
    - `### Evidence Matrix` / `## Evidence Matrix（…）` → 精确 `## Evidence Matrix`
    - 缺 `解释器` 行 → 以 `.venv/bin/python` 实测版本补写该行（产物列留「待受理人补」占位）
    - `解释器` 行版本 ≠ 实测 → 以实测版本改写该行版本 token
  档2 提示不阻断（打印「提示受理人补正」清单，不改 rc、不阻断 rc=0，不进退回重投循环）：
    - 三必答字段缺失、patch 无新增文件、交付路径越界
  档3 红线（不得自动改写）：证据数字（E1–E5 等）与实质内容、patch、证据件一律不自动改。

五项机检（标题/解释器行/三必答/patch 新增/路径范围）判据同派单 §三 C1：
  退出码 rc=0 = 可受理（全过或已自动补正完毕，或仅存在提示不阻断项）；
  rc=1 = 工具级硬错误（交付件/patch 不存在或读取失败）。
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"

# 三必答字段（与 `scripts/queue_ticket.py` 的 THREE_ANSWERS 同口径，避免预检 PASS 而 seal FAIL）
MANDATORY_FIELDS = ("数据口径声明", "指标来源声明", "未成交·未执行记录声明")
# 路径越界：主仓绝对路径前缀 / 路径段 ../
ABS_PREFIX = "/home/super/"
DOTDOT_RE = re.compile(r"(?:^|[\s\n`\"'（(\[{])\.\./")

# 标题归一（R1）：`### Evidence Matrix` / `Evidence Matrix（…）`（含 `### Evidence Matrix（…）`）
# 不匹配 `## Evidence Matrix 附注`（空格后缀，非 R1 列举，留给提示档）
HEADING_RE = re.compile(r"^#{2,3}\s+Evidence Matrix\b(?:（.*）)?$", re.M)
EXACT_HEADING = "## Evidence Matrix"
# 解释器行补写时产物路径/size/MD5 等证据列的占位（红线：不代写证据数字）
PENDING_PLACEHOLDER = "（待受理人补）"
# 解释器行标准命令（与证据矩阵规范一致）
INTERPRETER_CMD = '.venv/bin/python -c "import sys;print(sys.version)"'


def _load_interpreter_check():
    """复用 scripts/interpreter_version_check.py（不重写解释器行判定）。"""
    path = SCRIPTS / "interpreter_version_check.py"
    spec = importlib.util.spec_from_file_location("interpreter_version_check", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _real_interpreter_version() -> str:
    """以 `.venv/bin/python` 实测版本（如 `3.14.10`）。

    脚本可能在主仓或 worktree 运行：从脚本目录向上找第一个含 `.venv/bin/python` 的目录
    （worktree 本身无 `.venv`，.venv 只随主仓；向上回溯可命中主仓）。
    """
    py = None
    for parent in Path(__file__).resolve().parents:
        cand = parent / ".venv/bin/python"
        if cand.exists():
            py = cand
            break
    if py is None:
        raise RuntimeError("找不到 `.venv/bin/python`（主仓 .venv 未就位）")
    r = subprocess.run(
        [str(py), "-c", "import sys;print(sys.version)"],
        capture_output=True, text=True, timeout=30,
    )
    if r.returncode != 0:
        raise RuntimeError(f".venv/bin/python 实测版本失败: {r.stderr.strip()}")
    first = r.stdout.splitlines()[0].strip()
    ver = first.split()[0] if first else ""
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        raise RuntimeError(f".venv/bin/python 实测版本非法: {first!r}")
    return ver


def _find_exact_heading(lines: list[str]) -> int | None:
    for i, ln in enumerate(lines):
        if ln.strip() == EXACT_HEADING:
            return i
    return None


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def _is_interpreter_row(line: str) -> bool:
    cells = _split_row(line)
    if not cells:
        return False
    return cells[0].replace("`", "").replace("*", "").strip() == "解释器"


# ---------------------------------------------------------------------------
# 档1：可自动补正（纯形式项；自动改写交付件文本，返回 (new_text, fixes)）
#   fix = (项名, 改前描述, 改后描述)
# ---------------------------------------------------------------------------

def autofix_heading(text: str) -> tuple[str, list[tuple[str, str, str]]]:
    """标题级别/后缀归一为精确 `## Evidence Matrix`。"""
    fixes: list[tuple[str, str, str]] = []
    out = []
    changed = False
    for ln in text.splitlines(keepends=True):
        stripped = ln.rstrip("\n")
        if HEADING_RE.match(stripped) and stripped.strip() != EXACT_HEADING:
            before = stripped.strip()
            fixes.append(("Evidence Matrix 标题", before, EXACT_HEADING))
            nl = "\n" if ln.endswith("\n") else ""
            out.append(EXACT_HEADING + nl)
            changed = True
        else:
            out.append(ln)
    if not changed:
        return text, fixes
    return "".join(out), fixes


def autofix_interpreter(text: str, real_ver: str) -> tuple[str, list[tuple[str, str, str]]]:
    """缺 `解释器` 行 → 补写（实测版本，产物列占位）；版本列缺失或版本不符 → 改写版本列。

    返回 (new_text, fixes)；无法定位 E 表 / 行缺失但表结构不完整 → (原文本, [])。
    """
    ivc = _load_interpreter_check()
    lines = text.splitlines(keepends=True)
    start = _find_exact_heading(lines)
    if start is None:
        return text, []

    row_idx = None
    row_cells: list[str] | None = None
    for i in range(start + 1, len(lines)):
        s = lines[i].strip()
        if s.startswith("#"):
            break
        if not s.startswith("|"):
            continue
        if _is_interpreter_row(lines[i]):
            row_idx, row_cells = i, _split_row(lines[i])
            break

    if row_idx is None:
        # 行缺失 → 补写占位行（命令+版本，产物列待补）
        return _autofix_insert_interpreter_row(lines, start, real_ver)

    # 行存在：版本列（第 3 列）必须有值且含版本 token
    if len(row_cells) < 3:
        return text, []
    if not row_cells[2]:
        # 版本列空 → 补实测版本（行结构保留）
        new_cells = list(row_cells)
        new_cells[2] = f"`{real_ver}`"
        nl = "\n" if lines[row_idx].endswith("\n") else ""
        lines[row_idx] = "| " + " | ".join(new_cells) + " |" + nl
        return "".join(lines), [(
            "解释器行版本", "版本列空", f"版本 {real_ver}（.venv/bin/python 实测）",
        )]
    versions = ivc.VERSION_TOKEN_RE.findall(row_cells[2])
    if not versions:
        return text, []
    old_ver = versions[0]
    if old_ver == real_ver:
        return text, []
    # 版本不符 → 改写版本 token（其余列原样）
    new_summary = ivc.VERSION_TOKEN_RE.sub(real_ver, row_cells[2], count=1)
    new_cells = list(row_cells)
    new_cells[2] = new_summary
    nl = "\n" if lines[row_idx].endswith("\n") else ""
    lines[row_idx] = "| " + " | ".join(new_cells) + " |" + nl
    return "".join(lines), [(
        "解释器行版本", f"版本 {old_ver}", f"版本 {real_ver}（.venv/bin/python 实测）",
    )]


def _autofix_insert_interpreter_row(
    lines: list[str], start: int, real_ver: str,
) -> tuple[str, list[tuple[str, str, str]]]:
    """在 E 表首个数据行前（表头分隔行后）插入完整 `解释器` 行。"""
    insert_at = None
    for i in range(start + 1, len(lines)):
        s = lines[i].strip()
        if s.startswith("#"):
            break
        if s.startswith("|"):
            cells = _split_row(s)
            if cells and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
                insert_at = i + 1
                break
    if insert_at is None:
        return "".join(lines), []
    new_row = (
        f"| 解释器 | {INTERPRETER_CMD} | `{real_ver}` | "
        f"{PENDING_PLACEHOLDER} | {PENDING_PLACEHOLDER} | "
        f"{PENDING_PLACEHOLDER} | {PENDING_PLACEHOLDER} |\n"
    )
    lines.insert(insert_at, new_row)
    return "".join(lines), [(
        "解释器行（缺）", "缺 `解释器` 行",
        f"补写 `解释器` 行（版本 {real_ver}，产物列待受理人补）",
    )]


# ---------------------------------------------------------------------------
# 五检
# ---------------------------------------------------------------------------

def check_exact_heading(text: str) -> tuple[bool, str]:
    lines = text.splitlines()
    if _find_exact_heading(lines) is None:
        return False, "缺精确标题 `## Evidence Matrix`（`### Evidence Matrix` / `## Evidence Matrix（…）` 均判缺）"
    return True, "精确标题 `## Evidence Matrix` 在位"


def check_interpreter(text: str) -> tuple[bool, str]:
    ivc = _load_interpreter_check()
    return ivc.check_deliverable_text(text)


def check_mandatory_fields(text: str) -> tuple[bool, str]:
    """与 seal 同口径：三个子串必须出现在交付件正文。"""
    missing = [f for f in MANDATORY_FIELDS if f not in text]
    if missing:
        return False, "缺三必答字段：" + "、".join(missing)
    return True, "三必答三字段在位"


def check_patch_new_file(patch_text: str) -> tuple[bool, str]:
    if "/dev/null" in patch_text or "new file mode" in patch_text:
        return True, "patch 含新增文件"
    return False, "patch 无新增文件（仅改存量文件，须含 `--- /dev/null` 或 `new file mode`）"


def check_path_scope(text: str) -> tuple[bool, str]:
    if ABS_PREFIX in text:
        return False, f"交付件含主仓绝对路径 `{ABS_PREFIX}`（须相对仓库根）"
    if DOTDOT_RE.search(text):
        return False, "交付件含 `../` 路径段（须相对仓库根）"
    return True, "交付件路径未越出仓库根"


# 五检顺序。可自动补正项：1/5、2/5（补正后 PASS）。提示不阻断项：3/5、4/5、5/5。
CHECKS = (
    ("1/5 精确标题", check_exact_heading),
    ("2/5 解释器行", check_interpreter),
    ("3/5 三必答字段", check_mandatory_fields),
    ("4/5 patch 新增文件", check_patch_new_file),
    ("5/5 路径范围", check_path_scope),
)


def run_checks(delivery_text: str, patch_text: str) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []
    for name, fn in CHECKS:
        if name.startswith("4/5"):
            ok, detail = check_patch_new_file(patch_text)
        else:
            ok, detail = fn(delivery_text)
        results.append((name, ok, detail))
    return results


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="交付件形式件 seal 前机检（2026-12-30 新口径：可自动补正 / 提示不阻断 / 红线不代改）"
    )
    ap.add_argument("--delivery", required=True, help="交付件 .md 路径（可自动补正项会就地改写该文件）")
    ap.add_argument("--patch", required=True, help="patch 文件路径（红线：不自动改）")
    args = ap.parse_args(argv)

    delivery = Path(args.delivery)
    patch = Path(args.patch)
    if not delivery.exists():
        print(f"[form_precheck] 交付件不存在：{delivery}")
        return 1
    if not patch.exists():
        print(f"[form_precheck] patch 不存在：{patch}")
        return 1

    try:
        real_ver = _real_interpreter_version()
    except RuntimeError as e:
        print(f"[form_precheck] {e}")
        return 1

    delivery_text = delivery.read_text(encoding="utf-8", errors="surrogateescape")
    patch_text = patch.read_text(encoding="utf-8", errors="surrogateescape")

    # --- 档1：可自动补正（自动改写交付件副本） ---
    # 先标题归一（标题须精确才能定位 E 表），再处理解释器行（改写/补写）。
    all_fixes: list[tuple[str, str, str]] = []
    new_text, fixes = autofix_heading(delivery_text)
    if fixes:
        delivery_text = new_text
        all_fixes.extend(fixes)
    new_text, fixes = autofix_interpreter(delivery_text, real_ver)
    if fixes:
        delivery_text = new_text
        all_fixes.extend(fixes)

    if all_fixes:
        delivery.write_text(delivery_text, encoding="utf-8", errors="surrogateescape")

    for idx, (item, before, after) in enumerate(all_fixes, 1):
        print(f"[form_precheck] 自动补正 {idx}: {item} [{before}] → [{after}]")

    # --- 五检（补正后文本） ---
    results = run_checks(delivery_text, patch_text)
    hint_items: list[str] = []
    for name, ok, detail in results:
        if ok:
            mark = "PASS"
        else:
            # 档2：不可自动补正（含可自动补正项补正后仍 FAIL）→ 提示受理人，不阻断
            mark = "提示受理人补正"
            hint_items.append(f"{name}: {detail}")
        print(f"[form_precheck] {name}: {mark} - {detail}")

    if hint_items:
        print("[form_precheck] 提示受理人补正清单（不阻断，rc=0）:")
        for it in hint_items:
            print(f"  - {it}")

    # 返工指令 §十六：提示不阻断档不改 rc、不阻断（rc 仍 0）。rc=1 仅工具级硬错误。
    print("[form_precheck] rc=0（不阻断，可受理）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
