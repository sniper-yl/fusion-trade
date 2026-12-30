#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DEV-737 · 敏感内容外发路由（三档机器把关）。

范式对齐 scripts/_net_guard.py（常量 + 状态持久化 + 落痕），但本模块**只做内容分类与
路由裁决，不发起任何网络请求、不物理切换通道**；magpie 配置层消费 config/outbound_route.yaml
后才执行真实通道切换（派单 §二 / §九）。

权威拦截清单：虚拟团队/纲领/05-公共条款.md §十三（唯一源，逐字落笔）。
三档（优先级 档 3 > 档 2 > 档 1）：
  档 1 命门关键词/路径  → reroute_trusted（可信第一顺位 kaggle-ollama，兜底 magpie 主力组/魔搭）
  档 2 标识信息         → mask（不可逆打码后照常发，不落原文到日志）
  档 3 整段命门内容     → block（拦截并提示换通道，不打码硬发）

数据口径声明：全部判定可复现（纯函数 classify / decide）；台账留痕追加写
orchestrator/v1/state/outbound_trace.jsonl（flock 保护），写失败记同级 .fail 并告警，
不静默、不吞错、不造数；config/factor_catalog.json 只读核对 185 个因子名。
"""
from __future__ import annotations

import datetime
import fcntl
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
FACTOR_CATALOG = ROOT / "config" / "factor_catalog.json"
TRACE_FILE = ROOT / "orchestrator" / "v1" / "state" / "outbound_trace.jsonl"

# —— 权威清单 §十三.1 命门关键词（与 factor_catalog.json 因子名单共同核对）——
MENGMEN_KEYWORDS: tuple[str, ...] = (
    "IC", "ICIR", "α", "alpha", "m_cum", "admitted",
    "席位 uid", "席位uid", "席位_uid", "seat_uid", "龙虎榜",
    "评分权重", "仓位规则",
)
# —— 权威清单 §十三.2 命门路径（含 虚拟团队/ 前缀与 data/ 下同名子路径）——
MENGMEN_PATHS: tuple[str, ...] = (
    "strategy/", "scoring/", "factor/", "panel/", "lhb/", "纲领/", "台账",
)
# 命门路径词（不带斜杠）在中文「模块/目录/下的/文件/配置」上下文里同样判档 1
MENGMEN_PATH_WORDS: tuple[str, ...] = ("strategy", "scoring", "factor", "panel", "lhb")
_ZH_PATH_CONTEXT_RE = re.compile(
    r"(?i)(?:strategy|scoring|factor|panel|lhb)\s*(?:模块|目录|下的|文件|配置|路径)"
    r"|(?:模块|目录|下的|文件|配置|路径)\s*(?:strategy|scoring|factor|panel|lhb)"
)
MASK_RULE_CATEGORIES: tuple[str, ...] = ("api_key", "account", "path", "person")


class RouteConfigError(ValueError):
    """契约文件 / 因子清单加载或 schema 校验失败 → fail-closed，拒绝启动路由。"""


def _now_iso() -> str:
    return datetime.datetime.fromtimestamp(time.time()).isoformat(timespec="seconds")


def _trace_path() -> Path:
    """允许测试以 OUTBOUND_TRACE_FILE 覆盖落点；默认派单指定路径。"""
    return Path(os.environ.get("OUTBOUND_TRACE_FILE", str(TRACE_FILE)))


def _alert(text: str) -> None:
    """落痕失败告警：stderr + 同级 .fail（由调用方写），不静默。"""
    print("[outbound_guard][ALERT] %s %s" % (_now_iso(), text), file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 契约加载（fail-closed）
def load_route(path: str | Path | None = None) -> dict[str, Any]:
    """加载并强校验 config/outbound_route.yaml；缺字段/非法值 → RouteConfigError。"""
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
    channels = trusted.get("channels")
    fallback = trusted.get("fallback")
    first = trusted.get("first_priority")
    if not isinstance(channels, list) or not channels or not all(isinstance(x, str) and x.strip() for x in channels):
        raise RouteConfigError("trusted_channels.channels 须为非空字符串列表")
    if not isinstance(fallback, list) or not fallback or not all(isinstance(x, str) and x.strip() for x in fallback):
        raise RouteConfigError("trusted_channels.fallback 须为非空字符串列表")
    if first != "kaggle-ollama" or first not in channels:
        raise RouteConfigError("可信组第一顺位须为 kaggle-ollama 且在 channels 中")
    if not all(x in channels for x in fallback):
        raise RouteConfigError("fallback 通道须在可信组 channels 中")

    forbidden = cfg.get("forbidden_channels")
    if not isinstance(forbidden, list) or not forbidden:
        raise RouteConfigError("缺 forbidden_channels")
    low_forbidden = {str(x).strip().lower() for x in forbidden}
    if not {"freecode-bridge", "pirten"}.issubset(low_forbidden):
        raise RouteConfigError("禁止通道清单须含 freecode-bridge 与 Pirten")
    if low_forbidden.intersection({str(x).strip().lower() for x in channels}):
        raise RouteConfigError("禁止通道与可信通道冲突")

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
            if not isinstance(e, dict) or not isinstance(e.get("pattern"), str) or not isinstance(e.get("replacement"), str):
                raise RouteConfigError("tier2_mask.rules.%s 条目须含 pattern/replacement" % cat)
            try:
                re.compile(e["pattern"])
            except re.error as exc:
                raise RouteConfigError("tier2_mask.rules.%s 正则非法: %s" % (cat, exc)) from exc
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


# ---------------------------------------------------------------- 档 1 / 档 2 命中核对
def _kw_pattern(kw: str) -> re.Pattern[str]:
    k = kw.casefold()
    if k.isascii():
        # 允许下划线邻接（IC_1D / alpha_5d 须命中 IC / alpha），仅挡字母数字
        return re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])")
    return re.compile(re.escape(k))


def _tier1_hits(text: str, factor_names: tuple[str, ...]) -> dict[str, Any]:
    low = text.casefold()
    pathy = low.replace("\\", "/")
    keywords: list[str] = []
    spans: list[tuple[int, int]] = []
    for kw in MENGMEN_KEYWORDS:
        pat = _kw_pattern(kw)
        found = False
        for m in pat.finditer(low):
            found = True
            spans.append((m.start(), m.end()))
        if found:
            keywords.append(kw)
    factors: list[str] = []
    for fid in factor_names:
        pat = re.compile(r"(?<![a-z0-9_])" + re.escape(fid.casefold()) + r"(?![a-z0-9_])")
        m = pat.search(low)
        if m:
            factors.append(fid)
            spans.append((m.start(), m.end()))
    paths = [p for p in MENGMEN_PATHS if p in pathy]
    for m in _ZH_PATH_CONTEXT_RE.finditer(low):
        word = next((w for w in MENGMEN_PATH_WORDS if w in m.group(0)), m.group(0))
        if word not in paths:
            paths.append(word)
        spans.append((m.start(), m.end()))
    return {"keywords": keywords, "factors": factors, "paths": paths, "spans": spans}


def _merged_span_chars(spans: list[tuple[int, int]]) -> int:
    total = 0
    cur_s, cur_e = -1, -1
    for s, e in sorted(spans):
        if s > cur_e:
            if cur_e >= 0:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e >= 0:
        total += cur_e - cur_s
    return total


def _tier2_mask(text: str, route: dict[str, Any]) -> tuple[list[str], str]:
    """返回 (命中类别, 不可逆打码后文本)。replacement 仅含掩码/反向引用，绝不回露原文。"""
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
            categories.append("person")
            masked = masked.replace(name, route["tier2_mask"]["default_mask"])
    return categories, masked


# ---------------------------------------------------------------- 纯函数：分类与裁决
def classify(text: str, *, route: dict[str, Any] | None = None,
             factor_names: tuple[str, ...] | None = None) -> int:
    """三档分类（纯函数、大小写不敏感、支持中文；0=无命中，1/2/3=对应档位）。

    优先级 档 3 > 档 2 > 档 1。档 3 定义：命中档 1 关键词 >= min_keywords 且
    关键词字符占比 >= significant_ratio（阈值在 config/outbound_route.yaml 可配）。
    """
    cfg = route or load_route()
    fnames = factor_names if factor_names is not None else load_factor_names()
    t1 = _tier1_hits(text, fnames)
    distinct_kw = set(t1["keywords"]) | set(t1["factors"])
    body_len = len(re.sub(r"\s+", "", text))
    ratio = (_merged_span_chars(t1["spans"]) / body_len) if body_len else 0.0
    if (len(distinct_kw) >= cfg["tier3"]["min_keywords"]
            and ratio >= float(cfg["tier3"]["significant_ratio"])):
        return 3
    t2_cats, _ = _tier2_mask(text, cfg)
    if t2_cats:
        return 2
    if t1["keywords"] or t1["paths"] or t1["factors"]:
        return 1
    return 0


def decide(text: str, *, channel: str, task_id: str | None = None,
           route: dict[str, Any] | None = None,
           factor_names: tuple[str, ...] | None = None) -> dict[str, Any]:
    """纯函数：内容三档 → 路由裁决；不发起网络、不改全局状态、不写文件。"""
    cfg = route or load_route()
    fnames = factor_names if factor_names is not None else load_factor_names()
    tier = classify(text, route=cfg, factor_names=fnames)
    t1 = _tier1_hits(text, fnames)
    t2_cats, t2_text = _tier2_mask(text, cfg)
    first = cfg["trusted_channels"]["first_priority"]
    fallback = list(cfg["trusted_channels"]["fallback"])
    hits: list[str] = []
    if tier == 3:
        hits = sorted(set(t1["keywords"]) | set(t1["factors"]) | set(t1["paths"]))
        return {
            "tier": 3, "action": "block", "task_id": task_id,
            "hits": hits, "original_channel": channel, "target_channel": None,
            "fallback_channels": [], "masked": False, "payload": "",
            "message": "【拦截】整段命门内容，禁止外发、禁止打码硬发；请更换可信通道（%s / %s）"
                       % (first, " / ".join(fallback)),
        }
    if tier == 2:
        hits = list(t2_cats)
        return {
            "tier": 2, "action": "mask", "task_id": task_id,
            "hits": hits, "original_channel": channel, "target_channel": channel,
            "fallback_channels": [], "masked": True, "payload": t2_text,
            "message": "【打码】标识信息已不可逆脱敏后照常发送",
        }
    if tier == 1:
        hits = sorted(set(t1["keywords"]) | set(t1["factors"]) | set(t1["paths"]))
        return {
            "tier": 1, "action": "reroute_trusted", "task_id": task_id,
            "hits": hits, "original_channel": channel, "target_channel": first,
            "fallback_channels": fallback, "masked": False, "payload": text,
            "message": "【改道】命中命门关键词/路径，自动改走可信通道 %s（兜底 %s）；禁止免费聚合与广告通道"
                       % (first, " / ".join(fallback)),
        }
    return {
        "tier": 0, "action": "allow", "task_id": task_id,
        "hits": [], "original_channel": channel, "target_channel": channel,
        "fallback_channels": [], "masked": False, "payload": text,
        "message": "【放行】未命中敏感清单",
    }


# ---------------------------------------------------------------- C3 台账留痕（flock + fail-closed）
def _write_trace(rec: dict[str, Any]) -> tuple[bool, str]:
    path = _trace_path()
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
            with open(fail_path, "a", encoding="utf-8") as ff:
                ff.write(json.dumps({"时间": _now_iso(), "error": err,
                                     "单号": rec.get("单号"), "档位": rec.get("档位"),
                                     "裁决": rec.get("裁决")}, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001
            pass
        _alert("台账留痕写失败，已记 %s：%s" % (fail_path, err))
        return False, err


def guard(text: str, *, channel: str, task_id: str | None = None,
          route: dict[str, Any] | None = None,
          factor_names: tuple[str, ...] | None = None) -> dict[str, Any]:
    """裁决 + 台账留痕。档 2 只写打码后文本，绝不落原文；其余档位不写载荷。"""
    d = decide(text, channel=channel, task_id=task_id, route=route, factor_names=factor_names)
    rec: dict[str, Any] = {
        "时间": _now_iso(),
        "单号": task_id or os.environ.get("OUTBOUND_TASK_ID", "UNKNOWN"),
        "档位": d["tier"],
        "命中项": d["hits"],
        "裁决": d["action"],
        "原通道": d["original_channel"],
        "目标通道": d["target_channel"],
        "原通道→目标通道": "%s→%s" % (d["original_channel"], d["target_channel"] or "无（拦截）"),
        "是否打码": d["masked"],
    }
    if d["tier"] == 2:
        rec["打码后文本"] = d["payload"]
    ok, err = _write_trace(rec)
    d["trace_ok"] = ok
    d["trace_error"] = err
    return d
