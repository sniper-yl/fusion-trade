#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-117 台账追加 DE-143（05-台账.md 末尾追加，CRLF，字节保真）"""
from pathlib import Path
import hashlib

LEDGER = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\05-台账.md")

ENTRY = """## 回合 DE-143 · DS-DE-117 11-20 盘后数据增量导入生产库（数据工程，2026-11-21 20:5x）

> 承接 PM 派单 DS-DE-117。任务性质：通达信 11-20 post_close 日线增量导入 stock_daily，补齐 R5 补跑缺失的 B 侧数据。台账取号 **DE-143**（数据工程段前最大 DE-142，自检 grep=0 未撞号）。基线：复用 `scripts/de_tdx_daily_incr_1109_1119.py` 口径与六步（不覆盖、R7），新脚本 `scripts/dsde117_import_1120.py` 改范围为 11-20 单日。交付件：`流转/交付-DS-DE-117-...md`；留痕 `data/dsde117/`（不动 `data/de_tdx_daily_1109_1119/`，R7）。

### 一、开工前置闸门（§二 4 项，写 `data/dsde117/precheck.json`）
1. **数据完整性 GREEN**：PM 16:2x decode 实测的 11-20 末条 close=0/vol=0 占位空行**已不复现**——通达信 .day 末条现已落完整（数据商完成落盘）。抽样15只（含 sh600000/sh600519/sz000001）14 OK + 1 EMPTY(sh.600599 无数据剔除类) + **0 ZERO 占位**；全市场 5216 有数据票全 close>0/volume>0、0值占位=0；347 无数据票如实登记。导入脚本另设 0值占位复检 assert 兜死 R1。
2. **交易日有效性 GREEN**：trade_calendar 2026-11-20 is_open=1。
3. **库现状基线 GREEN**：stock_daily 11-20=0行、MAX=11-19、11-19=5217，与 PM 实测一致。mtime 现为 20:21:14（非 PM 实测 14:17:57），成因=本会话早前 DS-DE-118 调度器写 stock_disclosure_schedule(as_of 20:19:49) 触发 SQLite 文件级 mtime 更新，**非他人并发、非写 stock_daily**（11-20 仍0行、MAX仍11-19）。闸门3实质=stock_daily 无并发写，满足。
4. **既有区间不覆盖 GREEN**：范围严格 2026-11-20 单日，脚本 assert 所有行 date==2026-11-20，不触碰 11-19 及以前。
→ 四项全 GREEN 进入六步写库。

### 二、导入口径（复用既有 ETL，改范围 11-20 单日）
通达信本地 .day（tdx_source.fetch_daily）、vendor=tdx_local、source=post_close、level_tag=advice；代码集 `data/.a_list_cache.txt`（5563票 MVP）；OHLCV+filled=0/filled_span=0；**adj_factor 传 None**（us.upsert_daily_ohlcv 用 COALESCE 保留既有值，新交易日无既有值→留 NULL，符合 R1 不造1.0）；范围硬约束 assert 单日+assert 全行 close>0&volume>0。

### 三、六步写库（DS-DE-008，EXIT=0）
备份 `backup_20261121_204402.db`(md5=088c8f43…)→副本验证 14243583→14248799(+5216) 原 MAX=11-19→主库写入 14243583→14248799(+5216)→前后指纹→差异核对 变化表 `['stock_daily']` unexpected=0 pass→新锚点 `fingerprint_after_dsde117_20261121_204402.json`。执行备注：5563票逐只 fetch_daily + 3.8GB 副本 VACUUM 耗时超前台命令上限，改抓取结果缓存(`rows_cache_1120.json`)+后台运行完成，六步顺序与口径不变。

### 四、验收核对（独立复核 stock_daily）
MAX=2026-11-20 推进✅；11-20 新增 5216 行（11-19=5217 量级相当）✅；adj_factor NULL=5216 全NULL✅；source=post_close&vendor=tdx_local=5216✅；filled=0&filled_span=0=5216✅；close>0&volume>0=5216 无0值占位✅；11-19及以前 14243583 行不变（不覆盖既有）✅；抽样 sh600000=10.87/sh600519=1485.75/sz000001=12.22 adj_factor=None source=post_close vendor=tdx_local✅；无数据票347只 no_data_codes.json 登记。

### 五、旧锚点失效声明（R7）
本次写库改变 stock_daily 数据指纹，旧指纹锚点（含 `data/fingerprint_after_de020.json` 等）**全部失效，以新锚点 `data/dsde117/fingerprint_after_dsde117_20261121_204402.json` 为准**；旧锚点文件本体未改未删（R7）。

### 六、零越权边界
唯一写库对象=stock_daily 新增 11-20 行（经六步）；不改 src/、不改其他业务表、不升 admission、不写实时库、**不跑 de038**（补跑另单）、不改 DS-DE-108/115/116 产物、不改测试报告（R11）、不判 gate、不触 OOS、不起子代理、不动既有 de_tdx_daily_1109_1119/（R7）。**导入成功≠R5 闭环**：仍需 DS-DE-115 补第2项表 + 补跑 de038 四项实测 + R11 + PM 粗评；粗评后另立 QA 新号（PM 统一分配）。

**依据**：派单-DS-DE-117；`scripts/de_tdx_daily_incr_1109_1119.py`（口径与六步）；`scripts/de038_parity_check.py` L27/L103~105（B侧读生产库 stock_daily）；台账 PM-397/399/401/402；`01-红线与约束.md` R1/R7/R11；precheck.json；import_run.log；fingerprint_after_dsde117_20261121_204402.json。
"""

def main():
    before = LEDGER.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    if "## 回合 DE-143" in before.decode("utf-8", "ignore"):
        print("DE-143 已存在，跳过重复追加")
        return
    text = before.decode("utf-8")
    if not text.endswith("\n"):
        text += "\r\n"
    text += ENTRY
    LEDGER.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print(f"追加完成 DE-143")
    print(f"  md5: {md5_before} -> {hashlib.md5(LEDGER.read_bytes()).hexdigest()}")
    print(f"  size: {len(before)} -> {len(LEDGER.read_bytes())}")
    cnt = LEDGER.read_text(encoding="utf-8").count("## 回合 DE-143")
    print(f"  '## 回合 DE-143' 出现次数={cnt}（应为 1）")

if __name__ == "__main__":
    main()
