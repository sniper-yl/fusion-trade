#!/usr/bin/env python3
"""DS-INFRA 前置交付 · 变更流水自动追加脚本（F 项）

按主表（任务表两块）前后状态 diff，自动向 流转/01-任务变更流水.md 追加五列流水行。
只读主表、只追加流水文件；不改主表、不改台账、不写库。

用法：
  python3 scripts/flow_append.py --回合 PM-761 [--日期 2026-11-29]
  首次使用先跑 --snapshot 建基线快照。
"""
import argparse, json, os, re, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "虚拟团队", "流转", "00-任务闭环索引.md")
FLOW  = os.path.join(ROOT, "虚拟团队", "流转", "01-任务变更流水.md")
SNAP  = os.path.join(ROOT, "虚拟团队", "流转", ".flow_snapshot.json")

VALID = {"已派发", "执行中", "待复核", "复核通过", "结案", "暂缓", "作废"}

def parse_index(path=INDEX):
    """解析两块任务表 → {单号: 状态末段结论}"""
    lines = open(path, encoding="utf-8").read().splitlines()
    out, marker = {}, None
    for l in lines:
        if l.startswith("## 系统线任务表") or l.startswith("## 策略线任务表"):
            marker = l; continue
        if marker and l.startswith("## "):
            marker = None; continue
        if not marker or not l.strip().startswith("|") or l.strip().startswith("|--"):
            continue
        cols = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cols) < 3 or cols[0] in ("编号",):
            continue
        seq = cols[0].strip("* ").strip()
        task_m = re.search(r"[A-Z]{1,2}(?:-[A-Z]+)?-\d+", cols[1])
        tid = task_m.group(0) if task_m else seq
        status = cols[2]
        # 末段结论提取（长文本取末尾六词结论）
        concl = status
        for w in ["复核通过", "已派发", "执行中", "待复核", "结案", "暂缓", "作废"]:
            if w in status:
                concl = w; break
        out[tid] = concl
    return out

def load_snapshot():
    if os.path.exists(SNAP):
        return json.load(open(SNAP, encoding="utf-8"))
    return {}

def save_snapshot(states):
    json.dump(states, open(SNAP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def append_flow(rows, dt, round_no):
    lines = open(FLOW, encoding="utf-8").read().splitlines()
    insert_at = len(lines)
    for i, l in enumerate(lines):
        if l.startswith("|") and "|---" not in l:
            insert_at = i + 1
            while insert_at < len(lines) and lines[insert_at].startswith("|"):
                insert_at += 1
            break
    new = [f"| {dt} | {tid} | {old}→{new_} | {round_no} | |" for tid, old, new_ in rows]
    lines[insert_at:insert_at] = new
    open(FLOW, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return len(new)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--回合", required=True, help="依据回合号（如 PM-761）")
    ap.add_argument("--日期", default=date.today().isoformat())
    ap.add_argument("--snapshot", action="store_true", help="仅建基线快照，不追加流水")
    a = ap.parse_args()

    cur = parse_index()
    if a.snapshot or not os.path.exists(SNAP):
        save_snapshot(cur)
        print(f"快照已建/更新：{len(cur)} 个单号" + ("（未追加流水）" if a.snapshot else "（首建基线，无 diff 可追加）"))
        return

    old = load_snapshot()
    diffs = []
    for tid, new_s in cur.items():
        old_s = old.get(tid)
        if old_s is None:
            continue  # 新增单另行登记，不自动判状态变化
        if old_s != new_s and new_s in VALID and old_s in VALID:
            diffs.append((tid, old_s, new_s))
    if not diffs:
        print("无状态变化，流水未追加。")
        save_snapshot(cur)
        return
    n = append_flow(diffs, a.日期, a.回合)
    save_snapshot(cur)
    print(f"已追加 {n} 行流水（回合 {a.回合}）：")
    for tid, o, nw in diffs:
        print(f"  {tid}: {o} → {nw}")

if __name__ == "__main__":
    main()
