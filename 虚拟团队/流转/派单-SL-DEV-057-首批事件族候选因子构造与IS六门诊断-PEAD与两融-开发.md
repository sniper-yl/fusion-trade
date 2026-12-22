# 派单：SL-DEV-057 · 首批事件族候选因子构造与 IS 六门诊断（PEAD + 两融）· 开发

> **单号**：SL-DEV-057　**索引**：#5042　**台账回合**：AR-124（守门人派发回合）；交付回合 **DEV-103**（取号双查：台账最大 DEV 回合 DEV-102、流转目录无 DEV-103 文件名）
> **派发角色**：守门人（策略线）　**承接角色**：开发（策略线）
> **任务性质**：新派单——因子构造 + IS 六门诊断（**零写库、零 OOS、R3 路径 (b)**）
> **立单时间**：2026-12-22　**优先级**：P0（策略线主线首个真实候选批次）
> **提示词**：见会话正文（场景 B · 派单已落盘）
> **R11**：适用（结论作为送验/淘汰依据），预取 **SL-QA-137（#5043）**

---

## §一 任务边界（执行范围，超出即停手报守门人）

1. **只做两族**：PEAD（A 级，30 日 as-of 中位 **297.5** 票/期）与两融（A 级，中位 **949** 票/期，2020 后 82 期中位 **3,145**）。B/C 族（大宗/涨停/龙虎榜/高管/资金流）**本单不做**。
2. **R3 路径 (b)**：**不跑 `--official`、不碰 OOS、不消耗 R3**；一切结论标注「**未经新样本外验证**」。依据：交付-SL-AR-038 R7 注记 C-2「同段 OOS 不可重置」——#409 已消耗 2026-10-30 段。
3. **universe 一律 `universe_snapshot_pit`**（SL-DE-143 已验收，756,951 行/204 期/`rule_version='research_universe_v1_pit'`）；**禁用 `universe_snapshot`**（生存者偏差 67.7%）。
4. **零写库**：IS 诊断矩阵落盘 `data/sldev057/`（JSON/CSV），**不写 `factor_validation_results`**（F1 未修复、落库不可审计；如后续要写库，由守门人另立写库单）。
5. **不改判据**：`LOCKED_CONFIG`、`gates.yaml`、`validation.py` 判据行（`:393-416`）**只调用、不改动**；`LOCKED_CONFIG_SHA256=4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7` 零动。

## §二 因子定义（逐条写死，只用现有列）

### 2.1 PEAD 族（载体 `stock_pead_factor`：140,165 行 / 4,497 公告日 / 2007-10-30~2026-11-18 / TABLE）

| # | 因子 | 定义 | 前视/降级规则 |
|---|---|---|---|
| P-1 | `pead_sue` | `delta_eps / sigma_delta` | `sigma_delta` 为 NULL 时降级用 `change_pct` 并打 `sigma_fallback=1` 标记；**不得伪造 σ** |
| P-2 | `pead_yoy` | `change_pct`（预告幅度） | 负值保留（预告特性） |
| P-3 | `pead_stage` | `stage`（1=预告 / 2=快报） | 分层诊断（不得混算） |
| P-4 | `pead_chain` | `chain_flag`（yjyg_only/chain_linked/yjkb_only） | 哑变量或 ordinal，口径登记 |

**截面构建规则**：信息到达日 = `announce_date`（**不是** `report_period`）；对每个 `rebalance_date`（universe_snapshot_pit 全 204 期），取 `announce_date ≤ rebalance_date` 且 `rebalance_date − announce_date ≤ 30 天` 的事件；**一期多事件** → 取最新 `announce_date` 一条（若你选 `|SUE|` 最大口径，须在交付件登记二选一及理由）；`announce_date − report_period > 180 天` 的事件标 `late_disclosure=1` 并**单独分组诊断**（不得与 timely 混算）。

### 2.2 两融族（载体 `data/store_sys_margin.db::sys_margin_stock_daily_hist`：6,191,751 行 / 4,019 日 / 4,041 票 / **2010-04-20~2026-11-06**）

| # | 因子 | 定义 | 约束 |
|---|---|---|---|
| M-1 | `rzr_bal_chg` | `Δrzye / rzye_prev` | 自归一，免市值 join |
| M-2 | `rzr_buy` | `rzmre / rzye_prev` | 同上 |
| M-3 | `rq_short` | `Δrqyl`（融券余量变化） | 原始值，正=做空增加 |
| M-4 | `rzr_accel` | `Δ²rzye`（加速度） | 需连续两期，缺期跳过并计数 |
| M-5 | `rzrq_ratio` | `rzrqye / daily_market_cap.circulating_mv`（join on code+trade_date） | 本表无 float_mktcap；join 失败率须统计并登记 |

**约束**：评估窗口**限 2020 年后**（≥2,000 票/日）或按「当期为标的」子集，二选一登记；数据止 **2026-11-06**，不得外推（`rebalance_date > 2026-11-06` 的期数剔除并计数；universe 最后一期 2026-11-20 无两融数据 → 剔除 1 期）。两融库只读 URI（`mode=ro&immutable=1`），**禁全表 count(\*)**，走 `idx_margin_hist_date` / `idx_margin_hist_code`。

## §三 IS 六门诊断矩阵（核心交付）

对 **P-1~P-4、M-1~M-5 共 9 个因子**，在 PIT universe 逐 `rebalance_date` 算截面 rank IC，输出：

| 门 | 指标 | 判据（IS gate1 原值，唯一源 `validation.py:393-416`） |
|---|---|---|
| G1 | `ic_mean` / `rankic_mean` | **双正 ≥ 0.03** |
| G2 | `icir` | **> 0.5** |
| G3 | `t_value` | **\|t\| ≥ 2.0** |
| G4 | `valid_periods` | ≥ 2（实际应数百期，登记实际值） |
| G5 | 换手诊断 | **net ≥ 0 @ 双边千三**（本单自行计算，不依赖落库；落库侧 G5 指标 NULL 属 F1 缺陷，与诊断无关） |
| G6 | `ic_decay` | 1/5/10/20 日 IC 衰减序列 |
| G7 | `corr` | 与既有三因子（`gtja191_171`/`alpha101_040`/`gtja191_144`）截面相关 **\|corr\| < 0.7** |

**收益口径**：forward return 沿用既有 `validation.py` / 截面管线同一口径（**禁第三套复权口径**；如接口需要 target 列，按其既有约定构造，口径写入交付件）。

**分组诊断（必须做）**：①PEAD：`stage`（预告/快报）× `late_disclosure`（timely/迟披露）；②两融：2020 前后两段（池扩张偏差实证）；③全因子：`valid_periods` 分期数密度（哪些期截面票数 < 30 → 标薄截面期）。

**输出判定**：每因子给「通过门数 + G1/G2/G3/G7 明细 + 建议（送验/淘汰/改造）」；**全部结论标注「未经新样本外验证（R3 路径 b）」**。

## §四 红线与硬约束

- 只读 URI 打开 `data/fusiontrader.db` 与 `data/store_sys_margin.db`；**禁写库、禁快照、禁回补**。
- **禁 `--official`**、R3 未消耗、LOCKED_CONFIG 零动。
- `data/` 永不进 git；诊断产出落 `data/sldev057/`（结案按守门人指示同批删或保留）。
- **禁用**：`stock_lianban`（冗余表）、`stock_dzjy_factor` 当日截面（滞后）、`stock_suspend` 历史停牌过滤（仅 1 年）、`stock_meta` 当前 ST 回填历史。
- 一律 `.venv/bin/python`；策略线产物**禁 DS- 前缀**任务编号。
- 代码新文件：`scripts/sldev057_pead_margin_is.py`（可重跑、参数化输出目录）。

## §五 交付

1. **交付件**：`虚拟团队/流转/交付-SL-DEV-057-首批事件族候选因子构造与IS六门诊断-开发.md`
   - 三必答（数据口径声明 / 指标来源声明 / 未成交记录）+ 遗留风险
   - 逐因子定义实现口径（含 P-1 二选一、M-5 join 失败率、剔除期数）
   - 9 因子 × 六门诊断矩阵（含分组诊断）+ 判定建议
   - 代码清单 + 复跑命令
2. **诊断产出**：`data/sldev057/*.json`（不进 git）
3. **patch**：新文件 patch（`git diff --no-index /dev/null scripts/sldev057_pead_margin_is.py` 或 new-file patch）+ MD5，同批导出 `虚拟团队/流转/`
4. **台账回合**：交付取 **DEV-103**（取号双查：台账头 `## 回合 DEV-103` + 流转目录文件名）
5. **R11**：交付后守门人放行 **SL-QA-137（#5043）** 独立复核（IS 矩阵重算抽样 + 口径逐条 + 零写库）

## §六 取号

- **索引**：#5042（SL-DEV-057，策略线任务表 5001–9999）
- **R11 预取**：SL-QA-137（#5043）

---
*策略线守门人 · 2026-12-22 · AR-124 · SL-DEV-057（首批事件族候选因子构造与 IS 六门诊断，P0，R3 路径 b）*