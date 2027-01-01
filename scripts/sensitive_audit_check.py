#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""敏感过滤漏放抽查：扫审计日志，复检放行到不可信渠道的记录。

审计日志不落原文（只有 hash/类别/信号计数），因此抽查复检的是记录一致性：
  1. category 为 project/uncertain/credential 却 released_to_original 且渠道
     非可信 → 疑似漏放；
  2. signals 含命门/策略/来源/凭据类信号却以 allow 放行到非可信渠道 → 疑似漏放；
  3. action 与 released_to_original 矛盾（如 block 却 released）→ 记录异常；
  4. 同一 content_sha256 出现互相矛盾的 category（一次 public 一次 project）
     且 public 那次放行到非可信渠道 → 疑似漏放（分类不稳定）；
  5. 旧台账 outbound_trace.jsonl 中档位 1/3 却裁决 allow/mask 且目标为
     不可信/未登记渠道 → 疑似漏放。
另可 --samples 传入 jsonl 样本（每行 {"text":..., "channel":...}），用当前
分类器复跑并与期望/记录比对，样本中项目/拿不准内容若判 allow/mask 到
非可信渠道即报疑似漏放。

用法：
  .venv/bin/python scripts/sensitive_audit_check.py
  .venv/bin/python scripts/sensitive_audit_check.py --audit <path> --trace <path>
  .venv/bin/python scripts/sensitive_audit_check.py --samples samples.jsonl
  .venv/bin/python scripts/sensitive_audit_check.py --json
退出码：0 无疑似漏放，1 有疑似漏放，2 用法/文件错误。
建议定期跑（如每周随研究简报，或接入现有监控定时）；本脚本只读，不改日志。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import outbound_guard as g  # noqa: E402

PROJECT_SIGNAL_KEYS = {
    "mengmen_keywords", "factor_names", "mengmen_paths", "strategy_strong",
    "strategy_weak_groups", "strategy_code_patterns", "project_source",
    "credential_path_patterns",
}


def _read_jsonl(path: Path) -> tuple[list[dict], list[str]]:
    records, errors = [], []
    if not path.is_file():
        return records, errors
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if isinstance(rec, dict):
                rec["_line"] = i
                records.append(rec)
            else:
                errors.append("%s:%d 非对象记录" % (path, i))
        except json.JSONDecodeError as exc:
            errors.append("%s:%d JSON 解析失败: %s" % (path, i, exc))
    return records, errors


def check_audit(records: list[dict], route) -> list[dict]:
    findings: list[dict] = []
    by_hash: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if r.get("content_sha256"):
            by_hash[r["content_sha256"]].append(r)
    for r in records:
        channel = str(r.get("channel", ""))
        tier = r.get("channel_tier") or g.channel_tier(channel, route)
        released = bool(r.get("released_to_original"))
        action = r.get("action")
        category = r.get("category")
        signals = r.get("signals") or {}
        base = {"source": "audit", "line": r.get("_line"), "time": r.get("time"),
                "task_id": r.get("task_id"), "channel": channel,
                "channel_tier": tier, "category": category, "action": action,
                "content_sha256": (r.get("content_sha256") or "")[:12]}
        if released and tier != "trusted" and category in ("project", "uncertain", "credential"):
            findings.append({**base, "reason": "%s 内容放行到非可信渠道" % category})
        if released and tier != "trusted" and action == "allow" \
                and PROJECT_SIGNAL_KEYS.intersection(signals):
            findings.append({**base, "reason": "含项目信号 %s 却 allow 放行"
                             % sorted(PROJECT_SIGNAL_KEYS.intersection(signals))})
        if action == "block" and released:
            findings.append({**base, "reason": "action=block 但 released_to_original=true，记录矛盾"})
        if action in ("reroute_trusted", "mask_and_reroute_trusted") and released:
            findings.append({**base, "reason": "改道裁决却标记放行原渠道，记录矛盾"})
        h = r.get("content_sha256")
        if h and released and tier != "trusted" and category == "public":
            cats = {x.get("category") for x in by_hash[h]}
            if cats.intersection({"project", "uncertain", "credential"}):
                findings.append({**base, "reason": "同一 hash 另有 %s 分类记录，本次 public 放行疑似漏放"
                                 % sorted(c for c in cats if c)})
    return findings


def check_trace(records: list[dict], route) -> list[dict]:
    findings: list[dict] = []
    for r in records:
        tier_no = r.get("档位")
        action = r.get("裁决")
        target = r.get("目标通道") or ""
        if tier_no in (1, 3) and action in ("allow", "mask") \
                and g.channel_tier(str(target), route) != "trusted":
            findings.append({
                "source": "trace", "line": r.get("_line"), "time": r.get("时间"),
                "task_id": r.get("单号"), "channel": target,
                "channel_tier": g.channel_tier(str(target), route),
                "category": r.get("分类"), "action": action,
                "content_sha256": (r.get("content_sha256") or "")[:12],
                "reason": "旧台账档位 %s 却 %s 到非可信渠道" % (tier_no, action)})
    return findings


def check_samples(path: Path, route) -> tuple[list[dict], int]:
    findings: list[dict] = []
    samples, errors = _read_jsonl(path)
    for e in errors:
        findings.append({"source": "samples", "reason": e})
    for s in samples:
        text = str(s.get("text", ""))
        channel = str(s.get("channel", ""))
        d = g.decide(text, channel=channel, route=route,
                     source_path=s.get("source_path"), context=s.get("context"))
        if d["category"] in ("project", "uncertain", "credential") \
                and d["released_to_original"] and d["channel_tier"] != "trusted":
            findings.append({"source": "samples", "line": s.get("_line"),
                             "channel": channel, "channel_tier": d["channel_tier"],
                             "category": d["category"], "action": d["action"],
                             "content_sha256": d["content_sha256"][:12],
                             "reason": "样本复检：%s 内容被放行到非可信渠道" % d["category"]})
    return findings, len(samples)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="敏感过滤漏放抽查（只读）")
    ap.add_argument("--audit", default=None, help="审计日志路径（默认 sensitive_audit.jsonl）")
    ap.add_argument("--trace", default=None, help="旧台账路径（默认 outbound_trace.jsonl）")
    ap.add_argument("--samples", default=None, help="样本 jsonl：每行 {text, channel}")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        route = g.load_route()
    except g.RouteConfigError as exc:
        print("配置错误: %s" % exc, file=sys.stderr)
        return 2
    audit_path = Path(args.audit) if args.audit else g._audit_path(route)
    trace_path = Path(args.trace) if args.trace else g._trace_path()
    audit_recs, audit_errs = _read_jsonl(audit_path)
    trace_recs, trace_errs = _read_jsonl(trace_path)
    findings = check_audit(audit_recs, route) + check_trace(trace_recs, route)
    for e in audit_errs + trace_errs:
        findings.append({"source": "parse", "reason": e})
    released_untrusted = [r for r in audit_recs
                          if r.get("released_to_original")
                          and (r.get("channel_tier") or g.channel_tier(str(r.get("channel", "")), route)) != "trusted"]
    sample_count = 0
    if args.samples:
        sp = Path(args.samples)
        if not sp.is_file():
            print("样本文件不存在: %s" % sp, file=sys.stderr)
            return 2
        sf, sample_count = check_samples(sp, route)
        findings += sf
    summary = {
        "audit_log": str(audit_path), "audit_records": len(audit_recs),
        "released_to_untrusted": len(released_untrusted),
        "trace_log": str(trace_path), "trace_records": len(trace_recs),
        "samples_checked": sample_count,
        "suspected_leaks": len(findings),
        "findings": findings,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("审计日志 %s：%d 条，其中放行到非可信渠道 %d 条"
              % (audit_path, len(audit_recs), len(released_untrusted)))
        print("旧台账 %s：%d 条" % (trace_path, len(trace_recs)))
        if args.samples:
            print("样本复检 %d 条" % sample_count)
        if findings:
            print("疑似漏放 %d 条：" % len(findings))
            for f in findings:
                print("  - [%s line=%s] %s channel=%s category=%s action=%s hash=%s"
                      % (f.get("source"), f.get("line"), f.get("reason"),
                         f.get("channel"), f.get("category"), f.get("action"),
                         f.get("content_sha256")))
        else:
            print("疑似漏放 0 条")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
