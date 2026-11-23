#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-122 台账追加 DE-145（05-台账.md 末尾追加，CRLF，字节保真）"""
from pathlib import Path
import hashlib

LEDGER = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\05-台账.md")

ENTRY = """## 回合 DE-145 · DS-DE-122 DS-QA-053 复核遗留 S-1 证据闭环（数据工程，2026-11-21 22:0x）

> 承接 PM 派单 DS-DE-122（任务性质＝遗留补证·非返工，承接 DS-QA-053 PASS_WITH_CAVEAT 的 S-1 CAVEAT）。台账取号 **DE-145**（数据工程段前最大 DE-144，落盘前 `grep -c '^## 回合 DE-145'`=0 自检未撞号）。交付件：`流转/交付-DS-DE-122-DS-QA-053复核遗留S1证据闭环-数据工程.md`。

### 任务块 A（本轮交付·纯文档）✅
`交付-DS-DE-121` §四 L54「随 `run_*.json.per_code[].adjust.sina_cache` 落盘」原句**一字不动保留**，紧随其后追加【勘误 C · DS-QA-053】注记（L56~59），三要素**逐字包含**：① 验证期实证落点＝`data/dsqa053/run_iso/run_20261121_214221.json`、12/12 标的 `per_code[].adjust.sina_cache` 含 7 字段（cache_mtime/age_sec/hit/refreshed/ttl_sec/sym/was_stale）；② 交付自带 5 份 dsde119 run 生成于脚本 20:59 改动前、不含缓存字段属实，正式生产证据待 12 月首跑回填（块 B）；③ NOT_RUN 无字段消歧（兼作 S-2 处置）＝`len(tdx)<20` 早退（spotcheck_adjust L202~203）未调用 sina 缓存，属「未用缓存」非「漏记」，下游不得据缺字段判数据缺失。
验收自检：追加脚本锚句唯一定位 count=1；交付件 md5 `4618b9834cc7…→579aabb1e721…`；20 项关键词机械核验全过（含三要素关键串+S-1/S-2/DS-QA-053）。R7 只增不改，未动 A/B 既有勘误。纯文档块 PM 审核即可、不另立 R11（派单 §一）。

### 任务块 B（触发式·本轮不触发）⏸
现状核实：dsde119 现存 5 份 run 全为 11-21（19:36~19:43 早于脚本改动）、无 12 月文件；FusionTrader-DSDE119-Spotcheck last_run_month=2026-11、11-22~30 静默 SKIP，下次真实产出＝12 月首个交易日盘后（12-01 周二，预计 18:30 窗口）。**本轮按派单不造假触发、不预造 JSON。**
已备核对工具 `scripts/dsde122_check_dec_run.py`：自动选 ≥20261201 最新 run（或 --run-file 指定）→ 逐标的核对 sina_cache 7 键逐项对齐；消歧口径=NOT_RUN 无键合法早退不计 missing 单独计数；输出 `data/dsde121/run_<日期时间>_sina_cache_check.json`（含 run_file/codes_total/with_sina_cache/missing_fields[]/all_pass）；异常时 all_pass=false+退出码1+stderr 明示「不得自行改脚本，立即报 PM 另立返工单」（派单 §二.3）。工具两项自检过：①无 12 月 run 正确拒绝并列现状；②用 dsqa053 隔离 run 验证解析逻辑 total=12/with_cache=12/missing=0/all_pass=true（该产物改名 TOOL_SELFTEST_ 前缀与正式回填区分）。
**12 月回填序**：确认 12 月新 run 出现→跑工具→all_pass=true 则本单追加回填记录+台账注记；false 停手报 PM。

### S-2 处置（按派单 §三 PM 判定）
NOT_RUN 早退不带字段=合理（未调缓存）；本轮**不实施脚本改动**（改脚本须另立 R11、成本>收益），文档层消歧已落块 A 第 3 要素；下游若实际误判再单独立单。不视为遗留未闭环。

### 硬边界
R7 只增不改；未改 TTL 逻辑/sina_factors()/抽查源四常量/REL_THRESHOLD=0.001/PM-088 声明/A-B 既有勘误；未写生产库/实时库（块 A 全程不连库、块 B 工具只读 run json 只写 data/dsde121/）；未改计划任务、未判 gate（0/23）、不触 OOS、不升 admission、不起子代理、未写复核报告（R11）、未改索引主表（PM 更新）。口径：本单＝证据闭环补证，复核放行≠抽查达标≠改 admission≠R5 闭环≠DS-DE-108 结案；2 项 AUDIT（sh.688237/sz.002881）人工复核不在本单、抽查口径归守门人。

**依据**：派单-DS-DE-122（§一A/§二B/§三S-2/§四边界）；复核报告-DS-QA-053 S-1/S-2 裁定；交付-DS-DE-121 §四（勘误对象）；台账 PM-422；`data/dsqa053/run_iso/run_20261121_214221.json`（决定性证据）；`data/dsde119/run_*.json` 5 份现状实测；`01-红线与约束.md` R1/R7/R11。
"""

def main():
    before = LEDGER.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    if "## 回合 DE-145" in before.decode("utf-8", "ignore"):
        print("DE-145 已存在，跳过重复追加")
        return
    text = before.decode("utf-8")
    if not text.endswith("\n"):
        text += "\r\n"
    text += ENTRY
    LEDGER.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print("追加完成 DE-145")
    print(f"  md5: {md5_before} -> {hashlib.md5(LEDGER.read_bytes()).hexdigest()}")
    print(f"  size: {len(before)} -> {len(LEDGER.read_bytes())}")
    cnt = LEDGER.read_text(encoding="utf-8").count("## 回合 DE-145")
    print(f"  '## 回合 DE-145' 出现次数={cnt}（应为 1）")

if __name__ == "__main__":
    main()
