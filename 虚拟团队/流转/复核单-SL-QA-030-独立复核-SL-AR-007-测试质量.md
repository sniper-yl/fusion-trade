# 复核单 · SL-QA-030 · 独立复核 SL-AR-007（截面注入引擎补齐 · 架构/开发）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-030-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/开发/数据工程/架构一律不得代写、代签或「先写再签名」。报告未到账前，SL-AR-007 状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-143 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-030
- 立单角色：策略线守门人 · 2026-11-18 23:3x
- 复核对象：`流转/交付-SL-AR-007-截面注入引擎补齐-架构.md` + `src/factors/cross_section.py` + `panel_engine.py` + `alpha101.py` + `academic_classic.py`
- 对应派单：`流转/派单-SL-AR-007-截面注入引擎补齐-架构.md`
- 前置裁定：台账 `SL-143` 粗评全过；`SL-141` 裁定 + 用户拍板；`SL-AR-005` 解锁前置硬门
- 性质：基建补齐单（暂存区 `admission: pending`），**不判 gate、不触样本外**——本复核核的是「截面注入引擎框架 + CrossSection 统一 + Alpha101/学术4 适配」的忠实性与零越权

---

## 一、零越权取证（复核前置）

本复核**只读**（`file:data/fusiontrader.db?mode=ro`；产物目录只读）。QA 取证脚本与产物隔离至 `data/slqa030/`，不覆盖架构/开发产物、不改 `src/`、不触样本外.

## 二、V1~V8 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V1 | 产物全落地 | ☐ | `src/factors/cross_section.py`（CrossSection + run_cross_sectional_panel）、`panel_engine.py`（build_cross_section_fns/run_panel_entry）、`alpha101.py`/`academic_classic.py` 统一导入 CrossSection 全在位 |
| V2 | 引擎落地完整性 | ☐ | `ls` 实测四文件在场；`grep "class CrossSection" src/factors/cross_section.py`、`grep "run_cross_sectional_panel" src/factors/cross_section.py`、`grep "build_cross_section_fns" src/factors/panel_engine.py` 全命中 |
| V3 | CrossSection 统一数据结构 | ☐ | `class CrossSection` 含 `rank_fn/scale_fn/indneutralize_fn` 三字段 + `has_rank/has_scale/has_indneutralize` 三方法；`alpha101.py`/`academic_classic.py` 统一导入同一类（`is` 判等） |
| V4 | Alpha101 88 截面因子 panel 模式跑通 | ☐ | 实测 `alpha101_001` 等截面因子：panel 模式（注入 `xs=CrossSection(...)`）下 `degraded_xs` 为空、输出与退化版逐行有差、gate1 六门正常触发（语法/导入自检通过） |
| V5 | 零越权边界 | ☐ | 生产库 mtime 不变（12:58:21 基线）；`alpha158*.py` 未改；`alpha101.py`/`academic_classic.py` 仅改导入；OOS 2026-11-06 未引入代码；`mode=ro` 全程只读 |
| V6 | 零第三方框架 | ☐ | grep `qlib/worldquant/alphalens/zipline/backtrader/empyrical` 0 命中；仅 numpy+pandas |
| V7 | 学术4 适配 | ☐ | `academic_classic.py` 统一导入 `from src.factors.cross_section import CrossSection` |
| V8 | 诚实表述 & V7 硬门 | ☐ | 交付件无「已放行/已准入」越界表述；`admission: pending` 全文在位；V7 硬门：`degraded_xs` 非空因子不得入 263 池、交付件 §八 明示 |

## 三、返工判定标准

任一 V 项 FAIL——尤其出现：核心文件缺失、CrossSection 结构缺项、Alpha101 未统一导入、panel 模式下 `degraded_xs` 不为空、零越权被破（生产库 mtime 变化/写库/OOS 触碰/第三方框架）、V7 硬门未落实——判「不闭环·返工」并写明定位。数字级可疑但不影响结论 → PASS 带附注（参照 QA-020/021 先例）。

## 四、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-030-独立复核-SL-AR-007-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 五、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-007 闭环校验与台账回写 | 守门人（R11 三机械校验后台账回写） |
| SL-AR-005 执行（263 池合并验证） | 守门人（待 SL-AR-007 复核放行后即刻启动） |
| SL-AR-005 独立复核 | 测试/质量会话（另立复核单） |
| R6 试验台账 | +0/+0（基建补齐单，非检验） |

**依据**：交付 `SL-AR-007`；`src/factors/cross_section.py`+`panel_engine.py`+`alpha101.py`+`academic_classic.py`；台账 `SL-141/143`；`01-红线与约束.md` R1/R4/R5/R11/SL-050/PM-196/PM-225；`04-协议格式.md` §5；`流转/00-说明.md` 附四。