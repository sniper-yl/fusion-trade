# 派单：DS-DE-299 · O-4 审计链更正写库执行（A′ 方案 · factor_validation_results 三行降级 + 三条审计占位行）

> **单号**：DS-DE-299
> **索引**：#688（系统线任务表；#687 已被 DS-QA-336 预取占用，本单取 #688，R11 取 #689）
> **台账回合**：PM-1520（派发）　**承接角色**：数据工程　**派发角色**：PM
> **任务性质**：新派单 · 写库执行单（策略线裁定已结案、系统线落地执行）
> **派发时间**：2026-12-22　**优先级**：P1（审计链真实性缺口：`passed=1` 硬编码信号仍在对外呈现「已过门禁」）
> **立项依据（两件，均已在库）**：
> 1. `虚拟团队/流转/交付-SL-AR-037-O3G5核查O4审计链裁定-架构.md`（474 行 = 原文 202 + R7 更正节；**正文末尾两段 R7 注记口径优先于正文**）
> 2. `虚拟团队/流转/复核报告-SL-QA-131-SL-AR-037-O3G5O4独立复核-测试质量.md`（R11，PASS_WITH_CAVEAT，§五 C-1/C-2/C-3）
> **上游结案**：SL-AR-037（#5034）+ SL-QA-131（#5035）已于 **AR-120 结案**（commit `d3be65b`）
> **R11 适用**：是（写库 + 阈值/判据裁定）→ **R11 预取 DS-QA-337（索引 #689）**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-22 |
| 读索引实行 | 系统线表无 `DS-DE-299` 行、无同主题在办单（O-4 写库）；`DS-DE` 号实至 297，298 为已撤误立号不复用，299 由 PM-1513 定 | PM / 2026-12-22 |
| 读台账最新回合 | AR-119（R7 注记验收 + C10 差一登记）、AR-120（#5034/#5035 结案 + 明确「下游解锁 DS-DE-299」）、PM-1519（dev 通道切换）为最近三回合；PM 号水位 1519 | PM / 2026-12-22 |
| 读交付件 mtime | 交付件 15:2x 之后落 R7 注记；复核报告 mtime 晚于派单/交付（R11.1 时序成立） | PM / 2026-12-22 |
| 三源一致性 | 索引（#5034/#5035=结案）＝台账（AR-120）＝交付件/复核报告在盘，**一致** | PM / 2026-12-22 |
| 流程前置 | PM-1513 §二 裁定「SL-QA-131 出具 PASS 前不得派本单」→ **AR-120 已满足** | PM / 2026-12-22 |

> **派单人确认**：以上核查全部完成，三源一致，同意派单。
> **派单人/时间**：PM / 2026-12-22

---

## §一 任务目标

**背景一行**：策略线 SL-AR-037（#5034）+ SL-QA-131（#5035）已于 AR-120 结案（commit `d3be65b`），R11 结论 PASS_WITH_CAVEAT，O-4 裁定 A′ 的写后校验期望已由守门人 AR-119 与 R11 QA-333 **双重亲测**校正（C10=202），**本单是系统线在该链条上唯一剩余动作**。

**目标**：按交付件 §三③ ① 的完整 SQL，对生产库 `data/fusiontrader.db` 执行 A′ 方案——把三条**硬编码补录行**（`id` 1335/1336/1337）的 `is_latest` 降为 0（**结论列一字不改**），并新增三条 `evaluation_method='AUDIT_CORRECTION_PENDING'` 的**审计占位行**承载真实状态（G5/G6/G7 = pending、`passed=NULL`），使「`passed=1` 硬编码信号」在准入/权重读取面上彻底关停，同时显式登记「G5/G6/G7 从未执行」。

**不要做的事（写清楚，避免跑偏）**：
- 这不是「修数据错误」，是「补审计链」——原行结论字段是**历史事实，按 R7 保留不改**，只改状态列。
- **不要**试图让 `admission` 读取方「不再命中」（那是原交付 §二③ (3.4) 的**不可达期望值**，已作废，见 §三 C7）。
- **不要**顺手治理 601 行滚动重算产物（`gates`/`passed` 全 NULL、缺 G5/G6 指标落库）——那是 **DS-DEV-353（#682）O-1 取数口径治理**的范围。

---

## §二 执行对象（写死，不得扩缩）

### a. 仅两个动作，SQL 以交付件 §三③ ① 原文为准

1. **UPDATE**：`id ∈ {1335,1336,1337}` 的 `is_latest` → `0`（**只动这一列，不得动 `passed`/`gates`/`decay_note`/任何指标列**）。
2. **INSERT**：从刚降级的原行取 `code`/`factor`/`holding_period`，新增 **3 行** `evaluation_method='AUDIT_CORRECTION_PENDING'`、`source='audit_correction'`、`is_latest=1`、`passed=NULL`、`window_end=NULL`、`decision_date='2026-12-22'`、`level_tag='advice'`、`gates` 七项全 `"pending"`。

**SQL 原文（复制自交付件 §三③ ①，本单不改一个字符；执行前请自行与交付件逐字核对）**：

```sql
-- ── 0) 前置（R7 修订注记 2026-12-06）：写库前统一快照，禁 cp ──
--   python scripts/db_snapshot.py …（见 §四 c-1，实际调用形态以本单为准）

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

### a-R7 口径更正（本派单新增，**执行前必读**）

| # | 原口径（交付件/台账 AR-119 的写法） | **本单更正（PM-1520 只读实测）** | 影响 |
|---|---|---|---|
| **R7-1** | 「INSERT 列表 **27 列**，全为实列」 | **实为 28 列**（`ts,code,factor,holding_period,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n,window_end,decision_date,level_tag`），SELECT 侧同为 28 项。表共 29 列（含自增 `id`），**28 列全为实列、表无 `status` 列**。PM 已在 `/tmp` 影子库按 28 列实跑通过（`INSERT` 3 行、`id` 1968/1969/1970）。 | **照抄原文即可**，不要因「27 列」字样去删列——删任一列都会列数/值数不匹配而报错。 |
| **R7-2** | 交付件 §三③ ① 末段「表总行数 **607 → 610**」 | **607 是「三因子 `is_latest=1` 行数」，不是表总行数**。表总行数实测 **1941 → 1944**；三因子 `is_latest=1` 改前 607 → 改后**仍 607**（降 3 行 + 增 3 行，净零）。 | 校验时**不要把「三因子 is_latest=1 仍=607」当成写库失败**——这是 A′ 的正常形态。 |
| **R7-3** | 601 行 source 构成「598/3」（原文） | **597/4**（`b3_pointintime` 597 + `rolling_icir` 4）——与 R11 §二 E5、守门人 AR-119 亲核、交付件末尾 R7 注记 ① 一致。PM 只读实测复现。 | 仅留痕对照，非硬判据。 |

---

## §三 写后校验期望值（C1–C13 · 以交付件 §三③ ② 为准，**C10 以 202 为准，禁 203**）

> **总纪律**：下列期望值由 PM-1520 在 `/tmp/de299_rehearsal.db`（只读抽行重建的影子库）**实跑 A′ SQL 后逐条取回**，非推演。生产库同 schema 同数据。交付件须给出**每条的可跑命令 + 实际输出**，不得只写「全部通过」。

| 编号 | 校验项 | 可跑验证查询（`file:data/fusiontrader.db?mode=ro`） | **实库可达期望值** | 判定 |
|---|---|---|---|---|
| **C1** | 原三行结论列一字未改 | `SELECT id,passed,gates,ic,rankic,icir,t_value,turnover_value,net,ic_decay,corr_ok FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;` | id=1335 `passed=1`/`ic=0.030660275925312463`/`icir=0.6462949203789338`/`t_value=9.139990416927278`；id=1336 `passed=1`/`ic=0.036175909405138824`/`icir=0.5281070502831613`/`t_value=7.468561528952968`；id=1337 `passed=1`/`ic=0.047305487684330474`/`icir=0.5279961379007797`/`t_value=7.466992990998976`；三行 `gates` 仍为原 7 项全 `true` 的 JSON、`decay_note` 原字、`turnover_value`/`net`/`ic_decay`/`corr_ok` 仍 NULL | **必须相等**（须与写前快照逐字段一致） |
| **C2** | 原三行 `is_latest` 已降级 | `SELECT id,is_latest FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;` | **0 / 0 / 0** | **必须相等** |
| **C3** | 新增更正行在位 | `SELECT id,factor,source,evaluation_method,is_latest,passed,window_end,decision_date FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING' ORDER BY id;` | **恰好 3 行**（影子库实测 id=1968/1969/1970；生产库自增起点可能不同，**以行数 + 字段为准，不以 id 值为判据**）；`source='audit_correction'`、`is_latest=1`、`passed=NULL`、`window_end=NULL`、`decision_date='2026-12-22'`；`factor` 覆盖 `gtja191_171`/`alpha101_040`/`gtja191_144` 各一 | **必须相等** |
| **C4** | 更正行 `gates` 七项全 `"pending"`、无任何 `true` | `SELECT id,gates FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING';` | 3 行各含 `G1_IC_RankIC`/`G2_ICIR`/`G3_t`/`G6_valid_periods`/`G5_turnover`/`G6_IC_decay`/`G7_corr_neutral` **七项且值均为字符串 `"pending"`**；`gates` 中**不含** `true` | **必须相等**（且**必须 ≠** 含 `true`） |
| **C5** | `passed=1` 硬编码信号已关停 | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144');` | **0**（改前 3） | **必须相等** |
| **C6** | `passed=1` 全库关停（加固项） | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1;` | **0**（改前 3；改前全库 `is_latest=1` 676 行，`passed` 分布 NULL 650 / 0 共 23 / 1 共 3） | **必须相等** |
| **C7** | `admission` 读取方命中数（**原 (3.4)「期望 0」已作废**） | `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144');` | **601**（改前 604）——601 是合法 AR-068 §Q2 滚动重算产物（`gates` 全 NULL、`passed` 全 NULL、`icir`/`window_end` 全 NOT NULL），**不在更正范围** | **必须相等 = 601**（**不得写 0**；**必须 ≠ 604**） |
| **C8** | `admission` 每因子仍能取到数 | `SELECT factor,COUNT(*) n,group_concat(DISTINCT evaluation_method) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | **`gtja191_171`=201 / `alpha101_040`=200 / `gtja191_144`=200**（合计 601）；每因子 `evaluation_method` 均含 `CALIBRATED_CROSS_SECTIONAL` | **必须 ≠ 0**（每因子 > 0） |
| **C9** | `admission` DSCR 逐因子仍可解析（`icir` 非空） | `SELECT factor,COUNT(*) n,SUM(icir IS NOT NULL) icir_nn FROM … GROUP BY factor;`（同上 WHERE） | 每因子 `n = icir_nn`（171: 201/201、040: 200/200、144: 200/200） | **必须相等**（`n = icir_nn`） |
| **C10** | `weight_adaptive` 取数链未断（A′ 核心不变量） | `SELECT factor,COUNT(*) n FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;` | 每因子 **> 0**；**改后亲测 = `gtja191_171`=202 / `alpha101_040`=201 / `gtja191_144`=201**（改前 203/202/202）；`window_end` 最大者分别为 `2026-10-14`/`2026-11-04`/`2026-11-04` | **必须 ≠ 0**；**若填期望值须写 202/201/201，禁写 203/202/202** |
| **C11** | `weight_adaptive` 的 `as_of` 回溯取数未断（B 的真实断链点） | `… AND window_end <= '2026-09-30' …`（同上 WHERE + 该条件） | 每因子 **> 0**（实测 171=199 / 040=200 / 144=200，与守门人 AR-119 同值） | **必须 ≠ 0** |
| **C12** | 唯一索引未冲突 | `PRAGMA integrity_check;` + `SELECT COUNT(*) FROM pragma_index_info('ux_fv_factor_hp_source_decision_date');` | `integrity_check` = **ok**；索引仍存在且 `pragma_index_info` 返回 **4** 行（新行 `window_end=NULL` 不在索引谓词 `WHERE window_end IS NOT NULL` 覆盖内，不与任何行冲突） | **必须相等**（ok / 4） |
| **C13** | 库完整性 | `PRAGMA quick_check;` | **ok** | **必须相等** |
| **C14（本单新增加固）** | 表总行数 / 三因子 `is_latest=1` 计数（R7-2 口径） | `SELECT COUNT(*) FROM factor_validation_results;` + `SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144');` | 表总行数 **1941 → 1944（+3）**；三因子 `is_latest=1` **607 → 607（净零）** | **必须相等**（表 +3；三因子仍 607） |

---

## §四 写库纪律（c · 逐条硬约束，违反即返工）

**c-1 写前必须快照，且只能走统一助手**
```bash
# 在仓库根执行；禁止 cp / shutil.copy2 / sqlite3 .backup 手搓
.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "scripts")
from db_snapshot import snapshot
p = snapshot("data/fusiontrader.db", "data", prefix="backup_dsde299", keep=2, verify=True)
print("快照:", p)
PY
```
- **⚠️ R7-4（本单更正）**：`scripts/db_snapshot.py` 的 `__main__` **只支持 `--selftest`**（无 CLI 快照参数），所以 `python scripts/db_snapshot.py data/fusiontrader.db --keep 2` 会打印用法并 `exit 1`。**正确调用是上面的 `snapshot(...)` API 形态**（与 DS-DE-285/286/289-A/291/293 历史实践一致）。
- 交付件须登记：快照文件名 / size / `quick_check` 结果 / 同族保留份数（keep=2 轮转生效）。
- 快照目录：`data/`（`data/` 永不进 git，本单不得 `git add data/`）。

**c-2 事务**：`BEGIN IMMEDIATE; … COMMIT;`（SQL 原文已含）。异常即 `ROLLBACK`，不得留下半提交。

**c-3 写后**：`PRAGMA quick_check;` = ok，并**在交付件内附回滚 SQL**（写死，供结案后任何时点可用）：
```sql
BEGIN IMMEDIATE;
UPDATE factor_validation_results SET is_latest = 1 WHERE id IN (1335,1336,1337);
DELETE FROM factor_validation_results
 WHERE evaluation_method = 'AUDIT_CORRECTION_PENDING'
   AND decision_date = '2026-12-22'
   AND ts >= '<写库时刻，精确到秒，回填>';
COMMIT;
```
> 回滚 SQL 的 `ts >=` 条件用于防止误删将来别单产生的同名 `evaluation_method` 行；本单执行前该表 `AUDIT_CORRECTION_PENDING` 行数 = **0**（PM 只读实测）。

**c-4 并发**：本单为单表短事务，**不得**占用 / 阻塞 `daily_chain` / `proc_lock`；若发现 20:00 后的每日链在跑，**等其结束再写**，不得并写。

**c-5 只读取证**：所有校验查询一律 `file:data/fusiontrader.db?mode=ro&immutable=1`（或 `mode=ro`）；**禁**对生产库跑 `PRAGMA integrity_check` 之外的任何写型 PRAGMA。

---

## §五 红线（d · 逐条，命中即停手）

1. **禁用 `patch-SL-AR-037-AR118-R7更正补口径-架构.patch` 的台账域**。该域会在台账重复插入 AR-118 回合——AR-119 已裁定「R11/下游禁用该 patch 台账域」（再 apply 即重复回合）；本单**不 apply 该 patch**。其交付件域可作基线证据参照，但**交付件现已在库，无需 apply**。
2. **不得改动 `data/` 下的库文件除 `data/fusiontrader.db` 与快照外**；`data/store_str_minute_history.db` **零触碰**（禁改动 / 禁全表扫 / 禁 `integrity_check` / 禁 `count(*)`）。
3. **不得引入第三套复权口径**（R11 红线口径；本单不涉 `adj_factor`，但禁止顺手改）。
4. **不得顺手治理 601 行**（`gates`/`passed` 全 NULL、缺 G5/G6 指标落库）——归 DS-DEV-353（#682）O-1。
5. **不得改 `LOCKED_CONFIG` / `config-sha`**；不得改 `src/`、`web/`、`tests/`、`orchestrator/`（本单零代码改动）。
6. **不得 `git add .` / `git add -A`**；未跟踪文件逐个点名。
7. **不消耗 R3**；不执行 `--official`。

---

## §六 归属（e）与编号

| 项 | 内容 |
|---|---|
| 归属线 | **系统线（DS-\*）**——由 PM 立、PM 入库；交付件前缀 `交付-DS-DE-299-…-数据工程.md` |
| 本单产出 | 生产库 2 动作（UPDATE 3 行 + INSERT 3 行）+ 写前快照 1 份 + 交付件 1 份（含 C1–C14 实测输出 + 回滚 SQL + 快照登记） |
| R11 | **适用**（写库 + 判据裁定）→ 预取 **DS-QA-337（索引 #689）**；取号双查：台账无 `DS-QA-337`、流转目录无 `DS-QA-337` 文件名（PM 2026-12-22 实测均 0） |
| 台账回合 | 数据工程自取 `DE-*` 线回合号（取号双查：台账头 + 流转目录文件名）；PM 派发回合 = **PM-1520** |
| 索引 | **#688**（系统线任务表；#687 已由 DS-QA-336 预取占用，故本单 + R11 顺延至 #688/#689） |

**结案回合下界：PM-1520 已被本回合占用 → ≥PM-1521**；此后按「台账最大 PM 号 +1」取，不再逐回合改号。

---

## §七 交付物与取证

1. **交付件**：`虚拟团队/流转/交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`
   - 必含：**三个必答声明**（`数据口径声明` / `指标来源声明` / `未成交` 字面量）；
   - 必含：快照登记（文件名 / size / `quick_check` / keep 轮转）；
   - 必含：**C1–C14 逐条「命令 + 实际输出」**（贴原始输出，不得只写「通过」）；
   - 必含：回滚 SQL 原文（§四 c-3）；
   - 必含：写库前后对照（表总行数 1941→1944、三因子 `is_latest=1` 607→607、`passed=1` 3→0、`CALIBRATED_CROSS_SECTIONAL` 604→601）。
2. **台账回合**：DE 线自取号，记「写库动作 + 校验结果 + 快照 + 回滚 SQL 位置」。
3. **回执**：`sessions/de/DONE_DS-DE-299.md`（**落点口径**：`sessions/<role>/` 是投递点，`state/receipts/` 是收取后归档目录——见 PM-1518 认定⑤）。
4. **不做**：本单**无代码改动**，故不出 patch；若实际产生任何非 `data/` 改动，须如实登记并说明理由。

---

## §八 反例门槛（§三-B 硬门槛 · 三条全过才算交付）

| # | 反例输入（怎么造） | 期望行为（必须拒绝 / 告警 / 不落盘） |
|---|---|---|
| **R1** | 把 `UPDATE` 的 `WHERE` 放宽为 `id IN (1335,1336,1337)` 并去掉 `AND is_latest = 1`，在**影子库**重跑两遍 | 第二遍影响 0 行（幂等）；**且**不得把 `passed`/`gates` 改掉（C1 仍相等）。生产库**不得**做此实验。 |
| **R2** | 故意把 `INSERT` 的 `passed` 从 `NULL` 改成 `1`，在**影子库**跑后查 C5/C6 | C5 与 C6 **均 ≠ 0** → 证明 C5/C6 是**真判据**（会失败），而非恒真断言。实验后影子库弃用，**不得**在生产库试。 |
| **R3** | 对 `id ∈ {1335,1336,1337}` 之外的行（如 601 行中任一 `b3_pointintime` 行、或孪生行 1344/1345/1346）执行 `is_latest=0`，在**影子库**查 C7/C8/C10 | C7 **≠ 601**、C8 某因子下降、C10 下降 → 证明本单的 UPDATE 范围**精确**、越界会被 C7/C8 抓住。实验后弃用影子库。 |

**判定**：三条全过（每条附命令 + 输出 + 「实验在 `/tmp` 影子库、生产库零触碰」声明）才算交付；任一未验 = 交付不完整，PM 不予入库。

---

## §九 零越权边界

- 本单**只做 §二 两动作**；不得扩到 601 行治理、不得扩到其他 `factor`/`evaluation_method`、不得改 schema。
- 不判 gate、不写复核报告（那是 R11 DS-QA-337 的事）。
- 不碰 `SL-*` 件；不代策略线立号。
- 不改索引 / 台账他线内容；索引状态推进由 PM 做。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM） |
| 判定依据 | 文件前缀 `DS-*`；交付物为系统线写库执行 + 交付件，不触验证层 gate 裁定 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 结案 commit 编号 | PM 线（结案评审回合号 ≥**PM-1521**） |
| R11 编号 | **DS-QA-337**（索引 #689） |

### ③ 结案判据（验收通过硬条件）
- [ ] C1–C14 全部满足（C10 期望 202/201/201，**禁 203**）
- [ ] 快照合规（`snapshot()` API + `keep=2` + `quick_check=ok`）
- [ ] 回滚 SQL 在交付件内可复现
- [ ] 反例门槛 R1–R3 全过
- [ ] R11 DS-QA-337 PASS

### ④ 交付物文件边界（结案 commit 时**只 add 这些**，禁 `add .` / `add -A`）
- `虚拟团队/流转/交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`
- `虚拟团队/流转/派单-DS-DE-299-O4审计链更正写库执行-数据工程.md`
- `虚拟团队/流转/复核报告-DS-QA-337-*.md`（R11 产出）
- `虚拟团队/05-台账.md`（PM 结案回合 + DE 回合）
- `虚拟团队/流转/00-任务闭环索引.md`（#688/#689 状态推进）
- `虚拟团队/流转/01-任务变更流水.md`
- **禁**：`data/` 下任何文件（含快照）、`src/`、`web/`、`tests/`、`orchestrator/`

---

## §十一 依据

1. `虚拟团队/流转/交付-SL-AR-037-O3G5核查O4审计链裁定-架构.md` §二② A′ 裁定、§三③ ① SQL + ② C1–C13 期望、末尾 R7 注记 1–3（**注记口径优先**）
2. `虚拟团队/流转/复核报告-SL-QA-131-SL-AR-037-O3G5O4独立复核-测试质量.md` §二 P-1 独立复跑、§五 C-1/C-2/C-3
3. 台账 AR-119（C10 差一登记 + patch 台账域禁用裁定）、AR-120（#5034/#5035 结案 + 下游解锁）、PM-1513（取号更正 DS-DE-299）
4. `AGENTS.md` §二 硬规矩 2/3/6；`纲领/04-红线与约束.md`；`纲领/03-开发规范.md` §六 + §⑥-A

---

*PM（本会话） · 2026-12-22 · PM-1520 · DS-DE-299 派单（O-4 审计链更正写库执行）· 上游 #5034/#5035 已于 AR-120 结案 · 期望值经 `/tmp` 影子库实跑校正（C10=202/201/201、表 1941→1944、三因子 is_latest=1 607→607）· 三处 R7 口径更正（27→28 列 / 607 非表总行数 / db_snapshot 无 CLI）*
