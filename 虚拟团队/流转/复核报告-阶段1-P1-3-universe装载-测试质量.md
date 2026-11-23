# 【复核报告】阶段 1 P1-3 universe 装载 · 测试/质量独立复核

> 测试/质量（兼 QA）→ 项目经理（兼产品 · 兼架构）　日期：2026-11-04 20:18
> 依据：`派单-阶段1-P1-3-universe装载-测试质量复核.md`（2026-11-04 14:35）、`交付-P1-3-universe装载-数据工程.md`、`审核-阶段1-P1-3-universe装载-PM.md`、`架构决策-P1-3-universe口径.md`、`FusionTrader产品设计规范V2.1.md` 3.1.1（行 190–198）。
> 格式依据：`复核报告-S4-独立复核补做-测试质量.md`。
>
> **独立性声明（R11 必填）**：本报告由测试/质量会话**独立产出**，不采信数据工程交付自述、不采信 PM 审核结论、不重复 PM 已做的 8 项验收；所有数字均由复核方用 SQL 查询、代码审查、脚本只读复跑、临时库副本探针亲自取得。
> **时序校验**：派单 14:35 → 本报告 20:18，满足「报告晚于派单」。
> **全程未修改任何代码或生产数据**；决定性探针使用 `data/fusiontrader.db` 的临时库副本，探针后已核对生产库计数与基线完全一致（`universe_snapshot=133,512`、`included=1` 为 67,625、`stock_meta status='0'` 为 338）。

---

## 零、人话版结论

**这批数据本身装得干净、数字真实，但暂不能放行收口。**

理由是两件事：

1. **代码里有一处「拿今天的状态去判过去的名单」**。`universe` 快照生成时，用股票**当前**是否已退市（`stock_meta.status='0'`）去判断它在 2024 年就该不该被剔除，实测有 **654 行**判定用了未来信息。好消息是我做了决定性探针：把这处改对后重跑，**最终入选名单 67,625 行一个都没变**——它只影响「剔除原因」这个标签，不影响选出来的股票。所以返修很轻（改 1 行 + 重跑快照 + 重交证据），但按本单派单的通过标准（「未读取任何 reb 之后的数据」）和 R2 前视死线，这一项判 **FAIL**，必须打回修掉，不能留着。
2. **下游三个模块还没接上这批数据**。因子校验、选股、回测目前都还在用最早那 2 只测试票，代码里对 `universe_snapshot` **零引用**。这不是数据工程的错（接下游是另一个开发单），但它意味着「universe 装齐了」≠「gate1 可以重跑」。架构裁定明确写了「接入前须由测试/质量独立核对三方读同一表并出证据，未完成不得接入」，所以必须把这条登记为 **gate1 重跑的阻断前置**，否则守门人容易误判前置已满足。

**R-2（流动性排名基准）我认同 PM 的裁决方向**（按全市场排），但对其「更宽松 = 更保守」的理由有不同意见，详见第二节；不推翻裁决，建议写成口径注记。

---

## 一、必复核项逐条结果

### 2.1 R1 造数（7 项）— 全 PASS

| # | 检查项 | 派单标准 | 独立实测 | 判定 |
|---|---|---|---|---|
| 1 | `stock_daily` OHLCV / `amount` IS NULL | 0 | **0**（总行 2,490,328） | ✅ PASS |
| 2 | `filled=1` 行数 | 0 | **0**；附加查 `filled_span>0` 亦为 **0** | ✅ PASS |
| 3 | `daily_market_cap.circulating_mv` IS NULL | 0 | **0**（无值不落行） | ✅ PASS |
| 4 | 52 只 `NO_SHARE_HISTORY` 未用当前值倒推 | 0 行 | 该 52 只在 `daily_market_cap` 落 **0 行**，而在 `stock_daily` 有 **12,039 行** → 有行情无市值，确实不落行，未倒推 | ✅ PASS |
| 5 | `stock_meta.ipo_date` IS NULL | 1 | **1**（`sh.688827`）；`status` NULL 亦为 1 | ✅ PASS |
| 6 | `adj_factor` 99.96% NULL | 966 行有值 | 非 NULL **966**、NULL **2,489,362**（99.96%） | ✅ PASS |
| 7 | `stock_st_history` 覆盖 | 5,275 只 / 2,496,693 行 | **5,275 只 / 2,496,693 行** | ✅ PASS |

**R1 结论**：无填充、无插值、无倒推；缺失以 NULL / 不落行表达。守住。

### 2.2 R4/R5 口径单点（5 项）— 4 PASS + 1 条件项

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | `stage_market_cap` 函数体内无 `adj_factor`/`apply_hfq`/`adjust`/复权 | 精确提取 L516–561 共 46 行：`adj_factor=0`、`apply_hfq=0`、`adjust=0`、`复权=1`（仅 L518 docstring「本函数不使用任何复权因子/复权函数」，属派单允许的声明豁免） | ✅ PASS |
| 2 | 全模块 `apply_hfq` 零命中 | `grep -c apply_hfq src/data/universe_etl.py` = **0** | ✅ PASS |
| 3 | `circulating_mv` 输入价格 = `stock_daily.close`（原始价） | L523 `SELECT code, trade_date, close FROM stock_daily`；L549 `mv = cs * close`；无任何其他价格来源 | ✅ PASS |
| 4 | 复权唯一定义于 `adjust.py` | 全 `src/` 仅 `src/data/adjust.py:6` 定义；仅 `src/factors/pipeline.py`、`src/trades/logger.py` import/调用（其余命中均为注释文字） | ✅ PASS |
| 5 | `universe_snapshot` 为三方唯一消费点（R5） | **「无各自写筛选逻辑」成立**（`src/factors/`、`src/selection/`、`src/backtest/` 均未写市值/ST/流动性筛选）；但**「三方只读 universe_snapshot」不成立**：三个目录对 `universe_snapshot` 全部 `grep` exit=1 零引用，`src/data/universe_store.py` 也只提供 `upsert_universe_snapshot`，无读取接口。因子准入 CLI 默认 `--codes ["sh.600000","sz.000001"]`、选股 `run()` 默认同 2 只 | ⚠️ **条件项**（见 §四 B-2） |

> 说明：PM 审核 §五 写「R5：universe_snapshot 为三方唯一消费点」，是**设计契约**，不是当前代码事实。本单为数据装载，装载侧口径单点（1–4 项）确实守住；三方接入属后续开发单，登记为 gate1 准入前置，不判数据工程返修。

### 2.3 股票池正确性（5 项）— 全 PASS

独立复跑 `scripts/crosscheck_universe_pool.py`（Baostock 时点接口成功返回，只读）：

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | distinct code vs 时点列表 ±2% | 5,275 / 5,223 = **101.00%（+1.00%）PASS**；恒等式 5,563 = 5,223 + 52 + 288 成立 | ✅ PASS |
| 2 | 时点列表有而库内无（零遗漏） | **0** | ✅ PASS |
| 3 | 库有而全历史列表无（无非股票混入） | 用 `data/.a_list_cache.txt`（5,563）独立集合差：**0** | ✅ PASS |
| 4 | 20 只抽样核验为股票非基金 | 抽样 20 只全部匹配 `sh.6xxxxx` / `sz.00xxxx` / `sz.30xxxx`；`stock_meta` 有中文名（浦发银行/白云机场/东风股份…），`exchange=sh`，`status=1` | ✅ PASS |
| 5 | 北交所未混入 | `universe_snapshot` 与 `stock_daily` 中 `bj%` 均为 **0** | ✅ PASS |

> 附：对全历史列表 5,275/5,563 = 94.82%（脚本标 FAIL），差额 288 全部为窗口前已退市、已登 `NO_DATA` 台账，属客观口径差异；派单判据为对**时点**列表 ±2%，故不构成 FAIL。

### 2.4 `circulating_mv` 正确性（3 项）— 全 PASS

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | 5 只 × 3 日期 = 15 样本偏差 <0.5% | 独立复跑 `scripts/verify_p1_3_universe.py` → **最大偏差 0.00e+00，PASS** | ✅ PASS |
| 2 | 股本 as-of：`change_date ≤ trade_date` 取最近一次 | L543 `i = bisect.bisect_right(cap_keys[code], td) - 1` | ✅ PASS |
| 3 | 变更点晚于交易日 → 留 NULL 不倒推 | L544–545 `if i < 0: continue`；L541–542 无股本历史亦 `continue` | ✅ PASS |

### 2.5 无前视（5 项）— 4 PASS + **1 FAIL（阻断）**

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | ST as-of 只取 reb 及之前 | L598 `bisect.bisect_right(ks, reb) - 1` | ✅ PASS |
| 2 | 流动性只取 reb 及之前 | L628 `trail = [a for (d, a) in amts if d <= reb]` | ✅ PASS |
| 3 | 上市/退市与 reb 比较 | L643 `reb < ftd`、L645 `out_date and out_date <= reb` | ✅ PASS |
| 4 | 股本 as-of | L543 `bisect_right(cap_keys[code], td)` | ✅ PASS |
| 5 | **未读取任何 reb 之后的数据** | **FAIL**：L648 `elif status == "0": reason = "delisting"` 用 `stock_meta.status`（**当前快照**）无条件判所有历史期，未与 `reb` 比较，且抢在 L645 的 as-of 判定之前生效 | ❌ **FAIL** |

**FAIL 的实证链（全部独立取得）**：

- `stock_meta.status` 分布：`'1'` 5,224 只 / `'0'` 338 只 / NULL 1 只。`'0'` 是**当前**退市状态。
- 52 只 `NO_SHARE_HISTORY` 全部 `status='0'`、`out_date` 非空（最早 2025-03-05，最晚 2026-07-06），且**全部在首期 2024-11-29 之前就有行情**（首交易日 2024-11-04）。
- 这 52 只在 **24 期 × 52 = 1,248 行**中 `exclude_reason` **全部为 `delisting`**，包括首期 2024-11-29（`out_date ≤ 2024-11-29` 的只数为 **0**）。例：`sh.600193` 最后交易日 2026-06-29、退市日 2026-07-06，却在 2024-11-29 被判「已退市」。
- 量化：`out_date ≤ reb` 本就应判退市的 594 行；**`out_date > reb` 却被当前状态提前判退市 = 654 行（前视行数）**。
- **决定性探针**（临时库副本，把 52 只 `status` 改回 `'1'` 模拟修正，重跑 `stage_snapshot`）：
  - 重跑后 `universe_snapshot` 仍 133,512 行、`included=1` 仍 **67,625 行**；
  - **`included` 变化行数 = 0**（入选名单完全一致）；
  - 差异 **654 行**，全部只是剔除原因标签：`delisting → st` 343、`→ no_data` 216、`→ suspended` 95；
  - 与前述独立量化的 654 行**交叉吻合**。

**定性**：这是一条真实的 R2 前视代码路径，但**当前对成分股结果零影响**（这 52 只无股本记录 → `daily_market_cap` 0 行 → 修正后走 `no_data` 仍不入选）。然而它属于**潜伏缺陷**：交付 §六 R-3 已写明「若需补，须换数据源（如东财 F10 股本结构）」，一旦将来补齐这 52 只股本，历史期就会立即出现真实的幸存者偏差。且派单把「未读取任何 reb 之后的数据」列为必复核项、通过标准为「确认」，故按 §四判据必须打回；返修成本极低（1 行 + 重跑快照）。

### 2.6 R-2 裁决确认（3 项）— 认同裁决，附 3 条独立意见

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | 产品规范 3.1.1 层级是否支持全样本基准 | 亲读行 190–198：**样本空间**（行 191，括号「剔除下述风险/异常项后」）→ **剔除**（行 192：ST/次新/**过去一年日均成交金额排名后 10%**）→ **选取**（行 193：流通市值 [30亿,200亿]）。流动性剔除确在市值选取之前，PM 的层级论证成立 | ✅ PASS（认同） |
| 2 | 剔除数量与报告一致 | 独立复算 2026-10-30：全样本有成交额代码 **5,275** 只，p10 阈值 **57,209,433 元（5,721 万）**，与交付一致；带内 2,946 只中 `liq ≤ p10` = **134 只**，与交付/PM 的「剔除 134 只带内票」**一致**。库内 `exclude_reason='low_liquidity'` = **126**，差 8 只经逐票核对为**先被 `st` 判掉**（134 = 126 `low_liquidity` + 8 `st`）→ 两者是「按阈值应剔」与「最终落库标签」两种口径，**不矛盾、非缺陷** | ✅ PASS（附口径说明） |
| 3 | 是否存在「只在带内排」更合理的论据 | 见下 | 认同裁决，附异议 |

**独立判断（不推翻裁决，但须写成口径注记）**：

1. **认同结论**：按产品规范层级，「先剔除、后选取」→ 排名基准应取剔除层的输入空间（全样本），不宜只在带内排。PM 裁定方向正确，R-2 可关闭。
2. **异议 A — 「保守方向」的理由说反了**。PM 理由 3 称「全样本基准剔除更少 → 更宽松 → 宁多勿少 → 符合保守」。但在**风险剔除**语境下，少剔 = **放松流动性风控**，等于让更多低流动性票进入 universe，并非保守。真正的保守是「宁可多剔、不可放入不该进的票」（对照架构裁定 B 对市值代理的风险说明，那才是「不会放入不该进的票」的保守）。结论仍可维持，但论证依据应更正。
3. **异议 B — p10 阈值被不合规样本稀释**。实现把 5,275 只**全部有成交额的代码**（含 ST、退市整理、停牌、次新）纳入 `liq_sorted` 计算 p10；而规范行 191 定义的样本空间是「**剔除**下述风险/异常项**后**」的空间。把这些低成交额票纳入基准会压低阈值，实测带内 2,946 只仅剔 134 只（4.5%），远低于「带内后 10%」的 295 只——即全样本基准下流动性剔除对带内票几乎无约束力。这是全样本基准的固有性质，非装载缺陷，但**须在 `rule_version` 注记 / gate1 预注册中写明**，避免后续被误读为「流动性过滤已生效」。
4. **异议 C — 实现顺序与规范层级不一致（结果等价，语义不同）**。L666 先判 `mv_out_of_band`、L668 后判 `low_liquidity`，即流动性剔除实际**只对已通过市值筛选的带内票执行**，是「全样本阈值 + 带内执行」的混合口径；规范是「先剔除后选取」。因被 p10 剔除的带外票本就会被 `mv_out_of_band` 剔除，**最终入选名单等价**，但 `exclude_reason` 的语义与规范层级不同（这也是 134/126 差异的根因）。建议随口径注记一并登记。

### 2.7 零污染（3 项）— 全 PASS

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | pytest 68 passed | `python -m pytest tests/ -q` → **68 passed, 117 warnings in 23.79s**（117 条为既有 S2 数值告警） | ✅ PASS |
| 2 | 测试前后全表计数 diff 为零 | `verify_p1_3_universe.py --dump-tables` before / pytest / after → **`diff` 无任何输出（NO DIFF）**，共 22 张表全部一致 | ✅ PASS |
| 3 | 新增表计数与报告一致 | `trade_calendar=686`、`stock_meta=5,563`、`stock_st_history=2,496,693`、`share_capital=197,841`、`stock_daily=2,490,328`、`daily_market_cap=2,478,289`、`universe_snapshot=133,512`、`dirty_data_ledger=340`、`data_source_registry=8`、`etl_state=5`、`quality_ledger=0` → **逐项与交付一致** | ✅ PASS |

### 2.8 其他检查（5 项）— 全 PASS

| # | 检查项 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | R-9 ST 历史补到 5,275 只后回退分支不再触发 | `stock_st_history` distinct code = 5,275；`SELECT DISTINCT code FROM stock_daily EXCEPT ...` = **0**（有行情代码全覆盖）。另核实 288 只无行情票在首期先被 `no_data` 挡掉、52 只被 `delisting` 挡掉，均不会走到 L655–656 的 ST 回退 → 回退确不触发 | ✅ PASS |
| 2 | 52 只全期累计入池 0 次 | `SUM(included)` = **0** | ✅ PASS |
| 3 | 剔除原因 7 类完全分解 | `mv_out_of_band 46,192 + no_data 6,912 + new_listing 3,944 + st 3,791 + low_liquidity 3,510 + delisting 1,248 + suspended 290 = 65,887` = `included=0` 行数 **65,887** | ✅ PASS |
| 4 | `rule_version` 一致 | 唯一值 `cs_mv_30e_200e_hs_v1`，覆盖全部 133,512 行 | ✅ PASS |
| 5 | 交付物清单文件存在 | 逐一检查 9 个文件（主库、2 个复跑脚本、4 个执行器、2 个缓存）**全部存在** | ✅ PASS |

---

## 二、PM 裁决的独立确认（R-2）

**结论：认同 PM 的裁决结论（流动性排名基准取全样本空间 5,275 只），R-2 可关闭；但不认同其「更宽松即更保守」的论证，并新增 3 条须登记为口径注记的独立意见（见 §1.2.6 异议 A/B/C）。**

- 依据：产品规范 3.1.1 行 191–193 的层级顺序（样本空间 → 剔除 → 选取）确实把流动性剔除置于市值选取之前，排名基准应取剔除层输入空间。
- 数据侧：独立复算的 p10 = 5,721 万、带内 134 只，与交付/PM 数字一致；库内 126 与 134 的差额已逐票归因为 8 只先被 ST 判掉，**交付数字无造假、无误报**。
- 保留意见的性质：**不否决裁决，也不构成打回项**；属于「口径注记完整性」，须在 `rule_version` 说明与 gate1 预注册中写明，防止后续 R5 口径漂移。

**另附一条对 PM 审核表述的更正请求（N-3）**：`审核-阶段1-P1-3-universe装载-PM.md` §五 写「R5：universe_snapshot 为三方唯一消费点」，与当前代码事实不符（三方零引用）。建议把该行改为「**设计契约已定，三方接入待开发单落地**」，否则守门人容易据此误判 gate1 前置已满足。

---

## 三、三条死线独立判定（轻量版补偿纪律）

| 死线 | 判定 | 关键证据 |
|---|---|---|
| **R1 造数** | ✅ 守住 | 2.1 七项全 PASS；52 只有行情无市值不落行；`filled=0`；`adj_factor` 仅除权事件日有值 |
| **R4 复权单点** | ✅ 守住 | 全 `src/` 仅 `adjust.py:6` 定义 `apply_hfq`；`universe_etl.py` 零调用；市值函数体无任何复权引用 |
| **R5 口径漂移** | ⚠️ **部分** | 装载侧（原始价锚定、字段名 `circulating_mv`、`rule_version` 统一、复权单点）守住；但**三方唯一消费点尚未落地**（B-2），且存在 `status` 当前快照判历史的前视路径（B-1） |

R2（过拟合/前视）：**发现一条零影响的前视代码路径**（B-1），按派单判据判 FAIL。其余 R3/R6/R7/R8/R9/R10 本单为纯数据装载，不涉及策略迭代、因子新增、实盘计划字段、未成交记录与模拟盘，均不适用或未触碰。

---

## 四、独立发现

### B-1｜`stage_snapshot` 用当前退市状态判历史期（**阻断 · 本单返修**）

- **位置**：`src/data/universe_etl.py:648` `elif status == "0": reason = "delisting"`。
- **现象**：`stock_meta.status` 为 Baostock 当前快照（338 只 `'0'`），未与 `reb` 比较即判所有历史期退市；且该分支排在 L645 `out_date <= reb` 的 as-of 判定之后、却对其形成无条件覆盖。
- **实证**：52 只 × 24 期 = 1,248 行全为 `delisting`，其中 **654 行** `out_date > reb`（首期 `out_date ≤ 2024-11-29` 的只数为 0）。例 `sh.600193`（退市 2026-07-06）在 2024-11-29 即被剔除。
- **影响（决定性探针）**：修正后重跑快照，入选名单 **67,625 行零变化**，仅 654 行剔除原因标签改变（`delisting → st 343 / no_data 216 / suspended 95`）。**对成分股结果零影响**，但属潜伏 R2 前视缺陷（补齐股本后即变成真实幸存者偏差），且违反派单 2.5-5「未读取任何 reb 之后的数据」。
- **修法建议**：给 L648 加 as-of 约束（`elif status == "0" and out_date and out_date <= reb:`），或**直接删除该分支**由 L645 覆盖；重跑 `stage_snapshot` 并重交「52 只逐期 `exclude_reason` 分布 + 7 类剔除合计 + 各期 `included` 数」证据。
- **级别**：**P1，阻断本单放行**（返修成本：1 行 + 一次快照重跑）。

### B-2｜三方尚未接入 `universe_snapshot`（**阻断 gate1 重跑 · 非本单返修**）

- **实证**：`src/factors/`、`src/selection/`、`src/backtest/` 对 `universe_snapshot` 全部 `grep` exit=1 零引用；`src/data/universe_store.py` 只有 `upsert_universe_snapshot`，**未提供任何读取快照的接口**；因子准入 CLI `--codes` 默认 `["sh.600000","sz.000001"]`，选股 `run()` 默认同 2 只。
- **依据**：架构裁定 §三「R5 单点：因子校验、回测引擎、选股一律读 `universe_snapshot` 当期入选名单」；§五「因子校验 / 回测接入前，须由测试/质量独立核对三方读同一表并出证据，**未完成不得接入**」；§七第 5 条把「因子校验切截面 IC」列为**独立开发单**。
- **定性**：**不是数据工程本单缺陷**（本单只负责装载 + 快照落库），但**是 gate1 重跑的阻断前置**。若守门人此刻重跑 gate1，因子校验仍只会跑 2 只 smoke-test 票，「universe 装齐」不会被消费，结论仍无效。
- **要求**：由开发单落地三方接入 → 测试/质量独立复核「三方读同一表」并出证据 → 守门人方可重跑 gate1。请 PM 在 gate 单上把 P1-3 状态标为「**数据已装齐 · 下游接入未闭合**」，不要标为「全部闭合」。
- **级别**：**P0（对 gate1 准入而言）**，本单不因此打回数据工程。

### N-1｜流动性回看序列缺 `ORDER BY`（非阻塞）

`stage_snapshot` L573–576 `SELECT code, trade_date, amount FROM stock_daily WHERE amount IS NOT NULL` 无 `ORDER BY`，而 L630 用 `trail[-LIQ_LOOKBACK:]` 取「最后 252 日」，依赖 SQLite 返回顺序恰为日期升序。独立复算对比「原始返回序」与「显式按日期升序」：**5,275 只代码的流动性均值差异为 0、p10 阈值同为 57,209,433 元**，当前数据下无影响。但这属于脆弱假设，建议加 `ORDER BY code, trade_date`，避免后续重写表后静默改变口径。

### N-2｜R-2 口径注记三项（非阻塞）

见 §1.2.6 异议 A/B/C：①「更宽松 = 保守」论证方向有误；② p10 基准含 ST/退市/停牌票、对带内票约束力仅 4.5%；③ 实现顺序（先市值后流动性）与规范层级不同但结果等价。建议写进 `rule_version` 注记与 gate1 预注册。

### N-3｜PM 审核 R5 表述与事实不符（非阻塞，建议更正）

见 §二末段。

### N-4｜交付/PM 的 134 与库内 126（非缺陷，已澄清）

两者口径不同：134 = 带内且 `liq ≤ p10` 的票数（含 8 只先被 ST 判掉），126 = 最终以 `low_liquidity` 落库的行数。建议交付 §六 R-2 补一句口径说明，避免后续被误读为数字矛盾。

---

## 五、最终结论

# ❌ 打回（限 B-1 一项返修；另附 B-2 作为 gate1 准入阻断前置）

**按派单 §四判据**：必复核项 **2.5-5「未读取任何 reb 之后的数据」判 FAIL**（654 行前视判定），故**打回数据工程返修**。其余 7 组共 29 项全部 PASS，装载质量本身无异议。

**一票否决检查**：R1（造数）未触碰；R4（复权双管线）未触碰；R9（未成交造数）不适用。B-1 属 R2 前视路径但**实证对入选名单零影响**，不构成一票否决，按 P1 返修处理。

### 返修清单（数据工程，本单范围）

| # | 项 | 要求 | 修复后复核方式 |
|---|---|---|---|
| **B-1** | `universe_etl.py:648` 当前 `status` 判历史 | 加 as-of 约束或删除该分支；重跑 `stage_snapshot` | ① 独立读 L643–650 确认无条件 `status` 分支消失；② SQL 查 52 只在首期 2024-11-29 的 `exclude_reason` 不再为 `delisting`；③ 逐期 `included` 数须与本次基线 24 期数值**完全一致**（2658/2566/…/2735，合计 67,625）；④ 7 类剔除合计仍为 65,887；⑤ 52 只 `SUM(included)=0` 不变；⑥ 重跑 `pytest -q` 68 passed + `--dump-tables` before/after diff 为零 |

### gate1 准入前置（PM / 开发，非本单返修）

- **B-2**：三方接入 `universe_snapshot` 前，守门人**不得重跑 gate1**；接入后须由测试/质量独立复核「三方读同一表」并出证据（架构裁定 §五）。
- 建议 gate 单把 P1-3 记为「**数据已装齐 · 下游接入未闭合**」。

### 非阻塞观察（登记，不阻塞本次返修后的放行）

N-1 缺 `ORDER BY`、N-2 R-2 口径注记三项、N-3 PM 审核 R5 表述更正、N-4 134/126 口径说明。

**下一步**：本报告 → PM 粗评 → 数据工程按 B-1 返修重交 → 测试/质量按上表 6 条复核 → 通过后进入外部监督者抽查（轻量版补偿纪律：gate1 重跑前必须调用）→ 开发单完成 B-2 → 守门人重跑 gate1。

---

## 附：本报告全部可复跑取证命令

```bash
# R1 / 基础计数 / 截面分解 / R-2 / 剔除原因（独立 SQL，见 §一各表）
python -c "import sqlite3; c=sqlite3.connect('data/fusiontrader.db'); ..."

# 验收 3（15 样本）+ 验收 5/6 只读复跑
python scripts/verify_p1_3_universe.py

# 验收 1 股票池交叉核对（Baostock 时点接口，只读）
python scripts/crosscheck_universe_pool.py

# 零污染
python scripts/verify_p1_3_universe.py --dump-tables > before.txt
python -m pytest tests/ -q
python scripts/verify_p1_3_universe.py --dump-tables > after.txt
diff before.txt after.txt

# 复权单点 / 无前视 / R5 消费点
grep -rn "apply_hfq" src/ --include=*.py
grep -n "d <= reb\|bisect_right(ks, reb)\|reb < ftd\|out_date <= reb\|bisect_right(cap_keys" src/data/universe_etl.py
grep -rn "universe_snapshot" src/factors/ src/selection/ src/backtest/

# 决定性探针（临时库副本，勿对生产库执行）
cp data/fusiontrader.db .probe_tmp/p13.db
# 把 52 只 NO_SHARE_HISTORY 的 stock_meta.status 改为 '1'，调 stage_snapshot(db_path=副本)，比对 included 名单
```

> 本复核为测试/质量独立视角。所有数字均由复核方独立重跑或构造探针取得，未引用交付文件或 PM 审核中的任何自述数值作为证据。
