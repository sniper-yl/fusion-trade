#!/usr/bin/env python3
"""scripts/role_prompt.py —— 自流转 · 角色启动词（DS-DEV-358 / T3）

值班员起角色会话时用它生成 prompt：**启动词 + 去 `_queue` 领 <role> 的票**。
关键：**提醒不带单号**（票由 `claim` 现领，prompt 里不写任何具体单号，
       避免“派单的人把单号写进提醒、角色却领到别的票”的口径漂移）。

用法：
  python scripts/role_prompt.py --role dev            # 打印启动词
  python scripts/role_prompt.py --role qa --json      # {"role":..., "prompt":...}
"""
from __future__ import annotations

import argparse
import json

ROLE_CN = {"dev": "开发", "qa": "测试质量", "de": "数据工程", "ar": "架构"}
ROLES = tuple(ROLE_CN)


def build_prompt(role: str) -> str:
    """返回该角色的通用启动词（不含任何具体单号）。"""
    if role not in ROLE_CN:
        raise ValueError(f"未知角色 {role!r}（可选 {ROLES}）")
    cn = ROLE_CN[role]
    return (
        f"你是 FusionTrader 的 {cn}（role={role}）。\n"
        "工作区 = 仓库根（相对路径以此为准）。\n"
        "开工第一件事：按 AGENTS.md §〇「会话启动模板」读完纲领（术语表 / 状态与流程 / "
        "公共条款 / 本角色定义）再动手，这些是唯一权威。\n"
        "然后领活：\n"
        f"    python scripts/queue_ticket.py claim --role {role}\n"
        "  · 领到票：严格按票上 `pointer` 指向的派单文件执行；把交付件 + patch + 回执放进 "
        "`_queue/outbox/<单号>.<次数>/`，最后跑 `seal` 自检（检查不过等于没交，别写 DONE）。\n"
        "  · 没票：打印「无任务，待命」直接退出，不要轮询、不要自己找活。\n"
        "提醒：本消息不带单号，具体是哪张票以 `claim` 打印的为准。\n"
    )


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="自流转 · 角色启动词（不带单号）")
    p.add_argument("--role", required=True, choices=list(ROLES))
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    prompt = build_prompt(args.role)
    if args.json:
        print(json.dumps({"role": args.role, "prompt": prompt}, ensure_ascii=False))
    else:
        print(prompt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())