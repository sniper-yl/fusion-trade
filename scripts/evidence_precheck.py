#!/usr/bin/env python3
"""scripts/evidence_precheck.py —— 证据机检前置（seal 前自动验，治本第 2 件）

seal 前对交付件 Evidence Matrix 逐项机检，不齐当场退回、不进粗评：

  硬拦（exit 1 + 逐项清单，证据缺失/数字不一致，05 §十二红线）：
    - 无 Evidence Matrix / 无 E1–E5 行 / E 项重复
    - 每行命令为空、占位，或非可执行命令（纯中文描述，如「A3 一致性核验（…）」）
    - 每行输出摘要为空/占位
    - 每行产物路径为空/占位/—、实物不存在或是目录
    - size / MD5 格式非法，或与实物重算不一致
    - 每行无 rc 记录（输出摘要与产物文本中均无 `rc=<数字>`）
  提示不硬拦（05 §十二纯形式缺项，受理人补齐并台账登记）：
    - `## Evidence Matrix` 标题级别/后缀不精确、三必答字段缺失
      （复用 scripts/form_precheck.py 的判定，不重造）
    - mtime 与实物不一致但 size/MD5 一致（疑似拷贝触碰，受理人核）
    - 输出摘要明示 rc≠0（须受理人核说明/复跑证据，见派单模板 §六）

用法：
  .venv/bin/python scripts/evidence_precheck.py --delivery <交付件.md> \
      [--repo-root <仓库根>] [--outbox-dir <outbox/单号.次数 目录>]
  .venv/bin/python scripts/evidence_precheck.py --outbox-dir <目录> --tid <单号> --role <角色>

退出码：0 = 放行（可带提示清单）；1 = 硬拦（清单逐项指出哪项）；2 = 用法错误。
queue_ticket.py cmd_seal 以钩子方式调用 check_evidence()，逻辑只此一份。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MATRIX_HEADER = ("E 项", "命令", "输出摘要", "产物路径", "mtime", "size", "MD5")
REQUIRED_E = tuple(f"E{k}" for k in range(1, 6))
PLACEHOLDER_RE = re.compile(r"\bTBD\b|待填|占位|见下|见\s*log|xx:xx|^[-—–]+$|^[（(].*[）)]$", re.I)
RC_RE = re.compile(r"\brc\s*=\s*(-?\d+)|\bexit(?:\s+code)?\s*[:=]\s*(-?\d+)|\breturncode\s*[:=]\s*(-?\d+)", re.I)
# 可执行命令判据：含已知工具/解释器/脚本路径/env 前缀之一即算命令；
# 纯中文描述（无任何 ASCII 命令 token）判为非命令。
COMMAND_TOKEN_RE = re.compile(
    r"(\.venv/bin/python|python3?\b|pytest\b|grep\b|git\b|sqlite3\b|bash\b|sh\b|"
    r"ls\b|cat\b|stat\b|md5sum\b|sha256sum\b|diff\b|curl\b|find\b|wc\b|head\b|tail\b|"
    r"PYTHONPATH=|[A-Z_]+=\S+\s+\S|[\w./-]+\.py\b|[\w./-]+\.sh\b|\./\S|scripts/\S|"
    r"orchestrator/\S|\.venv/\S)"
)
RC_SCAN_MAX_BYTES = 2_000_000


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def parse_matrix(text: str) -> tuple[list[list[str]], bool, bool]:
    """返回 (E 行列表, 有 Evidence Matrix 字样, 七列表头合规)。

    表体界定与 queue_ticket._check_matrix 同口径：表头后至下一个标题间的表格行；
    无合规表头时退化为全文扫描七列 E 行（表头问题归形式提示，不掩盖证据行）。
    """
    lines = text.split("\n")
    has_matrix = any("Evidence Matrix" in ln for ln in lines)
    header_idx = None
    for i, ln in enumerate(lines):
        if "Evidence Matrix" in ln:
            for j in range(i, min(i + 8, len(lines))):
                cols = _split_row(lines[j])
                if len(cols) == 7 and all(h in cols for h in MATRIX_HEADER):
                    header_idx = j
                    break
            if header_idx is not None:
                break
    rows: list[list[str]] = []
    if header_idx is not None:
        for ln in lines[header_idx + 1:]:
            s = ln.strip()
            if s.startswith("#"):
                break
            cols = _split_row(ln)
            if len(cols) == 7 and re.fullmatch(r"E\d+", cols[0]):
                rows.append(cols)
    else:
        for ln in lines:
            cols = _split_row(ln)
            if len(cols) == 7 and re.fullmatch(r"E\d+", cols[0]):
                rows.append(cols)
    return rows, has_matrix, header_idx is not None


def _form_hints(text: str) -> list[str]:
    """纯形式缺项提示（05 §十二）：复用 form_precheck 判定，失败只提示不硬拦。"""
    hints: list[str] = []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import form_precheck  # noqa: PLC0415  # 同目录复用，避免重造判定
        for name, fn in (("Evidence Matrix 标题", form_precheck.check_exact_heading),
                         ("三必答字段", form_precheck.check_mandatory_fields)):
            ok, detail = fn(text)
            if not ok:
                hints.append(f"[形式·05§十二] {name}：{detail}（受理人补齐并台账登记，不硬拦）")
    except Exception as e:  # noqa: BLE001  # 提示档故障不得掩盖证据硬检
        hints.append(f"[形式·05§十二] form_precheck 复用失败（仅提示档受影响）：{e}")
    return hints


def _resolve_artifact(raw: str, repo_root: Path, outbox_dir: Path | None,
                      delivery_dir: Path) -> Path | None:
    """产物路径解析：取首个反引号/空白 token，依次按绝对路径、仓库根、outbox、交付件目录找实物。"""
    token = raw.strip()
    m = re.search(r"`([^`]+)`", token)
    if m:
        token = m.group(1).strip()
    else:
        token = token.split()[0].strip("`，,；;") if token.split() else ""
    if not token or "*" in token:
        return None
    p = Path(token)
    cands = [p] if p.is_absolute() else [repo_root / p, delivery_dir / p]
    if outbox_dir is not None and not p.is_absolute():
        cands.insert(1, outbox_dir / p)
    for c in cands:
        if c.exists():
            return c
    return None


def _md5_of(path: Path) -> str:
    h = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_evidence(delivery: Path, repo_root: Path | None = None,
                   outbox_dir: Path | None = None) -> tuple[list[str], list[str]]:
    """返回 (硬拦清单, 提示清单)。硬拦非空 = seal 前退回、不进粗评。"""
    repo_root = repo_root or REPO_ROOT
    hard: list[str] = []
    if not delivery.is_file():
        return [f"交付件不存在：{delivery}"], []
    text = delivery.read_text(encoding="utf-8", errors="replace")
    hints = _form_hints(text)

    rows, has_matrix, header_ok = parse_matrix(text)
    if not has_matrix:
        hard.append("无 '## Evidence Matrix' 段（证据缺失）")
        return hard, hints
    if not header_ok:
        if rows:
            hints.append("[形式·05§十二] Evidence Matrix 七列表头不合规（受理人补齐，不硬拦；E 行已按七列解析）")
        else:
            hard.append("Evidence Matrix 后无合规七列表头且无可解析 E 行（证据缺失）")
            return hard, hints

    tags = [r[0] for r in rows]
    for tag in REQUIRED_E:
        if tag not in tags:
            hard.append(f"{tag} 行缺失（E1–E5 逐项须有产物路径）")
    for tag in sorted({t for t in tags if tags.count(t) > 1}):
        hard.append(f"{tag} 行重复出现 {tags.count(tag)} 次")

    for tag, cmd, summary, path_raw, mtime_s, size_s, md5_s in rows:
        # 命令：非空、非占位、须是可执行命令而非描述
        if not cmd or PLACEHOLDER_RE.search(cmd.strip("` ")):
            hard.append(f"{tag} 命令为空/占位：{cmd!r}")
        elif not COMMAND_TOKEN_RE.search(cmd):
            hard.append(f"{tag} 命令非可执行命令（疑似文字描述，须贴真实命令）：{cmd!r}")
        # 输出摘要
        if not summary or PLACEHOLDER_RE.search(summary):
            hard.append(f"{tag} 输出摘要为空/占位：{summary!r}")
        # 产物路径与实物重算
        artifact: Path | None = None
        if not path_raw or PLACEHOLDER_RE.search(path_raw.strip("` ")):
            hard.append(f"{tag} 产物路径为空/占位：{path_raw!r}")
        else:
            artifact = _resolve_artifact(path_raw, repo_root, outbox_dir, delivery.parent)
            if artifact is None:
                hard.append(f"{tag} 产物实物不存在：{path_raw!r}（按仓库根/outbox/交付件目录均未找到）")
            elif artifact.is_dir():
                hard.append(f"{tag} 产物路径是目录而非文件：{path_raw!r}")
                artifact = None
        if artifact is not None:
            real_size = artifact.stat().st_size
            if not re.fullmatch(r"\d+", size_s) or int(size_s) <= 0:
                hard.append(f"{tag} size 非正整数：{size_s!r}（实物 {real_size}）")
            elif int(size_s) != real_size:
                hard.append(f"{tag} size 与实物不一致：矩阵 {size_s} ≠ 实算 {real_size}（{artifact}）")
            if not re.fullmatch(r"[0-9a-f]{32}", md5_s) or md5_s == "0" * 32:
                hard.append(f"{tag} MD5 非法/全零：{md5_s!r}")
            else:
                real_md5 = _md5_of(artifact)
                if real_md5 != md5_s:
                    hard.append(f"{tag} MD5 与实物不一致：矩阵 {md5_s} ≠ 实算 {real_md5}（{artifact}）")
            if re.fullmatch(r"\d+", mtime_s) and int(mtime_s) != int(artifact.stat().st_mtime):
                hints.append(f"{tag} mtime 与实物不一致（矩阵 {mtime_s} ≠ 实物 "
                             f"{int(artifact.stat().st_mtime)}），size/MD5 以重算为准，受理人核是否拷贝触碰")
        # rc 记录：输出摘要或产物文本中至少一处
        rc_vals = [next(g for g in m.groups() if g is not None) for m in RC_RE.finditer(summary)]
        if not rc_vals and artifact is not None and artifact.stat().st_size <= RC_SCAN_MAX_BYTES:
            body = artifact.read_bytes().decode("utf-8", errors="replace")
            rc_vals = [next(g for g in m.groups() if g is not None) for m in RC_RE.finditer(body)]
        if not rc_vals:
            hard.append(f"{tag} 无 rc 记录（输出摘要与产物文本均无 rc=<数字>，验收项须命令+输出+rc）")
        elif any(v != "0" for v in rc_vals) and RC_RE.search(summary):
            hints.append(f"{tag} 输出摘要含 rc≠0（{rc_vals}），受理人核说明/复跑证据（派单模板 §六）")
    return hard, hints


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="证据机检前置：seal 前验 Evidence Matrix 逐项产物/size/MD5/rc")
    ap.add_argument("--delivery", default=None, help="交付件 .md 路径")
    ap.add_argument("--outbox-dir", default=None, help="outbox/<单号>.<次数> 目录（产物相对路径解析 + 无 --delivery 时找主交付件）")
    ap.add_argument("--tid", default=None, help="单号（与 --outbox-dir 联用找主交付件）")
    ap.add_argument("--role", default=None, help="角色 dev/qa/de/ar（找主交付件前缀）")
    ap.add_argument("--repo-root", default=str(REPO_ROOT), help="仓库根（产物相对路径基准）")
    args = ap.parse_args(argv)

    outbox_dir = Path(args.outbox_dir) if args.outbox_dir else None
    delivery = Path(args.delivery) if args.delivery else None
    if delivery is None:
        if outbox_dir is None or not args.tid:
            ap.error("须给 --delivery，或 --outbox-dir + --tid")
        prefix = {"qa": "复核报告", "ar": "裁定"}.get(args.role or "", "交付")
        cands = sorted(outbox_dir.glob(f"{prefix}-{args.tid}-*.md"))
        if not cands:
            print(f"[evidence_precheck] 硬拦：{outbox_dir} 下无主交付件 {prefix}-{args.tid}-*.md")
            return 1
        delivery = cands[0]

    hard, hints = check_evidence(delivery, Path(args.repo_root), outbox_dir)
    for h in hints:
        print(f"[evidence_precheck] 提示：{h}")
    if hard:
        print(f"[evidence_precheck] 硬拦 {len(hard)} 项（{delivery.name}）→ seal 前退回、不进粗评：")
        for i, item in enumerate(hard, 1):
            print(f"  {i}. {item}")
        return 1
    print(f"[evidence_precheck] 放行：{delivery.name} Evidence Matrix 逐项产物/size/MD5/rc 机检通过"
          + (f"（提示 {len(hints)} 项，受理人补齐）" if hints else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
