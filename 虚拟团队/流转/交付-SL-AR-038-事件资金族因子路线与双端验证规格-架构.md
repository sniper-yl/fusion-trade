# 交付：SL-AR-038 · 事件/资金族因子路线与双端验证规格 · 架构

> **单号**：SL-AR-038　**索引**：#5036　**台账**：AR-115（取号双查：台账最大回合 AR-114，流转目录无 AR-115 文件名）
> **承接角色**：架构（会话 sess_b78d7ac2）　**派发角色**：守门人（策略线）　**交付**：2026-12-22
> **性质**：策略研究方向规格 + 验证口径裁定（**不写库、不改判据、不构造因子、不消耗 R3**）
> **R11**：适用（含口径裁定与验证规格），预取 **SL-QA-134（#5038）**
> **依据**：《策略线推进计划-v2-20261222-守门人.md》§四/§五；SL-AR-034 §5.1（双端口径，不得引入第三套）；索引 #409（OOS 三因子全拒）

---

## §〇 实测基线（本人只读复跑，不采信任何转述数字）

**方法**：`sqlite3` `mode=ro&immutable=1` 只读 URI；主库 `data/fusiontrader.db`（4.62 GB）+ `data/store_sys_margin.db`（1.31 GB，两融分库）+ `data/store_sys_realtime.db`（21.8 GB，本次未取到可用事件族）；跨库用 `ATTACH ... AS fm` 只读联查。**零写库、零执行、R3 未消耗**。

**统一对齐口径**：以 `universe_snapshot.rebalance_date` 为评估日（204 期，2010-01-29 ~ **2026-11-20**，rule_version 仅 `cs_mv_30e_200e_hs_v1`），「有效票数」= 该评估日 universe 成分中与该族数据同日（或 as-of 窗口内）有记录的票数。

| 实测项 | 值 |
|---|---|
| `universe_snapshot` | 1,129,188 行 / 204 期 / 2010-01-29~2026-11-20 / rule_version 单一 `cs_mv_30e_200e_hs_v1` |
| universe 逐期家数 | 2010~2026-10-30 恒为 **5,563**；2026-11-13、11-20 降为 **2,731**（11-20 是 10-30 的真子集，仅少 2,832 只） |
| **生存者偏差实测** | 2010-01-29 期 5,563 只中，**3,764 只（67.7%）IPO 日期晚于 2010-02-01** → universe 是「当前票表回填历史」，**非 point-in-time** |
| `stock_daily` 前沿 | 2026-12-21（4,120 个交易日） |
| `stock_meta` | 5,563 只；`status` 0=338 / 1=5,224 / NULL=1；`is_st` 0=5,368 / 1=195；`ipo_date` 1990-12-10~2026-11-03 |
| `stock_suspend` | 575 行 / 193 日 / 470 票 / **仅 2025-12-04~2026-12-04** / `suspend_type` 全 NULL |
| `stock_unlock` | 2,013 行 / 358 日 / 1,328 票 / 2025-12-04~**2027-06-04** / **559 行晚于 2026-12-22（未来日期）** |

> **口径结论（先立此条，后文全部引用）**：`research_universe_v1` **不是独立表**，是 11-13 定版的规则名，物理载体即 `universe_snapshot`（`rule_version='cs_mv_30e_200e_hs_v1'`）。该 universe **不是 point-in-time**，直接拿它做历史截面评估会引入 67.7% 的生存者偏差——这是本单 §三 的第一条硬边界。

---

## §一 七族逐族可计算定义（含本人实测样本量）

> 每族给：数据载体 → 可计算因子定义（只用现有列，不造新数据）→ 实测样本 → 可计算性分级（**A** 可进 gate1 / **B** 仅事件型或需改造 / **C** 不可进 gate1）→ 前视要点。

### 1.1 大宗折价率族

| 项 | 内容 |
|---|---|
| 载体 | `stock_dzjy_detail`（220,822 行 / 4,116 日 / 4,828 票 / 2010-01-04~2026-12-18）；`stock_dzjy_factor`（219,576 行，**止于 2026-12-04，比 detail 滞后 14 天**） |
| 可用列 | `premium_rate`（折价率，负=折价）、`deal_price`、`deal_volume`、`deal_amount`、`amount_to_mv`、`buyer_dept`/`seller_dept`、`pct_chg`、`close` |
| 因子定义 | ① `dzjy_disc_w = Σ(deal_amount×premium_rate)/Σ deal_amount`（成交额加权折价率）② `dzjy_ratio = amount_to_mv`（供应商口径「成交额/市值」，**本表无 float_mktcap，不得自造分母**）③ `dzjy_cnt`（当日笔数）④ `dzjy_buy_net = Σ(buyer_dept 侧 − seller_dept 侧)`（席位方向，需部门映射） |
| 实测分布 | `premium_rate` 中位 **−0.0503**、75.9% 为负（折价）；`deal_amount` 无空值 |
| 实测样本 | 与 universe 同日对齐：**204 期**，每期票数 min/med/max = **2 / 32 / 74** |
| 分级 | **B**（中位 32 票，横截面 rank IC 稳定性不足；适合事件型/组合型，或按「有成交票」子集评估） |
| 前视 | `trade_date` 为成交日，收盘后可见；`as_of` 须 ≤ 使用日；`stock_dzjy_factor` 滞后 14 天，**不得用它做当日截面** |

### 1.2 涨停结构族

| 项 | 内容 |
|---|---|
| 载体 | `stock_limit_up`（231,522 行 / 4,118 日 / 5,358 票 / **2010-01-05**~2026-12-21）；`stock_lianban`（**231,522 行，与 limit_up 逐 (code,date) 完全同集，0/0 差异 → 冗余表**）；`stock_zhaaban`（74,573 行） |
| 可用列 | `board`（主板 189,105 / 创业板 39,965 / 科创板 2,452）、`is_st`（25,396 行 ST）、`pct_chg`、`limit_pct`、`prev_close`、`close`、`lianban` |
| 因子定义 | ① `zt_first = count(lianban=1)` ② `zt_height = max(lianban)`（连板高度）③ `zt_rate = 涨停数 / 可交易票数` ④ `zhaaban_rate = 炸板数 / 涨停数` ⑤ `zt_strength = pct_chg / limit_pct`（封板强度）⑥ 按 `board` 分层（主板/创业板/科创板） |
| 实测样本 | 与 universe 同日对齐：**204 期**，每期票数 min/med/max = **1 / 42 / 913** |
| 分级 | **B**（中位 42 票；`zt_rate`/`zhaaban_rate` 是市场级量、可做时序，但个股横截面 IC 薄） |
| 前视 | `stock_limit_up` 是当日收盘后产物（含 `close`），**只能用于 T 日收盘后决策、T+1 执行**；`is_st` 是当日态，不能当历史 ST 用 |

### 1.3 龙虎榜族

| 项 | 内容 |
|---|---|
| 载体 | `stock_lhb_detail`（259,065 行 / 5,150 日 / 2005-01-19~2026-12-18）；辅助表 `stock_lhb_seat`（9,418 行 / **仅 2026-11-11~12-01，15 日**）、`stock_lhb_hm_map`（127 行 / 单日 11-19）、`stock_lhb_inst_portrait_daily`（38 行 / 单日 11-11）、`stock_lhb_seat_label_dict`（318 行 / 单日 11-19）、`stock_lhb_seat_alias`（**0 行**） |
| 可用列 | `net_buy_amt`、`buy_amt`、`sell_amt`、`lhb_amt`、`market_amt`、`net_buy_ratio`、`lhb_amt_ratio`、`turnover_rate`、`float_mktcap`、`reason`（交易所上榜原因，如「日涨幅偏离值达7%」） |
| 因子定义 | ① `lhb_net = net_buy_amt / float_mktcap` ② `lhb_ratio = net_buy_ratio` ③ `lhb_freq_30d`（30 日内上榜次数）④ `lhb_amt_share = lhb_amt / market_amt` |
| 实测样本 | 与 universe 同日对齐：**204 期**，每期票数 min/med/max = **16 / 49 / 119** |
| 分级 | **B**（中位 49 票，边缘；**席位/游资/机构维度只有 1 个月，不可历史验证**——只能等补数后再立） |
| 前视 | `trade_date` 为上榜日，收盘后可见；`reason` 是当日分类，不含未来信息 |

### 1.4 高管持股族（**纠正命名：不是「股东户数」**）

| 项 | 内容 |
|---|---|
| 载体 | `stock_gdhq_change`（71,472 行 / 4,594 日 / 2,014 票 / 2005-05-15~2026-12-04）；`stock_gdhq_factor`（71,212 行，止于 12-04） |
| 可用列 | `person_name`、`position`、`shares_before`、`change_shares`、`avg_price`、`shares_after`、`change_reason`、**`change_date`（变动日）**、**`filing_date`（披露日）**；`direction`/`strength_ratio`/`strength_amount` 在 `stock_gdhq_factor`（同键可 join） |
| 因子定义 | ① `gdhq_net = Σ(change_shares × avg_price)`（增减持金额，正=增持）② `gdhq_dir = sign(Σ change_shares)` ③ `gdhq_cnt`（披露事件数）④ `gdhq_strength = strength_ratio`（取自 `stock_gdhq_factor`） |
| 实测样本 | 与 universe 同日对齐（按 `change_date`）：**188 期**，每期票数 min/med/max = **1 / 8 / 44** |
| 分级 | **C**（中位 8 票，**不可做横截面 gate1**；只能做事件研究/组合事件窗） |
| 前视 | **必须用 `filing_date`（披露日）做 as-of，不得用 `change_date`**——变动日与披露日可差数周，用 `change_date` 即前视 |

### 1.5 PEAD 族

| 项 | 内容 |
|---|---|
| 载体 | `stock_pead_factor`（140,165 行 / 4,497 公告日 / 5,654 票 / 2007-10-30~2026-11-18）；源表 `stock_yjkb_report`（34,916 行，2010-04-07~11-06）、`stock_yjyg_report`（105,259 行，2007-10~12-16） |
| 可用列 | `report_period`（YYYYMMDD）、`announce_date`、`stage`（1=预告 105,253 / 2=快报 34,912）、`sue_value`、`eps_actual`、`eps_expected`、`delta_eps`、`sigma_delta`、`forecast_type`、`change_pct`、`chain_flag`（`yjyg_only` 84,846 / `chain_linked` 40,571 / `yjkb_only` 14,748） |
| 因子定义 | ① `pead_sue = delta_eps / sigma_delta`（标准化惊喜，σ 为空时降级用 `change_pct`）② `pead_chain = chain_flag`（预告→快报→报表链条一致性）③ `pead_yoy = change_pct`（预告幅度）④ `pead_stage`（信息层级） |
| 实测样本 | 同日对齐：187 期，中位 **12** 票（太薄）；**30 日 as-of 窗口**（`announce_date ≤ rebalance_date` 且 ≤30 天）：**204 期，中位 297.5 票** |
| 公告滞后实测 | `announce_date − report_period`（可解析 140,165 行）：负值 **31,139 行（22.2%，预告特性，合法）**；0–30 天 **69,053**（49.3%）；31–90 天 **12,174**（8.7%）；91–180 天 **3,063**（2.2%）；**>180 天 24,736 行（17.7%）** |
| 分级 | **A**（30 日 as-of 后中位 298 票/期，是唯一「宽样本 + 事件驱动」双达标的族） |
| 前视 | ① 信息到达日 = `announce_date`，**不是 `report_period`**；② 负滞后是预告（`stage=1`）的正常形态，不得剔除；③ `>180 天` 的公告须标注「迟披露」，不得与 timely 公告混算；④ `sigma_delta` 为空的行不得伪造 σ |

### 1.6 两融族

| 项 | 内容 |
|---|---|
| 载体 | **`data/store_sys_margin.db::sys_margin_stock_daily_hist`**（6,191,751 行 / 4,019 日 / 4,041 票 / **2010-04-20~2026-11-06**）；`sys_margin_stock_daily`（10,595 行 / 仅 2026-11-05~11-11）；`sys_margin_stock_pool_daily`（10,595 行 / 同 5 日）；`sys_margin_market_daily`（10 行） |
| 可用列 | `rzye`（融资余额）、`rzmre`（融资买入额）、`rqyl`（融券余量）、`rqye`（融券余额）、`rzrqye`（两融余额）、`source_tag`、`level_tag`、`validation` |
| 因子定义 | ① `rzr_bal_chg = Δrzye / rzye_prev`（自归一，免市值 join）② `rzr_buy = rzmre / rzye_prev` ③ `rq_short = Δrqyl`（融券做空变化）④ `rzr_accel = Δ²rzye`（加速度）⑤ `rzrq_ratio = rzrqye / daily_market_cap.circulating_mv`（join `daily_market_cap` on code+trade_date；**本表无 float_mktcap**） |
| 实测样本 | 与 universe 同日对齐：**199 期，中位 949 票**；2020 年后 **82 期，中位 3,145 票** |
| 标的池扩张 | 逐年覆盖票数：2010=96 → 2012=288 → 2014=932 → 2018=976 → 2020=2,036 → 2022=3,133 → 2024=3,459 → 2026=3,606 |
| 分级 | **A**（样本最强；但**标的池扩张偏差**：2010 年只有 96 只，早期截面不可比 → 评估须限定 2020 年后或按「当期为标的」子集） |
| 前视 | `trade_date` 为交易日，两融数据 T 日收盘后披露；**数据止于 2026-11-06，落后 `stock_daily` 前沿 6 周**，不得外推 |

### 1.7 资金流族

| 项 | 内容 |
|---|---|
| 载体 | `stock_l4_fund_flow_eastmoney`（303,215 行 / 154 日 / 5,303 票 / **2026-05-11~2026-12-21**） |
| 可用列 | `main_net_inflow`、`main_net_inflow_pct`、`super_large_net_inflow`、`large_net_inflow`、`medium_net_inflow`、`small_net_inflow`（及各自 pct）、`close`、`pct_chg`、`vendor` |
| 因子定义 | ① `mf_main = main_net_inflow / daily_market_cap.circulating_mv`（join on code+trade_date；**本表无 float_mktcap**）② `mf_super = super_large_net_inflow / circulating_mv` ③ `mf_main_pct`（供应商口径占比，可直接用）④ `mf_divergence = mf_main_pct − mf_super_pct` |
| 实测样本 | 与 universe 同日对齐：**仅 8 期**，中位 1,385 票 |
| 覆盖断层 | 2026-05~10 每月仅 **1,386~1,390 票/日**；2026-11 突增至 **5,224**、12 月 **5,303** → **11 月存在覆盖断层**（供应商/口径变更），跨断层不可比 |
| 分级 | **C**（8 期无法做 gate1；且断层未解释前不得跨段拼接） |
| 前视 | `trade_date` 为交易日；`vendor`/`as_of` 须记录，防止混用不同供应商口径 |

### 1.8 七族汇总（可计算性分级）

| 族 | 载体 | 行数 | 日期范围 | universe 期数 | 每期票数中位 | 分级 | 结论 |
|---|---|---|---|---|---|---|---|
| 大宗折价 | `stock_dzjy_detail` | 220,822 | 2010-01-04~12-18 | 204 | 32 | **B** | 薄，事件/组合型 |
| 涨停结构 | `stock_limit_up`(+`stock_zhaaban`) | 231,522 / 74,573 | 2010-05~12-21 | 204 | 42 | **B** | 薄，市场级量可用 |
| 龙虎榜 | `stock_lhb_detail` | 259,065 | 2005-01-19~12-18 | 204 | 49 | **B** | 边缘；席位维度仅 1 月 |
| 高管持股 | `stock_gdhq_change` | 71,472 | 2005-05-15~12-04 | 188 | 8 | **C** | 不可横截面 |
| PEAD | `stock_pead_factor` | 140,165 | 2007-10-30~11-18 | 204（30日 as-of） | **298** | **A** | 唯一宽样本事件族 |
| 两融 | `store_sys_margin.db::…_hist` | 6,191,751 | 2010-04-20~11-06 | 199 | **949**（2020后 3,145） | **A** | 样本最强，注意标的池扩张 |
| 资金流 | `stock_l4_fund_flow_eastmoney` | 303,215 | 2026-05-11~12-21 | **8** | 1,385 | **C** | 期数不足 + 11 月断层 |

**路线结论（供守门人编排）**：**首批只推 PEAD 与两融两族进 gate1**（A 级）；大宗/涨停/龙虎榜作为 B 级「事件型/市场级」并行探索，但**不得占用 R3**（见 §四）；高管持股与资金流在补数/改造前不立因子单。

---

## §二 双端验证规格（IS gate1 ↔ OOS 六门聚合）

### 2.1 两端口径（唯一源，不新增第三套）

| 端 | 唯一源 | 六门（G1~G7） |
|---|---|---|
| **IS gate1** | `src/factors/validation.py::validate_factor_cross_sectional`（:393-416） | G1 `ic_mean≥0.03 且 rankic_mean≥0.03`；G2 `icir>0.5`；G3 `|t|≥2.0`；G4 `valid_periods≥2`；G5 `turnover_ok`（net≥0，双边千三）；G6 `ic_decay`（`_cross_section_ic_decay`）；G7 `corr_ok`（|corr|<0.7，单因子空过） |
| **OOS 六门聚合** | #409 `LOCKED_CONFIG`（`data/sl-ar006/run_sl_ar006_oos_full_r.py:75-84`） | G1 `|IC|≥0.03`；G2 `ICIR≥0.5`；G3 `|t|≥2.0`；G4 `min_valid_periods=2`；G5 `cost_bps_per_side=3.0`；`fdr_alpha=0.05`（Bonferroni/FDR 多重检验） |

### 2.2 对应关系（逐门映射，禁止错位）

| 门 | IS gate1（validation.py） | OOS 聚合（#409） | 一致性裁定 |
|---|---|---|---|
| G1 | IC 与 RankIC 双 ≥0.03 | \|IC\|≥0.03 | **同阈值、不同符号口径**：IS 用「双正」，OOS 用「绝对值」→ 新族须同时满足两者才可宣称「双端过」 |
| G2 | ICIR > 0.5 | ICIR ≥ 0.5 | 边界差（> vs ≥）→ 以 **≥0.5** 为共同下限，IS 端仍按代码 `>0.5` 执行（不改代码） |
| G3 | \|t\|≥2.0 | \|t\|≥2.0 | 一致 |
| G4 | valid_periods≥2 | min_valid_periods=2 | 一致 |
| G5 | turnover net≥0（双边千三） | cost 3bps/side | **同口径**（3bps=千三双边）；IS 端 `turnover_ok` 为 `None` 时 `passed=None` |
| G6 | IC 衰减（`_cross_section_ic_decay`） | 未单列（#409 聚合不含 G6） | **OOS 端无 G6** → 新族在 OOS 端只按 G1~G5 + FDR 判；G6 仅 IS 端诊断 |
| G7 | 因子相关性 <0.7 | 未单列 | 同上；G7 属组合层（G-3），不属单因子 OOS |

> **裁定**：新族的「双端过」= **IS gate1 六门全过（G1~G7，G6/G7 为诊断/组合项）** 且 **OOS 聚合 G1~G5 + FDR 全过**。G6/G7 在 OOS 端不设门，避免把组合层判据塞进单因子判定（与 SL-AR-034 §5.1「OOS 效力域是策略层」一致）。

### 2.3 新族最小样本门槛（本单新增，供立项把关）

| 门槛 | 值 | 理由 |
|---|---|---|
| 每期有效票数 | **≥ 50**（横截面 rank IC 稳定性经验下限） | 实测中位：PEAD 298 / 两融 949（达标）；大宗 32 / 涨停 42 / 龙虎榜 49（**不达标**）；高管 8（远不达标） |
| 评估期数 | **≥ 60**（ICIR/t 判别力下限） | 实测：PEAD 204 / 两融 199（达标）；资金流 8（不达标） |
| 覆盖连续性 | 不得跨「覆盖断层」拼接 | 资金流 2026-11 断层（1,386→5,224）实测 |
| 数据可审计 | gates 的 G5/G6 须有同源指标列（F1 修复后） | SL-AR-037 F1：`_persist` 丢指标，650 行覆盖 0/0/0 |

> **直接后果**：按本门槛，**只有 PEAD 与两融可进首批 gate1**；大宗/涨停/龙虎榜虽 204 期但每期票数不足 50，只能做「事件型/市场级」探索（不占 R3）；高管持股与资金流不达标。

### 2.4 与 SL-AR-034 §5.1 的一致性声明

- 因子转正只看 **IS gate1 六门**（SL-AR-034 方案甲）；OOS 判定不设单因子转正硬闸，效力域是策略层。
- 本规格**未引入第三套口径**：所有阈值逐字引用 `validation.py` 与 `LOCKED_CONFIG`，未新设任何数值。
- 新族的 `holding_period` 绑定规则沿用 AR-064 §1.3（一因子绑定唯一口径），本单不新绑。

---

## §三 前视与边界防护

| # | 风险 | 实测证据 | 防护规则（可执行） |
|---|---|---|---|
| **P1** | **`stock_unlock` 含未来日期** | 2,013 行中 **559 行 `trade_date > 2026-12-22`**，最晚 **2027-06-04**（2 行） | 任何解禁因子必须 `trade_date ≤ rebalance_date`；未来日期行**只作「已知排期」不得作「已发生事件」**；评估时按 as-of 截断 |
| **P2** | **PEAD 公告时点** | 负滞后 31,139 行（22.2%，预告特性）；>180 天 24,736 行（17.7%） | 信息到达日 = `announce_date`；负滞后（`stage=1` 预告）保留；`>180 天` 标「迟披露」单独分组；`sigma_delta` 空值不得伪造 |
| **P3** | **停牌/ST** | `stock_suspend` 仅 575 行 / 193 日 / **仅 2025-12-04~2026-12-04**，`suspend_type` 全 NULL；`stock_meta.is_st` 仅当前态 195 只；`stock_limit_up.is_st` 25,396 行（当日态） | 历史停牌**不可用 `stock_suspend` 过滤**（只有 1 年）→ 用「`stock_daily` 当日无记录」判定不可交易；ST 用**当日态**（`stock_limit_up.is_st` 或 `stock_meta` 快照），不得用当前 ST 回填历史 |
| **P4** | **`research_universe_v1` 生存者偏差** | 2010-01-29 期 5,563 只中 **3,764 只（67.7%）IPO 晚于 2010-02-01**；11-20 期是 10-30 期的真子集（少 2,832 只） | universe **不是 point-in-time**：任何历史截面评估须加「`ipo_date ≤ rebalance_date`」过滤（或重建 PIT universe）；11-13/11-20 的 2,731 只是子集，**不得与 10-30 的 5,563 混算** |
| **P5** | **资金流 11 月覆盖断层** | 2026-05~10 每月 1,386~1,390 票/日；11 月 5,224；12 月 5,303 | 跨 2026-11 不得拼接；断层原因（供应商/口径变更）须先查明并登记，否则该族不得立单 |
| **P6** | **两融标的池扩张偏差** | 2010=96 票 → 2020=2,036 → 2026=3,606 | 评估限定 **2020 年后**（≥2,000 票）或按「当期为标的」子集；早期 96 票截面不可比 |
| **P7** | **大宗 factor 表滞后** | `stock_dzjy_factor` 止 2026-12-04，`stock_dzjy_detail` 止 12-18（差 14 天） | 当日截面**只用 `stock_dzjy_detail`**；`stock_dzjy_factor` 仅作历史复核 |
| **P8** | **`stock_lianban` 冗余** | 与 `stock_limit_up` 逐 (code,date) 同集（0/0 差异） | 只用 `stock_limit_up`；`stock_lianban` 不再作为独立数据源 |
| **P9** | **F1 未修复前 gates 不可审计** | SL-AR-037：`_persist` 写死 NULL，650 行 G5/G6 指标覆盖 0/0/0 | 新族若走截面路径，**F1 修复前不得消耗 R3**（否则判定不可审计） |

---

## §四 R3 判定权适用裁定

### 4.1 新因子是否新客体？——**是**

- R3 原文：「阶段3 样本外数据**只使用一次，用完即废**」「再优化须满足 (a) 新样本外段未参与开发 或 (b) 无新段时仅以样本内+多重检验校正出具结论并标注『未经新样本外验证』」。
- **裁定**：**每个新因子（含新族新因子）都是新客体**，可独立消耗一次 OOS 判定权；但必须满足 (a) 或 (b)——若其评估段已参与开发，只能走 (b) 并标注「未经新样本外验证」。
- **禁止**：把同一因子换参数/换持有期后当作「同一客体」重复消耗 R3。

### 4.2 改参数是否算新客体？——**是**

- R3 迭代轮数定义原文：「同一 `strategy_id` 下，预注册登记之后，**参数、因子、选股条件、交易规则中任一发生变更，记为 1 轮**」。
- **裁定**：改参数 = 新客体（记 1 轮），须**重新预注册**；不得用旧预注册覆盖新参数。
- 边界：仅「代码重构/性能优化/注释」不算参数变更（不改因子值、不改判据）。

### 4.3 首批消耗顺序（按「证据链完整度」而非「因子数量」）

| 序 | 对象 | 理由 | 前置 |
|---|---|---|---|
| 1 | **PEAD 族**（`pead_sue` / `pead_chain`） | A 级、30 日 as-of 中位 298 票、事件驱动清晰、公告时点可截断 | P2 规则落地 + F1 修复 |
| 2 | **两融族**（`rzr_bal_chg` / `rzr_buy`） | A 级、中位 949 票（2020 后 3,145） | P6 限定 2020 后 + 数据止于 11-06 须标注 |
| 3 | 大宗/涨停/龙虎榜（B 级） | 事件型/市场级探索，**不占 R3** | 仅出 IS 诊断结论，标注「未经新样本外验证」 |
| 4 | 高管持股/资金流（C 级） | 样本不足 | **不立因子单**，先补数/改造 |

**不得消耗 R3 的情形**（硬约束）：
1. F1 未修复 → 截面路径 gates 不可审计；
2. 因子评估段已参与开发且未走 (b) 标注；
3. 参数/持有期变更未重新预注册；
4. 数据覆盖断层未查明（如资金流 11 月断层）。

### 4.4 与 #409 的关系

- #409 的 R3 **已消耗**（2026-12-19，三因子全拒），该次判定**只覆盖 171@h5 / 040@h20 / 144@h20 三个客体**，不覆盖新族。
- 新族消耗 R3 须**重新发起 `--official`**（由守门人拍板、架构执行），**不得复用 #409 的 scorecard**。

---

## §五 观察项（超本单 §一~§四 范围，交守门人归口）

| # | 观察项 | 实证 | 建议 |
|---|---|---|---|
| **O-1** | **universe 生存者偏差 67.7%**（2010 期含 3,764 只 2010 后 IPO） | §〇 实测 | **P0 级**：任何历史截面结论在 PIT universe 重建前都不可信；建议立「PIT universe 重建」单（系统线数据工程） |
| **O-2** | `stock_lianban` 与 `stock_limit_up` 完全重复（0/0 差异） | §1.2 | 描述层：标注冗余，避免双源 |
| **O-3** | `stock_lhb_seat_alias` 0 行、席位/游资/机构仅 1 个月 | §1.3 | 龙虎榜席位维度在补数前不立单 |
| **O-4** | 资金流 2026-11 覆盖断层（1,386→5,224） | §1.7 | 先查供应商/口径变更，再定是否立单 |
| **O-5** | `stock_dzjy_factor` 滞后 14 天 | §1.1 | 当日截面只用 detail |
| **O-6** | `stock_suspend` 仅 1 年且 `suspend_type` 全 NULL | §三 P3 | 停牌过滤改用「`stock_daily` 无记录」判定 |
| **O-7** | **补充指令在途**：AR-114 已发《补充指令-SL-AR-037-O4写后校验实库可达性与601行归属-架构.md》，要求架构自跑 E1–E5 并给可执行 SQL | 台账 AR-114 | 与本单独立；建议用户点名后单独执行（本单未处理） |

---

## §六 边界声明（零越权）

- **只读取证**：全程 `mode=ro&immutable=1` + `ATTACH ... AS fm` 只读联查 + `git`/`grep`/`sed`；**0 次写库**（`data/fusiontrader.db` mtime 未变）。
- **未构造/计算任何因子数值**（§一 只给定义与样本量，不给因子值）；**未改判据/门槛**（所有阈值逐字引用 `validation.py` 与 `LOCKED_CONFIG`）；**未触碰 `LOCKED_CONFIG_SHA256`（`4e6e6c93…`）**；**未跑 `--official`、未消耗 R3**。
- **未改索引状态 / 未派单 / 未写复核报告 / 未判 gate**（守门人 + 测试质量权责）；**不提交 git**（结案由守门人）。
- **策略线产物无系统线前缀编号**（本件全文未出现该前缀）。

---

## §七 回执

| 字段 | 值 |
|---|---|
| 产出会话 | 架构（本会话 sess_b78d7ac2） |
| 台账编号 | **AR-115**（台账最大 AR-114 +1；流转目录无同名文件） |
| 交付件 | 本文件 |
| §一 | 七族逐族定义 + 本人只读实测样本量（§1.1~1.8） |
| §二 | 双端验证规格（IS gate1 ↔ OOS 六门聚合，逐门映射 + 最小样本门槛 + 与 SL-AR-034 §5.1 一致性声明） |
| §三 | 前视与边界防护 P1~P9（含 `stock_unlock` 未来日期 559 行、PEAD 公告时点、停牌/ST、`research_universe_v1` 生存者偏差 67.7%） |
| §四 | R3 判定权裁定（新因子=新客体、改参数=新客体、首批顺序 PEAD→两融→B 级探索→C 级不立） |
| 观察项 | O-1 生存者偏差（P0）/ O-2~O-6 数据质量 / O-7 补充指令在途 |
| R3 | 未消耗（本单零写库、零执行） |
| 下一步 | 索引 #5036 由守门人推「待复核」→ **SL-QA-134**（#5038）独立复核 → gate → 结案 |

*架构（本会话 sess_b78d7ac2）· 2026-12-22 · AR-115 · 状态只认索引受控六词 · 不提交 git（结案由守门人）*
