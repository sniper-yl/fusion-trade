#!/usr/bin/env python3
"""scripts/roles_registry.py —— 角色注册表单源加载器。

单源 = config/roles.json（7 角色：代码/中文名/别名/角色定义文件/类型/领票方式）。
role_start.py（角色名→启动词）、progress.py（进度自报）、live_status.py（实时状态板）
共用本模块，不再各自硬编码角色名单（旧 scripts/role_prompt.py 只覆盖 4 个 worker，
保留兼容值班员旧调用，新入口以本表为准）。
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REGISTRY = REPO / "config" / "roles.json"


def load_registry(path: Path | None = None) -> dict:
    return json.loads((path or REGISTRY).read_text(encoding="utf-8"))


def all_roles(reg: dict | None = None) -> list[dict]:
    return list((reg or load_registry())["roles"])


def resolve(name: str, reg: dict | None = None) -> dict:
    """把用户输入的角色名/别名解析成注册表条目。

    规则：去空白、忽略大小写精确匹配 code/中文名/别名；
    其次唯一子串匹配（如「我是守门人」）；歧义或未知抛 ValueError 并列全表。
    """
    raw = (name or "").strip()
    if not raw:
        raise ValueError("角色名为空")
    roles = all_roles(reg)
    low = raw.lower()
    for r in roles:
        keys = [r["code"], r["name_cn"], *r.get("aliases", [])]
        if low in [k.lower() for k in keys]:
            return r
    hits = [r for r in roles
            if any(k and k.lower() in low for k in [r["name_cn"], *r.get("aliases", [])])]
    # 子串命中去重后唯一才认，避免「守门人」同时撞 pm 的旧标签之类歧义
    uniq = {r["code"]: r for r in hits}
    if len(uniq) == 1:
        return next(iter(uniq.values()))
    table = "、".join(f"{r['name_cn']}({r['code']})" for r in roles)
    raise ValueError(f"无法识别角色 {raw!r}，可选：{table}")
