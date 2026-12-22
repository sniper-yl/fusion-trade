# 派单：DS-QA-334 · DS-DEV-353 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）· R11 独立复核

> **单号**：DS-QA-334　**复核对象**：DS-DEV-353（索引 **#682**，状态「执行中」→ 待复核）
> **派发角色**：PM（台账 PM-1533）　**承接角色**：测试/质量　**性质**：R11 独立复核
> **独立性要求（R11）**：**独立会话产出，不采信开发 / PM 自述**；所有数字、结论均由复核方**独立重跑或独立构造探针**得到，附可复跑命令与原始输出。
> **基线 commit**：`ed5acf8`（= 交付时的实测 HEAD）　**patch**：`流转/patch-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.patch`（748 行，MD5 `b73d0214cf07b6c5e86103c1d1ba4953`，**10 文件**：5 改 + 2 新 + 3 改测试）
> **粗评**：PM-1533 **PASS**（件 `流转/粗评-DS-DEV-353-…-PM.md`）——**PM 自查，非独立复核**，不得采信其数字
> **交付件**：`流转/交付-DS-DEV-353-…-开发.md`（19808B）　**回执**：`orchestrator/v1/state/receipts/DONE_DS-DEV-353_20261222101503.md`
> **R11 结论分档权在本单**；PM 粗评不构成 gate 判定。

---

## §一 必读清单（按顺序）

1. `AGENTS.md`（§二 硬规矩 11 条 + §〇 会话启动模板）
2. `虚拟团队/纲领/00-术语表.md`
3. `虚拟团队/纲领/01-状态与流程定义.md`（§三 流程链：③受理检查 → ④粗评 → ⑤R11 → ⑥结案评审 → ⑦结案）
4. `虚拟团队/纲领/05-公共条款.md`（§一 提示词五要素 / §三 取号 / §四 R11 判据）
5. `虚拟团队/纲领/04-红线与约束.md`（R1 / R7 / R11 / R11.1）
6. `虚拟团队/agents/测试质量.md`（你的角色定义）
7. `虚拟团队/流转/派单-DS-DEV-353-…-开发.md`（原派单，判据 A1–A7 / R1–R6 在 §二 / §三）
8. `虚拟团队/流转/交付-DS-DEV-353-…-开发.md`（开发自述，**不采信**）
9. `虚拟团队/流转/粗评-DS-DEV-353-…-PM.md`（PM 自查，**不采信其数字**）
10. `虚拟团队/流转/裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（台账 AR-068，**口径权威**）
11. `虚拟团队/流转/交付-SL-AR-034-因子转正门槛口径裁定-架构.md`（§5.1「040/144 仅初筛 passed、从未准入」）

---

## §二 复评判据（B1–B6，逐项独立实测）

> PM 已在粗评 §〇 给出实测值，**QA 须独立重跑，不得引用 PM 数字**。标「**必做**」者为本单验收核心。

1. **B1 独立建空库验 A1/A2/R5（必做 · 最易「测试自证」的一条）**
   - **必须自己 `storage.init_schema(新空库)`**，再与**生产库**只读 URI（`sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)`）逐列对拍 `PRAGMA table_info`：
     - `factor_validation_results`：**29 = 29**（缺列集合 = 空、多列集合 = 空）；
     - `custom_factor_registry`：**4 = 4**（含 `holding_period`）。
   - **不得只跑**开发自带的 `tests/test_ds_dev_353_admission_caliber.py`（那是提交方自证）。
   - 幂等：连跑两次 `init_schema` 后列集合不变。
   - **口径陷阱**：PM 亲跑时生产库 `PRAGMA table_info(factor_validation_results)` = **29 列**（派单写 30 列，交付件 §七-1 已自曝差 1 列）。**以实测为准**，并独立复核该差异归因（疑为派单取证时把 `rowid` 或已删列计入）。

2. **B2 独立验 A3/O-1 消费侧唯一确定（必做）**
   - **自己造「静态 gate1 + N 条滚动」多行共存库**（同因子多行 `is_latest=1` 共存，AR-068 §二 Q2 已裁定**合法**），验证 `src/factors/validation_reader.py`：
     - 给定 `(factor, holding_period, source, as_of)` → **恰一行**；
     - `as_of` **前视过滤**生效（`as_of` 早于 `window_end` 的行取不到）；
     - `window_end IS NULL`（未定窗口）**不被消费**；
     - **h5 / h20 双口径互斥**，不跨 hp 合并；
     - 批量版对每因子仍**唯一**。
   - **口径权威**：AR-068 §二 Q2「修正引擎取数语义，**不改 is_latest 唯一性约束**；多行共存合法；**无需改 is_latest 写入逻辑**」→ 本单**不得**实现表内每因子唯一。

3. **B3 独立验 A5 + R1/R2/R3 admitted 判据（必做）**
   - **独立建空库**，自造数据断言（**不得复用开发的 fixture**）：
     - **R1**：registry **无行** → `pending`（**不得**因库里有 `passed=1` 而 `admitted`）；
     - **R3**：040/144 `passed=1` 且 registry 无二者 → **不计入 admitted**，且 **`passed` 原值未被改写**；
     - **R1 正例**：registry **有登记行** → `admitted`；
     - **R2**：registry 有行 **且** caveat 含 `not calibrated` → **仍 `pending`**（caveat **前置**）；
     - **A5**：`custom_factor_registry` **含 `holding_period` 列**。
   - **判据来源**：`src/selection/engine.py::_factor_library_status`；返回值词表须仍只有 `admitted` / `pending`（**未扩散**）。

4. **B4 生产库只读亲核 + 数字时效性（必做 · 口径陷阱）**
   - 生产库**只读 URI**（`mode=ro`），**禁任何写**。
   - **独立复现 PM 粗评 §三-注1 的归因**：PM 亲跑得 `is_latest=1 AND passed=1` = **0 行**（id 1335/1336/1337 三行 `passed=1` 现为 `is_latest=0`）；派单 §二-F1 与交付件引用的「3 行」**已过期**。
   - **归因须独立确认**：PM 指向 **DS-DE-299**（索引 #688）于 2026-12-22 17:17 写生产库把三行 `is_latest` **降级**（其写库类 R11 = DS-QA-337，PASS_WITH_CAVEAT）；PM 用写前快照 `data/backup_dsde299_20261222_171253.db` 对拍（快照内三行 `is_latest=1`）。请**独立对拍**并给结论。
   - **本单须确认未改 `passed` 原值**（R3 要求）、**未改 `is_latest` 写入逻辑**（AR-068 Q2）。

5. **B5 A7 反查 + 零写库 + 零越权（必做）**
   - **A7**：`grep -rn "UNIQUE" src/ --include="*.py"` 须**仍为 0 命中**（**不得**新增表内每因子唯一约束）；
   - **零写库**：核对 `data/fusiontrader.db` 的 mtime / size 与写前快照对拍（PM 观察值：mtime `2026-12-22 14:03:29`、size `4,703,735,808`）；**禁**在生产库做任何写、`ATTACH` 写、`VACUUM`（`integrity_check` 只读可跑）；
   - **零越权**：`git status --short src/ scripts/ web/ tests/ orchestrator/` 须**剔除他单在途**后只剩本单 10 文件；本单**未改**索引状态列 / 台账 / 未写 `复核报告-*` 以外的他单件 / **未 apply patch 入 PM 主仓** / **未碰 `SL-*`**。

6. **B6 回归与「新增失败 = 0」（必做）**
   - 独立跑全量：`.venv/bin/python -m pytest tests -q --tb=no -rf -p no:cacheprovider`（**Python 3.14 venv = `.venv/bin/python`**，系统 `python3` 无 pytest）。
   - PM 四轮实测：**23 failed / 586 passed / 1 skipped / 0 errors**（4 轮中 3 轮 23、1 轮 25；25 轮的两条差异为 `test_sl_dev027_alpha101_academic.py::test_no_third_party_framework[...]` **参数化条目**自身 flaky，非本单引入）。请独立复核并**归一化后**确认**新增失败 = 0**（⚠️ 交付件自曝过对比脚本缺陷：须 `sed 's/ - .*$//'` 规范后再比）。
   - **须归因 3 条落在本单改过的测试文件里的失败**：`test_factor_weight_adaptive.py::test_05b_default_disabled_selection_identical`（缺 `data/dsdev013/scores_before.json`）、`::test_07b_web_route_no_sql_write`（web 层 `factor_weights_snapshot` 路由缺失）、`test_window_end_caliber.py::test_C5_prod_db_window_end_filter_runs`（断言 `as_of=2026-09-01` h5 应为空，实测得 `gtja191_171`）。PM 判为**基线既有 / 他单所致**，请**独立确认**（关键：本单对 `src/selection/weight_adaptive.py::load_icir_from_validation` **零改动**；生产库 `window_end IS NOT NULL` 现为 **604 行**（含 `b3_pointintime` 597），而该用例期望基于旧快照「12 行」）。

---

## §三 观察项（须给结论）

- **O-1 `validation_reader` 未接入既有消费方**：全仓 `grep` 显示生产代码中仅 `src/factors/cross_section.py` 一句**注释**提及；`engine.load_icir_from_validation`、`pipeline` 仍各写各的 SQL。派单 A3 字面为「提供**单一取数入口**」→ 字面通过，但「统一」语义未落地。请判：是否需**另立单**把既有消费方逐个切至该入口（PM 已记为观察项，本单无权改）。
- **O-2 A6 生产库返回 `pending` 的归因**：PM 亲跑 `engine._factor_library_status("data/fusiontrader.db")` = `pending`，归因是 **caveat 前置**（`factor_pool_scale.caveat` 最新行含 `not calibrated`），**不是**判据错误。**请独立复现此归因**，勿误判为缺陷。
- **O-3 生产库 `window_end IS NOT NULL` = 604 行**（source 分布 `b3_pointintime` 597 / `post_close` 3 / `rolling_cross_sectional` 3 / `rolling_icir` 4），最早 `window_end` = 2010-04-08；与旧口径「12 行」差异巨大。请判 `test_C5` 期望值该由谁更新（本单无权改）。
- **O-4 O-4 依赖链**：派单 §八-3 载明 O-4（`gates`/`decay_note` 硬编码）待 `SL-AR-037`（#5034）裁定 + `SL-QA-131`（#5035）R11 PASS 后另立 **DS-DE-298**。确认本单**未顺手改** `scripts/slde127_schema_backfill.py` 即可。

---

## §四 交付要求

1. **报告落点**：`虚拟团队/流转/复核报告-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-测试质量.md`
   （非 PM worktree 交付须把 **patch + 交付件 + QA 复核报告同批导出**到 PM 主仓 `虚拟团队/流转/`，见 `纲领/05-公共条款.md` §一「非 PM worktree 交付交接硬规则」；**未导出 = 未交付**，PM 不得签字 / 入库）。
2. **回执**：`orchestrator/v1/sessions/qa/DONE_DS-QA-334.md`
   （front-matter 必含 `task_id: DS-QA-334` / `stage: check` / `role: qa`；骨架只校验收取、**绝不代写**）。
   > **2b. 回执双件（R11 惯例 · PM-1530 补正）**：**须另写一件** `orchestrator/v1/sessions/qa/DONE_DS-DEV-353.md`，front-matter 为 `task_id: DS-DEV-353` / `stage: test` / `role: qa`——被复核单 353 的**被复核侧**回执，缺失会导致骨架 `stage` 复合键判据（`done_receipt`）错配。
3. **报告必含**：**独立性声明**（开头）、结论（**PASS / PASS_WITH_CAVEAT / FAIL**）、B1–B6 逐项实测 + 可复跑命令与原始输出、O-1~O-4 逐项结论、三必答声明（**数据口径声明 / 指标来源声明 / 未成交/未执行记录**——本单属账务口径，未成交栏写「不适用 + 理由」）。
4. **禁止**：**任何生产库写入**（含 `ATTACH` 写、`VACUUM`；`integrity_check` 只读可跑）；不得改索引状态列 / 台账 / 交付件正文 / 粗评件正文；**不判 gate**、不消耗 R3、不碰策略线文件（`SL-*`）；**不得**改 `orchestrator/` 骨架相关（本单边界：DS-DEV-352）。

---

## §五 编号与归属

| 项 | 值 |
|---|---|
| 本单号 | DS-QA-334（索引 **#683**，PM 预取未消耗，**本单物化**；#683 此前仅在 #682 行内作为「预取 DS-QA-334」提及，**未建行**） |
| 被复核单 | DS-DEV-353（索引 #682） |
| 线别 | 系统线 DS-*（**PM 派单方 = pm**，签字人 `who=pm`） |
| 结案预取 | 353 结案评审由 PM 执行，回合号 ≥ **PM-1533** |

---

*PM · 2026-12-22 · PM-1533 · DS-QA-334 立项派发（对 DS-DEV-353 的 R11 独立复核单，#683）*
