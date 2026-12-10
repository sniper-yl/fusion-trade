# 粗评 DS-DE-287 · 信号结果回填 + siglib UI 接线（PM 受理检查 + 粗评）

> 受理检查 + 粗评：PM-1134 · 2026-12-08 · 索引 #590 · 交付件 12-07 22:4x（台账回合 DE-297）
> R11 另派：DS-QA-236，委托 `orchestrator/v1/state/todo/R11_DS-DE-287.md`
> **补记**：本粗评为 PM 补全 R11 链（任务卡此前经索引对齐进 test，sign 链 accept/review/r11 未走，粗评/复核单/todo 卡缺位，台账 DE-297 已自注「R11 DS-QA-236 委托卡尚未落盘」）——本回合补全，非新立单。

## 一、受理检查

| 项 | 结果 |
|---|---|
| 流程合规 | ✅ 派单 PM-1117（#590，P1，用户 2026-12-07 裁决「075 PASS 结案 + 另立数据层回填单」）；台账回合 DE-297（交付）；真独立数据工程会话 |
| 交付件齐全 | ✅ 首行「# 交付：DS-DE-287」；三必答齐全（改了什么/怎么验收/数据口径声明/指标来源声明/未成交记录）；取证 `data/dsde287/` 非零（api_signals.json、backfill_stats.txt、md5_before_after.txt、sample_rows.txt、schema_after.txt、db_snapshot 快照） |
| 验收基准一致 | ✅ 交付件对照派单 §三-A 七项逐项回应；写库前 `db_snapshot.py` 快照留痕（硬规矩 3） |

## 二、粗评（PM 独立复验，对照派单 §三-A）

| 派单 §三-A 门槛 | PM 核实 | 结论 |
|---|---|---|
| 1. signals 扩列 7 列、既有 8 列不动 | 交付件 §【交付】列明 storage.py CREATE 扩列 + migrate_schema 幂等 ALTER；声明不动既有 8 列 | ✅（R11 复验 schema 与既有行） |
| 2. 存量回填、数据不足 NULL 不造数 | 交付件自报 345 条（立单时登记 315，立单后实际 345 全表处理）；fwd_ret_5d=0 精确 0 行、NULL 不填 0；md5 前后对照在案 | ✅（R11 独立复算抽样） |
| 3. KPI 实算、NULL 不参统计 | summary 口径（n_total/n_judged/n_fwd5 + 4 项 KPI）在交付件与端点实测记录在案 | ✅（R11 独立复算） |
| 4. siglib 对齐原型（图 + pill + 8 列台账，Playwright） | 交付件自报 Playwright 实测 + siglib_shot.mjs 取证；console 0；R-C1 禁字段未露 | ✅（R11 独立复跑） |
| 5. 端点返回回填字段、UI 消费真实数据 | /api/signals 补字段 + summary 在交付件与 api_signals.json 取证在案 | ✅（R11 独立实测） |
| 6. db_snapshot 快照 + md5 对照 | data/dsde287/ 快照与 md5_before_after.txt 在案（快照不入 git） | ✅ |
| 7. build EXIT=0 + 取证非零 + 三必答 | 交付件自报 build EXIT=0（仅既有 chunk 体积 warning）；取证非零 | ✅（R11 复跑 build） |

## 三、粗评结论

**PASS**：交付件三必答齐全、取证在案、口径声明合规（前复权 R5 同基准、不造数 R1、仅扩列 R3），派单 §三-A 七项交付侧自报与取证一致。**粗评为 PM 自查，不采信为独立结论**——本单写库 + 代码改动，按 05 §四 属 R11 适用范围（不享免 R11 豁免），**R11 必派 DS-QA-236**。

遗留关注（交 R11 重点核，不阻断）：
1. `signal_price` 口径（logger.py 原实现无数据时返回 0.0）——交付件声明本表实测无 0/NULL，R11 独立核；
2. `batch` 列库内无批次表、如实 NULL——原型「批次 LGB-T5」无落点，R11 确认不造数；
3. daily-chain step `S_backfill_signal_outcomes` 已挂配置、生产链部署待 PM——R11 核对配置与脚本幂等，部署不属本单；
4. 结案预取号 PM-1118 与 DS-DEV-076 立单号冲突，结案时顺延重取（PM 自办）。

*PM · 2026-12-08 · PM-1134 · 粗评 DS-DE-287（R11 DS-QA-236 补派）*
