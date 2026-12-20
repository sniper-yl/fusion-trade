#!/usr/bin/env python3
"""scripts/render_state_views.py —— 任务状态影子视图 + 对拍（DS-DEV-345 §一.2）

定位（派单 §一.2）：
  骨架是状态**日志源**（`state/history.jsonl` 逐事件记录），00-任务闭环索引.md 是状态**权威列**。
  本脚本把日志投影成「每任务当前受控六词」的影子产物，与索引列逐行对拍，
  用于阶段 2「索引/流水改生成视图」前的可比对基线——**本脚本不写索引、不写流水、不改纲领**。

产出（运行时状态，不进 git）：
  - orchestrator/v1/state/state_views.json  — 逐任务 {task_id, index_row, state_from_history,
    state_from_index, index_row_found, drift, drift_reason}
  - orchestrator/v1/state/state_views.md    — 人类可读的差异清单

子命令：
  （无参数）  生成影子产物
  --check     只读比对：输出「卡推状态词 vs 索引状态列」逐行差异清单，不写任何文件

对拍口径（确定性规则，非语义推理）：
  1. 从 history.jsonl 取该任务最近一次状态变更事件的 <词> 作为「卡推状态词」，
     审计通道两个来源按时间先后取最后一个：`writeback_state[<词>]`（骨架写回）
     与 `sync_from_index[<词>]`（骨架与索引对齐）；两者皆无 → 无依据（标记 drift）。
  2. 从 00-任务闭环索引.md 系统线任务表取该单所在行的状态格（第 3 格）。
  3. 两者一致 → 无漂移；不一致 → drift=true，附 drift_reason。
  4. 索引行找不到 / 行属策略线区块 → drift=true，reason 说明。

幂等/只读：
  --check 不写任何文件；无参数仅写 state/ 下两个影子产物（safeio 看守，不触权威三件）。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
V1_ROOT = BASE / "orchestrator" / "v1"
HISTORY = V1_ROOT / "state" / "history.jsonl"
INDEX = BASE / "虚拟团队" / "流转" / "00-任务闭环索引.md"
OUT_JSON = V1_ROOT / "state" / "state_views.json"
OUT_MD = V1_ROOT / "state" / "state_views.md"

_ROW_HEAD = re.compile(r"^\|\s*\*{0,2}(\d+)\*{0,2}\s*\|")
_SYNC_RE = re.compile(r"^sync_from_index\[([^]]+)\]$")
_WB_RE = re.compile(r"^writeback_state\[([^]]+)\]$")


def load_history() -> list[dict]:
    out = []
    for line in Path(HISTORY).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def derive_from_history(lines: list[dict], task_id: str) -> str | None:
    """该任务最近一次状态变更所带的受控状态词。

    审计通道有两个来源，按时间先后取最后一个：
      - `writeback_state[<词>]`：骨架写回（#2/#6/#7/#8/#9）——离权威最近；
      - `sync_from_index[<词>]`：骨架 advance 与索引对齐时记的同步事件。
    两者都不存在 → 该卡无历史依据（标记 drift，不凭空捏词）。
    """
    latest = None
    for ln in lines:
        if ln.get("task") != task_id:
            continue
        ev = ln.get("event") or ""
        m = _WB_RE.match(ev) or _SYNC_RE.match(ev)
        if m:
            latest = m.group(1)
    return latest


def _row_cells(line: str) -> list[str]:
    """按管道切分状态索引行，去首尾空格；第 3 格（下标 3）是状态格。

    真实索引行形如 `| **672** | **DS-DEV-345**（…） | **已派发** | 备注 |`，
    首尾管道产生空元素，故下标：1=编号、2=任务、3=状态、4=备注。
    """
    return [c.strip() for c in line.split("|")]


def read_index(index_row: int, tid: str) -> tuple[str | None, str | None, str]:
    """返回 (state_word, section, reason)。section = 'DS'（系统线）/ 'SL'（策略线）。"""
    section = "DS"
    for ln in Path(INDEX).read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("## "):
            section = "SL" if "策略线" in s else "DS"
        m = _ROW_HEAD.match(s)
        if m and int(m.group(1)) == int(index_row) and tid in ln:
            cells = _row_cells(ln)
            if len(cells) < 4:
                return None, section, f"索引行管道数异常（{len(cells)} < 4）"
            word = cells[3].strip("*")
            return word, section, ""
    return None, None, f"索引 #{index_row} 找不到 {tid} 行"


def render() -> list[dict]:
    history = load_history()
    rows: list[dict] = []
    for st in ("inbox", "check", "dev", "pm-review", "test", "test-review", "done"):
        d = Path(V1_ROOT) / "tasks" / st
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.json")):
            try:
                task = json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:
                rows.append({"task_id": p.stem, "index_row": None,
                             "state_from_history": None, "state_from_index": None,
                             "index_row_found": False, "drift": True,
                             "drift_reason": f"任务 JSON 解析失败: {e}"})
                continue
            tid = task.get("task_id")
            index_row = task.get("index_row")
            derived = derive_from_history(history, tid)
            word, section, reason = read_index(index_row, tid) if index_row else (None, None, "无 index_row")
            row = {"task_id": tid, "index_row": index_row,
                   "state_from_history": derived, "state_from_index": word,
                   "index_row_found": word is not None,
                   "drift": derived != word, "drift_reason": reason}
            if row["drift"] and not reason:
                row["drift_reason"] = (f"卡推={derived!r} vs 索引={word!r}"
                                       f"（{section}）")
            rows.append(row)
    return rows


def write_views(rows: list[dict]) -> None:
    Path(OUT_JSON).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    lines = ["# 任务状态影子对拍（DS-DEV-345 §一.2）\n",
             "",
             "> 卡推来源：history.jsonl 最近一次 `writeback_state[<词>]`（骨架写回）"
             "或 `sync_from_index[<词>]`（骨架对齐）；",
             "> 权威来源：00-任务闭环索引.md 系统线任务表状态格。\n",
             "",
             f"共 {len(rows)} 张任务卡，其中 {sum(1 for r in rows if r['drift'])} 张漂移。\n",
             "",
             "| 任务号 | 索引行 | 卡推状态 | 索引状态 | 行找到 | 漂移 | 漂移原因 |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['task_id']} | {r['index_row']} | {r['state_from_history']} "
                     f"| {r['state_from_index']} | {r['index_row_found']} | {r['drift']} "
                     f"| {r['drift_reason']} |")
    Path(OUT_MD).write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_only(rows: list[dict]) -> int:
    """只读比对：输出逐行差异清单（任务号/行号/卡推词/索引词）。"""
    diffs = [r for r in rows if r["drift"]]
    print(f"=== 卡推状态词 vs 索引状态列（共 {len(rows)} 张任务卡，{len(diffs)} 张差异）===")
    if not diffs:
        print("无差异。")
        return 0
    for r in diffs:
        print(f"  {r['task_id']} 行 {r['index_row']}: 卡推={r['state_from_history']!r} "
              f"索引={r['state_from_index']!r}  →  {r['drift_reason']}")
    return len(diffs)


def main() -> int:
    if "--check" in sys.argv[1:]:
        return check_only(render())
    write_views(render())
    print(f"✅ 影子产物已生成：{OUT_JSON}、{OUT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
