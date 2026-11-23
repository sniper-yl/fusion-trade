#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-109 · DA-SYS-05 资产台账更新：last_verified + 覆盖度增强 v2 备注登记

仅改 DA-SYS-05 一条（idx31），字节级保真（indent=1+CRLF），其余条目零改动。
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
BACKUP = ROOT / "data" / "de389_enhance" / "资产台账_backup_de389_enhance_20261120_150047.json"
WORK = ROOT / "data" / "de389_enhance"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def dump_ledger(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== DS-DE-109 台账更新 ({mode}) {ts} ===")

    print(f"[1] 改前 md5: {md5(LEDGER)}")
    d = json.loads(LEDGER.read_text(encoding="utf-8"))
    assets = d["assets"]
    entry = assets[31]
    assert entry["data_id"] == "DA-SYS-05"

    before = {"last_verified": entry.get("last_verified"), "anchor": entry.get("anchor")}
    print(f"[2] 改前 last_verified={before['last_verified']}")
    print(f"    改前 anchor.note={before['anchor'].get('note')}")

    # 更新：last_verified + anchor.note 追加 v2 覆盖度记录
    entry["last_verified"] = "2026-11-20"
    old_note = entry["anchor"].get("note", "")
    new_note = (old_note + "；基线覆盖度已增强至多标的/全天/多日（v2）："
                "≥3标的(大/中/小盘) × 完整全天(AM+PM) × ≥3交易日 × 900样本；"
                "L-1/L-3 覆盖度局限已补强；七门槛 T1-T7 + E1-E5 全过")
    entry["anchor"]["note"] = new_note

    after = {"last_verified": entry.get("last_verified"), "anchor": entry.get("anchor")}
    print(f"[3] 改后 last_verified={after['last_verified']}")
    print(f"    改后 anchor.note 长度={len(new_note)}")

    # 变化条目校验
    d_before = json.loads(BACKUP.read_text(encoding="utf-8"))
    changed = [i for i, (b, a) in enumerate(zip(d_before["assets"], assets))
               if json.dumps(b, sort_keys=True, ensure_ascii=False) != json.dumps(a, sort_keys=True, ensure_ascii=False)]
    print(f"[4] 变化条目索引: {changed}（预期仅 [31]）")
    if sorted(changed) != [31]:
        print("❌ 变化范围异常")
        sys.exit(1)

    if not APPLY:
        print("\n[DRYRUN] 仅预演。加 --apply 写入。")
        return

    print("\n[APPLY] 写入...")
    LEDGER.write_bytes(dump_ledger(d))
    print(f"    改后 md5: {md5(LEDGER)}")

    diff = {"ts": ts, "ledger_md5_before": md5(BACKUP), "ledger_md5_after": md5(LEDGER),
            "changed_idx": changed, "before": before, "after": after}
    (WORK / f"diff_de389_enhance_ledger_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] diff 留痕 diff_de389_enhance_ledger_{ts}.json")


if __name__ == "__main__":
    main()