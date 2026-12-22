# 复核单｜DS-QA-333（独立复核 DS-DEV-352）· 测试/质量

> **单号**：DS-QA-333 · **被复核单**：DS-DEV-352（#680，状态「待复核」；基线 `a4bb169`，交付时 HEAD `0382a74`）
> **复核人角色**：测试/质量（独立 R11，非子代理）· **派单人**：PM
> **派单时间**：2026-12-22 · **索引**：#681（已派发）· **台账**：PM-1511
> **派单文件**：本文件 · **R11 性质**：必派（代码 + 配置 + 判据变更）
> **红线编号口径**：R1–R12 + R11.1（唯一源 `纲领/04-红线与约束.md`）；本文件「R1–R5」指**派单反例编号**，非红线号

---

## §零 派单前置状态核实（PM-1511 亲填）

| 项 | 核实结果 |
|---|---|
| 白名单检查 | DS-DEV-352 / DS-QA-333 **均不在白名单**，无需三读一核 |
| 索引已读 | #680 DS-DEV-352 状态列 = **待复核**（本回合由「已派发」改）；#679 DS-QA-331 已结案 |
| 台账已读 | PM-1510（派单回合）、PM-1511（粗评回合） |
| 交付件 mtime | `交付-DS-DEV-352-…-开发.md` **11:50** 晚于派单文件 **10:22** ✅ |
| patch 一致性 | `patch-DS-DEV-352-…-开发.patch` MD5 **`bfaed4f26e6d1605197082fd654be590`** = 交付件 §七 登记值；干净基线 `git apply --check` **rc=0**；10 文件 |
| 回执 | `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`：`task_id` / `stage: dev` / `role: dev` / `done_at` 齐全 |
| 三源一致 | ☑ 一致（索引状态 + 台账回合 + 交付件 mtime/patch MD5） |
| pre_dispatch_check | 派单阶段已过闸（PM-1510） |
| **派单人确认** | 已完成上述核查，确认三源一致，同意派单。**派单人/时间**：PM / 2026-12-22 |

---

## 一、复核对象

| 项 | 位置 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md`（25448B，11:50） |
| patch | `虚拟团队/流转/patch-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.patch`（51810B，1022 行，MD5 `bfaed4f26e6d1605197082fd654be590`） |
| patch 文件域（10） | `orchestrator/v1/done_receipt.py`(新) · `orchestrator/v1/wakeup.py` · `orchestrator/v1/adapters/zcode_oneshot.py` · `orchestrator/v1/config/agents.yaml` · `orchestrator/v1/tests/test_done_stage_352.py`(新) · 存量测试 5：`test_adapters.py` / `test_dev337.py` / `test_wakeup_completion_contract.py` / `test_zcode_adapters.py` / `test_zcode_oneshot.py` |
| 派单原文 | `虚拟团队/流转/派单-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md` |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-352-DONE阶段盲根治与oneshot推广-PM.md`（**自查，非独立复核**） |
| 回执 | `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md` |

> **取件方式**：PM 主仓工作区**代码未被改**（`git status --porcelain orchestrator/v1/*.py …` 为空），代码只存在于 patch。复核须**自建独立 worktree**：`git worktree add /tmp/<自定> 0382a74` → `git apply <patch>` → 在该 worktree 内跑测试。**不得**在主仓工作区 apply。

---

## 二、PM 粗评结论（供参考，不替代独立复核）

- 结论 **PASS_WITH_CAVEAT**：A1–A6 全过、R1–R5 全过、全量 **409 passed / 6 failed**（基线 395/6，失败项同为 `test_m6_346.py::LiveWriteExclusion`，零新增失败）、新增 14 例全绿、PM 独立探针 11/11。
- PM 自曝：探针 v1 曾报 2 项 FAIL，根因是**探针自身跨用例污染**（非代码缺陷）；改一例一 root 后全过。
- CAVEAT：
  - **C-1** `done_receipt.py` 交付件记 201 行 / patch 实测 200 行（差 1，不影响功能）
  - **C-2** 5 个存量测试文件被改（须核「夹具适配」非「断言放宽」）
  - **C-3** 其它裸 `DONE_{tid}.md` 消费方（`v1bridge.py:102/110`、`orchestrator.py:918`、`drill/m6_e2e_drill.py:541`、`test_done_guard.py`、`writeback.py:71`、`safeio.py:137`）
  - **C-4** `agents.yaml` 注释所称「qa 3–5 真实派单零异常」灰度条**从未满足**（oneshot 真实 `delivered` 仅 1 次：2026-12-18T11:41 DS-DE-297），本单为**首次真实扩面**

---

## 三、R11 独立复核要点（测试亲跑，不采信 PM 粗评与开发自述）

| # | 判据 | 复核要求 |
|---|---|---|
| **A1** | 两处判据共用同一实现 | 读 `done_receipt.py` 为唯一实现；`wakeup.py:405` 与 `zcode_oneshot.py:96` 均为转发调用，**无各自实现残留**；给出行号对照 |
| **A2** | DS-DEV-351 场景：dev 回执在案 → test 首次投递必须 spawn | **必须自造探针**（不得只跑 `test_done_stage_352.py`）；断言 `done_landed(tid,"test")=False` 且 `wakeup.jsonl` 无 `skipped_duplicate=True` |
| **A3** | 存量回执向后兼容 + 无法归属留可观测日志 | 造三态：无 `stage` → 判未完成 + `unattributed`；时戳归档件 `DONE_<tid>_<14位>.md` → 按 `_LEGACY_STAMP_STAGE="test"` 归属；声明 stage 与文件名冲突 → **声明优先** |
| **A4** | `agents.yaml`：pm/dev/de/qa 链首 = `zcode_oneshot`；ar/guardian/supervisor 不变；兜底顺序不变 | 给 diff；核 4 处变更 + 3 处逐字节未动 |
| **A5** | 沙箱 e2e 三段（dev→test→pm-review）各独立 spawn + 独立 DONE，`wakeup.jsonl` 三段均有 `delivered` | **独立复跑**，打印三段事件行 |
| **A6** | 24h 观测方案（判据命令 + 采集字段 + 判读口径） | 核方案可执行；确认真实 24h 判定**不在本单**（挂结案后观察期） |
| **C-2** | **5 个存量测试文件逐文件 diff** | 确认改的是**夹具**（补 `stage` 字段等），**不是断言放宽**；特别禁止出现「必须判 completed」类断言被改成恒真/被删 |
| **C-3** | 逐个确认无第二个**跨阶段**完成判定 | `v1bridge` 是按当前卡期望角色取精确名（卡同时只有一阶段 → 实质阶段内）；`orchestrator.py:918` 仅打印提示；`writeback.py:71`/`safeio.py:137` 是路径守卫。若发现任一消费方会把「他阶段 DONE」当「本阶段完成」→ 判 FAIL |
| **C-1** | 行数以 patch 实况为准 | 登记 200 行，并核交付件登记差异说明 |
| **契约** | `DEFAULT_MODE="guarded"` / `DEFAULT_MAX_RUNTIME_S=7200.0` 未被改 | 直接 grep 核 |
| **未扩面** | D2/D3/D4 未在本单（`three_read.py` / `dispatch*` 零改动） | patch 文件域可证 |

---

## §三-B 反例门槛（必须自造并给出命令 + 输出，不得只跑正例）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | 旧 dev 阶段 `DONE_<tid>.md` 在案 + 同单 test 首次投递 | 必须 spawn；`wakeup.jsonl` 不得出现 `skipped_duplicate=True` |
| R2 | legacy 回执（无 `stage`）+ 当前阶段未完成 | 不得判 completed；重投由既有守卫兜住 + `unattributed` 可观测 |
| R3 | 同 `(task_id, stage)` 已有存活进程 | **仍不重复 spawn**（进程存活守卫不得被新判据绕过）——本单最易破的边界 |
| R4 | 墙钟超时（`FT_ZCODE_ONESHOT_MAX_RUNTIME_S=7200`）且无本阶段 DONE | killpg + 重 spawn（计 n），既有护栏不得漏触发 |
| R5 | 本阶段回执确在案 | 必须判 completed，不得无限重投（防过度 fail-safe） |

> **判定**：R1–R5 全过才算交付；任一未验 = 交付不完整。**R3 与 R5 必须双向都验**（前者防放宽过头、后者防 fail-safe 过头）。

---

## 四、结论分档

| 档 | 条件 |
|---|---|
| **PASS** | A1–A6 + R1–R5 全过 + C-2 确认无断言放宽 + C-3 无第二个跨阶段判定 + 全量零新增失败 |
| **PASS_WITH_CAVEAT** | 上述全过，但存在不影响本单目标的可登记偏差（须逐条写清） |
| **FAIL** | A1–A6 任一不过 / R1–R5 任一不过 / C-2 发现断言放宽 / C-3 发现第二个跨阶段完成判定 / 全量出现新增失败 |

> **注意**：C-4（灰度条从未满足）是**已知事实**，不构成本单 FAIL 理由——本单目标就是首次真实扩面。

---

## 五、交付物与取证

- 报告：`虚拟团队/流转/复核报告-DS-QA-333-DS-DEV-352-DONE阶段盲根治与oneshot推广-测试质量.md`
- **必须包含**：① 独立性声明（必填，R11）；② 复跑命令/环境（worktree 路径、apply 命令、pytest 命令与完整计数）；③ 每条判据的可复跑证据；④ C-2 逐文件 diff 结论；⑤ C-3 逐个消费方结论；⑥ 反例 R1–R5 自造探针代码或命令。
- 取证 worktree 与临时件**结案同批删除**（`/tmp` 之外不得留痕）。

---

## 六、零越权边界（违反即 FAIL）

1. 不得改代码、不得 apply patch 入 PM 主仓工作区、不得写 `data/`（零写库）。
2. 不得写 `交付-*.md`（交付归开发）、不得改派单文件、不得改索引状态列（系统线归 PM）。
3. 不得判 gate、不得消耗 R3、不得改 `agents.yaml` 现网配置。
4. 不得以 PM 粗评或开发自述作为证据——每条结论须绑自己跑出的输出。

---

## 七、后续流程

1. 报告落盘 → PM 结案评审（⑥）→ PM 结案提交（**PM-1511**，apply patch + 点名 add）。
2. 结案后进入 **24h M6 观察期**（判据与采集字段见交付件 §二 A6）；观察期内可用交付件 §五 回滚步骤（回滚只需改 `agents.yaml` 链首，不需回滚代码）。
3. FAIL → 按 `01 §三 ⑤ FAIL 回边` 回「执行中」+ 备注 `R11 FAIL 打回`，退回原交付方。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
系统线（DS-*）· PM 提交

### ② 预取编号
系统线 **DS-QA-333**（索引 #681）；被复核单 DS-DEV-352（#680）；PM 结案回合 ~~预取 **PM-1511**~~ → **PM-1514**

> **R7 更正注记（2026-12-22，PM-1514 回合追加）**：原预取 `PM-1511` 已被 **PM-1511（DS-DEV-352 粗评 + 本复核单派发）** 回合占用；本单结案回合按实际水位取 **PM-1514**。§十③ 四项结案判据全部达成，§十④ 文件边界按 10 代码 + 6 流转 + 1 回执（`DONE_DS-QA-333.md` 未生成，派单原文为「如生成」，不构成缺件）执行。

### ③ 结案判据（逐项可勾）
- [ ] R11 复核报告落盘且结论 ∈ {PASS, PASS_WITH_CAVEAT}
- [ ] C-2 / C-3 结论明确
- [ ] PM 结案评审通过
- [ ] patch 已 apply 入主仓且 10 文件与 patch 逐字节一致

### ④ 交付物文件边界（结案 commit 只 add 这些，禁 `add .` / `add -A`）
- 代码：`orchestrator/v1/done_receipt.py`、`wakeup.py`、`adapters/zcode_oneshot.py`、`config/agents.yaml`、`tests/test_done_stage_352.py`、5 个存量测试文件（共 10）
- 流转：`派单-DS-DEV-352-*.md`、`交付-DS-DEV-352-*.md`、`patch-DS-DEV-352-*.patch`、`粗评-DS-DEV-352-*-PM.md`、`复核单-DS-QA-333-*.md`、`复核报告-DS-QA-333-*.md`
- 回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`、`DONE_DS-QA-333.md`（如生成）
- 台账/索引/流水：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`

> **边界声明**：结案提交仅覆盖上表；不得夹带他人在途单文件；SL-* 件一律不由 PM add。

---

*PM · 2026-12-22 · DS-QA-333 复核单（R11 必派）· 基线 `0382a74` · 零写库 · R3 未消耗*
