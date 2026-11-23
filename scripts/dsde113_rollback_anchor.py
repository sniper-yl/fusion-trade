#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-113 返工第 1 步：回退 DA-SYS-05 anchor.note 到 DS-DE-107 干净状态

仅改 idx31 DA-SYS-05 的 anchor.note，恢复为 DS-DE-107 后的干净状态（仅平台口径声明）。
status/health 维持 active/ok 不变。
字节级保真（indent=1+CRLF），md5 校验。
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
BACKUP = ROOT / "data" / "de389_enhance" / "资产台账_backup_de389_enhance_20261120_150047.json"
WORK = ROOT / "data" / "de113_enhance"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def dump_ledger(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== DS-DE-113 返工第 1 步：回退 anchor.note ({mode}) {ts} ===")

    print(f"[1] 改前 md5: {md5(LEDGER)}")
    d = json.loads(LEDGER.read_text(encoding="utf-8"))
    entry = d["assets"][31]
    assert entry["data_id"] == "DA-SYS-05"

    before = entry["anchor"].get("note", "")
    print(f"[2] 改前 note: {before}")

    # 恢复到 DS-DE-107 后的干净状态
    clean_note = "平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟"
    entry["anchor"]["note"] = clean_note

    after = entry["anchor"].get("note", "")
    print(f"[3] 改后 note: {after}")
    print(f"    status={entry['status']} health={entry['health']}（维持不变）")

    # 变化条目校验
    d_before = json.loads(LEDGER.read_text(encoding="utf-8"))
    changed = [i for i, (b, a) in enumerate(zip(d["assets"], d["assets"]))
               if json.dumps(b, sort_keys=True, ensure_ascii=False) != json.dumps(a, sort_keys=True, ensure_ascii=False)]
    # 注：因 d 已改，改为读备份比对
    d_bak = json.loads(open("data/de113_enhance/资产台账_backup_before_rollback_20261120_153309.json", encoding="utf-8").read())
    changed = [i for i, (b, a) in enumerate(zip(d_bak["assets"], d["assets"]))
               if json.dumps(b, sort_keys=True, ensure_ascii=False) != json.dumps(a, sort_keys=True, ensure_ascii=False)]
    print(f"[4] 变化条目索引: {changed}（预期仅 [31]）")
    if sorted(changed) != [31]:
        print("❌ 变化范围异常")
        sys.exit(1)

    # md5 校验
    expected_md5 = "39c4fd25ca9bd544d1ba3e8166e9ca97"
    actual_md5 = md5(BACKUP)
    print(f"[5] 目标 md5: {expected_md5}")
    print(f"    改前备份 md5: {actual_md5}")

    if not APPLY:
        print("\n[DRYRUN] 仅预演。加 --apply 写入。")
        return

    print("\n[APPLY] 写入...")
    def dump_ledger(d) -> bytes:
        return json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")
    LEDGER.write_bytes(dump_ledger(d))
    actual_after = md5(LEDGER)
    print(f"    改后 md5: {actual_after}")
    print(f"    目标 md5 匹配: {actual_after == expected_md5}")
    if actual_after != expected_md5:
        print("❌ md5 不匹配！")
        sys.exit(1)

    diff = {"ts": datetime.now().strftime("%Y%m%d_%H%M%S"), "ledger_md5_before": md5(LEDGER),
            "ledger_md5_after": actual_after, "changed_idx": changed,
            "before_note": before, "after_note": after, "target_md5": expected_md5}
    (WORK / f"diff_rollback_ledger_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] diff 留痕 diff_rollback_ledger_*.json")


if __name__ == "__main__":
    main()