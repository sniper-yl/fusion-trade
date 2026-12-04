#!/usr/bin/env python3
"""orchestrator/v1 · three_read.py —— 三读一核（立项单 §一.3，每轮 advance 前置）

  读① 索引本线任务表状态列（受控六词，按单号线别定位表区；行号锚定 + 行内单号核对）
  读② 台账该单回合（流式解析 4.4MB，不整文件入内存；派单口径=取**末回合结论**：
      最后一条「标题/署名行显式含该单号」的可判级回合，非历史峰值；peak_level 仅随行登记）
  读③ 交付件/复核报告 mtime（stat 实测；复核报告↔复核单/派单 QA 号配对查 R11.1 时序）
  核   三源一致 → 允许推进（对齐索引态）；任一不一致 → 停单 hold，禁自动推进

判级口径（读②，确定性规则、非语义推理）：
  0 暂缓 < 1 已派发 < 2 执行中/已交付 < 3 待复核 < 4 复核通过 < 5 结案
  证据级 = 所有「标题或署名行显式含该单号」的回合行的最高级；
  与索引级**必须相等**——台账超前（索引漏同步）与索引超前（台账无依据，E2 样例）均为漂移 → hold。

R11.1 时序倒挂（复核报告 mtime < 复核单 mtime）两向处置（DS-DEV-054 E7，PM 维护名单
  `orchestrator/v1/config/justified_exceptions.json`）：
  - 倒挂 QA 单号**在名单内** → 警告不 hold（既判豁免：补落/R7 修订既判历史，报 PM 追核）；
  - **名单外** → hold 停单（从严：未登记的倒挂不得静默放行，报 PM 追核或补登记名单）。
  空起步名单＝所有倒挂一律 hold（QA-186 建议①、任务1 遗留6 落地）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import state_map as sm
from safeio import REPO_ROOT

AUTHORITY = {
    "index": REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md",
    "ledger": REPO_ROOT / "虚拟团队" / "05-台账.md",
    "flow": REPO_ROOT / "虚拟团队" / "流转",
    "state_def": REPO_ROOT / "虚拟团队" / "纲领" / "01-状态与流程定义.md",
}

# DS-DEV-054 E7：既判豁免名单（PM 维护，骨架只读；名单内倒挂→警告，名单外→hold）
EXCEPTIONS_PATH = Path(__file__).resolve().parent / "config" / "justified_exceptions.json"


def load_exceptions() -> set[str]:
    """读既判豁免名单（QA 单号集合）；文件缺失/损坏 → 空集（从严：全部 hold）。"""
    try:
        data = json.loads(EXCEPTIONS_PATH.read_text(encoding="utf-8"))
        return set(str(x) for x in (data.get("exceptions") or []))
    except Exception:
        return set()

# 读② 判级模式（自上而下取最高命中）
LEVEL_PATTERNS: list[tuple[int, re.Pattern]] = [
    (5, re.compile(r"结案")),
    (4, re.compile(r"复核.{0,24}(PASS|通过|放行)|复核通过")),
    (3, re.compile(r"粗评\s*PASS|派\s*R11|已派\s*R11|复核单|待复核|独立复核")),
    (2, re.compile(r"交付|已执行|执行中|重做|补做")),
    (1, re.compile(r"派单|已派发|派发|立项")),
    (0, re.compile(r"暂缓")),
]


def _tid_pat(tid: str) -> re.Pattern:
    return re.compile(re.escape(tid) + r"(?!\d)")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- 读① 索引 ----------

def read_index(index_row: int, tid: str, override: str | Path | None = None) -> dict:
    path = Path(override) if override else AUTHORITY["index"]
    section = "DS"  # 覆盖样例默认系统线区
    hit_cells: list[str] | None = None
    hit_line = ""
    try:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith("## "):
                    if "策略线" in s:
                        section = "SL"
                    elif "系统线" in s:
                        section = "DS"
                m = re.match(r"^\|\s*\*{0,2}(\d+)\*{0,2}\s*\|", s)
                if m and int(m.group(1)) == int(index_row):
                    hit_line = s
                    hit_cells = [c.strip() for c in s.strip("|").split("|")]
                    hit_section = section
    except FileNotFoundError:
        return {"found": False, "reason": f"索引文件不存在：{path}"}
    if hit_cells is None:
        return {"found": False, "reason": f"任务表无行号 #{index_row}"}
    raw = hit_cells[2] if len(hit_cells) > 2 else ""
    word = raw.strip().strip("*").strip()
    valid = word in sm.WORD_LEVEL
    return {
        "found": True,
        "row": int(index_row),
        "section": hit_section,
        "status_raw": raw,
        "status_word": word if valid else None,
        "invalid_word": (not valid),
        "tid_in_row": bool(_tid_pat(tid).search(hit_line)),
        "row_head": hit_cells[1][:60] if len(hit_cells) > 1 else "",
        "source": str(path),
    }


# ---------- 读② 台账 ----------

def read_ledger(tid: str, override: str | Path | None = None) -> dict:
    pat = _tid_pat(tid)
    levels: list[tuple[str, int]] = []
    cur: dict | None = None
    rounds_local: list = []

    def close(block: dict | None) -> None:
        if block is None:
            return
        best = None
        for line, kind in ((block["header"], "标题"), (block["sign"], "署名")):
            if line and pat.search(line):
                for lv, pp in LEVEL_PATTERNS:
                    if pp.search(line):
                        best = lv if best is None else max(best, lv)
                        break
        if block["mentions"]:
            rounds_local.append(None)
        if best is not None:
            levels.append((block["header"].lstrip("# ").strip()[:70], best))

    src = Path(override) if override else AUTHORITY["ledger"]
    with src.open(encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("## 回合 "):
                close(cur)
                cur = {"header": line.rstrip(), "sign": None,
                       "mentions": bool(pat.search(line))}
                continue
            if cur is None:
                continue
            if not cur["mentions"] and pat.search(line):
                cur["mentions"] = True
            if cur["sign"] is None and re.match(r"^\*[^*]+·\s*\d{4}-\d{2}-\d{2}\s*·", line):
                cur["sign"] = line.rstrip()
    close(cur)
    # 派单 §一.2 读②原文口径：取**末回合结论**（最后一条可判级的该单回合），非历史峰值
    evidence_level = levels[-1][1] if levels else None
    last_round = levels[-1] if levels else None
    return {
        "tid": tid,
        "rounds_mentioning": len(rounds_local),
        "evidence_level": evidence_level,
        "judged_rounds": [{"round": h, "level": lv} for h, lv in levels],
        "peak_level": max((lv for _, lv in levels), default=None),
        "last_judged_round": last_round[0] if last_round else None,
        "source": str(src),
    }


# ---------- 读③ 交付件/复核报告 ----------

def _entry(p: Path) -> dict:
    return {"name": p.name, "mtime": datetime.fromtimestamp(p.stat().st_mtime,
            timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "epoch": p.stat().st_mtime}


def read_artifacts(tid: str, flow_override: str | Path | None = None) -> dict:
    flow = Path(flow_override) if flow_override else AUTHORITY["flow"]
    pat = _tid_pat(tid)
    deliverables = [_entry(p) for p in sorted(flow.glob("交付-*.md")) if pat.search(p.name)]
    reports = []
    for p in sorted(flow.glob("复核报告-*.md")):
        if not pat.search(p.name):
            continue
        m = re.match(r"^复核报告-((?:DS|SL)-QA-\d+)-", p.name)
        qa = m.group(1) if m else None
        item = _entry(p)
        item["qa_order"] = qa
        item["order_timing"] = None
        if qa:
            orders = [q for q in list(flow.glob(f"复核单-{qa}-*.md")) + list(flow.glob(f"派单-{qa}-*.md"))]
            if orders:
                o = max(orders, key=lambda q: q.stat().st_mtime)
                item["order_file"] = o.name
                item["order_timing"] = "ok" if item["epoch"] >= o.stat().st_mtime else "inverted"
            else:
                item["order_timing"] = "no_order_file"
        reports.append(item)
    return {"tid": tid, "deliverables": deliverables, "reports": reports,
            "flow_dir": str(flow)}


# ---------- 一核 ----------

def check(task: dict) -> dict:
    """返回 {ok, reasons[], warnings[], snapshot{}}；ok=False → 调用方必须 hold。"""
    tid = task["task_id"]
    reasons: list[str] = []
    warnings: list[str] = []

    drift = sm.selfcheck(AUTHORITY["state_def"])
    if drift:
        return {"ok": False, "reasons": ["C3 映射层漂移："] + drift, "warnings": [],
                "snapshot": {}, "checked_at": now_iso()}

    idx = read_index(task["index_row"], tid, task.get("index_override"))
    led = read_ledger(tid, task.get("ledger_override"))
    fo = task.get("flow_override")
    art = read_artifacts(tid, (Path(__file__).resolve().parent / fo) if fo else None)

    if not idx["found"]:
        reasons.append(f"读① {idx['reason']}")
    else:
        if idx["invalid_word"]:
            reasons.append(f"读① 状态列无效写法「{idx['status_raw']}」（01 §二：受控六词之外一律视为无效）")
        if not idx["tid_in_row"]:
            reasons.append(f"读① 行#{task['index_row']}不含本单号 {tid}（行↔单锚定失败）")
        if idx["status_word"] and task.get("line") and idx["section"] != task["line"]:
            warnings.append(f"行#{task['index_row']}位于 {idx['section']} 区，与单号线别 {task['line']} 不符")

    seg = sm.role_segment(tid) if sm.TASK_ID_RE.match(tid) else None
    if seg is None:
        reasons.append(f"单号 {tid} 非法（真单号格式 DS-/SL- + DE|DEV|QA|AR）")
    elif task.get("role") and task["role"] != seg:
        reasons.append(f"读① 角色段不符：task.role={task['role']} ≠ 单号段 {seg}（公共条款 §八）")

    if idx.get("found") and idx.get("status_word"):
        ilv = sm.level(idx["status_word"])
        if led["evidence_level"] is None:
            if ilv >= 1:
                reasons.append(f"读② 台账无该单任何结论回合，索引却标「{idx['status_word']}」（无依据）")
        elif led["evidence_level"] != ilv:
            reasons.append(
                f"三源不一致：索引级 {idx['status_word']}({ilv}) ≠ 台账证据级 {led['evidence_level']}"
                f"（末判回合：{led['last_judged_round']}）")

    ilv_now = sm.level(idx["status_word"]) if idx.get("status_word") else None
    if ilv_now is not None:
        if ilv_now >= 3 and not art["deliverables"]:
            reasons.append(f"读③ 索引「{idx['status_word']}」但流转区无 交付-{tid}*.md")
        if ilv_now >= 4 and not art["reports"]:
            reasons.append(f"读③ 索引「{idx['status_word']}」但无 复核报告-*{tid}*")
    # DS-DEV-054 E7：R11.1 倒挂两向——名单内（PM 登记既判）→ 警告不 hold；名单外 → hold 停单
    exceptions = load_exceptions()
    for r in art["reports"]:
        if r.get("order_timing") == "inverted":
            qa = r.get("qa_order")
            if qa and qa in exceptions:
                warnings.append(
                    f"R11.1 既判豁免（名单内）：{r['name']} mtime 早于 {r.get('order_file')}"
                    f"（QA={qa} 已在 PM 维护的既判豁免名单 → 警告不 hold，报 PM 追核）")
            else:
                reasons.append(
                    f"R11.1 时序倒挂未在豁免名单：{r['name']} mtime 早于 {r.get('order_file')}"
                    f"（QA={qa or '未知'} 不在 orchestrator/v1/config/justified_exceptions.json"
                    " → 停单 hold；既判历史须 PM 先登记名单，否则不得静默放行）")

    snapshot = {"index": idx, "ledger": led, "artifacts": art}
    return {"ok": not reasons, "reasons": reasons, "warnings": warnings,
            "snapshot": snapshot, "checked_at": now_iso()}


if __name__ == "__main__":
    import sys
    tid = sys.argv[1] if len(sys.argv) > 1 else "DS-DE-256"
    row = int(sys.argv[2]) if len(sys.argv) > 2 else 535
    print(json.dumps(check({"task_id": tid, "index_row": row, "role": sm.role_segment(tid)}),
                     ensure_ascii=False, indent=2))
