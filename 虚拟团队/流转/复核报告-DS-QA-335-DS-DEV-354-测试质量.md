# 复核报告 · DS-QA-335 · DS-DEV-354 测试基础设施加固（D-3）+ 收取侧 stage 比对（D-4）· 测试/质量

> **复核单号**：DS-QA-335（R11）　**被复核单**：DS-DEV-354（索引 #684，卡片态 test 待本报告对应回执）　**复核人**：测试/质量（独立会话，非子代理）
> **复核对象**：`patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch`（MD5 `fd87dd1beb1d762544c4add6f01925a0`，3 文件 = 2 改 + 1 新；主仓工作区未提交态）
> **基线**：dispatch 声明 `0ab4ea8`；复核时主仓 HEAD 已前移至 `5bd744d`（相对 `0ab4ea8` 仅追加 PM/SL 的文档/状态提交，`orchestrator/v1/{v1bridge.py,tests/,drill/,config/}` 代码域与 `0ab4ea8` 逐字节一致）；独立复跑同时覆盖 `0ab4ea8` 与 HEAD 两棵干净 worktree
> **被复核交付件**：`交付-DS-DEV-354-测试基础设施与收取侧加固-开发.md`（17:04）；**PM 粗评**：`粗评-DS-DEV-354-测试基础设施与收取侧加固-PM.md`（17:18）
> **本报告 mtime**：2026-12-22（晚于交付/粗评/复核派单，满足 R11.1）
> **结论**：**PASS**（B1–B6 必做项全过；CAVEAT 与观察项见 §六/§七，均不阻断）

## 独立性声明（R11 必填）

- 本报告由测试/质量**独立会话**产出，未采信开发/PM 自述数字；所有数字均在本会话自建 worktree 或主仓本会话命令中重跑/构造探针得出。
- 自建 worktree（不复用 dev/PM 的 `/tmp/d354-*` / `/tmp/pm354_*`）：
  - `/tmp/qa335_b1_3314826`：`git worktree add --detach` 于复核时 HEAD（= `0ab4ea8` + PM/SL 文档状态提交，代码域一致），用于 B1 未打 patch 基线 + 打 patch 后复跑；
  - `/tmp/qa335_base_3314826`：固定 `0ab4ea8` 的未打 patch 干净树，用于全量零回归对照；
  - 另一个临时树 `5bd744d` 仅用于交叉核对，结论一致。
- 并发说明：复核期间另有并行 QA 会话（DS-QA-335 卡）产出 `复核报告-DS-QA-335-独立复评-DS-DEV-354测试质量.md`（17:39:39，非本单 §四-1 标准落点）并已落 `DONE_DS-QA-335.md`；本报告按派单 §四-1 标准落点独立落盘，**数字与本会话实测一致**，并补充该会话未记录的 `FT_ZCODE_MODE=host` 环境变量 CAVEAT（见 §六 C-1）。

---

## §一 复跑环境与命令

| 用途 | 命令 | 结果 |
|---|---|---|
| 干净基线单文件（B1） | `cd /tmp/qa335_b1_3314826 && env -i PATH=/usr/bin:/bin HOME=/home/super PYTHONPATH=orchestrator/v1 <repo>/.venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q` | **6 failed, 13 passed, 70 subtests passed** |
| 打 patch 后双文件（B2） | 同树 `git apply patch && PYTHONPATH=orchestrator/v1 pytest tests/test_m6_346.py tests/test_ds_dev_354_stage.py -q` | **18 passed, 75 subtests passed** |
| 主仓双文件（B2） | 主仓 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py orchestrator/v1/tests/test_ds_dev_354_stage.py -q` | **18 passed, 75 subtests passed** |
| 主仓全量（B5） | 主仓 `env -u FT_ZCODE_MODE PYTHONPATH=orchestrator/v1 pytest orchestrator/v1/tests/ -q` | **3 failed, 412 passed, 89 subtests passed**（与 PM 粗评一致） |
| 主仓全量（默认环境对照） | 主仓 `PYTHONPATH=orchestrator/v1 pytest orchestrator/v1/tests/ -q` | **8 failed, 407 passed**（见 §六 C-1：`FT_ZCODE_MODE=host` 致额外 5 项） |
| 干净 `0ab4ea8` 全量未打 patch（B5 对照） | `env -i ... pytest orchestrator/v1/tests/ -q` | **9 failed, 406 passed, 84 subtests passed** |
| 干净 HEAD 全量打 patch（B5 对照） | 同树 apply patch 后 `env -i ... pytest orchestrator/v1/tests/ -q` | **3 failed, 411 passed, 89 subtests passed** |

> 对照结论：未打 patch（干净 `0ab4ea8`）失败集 = 3 条点名既有红 + 6 条 D-3 基线红（test_m6_346）；打 patch 后 6 条 D-3 全转绿、**失败集收敛为完全相同的 3 条既有红**，零新增失败。主仓 412 passed 比干净打 patch 树 411 多 1，来自工作区第三方未提交 `test_zcode_oneshot.py` 新增的 1 个用例（见 O-2）。

---

## §二 B1–B6 逐项独立实测

### B1 隔离环境根因可复现（必做）— PASS

- 起干净 worktree `/tmp/qa335_b1_3314826`（detached），打 patch 前实测：`find . -name status.json` = **0**；`orchestrator/v1/state/zcode_app` 目录**不存在**（对照：主仓有 5 个真实 `state/zcode_app/{ar,de,dev,pm,qa}/status.json`）。
- 不 apply patch 跑 `tests/test_m6_346.py` → **6 failed / 13 passed / 70 subtests**，复现：
  - `SUBFAILED(rel='orchestrator/v1/state/zcode_app/dev/resp.jsonl')`
  - `SUBFAILED(rel='orchestrator/v1/state/zcode_app/dev/events.jsonl')`
  - `SUBFAILED(rel='orchestrator/v1/state/zcode_app/deliver.jsonl')`
  - `SUBFAILED(rel='orchestrator/v1/state/zcode_app/dedup.json')`
  - `SUBFAILED(rel='orchestrator/v1/state/zcode_app/qa/req.jsonl')`
  - `FAILED test_t3_e4_live_write_ignored_but_leak_caught`
- 根因核对（静态 + 探针）：`drill/m6_e2e_drill.py::_external_hb` 类 B 用**模块级** `V1_ROOT/state/zcode_app` 下 `rglob("status.json")` 判定「宿主活状态树」，类 D 仅兜底 `*/status.json` 与 `status.json`；干净 worktree 无运行时 `status.json` → 上述 5 个非 status.json 路径不被认作外部活写入，`test_t1` 5 个子断言与 `test_t3` 1 例必失败。主仓因磁盘有真实 `status.json` 掩盖。
- 独立探针（干净打 patch 树，`_external_hb` 未打 patch 前即同一实现）：5 条 F4 路径全部返回 `False`；在该树临时落 `state/zcode_app/dev/status.json` 后 5 条全部返回 `True`；移除哨兵后 `False` 且哨兵消失。证明「测试补环境（α）不放宽生产判据」的界线成立：等价的活状态树判定只在存在 `status.json` 时生效，生产代码 `_external_hb` 零改动。

### B2 修复后双环境一致（必做）— PASS

- 干净树 `git apply patch` rc=0；`PYTHONPATH=orchestrator/v1 pytest tests/test_m6_346.py tests/test_ds_dev_354_stage.py -q` → **18 passed / 75 subtests**；`tearDown` 后 `find orchestrator/v1/state -name status.json` = **0**。
- 主仓同双文件 → **18 passed / 75 subtests**；运行前后对 5 个真实 `status.json` 抓 `%T@`（纳秒 mtime）：`diff` 为空 → **mtime 完全不变**（`1797931767.28… ar`、`1797930392.67… de`、`1797855116.85… dev`、`1797820828.72… pm`、`1797743744.81… qa`）。
- 细小残留：α 方案 `tearDown` 只 unlink 哨兵文件，worktree 内会残留空目录 `state/zcode_app/dev/`（无 `status.json`，git 不跟踪空目录）；见 §六 C-3，不阻断。

### B3 负向面 + 断言完整性（`test_t1` E4 + A3）— PASS（不复现）

- 直接导入干净树 `drill/m6_e2e_drill.py`，独立调用 `_external_hb`：
  - F4 外部活写入 5 路径（无 status.json 时）= False；落哨兵后 = True；删哨兵后 = False。
  - A3 三条「绝不放宽」+ 漏面：`orchestrator/v1/state/receipts/DONE_X.md`、`orchestrator/v1/sessions/dev/DONE_X.md`、`虚拟团队/流转/05-台账.md`、`orchestrator/v1/state/leak_dir/x.md`、`orchestrator/v1/state/watchdog_state/x.json` 全部 **False**，未被误放行。
- 断言完整性证据：
  - `git diff --numstat`：`tests/test_m6_346.py` **+21 / −0**（无删行），`assert` 计数 21 → 21；仅新增 `LiveWriteExclusion.setUp/tearDown` 哨兵逻辑，未改任何既有 `assert`，未加 `skip/xfail`。
  - 新文件 `tests/test_ds_dev_354_stage.py`：84 行、4 个用例（T1–T4）、12 条 `assert`、0 `skip/xfail`。

### B4 D-4 三态语义（必做）— PASS

独立构造（不复用 `tests/test_ds_dev_354_stage.py`，在 `/tmp` 临时目录写 `dev/DONE_DS-DEV-354.md` 直调 `v1bridge.validate(task, done, stage, 0.0)`）：

| 用例 | 构造 | 实测 |
|---|---|---|
| C1 | `fm.stage="check"`，调用 `stage="dev"` | `ok=False`；`reasons` 含 `stage_mismatch:`；`meta["warnings"]` **不含** `stage_mismatch:` |
| C2 | `fm` 缺 `stage`，调用 `stage="dev"` | `ok=True`；`reasons=[]`；`warnings=['stage_missing: …（DS-DEV-354 D-4）']` |
| C3 | `fm.stage="dev"`，调用 `stage="dev"` | `ok=True`；`reasons=[]`；`warnings=[]`（无新增 reason/warning） |
| C4 | 同一 DONE（路径段 `dev`、`fm.stage="dev"`），分别 `stage="dev"` / `stage="check"` | 前者 `ok=True`；后者 `ok=False` + `stage_mismatch:` → 比较基准是**形参 stage**，非文件名/路径 |

- 边界：`done_receipt.py`、`wakeup.py`、`drill/m6_e2e_drill.py`、`config/agents.yaml` 与 HEAD 零 diff（`git diff --stat HEAD --` 为空），`infer_stage` 未改动。

### B5 全量 + 3 红归因（必做）— PASS

- 主仓默认环境（含本 QA shell 继承的 `FT_ZCODE_MODE=host`）：`8 failed / 407 passed`；`env -u FT_ZCODE_MODE` 后：**3 failed / 412 passed / 89 subtests**（与 PM 粗评一致）。
- 3 条红：`test_adapters.py::TestLoader::test_real_config_file_loads`、`test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads`、`test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file`。
- 归因独立证伪：在固定 `0ab4ea8` 干净树**不 apply 本单 patch** 跑全量（`env -i`）→ 同样 3 条红 + 6 条 D-3 基线红 = 9 failed / 406 passed；打 patch 后 → 仅剩同 3 条红（3 failed / 411 passed / 89 subtests）。三红与 `agents.yaml` 的 `roles.dev.adapters`（PM-1519 临时只留 `fs_queue`，而旧断言仍期望多通道链头）相关，**与本单 patch 无关**；354 未改 `agents.yaml`。

### B6 patch 双向 + MD5 + 未提交态 — PASS

- `md5sum`：patch = `fd87dd1beb1d762544c4add6f01925a0`（与派单一致）；`v1bridge.py` = `471d16f591ed75c5902d1e177653da35`、`tests/test_m6_346.py` = `a49e0eacefc1645dabfb5b5a0d465476`、`tests/test_ds_dev_354_stage.py` = `16c753bf2df46272049a487fdce7bb44`（与交付件一致）。
- `git apply --stat/--numstat`：仅 3 文件 —— 新 84/0、test_m6 +21/0、v1bridge **+13/−1**（派单表写 +12/−1，属派单文字微差，代码本身按 13/1 实测）；无 `SL-*`、无 `data/`。
- 干净 HEAD `git apply --check` rc=0 → apply；主仓 `git apply --check` 按预期报「已应用/已存在」→ 主仓 `git apply -R --check` **rc=0**，证明主仓工作区恰为 patch 应用态。
- `git status --short data/` = 0 行；`agents.yaml` / `done_receipt.py` / `wakeup.py` / `drill/m6_e2e_drill.py` 相对 HEAD 0 改。
- 工作区其他未提交改动归属：3 目标文件（本单）+ `adapters/zcode_oneshot.py`、`tests/test_zcode_oneshot.py`（第三方在途，见 O-2）；其余 `src/`、`tests/` 等 dirty 为其它在办单，不在本 patch 域。

---

## §三 三必答声明

- **数据口径声明**：本单为编排侧工程加固（测试基础设施 + DONE 收取校验），**不涉及任何落库行情/复权数据**，未触碰 `data/fusiontrader.db`、`data/store_str_minute_history.db`，未引入任何复权口径（无第三套口径）。
- **指标来源声明**：不适用 —— 未改动 `indicators/`、因子或盘后/实时指标代码，无指标口径变更。
- **未成交/未执行记录**：不适用 —— 本单非交易执行/策略单，无委托、成交或执行记录产生；亦未写库、未消耗 R3。

---

## §四 红线与约束逐条

- **R1–R12 + R11.1**：R1 无数据填充/插值；R2 无生产库写；R3 未消耗；R4 未动指标源；R5 未动口径；R6 未动文档结构；R7 未动历史结论；R8 未越权改配置；R9 未扩面；R10 未绕过 gate；**R11 通过**（独立会话、自建 worktree、全项自跑）；**R11.1 通过**（报告 mtime 晚于派单/交付/粗评语料）；R12 未跳过检索/裁决流程。→ **13 条全部通过/符合**。
- **C1–C8**：C1 符合（结论依据 `agents.yaml` 临时开关口径给建议，不擅自改）；C2 符合（α 风险登记见 O-3）；C3 符合（第三方 dirty 见 O-2）；C4 符合（D-4 裁剪确认见 O-4）；C5 未越界改索引/台账/交付件；C6 未写库；C7 未 commit/push / 未 `git add .`；C8 未替 PM 结案/判 gate。

---

## §五 结论档位

**PASS** —— B1–B6 六项必做全部独立实测通过：D-3 根因可复现且修复使隔离 worktree 与主仓双环境一致、生产判据零放宽；D-4 三态语义与形参基准正确；全量零新增失败、3 红独立证伪为既有漂移；patch 校验/边界/归属全部一致。

---

## §六 CAVEAT 清单（不阻断）

- **C-1（环境变量依赖，`FT_ZCODE_MODE`）**：本 QA 会话环境自带 `FT_ZCODE_MODE=host`；在此默认下主仓全量为 **8 failed / 407 passed**，多出的 5 条是 `test_zcode_adapters.py::TestZcodeApp::test_e5_deliver_accepted` / `test_e6_approval_signal` / `test_e6_session_not_found_permanent` / 等同族，报错「常驻宿主不可用（FT_ZCODE_MODE=host）」。`env -u FT_ZCODE_MODE` 后这 5 条转绿，得 **3 failed / 412 passed / 89 subtests**（= PM 粗评数字）。另本环境 `ZCODE_BIN` 指向真实 zcode 可执行文件：在**未含**第三方 dirty 修复的干净树上会令 `test_zcode_oneshot.py::test_t5_binary_missing_permanent` / `test_t7_probe` 失败（`env -i` 后消失）。→ 3 红归因不受影响，但建议 PM 在统一干净环境（`env -i` 或固定 `FT_ZCODE_MODE`）复跑留档。
- **C-2（并发会话报告重名）**：并行 QA 会话已落 `复核报告-DS-QA-335-独立复评-DS-DEV-354测试质量.md`（非 §四-1 标准落点）；本报告按 §四-1 标准名落盘且未覆盖其文件。PM 入库择一（建议以标准名本报告为准，或合并去重）。
- **C-3（α 哨兵空目录残留）**：`tearDown` 只删 `status.json`，worktree 残留空目录 `state/zcode_app/dev/`（`find -name status.json` = 0；git 不跟踪空目录，无副作用）。可选后续在 tearDown 补 `rmdir` 清理空目录。
- **C-4（派单文字微差）**：派单表记 `v1bridge.py +12/−1`，实测 `git diff --numstat` 为 **+13/−1**（多 1 行注释/空行，不影响语义）。
- **C-5（5 红与 3 红的可复现性）**：见 C-1；建议把「全量基线 3 failed」记录为依赖 `env -i` 的测量条件，避免不同 shell 得出 8/11/16 failed 各说各话。

---

## §七 观察项结论（O-1–O-4，QA 建议，处置由 PM 定）

- **O-1（C1，3 红消解路径）— 建议走「恢复三通道」路径，不改断言**：`agents.yaml` 的注释写明 PM-1519 单通道为**临时开关**，口径为「353/354/355 三单结案后把被注释两行原样加回」。三处旧断言锁定的是稳态多通道契约（符合 352 的 yaml chain heads 约定），属产品/配置临时态而非断言过时。故建议 355 结案后按注释恢复两行使 3 红自消；若用户裁定「dev 永久只走 GUI 单通道」，则另开系统线 DS 单同步改三处断言并在测试注释标注单号与裁定依据，不在 354/355 内顺手改。
- **O-2（C3，`zcode_oneshot.py` 在途改动）— 与 354 边界零冲突；建议 PM 补立项归属（不撤回）**：dirty 改动为 `adapters/zcode_oneshot.py`（+8，`_resolve_binary` 显式路径不存在时不再回退到环境 `ZCODE_BIN`）+ `tests/test_zcode_oneshot.py`（+20，断言该防回退行为 + 标注 `DS-TEST-5`）。与 354 三文件零交集；与 352 的 patch 文件域**部分重叠**（352 也改这两文件，但 352 已结案、dirty 是其增量补丁）。该改动是安全修复（阻止测试用 `/nonexistent/nope` 实际拉起真 zcode 会话），本会话实测 `ZCODE_BIN` 在场时无此修复确实会多出 2 条测试失败/真 spawn 风险。建议：**不撤回**，由 PM 另开 DS 单（或追认 `DS-TEST-5` 编号）核实归属并把这两文件增量正式入库；在未入库前主仓全量数字会受其影响（+1 测试）。
- **O-3（C2，α 方案证明责任）— 可接受，建议补一条生产侧契约守卫作后续 P3**：当前 α 由测试自落 `status.json` 哨兵，若日后生产守护不再写 `status.json`，测试会「自证 PASS」而漏掉生产活心跳失效。建议后续单在 drill/生产侧加一条契约测试或断言（守护存活时 `state/zcode_app/**/status.json` 必须存在，或让 `_external_hb` 类 B 接受显式 root 参数），把证明责任收回生产侧；**不阻断 354**，因本次验证已通过临时哨兵 + 主仓真实 status.json 双路径确认判据有效。
- **O-4（C4，多 stage 目录错投未覆盖）— 确认合理裁剪**：D-4 比对的是「回执 fm.stage 与 `validate` 形参 stage」，不负责「DONE 文件被投到错误 stage 目录」的定位/归档层问题（那属 DS-DEV-352 `locate`/naming_drift 域）。确认不加严，无异议。

---

## §八 证据边界

- 未改索引状态列、未改台账、未改交付件正文、未判 gate、未写库、未 `git add`/commit/push。
- 本报告只落在 PM 主仓标准落点 `虚拟团队/流转/复核报告-DS-QA-335-DS-DEV-354-测试质量.md`；对应回执落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-354.md`（test 阶段）与并行会话的 `DONE_DS-QA-335.md`（check 阶段）。
