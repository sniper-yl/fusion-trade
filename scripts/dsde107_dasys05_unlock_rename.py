#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-107 · DA-SYS-05 解锁改名落库（按守门人 SL-189 裁定 §四 表格逐字段执行）

仅改 DA-SYS-05 一条（idx31），字节级保真（indent=1 + CRLF），其余条目零改动。
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
BACKUP = ROOT / "data" / "dsde107" / "资产台账_backup_dsde107_20261120_144444.json"
WORK = ROOT / "data" / "dsde107"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def dump_ledger(d) -> bytes:
    """字节级保真：indent=1 + CRLF（与原文件一致）。"""
    return json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== DS-DE-107 DA-SYS-05 解锁改名落库 ({mode}) {ts} ===")

    print(f"[1] 改前 md5: {md5(LEDGER)}")
    d = json.loads(LEDGER.read_text(encoding="utf-8"))
    assets = d["assets"]

    # 定位 DA-SYS-05（已知 idx31）
    entry = assets[31]
    assert entry["data_id"] == "DA-SYS-05", f"idx31 非 DA-SYS-05: {entry['data_id']}"

    before = {k: entry.get(k) for k in ("status", "health", "name", "source", "asof_required", "last_verified", "verify_method")}
    print(f"[2] 改前: {before}")

    # 逐字段执行（按派单 §二 表格）
    entry["status"] = "active"
    entry["health"] = "ok"
    entry["name"] = "盘中数据新鲜度基线"
    entry["source"] = "mcp_platform_probe"
    entry["as_of"] = "query_time"
    entry["asof_required"] = True
    entry["last_verified"] = "2026-11-20"
    # verify_method 保持 "probe"，但 anchor.note 标注平台口径
    entry["anchor"]["note"] = "平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟"

    after = {k: entry.get(k) for k in ("status", "health", "name", "source", "as_of", "asof_required", "last_verified", "verify_method")}
    print(f"[3] 改后: {after}")

    # 变化条目校验
    d_before = json.loads(BACKUP.read_text(encoding="utf-8"))
    changed = [i for i, (b, a) in enumerate(zip(d_before["assets"], assets))
               if json.dumps(b, sort_keys=True, ensure_ascii=False) != json.dumps(a, sort_keys=True, ensure_ascii=False)]
    print(f"[4] 变化条目索引: {changed}（预期仅 [31]）")
    if sorted(changed) != [31]:
        print("❌ 变化范围异常，中止")
        sys.exit(1)

    # 禁写"交易所级"/"延迟基线"校验
    for k, v in after.items():
        if isinstance(v, str) and ("交易所级" in v or ("延迟基线" in v and k == "name")):
            print(f"❌ 违规字样: {k}={v}")
            sys.exit(1)
    print("    禁写校验: name/文案无「交易所级」「延迟基线」字样 ✅")

    if not APPLY:
        print("\n[DRYRUN] 仅预演。加 --apply 写入。")
        return

    print("\n[APPLY] 写入...")
    LEDGER.write_bytes(dump_ledger(d))
    print(f"    改后 md5: {md5(LEDGER)}")

    # diff 留痕
    diff = {"ts": ts, "ledger_md5_before": md5(BACKUP), "ledger_md5_after": md5(LEDGER),
            "changed_idx": changed, "before": before, "after": after}
    (WORK / f"diff_dsde107_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] diff 留痕 diff_dsde107_{ts}.json")


if __name__ == "__main__":
    main()