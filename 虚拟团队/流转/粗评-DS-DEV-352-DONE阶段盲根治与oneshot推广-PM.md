# 粗评｜DS-DEV-352 · DONE 完成判据改 `(task_id, stage)` 复合键 + zcode_oneshot 推 dev/de/pm · PM 自查，非独立复核 · PM

> **单号**：DS-DEV-352 · **索引**：#680 · **粗评回合**：PM-1511 · **承接角色**：开发（回执 `DONE_DS-DEV-352.md`，`stage: dev`，11:50）· **R11 适用**：是（代码 + 配置 + 判据变更，预取 **DS-QA-333**）
> **粗评时间**：2026-12-22 · **交付件**：`交付-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md`（25448B，11:50）
> **patch**：`patch-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.patch`（51810B，11:37，**MD5 `bfaed4f26e6d1605197082fd654be590`**，1022 行，10 文件）
> **三读一核**：索引 #680 已派发 ✅ / 台账 PM-1510 派单回合 ✅ / 交付件 mtime 11:50 晚于派单 10:22 ✅ → 三源一致
> **声明**：本件 PM 自查非独立复核；R11 复评由测试/质量产出（**DS-QA-333**，本单未消耗）。
> **基线**：`a4bb169`（派单基线）= 交付时 HEAD `0382a74`（本单未改代码入库，两基线代码面无差异）· **PM 写库 0 次** · **R3 未消耗** · **gate 未判**

---

## 一、受理检查

| 项 | 实测 | 结论 |
|---|---|---|
| 回执存在且带 `stage` | `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`：`task_id: DS-DEV-352` / `stage: dev` / `role: dev` / `done_at: 2026-12-22T03:42:00Z` | ✅ |
| patch MD5 | `bfaed4f26e6d1605197082fd654be590`，与交付件 §七 登记一致 | ✅ |
| patch 可正向应用 | 干净基线 worktree（`0382a74`）上 `git apply --check` **rc=0**；实际 apply 后 10 文件全落 | ✅ |
| patch 文件域 | 10 文件 = `done_receipt.py`(新) / `wakeup.py` / `adapters/zcode_oneshot.py` / `config/agents.yaml` / `tests/test_done_stage_352.py`(新) / 5 个存量测试文件（`test_adapters.py`、`test_dev337.py`、`test_wakeup_completion_contract.py`、`test_zcode_adapters.py`、`test_zcode_oneshot.py`） | ✅ 全在派单 §十-④ 边界内 |
| 真实工作区代码是否被改 | `git status --porcelain orchestrator/v1/*.py orchestrator/v1/adapters/ orchestrator/v1/config/` → **空**（工作区代码 mtime 仍 12-18）。代码只存在于 patch，dev 改动在独立 worktree `/tmp/dsdev352_wt` | ✅ 未污染主仓 |

---

## 二、§三-A 正向门槛逐项（PM 独立实测，不采信自述）

| # | 判据 | PM 实测 | 结论 |
|---|---|---|---|
| **A1** | 两处判据共用同一实现 | `orchestrator/v1/done_receipt.py` 为唯一实现（`done_landed(task_id, stage, role=None, root=None, observations=None)`）；`wakeup.py:405` 改为 `return done_receipt.done_landed(task_id, stage, role, root=_v1_root())`；`zcode_oneshot.py:96` 改为 `return done_receipt.done_landed(...)`。两调用点**无各自实现残留**。新增 `test_a1_both_callers_agree` 对同一磁盘态断言两入口同值 | ✅ PASS |
| **A2** | DS-DEV-351 场景：同单 dev 回执在案 → test 首次投递**必须 spawn** | `test_a2_test_stage_spawns_even_with_dev_receipt` + `test_r1_no_skipped_duplicate_in_log` 实跑通过；**PM 自建独立探针**（`/tmp/pm_probe_352b.py`，不复用 dev 测试）A 例：只放 `stage: dev` 回执 → `done_landed(tid,"test")=False`、`done_landed(tid,"dev")=True`、`other_stage_hits` 可观测 → **test 段不会被判 completed** | ✅ PASS |
| **A3** | 存量回执向后兼容；无法归属 → 判未完成 + 留可观测日志 | 探针 B 例：无 `stage` 字段的 `DONE_<tid>.md` → `False` + `unattributed` 观测；C 例：时戳归档件 `DONE_<tid>_<14位>.md` → 按 `_LEGACY_STAMP_STAGE="test"` 归属 test（`test=True`/`dev=False`）；E 例：**声明 stage 优先于时戳**。**fail-safe 方向正确 = 证据不足判「未完成」** | ✅ PASS |
| **A4** | dev/de/pm 链首 = `zcode_oneshot`；qa 不变；ar/guardian/supervisor 不变；兜底不变 | `config/agents.yaml`：pm/dev/de/qa 链首均 `zcode_oneshot`；ar / guardian / supervisor 链**逐字节未动**；`fs_queue`/`orca_cli` 等兜底顺序保留。`test_a4_agents_yaml_chain_heads` 通过 | ✅ PASS |
| **A5** | 沙箱 e2e：同单 dev → test → pm-review 三段各独立 spawn + 独立 DONE，`wakeup.jsonl` 三段均有 `delivered` | `test_a5_three_stages_independent` 实跑通过（14 例新增全绿含此例）；探针 F 例：同一磁盘态下 `wakeup` 与 `oneshot` 两入口在 3 种阶段态下判定**一致** | ✅ PASS |
| **A6** | 24h 观测方案（判据命令 + 采集字段 + 判读口径）+ A5 证据；真实 24h 判定挂结案后观察期 | 交付件 §二 A6 给出方案与 A5 证据引用。**PM 确认口径**：本单只交判据 + 观测方案，真实 M6（连续 24h 零人工介入全链 ≥1 单）**不在本单**，挂 PM 结案后观察期 | ✅ PASS（口径已锁） |

---

## 三、§三-B 反例门槛 R1–R5

| # | 反例 | PM 实测 | 结论 |
|---|---|---|---|
| R1 | 旧 dev 回执 + test 首次投递 | 同 A2；`wakeup.jsonl` 无 `skipped_duplicate=True`（`test_r1_…` 断言） | ✅ |
| R2 | legacy 无 `stage` + 当前阶段未完成 | 探针 B 例 → 判未完成 + `unattributed` 告警，重投由既有守卫兜住（`test_r2_legacy_receipt_redelivers_with_observation`） | ✅ |
| R3 | 同 `(task_id, stage)` 已有存活进程 | `test_r3_live_pid_skips` 通过 → **进程存活守卫未被新判据绕过**（这是本单最易破的边界：复合键只放宽「完成」判定，不放宽「在跑」判定） | ✅ |
| R4 | 墙钟超时 + 无本阶段 DONE | `test_r4_wallclock_kill_respawn` 通过；`DEFAULT_MAX_RUNTIME_S=7200.0` 与 `FT_ZCODE_ONESHOT_MAX_RUNTIME_S` 覆盖机制**未改** | ✅ |
| R5 | 本阶段回执确在案 | `test_r5_stage_receipt_completed_no_redeliver` + `test_r5b_done_in_sessions_dir_counts` 通过 → 判 completed，**未过度 fail-safe 无限重投** | ✅ |

---

## 四、§三-C 回归（PM 亲跑，不采信自述）

| 项 | PM 实测 | 结论 |
|---|---|---|
| 全量 `pytest orchestrator/v1/tests/`（补丁后，`/tmp/dsdev352_pm`） | **409 passed / 6 failed / 84 subtests** | 见下 |
| 基线全量（干净 `0382a74`，`/tmp/dsdev352_base_pm`） | **395 passed / 6 failed / 84 subtests** | 395 + 14（本单新增）= 409 ✅ |
| 失败项逐一对照 | 两侧同为 **6 例 `test_m6_346.py::LiveWriteExclusion`**，本单**零新增失败** | ✅ 无回归 |
| 新增用例 | `tests/test_done_stage_352.py` **14 passed** | ✅ |
| 派单点名的 4 个存量文件 | `test_zcode_oneshot.py` / `test_wakeup.py` / `test_wakeup_completion_contract.py` / `test_wakeup_pointer_stage.py` + 3 个被改测试文件，**150 passed** | ✅ 全绿 |
| `scripts/doc_maintenance_check.py` | rc=0（本单动过流转件，按 §三-C 要求跑过） | ✅ |

> 说明：`test_m6_346.py::LiveWriteExclusion` 6 例在基线即失败（与本单无关，属既有环境依赖），本单未触碰 `m6`/drill 相关文件。

---

## 五、PM 独立探针（不复用 dev 测试，防「测试自证」）

`/tmp/pm_probe_352b.py`（自建，每例独立临时 root + `mock.patch.object(safeio,"V1_ROOT",tmp)`，因 `safeio.V1_ROOT` 由文件位置推导、**不可 env 覆盖**）：

| 例 | 输入磁盘态 | 期望 | 实测 |
|---|---|---|---|
| A | 仅 `stage: dev` 回执 | test=False / dev=True / `other_stage_hits` 非空 | ✅ |
| B | 无 stage 的 `DONE_<tid>.md` | False + `unattributed` | ✅ |
| C | 时戳归档 `DONE_<tid>_<14位>.md` | test=True / dev=False | ✅ |
| D | `sessions/qa/DONE_<tid>.md` 带 stage | 对应阶段 True | ✅ |
| E | 声明 stage 与文件名时戳冲突 | **声明优先** | ✅ |
| F | 同一磁盘态 × 3 | `wakeup` 与 `oneshot` 两入口判定一致 | ✅ |

**结果：11/11 PASS，偏差项 = 无。**
**如实登记（PM 自曝）**：探针 v1（`/tmp/pm_probe_352.py`）曾报 2 项 FAIL（`C_dev_False`、`E_declared_wins`），根因为**探针自身跨用例污染**（A 例的 `stage: dev` 与 D 例的 `stage: test` 回执未按例清理），**非代码缺陷**；改为一例一 root 后全过。此项一并写进本粗评，防 R11 复评时把「PM 探针曾 FAIL」误读为「代码曾 FAIL」。

---

## 六、契约与边界（未被本单顺手扩大）

| 项 | 实测 | 结论 |
|---|---|---|
| oneshot 默认模式 | `DEFAULT_MODE="guarded"`（未改成 `live`/`auto`） | ✅ 契约保持 |
| oneshot 运行上限 | `DEFAULT_MAX_RUNTIME_S=7200.0` 保留 | ✅ |
| D2/D3/D4 | `three_read.py`、`dispatch*` 相关**零改动**（patch 文件域可证） | ✅ 按派单「不在本单」 |
| 角色扩面 | 只 pm/dev/de/qa 四处链首变更；ar/guardian/supervisor 不动 | ✅ 按 A4 |
| 写库 | `git status data/` 空；本单全程未触 `data/` | ✅ 0 次 |
| R3 编号 | 本单未取 R3 新号（策略线 R3 已由 #409 消耗；本单 R3 仅指派单反例编号） | ✅ 未消耗 |

---

## 七、CAVEAT（交 R11 与结案评审共同盯）

| # | 事项 | 说明 | 级别 |
|---|---|---|---|
| C-1 | `done_receipt.py` 行数 | 交付件 §七 记 **201 行**，patch 内实测 **200 行**（差 1，疑为末行/计数口径）。**不影响功能**，但 MD5/行数登记须在结案提交时以 patch 实况为准 | 提示 |
| C-2 | 5 个存量测试文件被改 | 属契约收紧（判据加 stage 维）后的夹具适配，交付件 §六 已如实登记「夹具补 stage」。R11 须确认**改的是夹具不是断言放宽**（尤其不得把「必须判 completed」的断言改成恒真） | **须复核** |
| C-3 | 其它裸 `DONE_{tid}.md` 消费方 | 实测还有 `v1bridge.py:102/110`（按当前卡期望角色取精确名，卡在同一时刻只有一个阶段 → 实质阶段内，非跨阶段误判）、`orchestrator.py:918`（`cmd_pending` 仅打印「DONE 已存在」提示，不据此判完成）、`drill/m6_e2e_drill.py:541` 与 `test_done_guard.py`（演练/测试自带夹具）、`writeback.py:71`/`safeio.py:137`（路径守卫，非完成判定）。**PM 判断：无第二个「跨阶段完成判定」实现**，但 24h 观察期内须盯 `v1bridge` 是否出现同单跨阶段误收 | **观察项** |
| C-4 | 灰度事实修正 | `agents.yaml` 注释所称「qa 3–5 真实派单零异常」**从未满足**（取证：oneshot 真实 `delivered` 历史仅 1 次，2026-12-18T11:41 DS-DE-297；历史 54 条 `completed` 中多数是 D1 误判循环）。故本单为**首次真实扩面**，不是「灰度已过再扩」——结案后 24h 观察期据此定性 | 已知 |
| C-5 | 回滚可用性 | 交付件 §五 给出回滚步骤；`agents.yaml` 回滚 = 恢复链首即可，**不需要回滚代码**（判据修复本身独立可留）。R11 须确认回滚步骤可执行 | 提示 |

---

## 八、产品视角评审（PM 双视角 · B 面，按 `01 §三 ④` 必填）

| 维度 | 评审 | 结论 |
|---|---|---|
| **功能完整性** | 派单 §一 甲（D1 根治：复合键 + fail-safe + 两处同口径）+ 乙（oneshot 推 dev/de/pm）+ 丙（两件同单）全部落地；A1–A6 / R1–R5 逐条有实现与用例；M6 只交判据与观测方案（派单 §八 明确真实 24h 判定挂结案后观察期）→ **与本单范围一致，无缺项** | ✅ 完整 |
| **与 `02-产品定义.md` 一致性** | 本单是**流转基础设施**修复，不改选股口径 / 交易规则 / 因子准入 / 数据契约，**不新增也不回退任何 DT-/BT-/SG- 产品功能**；其价值在于让「派单→执行→复核」链的自动化真正可观测，属产品定义的支撑面 | ✅ 无冲突、无回退 |
| **易用性 / 可用性** | ① 对执行角色：回执新增 `stage:` 字段，**存量 88 份无 stage 回执向后兼容**（判未完成 + `unattributed` 告警），不要求一次性补写历史；② 对运维：回滚只需改 `agents.yaml` 链首，**不需要回滚代码**（判据修复本身独立可留）；③ 可观测：`other_stage_hits` / `stage_events` / `unattributed` 三处给出现成的排障入口，不必再翻 54 条历史 `completed` 猜 | ✅ 达标（前提：C-2 断言未被放宽） |
| **产品价值体现** | 直击最贵的失效模式——**静默假成功**（D1 期间 54 条 `completed` 中多数为误判循环、oneshot 真实 `delivered` 仅 1 次）。修复后「判 completed」不再能由他阶段回执冒充，自动化从「名义闭环」变为「可观测闭环」；这正是 Gap-1 的目标收益 | ✅ 价值明确 |
| **业界对照** | Airflow `TaskInstance` 复合键 `(dag_id, task_id, run_id)`、Temporal `workflow id + run id` → 本单【**照搬**】复合键思想、【**适配**】以 `stage` 承担 `run_id` 的角色（阶段内幂等、跨阶段隔离）；fail-safe「证据不足判未完成」对应 at-least-once + 幂等消费，与业界「宁重投不静默跳过」方向一致 | ✅ 有业界依据，非【原创】 |
| **代价与风险** | 首次真实扩面（C-4），fail-safe 偏严可能带来重复投递与额度消耗；观察期须盯 `wakeup.jsonl` 的 redeliver 频次与 `unattributed` 数量，超过阈值即按 §五 回滚 yaml | 观察项 |

---

## 九、PM 判断

- **A1–A6 全过，R1–R5 全过，全量回归零新增失败（409/6 vs 基线 395/6），PM 独立探针 11/11**。
- 核心修复方向正确：把「完成」从**单号键**改成 **`(task_id, stage)` 复合键**，并把两处判定收敛到**唯一实现** `done_receipt.py`；fail-safe 方向是「证据不足判未完成」（宁重投不静默跳过），与 D1 的失效模式（静默假成功）正好相反。
- **结论：PASS_WITH_CAVEAT**（C-2 须 R11 重点核，C-3 列入 24h 观察）。
- 建议派 **DS-QA-333** 复评，判据沿用派单 §三 A1–A6 / R1–R5（QA 可加严），并特别要求：
  1. **A2/R1 须独立构造探针**（不得只跑 dev 的 `test_done_stage_352.py`）；
  2. **C-2 逐文件 diff 核对 5 个存量测试文件**，确认是夹具适配而非断言放宽；
  3. **A5 三段 e2e 须独立复跑**，核 `wakeup.jsonl` 三段 `delivered`；
  4. **C-1 行数** 以 patch 实况为准登记；
  5. **C-3** 逐个确认无第二个跨阶段完成判定。

---

## 十、本粗评的边界

- 只写粗评（PM 自查），**未写 `复核报告-*.md`**（R11 归测试/质量）、未改代码、未 apply patch 入主仓、未写库、未判 gate、未消耗 R3。
- 本件属系统线 DS-* 流转件 → PM 归线提交（点名 add，禁 `git add .` / `-A`）。
- 结案预取 **PM-1511**；实际结案提交待 R11 PASS 后。

---

*PM · 2026-12-22 · DS-DEV-352 粗评（自查非独立复核）· 基线 `0382a74` · 零写库 · R3 未消耗*
