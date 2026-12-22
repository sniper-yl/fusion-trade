# 粗评｜DS-DEV-354 · 测试基础设施加固（D-3 隔离 worktree 可跑）+ 收取侧 stage 比对（D-4）· PM 自查，非独立复核 · PM

> **单号**：DS-DEV-354 · **索引**：#684 · **粗评回合**：PM-1526 · **承接角色**：开发（回执 `DONE_DS-DEV-354.md`，`stage: dev`，09:05Z/17:05+0800）· **R11 适用**：是（代码 + 收取判据变更，预取 **DS-QA-335** #685）
> **粗评时间**：2026-12-22 · **交付件**：`交付-DS-DEV-354-测试基础设施与收取侧加固-开发.md`（14383B，17:04）
> **patch**：`patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch`（7887B，16:51，**MD5 `fd87dd1beb1d762544c4add6f01925a0`**，3 文件 = 2 改 + 1 新）
> **三读一核**：索引 #684 「执行中」✅ / 台账证据级 **2**（PM-1518）✅ / 交付件 mtime 17:04 晚于派单 15:xx ✅ → 三源一致（`three_read.check` ok=True，warnings=[]）
> **声明**：本件 PM 自查，非独立复核；R11 终判由测试/质量产出（**DS-QA-335**，本单未消耗）。
> **基线**：派单 `4b118fe` = 交付时 HEAD `e31d637`（三目标文件逐字节一致）· **PM 写库 0 次** · **R3 未消耗** · **gate 未判** · 本单改动**未入库**（工作区即交付态，见 §一-5）

---

## 一、受理检查

| 项 | 实测 | 结论 |
|---|---|---|
| 1 三必答字面机检 | `sign_gate.validate_deliverable(text, role="DEV")` → **(True, [])**；§五 三节标题含「数据口径声明」「指标来源声明」「未成交声明」（命中 `未成交`） | ✅ |
| 2 回执 front-matter | `DONE_DS-DEV-354.md`：`task_id: DS-DEV-354` / `stage: dev` / `role: dev` / `done_at 09:05:10Z` | ✅ |
| 3 patch MD5 | `fd87dd1beb1d762544c4add6f01925a0`，与交付件 §七 / 回执 §交付物 **逐位一致** | ✅ |
| 4 patch 文件域 | `grep -c '^diff --git'` = **3**：`v1bridge.py`(改) / `tests/test_m6_346.py`(改) / `tests/test_ds_dev_354_stage.py`(新)；无 `data/`、无 `agents.yaml`、无 `SL-*` | ✅ 在派单 §十-④ 边界内 |
| 5 主仓工作区现状 | `git status --short`：`M v1bridge.py` / `M tests/test_m6_346.py` / `?? tests/test_ds_dev_354_stage.py`，三文件 MD5 = `471d16f5…` / `a49e0eac…` / `16c753bf…` **与交付件 §七 逐位一致** → **改动已在主仓工作区（未提交）**，不是「只在 patch 里」 | ✅ 交付态可核；口径更正见 §六-1 |
| 6 patch 正向可应用 | 主仓 `git apply --check` **失败**（3 处「已存在 / 上下文不符」= 改动已在工作区）；在干净 worktree `/tmp/pm354_a1`（`git worktree add --detach HEAD`）上 `git apply` **rc=0** | ✅ 补丁本身完好 |
| 7 边界文件未被本单动 | `done_receipt.py` / `wakeup.py` / `drill/m6_e2e_drill.py` / `config/agents.yaml` → `git status` **零命中** | ✅ 见 §六-2（`zcode_oneshot.py` 有改动但**非本单**） |
| 8 零写库 | `git status --short data/` → **0 行** | ✅ |

---

## 二、§三-A 正向门槛逐项（PM 独立实测，不采信自述）

| # | 判据 | PM 实测 | 结论 |
|---|---|---|---|
| **A1** | 干净隔离 worktree（不 apply patch）复现 6 失败 | PM **自建** worktree `/tmp/pm354_a1`（`--detach HEAD 0ab4ea8`，`find . -name status.json` = **0 个**，无 `state/zcode_app`）跑 `test_m6_346.py` → **6 failed, 13 passed, 70 subtests passed**；SUBFAILED 集中在 `state/zcode_app/{dev/resp.jsonl,dev/events.jsonl,deliver.jsonl,dedup.json,qa/req.jsonl}` + `test_t3_e4_live_write_ignored_but_leak_caught` | ✅ 复现，且失败面与类 B 依赖磁盘 `status.json` 的根因自洽 |
| **A2** | 同环境 apply patch 后全绿；主仓仍 14 passed / 75 subtests | 同 worktree `git apply`（rc=0）后 → **18 passed, 75 subtests passed**（14 + 新增 4）；`find orchestrator/v1/state -name status.json` = **0**（tearDown 精确清理）；主仓实跑同两文件 → **18 passed, 75 subtests**（主仓有真实 `status.json`，不建哨兵、行为零变） | ✅ 双环境一致 |
| **A3** | F4 三条「绝不放宽」清单逐条验 `_external_hb` 返回 `False` | PM **自写探针** `/tmp/pm354_probe/a3.py`（不复用 dev 用例）覆盖 **12 条路径**：list1（`state/receipts/DONE_*`、`sessions/dev/DONE_*`、`流转/05-台账.md`、`05-台账.md`、`state/leak_dir/x.md`）/ list2（索引、台账、变更流水）/ list3（`tasks/test`、`tasks/dev`、`state/deliver.jsonl`、`evil.jsonl`）→ **全部 `False`，`ALL_FALSE_OK`** | ✅ 判据未削弱 |
| **A4** | 阶段错配拒收，`stage_mismatch:` 不在 warnings | 读码 + 实跑 `test_t1_stage_mismatch_rejects`：`ok is False`、reasons 含 `stage_mismatch:`、`meta["warnings"]` 无该串（阻断不进 warnings 通道） | ✅ |
| **A5** | legacy 无 stage 不拒收、记 `stage_missing:` warning；352 A3 三态仍绿 | `test_t2_stage_missing_is_warning_not_reject`：`ok is True` + warning 含 `stage_missing:`；`test_done_stage_352.py` 全量在回归中 **全绿**（3 红不含该文件） | ✅ |
| **A6** | 不扩面 | 见 §一-4/7/8；另核 `git diff test_m6_346.py`：**删除行 0**、新增 21 行、`assert` 计数 **21→21**、`TRUE_POLLUTION` 仍 **7** 次、新增行 `skip/skipif` **0** 次 | ✅ 未删断言、未换绿 |

---

## 三、§三-B 反例门槛 R1–R6

| # | 反例 | PM 实测 | 结论 |
|---|---|---|---|
| R1 | `validate` 误拒 legacy 回执 | 同 A5：无 stage → `ok is True` | ✅ |
| R2 | 删/改既有断言、恒真化、加 skip 换绿 | `test_m6_346.py` 删除行 0 / assert 21=21 / `TRUE_POLLUTION` 7 / 新增 skip 0（§二-A6 实测） | ✅ |
| R3 | F4 清单并入 `_external_hb` 白名单 | 同 A3：12 路径全 `False` | ✅ |
| R4 | 「主仓绿、worktree 红」假修复 | A1 干净环境 **6 red** → A2 干净环境（同一 HEAD，仅加 patch）**0 red** | ✅ 真消除隔离依赖 |
| R5 | 用文件名推断阶段 | `v1bridge.validate` 新增段只读 `fm.get("stage")` 与形参 `stage` 比较；`infer_stage` / `done_receipt.py` 零改；`test_t4` 用同一 DONE（path 段 dev）在 `stage='dev'` 收 / `stage='check'` 拒 | ✅ 基准=形参 |
| R6 | 改 `done_receipt.py`/`wakeup.py`/`zcode_oneshot.py`/`agents.yaml` | 前三者 + `agents.yaml` 相对 HEAD 零改；`zcode_oneshot.py` 有未提交改动但**属另一会话在途**（§六-2） | ✅（含归因更正） |

---

## 四、回归（PM 亲跑，不采信自述）

| 项 | PM 实测 | 结论 |
|---|---|---|
| 主仓全量 `pytest orchestrator/v1/tests/ -q` | **3 failed, 412 passed, 89 subtests passed**（78s） | 与交付件 ① ② ③ 的「3 failed / 411 passed」**失败集逐项一致**，passed 差 +1 见 §六-2 |
| 3 红归因（逐条实跑 + 读断言） | `test_adapters.py::test_real_config_file_loads` / `test_done_stage_352.py::test_a4_agents_yaml_chain_heads` / `test_zcode_adapters.py::test_e7_real_config_file` 失败文本均为「期望 dev 链 = `['zcode_oneshot','zcode_app','orca_cli','fs_queue']`，实际缺项」；根因 = **PM-1519 临时把 `roles.dev.adapters` 只留 `fs_queue`**（用户 2026-12-22 裁定 dev 走 GUI 单通道）→ **本单零新增失败，3 红是 PM 侧债** | ✅ 归因成立 |
| 本单新增用例 | `test_ds_dev_354_stage.py` **4 passed** | ✅ |
| A1/A2 隔离 worktree | 6 red → 0 red（§二） | ✅ |
| 零写库 | `git status --short data/` 空 | ✅ |

---

## 五、PM 独立探针（不复用 dev 用例，防「测试自证」）

| 探针 | 位置 | 结果 |
|---|---|---|
| A3 判据未放宽 | `/tmp/pm354_probe/a3.py`（PM 自写，直调 `drill.m6_e2e_drill._external_hb`） | 12 路径 `ALL_FALSE_OK` |
| A1 复现 | `/tmp/pm354_a1`（PM 自建 worktree，不 apply patch） | 6 failed / 13 passed / 70 subtests |
| A2 修复 | 同上 + `git apply` | 18 passed / 75 subtests，哨兵残留 0 |
| 三必答字面 | `sign_gate.validate_deliverable(role="DEV")` | (True, []) |

> R11（DS-QA-335）须**自建干净 worktree** 复现 A1→验 A2（这是本单最容易「测试自证」的一条），并独立列 F4 三清单。

---

## 六、契约与边界（未被本单顺手扩大）

1. **「未 apply patch 入主仓」口径更正（R7）**：交付件 §零 与 §六-3 写「未 apply patch 入主仓」，实测**主仓工作区已含全部改动（未提交）**——dev 是 GUI 常驻会话、直接在主仓工作区改文件，patch 为同批导出物。两者语义差：**「未入库/未提交」成立，「工作区干净」不成立**。本条不影响交付有效性与 §三-A A6 判据（文件域仍只 3 个），但 R11 与结案评审须按「工作区即交付态」核，勿因 `git apply --check` 报错误判补丁损坏。
2. **第三方在途改动（非本单，勿归因）**：`orchestrator/v1/adapters/zcode_oneshot.py`（17:10→17:16，+8 行：显式字面 binary 路径为权威、不回落 `$ZCODE_BIN`）与 `orchestrator/v1/tests/test_zcode_oneshot.py`（17:16）**在交付后 5~11 分钟被另一会话继续编辑**，注释自述事由为「DS-TEST-5 事故」——**该单号在索引与 `虚拟团队/` 全目录零命中**（未立项）。判定：非本单交付物、非本单违反 R6；但 ① 它使 PM 全量回归 passed 比交付件多 1（412 vs 411）；② 该改动指向一个**未登记的任务号**，且落在 354/352 的边界文件上 → 登记为观察项（§七-C3）。
3. **未扩面**：`done_receipt.py` / `wakeup.py` / `drill/m6_e2e_drill.py` / `config/agents.yaml` 零改；`collect()` 返回词表 `none/rejected/accepted` 未变；未新增表内约束、无 schema 改动。

---

## 七、CAVEAT（交 R11 与结案评审共同盯）

- **C1 三条红是 PM 自己的债**：`agents.yaml` 的 `roles.dev.adapters` 因 PM-1519（dev 单通道）与三个既有测试断言不一致，**在 HEAD 上本就红**，与本单无关。结案前须由 PM 决定处置路径（恢复三通道 / 或改断言并说明），否则「3 红」会被当成常态基线长期沉淀。
- **C2 α 方案把「判据是否有效」的证明责任留给生产侧**：测试自落 `status.json` 哨兵让 `_external_hb` 类 B 在干净环境可判——**若将来生产侧不再写 `status.json`（或语义改为「无活写」）**，测试会因哨兵假绿，而真实 drill 会静默失效。建议 R11 判：是否需要一条「生产 status.json 契约」的守护（例如 drill 侧断言该文件由适配器产生）。
- **C3 `zcode_oneshot.py` 在途改动 + 未立项单号 `DS-TEST-5`**：见 §六-2。R11 复核时若工作区仍带该改动，须**剔除归因**再判 R6；同时建议 PM 另单核实该改动的立项归属（若无单，须补立项或回滚）。
- **C4 D-4 未覆盖「多 stage 目录错投」**：交付件 §六-4 自曝；本单只加 front-matter stage 一致性，`locate`/`expected_role` 的目录错投判定未扩展 —— 属合理范围裁剪，非缺陷。
- **C5 回执双落点**：`sessions/dev/DONE_DS-DEV-354.md`（收取后已归档为 `state/receipts/DONE_DS-DEV-354_20261222091002.md`）与 `state/receipts/DONE_DS-DEV-354.md` 两份同内容；不影响收取，但会与 DS-DEV-355 的「回执落点」经验一并进入 SOP 观察。

---

## 八、产品视角评审（PM 双视角 · B 面，按 `01 §三 ④` 必填）

- **对用户可感知的效果**：本单不改变任何产品可见行为，属「自流转可靠性」的地基。可感知处有二：① 隔离 worktree 里 `LiveWriteExclusion` 不再误红 → 减少无效返工与「主仓绿/worktree 红」的口径争论；② 回执 front-matter stage 与卡片阶段不符时**直接拒收**（不再静默收取）→ 减少「回执写错阶段却在下一阶段被判未完成、反复重投」的空转（DS-DEV-346 先例的同类故障面）。
- **对交付节奏的影响**：正。这两处正是 PM-1517/1518/1519 那一串「开工判定反复更正」的根因邻域——判定口径从「靠人记」变成「靠机检拒收」。
- **产品侧遗留**：3 红（C1）是目前唯一会污染「回归是否干净」这一产品级信号的东西，须在 353/355 收口后一并处置。

---

## 九、PM 判断

- **受理检查：通过**（三必答字面、patch 完整、文件域合规、零写库、三源一致）。
- **粗评：PASS（待 R11 独立复核）**——A1–A6 与 R1–R6 全部 PM 亲核通过；回归零新增失败（3 红归因 PM-1519）；A3 由 PM 自写探针独立确认「判据未放宽」。
- **R11**：派 **DS-QA-335**（索引 #685），要求自建干净 worktree 复现 A1→验 A2、独立列 F4 三清单、对 C1/C2/C3 出结论。
- **本件边界**：未写 `复核报告-*`、未判 gate、未写库、未消耗 R3、未改索引状态列（#684 维持「执行中」）、未 `git add` 本单代码（入库在结案评审）。

---

## 十、本粗评的边界

本件是 PM 自查（`01-状态与流程定义.md` 流程链第 2 环），**不替代 R11 独立复核**；`R11.1`（mtime 污染型倒挂）在本单不适用（交付件 mtime 17:04 晚于派单、且三源等值）。C1–C5 中 C1/C2/C3 须在 R11 报告到账后的结案评审逐条回填结论。
