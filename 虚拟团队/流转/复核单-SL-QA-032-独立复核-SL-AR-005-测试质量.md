# 复核单 · SL-QA-032 · 独立复核 SL-AR-005（263 池合并验证：Alpha158 158 + Alpha101 101 + 学术 4 = 263 因子 · gate1 + 合并 BH-FDR）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-032-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/架构/开发/数据工程一律不得代写、代签或「先写再签名」。报告未到账前，SL-AR-005 状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-159 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-032
- 立单角色：策略线守门人 · 2026-11-19 10:2x
- 复核对象：`流转/交付-SL-AR-005-第一段扩围_Alpha101学术4并入263合并池-架构.md`（mtime 10:05）+ `data/sl-ar005/sl_ar005_scorecard.json` + `run_sl_ar005.py` + `run.log`
- 对应派单：`流转/派单-SL-AR-005-第一段扩围_Alpha101学术4并入263合并池-架构.md`（15:13）
- 前置裁定：台账 `SL-154` 派发确认；`SL-153` SL-AR-003 闭环；`SL-153` SL-AR-007/007-R 闭环；`SL-158` SL-AR-007 引擎就绪
- 性质：第一段验证扩围（263 池合并校正，暂存区 `admission: pending`），**不判 gate、不触样本外**——本复核核的是「263 因子 gate1 + 合并 BH-FDR 验证过程的忠实性与零越权」

---

## 一、零越权取证（复核前置）

本复核**只读**（`file:data/fusiontrader.db?mode=ro&query_only=1`；产物目录只读）。QA 取证脚本与产物隔离至 `data/slqa032/`，不覆盖架构产物、不改 `src/`、不触样本外。

## 二、V0~V7 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V0 | 启动前置门 | ☐ | 首屏声明"基于 SL-AR-003 复核放行值搭池"，附 003 复核报告路径/mtime；003 未放行即交付 → 直接打回 |
| V1 | 263 行成绩单字段齐全 | ☐ | `sl_ar005_scorecard.json`：`n_factors_total=263`、`n_factors_alpha158=158`、`n_factors_alpha101=101`、`n_factors_academic=4`、`n_survivors=0`、`alive_factor_ids=[]`、`gate1_pass=0`、`bh_fdr_pass`、`fdr_rejected_count=125`、`results` 长度 263，逐条含字段（factor_id, source_library, source_entry, ic, rank_ic, icir, t_value, turnover, ic_decay, corr_max, gate1_pass, gates, p_two_sided, xs_injected, degraded_xs, bh_fdr_q_pooled263, bh_fdr_pass, admitted, source_tier） |
| V2 | 口径与 003 逐字一致 | ☐ | universe/HORIZON/六门阈值/BH-FDR 阈值与 SL-AR-003 派单逐字对齐（附 diff 证明） |
| V3 | 合并 BH-FDR 真实在 263 单池计算 | ☐ | 独立重算：分母 m=158（158 Alpha158 因子有效 p 值数）、正确公式 `threshold=(i/m)*0.05` → 拒 125/263，与成绩单 `fdr_rejected_count=125` 一致；对照"仅 105 池" q 值，证明未用子集校正；及格线在 263 池重算 |
| V4 | 六门真实触发 + 阵亡原因分解完整 | ☐ | 逐门计数与交付件一致：G1=31、G2=0、G3=127、G5=156、G6=198、G7=263；阵亡原因分解：门槛阵亡 263、合并校正 125、退化 xs 0 |
| V5 | 截面注入硬门（V7 穿透性对照） | ☐ | Alpha101 101/101 `xs_injected=true`、`degraded_xs=[]`；学术 4 无截面算子；Alpha158 引用 003 值；`run_cross_sectional_panel` 入口在场；`xs=None` 退化版隔离 |
| V6 | 零越权 | ☐ | 生产库 mtime 不变（01:33 基线）；`alpha158*.py`/`alpha101.py`/`academic_classic.py` 未改；OOS 2026-11-06 未触碰；`admission: pending` 全 263 因子；无写库语句 |
| V7 | 诚实表述 | ☐ | `n_survivors=0`、`survival_rate=0.0`、`alive_factor_ids=[]` 如实记录；交付件明确「存活 0/263、不放宽门槛、不只报幸存者」（AD-034） |

## 三、返工判定标准

任一 V 项 FAIL——尤其出现：因子数对不上 263、任何因子 `icir>0.5`、BH-FDR 非单池计算、截面注入有退化版混入、零越权被破（生产库 mtime 变化/写库/OOS 触碰/因子 admitted=1）、诚实留白被破（存活率被改/只报幸存者/门槛被顺手放宽）——判「不闭环·返工」并写明定位。数字级可疑但不影响结论 → PASS 带附注（参照 QA-020/021 先例）。

## 四、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-032-独立复核-SL-AR-005-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 五、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-005 闭环校验与台账回写 | 守门人（R11 三机械校验后） |
| G2 ICIR 门槛 >0.5 处置 | 守门人裁定 + 用户拍板（按 SL-AR-002 解冻条件统一裁决） |
| 454 池合并验证 | 守门人另立 SL-AR-006（GTJA191 补源完成+独立复核后） |
| R6 试验台账 | +1 次基准实验（AD-037），本复核不占检验格 |

**依据**：派单 `SL-AR-005` 验收清单 + 本单扩展 V5/V7；`04-协议格式.md` §5；`01-红线与约束.md` R1/R5/R6/R7/R11/AD-034/AD-037/AD-038/AD-039；`流转/00-说明.md` 附四；台账 `SL-159`。