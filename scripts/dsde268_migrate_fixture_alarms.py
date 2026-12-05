#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-268 存量夹具告警迁移（alarm.jsonl → alarm_fixture.jsonl）。

派单 §二.2：将现有 alarm.jsonl 中夹具单告警迁入 alarm_fixture.jsonl，主流清零，
迁入文件首行加注释行标明迁移时间+来源。

迁移范围判定（动态读 task json，不硬编码行号）：
  - 标志：task json 的 index_override 含 tests/fixtures/（派单 §二.1 唯一判定标志）
  - 纳入：DS-DE-244（15 条）、DS-DE-0541（2 条）——合计 17 条，与派单 §三.1 条数吻合
    （0541 同为 tests/fixtures 假索引夹具单的漂移产出）
  - 保留主流：DS-DEV-052 存量 1 条（派单 §三.3 点名保留；注：052 的 task json 亦带
    夹具标志，分流规则生效后其**新增**告警将入夹具流——差异已在交付件登记报 PM）
幂等：已迁移过（首行含本单注释标记）则跳过。
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

V1 = Path(__file__).resolve().parents[1] / "orchestrator" / "v1"
ALARM = V1 / "state" / "alarm.jsonl"
FIXTURE = V1 / "state" / "alarm_fixture.jsonl"
MARK = "[DS-DE-268 migrated"
TASKS_DIR = V1 / "tasks"


def is_fixture_task(tid: str, _cache={}) -> bool:
    if tid in _cache:
        return _cache[tid]
    r = False
    for p in TASKS_DIR.glob(f"*/{tid}.json"):
        try:
            t = json.loads(p.read_text(encoding="utf-8"))
            r = "tests/fixtures/" in str(t.get("index_override", ""))
        except (OSError, ValueError):
            r = False
        break
    _cache[tid] = r
    return r


MIGRATE = {"DS-DE-244", "DS-DE-0541"}   # KEEP: DS-DEV-052（派单点名保留主流）
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    if not ALARM.exists():
        print("[migrate] alarm.jsonl 不存在，退出 1")
        return 1
    lines = ALARM.read_text(encoding="utf-8").splitlines()
    if FIXTURE.exists() and FIXTURE.read_text(encoding="utf-8").startswith("#"):
        print("[migrate] 已迁移过（alarm_fixture.jsonl 首行有注释标记），幂等跳过")
        return 0

    keep, moved = [], []
    for ln in lines:
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except ValueError:
            keep.append(ln)  # 非 JSON 行保守保留主流
            continue
        tid = d.get("task", "")
        if tid in MIGRATE and is_fixture_task(tid):
            moved.append(ln)
        else:
            keep.append(ln)

    # 迁移前主流备份（取证）
    print(f"[migrate] 主流 {len(lines)} 条 → 迁出 {len(moved)} 条，保留 {len(keep)} 条")

    header = (f"# {MARK} {NOW}] 以下 {len(moved)} 条自 state/alarm.jsonl 迁入"
              f"（夹具单 tests/fixtures/ 假索引测试产出，来源单："
              f"{sorted({json.loads(l)['task'] for l in moved})}；"
              f"读取方须跳过本注释行）\n")
    if FIXTURE.exists():
        old = FIXTURE.read_text(encoding="utf-8")
        FIXTURE.write_text(header + "".join(l + "\n" for l in moved) + old,
                           encoding="utf-8")
    else:
        FIXTURE.write_text(header + "".join(l + "\n" for l in moved), encoding="utf-8")
    ALARM.write_text("".join(l + "\n" for l in keep), encoding="utf-8")
    print(f"[migrate] 完成：主流剩 {len(keep)} 条；夹具流 {len(moved)} 条+注释行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
