# 交付：SL-AR-037 · O-3 G5 实现核查 + O-4 gates/decay_note 审计链 + 历史行更正方式裁定 · 架构

> **单号**：SL-AR-037　**索引**：#5034　**台账**：AR-112（派单 §四② 只预取「派发回合 AR-107」、未预取交付回合；交付按当前水位取 AR-112，见 O-4 观察项）
> **承接角色**：架构（会话 sess_b78d7ac2）　**派发角色**：守门人（策略线）　**交付**：2026-12-22
> **性质**：口径核查 + 裁定（非新因子、非门槛改动）——**只读取证，不写库、不执行、不消耗 R3、不改任何判据**
> **R11**：适用（含裁定与 SQL 方案），预取 **SL-QA-131**（#5035）；架构不自行派单、不写复核报告、不判 gate、不改索引

---

## §一 O-3 · G5 实现核查（结论：**已实现**；但**落库不可审计**）

### ① 明确结论（先给答案）

| 问题 | 结论 |
|---|---|
| G5 是否实现？ | **已实现**（非「未实现」）。计算 + 计入 `passed` 均在位，自初始提交 `d703e49`（2026-11-23）起即存在 |
| G5 是否可独立复核？ | **不可**。权威截面路径 `_persist` 把 G5/G6 的指标列写死 `NULL`，只落 `gates` 布尔 → gates 的 `G5_turnover: true` 在库内**无任何同源指标支撑** |
| 1335/1336/1337 的 `G5_turnover: true` 可采信？ | **不可**。该值来自 `scripts/slde127_schema_backfill.py` **硬编码常量**，既非真实执行，也无指标列支撑（双重不可信） |
| 术语表「实测截面路径只判 5 项，G5 未实现」 | **过期口径**，与代码事实不符 → 应更正（措辞见 §1.③） |

### ② 代码证据（逐条 file:line，全部实测）

| # | 环节 | 位置 | 事实 |
|---|---|---|---|
| 1 | G5 计算 | `src/factors/validation.py::_cross_section_turnover` **:271-309** | `turnover_p = mean(相邻期截面归一排名变动)`；`cost = turnover × 2 × 0.0003`（双边千三）；`net = ic_mean − cost`；`turnover_ok = bool(net >= 0)`；相邻期对 <2 → 返回 `{"turnover_ok": None, "note": "insufficient data ... (pending)"}` |
| 2 | G5 接线进 `passed` | `validate_factor_cross_sectional` **:393-416** | `gate5 = _tc["turnover_ok"]`；`gates_all = [gate1, gate2, gate3, gate_valid_periods, gate5, gate6_decay, gate7]`；任一为 `None` → `passed = None`（pending 不得当通过）；否则 `passed = all(...)` |
| 3 | 单票路径同样接线 | `validate_factor` **:404-425** | 同一 `gate5` 参与 `passed`；两路径口径一致 |
| 4 | 权威编排 | `src/factors/cross_section.py::run_cross_sectional` **:180**（docstring **:1-6** 明示「真正的准入唯一依据仍是 …validate_factor_cross_sectional（阶段 1 口径，R5）」）；调用方 `src/factors/admission.py::run_admission` **:152** | 截面准入主路径确实走含 G5 的实现 |
| 5 | 起始时间 | `git log -S "_cross_section_turnover"` | 仅命中 `d703e49`（2026-11-23 初始提交）→ G5 **自始存在**，不是后补 |
| 6 | **落库断链（关键）** | `src/factors/cross_section.py::_persist` **:224-247**，取值在 **:241-245** | `ic_decay=None`(:241)、`turnover_value=None, net=None`(:244)、`ic_recent/ic_6m/decay_note=None`(:245)；只把 `gates` 布尔 JSON 落库。返回值里其实算全了（`validation.py:442-451` 含 `turnover_value/net/ic_decay/ic_recent/ic_6m/decay_note`），**是 `_persist` 主动丢弃** |
| 7 | 落库实测 | 只读查询 `factor_validation_results` | `CALIBRATED_CROSS_SECTIONAL` **650 行**：`turnover_value` 非 NULL **0**、`net` 非 NULL **0**、`ic_decay` 非 NULL **0**；对照 `SINGLE_STOCK_TIMESERIES` 92 行：`turnover_value` 非 NULL **92/92** → 单票路径落指标，**截面路径一律不落**（系统性，非三行特例） |
| 8 | 三行来源 | `scripts/slde127_schema_backfill.py` **BACKFILL :37**，行定义 **:39/:51/:63**，gates 硬编码 **:45/:57/:69** | 7 门全 `True` 字面量；DB 三行 `turnover_value/net/ic_decay/corr_ok` 实测**全 NULL** → gates 与指标列自相矛盾 |

### ③ 口径裁定（以实测代码为准）

**裁定：G5 = 已实现、可判、计入 `passed`；但权威截面路径不保留其指标列，故 gates 的 G5 值仅作「声明」、不可独立复核。**

术语表「因子准入六硬门槛」行应更正为：

> **因子准入六硬门槛**：IC/RankIC、ICIR、t 检验、分层单调性（诊断不卡）、换手率扣双边千三、IC 衰减、因子相关性/中性化。**七门均已实现并计入 `passed`**（G5 换手率=相邻期截面归一排名变动均值×双边千三，`net≥0` 为过；相邻期对 <2 → `pending` → `passed=NULL`；G7 相关性需 ≥2 因子，单因子空过）。
> **可审计性限制**：权威截面路径 `_persist`（`cross_section.py:241-245`）不保留 `turnover_value/net/ic_decay`，故库内 `gates` 的 G5/G6 值**仅作声明**，不得单独作为「门禁已执行」的证据。

### ④ 本单新登记发现（超 O-3 原始表述，交守门人归口）

| # | 发现 | 证据 | 级别 |
|---|---|---|---|
| **F1** | `_persist` 无差别丢弃 G5/G6 指标 → **所有**截面行的 gates 均不可审计 | `cross_section.py:241-245`；650 行指标覆盖率 0/0/0 | **P1（代码缺陷，需另立开发单）** |
| **F2** | 同一函数里「G5」被用于两个不同门：`cross_section.py:190` docstring 把**跨因子相关性**叫 G5，而 gates/术语表 G5=换手率、相关性=G7 | `cross_section.py:187-190` vs `validation.py:409` | 描述层（编号语义漂移） |
| **F3** | `evaluation_method` 列有 **1104 行**写入长描述文本（如 `gate1 实测（SL-DEV-032/034, AR-009 裁决②h20通道）`），不是方法名 → 任何按 method 过滤的统计都会漏读这 1104 行 | 只读查询 GROUP BY 实测 | 数据质量（需评估是否影响现有统计） |
| **F4** | 同一 gates JSON 内 `G6_valid_periods`（有效期数历史门）与 `G6_IC_decay`（IC 衰减门）同前缀不同义——**代码已自注**「历史门，键名保留（≠ G6 IC 衰减）」（`validation.py:462`），但产物/术语表/数据字典层无对应说明 | `validation.py:462` vs `:464` | 描述层（键名歧义，建议在术语表或数据字典补一句） |

---

## §二 O-4 · 历史行更正方式裁定

### ① 裁定：**方案 A「原行只改状态列 `is_latest` + 新增更正审计行」**

**理由（三条，全部有据）**：

1. **R7「不删历史、追加更正」** + **先例**：DS-DE-199 复权口径污染 651,982 行，项目处置是「守 R3 未改写、登记 caveat、改写须用户 R3 豁免裁定」（台账 74397/74589）。本次三行属同类「已落库但不可采信」数据，同口径处理。
2. **代码自身口径即拒绝回溯改写**：`validation.py:441` 注释原文「_persist 落库 null 语义保留、**不回溯改历史结论**」——若本单裁定 UPDATE 覆盖，等于推翻代码既有设计口径。
3. **但只加行不改 `is_latest` 无效**：三行 `is_latest=1 AND passed=1` 被三处 live 读取方实际消费——`src/factors/admission.py:86`（读 `CALIBRATED_CROSS_SECTIONAL`）、`src/selection/weight_adaptive.py:199`（读 `icir`+`window_end`）、`src/selection/engine.py:70`（计 `passed=1`）。故**必须**对状态列做一次 UPDATE，否则更正行不生效、风险留存。
   → 结论：**允许且仅允许 UPDATE `is_latest`（状态列）；结论列（`gates`/`decay_note`/`passed`/指标）一字不改**，以保留「曾发生硬编码补录」这一审计事实。

### ② 三方案对比

| 方案 | 做法 | 裁定 | 理由 |
|---|---|---|---|
| **A（采纳）** | 原三行 `is_latest→0`；新增 `AUDIT_CORRECTION_PENDING` 行（gates 全 `pending`、`passed=NULL`、不复制任何指标值） | ✅ **采纳** | 满足 R7 + 消除 live 消费风险 + 不丢审计痕迹 |
| B | `UPDATE` 原三行 `gates`/`decay_note` 覆盖 | ❌ 否决 | 抹掉「硬编码补录」审计痕迹；属历史结论改写，须用户 R3 豁免，代价高、收益低 |
| C | 只加文档注记、不改库 | ❌ 否决 | live 读取方仍读到 `passed=1`，风险留存（PM 对账已指出该风险） |

### ③ 可执行 SQL（交系统线数据工程写库更正单执行；**本单不写库**）

> ⚠️ **单号提示**：派单 §一 O-4 写「交 **DS-DE-059** 执行」，但 **DS-DE-059 已被 2026-11-26「ACD 三族单独入库」单占用**（台账 70984/71175）；索引 #5034 写 **DS-DE-298**，而 DS-DE-298 是「原误立号」已撤（`观察项登记-系统线O1O2O4待PM立项-守门人.md` §一）。→ **需 PM 重新取号**（见观察项 O-3），本 SQL 按「系统线数据工程·写库更正单（PM 取号）」交付。

```sql
-- ── 0) 前置（R7 修订注记 2026-12-06）：写库前统一快照，禁 cp ──
--   python scripts/db_snapshot.py data/fusiontrader.db --keep 2
--   （sqlite3 backup API 在线一致快照 + quick_check；快照同目录同前缀保留最新 2 份）

BEGIN IMMEDIATE;

-- ── 1) 原三行：仅改状态列 is_latest（结论列一字不动）──
UPDATE factor_validation_results
   SET is_latest = 0
 WHERE id IN (1335, 1336, 1337)
   AND is_latest = 1;

-- ── 2) 新增三条更正审计行：承载真实状态（G5/G6/G7 = pending，passed = NULL）──
--     不复制任何指标值：_persist 本就不落 G5/G6 指标，复制会造成「有指标」的假象；
--     G1-G3 的已核实数值保留在原行（is_latest=0）作历史事实，本行不重复。
INSERT INTO factor_validation_results
  (ts, code, factor, holding_period, ic, rankic, icir, t_value, ic_win_rate,
   monotonicity, ic_decay, corr_ok, passed, gates, source, is_latest,
   evaluation_method, turnover_value, net, ic_recent, ic_6m, decay_note,
   n_samples, cross_section_periods, min_period_n, window_end, decision_date, level_tag)
SELECT '2026-12-22T' || strftime('%H:%M:%S','now','localtime'),
       code, factor, holding_period,
       NULL, NULL, NULL, NULL, NULL,          -- ic/rankic/icir/t_value/ic_win_rate 不复制
       NULL,                                  -- monotonicity
       NULL,                                  -- ic_decay  （G6 指标，从未落库）
       NULL,                                  -- corr_ok   （G7 指标，从未落库）
       NULL,                                  -- passed    （pending，不得当通过）
       '{"G1_IC_RankIC":"pending","G2_ICIR":"pending","G3_t":"pending",
         "G6_valid_periods":"pending","G5_turnover":"pending",
         "G6_IC_decay":"pending","G7_corr_neutral":"pending",
         "note":"O-4 更正：原行 gates 由 scripts/slde127_schema_backfill.py 硬编码，无执行事实；本行非门禁执行结果"}',
       'audit_correction',                    -- source（与原 post_close 区分）
       1,                                     -- is_latest
       'AUDIT_CORRECTION_PENDING',            -- evaluation_method（与 CALIBRATED 区分，避免被 admission 读取）
       NULL, NULL,                            -- turnover_value, net
       NULL, NULL,                            -- ic_recent, ic_6m
       '原行 id=1335/1336/1337 的 gates 全 true 系补录脚本硬编码；G5/G6/G7 从未执行
        （turnover_value/net/ic_decay/corr_ok 均 NULL）；原行结论字段按 R7 保留不改，
        仅 is_latest 置 0。G1-G3 数值见原行。',
       NULL, NULL, NULL,                      -- n_samples / cross_section_periods / min_period_n
       NULL,                                  -- window_end（置空：避免被 weight_adaptive:199 读取）
       '2026-12-22',                          -- decision_date（写入日，供唯一索引区分）
       'advice'                               -- level_tag
  FROM factor_validation_results
 WHERE id IN (1335, 1336, 1337);

COMMIT;

-- ── 3) 写后校验（逐条期望值）──
-- (3.1) 原行结论列未变：与快照逐字段比对 id=1335/1336/1337 的
--       gates / decay_note / passed / ic / icir / t_value / turnover_value / net / ic_decay / corr_ok
--       → 期望：**完全一致**（本方案不改结论列）
-- (3.2) is_latest 归属唯一
SELECT factor, holding_period, COUNT(*) n, group_concat(evaluation_method)
  FROM factor_validation_results
 WHERE is_latest = 1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144')
 GROUP BY 1,2;
--       → 期望：三行各 1 条，evaluation_method = AUDIT_CORRECTION_PENDING
-- (3.3) live 消费方不再读到 passed=1
SELECT COUNT(*) FROM factor_validation_results
 WHERE is_latest = 1 AND passed = 1
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144');
--       → 期望：0（改前为 3）
-- (3.4) admission 读取方不再命中
SELECT COUNT(*) FROM factor_validation_results
 WHERE is_latest = 1 AND evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144');
--       → 期望：0（改前为 3）
-- (3.5) 完整性
PRAGMA quick_check;   -- 期望 ok
```

**回滚**：本事务未提交前 `ROLLBACK`；已提交则用前置快照恢复（同 `scripts/db_snapshot.py` 产物，禁 `cp`）。

### ④ 审计链口径（正式条文，建议并入策略线行使 SOP）

**gates JSON 采信三要素（缺一即判「未执行」）**：

1. **产出方**：必须由 `src/factors/validation.py` 的 `validate_factor` / `validate_factor_cross_sectional` 生成；补录脚本（`slde127_schema_backfill.py`）硬编码、滚动重算脚本（`dsde159_rolling_recompute.py:232` 写 `"pending"`）**均不构成执行证据**。
2. **同源指标**：`gates` 中每个 `true` 项须有对应非 NULL 指标列——G1/G2/G3 → `ic`/`rankic`/`icir`/`t_value`；G5 → `turnover_value`/`net`；G6 → `ic_decay`/`ic_recent`/`ic_6m`；G7 → `corr_ok`。
3. **执行留痕**：有对应产物 / 脚本 / 产物 sha，或台账回合指向真实运行，且 `ts` 可与产物 `generated_at` 对上。

**特别条款（本单裁定）**：
- **不得以 1335/1336/1337 的 `gates` 反推 G5/G6/G7 已执行**——三行 gates 系硬编码，指标列全 NULL。
- **当前所有 `CALIBRATED_CROSS_SECTIONAL` 行的 `gates` 一律视为「声明」**（受 F1 影响，650 行指标覆盖率 0/0/0），不得单独作为门禁已执行证据；须以要素 3 的产物/脚本留痕补强。
- 术语表「因子准入六硬门槛」行的 G5 表述按 §1.③ 更正。

---

## §三 观察项（超本单 §一 范围，架构未动，交守门人归口）

| # | 观察项 | 实证 | 建议归口 |
|---|---|---|---|
| **O-1** | **F1：`_persist` 丢 G5/G6 指标（P1 代码缺陷）**——650 行截面结果 gates 全部不可审计 | §1.② 第 6/7 条 | 系统线开发单（改 `_persist` 写全指标；**历史行不回溯**，与 `validation.py:441` 口径一致）；须 R11 |
| **O-2** | F2/F3/F4 三处描述层/数据质量问题（G5 双义、`evaluation_method` 1104 行被写成长文本、`G6_valid_periods` 与 `G6_IC_decay` 同前缀不同义） | §1.④ | 描述层微修单 / 数据质量评估单（F3 需评估是否影响既有按 method 的统计） |
| **O-3** | **派单单号笔误**：§一 O-4 写「交 DS-DE-059」，但 DS-DE-059 已被 2026-11-26 ACD 单占用；索引 #5034 写 DS-DE-298，而 DS-DE-298 是已撤的误立号 | §2.③ 提示 | PM 重新取号后，把本单 §2.③ SQL 转交 |
| **O-4** | **台账水位/预取口径**：派单 §四② 只写「本回合 AR-107 派发」（派发回合），未预取交付回合；而台账中 **AR-107 无对应回合**（派发/保留实际记于 AR-111「O-1~O-4 归属复核」），当前最大回合为 AR-111 | 台账回合标题实测（AR-104 之后直接跳到 AR-111） | 本交付按水位顺延取 **AR-112**；请守门人结案时确认 AR-107 是作废还是补记 |
| **O-5** | 术语表「因子准入六硬门槛」行需按 §1.③ 更正（含「G5 未实现」错误表述） | §1.③ | 纲领/术语表维护（守门人/PM，按 `纲领/08` §五流程） |

---

## §四 边界声明（零越权）

- **只读取证**：全程 `sqlite3` `mode=ro&immutable=1` 只读 URI + `git`/`grep`/`sed` 读文件；**0 次写库**（`data/fusiontrader.db` mtime 未变）。
- **未执行**任何门禁、未跑 `--official`、未消耗 R3、未改任何判据/阈值/口径（R7 复权口径无涉）。
- **未改码**（本单为核查+裁定，§2.③ SQL 仅为交付文本，未执行）。
- **未改索引 / 未派单 / 未写复核报告 / 未判 gate**（守门人 + 测试质量权责）；**不提交 git**（结案由守门人）。

---

## §五 回执

| 字段 | 值 |
|---|---|
| 产出会话 | 架构（本会话 sess_b78d7ac2） |
| 台账编号 | **AR-112**（派单只预取派发回合 AR-107、未预取交付回合 → O-4） |
| 交付件 | 本文件 |
| O-3 结论 | **G5 已实现**（`validation.py:271-309` + `:393-416`，自 `d703e49` 起）；**落库不可审计**（`cross_section.py:241-245` 写死 NULL，650 行指标覆盖 0/0/0）；三行 gates 系 `slde127` 硬编码、不可采信 |
| O-4 结论 | **方案 A**（原行只改 `is_latest` + 新增 `AUDIT_CORRECTION_PENDING` 行）；SQL 见 §2.③（含前置快照/事务/5 条校验/回滚）；审计链「三要素」口径见 §2.④ |
| 新登记 | F1（P1 代码缺陷）/ F2 / F3 / F4 |
| 观察项 | O-1 F1 修复单 / O-2 描述层 / O-3 派单单号笔误 / O-4 台账水位 / O-5 术语表更正 |
| R3 | 未消耗（本单零写库、零执行） |
| 下一步 | 索引 #5034 由守门人推「待复核」→ **SL-QA-131**（#5035）独立复核 → gate → 结案；O-1/O-3 交 PM 取号 |

*架构（本会话 sess_b78d7ac2）· 2026-12-22 · AR-112 · 状态只认索引受控六词 · 不提交 git（结案由守门人）*
