#!/usr/bin/env python3
"""待转发清单聚合器（B 方案）：扫 orchestrator 卡住单 → 生成单一转发清单 + notify-send 提醒。

设计：
- 只读 orchestrator 状态文件，不改任何状态（巡检纪律）
- 输出 流转/待转发清单.md（工作文件，不入 git）
- 新卡单（未见过）才 notify-send 弹窗，避免刷屏
- 用法：python _pending_digest.py [--dry-run]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORCH = os.path.join(ROOT, "orchestrator", "v1")
FLOW = os.path.join(ROOT, "虚拟团队", "流转")
INDEX = os.path.join(FLOW, "00-任务闭环索引.md")
DIGEST = os.path.join(FLOW, "待转发清单.md")
SEEN = os.path.join(ROOT, "data", ".digest_seen.json")

# state_map 在 orchestrator/v1（与 scripts/ 不同级），运行期动态加入 sys.path。
# 单测/隔离环境缺该模块时降级为「不做 inbox 兼容判定」，不影响其余逻辑。
_V1_DIR = os.path.join(ROOT, "orchestrator", "v1")
if _V1_DIR not in sys.path:
    sys.path.insert(0, _V1_DIR)
try:
    import state_map  # noqa: E402
except ImportError:  # pragma: no cover - 仅异常环境
    state_map = None

# 单号段 → 角色（DS-*/SL-* 第 2 段），供 check/dev 态按角色映射会话名（C2）。
ROLE_BY_SEGMENT: dict[str, str] = {
    "DE": "de", "DEV": "dev", "QA": "qa", "AR": "ar", "PM": "pm",
}
SESSION_LABEL: dict[str, str] = {
    "dev": "开发会话", "qa": "测试/质量会话", "ar": "架构会话",
    "de": "数据工程会话", "pm": "PM 会话",
}
_TID_RE = re.compile(r"^(?:DS|SL)-([A-Z]+)-\d+")


def role_of(tid: str) -> str | None:
    """从单号段推角色（SL-DEV-066→dev、SL-QA-147→qa）。"""
    m = _TID_RE.match(tid)
    return ROLE_BY_SEGMENT.get(m.group(1)) if m else None


def session_label(role: str | None) -> str:
    """角色 → 会话展示名（无硬编码；未知回「执行」）。"""
    return SESSION_LABEL.get(role or "", "执行")


def claimed_file(tid: str) -> str:
    """已认领回执文件名（`_queue/claimed/<role>/<tid>.*.md`），无则空串（C3）。"""
    role = role_of(tid)
    if not role:
        return ""
    hits = sorted(glob.glob(os.path.join(FLOW, "_queue", "claimed", role, f"{tid}.*.md")))
    return os.path.basename(hits[-1]) if hits else ""


def index_word(tid: str) -> str:
    """索引该单当前状态词（受控词表第 3 列），无则空串。"""
    try:
        txt = open(INDEX, encoding="utf-8").read()
    except OSError:
        return ""
    for line in txt.splitlines():
        # 索引表行形如 `| 序号 | 单号 | 状态词 | 描述 |`（cells[0] 行首空）
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 4 and re.search(re.escape(tid) + r"(?!\d)", cells[2]):
            return cells[3].strip("*").strip()
    return ""


def inbox_compatible(tid: str) -> bool:
    """inbox 骨架态与索引词是否兼容（用 state_map 兼容词表，C4）。"""
    word = index_word(tid)
    if not word or state_map is None:
        return False
    compatible = set(state_map.STATE_COMPATIBLE_WORDS.get("inbox", set()))
    expected = state_map.STATE_TO_WORD.get("inbox")
    if expected:
        compatible.add(expected)
    return word in compatible


def load_board() -> list[dict]:
    """扫 tasks/*/*.json，返回活跃单（未结案）。"""
    items = []
    for state_dir in ("inbox", "check", "dev", "test"):
        for path in sorted(glob.glob(os.path.join(ORCH, "tasks", state_dir, "*.json"))):
            try:
                d = json.load(open(path, encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            items.append({
                "id": d.get("task_id", os.path.basename(path)[:-5]),
                "state": state_dir,
                "index_row": d.get("index_row"),
                "title": d.get("title", ""),
            })
    return items


def hold_reason(task_id: str) -> str:
    p = os.path.join(ORCH, "state", "hold", f"{task_id}.md")
    if not os.path.exists(p):
        return ""
    for line in open(p, encoding="utf-8"):
        if line.startswith("- 时间") or line.startswith("## 原因"):
            continue
        if line.strip() and not line.startswith("#") and not line.startswith("- 时间") and not line.startswith("## 原因") and not line.startswith("```"):
            return line.strip().lstrip("- ").strip()
    return ""


def pending_files(task_id: str) -> list[str]:
    out = []
    for p in sorted(glob.glob(os.path.join(ORCH, "sessions", "*", f"PENDING_{task_id}.md"))):
        out.append(os.path.relpath(p, ROOT))
    return out


def r11_pending(task_id: str) -> bool:
    return os.path.exists(os.path.join(ORCH, "state", "todo", f"R11_{task_id}.md"))


def gate_states() -> list[tuple[str, str]]:
    """闸门态单（等 sign）——架构师/守门人盲区。"""
    out = []
    for state_dir in ("pm-review", "test-review"):
        for path in sorted(glob.glob(os.path.join(ORCH, "tasks", state_dir, "*.json"))):
            try:
                d = json.load(open(path, encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            step = "结案评审(close)" if state_dir == "test-review" else "受理/粗评后待签"
            out.append((d.get("task_id", path), step))
    return out


def supervision_reports() -> list[str]:
    """外部监督报告未处置项（无「## 处置」标记即未处置）。
    命名兼容：监督报告-*（新约定）· 监督结论-* · 检查报告-* · 检查任务-*（历史存量）。"""
    out = []
    for pat in ("监督报告-*.md", "监督结论-*.md", "检查报告-*.md", "检查任务-*.md"):
        for path in sorted(glob.glob(os.path.join(FLOW, pat))):
            try:
                text = open(path, encoding="utf-8").read()
            except OSError:
                continue
            if "## 处置" not in text:
                out.append(os.path.basename(path))
    return out


def action_for(item: dict) -> tuple[str, str]:
    """返回（动作, 明细）。

    DS-DEV-740 骨架噪音治本：
    - C2：check/dev 态按 role 映射会话名（不再硬编码「数据工程会话」）。
    - C3：check/dev 态先查 `_queue/claimed/<role>/<tid>.*.md`，已认领改出「等 DONE」。
    - C4：inbox 分支用 state_map 兼容词表判兼容，兼容则不列「注册推进」。
    """
    tid = item["id"]
    role = role_of(tid)
    sess = session_label(role)
    pend = pending_files(tid)
    hold = hold_reason(tid)
    claimed = claimed_file(tid)
    if item["state"] == "test" and r11_pending(tid):
        return "转发 R11 复核报告任务", f"state/todo/R11_{tid}.md → {session_label('qa')}"
    if item["state"] == "check":
        if claimed:
            return "等 DONE", f"已认领 {claimed}，等执行方回执"
        if pend:
            return "转发 PENDING", f"{pend[0]} → {sess}"
        return "转发派单提示词", f"派单文件 §〇/§八 → {sess}（执行后台账落回合）"
    if item["state"] == "dev":
        if hold:
            return "处理 hold", hold or "await_done/drift"
        if claimed and not pend:
            return "等 DONE", f"已认领 {claimed}，等执行方回执"
        if pend:
            return "催 DONE 回执", f"{pend[0]} 已投，等执行方落盘"
        return "推进/催办", "dev 态无 PENDING 无 hold → 查台账回合"
    if item["state"] == "inbox":
        if inbox_compatible(tid):
            return "—", ""
        return "注册推进", "索引 → 骨架登记"
    return "—", ""


def r11_trigger_check(live_ids: set[str]) -> list[str]:
    """G-2（监督轮次11）：活单派单命中公共条款 §四 R11 触发条件 ≥2 条 → 待核 R11。
    仅扫活单（check/dev/test/inbox）对应派单，排除 QA 派单文件与历史结案单。
    触发条件词表：①写库变更（schema/DELETE/入库/迁移）②代码改动（.py/脚本/代码）③新实质判断（裁定/主源/降级）。"""
    out = []
    for tid in sorted(live_ids):
        path = os.path.join(FLOW, f"派单-{tid}-*.md")
        for p in sorted(glob.glob(path)):
            try:
                text = open(p, encoding="utf-8").read()
            except OSError:
                continue
            hits = sum([
                bool(re.search(r"写库|schema|DELETE|INSERT|UPSERT|入库|迁移|回补", text)),
                bool(re.search(r"\.py|脚本|代码改动|代码层|源码", text)),
                bool(re.search(r"裁定|主源|降级|换源|口径裁定", text)),
            ])
            if hits >= 2:
                out.append(f"{tid}（{os.path.basename(p)}）")
                break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    board = load_board()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [f"# 待转发清单（自动生成 · {now}）", "",
             "> 由 `_pending_digest.py` 每 30min 刷新；只列卡住需人工转发的单。", ""]
    seen: dict[str, bool] = {}
    if os.path.exists(SEEN):
        try:
            seen = json.load(open(SEEN, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            seen = {}

    new_keys = []
    try:
        idx_text = open(INDEX, encoding="utf-8").read()
    except OSError:
        idx_text = ""
    for item in board:
        # 索引已结案/闭环的单（场景 B 单结案后状态机冻结留痕）不算待转发
        # [PM-1009 修正] 只判状态单元格（第3列），不判整行——备注列出现「已闭环/结案」
        # 字样（如「C1 已闭环（PM-1005）」）曾把活单 DS-DE-273 误判为已结案，漏出待转发清单
        idx_done = any(
            l.startswith("| **") and item["id"] in l
            and len(l.split("|")) > 3
            and ("结案" in l.split("|")[3] or "闭环" in l.split("|")[3])
            for l in idx_text.split("\n")
        )
        if idx_done:
            continue
        act, detail = action_for(item)
        if act == "—" and not item["state"] in ("dev",):
            continue
        key = item["id"]
        entry = f"- **{item['id']}**（#{item['index_row']} · {item['state']}）{item['title'][:40]} → {act}：{detail}"
        lines.append(entry)
        if key not in seen:
            new_keys.append(key)

    # QA R11 待办盲区（报告落没落盘；仅列活单——已结案单的 R11 todo 留痕不算待办）
    live_ids = {item["id"] for item in board}
    r11_todos = sorted(
        os.path.basename(p)[:-3]
        for p in glob.glob(os.path.join(ORCH, "state", "todo", "R11_*.md"))
        if os.path.basename(p)[4:-3] in live_ids
    )
    # 闸门态盲区（等 sign）
    gates = gate_states()
    # 监督报告未处置
    sup = supervision_reports()
    # R11 触发条件待核（监督轮次11 G-2）
    r11_triggers = r11_trigger_check(live_ids)
    # 待复核催单（PM-1011 加）：索引状态列=待复核 且无对应 复核报告-*<单号>* → 催单
    review_owed = []
    for l in idx_text.split("\n"):
        cells = l.split("|")
        if not (l.startswith("| **") and len(cells) > 4 and "待复核" in cells[3]):
            continue
        m = re.search(r"D[SG]-(?:DE|DEV|QA|AR)-\d{2,4}", cells[2])
        if not m:
            continue
        tid = m.group(0)
        if not glob.glob(os.path.join(FLOW, f"复核报告-*{tid}-*")):
            review_owed.append(tid)

    lines += ["", "---", "## 盲区巡检（QA/闸门/监督）", ""]
    for tid in review_owed:
        lines.append(f"- **待复核催单 {tid}**：索引=待复核但复核报告未落盘 → 催测试/质量会话（附对应复核单号落报告）")
    for tid in r11_todos:
        lines.append(f"- **R11 待办 {tid}**：等 QA 复核报告落盘（落盘后 PM 签结案）")
    for tid, step in gates:
        lines.append(f"- **闸门态 {tid}**：等 sign（{step}）")
    for name in sup:
        lines.append(f"- **监督报告 {name}**：未处置（无「## 处置」标记）→ PM 读取并按建议整改/派单")
    for name in r11_triggers:
        lines.append(f"- **R11 触发待核 {name}**：命中 §四触发条件 → PM 核是否已派 R11（未派则补派）")

    lines += ["", "---", f"共 {len([l for l in lines if l.startswith('- **')])} 项待转发。"]
    open(DIGEST, "w", encoding="utf-8").write("\n".join(lines) + "\n")

    # 催单新项并入弹窗去重（同 seen 机制）
    for tid in review_owed:
        key = f"review:{tid}"
        if key not in seen:
            new_keys.append(key)
            seen[key] = True
    if new_keys and not args.dry_run:
        json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if args.dry_run:
        print("\n".join(lines))
        return 0

    if new_keys:
        seen.update({k: True for k in new_keys})
        json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        msg = f"待转发清单更新：{len(new_keys)} 个新卡单（{', '.join(new_keys[:5])}）"
        try:
            subprocess.run(["notify-send", "FusionTrader PM", msg], timeout=5, check=False)
        except (OSError, subprocess.SubprocessError):
            pass  # 无 D-Bus 环境静默降级
        print(msg)
    else:
        print("无新卡单")
    return 0


if __name__ == "__main__":
    sys.exit(main())
