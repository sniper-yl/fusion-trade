#!/usr/bin/env python3
"""scripts/delivery_selfcheck.py —— 交付前自检一条命令（机检化清单）

把交付前自检收成一条入口，执行角色 seal 前跑它，全绿再 seal：
  ① 实跑验收命令清单（evidence_gen）→ 写产物 + 生成 Evidence Matrix
  ② （可选）把生成矩阵拼入交付件（--write-matrix-into-delivery，替换旧段）
  ③ evidence_precheck：矩阵产物/size/MD5/rc 机检 + 源码引用内容机检
     （交付正文 + 矩阵产物文本件，默认 block 硬拦）
  ④ rc 汇总：任一步硬拦/命令 rc≠0（未 --allow-nonzero）→ 退 1 并逐项列明

用法：
  # 有交付件：跑命令、矩阵拼入交付件、自检
  .venv/bin/python scripts/delivery_selfcheck.py --commands cmds.json \\
      --delivery <交付件.md> --outbox-dir <outbox/单号.次数> \\
      --artifact-dir <outbox/单号.次数/evidence> --write-matrix-into-delivery
  # 无交付件：只验生成矩阵本身（须 ≥5 条命令满足 E1–E5）+ 产物引用
  .venv/bin/python scripts/delivery_selfcheck.py --commands cmds.json
  # 只自检已有交付件（不跑命令）
  .venv/bin/python scripts/delivery_selfcheck.py --delivery <交付件.md> \\
      --outbox-dir <outbox/单号.次数>

退出码：0=自检全过可 seal；1=有硬拦/命令失败（清单逐项）；2=用法错误。
--citation-mode warn 为应急降级（引用问题只提示），日常交付用默认 block。
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="交付前自检：跑验收命令→生成矩阵→precheck→引用核验")
    ap.add_argument("--commands", default=None, help="命令清单 JSON/YAML（evidence_gen 格式）")
    ap.add_argument("--delivery", default=None, help="交付件 .md 路径")
    ap.add_argument("--outbox-dir", default=None, help="outbox/<单号>.<次数> 目录（产物相对路径解析）")
    ap.add_argument("--artifact-dir", default="evidence", help="产物目录（相对仓库根）")
    ap.add_argument("--matrix-out", default=None, help="生成矩阵另存文件（可选）")
    ap.add_argument("--write-matrix-into-delivery", action="store_true",
                    help="把生成矩阵拼入交付件（替换已有 Evidence Matrix 段）")
    ap.add_argument("--repo-root", default=str(REPO_ROOT), help="仓库根")
    ap.add_argument("--timeout", type=float, default=120, help="单条命令超时秒（缺省 120）")
    ap.add_argument("--allow-nonzero", action="store_true", help="命令 rc≠0 不判自检失败")
    ap.add_argument("--citation-mode", choices=("block", "warn"), default="block",
                    help="源码引用机检档位（默认 block 硬拦；warn 应急）")
    args = ap.parse_args(argv)
    if not args.commands and not args.delivery:
        ap.error("须给 --commands 和/或 --delivery")
    if args.write_matrix_into_delivery and not (args.commands and args.delivery):
        ap.error("--write-matrix-into-delivery 须同时给 --commands 与 --delivery")

    repo_root = Path(args.repo_root).resolve()
    gen = _load("evidence_gen")
    pre = _load("evidence_precheck")
    failures: list[str] = []

    matrix_md = None
    if args.commands:
        try:
            items = gen.load_commands(Path(args.commands))
        except Exception as e:  # noqa: BLE001
            print(f"[selfcheck] 命令清单错误：{e}", file=sys.stderr)
            return 2
        print(f"[selfcheck] ① 实跑 {len(items)} 条验收命令（cwd={repo_root}）")
        matrix_md, rows = gen.generate(items, repo_root, Path(args.artifact_dir), args.timeout)
        for r in rows:
            mark = "✅" if r["rc"] == 0 else "❌"
            print(f"  {mark} {r['e_tag']} [{r['tag']}] rc={r['rc']} {r['artifact_disp']}")
            if r["rc"] != 0 and not args.allow_nonzero:
                failures.append(f"{r['e_tag']} [{r['tag']}] 命令 rc={r['rc']}：{r['command']}")
        if args.matrix_out:
            out = Path(args.matrix_out)  # 相对当前目录
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(matrix_md, encoding="utf-8")
            print(f"[selfcheck] ② 矩阵已另存 {out}")

    delivery = Path(args.delivery) if args.delivery else None
    if delivery is not None and matrix_md is not None and args.write_matrix_into_delivery:
        text = delivery.read_text(encoding="utf-8", errors="replace")
        delivery.write_text(gen.splice_matrix(text, matrix_md), encoding="utf-8")
        print(f"[selfcheck] ② 生成矩阵已拼入交付件 {delivery.name}（替换旧 Evidence Matrix 段）")

    tmp_delivery = None
    if delivery is None:
        # 无交付件：以生成矩阵为临时交付件验矩阵合规 + 产物引用
        fd, tmp_name = tempfile.mkstemp(suffix=".md", prefix="selfcheck-matrix-")
        tmp_delivery = Path(tmp_name)
        with open(fd, "w", encoding="utf-8") as f:
            f.write("# 自检临时交付件（仅矩阵）\n\n" + (matrix_md or ""))
        delivery = tmp_delivery

    print(f"[selfcheck] ③ evidence_precheck（矩阵指纹 + 源码引用，档位 {args.citation_mode}）")
    hard, hints = pre.check_evidence(
        delivery, repo_root,
        Path(args.outbox_dir) if args.outbox_dir else None,
        citation_mode=args.citation_mode)
    for h in hints:
        print(f"  提示：{h}")
    for i, item in enumerate(hard, 1):
        print(f"  硬拦 {i}. {item}")
    failures.extend(hard)
    if tmp_delivery is not None:
        tmp_delivery.unlink(missing_ok=True)

    if failures:
        print(f"[selfcheck] ❌ 自检未过 {len(failures)} 项 → 修后重跑，勿 seal")
        return 1
    print("[selfcheck] ✅ 自检全过（命令 rc、矩阵指纹、源码引用）→ 可 seal")
    return 0


if __name__ == "__main__":
    sys.exit(main())
