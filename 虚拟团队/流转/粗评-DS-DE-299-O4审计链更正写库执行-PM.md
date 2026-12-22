# 粗评｜DS-DE-299 · O-4 审计链更正写库执行（A′ 方案：三行 `is_latest` 降级 + 三条审计占位行）· PM 自查，非独立复核 · PM

> **单号**：DS-DE-299 · **索引**：#688 · **粗评回合**：PM-1528 · **承接角色**：数据工程（回执 `DONE_DS-DE-299.md`，`stage: check` / `role: de`，17:22）· **R11 适用**：**是**（写库类，预取 **DS-QA-337** #689）
> **粗评时间**：2026-12-22 · **交付件**：`交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`（30450B，17:21）
> **写库事实**：**2026-12-22T17:17:32**，单事务 `BEGIN IMMEDIATE` → `COMMIT`；表 `factor_validation_results` **1941 → 1944**
> **三读一核**：索引 #688「执行中」→ 本回合升「待复核」/ 台账证据级 **2**（DE-307 交付）+ 本回合 **3** / 交付件 mtime 17:21 晚于写库 17:17 ✅ → 三源一致
> **声明**：本件 PM 自查，非独立复核；R11 终判由测试/质量产出（**DS-QA-337**）。
> **基线**：`f85cde0`（本单**零代码改动**，无 patch 可核）· **PM 写库 0 次（全程 `mode=ro`）** · **R3 未消耗** · **gate 未判**

---

## 一、受理检查

| 项 | 实测 | 结论 |
|---|---|---|
| 1 三必答字面机检 | `sign_gate.validate_deliverable(text, role="DE")` → **(True, [])**（§三必答三节「数据口径声明 / 指标来源声明 / 未成交/未执行记录」） | ✅ |
| 2 回执 front-matter | `task_id: DS-DE-299` / `stage: check` / `role: de` | ✅ |
| 3 交付件结构 | 含「交付」「Evidence Matrix（C1–C14）」「反例门槛 R1–R3」「回滚 SQL」「三个必答声明」「遗留/风险」「边界声明」七段齐 | ✅ |
| 4 派单在盘 | `流转/派单-DS-DE-299-O4审计链更正写库执行-数据工程.md` | ✅ |
| 5 快照 | `data/backup_dsde299_20261222_171253.db` **4,703,735,808 B**，`quick_check` = **ok**，内含 **1941 行**且 `id` 1335-7 `is_latest=1` → **写前态** | ✅ |
| 6 代码零改动 | 本单未生成 patch；`src/`/`scripts/`/`web/`/`tests/`/`orchestrator/` 无本单改动 | ✅ |
| 7 `data/` 未入库 | 未 `git add data/`；快照留在 `data/`（AGENTS §二-2：`data/` 永不进 git） | ✅ |

---

## 二、PM 只读亲核（**先修一个口径陷阱，否则全是假阴性**）

### ⚠️ C0（本单最重要的口径发现）：主库 WAL 模式下 `immutable=1` 会读到写前态

| 写法 | 实测结果 | 判读 |
|---|---|---|
| `file:data/fusiontrader.db?mode=ro&immutable=1` | 总行数 **1941**；`id` 1335-7 **`is_latest=1`**；`evaluation_method='AUDIT_CORRECTION_PENDING'` **零行** | **假阴性**——`immutable` 告诉 SQLite「文件不会变、无需读 WAL」，于是读到 checkpoint 之前的旧页 |
| `file:data/fusiontrader.db?mode=ro`（WAL-aware 只读） | 总行数 **1944**；`id` 1335-7 `is_latest=0`；AUDIT **3 行** | ✅ 写后真实态 |

- 事实依据：`pragma journal_mode` = `wal`；`data/fusiontrader.db-wal` = **88,695,392 B**（17:17 更新，与 COMMIT 时刻一致）。
- **影响面**：这条陷阱会**让复核者把「写库成功」误判为「写库失败」**（或反之，读到半态）。已写入派单 DS-QA-337 **B1 必做项**与 CAVEAT C4。
- **口径结论（PM 裁定）**：主库复核**一律用 `mode=ro`**；`immutable=1` 只适用于**分钟线历史库**（AGENTS §一「只准只读 URI `file:...?mode=ro&immutable=1` 按日期范围查」那条针对 `store_str_minute_history.db`，不适用于在写的主库）。

### C1–C10 关键值亲核（`mode=ro`）

| 项 | 期望（交付件） | PM 实测 | 结论 |
|---|---|---|---|
| 表总行数 | 1941 → 1944 | **1944** | ✅ |
| 原三行 `is_latest` | 1 → 0 | 1335/1336/1337 = **0** | ✅ |
| 原三行 `passed` | **保留 1**（结论列未改） | 三行均 **1** | ✅ |
| 新增审计行 | 3 行 `AUDIT_CORRECTION_PENDING` | `id` **2565/2566/2567** = `gtja191_171`/`alpha101_040`/`gtja191_144`，`passed=NULL`、`window_end=NULL`、`source='audit_correction'`、`ts='2026-12-22T17:17:32'` | ✅ |
| `gates` 七项 | 全 `pending`、无 `true` | 七项全 `"pending"` + `note`（明写「原行 gates 由 `scripts/slde127_schema_backfill.py` 硬编码、无执行事实」） | ✅ |
| `is_latest=1 AND passed=1` | 3 → **0** | **0** | ✅ |
| 三因子 `is_latest=1` | 607 净零 | 203/202/202 = **607** | ✅ |
| 三因子 CALIBRATED `is_latest=1` | 604 → 601 | 201/200/200 = **601** | ✅ |
| 三因子 `icir IS NOT NULL`（C10） | 202/201/201，**禁 203** | **202/201/201** | ✅ |
| 快照内容 | 写前态 | 1941 行 + 1335-7 `is_latest=1` | ✅ |

> 说明：交付件自述「全库 CALIBRATED `is_latest=1`」与 PM 实测 624 的差异**不是错**——交付件该条口径限「三因子」（=601）；全库含 25 个单因子族的静态行。PM 已用三因子口径复核一致。

---

## 三、下游消费链亲核（回应交付件「遗留-2」）

| 消费点 | 取数条件 | 新行（`window_end=NULL`/`icir=NULL`/`passed=NULL`）是否进入 | 结论 |
|---|---|---|---|
| `src/selection/weight_adaptive.py:199/205` | `is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL` | **否** | ✅ C10 仍 202/201/201 的直接原因 |
| `src/factors/validation_reader.py:10/103` | `is_latest=1 AND window_end IS NOT NULL` | **否** | ✅ |
| `src/selection/engine.py::_factor_library_status` | 走因子库 registry 状态，**不用 `passed=1` 作准入代理** | 不受影响 | ✅ |

**PM 判断**：「下游读到 pending 导致准入异常」在本单设计下**实测可控**，不是开放风险；但它依赖「取数必带 `window_end IS NOT NULL`」这一隐式契约 → 交 R11 B5 判是否需显式守护。

---

## 四、CAVEAT（交 R11 与结案评审共同盯）

- **C1 回滚 SQL 未在生产库实跑**：交付件写死回滚 SQL，但按派单未授权二次写库，**未试跑**；等价性只在 `/tmp` 影子库侧验证。若需生产库回滚演练 → 另派授权单。
- **C2「已关停」判定必须带 `is_latest`**：历史行 `passed=1` 仍在行内（仅降 `is_latest`）→ 任何「`passed=1` 已归零」的表述都必须写成 `is_latest=1 AND passed=1`；不带 `is_latest` 查询仍见 3 处 `passed=1`。**这是刻意的历史保留，不是漏改。**
- **C3 601 行滚动产物未治理**：`is_latest=1 + CALIBRATED_CROSS_SECTIONAL` 的 601 行（`gates` 全 NULL、缺 G5/G6 指标）仍在；归 **#682 DS-DEV-353 O-1**。
- **C4 WAL + `immutable` 复核口径**：见 §二-C0。**这是本次粗评最有复用价值的一条**，建议进 `纲领/07-数据字典.md` 或复核 SOP 的「写库类复核」小节（PM 观察项，另单处置）。
- **C5 快照同族仅 1 份、未做恢复演练**：`keep=2` 未触发轮转（本族首次），恢复演练未做。

---

## 五、产品视角评审（PM 双视角 · B 面，按 `01 §三 ④` 必填）

- **对用户可感知的效果**：这是**信任链**修复，不是功能修复。此前 `factor_validation_results` 里 3 行「补录脚本硬编码」的 `gates` 全 `true` + `passed=1` 被当作「已过门禁」的既有事实，任何下游/报告引用都在**继承一个从未执行的结论**。本单把它降级为 `is_latest=0` 并插入三条 `pending` 占位行——等于把「G5/G6/G7 从未实跑」**写在数据里**，而不是写在文档里。
- **对建议可信度的影响**：正。目标收益 10%–15% 的短线系统里，因子准入是最上游的可信度闸门；「硬编码 passed=1」是最隐蔽的一类污染（不是算错，而是**没算却标记为算过**）。本单把全库 `is_latest=1 AND passed=1` 从 3 归零，是「先让建议可信」这条主线的必要一步。
- **产品侧遗留**：G5/G6/G7 至今未实跑（归 353）、601 行滚动产物未治理、pending 行入链依赖隐式 `window_end` 契约 → 三条都在 CAVEAT 里，属已知且已登记。

---

## 六、PM 判断

- **受理检查：通过**（三必答字面、回执、快照、零代码、`data/` 未入库）。
- **粗评：PASS（待 R11 独立复核）**——两动作严格、写后 14 条校验关键值全部独立复算一致、快照为真实写前态、下游消费链实测可控。
- **R11**：派 **DS-QA-337**（#689），要求 `mode=ro`（禁 `immutable`）只读亲核、`/tmp` 影子库重做反例、独立判下游契约。
- **本件边界**：PM 零写库、未消耗 R3、未判 gate、未写 `复核报告-*`、未改交付件正文、未碰 `SL-*`。

---

## 七、本粗评的边界

本件是 PM 自查（流程链第 2 环），**不替代 R11**；`R11.1`（mtime 污染型倒挂）不适用（交付件 mtime 17:21 晚于写库 17:17:32）。C1–C5 须在 R11 报告到账后的结案评审逐条回填。
