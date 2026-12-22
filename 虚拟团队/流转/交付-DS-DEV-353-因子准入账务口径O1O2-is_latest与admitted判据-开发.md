# 交付：DS-DEV-353 · 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）· 开发

> **单号**：DS-DEV-353（索引 #682）｜**角色**：开发（DEV）｜**线**：系统线 DS-\*
> **交付时间**：2026-12-22（本回合）｜**派单基线**：`d5864b1`（= gitea master）｜**实测 HEAD**：`ed5acf8`
> **R11**：适用，预取 **DS-QA-334**（索引 #683）——本件为开发自述，**不构成 gate 判定**，分档权在 R11 复核人
> **回执落点**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-353.md`（按派单 §十④ **R7 更正注记 PM-1518** 读，非 `state/receipts/`）

---

## §〇 现场核实（派单 §十-4 要求的接手第一动作）

接手时工作区**已存在** 8 个文件的未提交改动（`src/` 5 + `tests/` 3）与 2 个新增文件，与派单 §十-4 所述「2026-12-22 13:20–13:29 时间戳」吻合。逐项核验归属：

| 核验项 | 结果 |
|---|---|
| 改动文件集合 | `src/data/storage.py`、`src/factors/{admission,cross_section,pipeline,validation_reader}.py`、`src/selection/engine.py`、`tests/test_{decision_date_ar068,factor_weight_adaptive,window_end_caliber,ds_dev_353_admission_caliber}.{py}` — **全部落在本单 O-1/O-2 范畴** |
| 改动内嵌标记 | diff 与新增文件头均含 `DS-DEV-353` 字样与 A1–A7 / R1–R6 判据引用 |
| 越界文件 | **零**：未含 `agents.yaml`、`orchestrator/`、`scripts/slde127_schema_backfill.py`（O-4 范畴）、任何 `SL-*` 策略线件、`data/` |
| 与既有 patch 件关系 | `patch-DS-DEV-353-…-开发.patch`（748 行，10 个 diff）与工作区 `git diff` **覆盖同一 10 文件**，内容一致 → 判定为**同一实现**（非他人改动误入） |

**结论**：该批未提交改动**即本单实现**。本回合据派单「补齐交付件 + patch + 回执」执行：完成 R11 前置实证（全量基线对照、A1–A7/R1–R6 独立复核、零写库取证），并对实现做了逐行审查；审查中发现的偏差全部在 §七 如实登记，未隐匿。

---

## §一 影响面声明

**改了（4 类）**：

1. **建表语句与实库对齐（O-1①）** — `src/data/storage.py`
   - `factor_validation_results` CREATE 补 4 列：`level_tag` / `holding_period` / `window_end` / `decision_date`；
   - `custom_factor_registry` CREATE 补 `holding_period`；
   - 新增 `migrate_schema` 幂等迁移守卫（`ALTER TABLE … ADD COLUMN`，缺列才加），`init_schema` 建表后调用。
2. **新增单一取数入口（O-1②）** — 新文件 `src/factors/validation_reader.py`
   - `select_latest_factor_validation()`（单行版）+ `select_latest_factor_validations()`（批量版）；
   - 只读 URI（`mode=ro` + `query_only=ON`），AR-068 §二 Q2 排序：`window_end DESC` → 静态(`post_close`)优先 → `ts DESC` → `id DESC`（末位兜底保证确定性）；
   - `as_of` 前视过滤按 `window_end ≤ as_of`；`window_end IS NULL` 未定窗口行不消费。
3. **写侧归档口径显式化 + 实质修复（O-1③）** — `admission.py` / `pipeline.py` / `cross_section.py`
   - `archive_all_latest` 的 SQL 由全局 `WHERE is_latest=1` 收窄为 `WHERE is_latest=1 AND source='post_close' AND decision_date IS NULL`，**不再连带归档滚动行**；
   - 三处归档写各自作用域在 docstring 显式写明（互不越界）。
4. **admitted 判据改 registry（O-2）** — `src/selection/engine.py`
   - `_factor_library_status` 由「存在 `passed=1`」改为「`custom_factor_registry` 有登记行」；
   - 返回词表仍只有 `admitted` / `pending`（§五-6 未扩散）；`not calibrated` caveat 前置保持。

**没改（明确声明）**：

- **未改任何数据**：生产库零写（见 §五）；`040` / `144` 的 `passed=1` 原值保持；未动 SL-DE-143 重建的 universe。
- **未新增表内每因子唯一约束**（A7 / §五-1）：`src/` 全仓 `grep UNIQUE` **零命中**；新建空库 `factor_validation_results` 索引集合为**空**。
- **未改 AR-068 既有实现**：`decision_date` 列、唯一索引 `ux_fv_factor_hp_source_decision_date`、引擎取数排序语义原样保留（§五-5）。
- **未改 `passed` 写值逻辑**（A3 附带）：写侧仍写 1。
- **未接入既有消费方**：`engine.load_icir_from_validation` / `pipeline` 仍走各自 SQL，未切换到 `validation_reader` → **见 §七-自曝-2**。

---

## §二 A1–A7 正向门槛逐条映射

| 判据 | 实现位置 | 实测结果 | 证据 |
|---|---|---|---|
| **A1** schema 对齐 | `storage.py` CREATE + `migrate_schema` | ✅ **通过**：新建空库 vs 实库列名集合**逐一相等** — `factor_validation_results` 29=29（缺`[]` 多`[]`）、`custom_factor_registry` 4=4（缺`[]` 多`[]`） | 本回合 `init_schema(tmp)` 后 `PRAGMA table_info` 双向对比；单测 `test_A1_new_db_schema_matches_prod_columns` |
| **A2** 幂等迁移 | `migrate_schema` 缺列守卫 | ✅ **通过**：缺列老库升级不报错、不重复加列；`init_schema` **连跑两次**结果一致 | 单测 `test_A2_idempotent_migration_old_db`；本回合 `init_schema(new); init_schema(new)` 无异常 |
| **A3** 取数唯一确定 | `validation_reader.py` | ✅ **判据字面满足**：函数级单一入口，`(factor, hp, source, as_of)` → 唯一一行；AR-068 优先级/as_of 前视/hp 不混用逐条实现。**旧断言零改动**（仅 `ROOT` 路径常量，见 §七-自曝-3），`test_decision_date_ar068.py` A1/B1/B2/C1–C4/D1 **全绿** | 单测 `test_A3_single_latest_reader_picks_by_ar068_priority`；全量对照中 ar068 用例 0 失败 |
| **A4** 写侧归档口径 | `archive_all_latest` SQL 收窄 + 三处 docstring | ✅ **通过（实质修复，非仅注释）**：全局归档不再连带滚动行 | 单测 `test_A4_archive_all_latest_keeps_rolling_rows`（静态+滚动共存场景，滚动行保持 `is_latest=1`） |
| **A5** admitted 改 registry | `engine._factor_library_status` | ✅ **通过**：判据为 `COUNT(*) FROM custom_factor_registry`。双向实证：**实库**（最新行 id=56 caveat 含 `not calibrated`）→ `pending`（前置保持，与派单「O-2 当前被 caveat 挡着不触发」一致）；**无 caveat 临时副本** → `admitted`（且 registry 仅 1 行 = `gtja191_171@h5`，effective 即该因子） | 本回合只读实跑 `_factor_library_status()` 两场景；单测 `test_A5_admitted_by_registry_not_passed` |
| **A6** 原值与不含 040/144 | 同上 | ✅ **通过**：实库 040/144 静态行 `source='post_close'`、`passed=1` **原值仍读出**；`custom_factor_registry`（列 `name/expr/ts/holding_period`，共 **1 行** `gtja191_171`）**不含** 040/144 → 不计入 admitted；词表未扩散 | 本回合只读 SQL 取证；单测 `test_A6_pool_scale_custom_count_from_registry` |
| **A7** 不新增表内唯一 | `storage.py` | ✅ **通过**：`grep -rn UNIQUE src/` **零命中**；新建空库索引集合为空；实库唯一索引仍仅 AR-068 既有 `ux_fv_factor_hp_source_decision_date` | 单测 `test_A7_no_new_per_factor_unique_constraint`（源码反查 + 空库索引检查） |

---

## §三 R1–R6 反例实测

| 反例 | 场景 | 实测 | 用例 |
|---|---|---|---|
| **R1** | registry 无行（含 040/144 `passed=1` 行存在） | → `pending`，不再「库里有 passed 就 admitted」 | `test_R1_empty_registry_is_pending` ✅ |
| **R2** | registry 有行 **且** caveat `not calibrated` | → 仍 `pending`（caveat 前置） | `test_R2_caveat_not_calibrated_preempts_registry` ✅ |
| **R3** | 040/144 `passed=1`、registry 无二者 | → 不计入 admitted；且 `passed` 原值未被改写 | `test_R3_passed_040_144_not_counted_as_admitted` ✅ |
| **R4** | 同因子多行 `is_latest=1`（静态 + 2 滚动，不同 `window_end`） | → 返回**唯一一行**且符合 AR-068 优先级，不返回 2 行、不随机 | `test_R4_multi_is_latest_rows_return_exactly_one_row` ✅ |
| **R5** | 代码新建空库 | → 列集合与实库一致（含 4 新列）、`custom_factor_registry` 含 `holding_period` | `test_R5_new_db_has_new_columns_and_registry_hp` ✅ |
| **R6** | 同因子 h5 / h20 | → 取数互斥，不跨 hp 合并 | `test_R6_holding_period_no_mix` ✅ |

**本单专项测试**：`tests/test_ds_dev_353_admission_caliber.py` → **13 passed**（A1–A7 七条 + R1–R6 六条，与派单判据一一对应）。

---

## §四 回归计数（§三-C 硬要求：与基线逐一对照）

同口径命令：`.venv/bin/python -m pytest tests -q --tb=no -rf -p no:cacheprovider`

| 项 | 基线（`git stash` 剔除本单改动，HEAD `ed5acf8`） | 含本单改动 | 差 |
|---|---|---|---|
| passed | 558 | **586** | +28 |
| failed | 27 | **23** | −4 |
| errors | 11 | **0** | −11 |
| skipped | 1 | 1 | 0 |
| 用时 | 616s | 586s | — |

- **新增失败 = 0**（两集合规范化后 `comm -13` 为**空**）→ §三-C 满足。
  - ⚠️ 方法学注记（如实登记）：首轮对比曾出现 4 条「疑似新增」，经查为**我方对比脚本缺陷**——基线清单未剥 ` - 原因` 后缀、改动后清单已剥，字符串不等造成假阳性。统一 `sed 's/ - .*$//'` 规范化后新增集合为空。对比口径以规范化版本为准。
- **本单顺带修复 4 条基线失败**（`storage.py` 建表补列 + 测试 `ROOT` 路径修复所致）：
  `test_decision_date_ar068.py::test_D1_prod_gate1_not_overridden_by_rolling`、
  `test_factor_weight_adaptive.py::test_07_read_only_no_sql_write_in_engine`、
  `test_factor_weight_adaptive.py::test_10_load_icir_from_validation`、
  `test_window_end_caliber.py::test_A8_real_calendar_prod_db`；
  另基线 11 条 errors（slim 库缺表 fixture）一并消除。23 = 27 − 4 自洽。
- **剩余 23 条全部为基线既有失败**，分布在本单**未触碰**的 9 个测试文件（`test_dsde139_exit_code` 3、`test_dsde141_tier_schema` 3、`test_ds_dev008_l2` 2、`test_ds_dev012_l2_mainboard` 1、`test_factor_weight_adaptive` 1、`test_factor_weight_engine` 1、`test_realtime_intraday` 5、`test_sl_dev027_alpha101_academic` 7）。抽样定性（本回合实测 traceback）：
  - `test_factor_weight_engine.py::test_10_no_sql_write_in_engine`、`test_ds_dev008_l2.py::test_no_db_write_in_realtime_modules` → `FileNotFoundError: D:/文档/WorkBuddy/FusionTrader/...`，**历史遗留硬编码 Windows 路径**，与本单代码无关；
  - `test_factor_weight_adaptive.py::test_05b_*` → 缺 `data/dsdev013/scores_before.json` 证据文件（AGENTS §二-6 注记该类旧副本已不存在）；
  - `test_07b_web_route_no_sql_write` → web 层 `factor_weights_snapshot` 路由缺失，属其他单范畴。

---

## §五 零写库取证

派单 §三-D 的 `git status data/` 判据**在本仓不可用**（AGENTS §二-2：`data/` 永不进 git，该命令恒为空），故改用**文件 mtime + 连接方式**双证：

| 证据 | 实测 |
|---|---|
| `data/fusiontrader.db` mtime | `2026-12-22 14:03:29` — **早于本会话开工（≈15:2x）**，本回合全程未改 |
| `data/fusiontrader.db-wal` / `-shm` mtime | `14:03:21` / `14:03:28` — 同上，未新增写入 |
| `data/store_str_minute_history.db` mtime | `2026-11-27 10:52:38` — 分钟库未触碰（AGENTS §一 全球唯一副本） |
| 本回合所有查库连接 | 一律 `file:...?mode=ro` URI；`validation_reader` 内部另置 `PRAGMA query_only=ON` |
| 单测隔离 | 13 项全部走 `tmp_path` 临时库，无 `data/` 路径依赖 |
| 副本位置 | 无 caveat 场景实证用 `tempfile.mkdtemp()`（`/tmp` 下），用后 `rmtree` 已清 |

`data/` 下今日唯一新增为 `data/.digest_seen.json`（mtime 15:30:01），经查写入方为 `scripts/_pending_digest.py`（编排管道机器态），**非本单产生**。

`python scripts/doc_maintenance_check.py` → **rc=0**，1 项 WARN（备份/git 同步：A 类审计证据未入库 + U 类未分类，含本单 patch），属常态且入库动作在 PM 侧。

---

## §六 三必答

1. **数据口径**：本单为**账务/取数口径**单，不改任何行情与因子数值口径。复权口径**未被触碰**——`adj_factor` / `level_tag` 语义按 AR-068 原样，未引入第三种复权口径（AGENTS §二-11 / §五-4）。`is_latest` 语义按 AR-068 §二 Q2 维持「多行共存合法」，本单只在**消费侧**收敛为唯一确定，**未**在表内强制每因子唯一。`holding_period` 双口径（h5/h20）取数互斥，不混合（SL-AR-009）。
2. **指标来源**：本单不产出收益/胜率类指标。所有可量化结论均来自**实测命令输出**：pytest 计数（§四）、`PRAGMA table_info` 列对照（§二-A1）、只读 SQL 取证（§二-A5/A6、§三-R3）、mtime 取证（§五）。凡派单给的数字与实测不符，以实测为准并在 §七 登记。
3. **未成交**：**不适用**。理由：本单为数据账务口径与代码层取数确定性改造，不含选股、下单、撮合、成交回放环节，无「应成交而未成交」对象。其**下游影响**是账务真实性——O-2 修好后 `factor_library_status` 不再把初筛 `passed=1` 冒充为准入，故未来选股结果里 `admitted` 标记的可信度提高；但本单**未改变任何历史选股结果**（生产库零写）。

---

## §七 如实登记（自曝项 / 偏差清单）

> 以下为必须让 R11 与 PM 看到的、不粉饰的部分。

1. **派单 §二-F1 的实库列数与实测不符**：派单写「实库 `factor_validation_results` 共 **30 列**」（`test_ds_dev_353_admission_caliber.py` docstring 亦沿用 30），本回合 `PRAGMA table_info` 实测为 **29 列**（`id … min_period_n` 25 列 + `level_tag`/`holding_period`/`window_end`/`decision_date` 4 列）。差异 1 列，疑为派单取证时把 `rowid` 或已删列计入。**判定影响**：A1 判据原文要求「与生产库列名集合逐一相等」，实测两侧集合**相等**，故 A1 通过不受影响；但**引用 F1 数字的场合须按 29 列读**。
2. **`validation_reader` 尚未接入既有消费方**（最重要的一条）：全仓 `grep` 显示引用 `validation_reader` / `select_latest_factor_validation` 的只有**本单新增测试**，生产代码中仅 `cross_section.py` 一句注释提及。即 `engine.load_icir_from_validation`、`pipeline` 仍各自写 SQL 取数，**「消费侧口径归一」只完成了「提供入口」这一半**。派单 A3 判据字面为「提供**单一取数入口**（函数级，供全仓消费）」，故按判据字面**通过**；但 §一-甲② 的「统一」语义尚未落地。**建议 PM 据本条派后续单**（把既有消费方逐个切至该入口，并保留 AR-068 引擎排序不变）。本单未擅自扩大改动面去接入，理由：接入 `engine` 会改 AR-068 既有实装路径，触发 §五-5「不得顺手重写」。
3. **改了 3 个测试文件的 `ROOT` 路径常量**（超出派单点名范围，主动登记）：`test_decision_date_ar068.py` / `test_factor_weight_adaptive.py` / `test_window_end_caliber.py` 原含硬编码 `D:/文档/WorkBuddy/FusionTrader`，Linux 工作区下这些用例**基线即 error/failed**，且派单 A3 要求「旧断言必须仍全绿」——不改路径则无法验证。改法为仅替换路径常量（`os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`），**断言零改动**。**代价**：路径修通后，`test_window_end_caliber.py::test_C5_prod_db_window_end_filter_runs` 从「根本跑不到」变为「跑到断言并失败」，见下条。
4. **C5 断言已过期，本单**未**改动它**：`test_C5` 断言 `load_icir_from_validation(prod, as_of="2026-09-01", hp="h5") == {}`，其前提是「prod 仅 12 行非空 `window_end`、最早 09-07」（写测试时 DE-159 只回填 9 行滚动）。**现状**：实库 `is_latest=1 且 window_end 非空` 已达 **607 行**，最早 `window_end = 2010-04-08`（`b3_pointintime` 逐月回填）。as_of=09-01 时实现返回 `gtja191_171 = 0.670987`，经查该行正是 `window_end=2026-08-07 ≤ 2026-09-01` 中最新一条 —— **实现行为符合 AR-068 语义，错在测试假设过期**。依 §七 零越权与「不改历史结论」，本单**保留该失败原样上报**，请 R11 裁定是返工修断言还是另单维护。
5. **`select_latest_factor_validations`（批量版）在不传 `holding_period` 时按 `factor` 归并**：同一因子若 h5/h20 双口径共存且调用方不指定 hp，只保留排序首行，理论上可跨口径。既有调用（含本单测试）均传 hp，故未触发；登记为**边界**，接入消费方时（§七-2）须强制 hp 参数或按 `(factor, hp)` 归并。
6. **`custom_factor_registry` 无 `admitted` 列**：派单 §一-O-2 措辞为「读 `registry.admitted`」，实库该表列为 `name/expr/ts/holding_period`，**无 admitted 布尔列**。实现据 §二-F4「列名须实核」按「**在 registry 登记一行即视为准入**」实现。若架构原意是 registry 需增设显式 `admitted` 列，则属表结构变更（本单未做，因 A1 判据要求与实库列集合**相等**，加列反而会破坏 A1）。请 R11 确认判据语义。
7. **对比脚本首轮假阳性**：见 §四 方法学注记，属本回合取证过程缺陷，已修正，不影响代码结论。
8. **本单未做 apply / 未入库**：依 §七-2，patch 只导出到 `虚拟团队/流转/`，由 PM 结案时 apply。

---

## §八 MD5 表

| 文件 | MD5 |
|---|---|
| `src/data/storage.py` | `1d1bcf7fd4813fe3f75108c489f59c75` |
| `src/factors/admission.py` | `22a1512bf50880f899d99ae19fbc0ee0` |
| `src/factors/cross_section.py` | `4fb1f410993ff03c214496f93a26b639` |
| `src/factors/pipeline.py` | `8938ea5e126b6abe24f3a94ac3f58519` |
| `src/factors/validation_reader.py` | `9f5f0f24ab7678d5cfc09ec08fad838c` |
| `src/selection/engine.py` | `3e45b4a4d3cf91ecd60fd9d0e2e1baec` |
| `tests/test_decision_date_ar068.py` | `7f0b5ea2d64cc8d3740fb0681a242a28` |
| `tests/test_factor_weight_adaptive.py` | `e2ae1b778d687cd32933a0b474d1a1c1` |
| `tests/test_window_end_caliber.py` | `a35163edcc2a35143ce1eecbd7c634ba` |
| `tests/test_ds_dev_353_admission_caliber.py` | `bf04bc54d69399c6a36612f3e95aa58a` |
| `patch-DS-DEV-353-…-开发.patch` | `b73d0214cf07b6c5e86103c1d1ba4953` |

**patch 核验说明**：本回合用 `git add -N`（仅 intent-to-add，随即 `git reset` 复原，索引已验证为空）重导一份 `git diff -- src tests`，与既有 patch 做**逐文件段严格比对** → 两侧各 10 段、**10/10 段内容完全相同**，唯一差异是段落排列顺序（既有 patch 把两个新增文件附在末尾）。判定：既有 patch 内容有效、与工作区一致，**未重导覆盖**。`git status data/` 与主库 mtime 在交付件写完后再测仍为 `14:03:29`，零写库最终确认。

---

## §九 自述达成情况（非 gate 判定）

| 栏 | 自述 |
|---|---|
| A1–A7 | 7/7 判据字面满足；A3 附 §七-2 范围性偏差（入口已提供、消费方未接入） |
| R1–R6 | 6/6 实测通过 |
| 全量新增失败 | **0**（基线 27 → 现 23，修复 4，规范化集合差为空） |
| 零写库 | 成立（mtime + 只读 URI + tmp_path 三重证据） |
| 未越权 | 未写复核/粗评件、未改索引状态列、未改台账、未 apply、未碰 `agents.yaml`/`orchestrator` 逻辑/`SL-*`/`slde127_schema_backfill.py` |

**留给 R11（DS-QA-334）的四个待裁点**：§七-2 接入范围是否算 O-1② 未完、§七-4 C5 过期断言处置、§七-6 registry admitted 语义、§七-1 派单 30 列口径更正。

**最终分档由 R11 独立复核裁定**；开发不自判 PASS。
