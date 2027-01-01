#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""敏感内容外发路由（DS-DEV-737 + 2027-01-01 清单第 11 项优化）。

分级（用户定版，单源 config/sensitive_routing.yaml）：
  可信组   Kaggle / magpie trusted-exec(LongCat→商汤→词元所) / LongCat / 魔搭 /
           词元所 / 商汤官方 / CodeBuddy 内置 —— 接项目执行。
  不可信   DJB / X6 / Adaption / PicoX / Pirten / 一切中转赠额 / 未登记渠道 ——
           默认不接项目内容，只接脱敏判断与通用短任务。

内容三信号（任一命中 → 只走可信组）：
  1. 命门关键词/因子名/命门路径；
  2. 策略逻辑特征（语义强词、弱词组合、代码形态）——不带命门词也命中；
  3. 文件路径/来源（fusion-trade 仓库、派单/台账/任务单、数据文件）。
拿不准（指代不明、本地文件来源不明、context=unknown）→ 可信组，不推给用户判断。
凭据/系统文件类路径（/etc/passwd、.ssh、.env、密钥文件等）→ 直接拦截 block。
普通绝对路径（D:\\...、C:\\Windows\\...、/etc/hosts）→ 至少打码 mask，不再 allow。
普通公开问题 → allow 到任意渠道；纯标识信息 → 打码后照常发。

本模块只做分类与路由裁决，不发起网络请求、不物理切换通道；调用方按裁决执行。
decide() 为纯函数；guard() 额外落审计日志（只落 hash 与类别，不落原文）与
旧台账 outbound_trace.jsonl。审计写失败且裁决本会放行到不可信渠道时降级 block。

CLI：
  .venv/bin/python scripts/outbound_guard.py channels
  .venv/bin/python scripts/outbound_guard.py check --channel PicoX --text "问题"
  echo "问题" | .venv/bin/python scripts/outbound_guard.py check --channel X6 --stdin
  .venv/bin/python scripts/outbound_guard.py check --channel DJB --file 派单.md
退出码：0 allow/mask，4 须改道可信组，3 block，2 用法/配置错误。
"""
from __future__ import annotations

import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
ROUTE_FILE = ROOT / "config" / "outbound_route.yaml"
SENSITIVE_FILE = ROOT / "config" / "sensitive_routing.yaml"
FACTOR_CATALOG = ROOT / "config" / "factor_catalog.json"
TRACE_FILE = ROOT / "orchestrator" / "v1" / "state" / "outbound_trace.jsonl"
AUDIT_FILE = ROOT / "orchestrator" / "v1" / "state" / "sensitive_audit.jsonl"

# 兼容旧引用（flagship_prereview 等）；权威词表在 config/sensitive_routing.yaml，
# analyze() 以配置文件为准，本常量仅为原 §十三.1 核心词。
MENGMEN_KEYWORDS: tuple[str, ...] = (
    "IC", "ICIR", "α", "alpha", "m_cum", "admitted",
    "席位 uid", "席位uid", "席位_uid", "seat_uid", "龙虎榜",
    "评分权重", "仓位规则",
)
MENGMEN_PATHS: tuple[str, ...] = (
    "strategy/", "scoring/", "factor/", "panel/", "lhb/", "纲领/", "台账",
)
MENGMEN_PATH_WORDS: tuple[str, ...] = ("strategy", "scoring", "factor", "panel", "lhb")
_ZH_PATH_CONTEXT_RE = re.compile(
    r"(?i)(?:strategy|scoring|factor|panel|lhb)\s*(?:模块|目录|下的|文件|配置|路径)"
    r"|(?:模块|目录|下的|文件|配置|路径)\s*(?:strategy|scoring|factor|panel|lhb)"
)
MASK_RULE_CATEGORIES: tuple[str, ...] = ("api_key", "account", "path", "person")
REQUIRED_TRUSTED = {"kaggle-ollama", "trusted-exec", "longcat", "modelscope",
                    "ciyuansuo", "sensenova", "codebuddy-builtin"}
REQUIRED_UNTRUSTED = {"djb", "x6", "adaption", "picox", "pirten"}


class RouteConfigError(ValueError):
    """契约/分级文件加载或 schema 校验失败 → fail-closed，拒绝启动路由。"""


def _now_iso() -> str:
    return datetime.datetime.fromtimestamp(time.time()).isoformat(timespec="seconds")


def _trace_path() -> Path:
    return Path(os.environ.get("OUTBOUND_TRACE_FILE", str(TRACE_FILE)))


def _audit_path(route: dict[str, Any] | None = None) -> Path:
    env = os.environ.get("SENSITIVE_AUDIT_FILE")
    if env:
        return Path(env)
    rel = None
    if route:
        rel = (route.get("_sensitive", {}).get("policy", {}) or {}).get("audit_log")
    return (ROOT / rel) if rel else AUDIT_FILE


def _alert(text: str) -> None:
    print("[outbound_guard][ALERT] %s %s" % (_now_iso(), text), file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 配置加载（fail-closed）
def _sensitive_path(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit)
    env = os.environ.get("SENSITIVE_ROUTING_FILE")
    return Path(env) if env else SENSITIVE_FILE


def load_sensitive(path: str | Path | None = None) -> dict[str, Any]:
    """加载并强校验 config/sensitive_routing.yaml（渠道分级单源）。"""
    p = _sensitive_path(path)
    try:
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RouteConfigError("敏感分级文件不可读或非法 YAML: %s (%s)" % (p, exc)) from exc
    if not isinstance(cfg, dict):
        raise RouteConfigError("敏感分级文件顶层须为映射")
    channels = cfg.get("channels")
    if not isinstance(channels, dict):
        raise RouteConfigError("缺 channels")
    seen_alias: dict[str, str] = {}
    for tier in ("trusted", "untrusted"):
        entries = channels.get(tier)
        if not isinstance(entries, list) or not entries:
            raise RouteConfigError("channels.%s 须为非空列表" % tier)
        for e in entries:
            if not isinstance(e, dict) or not str(e.get("id", "")).strip():
                raise RouteConfigError("channels.%s 条目须含 id" % tier)
            aliases = e.get("aliases") or [e["id"]]
            if not isinstance(aliases, list) or not all(isinstance(a, str) and a.strip() for a in aliases):
                raise RouteConfigError("channels.%s.%s aliases 非法" % (tier, e["id"]))
            for a in [e["id"], *aliases]:
                key = a.strip().casefold()
                if key in seen_alias and seen_alias[key] != tier:
                    raise RouteConfigError("渠道别名 %s 同时出现在可信与不可信" % a)
                seen_alias[key] = tier
    trusted_ids = {e["id"] for e in channels["trusted"]}
    untrusted_ids = {e["id"] for e in channels["untrusted"]}
    if not REQUIRED_TRUSTED.issubset(trusted_ids):
        raise RouteConfigError("可信组缺 %s" % sorted(REQUIRED_TRUSTED - trusted_ids))
    if not REQUIRED_UNTRUSTED.issubset(untrusted_ids):
        raise RouteConfigError("不可信组缺 %s" % sorted(REQUIRED_UNTRUSTED - untrusted_ids))
    order = channels.get("reroute_order")
    if not isinstance(order, list) or not order or order[0] != "kaggle-ollama":
        raise RouteConfigError("reroute_order 须非空且第一顺位 kaggle-ollama")
    if not set(order).issubset(trusted_ids):
        raise RouteConfigError("reroute_order 只能含可信组渠道")
    for key in ("mengmen_keywords", "mengmen_paths", "strategy_strong",
                "strategy_code_patterns", "project_source_markers",
                "credential_path_patterns", "system_path_patterns",
                "uncertain_patterns", "public_framing_patterns"):
        v = cfg.get(key)
        if not isinstance(v, list) or not v or not all(isinstance(x, str) and x.strip() for x in v):
            raise RouteConfigError("%s 须为非空字符串列表" % key)
    for key in ("strategy_code_patterns", "credential_path_patterns",
                "system_path_patterns", "uncertain_patterns", "public_framing_patterns"):
        for pat in cfg[key]:
            try:
                re.compile(pat)
            except re.error as exc:
                raise RouteConfigError("%s 正则非法 %r: %s" % (key, pat, exc)) from exc
    groups = cfg.get("strategy_weak_groups")
    if not isinstance(groups, dict) or len(groups) < 2:
        raise RouteConfigError("strategy_weak_groups 须为至少两组的映射")
    for name, words in groups.items():
        if not isinstance(words, list) or not words:
            raise RouteConfigError("strategy_weak_groups.%s 须为非空列表" % name)
    try:
        re.compile(str(cfg.get("project_ticket_pattern", "")))
    except re.error as exc:
        raise RouteConfigError("project_ticket_pattern 正则非法: %s" % exc) from exc
    return cfg


def load_route(path: str | Path | None = None,
               sensitive_path: str | Path | None = None) -> dict[str, Any]:
    """加载 outbound_route.yaml（打码/档3阈值）+ sensitive_routing.yaml（分级单源）。

    两文件任一缺失/非法 → RouteConfigError（fail-closed）。返回的
    trusted_channels/forbidden_channels 由分级文件生成，覆盖旧文件同步副本。
    """
    p = Path(path) if path else ROUTE_FILE
    try:
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RouteConfigError("路由契约不可读或非法 YAML: %s (%s)" % (p, exc)) from exc
    if not isinstance(cfg, dict):
        raise RouteConfigError("路由契约顶层须为映射")
    trusted = cfg.get("trusted_channels")
    if not isinstance(trusted, dict):
        raise RouteConfigError("缺 trusted_channels")
    if trusted.get("first_priority") != "kaggle-ollama":
        raise RouteConfigError("可信组第一顺位须为 kaggle-ollama")
    forbidden = cfg.get("forbidden_channels")
    if not isinstance(forbidden, list) or not forbidden:
        raise RouteConfigError("缺 forbidden_channels")
    low_forbidden = {str(x).strip().lower() for x in forbidden}
    if not {"freecode-bridge", "pirten"}.issubset(low_forbidden):
        raise RouteConfigError("禁止通道清单须含 freecode-bridge 与 Pirten")
    tier3 = cfg.get("tier3")
    if not isinstance(tier3, dict):
        raise RouteConfigError("缺 tier3")
    min_kw, ratio = tier3.get("min_keywords"), tier3.get("significant_ratio")
    if not isinstance(min_kw, int) or isinstance(min_kw, bool) or min_kw < 2:
        raise RouteConfigError("tier3.min_keywords 须为 >=2 整数")
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not (0 < float(ratio) <= 1):
        raise RouteConfigError("tier3.significant_ratio 须在 (0,1]")
    t2 = cfg.get("tier2_mask")
    if not isinstance(t2, dict):
        raise RouteConfigError("缺 tier2_mask")
    if not isinstance(t2.get("default_mask"), str) or not t2["default_mask"].strip():
        raise RouteConfigError("tier2_mask.default_mask 须为非空字符串")
    rules = t2.get("rules")
    if not isinstance(rules, dict):
        raise RouteConfigError("缺 tier2_mask.rules")
    for cat in MASK_RULE_CATEGORIES:
        entries = rules.get(cat)
        if not isinstance(entries, list) or not entries:
            raise RouteConfigError("tier2_mask.rules 缺 %s 规则" % cat)
        for e in entries:
            if not isinstance(e, dict) or not isinstance(e.get("pattern"), str) \
                    or not isinstance(e.get("replacement"), str):
                raise RouteConfigError("tier2_mask.rules.%s 条目须含 pattern/replacement" % cat)
            try:
                re.compile(e["pattern"])
            except re.error as exc:
                raise RouteConfigError("tier2_mask.rules.%s 正则非法: %s" % (cat, exc)) from exc
    sensitive = load_sensitive(sensitive_path)
    order = list(sensitive["channels"]["reroute_order"])
    cfg["_sensitive"] = sensitive
    cfg["trusted_channels"] = {
        "first_priority": order[0],
        "channels": order,
        "fallback": order[1:4],
    }
    cfg["forbidden_channels"] = [e["id"] for e in sensitive["channels"]["untrusted"]]
    return cfg


def load_factor_names(path: str | Path | None = None) -> tuple[str, ...]:
    """只读核对 config/factor_catalog.json 的 factor_id 名单；不可读即 fail-closed。"""
    p = Path(path) if path else FACTOR_CATALOG
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        names = tuple(str(f["factor_id"]) for f in data["factors"] if f.get("factor_id"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RouteConfigError("因子名单不可读（禁止跳过逐票核对）: %s (%s)" % (p, exc)) from exc
    if not names:
        raise RouteConfigError("因子名单为空（禁止跳过逐票核对）")
    return tuple(sorted(set(names), key=len, reverse=True))


# ---------------------------------------------------------------- 渠道分级
def channel_tier(channel: str, route: dict[str, Any] | None = None) -> str:
    """返回 trusted / untrusted / unknown。unknown 在裁决时按 untrusted 处理。"""
    cfg = route or load_route()
    sensitive = cfg["_sensitive"]
    name = str(channel or "").strip().casefold()
    if not name:
        return "unknown"
    for tier in ("trusted", "untrusted"):
        for e in sensitive["channels"][tier]:
            for alias in [e["id"], *(e.get("aliases") or [])]:
                a = alias.strip().casefold()
                if name == a or name.startswith(a + "-") or name.startswith(a + "/") \
                        or name.startswith(a + ":") or ("/" + a + "/") in name \
                        or name.endswith("/" + a) or name.endswith(":" + a):
                    return tier
    for pat in sensitive["channels"].get("untrusted_name_patterns") or []:
        if str(pat).casefold() in name:
            return "untrusted"
    return "unknown"


# ---------------------------------------------------------------- 内容分类（三信号）
def _kw_pattern(kw: str) -> re.Pattern[str]:
    k = kw.casefold()
    if k.isascii():
        return re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])")
    return re.compile(re.escape(k))


def _word_hit(word: str, low: str) -> bool:
    if word.isascii():
        return bool(re.search(r"(?<![a-z0-9_])" + re.escape(word.casefold()) + r"(?![a-z0-9_])", low))
    return word in low


def _tier2_mask(text: str, route: dict[str, Any]) -> tuple[list[str], str]:
    rules = route["tier2_mask"]["rules"]
    categories: list[str] = []
    masked = text
    for cat in MASK_RULE_CATEGORIES:
        cat_hit = False
        for entry in rules[cat]:
            new, n = re.subn(entry["pattern"], entry["replacement"], masked)
            if n > 0:
                cat_hit = True
                masked = new
        if cat_hit:
            categories.append(cat)
    for name in route["tier2_mask"].get("known_names") or []:
        if name and name in masked:
            if "person" not in categories:
                categories.append("person")
            masked = masked.replace(name, route["tier2_mask"]["default_mask"])
    # 系统/绝对路径一律打码（D:\、C:\Windows、/etc/hosts 等不再放行原文）
    for pat in route["_sensitive"]["system_path_patterns"]:
        new, n = re.subn(pat, route["tier2_mask"]["default_mask"], masked)
        if n > 0:
            if "path" not in categories:
                categories.append("path")
            masked = new
    return categories, masked


def analyze(text: str, *, route: dict[str, Any] | None = None,
            factor_names: tuple[str, ...] | None = None,
            source_path: str | None = None,
            context: str | None = None) -> dict[str, Any]:
    """三信号分类（纯函数）。返回 category/tier/signals/masked_payload 等。

    category: credential（拦截）/ project（只走可信）/ uncertain（只走可信）/
              identifier（打码可发）/ public（放行）。
    tier 兼容旧口径：3=block，1=只走可信，2=打码，0=放行。
    """
    cfg = route or load_route()
    sensitive = cfg["_sensitive"]
    fnames = factor_names if factor_names is not None else load_factor_names()
    low = text.casefold()
    pathy = low.replace("\\", "/")

    # 信号 1：命门关键词 / 因子名 / 命门路径
    keywords: list[str] = []
    spans: list[tuple[int, int]] = []
    for kw in sensitive["mengmen_keywords"]:
        found = False
        for m in _kw_pattern(kw).finditer(low):
            found = True
            spans.append((m.start(), m.end()))
        if found:
            keywords.append(kw)
    factors: list[str] = []
    for fid in fnames:
        m = re.search(r"(?<![a-z0-9_])" + re.escape(fid.casefold()) + r"(?![a-z0-9_])", low)
        if m:
            factors.append(fid)
            spans.append((m.start(), m.end()))
    paths = [p for p in sensitive["mengmen_paths"] if p.casefold() in pathy]
    for m in _ZH_PATH_CONTEXT_RE.finditer(low):
        word = next((w for w in MENGMEN_PATH_WORDS if w in m.group(0)), m.group(0))
        if word not in paths:
            paths.append(word)
        spans.append((m.start(), m.end()))

    # 信号 2：策略逻辑（强词 / 弱词组合 / 代码形态）
    strong = [w for w in sensitive["strategy_strong"] if _word_hit(w, low)]
    weak_groups = [name for name, words in sensitive["strategy_weak_groups"].items()
                   if any(_word_hit(w, low) for w in words)]
    code_hits = [i for i, pat in enumerate(sensitive["strategy_code_patterns"])
                 if re.search(pat, text)]
    strategy = bool(strong) or len(weak_groups) >= 2 or bool(code_hits)

    # 信号 3：路径/来源
    project_source: list[str] = []
    for marker in sensitive["project_source_markers"]:
        if marker.casefold() in pathy:
            project_source.append(marker)
    ticket_pat = sensitive.get("project_ticket_pattern") or ""
    if ticket_pat and re.search(ticket_pat, text):
        project_source.append("ticket_id")
    if re.search(r"(?i)(?:^|[\s\"'(=:/\\])data/[\w./-]+\.(?:db|sqlite3?|parquet|csv)\b", pathy):
        project_source.append("project_data_file")
    uncertain: list[str] = []
    if source_path:
        sp = str(source_path).replace("\\", "/")
        sp_low = sp.casefold()
        exts = sensitive.get("project_data_extensions") or []
        if any(m.casefold() in sp_low for m in sensitive["project_source_markers"]) \
                or str(ROOT).casefold() in sp_low \
                or any(sp_low.endswith(str(e).casefold()) for e in exts) \
                or (ticket_pat and re.search(ticket_pat, sp)):
            project_source.append("source_path")
        elif "/" in sp or "\\" in str(source_path):
            uncertain.append("local_file_source_unknown")
    ctx = (context or "").strip().casefold()
    if ctx == "project":
        project_source.append("context_project")
    elif ctx in ("unknown", "uncertain"):
        uncertain.append("context_unknown")
    elif ctx not in ("", "public"):
        uncertain.append("context_unrecognized")

    # 凭据/系统文件路径
    credential = [i for i, pat in enumerate(sensitive["credential_path_patterns"])
                  if re.search(pat, text)]
    system_path = [i for i, pat in enumerate(sensitive["system_path_patterns"])
                   if re.search(pat, text)]

    # 拿不准：指代不明/内部上下文
    for pat in sensitive["uncertain_patterns"]:
        if re.search(pat, text):
            uncertain.append(pat)

    mask_categories, masked = _tier2_mask(text, cfg)

    # 公开定义类提问豁免：仅当只有策略词表命中、无其它信号、无参数数字时
    public_framing = any(re.search(p, text) for p in sensitive["public_framing_patterns"])
    has_param_number = bool(re.search(r"\d+(?:\.\d+)?\s*(?:%|％|倍|天|日|周|月)", text))
    if strategy and public_framing and not has_param_number and not code_hits \
            and not keywords and not factors and not paths and not project_source \
            and not uncertain and not credential and len(text) <= 200:
        strategy = False
        strong, weak_groups = [], []

    distinct_kw = set(keywords) | set(factors)
    body_len = len(re.sub(r"\s+", "", text))
    merged = 0
    cur_s, cur_e = -1, -1
    for s, e in sorted(spans):
        if s > cur_e:
            if cur_e >= 0:
                merged += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e >= 0:
        merged += cur_e - cur_s
    ratio = (merged / body_len) if body_len else 0.0
    dense_mengmen = (len(distinct_kw) >= cfg["tier3"]["min_keywords"]
                     and ratio >= float(cfg["tier3"]["significant_ratio"]))

    project = bool(keywords or factors or paths or strategy or project_source)
    if credential:
        category, tier = "credential", 3
    elif dense_mengmen:
        category, tier = "project", 3
    elif project:
        category, tier = "project", 1
    elif uncertain:
        category, tier = "uncertain", 1
    elif mask_categories:
        category, tier = "identifier", 2
    else:
        category, tier = "public", 0

    signals = {
        "mengmen_keywords": keywords,
        "factor_names": factors,
        "mengmen_paths": paths,
        "strategy_strong": strong,
        "strategy_weak_groups": weak_groups,
        "strategy_code_patterns": code_hits,
        "project_source": sorted(set(project_source)),
        "credential_path_patterns": credential,
        "system_path_patterns": system_path,
        "mask_categories": mask_categories,
        "uncertain": sorted(set(uncertain)),
    }
    hits = sorted(set(keywords) | set(factors) | set(paths)
                  | set(strong) | set(weak_groups) | set(project_source)
                  | set(mask_categories))
    return {
        "category": category,
        "tier": tier,
        "dense_mengmen": dense_mengmen,
        "signals": signals,
        "hits": hits,
        "masked_payload": masked,
        "mask_categories": mask_categories,
        "content_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "content_len": len(text),
    }


def classify(text: str, *, route: dict[str, Any] | None = None,
             factor_names: tuple[str, ...] | None = None,
             source_path: str | None = None,
             context: str | None = None) -> int:
    """三档兼容分类：3=拦截，1=只走可信组（含拿不准），2=打码可发，0=公开放行。

    项目内容与标识信息同时命中时判 1（改道+打码），不再像旧版判 2 打码后
    发往原不可信渠道。裁决请用 decide()，classify 只给档位。
    """
    return analyze(text, route=route, factor_names=factor_names,
                   source_path=source_path, context=context)["tier"]


def decide(text: str, *, channel: str, task_id: str | None = None,
           route: dict[str, Any] | None = None,
           factor_names: tuple[str, ...] | None = None,
           source_path: str | None = None,
           context: str | None = None) -> dict[str, Any]:
    """纯函数：内容分类 + 渠道分级 → 路由裁决；不发网络、不写文件。"""
    cfg = route or load_route()
    a = analyze(text, route=cfg, factor_names=factor_names,
                source_path=source_path, context=context)
    tier_of_channel = channel_tier(channel, cfg)
    trusted_channel = tier_of_channel == "trusted"
    order = list(cfg["_sensitive"]["channels"]["reroute_order"])
    first, fallback = order[0], order[1:4]
    base = {
        "tier": a["tier"], "category": a["category"], "task_id": task_id,
        "hits": a["hits"], "signals": a["signals"],
        "original_channel": channel, "channel_tier": tier_of_channel,
        "content_sha256": a["content_sha256"], "content_len": a["content_len"],
    }
    if a["category"] == "credential":
        return {**base, "action": "block", "target_channel": None,
                "fallback_channels": [], "masked": False, "payload": "",
                "released_to_original": False,
                "message": "【拦截】凭据/系统文件类路径，禁止外发到任何渠道"}
    if a["dense_mengmen"] and not trusted_channel:
        return {**base, "action": "block", "target_channel": None,
                "fallback_channels": [], "masked": False, "payload": "",
                "released_to_original": False,
                "message": "【拦截】整段命门内容，禁止发往不可信渠道、禁止打码硬发；"
                           "请更换可信通道改走可信组（%s）" % " / ".join(order)}
    if a["category"] in ("project", "uncertain"):
        payload = a["masked_payload"] if a["mask_categories"] else text
        masked = bool(a["mask_categories"])
        if trusted_channel:
            return {**base, "action": "mask" if masked else "allow",
                    "target_channel": channel, "fallback_channels": [],
                    "masked": masked, "payload": payload,
                    "released_to_original": True,
                    "message": "【放行】%s内容走可信渠道 %s%s"
                               % ("项目" if a["category"] == "project" else "拿不准",
                                  channel, "（标识已打码）" if masked else "")}
        return {**base,
                "action": "mask_and_reroute_trusted" if masked else "reroute_trusted",
                "target_channel": first, "fallback_channels": fallback,
                "masked": masked, "payload": payload,
                "released_to_original": False,
                "message": "【改道】%s内容只走可信组 %s（兜底 %s）；不可信渠道 %s "
                           "只接脱敏判断/通用短任务"
                           % ("项目" if a["category"] == "project" else "拿不准",
                              first, " / ".join(fallback), channel)}
    if a["category"] == "identifier":
        return {**base, "action": "mask", "target_channel": channel,
                "fallback_channels": [], "masked": True,
                "payload": a["masked_payload"], "released_to_original": True,
                "message": "【打码】标识/系统路径已不可逆脱敏后照常发送"}
    return {**base, "action": "allow", "target_channel": channel,
            "fallback_channels": [], "masked": False, "payload": text,
            "released_to_original": True,
            "message": "【放行】普通公开内容，未命中敏感信号"}


# ---------------------------------------------------------------- 审计与台账留痕
def _append_jsonl(path: Path, rec: dict[str, Any]) -> tuple[bool, str]:
    fail_path = path.with_name(path.name + ".fail")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = path.with_name(path.name + ".lock")
        with open(lock_path, "a+", encoding="utf-8") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
        return True, ""
    except Exception as exc:  # noqa: BLE001 —— 写失败必须落 .fail 并告警，不得静默
        err = "%s: %s" % (type(exc).__name__, exc)
        try:
            fail_path.parent.mkdir(parents=True, exist_ok=True)
            with open(fail_path, "a", encoding="utf-8") as ff:
                ff.write(json.dumps({"时间": _now_iso(), "error": err,
                                     "单号": rec.get("task_id") or rec.get("单号"),
                                     "分类": rec.get("category") or rec.get("分类"),
                                     "裁决": rec.get("action") or rec.get("裁决")},
                                    ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001
            pass
        _alert("留痕写失败，已记 %s：%s" % (fail_path, err))
        return False, err


def guard(text: str, *, channel: str, task_id: str | None = None,
          route: dict[str, Any] | None = None,
          factor_names: tuple[str, ...] | None = None,
          source_path: str | None = None,
          context: str | None = None) -> dict[str, Any]:
    """裁决 + 审计日志 + 旧台账留痕。

    审计日志（默认 orchestrator/v1/state/sensitive_audit.jsonl，
    SENSITIVE_AUDIT_FILE 可覆盖）：每次判定一行，只落时间/渠道/分级/分类/
    信号类型计数/hash/长度/放行或拦截，不落原文、不落打码后文本、不落命中值。
    旧台账 outbound_trace.jsonl 保持原字段兼容；仅纯标识打码时写打码后文本，
    项目内容改道时不写载荷。审计写失败且本会放行到不可信/未登记渠道 → 降级 block。
    """
    cfg = route or load_route()
    d = decide(text, channel=channel, task_id=task_id, route=cfg,
               factor_names=factor_names, source_path=source_path, context=context)
    tid = task_id or os.environ.get("OUTBOUND_TASK_ID", "UNKNOWN")
    audit_rec = {
        "time": _now_iso(),
        "task_id": tid,
        "channel": d["original_channel"],
        "channel_tier": d["channel_tier"],
        "category": d["category"],
        "tier": d["tier"],
        "action": d["action"],
        "released_to_original": d["released_to_original"],
        "target_channel": d["target_channel"],
        "signals": {k: len(v) for k, v in d["signals"].items() if v},
        "masked": d["masked"],
        "content_sha256": d["content_sha256"],
        "content_len": d["content_len"],
        "source_path_given": bool(source_path),
        "context": context,
    }
    audit_ok, audit_err = _append_jsonl(_audit_path(cfg), audit_rec)
    d["audit_ok"] = audit_ok
    d["audit_error"] = audit_err
    d["audit_log"] = str(_audit_path(cfg))
    if not audit_ok and d["released_to_original"] and d["channel_tier"] != "trusted":
        d = {**d, "action": "block", "target_channel": None, "payload": "",
             "released_to_original": False, "audit_ok": False,
             "audit_error": audit_err, "audit_log": str(_audit_path(cfg)),
             "message": "【拦截】审计日志写失败，fail-closed：不放行到不可信渠道"}
        audit_rec["action"] = "block"
        audit_rec["released_to_original"] = False
    rec: dict[str, Any] = {
        "时间": _now_iso(),
        "单号": tid,
        "档位": d["tier"],
        "分类": d["category"],
        "渠道分级": d["channel_tier"],
        "命中项": d["hits"],
        "裁决": d["action"],
        "原通道": d["original_channel"],
        "目标通道": d["target_channel"],
        "原通道→目标通道": "%s→%s" % (d["original_channel"], d["target_channel"] or "无（拦截）"),
        "是否打码": d["masked"],
        "content_sha256": d["content_sha256"],
    }
    if d["category"] == "identifier" and d["action"] == "mask":
        rec["打码后文本"] = d["payload"]
    ok, err = _write_trace(rec)
    d["trace_ok"] = ok
    d["trace_error"] = err
    return d


def _write_trace(rec: dict[str, Any]) -> tuple[bool, str]:
    return _append_jsonl(_trace_path(), rec)


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="敏感内容外发路由：渠道分级 + 三信号分类 + 审计")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("channels", help="打印渠道分级表")
    ck = sub.add_parser("check", help="判定一段内容能否发往某渠道（落审计日志）")
    ck.add_argument("--channel", required=True, help="目标渠道名，如 PicoX / X6 / trusted-exec")
    ck.add_argument("--text", default=None)
    ck.add_argument("--stdin", action="store_true", help="从 stdin 读内容（避免 shell 历史留原文）")
    ck.add_argument("--file", default=None, help="读文件内容判定，文件路径同时作来源信号")
    ck.add_argument("--task-id", default=None)
    ck.add_argument("--context", default=None, choices=["project", "unknown", "public"])
    ck.add_argument("--source-path", default=None)
    ck.add_argument("--show-payload", action="store_true",
                    help="输出可发送载荷（默认不输出，避免原文进终端日志）")
    args = ap.parse_args(argv)
    try:
        route = load_route()
    except RouteConfigError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    if args.cmd == "channels":
        s = route["_sensitive"]["channels"]
        print(json.dumps({
            "trusted": [{"id": e["id"], "label": e.get("label", "")} for e in s["trusted"]],
            "untrusted": [{"id": e["id"], "label": e.get("label", "")} for e in s["untrusted"]],
            "reroute_order": s["reroute_order"],
            "unknown_channel": "untrusted",
            "audit_log": str(_audit_path(route)),
        }, ensure_ascii=False, indent=2))
        return 0
    if args.file:
        p = Path(args.file)
        if not p.is_file():
            print(json.dumps({"error": "文件不存在: %s" % p}, ensure_ascii=False), file=sys.stderr)
            return 2
        text = p.read_text(encoding="utf-8", errors="ignore")
        source_path = args.source_path or str(p)
    elif args.stdin:
        text = sys.stdin.read()
        source_path = args.source_path
    elif args.text is not None:
        text = args.text
        source_path = args.source_path
    else:
        ap.error("check 须给 --text / --stdin / --file 之一")
        return 2
    d = guard(text, channel=args.channel, task_id=args.task_id, route=route,
              source_path=source_path, context=args.context)
    out = {k: d[k] for k in ("action", "category", "tier", "channel_tier",
                             "original_channel", "target_channel",
                             "fallback_channels", "masked", "released_to_original",
                             "message", "content_sha256", "content_len",
                             "audit_ok", "audit_log", "trace_ok")}
    out["signals"] = {k: len(v) for k, v in d["signals"].items() if v}
    if args.show_payload:
        out["payload"] = d["payload"]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if d["action"] == "block":
        return 3
    if d["action"] in ("reroute_trusted", "mask_and_reroute_trusted"):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
