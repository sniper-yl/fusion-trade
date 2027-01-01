#!/usr/bin/env python3
"""scripts/flagship_prereview.py —— 旗舰预审接入点（05 §十五.6）。

触发条件（满足任一才用，低频把关、旗舰额度贵）：
  1. 同单两次实质失败（粗评/R11 打回累计 2 次）——暂停原样重投，先诊断根因；
  2. 关键单：写生产库、改口径/红线相关、结案判据争议，派单/粗评前主动预审。
旗舰意见只是诊断参考，不替代 PM/守门人亲跑验收（05 §十五.1）与 R11。

安全边界：
  - 只组装「判据摘录 + diff 摘要 + 交付标题/证据行摘录」，不送全文；
  - 敏感过滤（config/sensitive_routing.yaml 分级 + scripts/outbound_guard.py）：
    X6 属不可信中转，默认不接项目内容。派单/交付摘录按项目来源判定，
    发送/dry-run 前先过 guard，未放行即拦截（exit 3，只报分类不回显原文）；
    如需继续预审，--channel 指向可信渠道并把 endpoint/model 换到可信组；
  - 标识脱敏：sk-/Bearer/token=、绝对路径、内网 IP、邮箱一律打码；
  - 超长截断（--max-chars，默认 12000 字符）；
  - 默认 --dry-run 只打印将发送的 endpoint/model/payload，不发网络请求；
    真调用必须显式 --execute。调用 magpie 旗舰组 group/x6-flagship，
    不改 magpie 配置；API key 只从环境变量 MAGPIE_API_KEY 读（可为空）。

用法：
  .venv/bin/python scripts/flagship_prereview.py <派单.md> [交付.md] [x.patch]
  .venv/bin/python scripts/flagship_prereview.py --tid DS-DEV-001 派单.md --execute
  .venv/bin/python scripts/flagship_prereview.py --selftest
退出码：0 成功/dry-run；2 用法/文件错误；3 命门拦截；4 调用失败。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENDPOINT = "http://172.18.56.210:3425/v1/chat/completions"
DEFAULT_MODEL = "group/x6-flagship"
# 05 §十三.1 命门关键词（与 scripts/outbound_guard.py MENGMEN_KEYWORDS 同源，勿单边改）
MENGMEN_KEYWORDS = ("IC", "ICIR", "α", "alpha", "m_cum", "admitted",
                    "席位 uid", "席位uid", "席位_uid", "seat_uid", "龙虎榜",
                    "评分权重", "仓位规则")
MENGMEN_PATHS = ("strategy/", "scoring/", "factor/", "panel/", "lhb/", "纲领/", "台账")
MASK_RULES = [
    (re.compile(r"(?i)\bsk-[A-Za-z0-9_\-]+"), "sk-***"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]+"), "Bearer ***"),
    (re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token|token)\s*[:=]\s*\S+"), r"\1=***"),
    (re.compile(r"(?:[A-Za-z]:[\\/]|/)(?:Users|home|opt|srv|var|tmp|workspace|mnt|data)[\\/][^\s]+"), "***"),
    (re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?::\d+)?\b"), "***"),
    (re.compile(r"\b[A-Za-z0-9._\-]+@[A-Za-z0-9._\-]+\b"), "***"),
]
CRITERIA_RE = re.compile(r"(验收|判据|阻塞|非阻塞|反例|预算|澄清|遗留|^\s*[-|].*\b[AR]\d+\b|§三)")


def load_factor_names(root: Path = REPO_ROOT) -> tuple[str, ...]:
    p = root / "config" / "factor_catalog.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return tuple(str(f["factor_id"]) for f in data.get("factors", []) if f.get("factor_id"))
    except Exception:
        return ()  # 读不到不造数；关键词清单仍拦截，dry-run 输出中标注


def mengmen_hits(text: str, factor_names: tuple[str, ...]) -> dict[str, int]:
    hits: dict[str, int] = {}
    kw = [k for k in MENGMEN_KEYWORDS
          if (re.search(rf"(?<![A-Za-z]){re.escape(k)}(?![A-Za-z])", text) if k.isascii() and k.isalpha()
              else k in text)]
    if kw:
        hits["命门关键词"] = len(kw)
    paths = [p for p in MENGMEN_PATHS if p in text]
    if paths:
        hits["命门路径"] = len(paths)
    fac = [f for f in factor_names if f and f in text]
    if fac:
        hits["因子名"] = len(fac)
    return hits


def mask(text: str) -> str:
    for rx, rep in MASK_RULES:
        text = rx.sub(rep, text)
    return text


def extract_criteria(text: str, limit: int = 120) -> str:
    lines = [ln.rstrip() for ln in text.splitlines() if CRITERIA_RE.search(ln)]
    return "\n".join(lines[:limit]) if lines else "（未抽到判据行，请检查派单 §三/§三-C）"


def diff_summary(text: str) -> str:
    files, adds, dels, hunks = [], 0, 0, 0
    for ln in text.splitlines():
        if ln.startswith("diff --git "):
            files.append(ln.split()[-1])
        elif ln.startswith("@@"):
            hunks += 1
        elif ln.startswith("+") and not ln.startswith("+++"):
            adds += 1
        elif ln.startswith("-") and not ln.startswith("---"):
            dels += 1
    head = [ln for ln in text.splitlines()
            if ln.startswith(("diff --git", "+++", "---", "@@"))][:60]
    return (f"文件 {len(files)} 个：{', '.join(files[:20])}\n"
            f"hunk {hunks}，新增行 {adds}，删除行 {dels}\n" + "\n".join(head))


def delivery_excerpt(text: str, limit: int = 60) -> str:
    keep = [ln.rstrip() for ln in text.splitlines()
            if ln.startswith("#") or ln.startswith("| E") or "rc=" in ln]
    return "\n".join(keep[:limit]) if keep else text[:2000]


def build_prompt(paths: list[Path], tid: str, max_chars: int) -> str:
    sections = [f"# 旗舰预审诊断请求{f'（{tid}）' if tid else ''}",
                "你是独立预审诊断者。只依据下面脱敏摘录判断：失败根因更像"
                "判据问题/实现问题/证据问题中的哪类？给出最小修复路径与"
                "是否应拆单/改判据。不要臆测摘录之外的代码与数据。"]
    for p in paths:
        text = p.read_text(encoding="utf-8", errors="ignore")
        if p.suffix in (".patch", ".diff"):
            body, kind = diff_summary(text), "diff 摘要"
        elif "派单" in p.name or "dispatch" in p.name:
            body, kind = extract_criteria(text), "判据摘录"
        else:
            body, kind = delivery_excerpt(text), "交付摘录（标题/证据行）"
        sections.append(f"\n## {kind}：{p.name}\n{body}")
    prompt = mask("\n".join(sections))
    if len(prompt) > max_chars:
        prompt = prompt[:max_chars] + f"\n…[超长截断，原长 {len(prompt)} 字符，上限 {max_chars}]"
    return prompt


def call_flagship(endpoint: str, model: str, prompt: str, timeout: int) -> str:
    payload = json.dumps({"model": model, "temperature": 0.2,
                          "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(endpoint, data=payload,
                                 headers={"Content-Type": "application/json"})
    key = os.environ.get("MAGPIE_API_KEY", "").strip()
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    return data["choices"][0]["message"]["content"]


def selftest() -> int:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        dispatch = d / "派单-DS-DEV-001-示例-开发.md"
        dispatch.write_text("# 派单\n## §三 验收门槛\n- A1 阻塞：pytest 全过 rc=0\n"
                            "- R1 反例：非法输入必须拒绝\n路径 /home/super/x token=abc123\n",
                            encoding="utf-8")
        patch = d / "x.patch"
        patch.write_text("diff --git a/scripts/a.py b/scripts/a.py\n--- a/scripts/a.py\n"
                         "+++ b/scripts/a.py\n@@ -1 +1 @@\n-old\n+new\n", encoding="utf-8")
        prompt = build_prompt([dispatch, patch], "DS-DEV-001", 12000)
        assert "A1 阻塞" in prompt and "新增行 1" in prompt, prompt
        assert "abc123" not in prompt and "/home/super" not in prompt, prompt
        assert not mengmen_hits(prompt, ()), prompt
        bad = build_prompt([dispatch], "", 12000) + "\nICIR 与龙虎榜"
        assert mengmen_hits(bad, ()), "命门应命中"
        long_prompt = build_prompt([dispatch], "", 50)
        assert "超长截断" in long_prompt
        # 敏感过滤接入自测：派单摘录发 X6（不可信）须拦截，发可信组须放行
        os.environ["SENSITIVE_AUDIT_FILE"] = str(d / "audit.jsonl")
        os.environ["OUTBOUND_TRACE_FILE"] = str(d / "trace.jsonl")
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import outbound_guard as _guard
        d_x6 = _guard.guard(prompt, channel="x6-flagship", source_path=str(dispatch))
        assert not d_x6["released_to_original"], d_x6["action"]
        d_tr = _guard.guard(prompt, channel="trusted-exec", source_path=str(dispatch))
        assert d_tr["released_to_original"], d_tr["action"]
    print("SELFTEST PASS")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="旗舰预审：脱敏判据+diff摘要送 magpie 旗舰组诊断（默认 dry-run）")
    ap.add_argument("paths", nargs="*", help="派单/交付/patch 文件路径")
    ap.add_argument("--tid", default="")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--channel", default="x6-flagship",
                    help="目标渠道分级名（默认 x6-flagship=不可信；可信组如 trusted-exec）")
    ap.add_argument("--max-chars", type=int, default=12000)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--dry-run", action="store_true", help="只打印将发送内容（默认行为）")
    ap.add_argument("--execute", action="store_true", help="显式真调用（不加则绝不发网络请求）")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.paths:
        ap.error("至少给一个派单/交付/patch 路径")
    paths = [Path(p) for p in args.paths]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        print(f"文件不存在：{missing}", file=sys.stderr)
        return 2
    prompt = build_prompt(paths, args.tid, args.max_chars)
    factors = load_factor_names()
    # 敏感过滤接入（2027-01-01）：渠道分级 + 三信号分类 + 审计日志。
    # guard 为旧 mengmen_hits 的超集（命门词/因子名/路径 + 策略逻辑 + 来源），
    # 且按渠道分级裁决：可信渠道放行项目内容，不可信渠道拦截。
    # 派单/交付文件按项目来源判定；不可信渠道（默认 X6）不接项目内容。
    try:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import outbound_guard as _guard
        decision = _guard.guard(prompt, channel=args.channel,
                                task_id=args.tid or None,
                                source_path=str(paths[0]))
    except Exception as e:  # 配置/加载失败 fail-closed，不发送
        print(f"⛔ 敏感过滤不可用，fail-closed 不发送：{type(e).__name__}: {e}",
              file=sys.stderr)
        return 3
    # 防误标：渠道标可信但 model 仍是不可信组（如 group/x6-flagship）时，
    # 真调用拦截、dry-run 警告，避免借可信标签把项目内容发到中转。
    if decision["channel_tier"] == "trusted" \
            and _guard.channel_tier(args.model) == "untrusted":
        if args.execute:
            print(f"⛔ 渠道标为可信 {args.channel} 但 model={args.model} 属不可信组，"
                  "拒绝真调用；请把 endpoint/model 换到可信组", file=sys.stderr)
            return 3
        print(f"⚠️ 渠道标为可信 {args.channel} 但 model={args.model} 属不可信组，"
              "dry-run 仅打印不发送；真调用会被拦截", file=sys.stderr)
    if not decision["released_to_original"]:
        print(f"⛔ 敏感过滤拦截，不发送到 {args.channel}：分类={decision['category']} "
              f"裁决={decision['action']}。{decision['message']}",
              file=sys.stderr)
        return 3
    prompt = decision["payload"]
    payload = {"model": args.model, "temperature": 0.2,
               "messages": [{"role": "user", "content": prompt}]}
    if not args.execute:
        print(f"[dry-run] 不发网络请求。endpoint={args.endpoint} model={args.model} "
              f"prompt字符数={len(prompt)} 因子名单已核={len(factors)} 个")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    try:
        print(call_flagship(args.endpoint, args.model, prompt, args.timeout))
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
        print(f"旗舰调用失败：{e}", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
