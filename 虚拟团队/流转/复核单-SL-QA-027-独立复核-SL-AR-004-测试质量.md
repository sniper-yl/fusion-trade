# 复核单 · SL-QA-027 · 独立复核 SL-AR-004（GTJA191 公式源补源 · 架构层）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-027-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/开发/数据工程/架构一律不得代写、代签或「先写再签名」。报告未到账前，SL-AR-004 状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-134 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-027
- 立单角色：策略线守门人 · 2026-11-18 20:1x
- 复核对象：`流转/交付-SL-AR-004-GTJA191_Alpha101补源-架构.md`（mtime 19:56:08）+ `src/factors/gtja191_registry.py` + `gtja191_source_map.json` + `gtja191_pure_intraday_exclusion.json` + `docs/source_verification_arch.md`
- 对应派单：`流转/派单-SL-AR-004-GTJA191_Alpha101补源-架构.md`（含 R7 更正注记，SL-132）
- 前置裁定：台账 `SL-132`（派发确认 + R7 范围收缩）；`SL-123`（AD-045）；`SL-131`（SL-AR-005 立单，GTJA191 不并入）
- 性质：GTJA191 源核验/规范设计单（暂存区 `admission: pending`），**不判 gate、不触样本外**——本复核核的是「191 因子源核验/溯源/注册表设计忠实性与零越权」，非因子有效性

---

## 一、零越权取证（复核前置）

本复核**只读**（`file:data/fusiontrader.db?mode=ro&query_only=1`；产物目录只读）。QA 取证脚本与产物隔离至 `data/slqa027/`，不覆盖架构产物、不改 `src/`、不触样本外。

## 二、V1~V8 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V1 | 产物全落地 | ☐ | `src/factors/gtja191_registry.py`、`gtja191_source_map.json`、`gtja191_pure_intraday_exclusion.json`、`docs/source_verification_arch.md` 全在位；独立重跑 `verify_registry_integrity()` 返回 count=191、all_present/all_have_formula/all_have_inputs/all_have_source_url 全 True |
| V2 | 因子数 191 | ☐ | 独立重载 `gtja191_source_map.json` → 键数=191（`gtja191_001`~`gtja191_191`），每因子含 `formula` 字段且非空（191/191 无缺失） |
| V3 | 来源溯源完整 | ☐ | 抽 ≥20 因子（含首/中/尾条），核每因子含 `source_url`/`source_file`/`source_protocol`/`pdf_source`/`pdf_sha256`/`dolphindb_script`/`dolphindb_sha256`/`formula_sha256_12`/`input_fields`；`source_tier` 无 `适配/原创`（R7 口径，照搬 DolphinDB/研报） |
| V4 | 纯日内处置 | ☐ | `gtja191_pure_intraday_exclusion.json` → `rejected:[]`、`kept_with_caveat:[]`、note 含「全量 DAY_FREQ_OK」；口径与 Alpha101 先例一致（二选一，不创第三种） |
| V5 | 零越权边界 | ☐ | 生产库 mtime 不变（12:58 基线）；grep 无 OOS 封存线（2026-11-06）引入代码；零第三方框架 import（qlib/worldquant/dolphindb/alphalens/zipline 等 0 命中）；`alpha101.py`/`alpha101_registry.py` 未被创建/覆盖（R7 注记 2）；无新表、无 DDL 变更 |
| V6 | 诚实表述 | ☐ | 交付件无「已放行/已通过/存活比例」越界表述；§十一 明确「不为出成果放宽口径、不隐瞒风险点」；高风险公式逐项列表 |
| V7 | R7 注记执行 | ☐ | 范围收缩至 GTJA191 一段（Alpha101 作废执行）；Alpha101 未重复创建；纯日内处置对齐 Alpha101 先例；后续链接 SL-AR-006（非 005）；产物命名空间隔离（`gtja191_*` + `source_verification_arch.md` 无同名覆盖） |
| V8 | mtime 正序 | ☐ | 派单 11:2x / 15:2x(R7) < 交付 19:56:08 < 复核单 < 复核报告（本单为复核单，落盘时校验前序） |

## 三、返工判定标准

任一 V 项 FAIL——尤其出现：因子数对不上 191、任何因子无公式、纯日内清单含 rejected 条目、零越权被破（生产库 mtime 变化/写库/OOS 触碰/alpha101 文件被覆盖）、R7 注记未执行（Alpha101 仍被处理/范围未收缩/后续链接用 005）——判「不闭环·返工」并写明定位。数字级可疑但不影响结论 → PASS 带附注（参照 QA-020/021 先例）。

## 四、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-027-独立复核-SL-AR-004-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 五、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-004 闭环校验与台账回写 | 守门人 |
| 开发层移植（`gtja191_registry.py` 公式逐字移植到 `src/factors/gtja191.py`） | 开发会话（另立开发单，非本复核） |
| 纯日内再确认（开发移植时若发现不可实现） | 开发回写 + 守门人确认（按 Alpha101 先例） |
| 454 合并池及格线刷新 | 守门人另立 `SL-AR-006`（SL-AR-004 闭环 + 开发移植 + 独立复核后） |
| R6 试验台账 | +0/+0（源核验/规范设计单，非检验） |

**依据**：派单 `SL-AR-004` 验收清单 + 本单扩展 V5/V6/V7；`04-协议格式.md` §5；`01-红线与约束.md` R1/R5/R11；`流转/00-说明.md` 附四写入纪律；台账 `SL-134`。