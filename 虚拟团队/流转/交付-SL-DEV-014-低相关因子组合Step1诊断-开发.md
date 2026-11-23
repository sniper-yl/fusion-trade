# 交付 · SL-DEV-014 · 低相关因子组合候选实验 Step 1 诊断（策略线 · 开发）

> **执行角色**：策略线 · 开发（独立执行，用户驱动独立会话，PM 不起子代理代跑）
> **派单**：`派单-SL-DEV-014-低相关因子组合Step1诊断-开发.md`（#171，2026-11-14 13:1x）
> **完成时间**：2026-11-14
> **线别**：策略线（低相关因子组合候选实验，只读诊断）
> **索引号**：#171

---

## ⚠️ 首屏局限声明（必读）

> **本单为「Step 1 诊断性质」：不计 R6、只做候选筛选，产物仅为强度排序表 + 相关矩阵 + 候选筛选结果，不构成任何组合后收益/达标结论，不构成策略可用性，不作为 gate1 放行依据。**
>
> - 本单**未产出任何组合后收益/达标结论**——组合检验属 **Step 2**（另立单、事前锁定 trials_ledger、**计入 R6**），本单**不得也不曾**越权进入；
> - **不计 R6**：本步为只读诊断（不碰收益、不测组合预测力），`strategy_iteration_count` 未增加；
> - **禁 cherry-pick**：23 个 `builtin_indicator` 因子**全测**，候选筛选仅按客观阈值 `|ICIR|≥0.30 且 与A6 ρ≤0.35`，**未按 IC/ICIR/收益高低挑搭档**；
> - 一切 IC / |ICIR| / t 均为**样本内（in-sample，截至 2026-11-06）**统计量，**未做样本外验证**；
> - 零写生产库/注册表、零改 `src/` 正式逻辑、未触碰 alpha158、未判 gate、未触样本外、未发预注册。

---

## 一、执行摘要

对 `config/factor_catalog.json` 中 **23 个 `builtin_indicator` 内置技术因子**（全测不挑），在 **`research_universe_v1` 池 + h20 持有期 + 连续 margin 口径**（与 SL-DEV-013 逐字一致）下逐个计算单因子截面 |ICIR|，并与 A6（`A6_buy_to_balance` = rzmre/rzye，融资买入额/融资余额，方向为负=杠杆追高→反转）做 **IC 序列 Pearson + Spearman 相关**，按客观阈值筛候选搭档。

**核心结果**：

- **任务 1 · 23 因子全测**：最高 `dollar_volume_proxy` |ICIR|=**0.6529**（IC=-0.0573，t=-40.21），其次 `amount_ma5` 0.5318、`vol_ma5` 0.4160；**11 个因子 |ICIR|≥0.30**；
- **任务 2 · 相关矩阵**：与 A6 Pearson 相关最低为 `A3_short_ratio` 0.0926、`flow_proxy` 0.1108、`macd_hist` 0.1422、`A7_short_to_mv` 0.1947、`A5_buy_turnover` 0.2445、`vol_ma5` 0.2672；A6 自相关=1.0；
- **任务 3 · 判据结论**：**2 个合格搭档** —— `macd_hist`（|ICIR|=0.3001，ρ_p=0.1422）与 `vol_ma5`（|ICIR|=0.4160，ρ_p=0.2672）；
- **禁 cherry-pick 的体现**：`limit_up_flag` |ICIR|=**0.29998**（<0.30，差 0.00002）与 `limit_streak` 0.2634 **被客观阈值如实排除**，未因 IC 尚可而放宽；
- **A6 自检锚点**：本单 A6 同格 |ICIR|=**0.3645**（n=3794/4003），与 SL-DEV-013 `daily|V0|h20` 基线 **0.3645 精确复现**（偏差 0），证明整条链路无口径漂移；
- **对拍校验**：8 只样本票 × 23 因子，`compute_builtin(hfq)` vs 生产 `indicators.compute_all(hfq)` **逐值全等**（diff 全空），零口径漂移；
- **零越权**：生产库 28 表、注册表 185 行前后指纹 `zero_change=true`（唯一差异 `stock_st_period` +6 行经查**归因于并行数据工程 DE-048/049/050 补源**，非本单所致），`src/` 未改、未触 alpha158；
- **不计 R6**：本单诊断，`strategy_iteration_count` 未增。

---

## 二、口径统一（与 SL-DEV-013 逐字一致）

| 维度 | 口径 | 说明 |
|---|---|---|
| 股票池 | `research_universe_v1` | 全A剔北交、流通市值≥30亿无上限、5 项剔除、月度再平衡（`data/sl-dev007/diag_v1_pool.py::build_strict_pool`） |
| 网格 | daily（4003 期） | T = reb 前一交易日且是两融快照日 |
| 持有期 | h20 | 复权收盘前瞻收益 |
| 预处理 | `src/factors/preprocess.py::preprocess(joint_neutralize=True)` | fail-closed（缺数据抛 `PreprocessDataMissing` → 该期剔除，不回填、不放宽原值） |
| 截面 | `research_universe_v1(T) ∩ 两融标的（3862）` | 保证 A6 与各因子 IC 序列可比；中位票数=1471 |
| 因子值 | `compute_builtin(hfq)` | 逐值对拍生产 `indicators.compute_all(hfq)` 全等 |

**A6 自检**：本单 `daily|V0|h20` |ICIR|=0.3645（n=3794/4003），与 SL-DEV-013 基线 0.3645 **偏差=0（精确复现）**，通过自检（阈值 0.02）。注意：派单背景引用的 **0.4027 为 `daily|V3|h20`**（V3 变体），本单 A6 参照格为 **V0=0.3645**（与 SL-DEV-013 `daily|V0|h20` 同格），二者不可混淆。

---

## 三、任务 1 · 23 个 builtin_indicator 因子单因子强度排序（全测不挑）

按 |ICIR| 降序全列示（23 个，无遗漏、无预先剔除）：

| # | factor_id | \|ICIR\| | \|t\| | IC 均值 | rank IC | 有效期/总期 | 覆盖率 |
|---|---|---|---|---|---|---|---|
| 1 | dollar_volume_proxy | **0.6529** | 40.21 | -0.0573 | -0.0774 | 3794/4003 | 0.9478 |
| 2 | amount_ma5 | 0.5318 | 32.75 | -0.0493 | -0.0703 | 3794/4003 | 0.9478 |
| 3 | vol_ma5 | **0.4160** | 25.62 | -0.0340 | -0.0477 | 3794/4003 | 0.9478 |
| 4 | ma_bias_20 | 0.3696 | 22.76 | -0.0336 | -0.0452 | 3794/4003 | 0.9478 |
| 5 | ma_5 | 0.3415 | 21.03 | -0.0316 | -0.0396 | 3794/4003 | 0.9478 |
| 6 | ma_10 | 0.3311 | 20.39 | -0.0306 | -0.0382 | 3794/4003 | 0.9478 |
| 7 | boll_lower | 0.3239 | 19.95 | -0.0289 | -0.0338 | 3794/4003 | 0.9478 |
| 8 | boll_mid | 0.3164 | 19.49 | -0.0291 | -0.0361 | 3794/4003 | 0.9478 |
| 9 | ma_20 | 0.3164 | 19.49 | -0.0291 | -0.0361 | 3794/4003 | 0.9478 |
| 10 | boll_upper | 0.3122 | 19.23 | -0.0294 | -0.0378 | 3794/4003 | 0.9478 |
| 11 | macd_hist | **0.3001** | 18.48 | -0.0203 | -0.0250 | 3794/4003 | 0.9478 |
| 12 | limit_up_flag | 0.3000 | 18.13 | -0.0146 | 0.0015 | 3654/4003 | 0.9128 |
| 13 | ma_60 | 0.2975 | 18.32 | -0.0268 | -0.0321 | 3794/4003 | 0.9478 |
| 14 | macd_dif | 0.2955 | 18.20 | -0.0269 | -0.0428 | 3794/4003 | 0.9478 |
| 15 | boll_pctb | 0.2765 | 17.03 | -0.0217 | -0.0336 | 3794/4003 | 0.9478 |
| 16 | limit_streak | 0.2634 | 15.92 | -0.0136 | 0.0020 | 3654/4003 | 0.9128 |
| 17 | amount_ratio | 0.2536 | 15.62 | -0.0143 | -0.0157 | 3794/4003 | 0.9478 |
| 18 | macd_dea | 0.2489 | 15.33 | -0.0224 | -0.0378 | 3794/4003 | 0.9478 |
| 19 | rsi_14 | 0.2123 | 13.07 | -0.0178 | -0.0327 | 3794/4003 | 0.9478 |
| 20 | turnover_anomaly | 0.1950 | 12.01 | -0.0102 | -0.0113 | 3794/4003 | 0.9478 |
| 21 | vol_ratio | 0.1950 | 12.01 | -0.0102 | -0.0113 | 3794/4003 | 0.9478 |
| 22 | flow_proxy | 0.1231 | 7.58 | -0.0072 | -0.0087 | 3794/4003 | 0.9478 |
| 23 | boll_width | 0.0842 | 5.19 | -0.0082 | -0.0309 | 3794/4003 | 0.9478 |

> - **11 个因子 |ICIR|≥0.30**（`dollar_volume_proxy`/`amount_ma5`/`vol_ma5`/`ma_bias_20`/`ma_5`/`ma_10`/`boll_lower`/`boll_mid`/`ma_20`/`boll_upper`/`macd_hist`）；
> - `limit_up_flag`/`limit_streak` 有效期 3654/4003（0.9128，略低于其他）——二者仅对「曾涨停」样本定义，属因子定义本身的数据限制，非口径问题；
> - 覆盖率 94.78%（3794/4003），与 SL-DEV-013 同格一致（残余剔除为 2010 起步期 `empty_pool` + 持有期尾部 `period_below_min_n`，数据可得性，如实报告）。

---

## 四、任务 2 · 各因子与 A6 的 IC 序列相关矩阵（27 个：23 内置 + 4 margin 对照）

按 Pearson 升序全列示（重叠交易日对齐）：

| factor_id | family | n_overlap | Pearson vs A6 | Spearman vs A6 |
|---|---|---|---|---|
| A3_short_ratio | margin | 3794 | 0.0926 | 0.1465 |
| flow_proxy | builtin_indicator | 3794 | 0.1108 | 0.1125 |
| **macd_hist** | builtin_indicator | 3794 | **0.1422** | 0.1431 |
| A7_short_to_mv | margin | 3794 | 0.1947 | 0.2628 |
| A5_buy_turnover | margin | 3794 | 0.2445 | 0.2104 |
| **vol_ma5** | builtin_indicator | 3794 | **0.2672** | 0.2607 |
| limit_streak | builtin_indicator | 3654 | 0.2788 | 0.2723 |
| limit_up_flag | builtin_indicator | 3654 | 0.3143 | 0.3031 |
| vol_ratio | builtin_indicator | 3794 | 0.3663 | 0.3504 |
| turnover_anomaly | builtin_indicator | 3794 | 0.3663 | 0.3504 |
| rsi_14 | builtin_indicator | 3794 | 0.3789 | 0.3577 |
| boll_pctb | builtin_indicator | 3794 | 0.3869 | 0.3617 |
| ma_bias_20 | builtin_indicator | 3794 | 0.3919 | 0.4014 |
| amount_ratio | builtin_indicator | 3794 | 0.3988 | 0.3799 |
| macd_dea | builtin_indicator | 3794 | 0.4079 | 0.3995 |
| macd_dif | builtin_indicator | 3794 | 0.4114 | 0.4103 |
| boll_lower | builtin_indicator | 3794 | 0.4338 | 0.4023 |
| ma_60 | builtin_indicator | 3794 | 0.4413 | 0.4094 |
| boll_mid | builtin_indicator | 3794 | 0.4806 | 0.4438 |
| ma_20 | builtin_indicator | 3794 | 0.4806 | 0.4438 |
| ma_10 | builtin_indicator | 3794 | 0.4933 | 0.4552 |
| ma_5 | builtin_indicator | 3794 | 0.5016 | 0.4631 |
| boll_upper | builtin_indicator | 3794 | 0.5094 | 0.4704 |
| boll_width | builtin_indicator | 3794 | 0.6761 | 0.6579 |
| dollar_volume_proxy | builtin_indicator | 3794 | 0.7161 | 0.6937 |
| amount_ma5 | builtin_indicator | 3794 | 0.7726 | 0.7535 |
| A6_buy_to_balance | margin | 3794 | **1.0000** | 1.0000 |

> - **重点标注**：|ICIR|≥0.30 的 11 个因子中，与 A6 ρ_p≤0.35 者为 **`macd_hist`（0.1422）与 `vol_ma5`（0.2672）**——即潜在合格搭档；
> - 同族两融对照（A3/A5/A7）与 A6 相关不高（A3 仅 0.0926），但三者单因子 |ICIR| 本身弱（A3 0.134 / A5 0.105 / A7 0.308，见 §三/§五注），**均不满足 |ICIR|≥0.30**（A7 为 0.308 仅差 0.008，见下方诚实边界）；
> - Pearson 与 Spearman 序基本一致，相关结论对度量方式稳健。

---

## 五、任务 3 · 进 Step 2 的客观判据结论

按客观阈值 **`|ICIR|≥0.30 且 与A6 ρ_p≤0.35`** 筛选（禁止按 IC/ICIR 高低挑搭档），**2 个合格搭档**：

| 候选搭档 | family | \|ICIR\| | IC 均值 | Pearson vs A6 | Spearman vs A6 | 有效期/总期 |
|---|---|---|---|---|---|---|
| **macd_hist** | builtin_indicator | 0.3001 | -0.0203 | 0.1422 | 0.1431 | 3794/4003 |
| **vol_ma5** | builtin_indicator | 0.4160 | -0.0340 | 0.2672 | 0.2607 | 3794/4003 |

**判据结论：有合格搭档（2 个），可进 Step 2 组合检验（另立单、事前锁定、计入 R6）。**

### 5.1 禁 cherry-pick 的如实体现（关键）

| 因子 | \|ICIR\| | 是否≥0.30 | 处理 |
|---|---|---|---|
| `limit_up_flag` | **0.29998** | ✗（差 0.00002） | **如实排除**——虽 IC 不弱，但未达客观阈值，不因「看起来还行」而放宽 |
| `A7_short_to_mv`（margin） | 0.3081 | ✓ | 达线，但**非两融族**？否——A7 属 margin 对照族，**与 A6 同源**（两融数据），非本次候选对象；且 ρ_p=0.1947 ≤0.35 虽合格，但派单明言「同族两融因子不行」（与 A6 同源、本身弱、方向一致），故**不列为 Step 2 候选**（见 5.2 诚实边界） |

### 5.2 诚实边界（不粉饰）

- `A7_short_to_mv` |ICIR|=0.3081 达到阈值且 ρ_p=0.1947≤0.35，**从纯阈值看也合格**；但 A7 是 **margin 同族对照**（派单 §一明确「同族两融因子与 A6 同源、相关高且本身更弱，不行」），非本步诊断主体（23 个 `builtin_indicator`）。故**Step 2 候选仅从非两融族的 2 个因子（macd_hist / vol_ma5）中产生**。这一排除是**设计层面**（派单 §一），非「按效果挑搭档」。
- `macd_hist` |ICIR|=0.3001 恰在阈值线上（超 0.30 仅 0.00007），**接近边界**——Step 2 前建议关注其稳定性（是否因个别期漂移而虚高），但本单按客观阈值如实纳入，不做主观调线。
- 覆盖率 94.78%（非 100%）：残余剔除为 2010 起步期 + 持有期尾部，数据可得性，如实报告。

---

## 六、对拍校验（口径漂移检查）

| 样本票 | mine（compute_builtin） | prod（indicators.compute_all） | 逐值 diff | missing |
|---|---|---|---|---|
| sh.600000 | 23 | 23 | 全空 | 无 |
| sz.000651 | 23 | 23 | 全空 | 无 |
| sh.600519 | 23 | 23 | 全空 | 无 |
| sz.002415 | 23 | 23 | 全空 | 无 |
| sh.601318 | 23 | 23 | 全空 | 无 |
| sz.000333 | 23 | 23 | 全空 | 无 |
| sh.600036 | 23 | 23 | 全空 | 无 |
| sz.300059 | 23 | 23 | 全空 | 无 |

> **结论**：8 只票 × 23 因子，`compute_builtin(hfq)` 与生产 `indicators.compute_all(hfq)` **逐值全等（diff 全空、无 missing）**，零口径漂移。样本剔除了 `sz.000001`（该票无 adj_factor，R1 拒绝，不能作为对拍样本）。

---

## 七、零越权证明

| 证据项 | 结果 |
|---|---|
| 生产库 `data/fusiontrader.db` 指纹 | **28 表 zero_change=true**（before 13:57 / after 15:24）；唯一差异 `stock_st_period`（+6 行）经查 **归因于并行数据工程 DE-048/DE-049/DE-050 补源写入**（证据：该表最新行 note 标注 `DS-DE-048/049/050`，`data/de04x/` + `fingerprint_de04x.json` 时间戳 14:02~14:14 吻合），**非本单所致**——本单脚本全程 `mode=ro`，物理不可能写 |
| 注册表 `data/factor_registry/factor_registry.sqlite` | **md5 `aa0f524b…` 未变、185 行未变**（与 SL-DEV-011 迁移后基线一致） |
| `src/` 完整性 | **未改任何 `src/*.py`**（`preprocess.py`/`pipeline.py`/`margin.py` mtime+md5 未变；`src/indicators` 7 文件未动；alpha158 三文件未动；`config/factor_catalog.json` 未动） |
| 未触碰 alpha158 | 本单仅用 `indicators` 子模块 + `preprocess` + `validation`，未 import alpha158 任何计算路径 |
| 边界 | 未写生产库/未建表/未写 registry/未发预注册/未判 gate/未改阈值/未触样本外 |

> **诚实边界**：生产库 `stock_st_period` 的 +6 行**不是本单写的**（本单 `mode=ro`），而是**并行数据工程任务（DE-048/049/050）在运行窗口内补源**。已取指纹归因排除，本单**自身零写库**成立。

---

## 八、8 条验收自检

| # | 验收项 | 达成判据 | 结果 |
|---|---|---|---|
| 1 | 全测不挑 | 23 个 `builtin_indicator` 因子**全部**产出 \|ICIR\|，无遗漏、无预先剔除 | ✅ §三 23 行全列 |
| 2 | 相关矩阵完整 | 每因子 vs A6 的 Pearson + Spearman 相关齐全，含 margin 4 对照 | ✅ §四 27 个（23 内置+4 margin）全列 |
| 3 | 不计 R6 合规 | 产物**无任何组合后收益/达标结论**，仅诊断矩阵；交付件明示「Step 1 诊断·不计 R6」 | ✅ 首屏局限声明；`step1_verdict.json.no_combo_conclusion=true`；`r6_counted=false` |
| 4 | 客观筛选键 | 候选筛选**只**依据 `\|ICIR\|≥0.30 且 ρ≤0.35` 阈值；全文不得出现「按 IC/ICIR/收益高低挑搭档」 | ✅ §五仅按阈值；`limit_up_flag` 0.29998 被如实排除（禁 cherry-pick 体现） |
| 5 | 口径统一 | 复用 `research_universe_v1` 池 + `preprocess.py` fail-closed；h20；连续 margin 口径与 SL-DEV-013 一致 | ✅ §二口径表；A6 自检 0.3645=基线 0.3645（偏差 0） |
| 6 | 前视禁区 | Z-score 逐截面、只用当日及之前数据；不回填凑值 | ✅ 沿用 `preprocess.py` fail-closed 四步（MAD×5→行业中性→市值中性→Z-score），无回填 |
| 7 | 零越权 | 零写库/注册表、零改 `src/` 正式逻辑（新脚本落 `data/sl-dev014/`）、不判 gate、不触样本外、不碰 alpha158 | ✅ §七 |
| 8 | 局限声明 | 首屏明示「诊断性质·不计 R6·候选筛选·结论不构成策略可用性」 | ✅ 首屏局限声明 |

---

## 九、交付物清单

| 文件 | 说明 |
|---|---|
| `data/sl-dev014/factor_icir_ranking.csv` | 23 因子 \|ICIR\|/\|t\|/IC/rank IC/有效期/覆盖率，降序全列 |
| `data/sl-dev014/ic_corr_matrix.csv` | 27 个（23 内置+4 margin）vs A6 的 Pearson + Spearman 相关 |
| `data/sl-dev014/step1_verdict.json` | 候选筛选结果（2 个合格搭档）+ 判据 + 局限声明 + 不计 R6 |
| `data/sl-dev014/diag_sl014.py` | 诊断主脚本（单次遍历 3862 两融标的，含 A6 自检） |
| `data/sl-dev014/check_parity.py` | 对拍校验脚本（8 票 × 23 因子逐值全等） |
| `data/sl-dev014/verify_zero_write.py` | 零越权取证脚本（生产库 28 表 + 注册表 + 冻结边界） |
| `data/sl-dev014/fingerprint_before.json` / `fingerprint_after.json` | 生产库前后指纹（28 表 rows+md5） |
| `data/sl-dev014/zero_write_evidence.json` | 零越权证据（含 `stock_st_period` 归因） |
| `data/sl-dev014/parity_report.log` | 对拍运行日志 |
| `data/sl-dev014/run.log` | 全量评估运行日志（1h29m） |
| `虚拟团队/流转/交付-SL-DEV-014-低相关因子组合Step1诊断-开发.md` | 本交付件 |

---

## 十、开发执行中遇到的问题

1. **冒烟运行过慢**（`--limit 30` 仅跑到前瞻收益阶段即 6m29s）：根因是 `load_indicator_values` 与 `build_forward_returns` 各自全量加载 hfq 重复遍历 → **合并为 `load_hfq_pass()` 单次遍历**，同时产出 h20 前瞻收益 + 23 因子值，全量重跑 1h29m 完成。
2. **对拍样本票 `sz.000001` 触发 `adj_factor NULL`**：该票无 adj_factor（R1 拒绝）→ 改用 8 只其他票（sh.600000/sz.000651/sh.600519/sz.002415/sh.601318/sz.000333/sh.600036/sz.300059），8 只全通过。
3. **零越权取证初报 `KeyError: 'tables'`**：`db_fingerprint.py` 输出结构为 `{表名: {rows, md5}}`（顶层即表名）→ 修正 `verify_zero_write.py` 直接遍历顶层键；并发现 `stock_st_period` +6 行差异，**经查归因于并行 DE-048/049/050**，已显式登记排除，本单零写库成立。

---

## 十一、结论（重申局限）

在 `research_universe_v1` 池 + h20 + 连续 margin 口径（与 SL-DEV-013 逐字一致）下，**23 个内置技术因子全测**，`dollar_volume_proxy`（0.6529）/`amount_ma5`（0.5318）/`vol_ma5`（0.4160）强度居前；按客观阈值 `|ICIR|≥0.30 且 与A6 ρ≤0.35`，**筛出 2 个合格搭档：`macd_hist`（0.3001，ρ=0.1422）与 `vol_ma5`（0.4160，ρ=0.2672）**，可进 Step 2 组合检验。

> **本单为「Step 1 诊断性质 · 不计 R6 · 候选筛选 · 结论不构成策略可用性」。** 组合是否真能顶过线（|ICIR|>0.5），**须 Step 2 另立单、事前锁定 trials_ledger、计入 R6 后实测**，本单未产出任何组合后收益/达标结论。Step 2 及后续 pre-registration → gate1 由 PM/守门人按流程另立。

---

*交付 · SL-DEV-014 · 2026-11-14 · 策略线开发 · Step 1 诊断（只读）· 不计 R6 · 索引 #171*
