#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-121 台账追加 DE-144（05-台账.md 末尾追加，CRLF，字节保真）"""
from pathlib import Path
import hashlib

LEDGER = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\05-台账.md")

ENTRY = """## 回合 DE-144 · DS-DE-121 DS-DE-119 三项遗留·交付件两处勘误 + sina 缓存 TTL 落地（数据工程，2026-11-21 21:0x）

> 承接 PM 派单 DS-DE-121（三项遗留归属已由 PM 依 SL-214 §五裁定全归数据工程、不转守门人）。任务性质：交付件勘误（2 项）+ 脚本健壮性改进（1 项）。台账取号 **DE-144**（数据工程段前最大 DE-143，自检 grep=0 未撞号）。交付件：`流转/交付-DS-DE-121-...md`；A/B 勘误落原 `交付-DS-DE-119-...md`；C 改后脚本 `scripts/dsde119_monthly_spotcheck.py`；证据 `data/dsde121/`。

### 任务块 A · 交付件 §四 V8 段差异字段描述勘误（纯文档）
原表述「唯一差异 ext_query_time」（PM 粗评「两处」）均不完整。以**追加勘误方式**（R7 只增不改、原文保留并标注被更正）在原 V8 段后加【勘误 A · DS-DE-121】：V8 递归全字段比对共 **15 处差异，全部为运行时刻（ts×1、as_of×1）、NeoData 查询时刻（ext_query_time×12）、触发模式（trigger_mode×1）三类元数据；业务数据值（股本/市值/复权因子/rel_diff/AUDIT 判定）零差异**；手动基线/独立进程/真计划任务三组两两比对非元数据差异均 0。**结论不变**（V8 一致性数据值层面成立，仅更正措辞）。实测依据：复核报告 DS-QA-049 §项3。

### 任务块 B · 交付件补"执行过程记录" + R3 留痕说明更正（纯文档）
- **【勘误 B-1】**（§三 R3 行后追加，原文保留）：`error_*.json`（含 stack_trace，不写库）**仅在全局异常时生成**（顶层 try/except L357~362）；**per_code 级 ERROR 不单独生成 error_*.json，只记在 run_*.json.per_code 字段**。原 R3 表述易误读，特此更正不留歧义。
- **【勘误 B-2 · 执行过程记录】**（§四 V8 矩阵后追加）：首跑 `run_20261121_193614` errors=12（12/12 adjust ERROR，原因 No module named 'akshare'，PATH 裸 python 3.13）→ 改用项目解释器 pythoncore-3.14-64 重跑 → `run_193726` 起 errors=0、后续 194033/194206/194333（含 scheduled）全 errors=0；sina 缓存 mtime 19:37:47~19:38:08 佐证。**最终基线干净、V1~V8 结论不变**，本段补过程可追溯性（此前未披露首跑失败，属披露不足非造假）。实测依据：DS-QA-049 §项4 + §四 CAVEAT-2。

### 任务块 C · sina 因子缓存 TTL 落地（脚本健壮性）
`scripts/dsde119_monthly_spotcheck.py` 的 `sina_factors()` 缓存读取加 **mtime/TTL 新鲜度判定**：新增 `SINA_CACHE_TTL_SEC=7*86400`（**TTL=7 天**）；缓存 mtime 距今 >TTL 视为陈旧→重新拉取覆盖（hit=False/refreshed=True/was_stale=True），≤TTL 新鲜命中不重复拉取（hit=True/refreshed=False）；判定基于文件 mtime、不依赖会话环境变量。`spotcheck_adjust()` 返回值新增 `sina_cache` 字段（cache_mtime/age_sec/hit/refreshed/ttl_sec/was_stale），随 `run_*.json.per_code[].adjust.sina_cache` 落盘，便于事后判断抽查是否基于陈旧缓存。**TTL=7 天依据**：除权除息低频、7 天漏检概率极低，且短于月度间隔最坏情况（保证月度跑时缓存至多 7 天陈旧）。
**验证**（`data/dsde121/ttl_verify.json`，隔离临时缓存目录不污染真实 cache）：① 陈旧缓存（回拨 mtime 至 TTL+1 天 2026-11-13）→刷新（mtime 变 2026-11-21、hit=False/refreshed=True/was_stale=True）✅；② 新鲜缓存→命中不重拉（mtime 前后未变、hit=True/refreshed=False、数据非空）✅；③ 只读边界：零写 SQL（无 INSERT/UPDATE/DELETE/DROP/CREATE）、mode=ro 在位 ✅；④ 抽查源/阈值未改：复权 local_tdx/external_sina_hfq_factor、流通 local_daily_market_cap_em_component/neodata_mcp_market_cap、REL_THRESHOLD=0.001 ✅。**overall ALL PASS**。
**运维提示**（写入交付件）：下一次真实月度跑（12 月首个交易日盘后）前人工清一次 `data/dsde119/cache/`，此后 TTL 自动接管。

### 边界与移交
A/B 纯文档勘误 **R7 只增不改**（保留原文标注被更正、不删历史），未改 run 证据/数据；C 仅改 sina_factors 缓存逻辑 + run json 缓存字段，**未改抽查源/阈值/验证手段/PM-088 声明**、未改 admission（DA-CMN-02/06 维持 admitted）、未写生产库（mode=ro）、未判 gate、未触 OOS、未起子代理、未写复核报告（R11 归测试）、不改索引主表（PM 更新）。**本单 ≠ 抽查达标 ≠ 改准入 ≠ R5 闭环**；2 项 AUDIT（sh.688237/sz.002881）人工复核不在本单。**A/B 待 PM 审核；C 涉脚本改动，交付后由 PM 另立 R11 测试复核单，复核放行前不视为达标。**

**依据**：派单-DS-DE-121（§〇归属/§二A/§三B/§四C）；复核报告-DS-QA-049 §项3/§项4/§3-1/§四；交付-DS-DE-119 §三R3/§四V8（勘误对象）；`scripts/dsde119_monthly_spotcheck.py`（L146~163 缓存/L357~362 错误留痕）；需求规格-抽查机制制度化-守门人 §五；台账 PM-415/DE-137；`01-红线与约束.md` R1/R5/R7/R11；PM-088。
"""

def main():
    before = LEDGER.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    if "## 回合 DE-144" in before.decode("utf-8", "ignore"):
        print("DE-144 已存在，跳过重复追加")
        return
    text = before.decode("utf-8")
    if not text.endswith("\n"):
        text += "\r\n"
    text += ENTRY
    LEDGER.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print(f"追加完成 DE-144")
    print(f"  md5: {md5_before} -> {hashlib.md5(LEDGER.read_bytes()).hexdigest()}")
    print(f"  size: {len(before)} -> {len(LEDGER.read_bytes())}")
    cnt = LEDGER.read_text(encoding="utf-8").count("## 回合 DE-144")
    print(f"  '## 回合 DE-144' 出现次数={cnt}（应为 1）")

if __name__ == "__main__":
    main()
