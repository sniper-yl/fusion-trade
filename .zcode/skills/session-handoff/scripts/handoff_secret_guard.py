#!/usr/bin/env python3
"""ZCode PreToolUse hook: mechanically block plaintext secrets in HANDOFF.md.

Only inspects Write/Edit/ApplyPatch calls targeting HANDOFF.md. Uses generic
credential patterns (never hardcodes real passwords or tokens) and skips lines
that clearly contain placeholders. Any internal error fails open.
"""

import json
import os
import re
import sys

PATTERNS = [
    ("URL 内联凭据", re.compile(r"https?://[^\s/@:]+:[^\s/@]+@")),
    ("私钥头", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    (
        "明文凭据赋值",
        re.compile(
            r"(?i)(?:\b(?:password|passwd|pwd|api[_-]?key|access[_-]?token|secret[_-]?key|"
            r"client[_-]?secret|token)\b|密码|口令|令牌|密钥)\s*[:=]\s*['\"]?[A-Za-z0-9@._~+/!#%^&*-]{8,}"
        ),
    ),
    ("平台 Token 形状", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
]
PLACEHOLDERS = ("***", "redacted", "your_", "example", "placeholder", "示例", "占位", "<", "${")
MAX_SCAN_BYTES = 1024 * 1024


def _read_stdin():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception as exc:
        sys.stderr.write("[handoff-secret-guard] stdin parse failed: %s\n" % exc)
        return {}


def _get(data, *names):
    for name in names:
        if data.get(name) not in (None, ""):
            return data.get(name)
    return None


def _scan(text):
    if not isinstance(text, str):
        return None
    for line in text.splitlines():
        lowered = line.lower()
        if any(marker in lowered for marker in PLACEHOLDERS):
            continue
        for label, pattern in PATTERNS:
            if pattern.search(line):
                return label
    return None


def _emit_deny(reason):
    sys.stdout.write(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            },
            ensure_ascii=False,
        )
    )


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

    data = _read_stdin()
    event = _get(data, "hook_event_name", "hookEventName") or "PreToolUse"
    if event != "PreToolUse":
        return 0

    tool_input = _get(data, "tool_input", "toolInput")
    if not isinstance(tool_input, dict):
        return 0
    path = _get(tool_input, "file_path", "filePath", "path")
    if not isinstance(path, str) or os.path.basename(path).lower() != "handoff.md":
        return 0

    chunks = [
        _get(tool_input, "content"),
        _get(tool_input, "new_string", "newString"),
        _get(tool_input, "patch"),
    ]
    if isinstance(path, str) and os.path.isfile(path):
        try:
            if os.path.getsize(path) <= MAX_SCAN_BYTES:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    chunks.append(fh.read())
        except Exception:
            pass

    for chunk in chunks:
        hit = _scan(chunk)
        if hit:
            _emit_deny(
                "HANDOFF.md 命中疑似明文凭据（%s）。请脱敏后再写入；不得复制脚本、台账或日志中的密码、"
                "Token、私钥。占位符请写 *** 或 REDACTED。" % hit
            )
            return 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        sys.stderr.write("[handoff-secret-guard] fatal: %s\n" % exc)
        sys.exit(0)
