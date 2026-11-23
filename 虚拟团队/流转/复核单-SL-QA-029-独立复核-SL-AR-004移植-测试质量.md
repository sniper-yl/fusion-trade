# 复核单 · SL-QA-029 · 独立复核 SL-AR-004 移植（GTJA191 191 因子公式逐字移植）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-029-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/开发/数据工程/架构一律不得代写、代签或「先写再签名」。报告未到账前，SL-AR-004 移植状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-142 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-029
- 立单角色：策略线守门人 · 2026-11-18 23:2x
- 复核对象：`流转/交付-SL-AR-004移植-GTJA191-开发.md`（mtime 21:10）+ `src/factors/gtja191.py` + `gtja191_pure_intraday_exclusion.json` + `gtja191_registry.py`
- 对应派单：`流转/派单-SL-AR-004-GTJA191_Alpha101补源-架构.md`（含 R7 更正注记，口径优先）
- 前置裁定：台账 `SL-142` 粗评全过；`SL-132/134/139/141/142` 完整链路
- 性质：工程移植单（暂存区 `admission: pending`），**不判 gate、不触样本外**——本复核核的是「191 因子逐字移植忠实性与零越权」，不是因子有效性

---

## 一、零越权取证（复核前置）

本复核**只读**（`file:data/fusiontrader.db?mode=ro`；产物目录只读）。QA 取证脚本与产物隔离至 `data/slqa029/`，不覆盖开发产物、不改 `src/`、不触样本外。

## 二、V1~V9 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V1 | 产物全落地 | ☐ | `src/factors/gtja191.py`（191 因子）、`gtja191_pure_intraday_exclusion.json`、`gtja191_registry.py` 全在位；独立重跑因子数核对 `len(G.FACTOR_FUNCS)=191`、冒烟 191/191 通过（守门人粗评已实测，QA 须独立重跑） |
| V2 | 因子数与 xs 覆盖 | ☐ | 独立重载 `src.factors.gtja191` → `len(FACTOR_FUNCS)=191`；191/191 因子签名含 `xs: Optional[CrossSection] = None` 参数（逐条检查，不抽样） |
| V3 | 截面注入机制 | ☐ | 核 `_rank` 实现：`xs is not None and xs.has_rank()` 真实注入分支存在；`xs=None` 退化路径 `_mark_degraded("rank")` + `attrs["degraded_xs"]` 标注；`xs` 注入版 vs 退化版对拍（抽 ≥10 因子）确有差异 |
| V4 | 纯日内处置 | ☐ | `gtja191_pure_intraday_exclusion.json` → `rejected=[]`、`kept_with_caveat=[]`、`note` 含「均为日频可算」；`source_map` 逐因子 `intraday_status='DAY_FREQ_OK'` 191/191 |
| V5 | 零越权边界 | ☐ | 生产库 mtime 不变（12:58:21 基线）；`sqlite_master` 表数 34 不变；grep `sqlite/INSERT/UPDATE/DELETE/execute/commit` 0 命中；`alpha101.py` mtime 早于本单交付（未被覆盖）；OOS 封存 2026-11-06 未触碰；191 因子 `admission=pending` 全无 `admitted` |
| V5b | 零第三方框架 | ☐ | grep `qlib/worldquant/alphalens/zipline/backtrader/empyrical` 0 命中；仅 numpy+pandas |
| V6 | ADMISSION 状态 | ☐ | 模块常量 `ADMISSION='pending'`；逐因子无 `admitted` 标记；`gtja191_registry.py` 无白名单锁定（`DEFAULT_WHITELIST=[]`） |
| V7 | 公式逐字溯源 | ☐ | 抽 ≥20 因子（覆盖各主题），核对函数 docstring 与 `gtja191_registry.py` 的 `_GTJA_FORMULAS` 逐条对齐、窗口参数一致、源文笔误（如 #131 `DELAT`、`#159 `HGIH`）按原文保留标注 |
| V8 | 诚实表述 | ☐ | 交付件无「已放行/已准入/已通过 gate」越界表述；`admission=pending` 全文在位；遗留/风险表 §七 如实登记（截面退化、DolphinDB 对齐、笔误保留、mtime 说明） |
| V9 | 截面退化口径铁律 | ☐ | 核 `xs=None` 默认路径输出 `attrs["degraded_xs"]` 标注在位；交付件 §五 + 核验报告 §四 均明示「退化结果不得用于 gate1 准入」；`SL-AR-007` 接验证引擎必须注入 `CrossSection` |

## 三、返工判定标准

任一 V 项 FAIL——尤其出现：因子数对不上 191、任何因子无 xs 参数、截面注入机制缺失/失效、纯日内清单含 rejected 条目、零越权被破（生产库 mtime 变化/写库/OOS 触碰/alpha101 文件被覆盖/第三方框架）、ADMISSION 不为 pending、有越界放行表述——判「不闭环·返工」并写明定位。数字级可疑但不影响结论 → PASS 带附注（参照 QA-020/021 先例）。

## 四、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-029-独立复核-SL-AR-004移植-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 五、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-004 移植闭环 | 守门人（R11 三机械校验后台账回写） |
| 高风险公式实现级回归（合成样例） | 开发移植时回写 + 守门人确认 |
| 454 合并池及格线刷新（SL-AR-006） | 守门人（待 SL-AR-004 移植闭环 + SL-AR-007 引擎就绪 + 独立复核后） |
| R6 试验台账 | +0/+0（工程移植单，非检验） |

**依据**：交付 `SL-AR-004移植`；`src/factors/gtja191.py` + `gtja191_pure_intraday_exclusion.json` + `gtja191_registry.py`；台账 `SL-142`、`SL-132/134/139/141/142`；`01-红线与约束.md` R1/R5/R11/SL-050/PM-196；`04-协议格式.md` §5；`流转/00-说明.md` 附四。