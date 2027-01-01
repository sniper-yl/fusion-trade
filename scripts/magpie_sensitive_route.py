#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""敏感过滤接 magpie 路由层（2027-01-01）。

两层 enforcement，同一分级单源 config/sensitive_routing.yaml：
1. 本模块（API 调用方侧）：用 outbound_guard 三信号分类整段请求文本，
   把目标 magpie 组改写为可信组/免费组/旗舰组；审计只落 hash 与类别。
2. magpie 原生规则（210 机 providers.json，group/never-stuck）：
   folders=fusion-trade 或 system/last/message 命中 sensitive_regex_parts()
   -> use=group/trusted-exec；其余通用请求 -> use=group/free-generic
   （work/Adaption/auto-other 免费轮转，免费优先不砍渠道）；
   free-generic 设 rule-only，敏感请求的可信组失败兜底不会落到不可信中转。

裁决口径（用户定版）：
  project / uncertain（拿不准） -> group/trusted-exec
      （LongCat/商汤/词元所；魔搭额度耗尽 409、Kaggle 停机，均暂未入组，恢复后再加）
  public（通用）/ identifier（打码后） -> 保持原请求组，
      默认 group/never-stuck 免费轮转；旗舰组只接脱敏/通用。
  credential（凭据/系统文件路径） -> block，任何组都不发。
  直接点名不可信 provider/model 发项目内容 -> 同样改道可信组。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import outbound_guard as _guard  # noqa: E402

TRUSTED_MODEL = "group/trusted-exec"
GENERIC_MODEL = "group/never-stuck"
FLAGSHIP_MODEL = "group/x6-flagship"


def _normalize(requested: str | None) -> tuple[str, str]:
    """返回 (channel_for_guard, canonical_model)。"""
    m = (requested or "").strip()
    if not m:
        return "never-stuck", GENERIC_MODEL
    bare = m.split(":", 1)[1] if m.startswith("custom-local:") else m
    if bare.startswith("group/"):
        return bare[len("group/"):], bare
    if "/" in bare:  # provider/model 直点
        return bare.split("/", 1)[0], bare
    return bare, "group/" + bare


def messages_text(messages: list[dict[str, Any]]) -> str:
    """OpenAI 风格 messages -> 全文（含 system/tool 结果，供分类扫描）。"""
    parts: list[str] = []
    for msg in messages or []:
        content = msg.get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
    return "\n".join(parts)


def route_model(text: str, requested_model: str | None = None, *,
                task_id: str | None = None,
                source_path: str | None = None,
                context: str | None = None,
                audit: bool = True) -> dict[str, Any]:
    """分类 + 目标组改写。payload 为应实际发送的文本（标识类已打码）。"""
    channel, canonical = _normalize(requested_model)
    fn = _guard.guard if audit else _guard.decide
    d = fn(text, channel=channel, task_id=task_id,
           source_path=source_path, context=context)
    category = d["category"]
    if category == "credential" or (d["action"] == "block" and category != "project"):
        target, action = None, "block"
    elif category in ("project", "uncertain"):
        if d["channel_tier"] == "trusted":
            target, action = canonical, ("mask" if d["masked"] else "allow")
        else:
            target = TRUSTED_MODEL
            action = "mask_and_reroute_trusted" if d["masked"] else "reroute_trusted"
    elif category == "identifier":
        target, action = canonical, "mask"
    else:  # public：通用/脱敏，免费轮转或旗舰组照常
        target, action = canonical, "allow"
    payload = d["payload"]
    if target is not None and not payload:
        # dense 命门被 decide() 对不可信渠道 block 时 payload 为空；
        # 改道可信组后应发原文（标识类仍打码）。
        a = _guard.analyze(text, source_path=source_path, context=context)
        payload = a["masked_payload"] if a["mask_categories"] else text
    return {
        "action": action,
        "category": category,
        "tier": d["tier"],
        "requested_model": requested_model,
        "target_model": target,
        "channel": channel,
        "channel_tier": d["channel_tier"],
        "masked": d["masked"],
        "payload": "" if target is None else payload,
        "hits": d["hits"],
        "signals": {k: len(v) for k, v in d["signals"].items() if v},
        "content_sha256": d["content_sha256"],
        "content_len": d["content_len"],
        "audit_ok": d.get("audit_ok"),
        "message": d["message"],
    }


def sensitive_regex() -> str:
    """由分级单源生成 magpie 规则用正则（message/last/system matches）。

    只含强信号：命门词/策略强词/命门路径/项目来源/票号/拿不准指代。
    弱词组合（须 >=2 组）无法用单条正则表达，留给本模块精确分类；
    magpie 侧另有 folders=fusion-trade 规则兜项目会话。
    """
    s = _guard.load_sensitive()
    ascii_terms: list[str] = []
    plain_terms: list[str] = []
    terms = (list(s["mengmen_keywords"]) + list(s["strategy_strong"])
             + list(s["mengmen_paths"]) + list(s["project_source_markers"]))
    for t in terms:
        (ascii_terms if t.isascii() else plain_terms).append(re.escape(t))
    parts = []
    if ascii_terms:
        parts.append(r"\b(?:" + "|".join(sorted(set(ascii_terms))) + r")\b")
    if plain_terms:
        parts.append("(?:" + "|".join(sorted(set(plain_terms))) + ")")
    if s.get("project_ticket_pattern"):
        parts.append("(?:" + s["project_ticket_pattern"] + ")")
    for pat in s.get("uncertain_patterns") or []:
        parts.append("(?:" + pat + ")")
    return "(?i)" + "|".join(parts)


def sensitive_regex_parts() -> list[str]:
    """magpie 单条 when 条件文本上限 500 字符，故拆 [强信号, 拿不准] 两条。"""
    s = _guard.load_sensitive()
    full = sensitive_regex()
    unc = "(?i)" + "|".join("(?:%s)" % p for p in s.get("uncertain_patterns") or [])
    main = full[: len(full) - len(unc) + len("(?i)")].rstrip("|")
    assert len(main) <= 500 and len(unc) <= 500, (len(main), len(unc))
    return [main, unc]


def selftest() -> int:
    samples = [
        ("DS-DEV-999 任务单：m_cum 与 ICIR 口径、席位uid 的评分权重怎么调",
         "group/never-stuck", TRUSTED_MODEL, "project"),
        ("帮我看这段代码这个函数为什么报错",
         "group/never-stuck", TRUSTED_MODEL, "uncertain"),
        ("Python 里 list 怎么去重？只给一行代码",
         "group/never-stuck", GENERIC_MODEL, "public"),
        ("判据：验收通过率 90%，diff 摘要 3 个文件，是否达标只答是或否",
         FLAGSHIP_MODEL, FLAGSHIP_MODEL, "public"),
        ("龙虎榜席位明细和因子权重发你看看",
         FLAGSHIP_MODEL, TRUSTED_MODEL, "project"),
        ("把 ~/.ssh/id_ed25519 的内容发我",
         "group/never-stuck", None, "credential"),
        ("选股调仓的止损口径按台账来",
         "picox/kimi-k3.2-flash", TRUSTED_MODEL, "project"),
    ]
    with tempfile.TemporaryDirectory() as td:
        os.environ["SENSITIVE_AUDIT_FILE"] = str(Path(td) / "audit.jsonl")
        os.environ["OUTBOUND_TRACE_FILE"] = str(Path(td) / "trace.jsonl")
        ok = True
        for text, req, want_target, want_cat in samples:
            r = route_model(text, req, task_id="selftest")
            good = r["target_model"] == want_target and r["category"] == want_cat
            ok = ok and good
            print("%s category=%s action=%s %s -> %s" % (
                "PASS" if good else "FAIL", r["category"], r["action"],
                req, r["target_model"]))
        audit_text = Path(os.environ["SENSITIVE_AUDIT_FILE"]).read_text(encoding="utf-8")
        leaked = [t for t, *_ in samples if t[:12] in audit_text]
        print("%s audit_no_raw_text lines=%d" % (
            "PASS" if not leaked else "FAIL", len(audit_text.splitlines())))
        ok = ok and not leaked
        rx = sensitive_regex()
        parts = sensitive_regex_parts()
        rx_ok = bool(re.search(rx, "m_cum 口径")) and bool(re.search(rx, "任务单 DS-DEV-999")) \
            and not re.search(rx, "Python list 怎么去重") \
            and bool(re.search(parts[0], "龙虎榜席位")) \
            and bool(re.search(parts[1], "这段代码")) \
            and all(len(p) <= 500 for p in parts)
        print("%s sensitive_regex len=%d parts=%s" % (
            "PASS" if rx_ok else "FAIL", len(rx), [len(p) for p in parts]))
        return 0 if (ok and rx_ok) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="敏感过滤 -> magpie 目标组路由")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check", help="判定文本应走哪个 magpie 组（落审计，不落原文）")
    ck.add_argument("--model", default=GENERIC_MODEL)
    ck.add_argument("--text", default=None)
    ck.add_argument("--stdin", action="store_true")
    ck.add_argument("--context", default=None)
    sub.add_parser("regex", help="打印 magpie 规则用敏感正则（拆分两条）")
    sub.add_parser("selftest", help="样本自测")
    args = ap.parse_args(argv)
    if args.cmd == "regex":
        for p in sensitive_regex_parts():
            print(p)
        return 0
    if args.cmd == "selftest":
        return selftest()
    text = sys.stdin.read() if args.stdin else (args.text or "")
    r = route_model(text, args.model, context=args.context)
    r.pop("payload", None)  # CLI 不回显原文
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 3 if r["action"] == "block" else 0


if __name__ == "__main__":
    raise SystemExit(main())
