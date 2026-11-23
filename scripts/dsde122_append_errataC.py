#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-122 · 任务块 A：交付-DS-DE-121 §四 L54「随 run_*.json 落盘」句后
追加【勘误 C · DS-QA-053】注记（R7 只增不改，三要素逐字包含，缺一即视为未交付）"""
from pathlib import Path
import hashlib

P = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\交付-DS-DE-121-DSDE119三项遗留交付件勘误与缓存TTL落地-数据工程.md")

NOTE = """> **【勘误 C · DS-QA-053】§四「随 run_*.json 落盘」证据闭环注记**（原句一字不动保留于上，本注记补证据来源与边界，来源＝DS-QA-053 R11 复核 S-1/S-2 裁定，R7 只增不改）
> 1. **验证期实证落点**：`sina_cache` 字段落盘机制已由 DS-QA-053 真实主流程隔离跑验证，证据文件 `data/dsqa053/run_iso/run_20261121_214221.json`，12/12 标的 `per_code[].adjust.sina_cache` 含 7 字段（`cache_mtime`/`age_sec`/`hit`/`refreshed`/`ttl_sec`/`sym`/`was_stale`）。
> 2. **交付自带证据缺位的说明**：本交付 §四所述 `data/dsde119/run_*.json` 5 份生成于脚本 2026-11-21 20:59 改动之前、不含缓存字段，属实；正式生产 run 证据待 12 月首个交易日真实月度跑后回填（DS-DE-122 任务块 B，核对结果落 `data/dsde121/run_202612XX_sina_cache_check.json`）。
> 3. **NOT_RUN 无字段消歧（兼作 S-2 处置）**：`adjust` 不含 `sina_cache` 键的标的系 `len(tdx)<20` 早退（`spotcheck_adjust()` L202~203）、压根未调用 sina 缓存，属「未用缓存」而非「漏记」，下游不得据缺字段判数据缺失。"""

def main():
    before = P.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    text = before.decode("utf-8")
    if "【勘误 C · DS-QA-053】" in text:
        print("勘误 C 已存在，跳过重复追加")
        return
    anchor = "便于事后判断抽查是否基于陈旧缓存。"
    assert text.count(anchor) == 1, f"锚句出现 {text.count(anchor)} 次（应 1），停手核查"
    text = text.replace(anchor, anchor + "\n\n" + NOTE)
    P.write_text(text, encoding="utf-8", newline="\r\n")
    after = P.read_text(encoding="utf-8")
    print("追加完成 勘误 C（§四 L54 句后）")
    print(f"  md5: {md5_before} -> {hashlib.md5(P.read_bytes()).hexdigest()}")
    print("  锚句前原文保留:", anchor in after)
    for k in ["【勘误 C · DS-QA-053】",
              "run_20261121_214221.json", "12/12",
              "cache_mtime", "age_sec", "hit", "refreshed", "ttl_sec", "sym", "was_stale",
              "20:59", "run_202612XX_sina_cache_check.json",
              "len(tdx)<20", "L202~203", "未用缓存", "漏记",
              "S-1", "S-2", "DS-QA-053"]:
        print(f"  含「{k}」: {k in after}")

if __name__ == "__main__":
    main()
