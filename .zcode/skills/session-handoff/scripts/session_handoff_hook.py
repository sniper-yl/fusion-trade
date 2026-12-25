#!/usr/bin/env python3
"""ZCode UserPromptSubmit hook: mechanical long-session handoff trigger.

Reads hook event JSON from stdin, counts assistant turns from the transient
transcript (with a persistent per-session fallback), and injects
additionalContext when the session hits the handoff window, crosses a day
boundary, or the user explicitly asks for a handoff.

Never blocks the request; any internal error results in a silent allow.
"""

import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime

START_ROUND = int(os.environ.get("SESSION_HANDOFF_START_ROUND", "78"))
MAX_TRANSCRIPT_BYTES = 20 * 1024 * 1024
KEYWORDS = ("整理交接", "准备换新会话", "handoff", "交接单", "换新会话", "开新会话")


def _read_stdin():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception as exc:
        sys.stderr.write("[session-handoff] stdin parse failed: %s\n" % exc)
        return {}


def _get(data, *names):
    for name in names:
        if data.get(name) not in (None, ""):
            return data.get(name)
    return None


def _state_path():
    home = os.path.expanduser("~")
    base = os.path.join(home, ".zcode", "session-handoff")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "state.json")


def _load_state():
    try:
        with open(_state_path(), "r", encoding="utf-8") as fh:
            obj = json.load(fh)
            return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _save_state(state):
    path = _state_path()
    try:
        fd, tmp = tempfile.mkstemp(prefix=".state-", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(state, fh, ensure_ascii=False)
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    except Exception as exc:
        sys.stderr.write("[session-handoff] state write failed: %s\n" % exc)


def _count_transcript(path):
    """Return (assistant_turns, tool_calls, user_messages) or (None, None, None)."""
    if not path or not os.path.isfile(path):
        return None, None, None
    try:
        if os.path.getsize(path) > MAX_TRANSCRIPT_BYTES:
            return None, None, None
        assistant_turns = 0
        tool_calls = 0
        user_messages = 0
        parsed = 0
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if not isinstance(row, dict):
                    continue
                parsed += 1
                role = row.get("role") or row.get("type")
                msg = row.get("message")
                if isinstance(msg, dict):
                    role = role or msg.get("role")
                    content = msg.get("content")
                else:
                    content = row.get("content")
                if role == "assistant":
                    assistant_turns += 1
                elif role == "user":
                    user_messages += 1
                if isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "tool_use":
                            tool_calls += 1
        if parsed == 0:
            return None, None, None
        return assistant_turns, tool_calls, user_messages
    except Exception as exc:
        sys.stderr.write("[session-handoff] transcript read failed: %s\n" % exc)
        return None, None, None


def _emit(context):
    sys.stdout.write(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": context,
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
    event = _get(data, "hook_event_name", "hookEventName") or "UserPromptSubmit"
    if event != "UserPromptSubmit":
        return 0

    session_id = (
        _get(data, "session_id", "sessionId")
        or os.environ.get("ZCODE_SESSION_ID")
        or os.environ.get("CLAUDE_SESSION_ID")
        or "unknown"
    )
    cwd = _get(data, "cwd") or os.environ.get("ZCODE_PROJECT_DIR") or os.getcwd()
    transcript = _get(data, "transcript_path", "transcriptPath")
    prompt = _get(data, "prompt") or ""
    key = hashlib.sha256(("%s|%s" % (cwd, session_id)).encode("utf-8")).hexdigest()[:24]
    today = datetime.now().strftime("%Y-%m-%d")

    state = _load_state()
    entry = state.get(key)
    if not isinstance(entry, dict):
        entry = {"first_seen_date": today, "prompt_count": 0, "triggered_at": None}
    first_day = entry.get("first_seen_date") or today
    entry["first_seen_date"] = first_day
    entry["prompt_count"] = int(entry.get("prompt_count", 0)) + 1
    entry["last_seen"] = today

    turns, tool_calls, _users = _count_transcript(transcript)
    if turns is None:
        turns = int(entry.get("last_turns", 0))
        estimate = "按用户提交次数估算（transcript 不可用）"
        effective = entry["prompt_count"]
    else:
        estimate = "按 transcript 助手轮次统计"
        effective = turns
        entry["last_turns"] = turns

    reasons = []
    if effective >= START_ROUND:
        reasons.append("轮次达到 %d（阈值 %d）" % (effective, START_ROUND))
    if first_day != today:
        reasons.append("会话跨日（%s -> %s）" % (first_day, today))
    lowered = prompt.lower() if isinstance(prompt, str) else ""
    if any(k.lower() in lowered for k in KEYWORDS):
        reasons.append("用户主动要求交接")

    state[key] = entry
    _save_state(state)

    if not reasons:
        return 0

    basis = "统计口径：%s，助手轮次 %d，工具调用 %d，用户提交 %d" % (
        estimate,
        turns if turns is not None else -1,
        tool_calls if tool_calls is not None else -1,
        entry["prompt_count"],
    )
    context = (
        "【长会话交接触发｜%s】%s。\n"
        "请先安全收尾，再严格按 `.zcode/skills/session-handoff/SKILL.md` 执行交接：\n"
        "1) 将任务目标与验收口径、已完成改动、已验证状态、下一步立刻执行、关键约束与已排雷事项写入项目根目录 `HANDOFF.md`；\n"
        "2) 复查零敏感信息（不得复制脚本/日志中的密码、Token、私钥）；\n"
        "3) 明确提示用户开启新会话，并发送「请阅读项目根目录的 HANDOFF.md，核对当前代码与进度后继续未完成任务。」\n"
        "新会话先读 HANDOFF.md 接棒，不重做已完成且已验证的工作。"
    ) % ("；".join(reasons), basis)
    _emit(context)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        sys.stderr.write("[session-handoff] fatal: %s\n" % exc)
        sys.exit(0)
