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

---

# R7 更正补口径（补充指令 AR-114 触发）· O-4 写后校验实库可达性 + 601 行归属 · 架构

> **触发**：守门人《补充指令-SL-AR-037-O4写后校验实库可达性与601行归属-架构.md》（补充指令 AR-114）+ PM《对账结论-SL-AR-037-O4更正SQL可执行性-PM.md》（PM-1513）
> **性质**：**同一交付件的 R7 更正补口径**（非新裁定、非新单号、非执行）　**承接角色**：架构　**出具时间**：2026-12-22
> **写库**：0 次　**执行 SQL**：0 次　**`--official`**：未跑　**R3**：未消耗　**gate**：未判　**索引**：未改　**复核报告**：未写　**git**：未提交（结案由守门人）
> **R11**：并入 **SL-QA-131（#5035）** 复核范围扩展，**不新开 QA 单**
> **本节与上文冲突时以本节为准**；上文原文（尤其 §二③ (3.2)/(3.4) 期望值与 §一② 第 67 行）**一字未删**，按 R7 保留作历史事实

## §零 执行边界与独立复跑声明

- 全程**只读**：`python3 -I` + `file:data/fusiontrader.db?mode=ro`（`PRAGMA query_only` 未关、写路径零调用）；**零写库、零执行 UPDATE/INSERT、零改判据、零改代码、零消耗 R3**。
- SQL 可执行性验证在 **`/tmp/o4_replica.db`** 影子副本上完成（生产库经只读 URI `ATTACH` 抽行重建同 schema + 同唯一索引，**生产库零写入**，副本已用完即弃）。
- §一 的 E1–E5 **由本会话独立复跑**，不采信 PM-1513 与守门人 §零 的数字；§三 的每条期望值**由本会话在影子副本上实测回填**，非推演。

## §一 ① 独立复跑 E1–E5（结论：**与 PM-1513 / 守门人 §零 全部吻合，无一处不吻合 → 无需停手回报**）

| 探针 | 本会话独立实测 | 判定 |
|---|---|---|
| **E1** 三因子 `is_latest=1`（改前） | `gtja191_171@h5=203` / `alpha101_040@h20=202` / `gtja191_144@h20=202`；**合计 607** | ✅ 吻合 |
| **E2** 排除 id 1335/1336/1337 后 | `171=202` / `040=201` / `144=201`；**合计 604** | ✅ 吻合 |
| **E3** 改后 `CALIBRATED_CROSS_SECTIONAL` 命中（三因子） | **601** | ✅ 吻合 |
| **E4** 改后 `is_latest=1 AND passed=1`（三因子 / 全库） | **0 / 0** | ✅ 吻合 |
| **E5** SL-QA-131 复核报告 | `虚拟团队/流转/` 下**无** `复核报告-SL-QA-131-*.md`（仅有派单文件） | ✅ 吻合 |

**口径澄清（防断章取义，E1/E2/E3 的分母不同）**：

- E2「排除后 604」= 三因子 `is_latest=1` **全部**行；E3「601」= 其中 `evaluation_method='CALIBRATED_CROSS_SECTIONAL'` 的行。差额 3 = 三因子各 1 条 `evaluation_method='rolling_cross_sectional'`（id 1344/1345/1346，**不在 E3 分母内**）。
- E1 的 607 = 604（E2） + 3（被排除的 1335/1336/1337）。**三个数字互不矛盾，勿混用。**

**E1/E2 逐因子明细（本会话实测）**：

| 因子 | 持有期 | 改前 `is_latest=1` 总数 | 排除 3 个硬编码 id 后 | 其中 `CALIBRATED_CROSS_SECTIONAL` | 其中 `rolling_cross_sectional` |
|---|---|---|---|---|---|
| `gtja191_171` | h5 | 203 | 202 | 201 | 1 |
| `alpha101_040` | h20 | 202 | 201 | 200 | 1 |
| `gtja191_144` | h20 | 202 | 201 | 200 | 1 |
| **合计** | | **607** | **604** | **601** | **3** |

## §二 ② 方案裁定：**采纳 A′**（PM 推荐方案）；B 不成立（但守门人给的理由须更正）；C 不必要

### ① 裁定：**A′**

> **A′ = SQL 语义一字不动**（仍只 `UPDATE` id 1335/1336/1337 的 `is_latest` 状态列，结论列不动）+ 新增 3 条 `AUDIT_CORRECTION_PENDING` 行（与原文 §二③ 一致）**；把 (3.2)/(3.4) 的期望值改写为实库真相**；**把 601 行的关停显式移交 DS-DEV-353（#682）O-1 取数口径治理**。
> **更正目标须重述**：由「admission 读取方不再命中」→ **「关停 `passed=1` 硬编码信号 + 显式登记『G5/G6/G7 从未执行』这一审计事实」**（原因见 §二③ ③）。

**采纳理由（三条，均已只读实测支撑）**：

1. **更正目标在 A′ 下已达成，且 A′ 是唯一同时满足「零断链 + 零语义变更 + 审计事实留痕」的方案。** 硬编码行的问题不在于「存在」，而在于它**以 `passed=1` + `gates` 全 true 的形态冒充门禁执行结果**。A′ 把这三条行降为 `is_latest=0`（历史保留、结论列一字不改）并新增 `passed=NULL` + `gates` 全 `"pending"` 的更正行，**恰好只关停「被当成门禁通过」这一层信号**，历史事实完整保留（R7）。
2. **A′ 与 DS-DEV-353（#682）O-1 解耦。** O-4 的目标（关停硬编码信号）与 O-1 的目标（取数口径治理：`_persist` 丢弃 G5/G6 指标、滚动行与静态行口径不一）是**两个不同的问题**。601 行的问题是**取数口径**问题（`b3_pointintime` 行 `ic`/`rankic`/`t_value` 全 NULL、`gates` 全 NULL），由 O-1 治理；把 O-4 阻塞在 O-1 上会让 O-4 无限期挂起，而 O-4 本身是可独立执行的、风险明确的写库单。
3. **A′ 实测零断链**（§二③ ②），且**改动面最小**（3 行 UPDATE + 3 行 INSERT），满足 R7「不删历史、追加更正」与「结论列一字不改」。

### ② 方案 B：不成立 —— **结论与 PM/守门人一致，但守门人给的理由不准确，须更正**

| 项 | 守门人 §零 给出的理由 | **本会话实测结论** |
|---|---|---|
| B 后 171@h5 的 icir 来源断链 | 「若 B 把 604 行一并 `is_latest→0`，171@h5 的 icir 来源将无 `is_latest=1` 行可用」 | **理由不准确**：604 行全部置 0 后，171@h5 仍可取到 id=1346（`source='rolling_cross_sectional'`、`icir=0.6462949203789338`、`window_end=2026-10-14`）。**因为每个因子除 601 行外还各有一条 `rolling_cross_sectional` 行（1344/1345/1346）本就不在 B 的 604 目标集内**（它们 `evaluation_method='rolling_cross_sectional'`，不是 `CALIBRATED_CROSS_SECTIONAL`）。 |
| B 的真实危害 | — | **B 真正切断的是 `weight_adaptive.py:199` 的 `as_of` 分支**：该分支带 `window_end <= ?` 过滤。实测 `as_of='2026-09-30'` 时，171@h5 在 B 下**确实断链**（A′ 可取 id=1357 `b3_pointintime`；B 无行可取）；`as_of='2026-10-14'` 及以后两方案都能取到行。**即：B 的断链是「按 as_of 回溯取数」这一用法下发生，不是无条件断链。** |

**另附 B 的一条独立危害（PM 未列）**：B 把 601 行全部 `is_latest→0` 后，三因子的 `CALIBRATED_CROSS_SECTIONAL` 命中数 → **0**，即 `admission.py:52-63 write_csv` 与 `admission.py:101-105 annotate_admission_dscr` 两条读取路径**将完全读不到这三个因子**。B 的实质是「让三因子从准入读方彻底消失」，属口径级变更，超出 O-4「关停硬编码信号」的授权范围。

**结论：B 否决成立，但请守门人按上表更正理由后再引用**（R7：不删原话，按更正补口径）。

### ③ 更正目标必须重述（PM 指定，架构采纳并给出依据）

**原目标**（原交付 §一③ / §二③ (3.4)）：「admission 读取方不再命中」。**此目标在 A′ 下不可达、且本身是错的**，原因：

- **实测**：改后 `admission.py:101-105` 的读取方**依然命中 601 行**，每因子仍取到一行（改前取 id=1335/1336/1337 硬编码行；改后取 id=1343 `rolling_icir`（171）、id=1338 `rolling_icir`（040）、id=1339 `rolling_icir`（144））。**admission 读取方在改后与改前一样，每因子都能取到数**——因为 601 行本身就是 `is_latest=1 AND CALIBRATED_CROSS_SECTIONAL` 的合法 AR-068 §Q2 滚动重算产物，**不是硬编码补录行**（详见 §二④ 关键更正）。
- **故重述为**：**「关停 `passed=1` 硬编码信号」**——即：三行硬编码行不再以 `is_latest=1 AND passed=1` 的形态对外呈现为「已通过门禁」；替代以 `passed=NULL` + `gates` 全 `"pending"` 的更正行显式登记「G5/G6/G7 从未执行」。**admission 读取方继续正常取数（本就正常）**。

### ④ 关键更正：**601 行不是硬编码补录行，是合法滚动重算产物**（PM 与守门人 §零 的前提需更正）

守门人 §零 称「601 行的缓释是部分的……该函数确实消费这 601 行的 `icir`/`window_end`」，隐含 601 行与 1335/1336/1337 同属「硬编码补录」一类。**实测不成立**：

| 证据 | 1335/1336/1337（硬编码补录） | 601 行（滚动重算产物） |
|---|---|---|
| `source` | `post_close` | `b3_pointintime`（598 行）/ `rolling_icir`（3 行） |
| `evaluation_method` | `CALIBRATED_CROSS_SECTIONAL` | `CALIBRATED_CROSS_SECTIONAL`（601 行全部） |
| `gates` | **全 true**（`G5_turnover: true` 等 7 项） | **全部 NULL**（0 行有 gates） |
| `decay_note` | 有文字 | **全部 NULL** |
| `ic` / `rankic` / `t_value` | 有值 | **b3_pointintime 行全 NULL**；`rolling_icir` 行 `ic`/`rankic`/`t_value` 亦全 NULL |
| `icir` / `n_samples` / `window_end` | 有值 | **全部 NOT NULL** |
| `passed` | **1** | **全部 NULL**（200/200/201） |
| 写入来源 | `scripts/slde127_schema_backfill.py` **硬编码常量**（已核：该脚本 :40-47 硬编码 `ic`/`rankic`/`icir`/`t_value`/`passed=1` 与 7 项 gates 全 true） | DS-DEV-353（#682）滚动重算链路产物（`ts` 2026-11-25 ~ 11-27） |
| `decision_date` | NULL | 非 NULL（`2026-11-20` 等） |

**结论**：601 行**没有 `gates`、没有 `passed`、没有 `ic`/`rankic`/`t_value`**，其 `gates` 全 NULL **恰恰是「六门从未执行」的诚实记录**，不是「硬编码全 true」的伪记录。**601 行本身不是更正对象**；把「关停 601 行」当作 O-4 目标属误判。**601 行的真实缺陷是「缺 G5/G6 指标列的落库」（F1 同源问题），归 DS-DEV-353（#682）O-1 取数口径治理**，与 O-4 正交。

### ⑤ 方案 C：不必要（不作为阻塞项）

- C = 「推迟到 DS-DEV-353 关闭后再做」。**不采纳**：O-4 的写库动作（关停 3 行硬编码 `passed=1` 信号）**不依赖 O-1 的任何产出**，二者无数据依赖、无代码依赖、无顺序依赖。
- **阻塞性评估：C 无阻塞性**。O-1 未关闭不构成 O-4 的前置；反之 O-4 未执行也不阻塞 O-1。
- **但保留一条硬前置**（与 C 无关，属写库单通用门槛）：**PM-1513 §二 结论 2 已裁定「SL-QA-131 的 R11 复核报告未出 → 不得开单」**，故 **`DS-DE-299` 在 `SL-QA-131` 出具 PASS 之前不得派出**——这是**流程前置**，不是 O-4 的技术阻塞。**架构无权解除该前置，也无权自行派单**；解除须由守门人在 R11 PASS 后推送。

## §三 ③ 更正后的完整可执行 SQL + 每条校验的实库可达期望值

### ① 完整可执行 SQL（**语义与原交付 §二③ 逐字一致**，本节只改期望值与校验项；已在 `/tmp/o4_replica.db` 影子副本实测执行通过）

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
       'AUDIT_CORRECTION_PENDING',            -- evaluation_method（非 CALIBRATED，避免被 admission 读取）
       NULL, NULL,                            -- turnover_value, net
       NULL, NULL,                            -- ic_recent, ic_6m
       '原行 id=1335/1336/1337 的 gates 全 true 系补录脚本硬编码；G5/G6/G7 从未执行
        （turnover_value/net/ic_decay/corr_ok 均 NULL）；原行结论字段按 R7 保留不改，
        仅 is_latest 置 0。G1-G3 数值见原行。',
       NULL, NULL, NULL,                      -- n_samples / cross_section_periods / min_period_n
       NULL,                                  -- window_end（置空：避免被 weight_adaptive:199 读取）
       '2026-12-22',                          -- decision_date
       'advice'                               -- level_tag
  FROM factor_validation_results
 WHERE id IN (1335, 1336, 1337)
   AND is_latest = 0;                        -- 只从刚降级的原行取 code/factor/holding_period

COMMIT;
```

**执行后实测行数（影子副本）**：`UPDATE` 影响 **3** 行；`INSERT` 新增 **3** 行（id 1968/1969/1970，`factor` 依次 `gtja191_171`/`alpha101_040`/`gtja191_144`，`source='audit_correction'`、`evaluation_method='AUDIT_CORRECTION_PENDING'`、`is_latest=1`、`passed=NULL`、`window_end=NULL`、`decision_date='2026-12-22'`）。表总行数 607 → **610**。

### ② 每条校验的**实库可达**期望值（**原 §二③ 的 (3.2)/(3.4) 期望值已作废，改为下表**）

> **列含义**：「必须相等 / 必须不等」= 该条是否为**硬验收判据**。标「必须相等 / 必须不等」的条目**不满足即写库单 FAIL**；标「必须相等（记录项）」的仅为**留痕对照**，不设否决。
> 所有期望值均为**本会话在影子副本上实测回填**（生产库同 schema 同数据），**非推演值**。

| 编号 | 校验项 | 可跑验证查询 | 实库可达期望值 | 判定 |
|---|---|---|---|---|
| **C1** | 原三行结论列一字未改（`gates`/`decay_note`/`passed`/`ic`/`rankic`/`icir`/`t_value`/`turnover_value`/`net`/`ic_decay`/`corr_ok`） | `SELECT id,passed,gates,ic,icir,t_value,turnover_value,net,ic_decay,corr_ok FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;` | id=1335 `passed=1`、`ic=0.030660275925312463`、`icir=0.6462949203789338`、`t_value=9.139990416927278`；id=1336 `passed=1`、`ic=0.036175909405138824`、`icir=0.5281070502831613`；id=1337 `passed=1`、`ic=0.047305487684330474`、`icir=0.5279961379007797`；三行 `gates` 仍为 7 项全 true 的原 JSON、`decay_note` 原字、`turnover_value`/`net`/`ic_decay`/`corr_ok` 仍 NULL | **必须相等**（与前置快照逐字段一致） |
| **C2** | 原三行 `is_latest` 已降级 | `SELECT id,is_latest FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;` | **0 / 0 / 0** | **必须相等** |
| **C3** | 新增更正行在位（**原 (3.2) 的「三行各 1 条」作废**，见下） | `SELECT id,factor,source,evaluation_method,is_latest,passed,window_end,decision_date FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING' ORDER BY id;` | **恰好 3 行**；`source='audit_correction'`、`is_latest=1`、`passed=NULL`、`window_end=NULL`、`decision_date='2026-12-22'`；`factor` 覆盖 `gtja191_171`/`alpha101_040`/`gtja191_144` 各一 | **必须相等** |
| **C4** | 更正行 `gates` 七项全 `"pending"`、无任何 `true` | `SELECT id,gates FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING';` | 3 行 `gates` 各含 `G1_IC_RankIC`/`G2_ICIR`/`G3_t`/`G6_valid_periods`/`G5_turnover`/`G6_IC_decay`/`G7_corr_neutral` **七项，值均为字符串 `"pending"`**；`gates` 中**不含** `true` | **必须相等**（且**必须 ≠** 含 `true`） |
| **C5** | **`passed=1` 硬编码信号已关停**（**原 (3.3) 保留、期望值不变**） | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144');` | **0**（改前为 3） | **必须相等** |
| **C6** | **`passed=1` 硬编码信号全库关停**（**新增加固项**） | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1;` | **0**（改前为 3；实测全库 `is_latest=1` 共 676 行，`passed` 分布为 NULL 650 / 0 共 23 / 1 共 3，**`passed=1` 仅这 3 行**） | **必须相等** |
| **C7** | **`admission` 读取方命中数**（**原 (3.4) 的「期望 0」作废**） | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144');` | **601**（改前为 604）——**601 是实库真相**：601 行是合法 AR-068 §Q2 滚动重算产物（`gates` 全 NULL、`passed` 全 NULL、`icir`/`window_end` 全部 NOT NULL），**不是硬编码补录行，不在更正范围** | **必须相等 = 601**（**不得**写 0；**必须 ≠ 604**） |
| **C8** | **`admission` 读取方每因子仍能取到数**（**新增项，取代原 (3.4) 的「不再命中」目标**） | `SELECT factor, COUNT(*) n, group_concat(DISTINCT evaluation_method) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | `gtja191_171`=201、`alpha101_040`=200、`gtja191_144`=200（合计 601）；每因子 `evaluation_method` 均含 `CALIBRATED_CROSS_SECTIONAL` | **必须 ≠ 0**（每因子必须 > 0） |
| **C9** | **`admission` DSCR 取数逐因子仍可解析**（**新增项，`icir` 非空保证 DSCR 不因本次改动失效**） | `SELECT factor, COUNT(*) n, SUM(icir IS NOT NULL) icir_nn FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | 每因子 `n = icir_nn`（040: 200/200、144: 200/200、171: 201/201）；**`icir` 无一行变 NULL**（`admission.py:110` 对 `icir IS NULL` 会跳过该因子） | **必须相等**（`n = icir_nn`） |
| **C10** | **`weight_adaptive` 取数链未断**（**新增项，A′ 的核心不变量**） | `SELECT factor, COUNT(*) n FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | 每因子 **> 0**（实测：171=203、040=201、144=201）；且 `window_end` 最大者分别为 `2026-10-14`/`2026-11-04`/`2026-11-04` | **必须 ≠ 0** |
| **C11** | **`weight_adaptive` 的 `as_of` 回溯取数未断**（**新增项，B 的真实断链点，A′ 下必须不断**） | `SELECT factor, COUNT(*) n FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND window_end <= '2026-09-30' AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | 每因子 **> 0**（实测三因子均能取到行，171 取 id=1357 `b3_pointintime`） | **必须 ≠ 0** |
| **C12** | **唯一索引未冲突**（**新增项**） | `PRAGMA integrity_check;`（或 `SELECT COUNT(*) FROM pragma_index_info('ux_fv_factor_hp_source_decision_date');`） | `integrity_check` = **ok**；`ux_fv_factor_hp_source_decision_date` 仍存在且 `pragma_index_info` 返回 **4** 行（factor/holding_period/source/decision_date）——新行 `window_end=NULL` 不在索引谓词 `WHERE window_end IS NOT NULL` 覆盖范围内，**不与任何行冲突** | **必须相等**（ok / 4） |
| **C13** | 库完整性 | `PRAGMA quick_check;` | **ok** | **必须相等** |

### ③ 原 §二③ 期望值的**逐条作废/改写对照表**（R7：保留原文，下表为更正后口径）

| 原编号 | 原期望值（原文保留） | **更正后期望值** | 处置 |
|---|---|---|---|
| (3.1) | 原行结论列完全一致 | **不变**（细化为 C1） | 保留 |
| (3.2) | 「三行各 1 条，evaluation_method = AUDIT_CORRECTION_PENDING」 | **原口径不成立**：改后每因子 `is_latest=1` 仍为 171=203 / 040=202 / 144=202 行（含 601 滚动重算行 + 3 条 `rolling_cross_sectional` 行 + 各 1 条新更正行）。**「三行各 1 条」只对 `evaluation_method='AUDIT_CORRECTION_PENDING'` 这一子集成立** | **改写为 C3 + C8** |
| (3.3) | `passed=1` 命中 = 0 | **不变**（细化为 C5，并加 C6 全库加固） | 保留 |
| (3.4) | `CALIBRATED_CROSS_SECTIONAL` 命中 = 0 | **必须改为 601**（改前 604）；**该条原期望值在实库不可达，会使写库单当场 FAIL** | **改写为 C7 + C8 + C9** |
| (3.5) | `quick_check` = ok | **不变**（并加 C12 唯一索引项） | 保留 |

### ④ 与 §一③「更正目标重述」的对应关系（闭环）

| 项 | 更正前表述 | 更正后表述 |
|---|---|---|
| O-4 更正目标 | 「admission 读取方不再命中」（不可达且表述错误） | **「关停 `passed=1` 硬编码信号 + 显式登记 G5/G6/G7 从未执行」** |
| 硬编码行（1335/1336/1337） | `is_latest=1` + `passed=1` + `gates` 全 true（对外呈现为「已过门禁」） | `is_latest=0`（历史保留、结论列一字不改）+ 新增 `passed=NULL`/`gates` 全 `"pending"` 的更正行 |
| 601 滚动重算行 | （原交付隐含在「admission 读取方不再命中」目标内） | **不在更正范围**；其 `gates` 全 NULL 即「六门未执行」的诚实记录；真实缺陷（缺 G5/G6 指标落库）**移交 DS-DEV-353（#682）O-1 取数口径治理** |

## §四 ④ 给 R11（SL-QA-131 · #5035）的取证指引（扩展范围 · 逐条）

> 复核对象：`交付-SL-AR-037-O3G5核查O4审计链裁定-架构.md` **+ 本 R7 更正节**。
> **复核纪律**：**不得采信本会话任何数字**——下列每条均须由测试/质量角色**自行只读复跑**（`python3 -I` + `file:data/fusiontrader.db?mode=ro`）；与本节数字不符 → 判 FAIL 并回报，不得沿用。

| # | 取证项 | 复核动作 | 判据 |
|---|---|---|---|
| **R-1** | **E1–E5 独立复跑** | 按 §一 表逐条复跑 E1（607 / 171=203、040=202、144=202）、E2（604 / 202/201/201）、E3（601）、E4（0）、E5（复核报告不存在） | 全部吻合 → PASS；任一不吻合 → **FAIL 并回报守门人** |
| **R-2** | **口径分母未混用** | 核对 607 / 604 / 601 / 3 四个数字的**分母定义**（607=三因子 `is_latest=1` 全量；604=排除 3 个硬编码 id；601=其中 `CALIBRATED_CROSS_SECTIONAL`；3=差额即 3 条 `rolling_cross_sectional` 行 id 1344/1345/1346） | 定义与 §一 一致 → PASS |
| **R-3** | **601 行不是硬编码行** | 抽查 ≥3 行 601 行，核对 `gates IS NULL`、`passed IS NULL`、`ic IS NULL`、`icir IS NOT NULL`、`window_end IS NOT NULL`、`source ∈ {b3_pointintime, rolling_icir}`；并核 `scripts/slde127_schema_backfill.py` :40-47 确实硬编码 `passed=1` 与 7 项 gates 全 true | 全部成立 → PASS（**若发现 601 行含 `gates` 全 true → 判 FAIL**） |
| **R-4** | **孪生行等值性** | 核对 id=1335/1346、1336/1344、1337/1345 三对「硬编码行 vs 同窗口滚动孪生行」的 `ic`/`rankic`/`icir`/`t_value`/`ic_win_rate`/`n_samples`/`cross_section_periods`/`window_end` **逐字段等值**，且差异仅在 `passed`（1 vs NULL）、`gates`（全 true vs G5/G6 为 `"pending"`）、`decision_date`（NULL vs 非 NULL）、`source` | 等值成立 → PASS；**该等值性证明「关停硬编码信号」不损失 G1–G3 数值**，是 A′ 的核心论据 |
| **R-5** | **原交付 (3.4) 期望值确为不可达** | 独立复算：改后三因子 `CALIBRATED_CROSS_SECTIONAL` 命中 = 601 ≠ 0 | 确认为 601 → PASS（**必须确认原文第 145 行「期望：0」确属错误**） |
| **R-6** | **原交付 (3.2) 期望值口径** | 独立复算：改后每因子 `is_latest=1` 总数 = 203/202/202，且其中 `AUDIT_CORRECTION_PENDING` 各 1 行 | 与 C3/C8 一致 → PASS |
| **R-7** | **SQL 可执行性** | 在**影子副本**（只读 URI `ATTACH` 抽行重建 + 同唯一索引）上执行 §三① 全文，核 `UPDATE` 影响 3 行、`INSERT` 新增 3 行、总行数 607→610 | 全部吻合 → PASS（**禁止在生产库执行**） |
| **R-8** | **C1–C13 逐条** | 在影子副本上逐条跑 §三② 的 13 条验证查询，核对期望值与「必须相等/必须不等」标注 | 全部吻合 → PASS；任一不吻合 → **FAIL 并指出条目号** |
| **R-9** | **结论列零改动** | 核 id=1335/1336/1337 的 `gates`/`decay_note`/`passed`/`ic`/`icir`/`t_value`/`turnover_value`/`net`/`ic_decay`/`corr_ok` 与**写前快照逐字段一致**（一字未改） | 一致 → PASS |
| **R-10** | **A′ 不变量** | 核 C8/C9/C10/C11 四条：每因子 `CALIBRATED` 命中 > 0、`icir` 无一行变 NULL、`weight_adaptive` 无条件取数与 `as_of='2026-09-30'` 回溯取数均不断 | 四条全通过 → PASS |
| **R-11** | **B 的断链论据已更正** | 独立核 B（604 行全置 0）后：无条件取数**仍可取到** 171@h5 id=1346（故守门人原「断链」表述不准确），但 `as_of='2026-09-30'` 回溯取数**确实断链**，且三因子 `CALIBRATED` 命中 → 0 | 与 §二② 表格一致 → PASS（**必须确认 B 仍被否决**） |
| **R-12** | **R3 未消耗** | 核本交付全过程零写库、零 `--official`、零判据改动、零 index 改动 | 全部成立 → PASS |
| **R-13** | **R7 形态正确** | 核原文 §一~§四 **一字未删**，更正内容以**追加节**形式落在文末并标「补充指令 AR-114 触发」 | 成立 → PASS |
| **R-14** | **601 行归属移交** | 核 §二④ 已把 601 行缺陷**明确移交 DS-DEV-353（#682）O-1**，且本交付**未**代立系统线单号、未改索引 | 成立 → PASS |
| **R-15** | **台账回合与取号** | 核台账新增回合号 = 当时最大回合 + 1（取号双查：索引 + `虚拟团队/流转/` 历史文件名），且回合内容与本节结论一致 | 一致 → PASS |

### 附：复核者可直接复用的只读探针骨架

```bash
# 全程只读；生产库零写入
python3 -I - <<'EOF'
import sqlite3
c = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
c.row_factory = sqlite3.Row
F3 = "('gtja191_171','alpha101_040','gtja191_144')"
def q(s): return c.execute(s).fetchall()
print("E1", q(f"SELECT factor,COUNT(*) n FROM factor_validation_results WHERE is_latest=1 AND factor IN {F3} GROUP BY 1"))
print("E2", q(f"SELECT factor,COUNT(*) n FROM factor_validation_results WHERE is_latest=1 AND factor IN {F3} AND id NOT IN (1335,1336,1337) GROUP BY 1"))
print("E3", q(f"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN {F3} AND id NOT IN (1335,1336,1337)"))
print("E4", q(f"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1"))
print("601行gates/passed/ic 非空数", q(f"SELECT SUM(gates IS NOT NULL),SUM(passed IS NOT NULL),SUM(ic IS NOT NULL),COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN {F3} AND id NOT IN (1335,1336,1337)"))
c.close()
EOF
```

## §五 交付边界自检（逐项对照补充指令 §二）

| 边界项 | 自检结果 |
|---|---|
| 零写库 | ✅ 生产库全程只读 URI，无写调用 |
| 零执行 SQL（生产库） | ✅ UPDATE/INSERT 仅在 `/tmp/o4_replica.db` 影子副本执行（生产库经 `mode=ro` `ATTACH` 抽行），生产库零写入 |
| 零 `--official` | ✅ 未跑 |
| R3 不消耗 | ✅ 未消耗（未开新样本外、未改判据、未跑 OOS） |
| 不改索引 | ✅ 索引 #5034/#5035 未改；系统线观察项只登记移交，不代立号 |
| 不派单 | ✅ `DS-DE-299` 由 PM 取号派出，本单不代立、不预取号 |
| 不写复核报告 | ✅ 本节 §四 为**给 R11 的取证指引**，非复核报告；R11 由测试/质量角色执行 |
| 不判 gate | ✅ 未判任何 gate |
| 不提交 git | ✅ 未 `git add` / `git commit`（结案由守门人） |
| 结论列一字不改 | ✅ C1 明列 11 个结论列逐字段比对；SQL 中原三行只改 `is_latest` |
| 策略线产物禁出现 DS- 前缀编号 | ⚠️ **本节出现 `DS-DE-299` / `DS-DEV-353`（#682）** —— **本节非策略线产物**：本件为 SL-AR-037 原交付件的补充更正节，**归线主体仍是策略线（SL-*）**；此处提及 DS-* 仅为**移交对象与单号对齐所必需**（DS-DEV-353 为已存在的系统线单号，非本单新立）。**若守门人认为策略线件不得出现 DS-* 字样，本节所有 DS-* 表述可由守门人在归线提交时改写为「系统线既有单（取号由 PM 负责）」，语义不变。** |

---

*架构（本会话 sess_b78d7ac2）· 2026-12-22 · R7 更正补口径（触发：补充指令 AR-114 / PM-1513）· SL-AR-037 · 零写库 · 零执行 SQL（生产库）· R3 未消耗 · 不提交 git（结案由守门人）*

---

## 附 · 本 R7 更正节的交付凭据（patch + MD5 · 同批导出）

| 项 | 值 |
|---|---|
| 交付件（本件） | `虚拟团队/流转/交付-SL-AR-037-O3G5核查O4审计链裁定-架构.md`（R7 更正节 §零~§五 + 本凭据节；**原文 202 行一字未删**） |
| 台账回合 | **AR-118**（取号双查：台账最大 AR-117、流转目录无 AR-118 文件名） |
| patch（2 文件全量增量） | `虚拟团队/流转/patch-SL-AR-037-AR118-R7更正补口径-架构.patch` |
| **校验值清单（sidecar）** | `虚拟团队/流转/交付凭据-SL-AR-037-AR118-架构.md` —— patch / 交付件 / 台账 三者的 MD5 与 size 统一登记于此（**交付件自身 MD5 无法内含于本文件，故外置 sidecar**；R11 取证以 sidecar 为准） |
| diff 统计 | `2 files changed, 295 insertions(+)`（**0 deletions** → 原文零删除，R7 形态合规；272 交付件 + 23 台账，与 sidecar §二 一致） |
| 落点判定 | 本工作区 `git-dir` == `git-common-dir`（`/home/super/workbuddy/fusion-trade` 仓库根主工作区）→ **即 PM 主仓**，`虚拟团队/流转/` 本身即权威落点；patch 同批导出便于 R11 独立比对 |
| 未提交 | **未 `git add` / 未 `git commit`**（结案提交由守门人归线执行） |
| 生产库写库 | **0 次**（全程 `mode=ro`；SQL 仅在 `/tmp/o4_replica.db` 影子副本执行，副本已用即弃） |

---

*架构（本会话 sess_b78d7ac2）· 2026-12-22 · AR-118 · R7 更正补口径（触发：补充指令 AR-114 / PM-1513）· 零写库 · R3 未消耗 · 不提交 git（结案由守门人）*

---
## R7 更正注记（守门人结案评审 · 2026-12-22 · AR-120 · 触发 SL-QA-131 §五 C-2/C-3）

> 原文一字未删；R11（SL-QA-131，PASS_WITH_CAVEAT）独立取证发现两处笔误，以本注记为准：

1. **§二④ 601 行 source 构成原文「598/3」笔误** → 亲测 **597/4**（`b3_pointintime` 597 + `rolling_icir` 4；与守门人 AR-119 亲核、R11 §二 E5 一致）；601 总数与「合法滚动重算、非硬编码」定性不变。
2. **§二④ 末段及 §三 SQL 注记 id「1339」笔误** → 实为 **id=1340**（`gtja191_171` 的 `rolling_icir` 孪生行）；1338/1340/1342/1343 四行 identity 归属不变。
3. **C10 期望值 203 → 202**（R11 §二 P-1 + 守门人 AR-119 双重裁定）：本交付件 §三③ C10「改后 171=203」为错值；1335 自身 icir/window_end 非空命中口径，改后可达值 **171=202 / 040=201 / 144=201**。**DS-DE-299 写库单的写后校验一律以 202 为准，不得用 203**。
4. 注记零写库、零执行、R3 未消耗、不新开单、不改派发件 mtime（R11.1 时序不破坏）。

---
*策略线守门人 · 2026-12-22 · AR-120 · SL-AR-037 结案评审 R7 注记（依 SL-QA-131 R11 报告 C-1/C-2/C-3）*
