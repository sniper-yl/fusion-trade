# 派单：DS-QA-337 · DS-DE-299 O-4 审计链更正写库执行（A′ 方案）· R11 独立复评

> **单号**：DS-QA-337　**复核对象**：DS-DE-299（索引 #688，状态「待复核」）
> **派发角色**：PM（台账 PM-1529）　**承接角色**：测试/质量　**性质**：R11 独立复评（**写库类**，最高审慎）
> **独立性要求（R11）**：独立会话产出，不采信数据工程 / PM 自述；所有数字独立重跑或独立探针，附可复跑命令与输出。
> **写库事实**：`2026-12-22T17:17:32`，单事务 `BEGIN IMMEDIATE` → `COMMIT`；表 `factor_validation_results` 总行数 **1941 → 1944**
> **基线 commit**：`f85cde0`（PM 侧管道/索引/台账；本单零代码改动，故无 patch 可核）
> **背景链**：SL-AR-037（#5034）+ SL-QA-131（#5035）→ AR-120 结案 → PM-1520 立项（#688）→ PM-1524 建卡 → **DE-307 交付（17:21/17:22）** → **PM-1528 粗评 PASS** → 本单

---

## §一 复核对象（两动作，严格无第三动作）

| # | 动作 | 语义 |
|---|---|---|
| 1 | `UPDATE factor_validation_results SET is_latest = 0 WHERE id IN (1335,1336,1337) AND is_latest = 1` | **只改状态列**，结论列 `passed`/`gates`/全部指标列**一字未动** |
| 2 | `INSERT` 3 行 `evaluation_method='AUDIT_CORRECTION_PENDING'`、`source='audit_correction'` | 审计占位：`passed=NULL`、`gates` 七项全 `"pending"`、指标列全 NULL、`window_end=NULL` |

**交付件**：`虚拟团队/流转/交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`（30450B）
**快照**：`data/backup_dsde299_20261222_171253.db`（4,703,735,808 B）
**回执**：`orchestrator/v1/sessions/de/DONE_DS-DE-299.md`（`stage: check` / `role: de`）
**台账回合**：DE-307

---

## §二 复评判据（B1–B6，逐项独立实测）

> PM 已在粗评 §二/§三 给出实测值，**QA 须独立重跑，不得引用 PM 数字**。标「**必做**」者为本单验收核心。

1. **B1 只读亲核写后态（必做 · 最高优先 · 口径陷阱）**：主库**处于 WAL 模式**（`pragma journal_mode` = `wal`，`data/fusiontrader.db-wal` ≈ 88.7MB）。**必须**用 `sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)`；**禁用 `?mode=ro&immutable=1`**——`immutable` **忽略 WAL**，PM 实测该写法读到**写前态**（总行数 1941、`id` 1335-1337 仍 `is_latest=1`、零 AUDIT 行），**假阴性**。请把这条陷阱作为报告 §一 的第一条实测证据（两写法对照输出）。
2. **B2 逐条独立复算 C1–C14 关键值（必做）**：至少覆盖——
   - C1 原三行结论列**一字未改**：`id` 1335/1336/1337 的 `passed` 仍为 `1`（须与快照逐字段对拍 ≥ 关键列）；
   - C2 原三行 `is_latest` 已降级 = **0**；
   - C3 新增三行在位：`id` **2565/2566/2567**、`evaluation_method='AUDIT_CORRECTION_PENDING'`、`source='audit_correction'`、`ts='2026-12-22T17:17:32'`；
   - C4 `gates` 七项全 `"pending"`、**无任何 `true`**，且 `note` 明写「原行 gates 由 `scripts/slde127_schema_backfill.py` 硬编码、无执行事实」；
   - C5/C6 `is_latest=1 AND passed=1` = **3 → 0**（全库）；
   - C7 三因子 `is_latest=1 + CALIBRATED_CROSS_SECTIONAL` = **604 → 601**（201/200/200）；
   - C8 三因子 `is_latest=1` = **607 净零**（203/202/202）；
   - C9/C10 三因子 `is_latest=1 AND icir IS NOT NULL` = **202/201/201**（**以 202 为准，禁出现 203**）；
   - C12 唯一索引 `ux_fv_factor_hp_source_decision_date` 仍存在（4 列）、重复组数 = 0；C13 `integrity_check` = ok；C14 表总行数 **1944**。
3. **B3 快照独立核（必做）**：文件大小 4,703,735,808 B；`pragma quick_check` = `ok`；**内含 1941 行且 1335-7 `is_latest=1`**（证明是**写前态**，不是写后复制）；生成方式须为 `scripts/db_snapshot.py`（`snapshot()` API + `keep=2`），**禁 `cp` / `shutil.copy2`**（须给调用证据或日志）。
4. **B4 反例门槛 R1–R3 独立重做（必做）**：**全部在 `/tmp` 影子库**（从生产库 `mode=ro` 抽行重建），**禁在生产库试跑回滚 / 禁二次写库**——
   - R1 UPDATE 去掉 `AND is_latest=1` → 必须能观测到幂等/重复降级风险；
   - R2 INSERT 的 `passed` 改 `1` → 必须能观测到「假准入门禁」风险；
   - R3 UPDATE 范围越界到 601 行 → 必须能观测到越界。
5. **B5 下游消费链独立判（必做）**：新增三行 `window_end=NULL` + `icir=NULL` + `passed=NULL` 是否真的**不进**任何生产取数链——
   - `src/selection/weight_adaptive.py`（取数 SQL 是否带 `window_end IS NOT NULL`）；
   - `src/factors/validation_reader.py`（`is_latest=1 AND window_end IS NOT NULL`）；
   - `src/selection/engine.py::_factor_library_status`（准入是否仍走 registry、不依赖 `passed=1`）。
   **判「遗留-2（下游读到 pending）」是否为开放风险**，给出结论而非复述。
6. **B6 边界零越权（必做）**：无 patch、无代码改动（`git status --short src/ scripts/ web/ tests/ orchestrator/` 须剔除他单在途后为零）；未治理 601 行；未 apply `patch-SL-AR-037-AR118-R7更正补口径-架构.patch`；未 `git add data/`；未改 schema / 索引定义；未碰 `SL-*`；未推进索引状态。

---

## §三 观察项（须给结论）

- **O-1 回滚 SQL 未实跑**：交付件写死回滚 SQL 但**未在生产库试跑**（派单未授权二次写库）。请判：是否需要一次**受控回滚演练**（在 `/tmp` 快照副本上做「回滚 → 校验回到 1941/`is_latest=1`/零 AUDIT」），若需在生产库演练则**另派授权单**，本单不做。
- **O-2「已关停」判定口径**：历史行 `passed=1` 仍留在行内（仅 `is_latest=0`）→ 任何「是否已关停」的结论**必须**带 `is_latest` 过滤；请确认下游/文档无「不带 `is_latest` 即断言已关停」的写法。
- **O-3 601 行滚动产物**：本单未治理（归 #682 DS-DEV-353 O-1），确认即可。
- **O-4 快照恢复演练**：本单未做，确认是否需另立单。

---

## §四 交付要求

1. **报告落点**：`虚拟团队/流转/复核报告-DS-QA-337-DS-DE-299写库审计链-测试质量.md`（非 PM worktree 交付须同批导出，见 `纲领/05-公共条款.md` §一）。
2. **回执**：`orchestrator/v1/sessions/qa/DONE_DS-QA-337.md`（front-matter 必含 `task_id: DS-QA-337` / `stage: check` / `role: qa`；骨架只校验收取、绝不代写）。
   > **2b. 回执双件（R7 补正 · PM-1530；PM-1552 简化：指针式）**：**必须另写一件** `orchestrator/v1/sessions/qa/DONE_DS-DE-299.md`，front-matter 为 `task_id: DS-DE-299` / `stage: test` / `role: qa`——被复核单 299 的卡片当前在 `test` 态、`PENDING_DS-DE-299.md` 已投在 `sessions/qa/`（`state/hold/DS-DE-299.md` = `await_done`），**只写 337 那一件，299 的卡片会永远停在 `test`**（先例 `DONE_DS-DEV-351_20261221160502.md` / `DONE_DS-DEV-343.md` 同形）。**正文简化（PM-1552）**：骨架 `done_receipt` 只读 front-matter 的 `task_id`/`stage`/`role`、**不读正文**，故 299 那件**只需 front-matter + 一行指针**（`> 详版见 sessions/qa/DONE_DS-QA-337.md`），不重复复核结论。另：299 在 `check` 阶段的 DE 回执（`stage: check` / `role: de`）已于 2026-12-22T09:31:24Z 在 `test` 态被 `stage_mismatch` 拒收并归档到 `orchestrator/v1/tasks/rejected/DONE_DS-DE-299.md`（记录 `state/rejected_DS-DE-299.json`）——**这是 PM 侧排序失误造成的阶段错配，不是交付缺陷**；R11 复核时请以交付件 + 写后态为准，勿把「回执被拒」当作交付未成立。
3. **报告必含**：结论（PASS / PASS_WITH_CAVEAT / FAIL）、B1–B6 逐项实测 + 可复跑命令与原始输出、三必答声明（数据口径声明 / 指标来源声明 / 未成交/未执行记录）、O-1~O-4 结论、Evidence Matrix。
4. **禁止**：**任何生产库写入**（含 `ATTACH` 写、含 `VACUUM`、含 `integrity_check` 之外的维护语句；`integrity_check` 只读可跑）；不得改索引/台账/交付件正文；不判 gate、不消耗 R3、不 `git add .`/`-A`、不碰 `SL-*`。

---

## §五 编号与归属

| 项 | 值 |
|---|---|
| 本单号 | DS-QA-337（索引 **#689**，PM 预取未消耗，本单物化） |
| 被复核单 | DS-DE-299（索引 #688） |
| 结案预取 | 299 结案评审由 PM 执行，回合号 ≥ **PM-1530** |
| 归线 | `DS-QA-*` 属系统线（DS），PM 派单、PM 入库；**不含任何 `SL-*` 件** |

---

## §五 R7 更正注记（PM-1547 · 2026-12-22，探针堆积根因更正）

**触发**：本单执行会话实测卡死——6 个并发 bash 探针互斥堆在同一 SQLite 锁上，`wchan=do_wait`、0 CPU、rollout 在写但无任何 DONE。根因是本派单把全库级重探针写成**必做判据**（§一 C13 `integrity_check`、§一.3 B3 `pragma quick_check`），跑在 **4.6GB 快照**上每个 10–40 分钟且期间零输出 → 模型等不及继续发探针 → 雪崩。**这不是执行方纪律问题，是派单规格问题，由 PM 更正。**

**更正 1 · C13/B3 的 `quick_check`/`integrity_check` 降级为「可选，仅单表级」**：
原「全库 `pragma integrity_check` = ok」改为以下**有界等价证据链（任一组合即可，全库级不再必需）**：

1. **文件一致性**：`page_size × page_count` = 文件字节数（`PRAGMA page_size` + `PRAGMA page_count`，快照库毫秒级）；
2. **头可读性**：`cmp -n 100` 生产库头 vs 快照头**不同即通过**（快照必改 change_counter，头相同反而异常）；
3. **表级完整性**：仅对 `factor_validation_result` 单表 `PRAGMA integrity_check`（≤ 分钟级），**禁全库 `integrity_check`**；
4. **内容指纹**：`is_latest=1` 行数与交付件一致（1941 写前态 / 1944 写后态）。

若执行方仍选择跑全库级，任一探针超 15 分钟即停手并把已得字节数/页数如实记入报告。

**更正 2 · 并发探针纪律**：同一时刻至多 1 个写读 SQLite 的 bash 子进程；已有探针在跑时**不得**再发同类探针（并发互斥是本次雪崩的放大器）。

**更正 3 · 判据不变**：C1–C14 的期望值、PASS/FAIL 结论口径、报告必含章节（结论 / B1–B6 可复跑命令 / 三必答声明 / Evidence Matrix）**均不因本注记改变**；仅证据采集方式降级为有界等价。

> 本注记按 `纲领/04` R7「补充口径追加同件、不新开单」执行；补口径不影响已落盘的 B1–B6 结论。
