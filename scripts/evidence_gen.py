#!/usr/bin/env python3
"""scripts/evidence_gen.py —— 证据生成器（证据不手写，矩阵由实跑生成）

执行角色只写验收命令清单，本工具逐条实跑并生成合规 Evidence Matrix：
命令、输出摘要、产物路径、mtime、size、MD5 全部来自实跑实物，不手写、
不抄数。生成的矩阵可直接粘贴/拼接进交付件，并能过 evidence_precheck
机检（E1..En 顺序编号、七列、产物指纹与实物一致、rc 记录在摘要与产物中）。

命令清单格式（JSON 或 YAML，列表；或 {"commands": [...]}）：
  [
    {"tag": "A1", "command": ".venv/bin/python -m pytest tests/test_x.py -q"},
    {"tag": "A2", "command": "grep -n foo scripts/bar.py", "artifact": "evidence/A2.txt"},
    {"command": "git diff --stat", "timeout": 30}
  ]
  - tag 可选：原标签记入输出摘要与产物文件名；矩阵 E 项按顺序编 E1..En。
  - command 必填：在仓库根以 shell 执行（超时可配，单条 timeout 覆盖全局）。
  - artifact 可选：产物文件路径（相对仓库根）；缺省 evidence/<tag或E项>.txt。
    产物内容 = 命令 + rc + stdout + stderr 全文留痕。

用法：
  .venv/bin/python scripts/evidence_gen.py --commands cmds.json \\
      --out evidence_matrix.md [--artifact-dir evidence] [--timeout 120] \\
      [--repo-root .] [--allow-nonzero]
  .venv/bin/python scripts/evidence_gen.py --commands cmds.yaml --out -   # 矩阵打到 stdout

退出码：0=全部命令 rc=0（或 --allow-nonzero）；1=有命令 rc≠0/超时（矩阵
照常生成，rc 如实记录）；2=用法/清单错误。交付前一条自检（跑命令→生成
矩阵→precheck→引用核验）见 scripts/delivery_selfcheck.py。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MATRIX_HEADER = "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |"
MATRIX_SEP = "|---|---|---|---|---|---|---|"


def load_commands(path: Path) -> list[dict]:
    """读 JSON/YAML 命令清单，校验结构。返回 [{tag?, command, artifact?, timeout?}]。"""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # noqa: PLC0415  # 仓库 .venv 自带；缺失时给明确报错
        except ImportError as e:
            raise ValueError(f"YAML 清单需要 PyYAML（请用 .venv/bin/python 运行）：{e}") from e
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("commands")
    if not isinstance(data, list) or not data:
        raise ValueError("命令清单须为非空列表（或 {\"commands\": [...]}）")
    items: list[dict] = []
    for i, item in enumerate(data, 1):
        if isinstance(item, str):
            item = {"command": item}
        if not isinstance(item, dict) or not str(item.get("command", "")).strip():
            raise ValueError(f"清单第 {i} 项缺 command：{item!r}")
        items.append(item)
    return items


def _md5_of(path: Path) -> str:
    h = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _cell(text: str) -> str:
    """矩阵单元格转义：换行压平、竖线换全角（原命令全文在产物文件留痕）。"""
    return re.sub(r"\s+", " ", text).replace("|", "│").strip()


def run_one(item: dict, index: int, repo_root: Path, artifact_dir: Path,
            default_timeout: float) -> dict:
    """实跑一条命令，写产物，返回矩阵行数据。超时记 rc=124。"""
    tag = str(item.get("tag") or f"E{index}")
    command = str(item["command"])
    timeout = float(item.get("timeout") or default_timeout)
    if item.get("artifact"):
        artifact = Path(str(item["artifact"]))
        if not artifact.is_absolute():
            artifact = repo_root / artifact
    else:
        safe_tag = re.sub(r"[^\w.-]+", "_", tag)
        artifact = artifact_dir / f"{safe_tag}.txt"
        if not artifact.is_absolute():
            artifact = repo_root / artifact
    artifact.parent.mkdir(parents=True, exist_ok=True)

    started = time.time()
    try:
        proc = subprocess.run(command, shell=True, cwd=repo_root, timeout=timeout,
                              capture_output=True, text=True, errors="replace")
        rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        rc = 124
        stdout = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = ((e.stderr or b"").decode("utf-8", "replace") if isinstance(e.stderr, bytes) else (e.stderr or "")) \
            + f"\n[evidence_gen] 超时 {timeout}s 已终止"
    elapsed = time.time() - started

    body = (f"$ {command}\nrc={rc}\n"
            f"--- stdout ---\n{stdout}"
            + ("" if stdout.endswith("\n") or not stdout else "\n")
            + f"--- stderr ---\n{stderr}"
            + ("" if stderr.endswith("\n") or not stderr else "\n"))
    artifact.write_text(body, encoding="utf-8")
    st = artifact.stat()
    try:
        artifact_disp = str(artifact.relative_to(repo_root))
    except ValueError:
        artifact_disp = str(artifact)
    first_line = next((ln.strip() for ln in stdout.splitlines() if ln.strip()), "")
    if not first_line:
        first_line = next((ln.strip() for ln in stderr.splitlines() if ln.strip()), "（无输出）")
    summary = f"[{tag}] rc={rc}，{elapsed:.1f}s，首行：{first_line[:120]}"
    return {"e_tag": f"E{index}", "tag": tag, "command": command, "rc": rc,
            "summary": summary, "artifact": artifact, "artifact_disp": artifact_disp,
            "mtime": int(st.st_mtime), "size": st.st_size, "md5": _md5_of(artifact)}


def generate(items: list[dict], repo_root: Path, artifact_dir: Path,
             default_timeout: float) -> tuple[str, list[dict]]:
    """逐条实跑并生成 Evidence Matrix markdown 片段。返回 (片段, 行数据)。"""
    rows = [run_one(item, i, repo_root, artifact_dir, default_timeout)
            for i, item in enumerate(items, 1)]
    lines = ["## Evidence Matrix", "", MATRIX_HEADER, MATRIX_SEP]
    for r in rows:
        lines.append(
            f"| {r['e_tag']} | {_cell(r['command'])} | {_cell(r['summary'])} "
            f"| {r['artifact_disp']} | {r['mtime']} | {r['size']} | {r['md5']} |")
    return "\n".join(lines) + "\n", rows


def splice_matrix(delivery_text: str, matrix_md: str) -> str:
    """把生成矩阵拼入交付件：替换已有 ## Evidence Matrix 段（至下一 ## 标题），无则文末追加。"""
    m = re.search(r"^##\s+Evidence Matrix.*$", delivery_text, re.M)
    if not m:
        return delivery_text.rstrip() + "\n\n" + matrix_md
    nxt = re.search(r"^##\s+", delivery_text[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(delivery_text)
    return delivery_text[:m.start()] + matrix_md.rstrip() + "\n\n" + delivery_text[end:].lstrip("\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="证据生成器：实跑验收命令清单，生成合规 Evidence Matrix（不手写矩阵）")
    ap.add_argument("--commands", required=True, help="命令清单 JSON/YAML：[{tag,command,artifact?}]")
    ap.add_argument("--out", default="-", help="矩阵片段输出文件（- = stdout，缺省）")
    ap.add_argument("--artifact-dir", default="evidence",
                    help="产物目录（相对仓库根，缺省 evidence；单条 artifact 可覆盖）")
    ap.add_argument("--repo-root", default=str(REPO_ROOT), help="仓库根（命令执行 cwd）")
    ap.add_argument("--timeout", type=float, default=120, help="单条命令超时秒（缺省 120）")
    ap.add_argument("--allow-nonzero", action="store_true",
                    help="命令 rc≠0 仍退 0（预期失败类验收项；rc 照常如实记录）")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    try:
        items = load_commands(Path(args.commands))
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"[evidence_gen] 清单错误：{e}", file=sys.stderr)
        return 2
    matrix_md, rows = generate(items, repo_root, Path(args.artifact_dir), args.timeout)
    for r in rows:
        print(f"[evidence_gen] {r['e_tag']} [{r['tag']}] rc={r['rc']} "
              f"产物 {r['artifact_disp']} size={r['size']} md5={r['md5']}",
              file=sys.stderr)
    if args.out == "-":
        print(matrix_md, end="")
    else:
        out = Path(args.out)  # 相对当前目录（产物路径才相对仓库根）
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(matrix_md, encoding="utf-8")
        print(f"[evidence_gen] 矩阵已写 {out}（{len(rows)} 行）", file=sys.stderr)
    bad = [r for r in rows if r["rc"] != 0]
    if bad and not args.allow_nonzero:
        print(f"[evidence_gen] {len(bad)} 条命令 rc≠0："
              + ", ".join(f"{r['e_tag']} rc={r['rc']}" for r in bad), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
