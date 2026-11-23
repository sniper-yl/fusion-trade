# 复核单 · SL-QA-026 · 独立复核 SL-AR-003（Alpha158 第一段批量验证 158 因子 · gate1 + BH-FDR）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-026-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/开发/数据工程/架构一律不得代写、代签或「先写再签名」。报告未到账前，SL-AR-003 状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-133 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-026
- 立单角色：策略线守门人 · 2026-11-18 19:5x
- 复核对象：`流转/交付-SL-AR-003-Alpha158第一段批量验证-架构.md`（mtime 19:27:19）+ `data/sl-ar003/alpha158_scorecard.json` + `run_alpha158_batch.py` + `run.log` + `src/factors/alpha158.py` / `alpha158_expressions.py`
- 对应派单：`流转/派单-SL-AR-003-Alpha158第一段批量验证-架构.md`（10:52:22）
- 前置裁定：台账 `SL-123` 派单（AD-035 universe=交易标的池 / AD-036 Alpha158 先跑 / AD-037 R6=1 次基准实验 / AD-038 BH-FDR 主 / AD-034 诚实留白）；`SL-132`（SL-AR-004 派发确认）
- 性质：第一段基准验证单（暂存区 `admission: pending`），**不判 gate、不触样本外**——本复核核的是「158 因子 gate1+BH-FDR 全量验证过程的忠实性与零越权」，不是因子有效性

---

## 一、零越权取证（复核前置）

本复核**只读**（`file:data/fusiontrader.db?mode=ro&query_only=1`；产物目录只读）。QA 取证脚本与产物隔离至 `data/slqa026/`，不覆盖架构产物、不改 `src/`、不触样本外。

## 二、V1~V9 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V1 | 交付物全落地 | ☐ | `data/sl-ar003/alpha158_scorecard.json`（主成绩单）、`run_alpha158_batch.py`（运行脚本）、`run.log`（执行日志）全在位；独立重跑脚本 smoke 测试（单因子或抽样）须可跑通 |
| V2 | 因子数与成绩单字段齐全 | ☐ | 成绩单 `n_factors=158`、`n_survivors=0`、`alive_factor_ids=[]`、`gate1_pass_count=0`、`bh_fdr_pass_count=125`（**=BH-FDR 校正后通过（显著）数，与逐因子 `bh_fdr_pass=True` 125 个一致**；守门人 20:2x 已裁定——立单时误写 33，实为 125）、`fdr_rejected_count=125`、`icir_gt_0_5_count=0`；`results` 列表长度 158，逐条含 25 个字段（factor_id, ic, icir, t_value, turnover, ic_decay, corr_max, gate1_pass, gates, p_two_sided, cross_section_periods, valid_periods, total_periods, coverage, min_period_n, note, bh_fdr_pass, admitted, source_tier, source_file, source_line, source_protocol, expression, source_library, source_entry） |
| V3 | Gate1 六硬门槛真实触发 + 逐门计数 | ☐ | 独立重跑 158 因子 gate1 判定（复用 `run_alpha158_batch.py` 或自写等价逻辑）：逐门通过数＝G1_IC_RankIC: 28/158、G2_ICIR: **0/158**、G3_t: 127/158、G6_valid_periods: 158/158、G5_turnover: 72/158、G6_IC_decay: 126/158、G7_corr_neutral: 158/158（pool_size=0 自动过） | 
| V4 | G2_ICIR 全阻断核实 | ☐ | 逐因子 `icir` 最大值实测 ≤ 0.5（门槛 >0.5 无一过）；`icir_gt_0_5_count=0`；此为本单唯一完全阻断门，QA 须独立重算确认 |
| V5 | BH-FDR 正确公式执行 | ☐ | 独立重算：分母 m=158、α=0.05、正确公式 `threshold(i) = (i/m)*α` → 拒绝数 125/158（交付件 §八 所述）；交叉校验 Bonferroni（分母 158）无因子通过；**初版误公式已修正**，QA 须核成绩单中 `bh_fdr_formula` 字段为正确公式 |
| V6 | IC/IR 分位数与存活率 | ☐ | 独立重算：IC P50≈-0.0086、P90≈0.0352、ICIR P50≈-0.109、P90≈0.270、Max 0.392、IC > 0.03 计数 51/158、|t|≥2.0 计数 127/158；存活率 0.00%（0/158） |
| V7 | 公式溯源 100% 照搬 MIT qlib 0.9.7 | ☐ | 抽 ≥20 因子（须含各主题：滚动统计/K线/价格），核 `source_tier=照搬`、`source_protocol=MIT (qlib 0.9.7)`、`source_file=src/factors/alpha158.py`、行号对得上 `def alpha158_...(`、`expression` 对应 `alpha158_expressions.py` EXPRESSIONS 字典值；无 `source_tier=适配/原创` |
| V8 | 零越权边界 | ☐ | 生产库 `mode=ro&query_only=1` 只读（可抽查连接字符串）、生产库 mtime 不变（12:58 基线）、`src/factors/alpha158*.py` 文件 mtime 11-13/11-14 基线一致、OOS 封存 2026-11-06 未触碰、`factor_validation_results` 无 Alpha158 新增行、`admission: pending` 全 158 因子、无 `complex_factor_registry` 写入 |
| V9 | 诚实表述（AD-034） | ☐ | 交付件无「已放行/已通过/存活比例 >0」越界表述；`n_survivors=0`、`alive_factor_ids=[]` 如实记录；§六 §十五 明确「存活 0/158，不放宽门槛、不只报幸存者」；G2 核心卡点如实披露 |

## 三、双版本/误公式注记（须留痕）

交付件 §八 记载：**初版 BH-FDR 公式误写为 `i*N/m*α`（N=m 退化为 1）→ 158/158 误拒**；现版已修正为正确公式 `threshold(i) = (i/m)*α`，重算得拒 125/158、过 33/158。QA 须核验成绩单中 `bh_fdr_formula` 字段为正确公式、且 `bh_fdr_note` 说明修正过程。

## 四、返工判定标准

任一 V 项 FAIL——尤其出现：因子数对不上 158、G2 有任何因子 icir>0.5、BH-FDR 公式未修正、零越权边界被破（生产库 mtime 变化/写库/OOS 触碰/因子 admitted=1）、诚实留白被破（存活率被改/只报幸存者/门槛被顺手放宽）——判「不闭环·返工」并写明定位。数字级可疑但不影响结论 → PASS 带附注（参照 QA-020/021 先例）。

## 五、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-026-独立复核-SL-AR-003-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 六、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-003 闭环校验与台账回写 | 守门人 |
| G2 ICIR 门槛 >0.5 是否放宽/改为诊断项/改口径 | 守门人裁定 + 用户拍板（按 SL-AR-002 解冻条件统一裁决，本单不预判） |
| Alpha158 是否升 active / 正式入库 | 守门人按 SL-AR-002 第一段解冻条件统一裁决（需 universe 口径落地 + 3/4 库本地源就位） |
| R6 试验台账 | +1 次基准实验（AD-037），本复核不占 R6 检验格 |

**依据**：派单 `SL-AR-003` 验收清单 + 本单扩展 V5/V9；`04-协议格式.md` §5；`01-红线与约束.md` R1/R5/R6/R11/AD-034/AD-037/AD-038；`流转/00-说明.md` 附四写入纪律；台账 `SL-133`。