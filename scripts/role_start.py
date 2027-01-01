#!/usr/bin/env python3
"""scripts/role_start.py —— 只输角色名，自动组装启动词。

用法（手动会话）：
  .venv/bin/python scripts/role_start.py 守门人
  .venv/bin/python scripts/role_start.py pm
  .venv/bin/python scripts/role_start.py --list
  .venv/bin/python scripts/role_start.py 开发 --json

在 WorkBuddy 手动会话里更简单：直接发一句角色名（如「守门人」），
会话按 AGENTS.md「角色名启动」约定自动跑本脚本并照组装结果开工。

组装内容 = AGENTS.md §〇 会话启动模板（角色已填好）+ 本角色纲领指针
+ 第一步动作（worker 领票 / pm·守门人查待办盘 / 监督者等点名）
+ 进度自报约定（progress.py，写入实时状态板 LIVE.md）。
角色名单单源 = config/roles.json，本脚本不硬编码。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roles_registry as rr  # noqa: E402


def build_prompt(role: dict, reg: dict) -> str:
    pointers = list(reg.get("common_pointers", []))
    # 角色定义文件插在公共条款之后（AGENTS §〇 第 5 步）
    pointers.append(role["agent_file"])
    for p in role.get("extra_pointers", []):
        if p not in pointers:
            pointers.append(p)
    lines = [
        f"你是 FusionTrader 的 {role['name_cn']}（role={role['code']}，{role.get('line', '')}）。",
        "工作区 = 仓库根 /home/super/workbuddy/fusion-trade，路径相对仓库根，禁止到仓库外读写。",
        "开工第一件事，按顺序读完再答，这些是唯一权威、本提示词只是索引：",
    ]
    for i, p in enumerate(pointers, 1):
        lines.append(f"  {i}. {p}")
    lines += [
        f"  {len(pointers) + 1}. 虚拟团队/流转/00-任务闭环索引.md 两块任务表（只读、只改本线；状态按受控六词读）",
        f"  {len(pointers) + 2}. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读）",
        f"  {len(pointers) + 3}. 校验纲领版本：`cd 虚拟团队/纲领 && sha256sum *.md` 与 VERSION.md 指纹清单逐行比对，不一致先重读并报用户与 PM。",
        "开工自检末尾跑一次 `.venv/bin/python scripts/doc_maintenance_check.py`（只读），WARN 纳入状态回报。",
        "",
        f"第一步动作：{role['first_action']}",
        "",
        "进度可见性（硬约定，用户靠它看你在干什么）：",
        f"  · 开工/换阶段/长任务每段完成/交付前，各跑一次：`.venv/bin/python scripts/progress.py --role {role['code']} --tid <单号> --phase \"<当前阶段一句话>\"`（无单号可省 --tid；有百分比加 --pct 数字）。",
        "  · 自报会出现在实时状态板 `虚拟团队/流转/_queue/LIVE.md`（工作台 /live 同步显示）；不报 = 用户只能看到文件活动推断。",
        "",
        "每回合产出后按流程自动推进职责范围内的动作，无需用户点名；仅在越界、红线冲突、"
        "三源不一致、状态不明、号段冲突或必须用户业务裁定时停手报用户。不越权、不跳流程、不代写他人产出。",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="角色名 → 自动组装启动词（单源 config/roles.json）")
    p.add_argument("name", nargs="?", help="角色名或别名，如 守门人 / pm / 开发 / qa")
    p.add_argument("--list", action="store_true", help="列全部 7 角色与别名")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    reg = rr.load_registry()
    if args.list:
        for r in reg["roles"]:
            print(f"{r['code']:11s} {r['name_cn']:8s} 别名:{'/'.join(r['aliases'])}  定义:{r['agent_file']}")
        return 0
    if not args.name:
        p.error("给一个角色名，如：role_start.py 守门人（--list 看全部）")
    try:
        role = rr.resolve(args.name, reg)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    # 指针存在性校验：缺文件当场报，不组装一份指向空气的启动词
    missing = [x for x in [role["agent_file"], *role.get("extra_pointers", [])]
               if not (rr.REPO / x).exists()]
    prompt = build_prompt(role, reg)
    if args.json:
        print(json.dumps({"role": role["code"], "name_cn": role["name_cn"],
                          "prompt": prompt, "missing_pointers": missing},
                         ensure_ascii=False))
    else:
        print(prompt, end="")
        if missing:
            print(f"\n[警告] 以下指针文件不存在，请先核对：{missing}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
