# 派单：DS-DEV-353 · 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改按 registry）· 开发

> **📌 口径分歧提示（PM 立单时发现，必读）**：用户提示词对 O-1 的验收写法是「唯一 latest 语义」，但**架构已有正式裁定与之一部分相反**——`裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（台账 AR-068）§二 Q2 明确：**「修正引擎取数语义，不改 is_latest 唯一性约束」「多行共存（静态 gate1 + N 条滚动）均合法，不应强制每因子仅一行 is_latest」「无需改 is_latest 写入逻辑」**。本单据此把 O-1 实现为 **「消费侧取数唯一确定」**（同一查询上下文必得唯一一行），**不实现表内每因子唯一约束**。若用户真实意图是「表内强制唯一」，须先由架构改判（另单），本单不自行扩大。

> **单号**：DS-DEV-353　**索引**：#682（系统线，PM 取号）　**台账回合**：PM-1512（派发）
> **派发角色**：PM（系统线）　**承接角色**：开发　**任务性质**：代码改动（O-1 + O-2 合并范畴单）
> **来源**：守门人 AR-111《观察项登记-系统线O1O2O4待PM立项-守门人.md》§一（移交 PM 立项权）；PM 对账结论 §四 O-1/O-2
> **立单时间**：2026-12-22　**优先级**：P1（O-2 当前被 caveat 挡着不触发，但一旦 universe 装齐即误判；O-1 是审计链基础）
> **基线**：`d5864b1`（= gitea master）　**R11**：适用，预取 **DS-QA-334**　**结案回合**：预取 **PM-1513**
> **提示词**：见会话正文（场景 B）

> **⚠️ R7 更正注记（2026-12-22 PM-1518，**口径优先于 §六**）**：**回执落点 = `orchestrator/v1/sessions/dev/DONE_DS-DEV-353.md`**（与 `sessions/dev/PENDING_DS-DEV-353.md` 一致）。§六 写的 `orchestrator/v1/state/receipts/DONE_*.md` 是**骨架收取通过后的归档目录**（`v1bridge.collect` 收取时自己 `_move_keep` 过去），投到那里 `locate` **看不见**（只扫 `sessions/<role>/`）→ 回执等于没交、卡片会停在 `dev`。front-matter 必含 `task_id` / `stage: dev` / `role: dev`（`stage` 取 `orchestrator.py board` 显示的该单当前阶段；本单当前为 `dev`）。

> **⚠️ R7 追加注记（2026-12-22 PM-1519，执行通道变更）**：`config/agents.yaml` 的 `roles.dev.adapters` 已临时只留 `fs_queue`，骨架**不再自动投递**本单（`zcode_oneshot` 与本机常驻 GUI 开发会话并发时挂在启动阶段、零模型请求）。本单改由 **GUI 常驻开发会话**（`state/agents_runtime.json` 的 `dev.zcode_app = sess_23a54d25-…`）单通道执行——该会话 15:14 已产出 `patch-DS-DEV-353-*.patch`（10 files changed, 567 insertions(+), 20 deletions(-)，`git apply --check` rc=0）。**待办：补交付件 + 回执**（回执按上面注记的落点与 front-matter 口径）。**结案回合下界：PM-1519 已被本回合占用 → ≥PM-1520；此后按「台账最大 PM 号 +1」取，不再逐回合改号。**

---

## §零 前置状态核实确认（PM 已核）

- [x] 白名单检查：DS-DEV-353 不在白名单，无需三读一核
- [x] 索引已读：系统线非结案在办 = DS-DEV-314（已派发）/ DS-DEV-315、DS-DE-295、DS-DEV-350（暂缓）/ DS-DEV-352（待复核）/ DS-QA-333（已派发）→ **无同主题在办单**
- [x] 台账已读：PM-1511（最近回合）、AR-104（O-1~O-4 登记）、AR-111（移交 PM）
- [x] 观察项登记件已读：守门人 §一 O-1/O-2 归属=开发（系统线），立项权在 PM
- [x] 取号实测：`DS-DEV` 索引最大 **352** → 本单 **353**；`DS-DE` 最大 297（O-4 预取 298，本回合不立）
- [x] `pre_dispatch_check.sh DS-DEV-353` **rc=0**
- [x] 误立旧号确认：`DS-DEV-058` 是 12-05 的「UItoken 全量接线迁移」单（已结案），**与本单无关**；守门人已删其 O1O2 误立件（观察项登记 §三）
- [x] 三源一致：☑ 一致（观察项登记 §一 + PM 对账结论 §四 + 实库只读实测）

---

## §一 任务目标

### 甲、O-1：`is_latest` / 账务取数口径「消费侧唯一确定」+ schema 漂移归零

**问题不是「is_latest 该唯一」**（架构已裁定共存合法，见首屏注记），而是三处**实际漂移**：

1. **代码建表语句落后于实库**：`src/data/storage.py` 的 `CREATE TABLE factor_validation_results` 只到 `min_period_n`，实库还多 **4 列**：`level_tag`、`holding_period`、`window_end`、`decision_date`（AR-068 实装时 ALTER 加的列没回写建表语句）。旁证：`tests/test_decision_date_ar068.py` 的夹具注释自认「slim 库可能缺列，在临时副本上确保存在（ALTER 只作用于副本）」——**新建库从代码建表必然缺列**。
2. **`custom_factor_registry` 建表也缺列**：代码 CREATE 无 `holding_period`，实库有（迁移加列痕迹）。
3. **写侧两套归档口径**：`src/factors/admission.py:28` 是全局 `UPDATE … SET is_latest=0 WHERE is_latest=1`（不分 code / hp / source，会连带归档滚动行），而 `src/factors/pipeline.py:50` 是按 `code` 归档。两者语义不同且无文档说明，滚动行被全局归档后 `is_latest` 语义就与 AR-068「共存」前提不符。

**本单要求**：① 两处建表语句与实库逐列对齐（含幂等迁移守卫，老库升级不报错）；② 统一并提供**唯一取数入口**（同一 `(factor, holding_period, source, as_of)` 上下文必得唯一一行，口径 = AR-068 §二 Q2 + 唯一索引 `ux_fv_factor_hp_source_decision_date`）；③ 写侧两套归档口径给出显式说明并消除误伤（至少：全局归档不得越过 AR-068 共存前提，或改为按 (factor,hp,source) 定向归档）；④ **不实现表内每因子唯一约束**。

### 乙、O-2：`admitted` 判据改按 `custom_factor_registry` 登记（effective = 1）

`src/selection/engine.py::_factor_library_status`（:55–72）现行判据：

```python
n = conn.execute("SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1")
return "admitted" if n > 0 else "pending"
```

实库计数 = **3**（`gtja191_171` / `alpha101_040` / `gtja191_144`），与 `交付-SL-AR-034-因子转正门槛口径裁定-架构.md` §5.1「040/144 h20 **仅初筛 passed，正式六门未跑，admission pending，从未准入**」冲突。

**本单要求**：`admitted` 判据改为读 **`custom_factor_registry`**（当前 1 行：`gtja191_171@h5`，AR-094 六步留痕写入）→ `effective admitted = 1`；`factor_validation_results.passed` 不再作为准入依据（保留原值，仅不再被消费为 admitted）。同时修正 `factor_pool_scale.custom_count` 的写入口径（`src/factors/pipeline.py` 写池规模时 `custom_count` 应 = `COUNT(*) FROM custom_factor_registry`，实库最新行 `id=56` 仍是 0）。

### 丙、为何 O-1 与 O-2 同单（不拆）

1. **同一根因两侧**：O-2 之所以会误判，正是因为它用「`is_latest=1 AND passed=1`」当准入代理；O-1 若不把取数口径确定化，改完判据仍会因多行共存取到不稳定结果。两者改的是同一套账务口径，拆开必然出现「改了一半、口径半新半旧」的中间态。
2. **取号约束**：用户提示词只给一个系统线开发号（352→353），O-2 未另给号；守门人撤回件也是 O1+O2 合单（`派单-DS-DEV-058-O1O2is_latest与admitted判据-开发.md`，已删）。
3. **R11 成本**：合并后一次 R11 覆盖两条判据；拆分要两轮复核，收益不增。
4. **拆分保留口**：若开发在受理阶段认为两者可独立交付，可在交付件 §一 提出拆分建议，由 PM 粗评阶段裁定另开 354；**不得自行拆号**。

---

## §二 代码事实（派单时 PM 已只读复核，开发可直接引用，但须自行复核）

| # | 事实 | 取证位置 |
|---|---|---|
| F1 | 实库 `factor_validation_results` 共 **30 列**，代码 `CREATE TABLE` 只到 `min_period_n`（**缺 4 列**：`level_tag` / `holding_period` / `window_end` / `decision_date`） | `PRAGMA table_info(factor_validation_results)` vs `src/data/storage.py:60–86` |
| F2 | 实库已有部分唯一索引：`CREATE UNIQUE INDEX ux_fv_factor_hp_source_decision_date ON factor_validation_results(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL` | `sqlite_master` |
| F3 | 实库 `custom_factor_registry` 有 `holding_period` 列，代码 CREATE 无该列 | `sqlite_master` vs `src/data/storage.py:89–93` |
| F4 | `is_latest=1`：**676 行 / 26 因子**；26 个因子存在多行 `is_latest=1`（静态 gate1 + 滚动共存，AR-068 合法）；其中 `window_end IS NULL` 的静态行 **69 行** | 只读 SQL |
| F5 | 全表 **1941 行 / 27 因子**；`passed=1` 因子集合 = {`alpha101_040`, `gtja191_144`, `gtja191_171`}（各 1 行） | 只读 SQL |
| F6 | `custom_factor_registry` 仅 **1 行**：`gtja191_171 / h5 / ts=2026-12-19T02:35:36`；`name` 是 PRIMARY KEY（**不含 holding_period**） | 只读 SQL + DDL |
| F7 | `factor_pool_scale` 最新行 `id=56, ts=2026-11-12`：`builtin=23 / custom=0 / total=23`，`caveat` 含 `not calibrated`（故 O-2 缺陷当前被挡着不触发） | 只读 SQL |
| F8 | 写侧两套归档口径：`admission.py:28` 全局 archive；`pipeline.py:50` 按 `code` archive | 源码 |
| F9 | `_factor_library_status` 被 `compute_scores` 用于 `status_label`（`selection_results.factor_library_status` 落库） | `src/selection/engine.py` |
| F10 | 除 `storage.py` 建表外，`src/` 内**无任何代码读 `custom_factor_registry`** | `grep -rn custom_factor_registry src/` |
| F11 | AR-068 已实装：`decision_date` 列 + 部分唯一索引 + 引擎取数排序（`tests/test_decision_date_ar068.py` A1/B1/B2/C1–C4/D1 在案） | 测试文件 |

> **⚠️ 本单不改的东西**：`factor_validation_results` 的**历史数据一行不改**（零写库）；`decision_date` / 唯一索引 / 引擎排序语义**按 AR-068 原样保留**；`passed` 原值保留。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **A1 schema 对齐（O-1①）**：`src/data/storage.py` 的 `factor_validation_results` 与 `custom_factor_registry` 建表语句补齐缺失列；**新建空库后 `PRAGMA table_info` 与生产库列名集合逐一相等**（列序不强制，集合与类型一致）。给出新建库 vs 实库的列对照表作为证据。
- [ ] **A2 幂等迁移（O-1①）**：对**缺列的老库**执行升级路径（`ALTER TABLE … ADD COLUMN` 守卫）不报错、不重复加列、不改既有数据；连跑两次结果一致（幂等）。
- [ ] **A3 取数唯一确定（O-1②）**：提供**单一取数入口**（函数级，供全仓消费），给定 `(factor, holding_period, source, as_of)` 必得**唯一一行**；语义按 AR-068 §二 Q2（同 `window_end` 静态优先于滚动、`window_end` 大者优先、`as_of` 前视过滤、hp 不混用）。既有 `test_decision_date_ar068.py` A1/B1/B2/C1–C4/D1 **必须仍全绿**（不得以「新入口」为由改旧断言）。
- [ ] **A4 写侧归档口径（O-1③）**：`admission.py:28` 的全局归档与 `pipeline.py:50` 的按 code 归档，给出**显式口径说明**（代码注释 + 交付件 §一），并消除「全局归档连带归档滚动行」对 AR-068 共存前提的破坏（或明确证明其不会破坏，附用例）。
- [ ] **A5 admitted 判据改 registry（O-2）**：`_factor_library_status` 的 admitted 判据改为读 `custom_factor_registry`；**实库跑出 `admitted` 且 effective=1**（仅 `gtja191_171@h5`）；`040/144` 不得计入；caveat 前置（含 `not calibrated` → `pending`）保持。
- [ ] **A6 pool_scale custom_count 同步（O-2 附带）**：`factor_pool_scale` 写入口径改为 `custom_count = COUNT(*) FROM custom_factor_registry`；**只改代码与单测，不写库**；给出「若下次写入，新行将是 custom=1」的可复跑证明（临时库）。
- [ ] **A7 不强制表内唯一（硬约束，见 §五）**：代码中**不得新增** `UNIQUE(factor)` / `UNIQUE(factor, holding_period)` 之类约束；交付件须明写「本单不实现表内每因子唯一，依据 AR-068 §二 Q2」。

### §三-B 反例门槛（不得少于 4 条）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | `custom_factor_registry` **空表** | 判 `pending`，**不得**判 `admitted`（空集合 ≠ 有准入） |
| R2 | `factor_pool_scale` 最新行 caveat 含 `not calibrated` + registry 有 1 行 | 判 `pending`（caveat 前置优先，现状保持） |
| R3 | `passed=1` 含 040/144（实库现状） | `admitted` 只由 registry 决定 → 因子集合 = {171}，**不得**出现 040/144 |
| R4 | 同因子多行 `is_latest=1`（静态 + 2 条滚动，不同 `window_end`） | 取数入口返回**唯一一行**且符合 AR-068 优先级；**不得**返回 2 行、**不得**随机 |
| R5 | 代码新建空库（只跑 `storage.py` 建表） | 列集合与生产库一致（含 `decision_date`/`holding_period`/`window_end`/`level_tag`）；`custom_factor_registry` 含 `holding_period` |
| R6 | `holding_period` 不同（h5 vs h20）同因子 | 取数互斥，不跨 hp 合并（SL-AR-009 双口径禁混合） |

### §三-C 回归

- [ ] 全量 `pytest tests/` 亲跑（记录 passed/failed/subtests），失败项须与基线逐一对照说明
- [ ] `tests/test_decision_date_ar068.py`、`tests/test_factor_weight_adaptive.py`、`tests/test_window_end_caliber.py`、`tests/test_b4_cross_section.py` 全绿
- [ ] `python scripts/doc_maintenance_check.py` rc=0（若本单动过流转件）
- [ ] **零写库**：全程 `git status data/` 为空；取证库只用 `/tmp` 临时副本（`sqlite3` `mode=ro` 或 copy 到 `/tmp` 的副本，**禁在 `data/` 内建副本**）

---

## §四 结论分档

| 档 | 条件 |
|---|---|
| **PASS** | A1–A7 + R1–R6 全过 + 全量零新增失败 + 零写库 |
| **PASS_WITH_CAVEAT** | 上述全过，存在不影响目标的可登记偏差（逐条写清） |
| **FAIL** | A1–A7 任一不过 / R1–R6 任一不过 / 出现新增失败 / 新增了表内唯一约束（违 A7）/ 动过 `data/` |

---

## §五 执行约束（硬）

1. **禁实现表内每因子唯一**（A7）：`裁定-DS-AR-064` §二 Q2 是既有正式裁定，本单无权推翻。
2. **零写库**：不 UPDATE / 不 INSERT / 不 DELETE 生产库；`data/fusiontrader.db` 只读；取证用 `/tmp` 副本。
3. **不改历史数据、不改 `passed` 原值**：`040/144` 的 `passed=1` 保留，只改「它是否被当作 admitted」。
4. **不引入第三种复权/口径**（AGENTS §二-11）：本单不涉复权，若误触即停手报 PM。
5. **`decision_date` / 唯一索引 / 引擎排序按 AR-068 原样保留**，不得「顺手重写」。
6. **不改 `_factor_library_status` 的返回词表**（仍只有 `admitted` / `pending`），避免下游 `selection_results.factor_library_status` 取值扩散。
7. **O-4 不在本单**：`gates`/`decay_note` 由 `scripts/slde127_schema_backfill.py` 硬编码写入的问题，更正方式待 `SL-AR-037`（#5034）裁定 + `SL-QA-131`（#5035）R11 PASS 后由 PM 另立 **DS-DE-298**；本单**不得顺手改该脚本**（若认为必须改，写入交付件 §六 观察项，由 PM 裁定）。
8. **不得顺手修** D2/D3/D4 或其它单的边界。

---

## §六 交付物与取证

- `虚拟团队/流转/交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md`
  - 必含：影响面声明、A1–A7 逐条映射、R1–R6 实测、回归计数、三必答（数据口径 / 指标来源 / 未成交——本单属账务口径，未成交栏写「不适用+理由」）、**如实登记**（自曝项）、MD5 表。
- `虚拟团队/流转/patch-DS-DEV-353-…-开发.patch`（`git diff` 生成，含新文件；MD5 写入交付件）
- 回执：`orchestrator/v1/sessions/dev/DONE_DS-DEV-353.md`（front-matter 必含 `task_id` / `stage: dev` / `role: dev`）——**落点按 R7 注记（PM-1518）读，非 `state/receipts/`**（后者是收取通过后的归档目录，见 §十④）
- **PM 可读落点硬规则**（`纲领/05 §一` 2/3）：patch + 交付件 + 回执须同批导出到 `虚拟团队/流转/` 与 `orchestrator/v1/state/receipts/`；**未导出 = 未交付**。
- 取证临时件一律 `/tmp`，结案同批删除。

---

## §七 零越权边界（违反即返工）

1. 不写 `复核报告-*.md`、不写 `粗评-*.md`、不改索引状态列、不改台账（PM 件）。
2. 不写库、不 apply patch 入 PM 主仓（PM 结案时 apply）。
3. 不判 gate、不消耗 R3、不碰策略线文件（`SL-*`）。
4. 不改 `agents.yaml` / orchestrator 相关（DS-DEV-352 边界）。
5. 不得以「顺手对齐」为由改 `scripts/slde127_schema_backfill.py`（见 §五-7）。

---

## §八 后续流程

1. 交付 → PM 受理检查 + 粗评（亲跑 A1–A7 / R1–R6 与全量 pytest）→ 派 R11 **DS-QA-334** → 结案评审 → PM 结案提交（**PM-1513**）。
2. R11 复核要点（预置）：R11 须**独立建空库**验 A1/R5（这是本单最容易「测试自证」的一条）、独立验 A5（不得只跑 dev 测试）、A7 反查不得新增 UNIQUE。
3. **O-4 依赖链**：`SL-AR-037`（#5034，架构裁定 UPDATE vs 新增更正行）+ `SL-QA-131`（#5035，R11）通过后，PM 立 **DS-DE-298**（数据工程，写库单，须 `scripts/db_snapshot.py` 安全快照）；若裁定为「不改库/仅文档」，O-4 止于留痕、不立单。

---

## §九 依据与业界参考

| 依据 | 内容 |
|---|---|
| `裁定-DS-AR-064`（AR-068）§二 Q2 | is_latest 共存合法；改消费侧取数语义，不改唯一性约束 |
| `交付-SL-AR-034-因子转正门槛口径裁定-架构.md` §5.1 | 040/144 仅初筛 passed，admission pending，从未准入 → admitted 只能来自 registry 登记 |
| 台账 AR-094 | `custom_factor_registry` 写前 0 行 → 写后 1 行（171@h5），`unexpected=[]` |
| 业界参考 | **① 数仓「最新版本」建模**：Kimball 缓慢变化维 SCD-2 用 `valid_from/valid_to` 表达版本，而非「一行 is_latest」布尔（DAMA-DMBOK 亦如此）；本项目已用 `decision_date + window_end` 表达版本轴 → 【**适配**】保留 `is_latest` 作为「有效记录」标记，版本唯一性交给 `(factor,hp,source,decision_date)` 部分唯一索引。**② 准入清单与统计结果分离**：业界把「准入白名单（registry）」与「检验结果（results）」分成两张表，准入判定只读白名单（如 dbt `exposures` / Feast `FeatureView` 注册表）→ 【**照搬**】O-2 改读 `custom_factor_registry`。**③ schema 由代码建表为唯一源（migration as code）**：Alembic/Flyway 原则「建表脚本必须能重建出与生产一致的 schema」，否则新环境不可复现 → 【**照搬**】A1/A2 的建表回写 + 幂等迁移。 |
| 反例（禁用） | 【原创】不得出现：不用「自造一张 latest 表」解决，不用触发器维持 is_latest（与 AR-068 冲突且不可测） |

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
系统线（DS-*）· PM 提交（`git add` 逐个点名，禁 `add .` / `add -A`）

### ② 预取编号
开发单 **DS-DEV-353**（索引 #682）· R11 **DS-QA-334**（索引 #683 预取）· PM 结案回合 ~~**PM-1513**~~ → ~~**≥ PM-1514**~~ → **≥ PM-1519** · O-4 预取 ~~**DS-DE-298**~~ → **DS-DE-299**（本单不立）

> **R7 更正注记（2026-12-22，PM-1513 回合追加）**：
> 1. **结案回合**：原预取 `PM-1513` 已被 **PM-1513「SL-AR-037 裁定后 O-4 前置对账」** 回合占用（见台账 PM-1513）。本单结案回合**按结案时实际水位取号，不得低于 PM-1514**。派发回合 PM-1512 不变。
> 2. **O-4 单号**：`DS-DE-298` 是已撤的误立号（架构 AR-112 §三 O-3 + 守门人观察项登记 §三），按「编号只增不复用」**不复用**；O-4 写库单改取 **DS-DE-299**（`DS-DE` 实测最大占用 297）。§五-7、§八-3 中出现的 `DS-DE-298` 一律按 `DS-DE-299` 读。
> 3. **O-4 仍未到立单时点**：`SL-QA-131`（#5035）R11 报告未到账，且裁定 §二③ SQL 的写后校验 (3.2)/(3.4) 在实库必失败（实测剩余 201/201/202 与 601）→ 已出《对账结论-SL-AR-037-O4更正SQL可执行性-PM.md》交守门人转架构补口径。**本单的 A7 与 §五-7 不变**（O-4 不在本单、禁顺手改 `slde127_schema_backfill.py`）；本单 O-1 的取数口径唯一确定，正好是 601 行 CALIBRATED 关停的落点。
> 4. **结案回合下界再抬（2026-12-22，PM-1518 回合追加）**：`PM-1514`~`PM-1518` 均已被占用（PM-1518 = 「管道复位：353/354/355 索引词 2→1 + 开工实测登记」）。本单结案回合**按结案时实际水位取号，不得低于 PM-1519**；上文与正文出现的 `PM-1514` 一律按此下界读。**另注**：本单目标文件 `src/data/storage.py`/`src/factors/admission.py`/`src/factors/cross_section.py`/`src/factors/pipeline.py`/`src/selection/engine.py` + `src/factors/validation_reader.py`（新增）+ `tests/test_ds_dev_353_admission_caliber.py`（新增）在 **2026-12-22 13:20–13:29** 已出现未提交改动（PM 只读实测），**但流转区无 `交付-DS-DEV-353-*.md`、`state/receipts/` 无 `DONE_DS-DEV-353.md`** → 按「未导出 = 未交付」论，**本单仍未交付**。承接角色须核验这批改动的归属与范围：若即本单实现，补齐交付件 + patch + 回执（回执 `stage` 取 `orchestrator.py board` 显示的当前阶段）；若不属于本单，须在交付件「如实登记」栏写明并**不得纳入 patch**。结案时 PM 以交付件 §七 MD5 表为准，**不以工作区既有改动为准**。

### ③ 结案判据
- [ ] A1–A7 全过、R1–R6 全过、全量零新增失败、零写库
- [ ] R11 报告（DS-QA-334）结论 ∈ {PASS, PASS_WITH_CAVEAT}
- [ ] patch MD5 与交付件登记一致，`git apply --check` 在结案基线 rc=0

### ④ 交付物文件边界（结案 commit 只 add 这些）
- 代码：以交付件 §七 MD5 表实际改动为准（预期 `src/data/storage.py`、`src/selection/engine.py`、`src/factors/admission.py`、`src/factors/pipeline.py` + 新增取数入口模块/测试）
- 流转：`派单-DS-DEV-353-*.md`、`交付-DS-DEV-353-*.md`、`patch-DS-DEV-353-*.patch`、`粗评-DS-DEV-353-*-PM.md`、`复核单-DS-QA-334-*.md`、`复核报告-DS-QA-334-*.md`
- 回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-353.md`、`DONE_DS-QA-334.md`
- 台账/索引/流水：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`

---

*PM · 2026-12-22 · DS-DEV-353 派单（O-1+O-2 合并范畴单）· 基线 `d5864b1` · 零写库 · R3 未消耗*
