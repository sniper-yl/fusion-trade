# 交付：DS-DEV-354 · 测试基础设施加固（D-3 隔离 worktree 可跑）+ 收取侧加固（D-4 validate 比 frontmatter stage） · 开发

> **单号** DS-DEV-354　**索引** #684　**派单回合** PM-1515　**R11** 预取 DS-QA-335（#685）
> **基线** HEAD `e31d637`（= `4b118fe` + PM-1517/1518/1521；本单三目标文件与 `4b118fe` 逐字节一致，patch 在两者上均可 apply）
> **方案** D-3 = **α**（测试侧 setUp/tearDown 自落临时 `status.json` 哨兵，不动生产判据）；D-4 = `validate` 以形参 `stage` 比对 front-matter stage
> **交付角色** 开发　**交付时间** 2026-12-22

---

## §零 影响面声明

### 改动文件（3，全部在 `orchestrator/v1/`，patch 逐字节可核）

| # | 文件 | 改动 | 对应 |
|---|---|---|---|
| 1 | `orchestrator/v1/v1bridge.py` | `validate()` 新增 front-matter stage 一致性判据：有 stage 且 ≠ 期望 → `stage_mismatch:` 拒收（不进 warnings 通道）；缺 stage → `stage_missing:` 只记 warning 不拒收 | D-4 |
| 2 | `orchestrator/v1/tests/test_m6_346.py` | `LiveWriteExclusion.setUp` 自落临时 `state/zcode_app/dev/status.json` 哨兵（仅当磁盘无任何 `status.json` 时），新增 `tearDown` 精确清理 | D-3 |
| 3 | `orchestrator/v1/tests/test_ds_dev_354_stage.py` | **新增** D-4 单测 T1–T4（stage_mismatch 拒 / stage_missing warning / 一致不变 / 基准=形参） | D-4 |

### 未改动（边界，硬约束 §五）

- **352 已结案语义零改**：`orchestrator/v1/done_receipt.py`（复合键）、`orchestrator/v1/wakeup.py`（判定）、`orchestrator/v1/adapters/zcode_oneshot.py`（契约）、`orchestrator/v1/config/agents.yaml`（oneshot 行）——`git status` 对这 4 处为空。
- **生产判据零改**：`orchestrator/v1/drill/m6_e2e_drill.py` 未改（方案 α 只补测试环境依赖，不碰 `_external_hb`）。F4 三条「绝不放宽」清单、`TRUE_POLLUTION` 与全部负向断言原样保留（未删/未恒真化/未加 skip）。
- **零写库**：全程 `git status --short data/` 为空。
- **未 `git add` / 未 `commit` / 未 `push`**；未 apply patch 入主仓；未改索引状态列 / 台账 / 粗评 / 复核报告；未判 gate、未消耗 R3、未碰 `SL-*`。

### patch

`虚拟团队/流转/patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch`（仅含上述 3 文件；`git apply --check` rc=0，MD5 见 §七）。

---

## §一 方案选择与理由

### D-3：选 α，不选 β，且不改生产判据

- **根因（F1/F3 实测）**：`m6_e2e_drill.py` 的 `_external_hb`（`m6_e2e_drill.py:280`）类 B 判据依赖磁盘 `state/<host>/**/status.json` 存在（`m6_e2e_drill.py:340-347`），且读的是**模块级** `V1_ROOT`（`m6_e2e_drill.py:52`），不读 `Drill.root`。因此隔离 worktree 无运行时产物时，适配器活状态树（`state/zcode_app/dev/events.jsonl` 等）不被识别为「外部活写入」→ 被判为演练自身污染 → `LiveWriteExclusion` 误红。`self.d.root` 隔离不了它（F3）。
- **选 α**：测试在 `setUp` 里「自落」临时 `status.json` 哨兵，使 `_external_hb` 类 B 在干净环境也能识别适配器活状态树；`tearDown` 精确 `unlink` 清理。**PM 主仓已有真实 `status.json` 时不建、不覆盖** → 主仓行为零变化。这是「测试侧补齐它所依赖的环境」，而非「放宽被测判据」。
- **不选 β**：β 要改 `_external_hb` 让类 B 不依赖磁盘 → 直接动生产判据、且有掩盖真泄漏风险，与 §五.2「不放宽三类清单」冲突。
- **不放宽判据**：`_external_hb` 源码零改；`TRUE_POLLUTION` 与 F4 三条清单仍返回 `False`（A3 探针双向核验，见 §二）。

### D-4：比较基准 = `validate` 形参 `stage`

- `validate(task, done, stage, pending_epoch)` 的 `stage` 由 `collect()` 传入 `task["state"]`（= board 当前阶段）。新增判据只读 `fm.get("stage")`，与形参 `stage` 比较，**不从文件名/路径推断**（`infer_stage` 未改动，`done_receipt.py` 零改）。
- 三态：`fm.stage` 存在且 ≠ 期望 → `stage_mismatch:` 拒收（阻断，非 `naming_drift:`，故不进 warnings 通道）；`fm.stage` 缺失 → `stage_missing:` 只记 warning，**不拒收**（沿用 DS-DEV-352 A3 legacy 三态，R1）；相等 → 无新增 reason/warning，行为不变（T3）。
- `collect()` 返回词表 `none/rejected/accepted` 未改。

---

## §二 A1–A6 逐条映射（实测）

| 项 | 判据 | 实测 | 结论 |
|---|---|---|---|
| A1 | 干净隔离 worktree（无 `status.json`）跑 `test_m6_346.py` 复现 6 失败 | HEAD `e31d637`、**不 apply patch**、磁盘 0 个 `status.json` → `6 failed, 13 passed, 70 subtests passed` | ✅ 复现 |
| A2 | 干净隔离 worktree（apply patch）跑 `test_m6_346.py` → LiveWriteExclusion 14 passed / 75 subtests，0 red | HEAD+patch、磁盘 0 个 `status.json` → `18 passed, 75 subtests passed`（含新增 D-4 4 例）；teardown 后 `status.json` 残留 = 0 | ✅ 全绿 |
| A3 | 独立列 F4 三条「绝不放宽」清单逐条验 `_external_hb` 返回 `False`（不新增/削弱） | 探针覆盖 list1（tasks/inbox、PENDING、派单、交付、台账）/ list2（00-任务闭环索引、台账、流水）/ list3（tasks/test、tasks/dev、state/deliver.jsonl、evil.jsonl）→ **主仓与 worktree 两处 `ALL_FALSE_OK`** | ✅ 未放宽 |
| A4 | PM 主仓（含 live 状态）跑 `test_m6_346.py` → 14 passed / 75 subtests（与 A2 一致） | 主仓（`orchestrator/v1/state/zcode_app/*/status.json` 存在）→ `14 passed, 75 subtests passed`；D-4 单测 `4 passed` | ✅ 一致 |
| A5 | patch 相对基线 `git apply --check` rc=0，仅含 2(+1) 文件 | `git apply --check` 在 `/tmp` 干净 HEAD 树 rc=0；patch 含 3 个 `diff --git`（2 改 + 1 新），无 `data/`、无 `agents.yaml` | ✅ |
| A6 | 零写库：`git status data/` 全程空；state/ 只读 | `git status --short data/` 空；未触 `data/` | ✅ |

---

## §三 R1–R6 反例核验

| 项 | 反例 | 实测 | 结论 |
|---|---|---|---|
| R1 | `validate` 对「无 stage 的 legacy 回执」也拒收 → FAIL | D-4 单测 `test_t2_stage_missing_is_warning_not_reject`：无 stage → `ok is True` 且 `meta.warnings` 含 `stage_missing:` | ✅ 不误拒 legacy |
| R2 | 靠删/改既有断言、`TRUE_POLLUTION`、加 skipif 换绿 → FAIL | `git diff` 对 `test_m6_346.py` 新增行含 0 个 `skip/skipif`、0 个被删的 `assert`/`TRUE_POLLUTION`；`TRUE_POLLUTION` 仍出现 7 次 | ✅ 未换绿 |
| R3 | 把 F4 清单并入 `_external_hb` 白名单 / 让 F4 落白名单 → FAIL | A3 探针：F4 三清单全部 `_external_hb` → `False`（两处环境一致） | ✅ 未并入 |
| R4 | D-3 只「主仓绿、worktree 红」→ FAIL | A1 干净环境 **6 red** → A2 干净环境 **0 red**（同一 HEAD，仅加 patch）；非「主仓绿/worktree 红」 | ✅ 真消除隔离依赖 |
| R5 | `validate` 用文件名推断阶段（`infer_stage(name)`）→ FAIL | 新增代码只读 `fm.get("stage")` 与形参 `stage` 比对；diff 中 `infer_stage` 仅出现在注释，无调用；`done_receipt.py` 零改 | ✅ 基准=形参 |
| R6 | 改动 `done_receipt.py`/`wakeup.py`/`zcode_oneshot.py`/`agents.yaml` → FAIL | `git status` 对上述 4 文件为空 | ✅ 零改 |

---

## §四 全量回归计数（两轮 + 主仓，失败集逐项一致）

命令（两处同一套）：`PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/ -q`

| 轮 | 环境 | 结果 | 失败集 |
|---|---|---|---|
| ① 干净隔离 worktree（HEAD+patch，磁盘 0 个 `status.json`） | `/tmp/wt354_head` | `3 failed, 411 passed, 89 subtests passed` | 见下（3 项） |
| ② 干净隔离 worktree（HEAD+patch，**自建 1 个 `status.json` 模拟主仓 live**） | `/tmp/wt354_head` | `3 failed, 411 passed, 89 subtests passed` | 见下（3 项，与①逐项相同） |
| ③ PM 主仓（HEAD+patch，真实 live 状态） | 主仓 | `3 failed, 411 passed, 89 subtests passed` | 见下（3 项，与①②逐项相同） |

三处失败集**逐项一致**（`diff` 为空）：

- `test_adapters.py::TestLoader::test_real_config_file_loads`
- `test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads`
- `test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file`

**这 3 项与本单无关（已证伪归属）**：三者都读 `orchestrator/v1/config/agents.yaml`，断言 dev 链为 `['zcode_oneshot','zcode_app','orca_cli','fs_queue']`；HEAD `e31d637` 上该文件已被 **PM-1519 提交**改为「dev 链暂只留 `fs_queue`（bridge 出库）」，故在 HEAD 上这 3 例本就红——在 **HEAD 不 apply 本单 patch** 的工作树上复跑同样 `3 failed`（证明是 HEAD 与基线 `4b118fe` 的漂移，非本单引起）。本单影响域（`test_m6_346.py` + `test_ds_dev_354_stage.py`）在两环境逐项一致、全绿。

> 说明：「两轮失败集逐项一致」的判定取 ① vs ②（同一 HEAD+patch，唯一变量 = 是否含 live `status.json`），③ 作为真实主仓旁证，三者全一致。

---

## §五 三必答

### 数据口径声明

**不适用（本单不改任何数据口径）**。本单只改两处**控制面**：① 测试基础设施（`LiveWriteExclusion` 补环境依赖）；② 回执收取判据（`validate` 增 front-matter stage 一致性）。不触 `data/`、不改复权/因子/回测任何口径、零写库（A6 已核 `git status data/` 为空）。故无「数据口径」需声明。

### 指标来源声明

**不适用（本单不产生/不改任何指标）**。改动全部在 `orchestrator/v1/` 的控制面代码与测试；`src/`（因子/选股/信号/回测）零改，无指标计算、无指标来源、无阈值判据裁定。

### 未成交声明

**不适用（本单非交易/回测/信号链路）**。本单属「测试基础设施 + 收取侧判据」，不产出交易信号、不跑回测、不涉撮合/未成交统计，故无「未成交」栏。

---

## §六 如实登记（自曝项）

1. **3 项 HEAD 漂移失败（非本单）**：`test_adapters` / `test_done_stage_352` / `test_zcode_adapters` 的 agents.yaml 链断言在 HEAD `e31d637` 上红，根因是 PM-1519 提交的 `orchestrator/v1/config/agents.yaml`（dev 链 bridge 出库）与既有测试断言不一致。**已在 HEAD 不 apply 本单 patch 上复现同样 3 red**，证明与本单无关；本单按 §五.1 不碰 `agents.yaml`。该项应由 PM 归口（疑与 DS-DEV-355「bridge 出库」配套更新测试，或另立单），本单不顺手修。
2. **基线口径**：派单写基线 `4b118fe`，实际当前 HEAD 为 `e31d637`（`4b118fe` + PM-1517/1518/1521）。本单三目标文件在 `4b118fe` 与 `e31d637` 逐字节一致，patch 在两者上均 `git apply --check` rc=0，故以 HEAD 作 worktree 基线不引入偏差；「两轮」判定据此取「同一 HEAD+patch、唯一变量=live `status.json`」。
3. **α 会短暂写 `state/zcode_app/dev/status.json`**：仅当磁盘无任何 `status.json` 时（即干净 worktree），`setUp` 建哨兵、`tearDown` `unlink`。主仓有真实 `status.json` 时不建、不覆盖；实测 teardown 后残留 = 0。
4. **D-4 未新增对「多 stage 目录错投」的判据**：仍按既有 `locate`/`expected_role` 行为；本单只加「front-matter stage 一致性」，未扩展目录错投判定。
5. **回执双落点**：按派单 §十 R7（PM-1518/1519，口径优先于 §六）回执投 `orchestrator/v1/sessions/dev/DONE_DS-DEV-354.md`（`locate` 扫描落点）；同时按提示词 ⑤ 与 §六 导出副本到 `orchestrator/v1/state/receipts/DONE_DS-DEV-354.md`（收取通过后的归档目录）。两份 front-matter 一致（`stage: dev`，= board 当前阶段 `dev`）。
6. **无新增表内约束 / 无 schema 改动**：本单不涉库结构。

---

## §七 MD5 表（产物）

| 文件 | size | mtime (+0800) | MD5 |
|---|---|---|---|
| `虚拟团队/流转/patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch` | 7887 B | 2026-12-22 16:51:13.419198664 | `fd87dd1beb1d762544c4add6f01925a0` |
| `orchestrator/v1/v1bridge.py` | 10174 B | 2026-12-22 16:45:15.678392328 | `471d16f591ed75c5902d1e177653da35` |
| `orchestrator/v1/tests/test_m6_346.py` | 14595 B | 2026-12-22 16:46:07.959897074 | `a49e0eacefc1645dabfb5b5a0d465476` |
| `orchestrator/v1/tests/test_ds_dev_354_stage.py` | 3500 B | 2026-12-22 16:50:47.323175816 | `16c753bf2df46272049a487fdce7bb44` |

---

## Evidence Matrix

> 全部数值为本次实测（`pytest` / `git apply` / 探针脚本）；符号 `_external_hb`、`stage_mismatch`、`stage_missing` 均在上文 §一/§二/§三 正文可定位。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `PYTHONPATH=orchestrator/v1 pytest orchestrator/v1/tests/test_m6_346.py -q`（HEAD `e31d637`、无 patch、0 个 status.json） | `6 failed, 13 passed, 70 subtests passed`（D-3 复现） | `/tmp/wt354_head`（取证树，结案删） | 2026-12-22 16:5x | — | — |
| E2 | 同上 + `git apply patch` 后跑 `test_m6_346.py` 与 `test_ds_dev_354_stage.py` | `18 passed, 75 subtests passed`；teardown 后 status.json 残留=0 | `虚拟团队/流转/patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch` | 2026-12-22 16:51:13.419198664 | 7887 B | `fd87dd1beb1d762544c4add6f01925a0` |
| E3 | `python /tmp/dsdev354/probe_a3.py`（调 `_external_hb` 于 F4 三清单代表路径） | `ALL_FALSE_OK`（主仓与 worktree 一致；list1/2/3 全 `False`） | `orchestrator/v1/drill/m6_e2e_drill.py`（`_external_hb` 未改，仅取证） | 2026-12-22（未改） | — | — |
| E4 | `PYTHONPATH=orchestrator/v1 pytest orchestrator/v1/tests/ -q` ×3（干净无 status.json / 干净+status.json / 主仓） | 三轮均 `3 failed, 411 passed, 89 subtests passed`，失败集 `diff` 为空 | `orchestrator/v1/v1bridge.py` | 2026-12-22 16:45:15.678392328 | 10174 B | `471d16f591ed75c5902d1e177653da35` |
| E5 | `git apply --check patch` + `git status --short data/` + `grep -c "^diff --git" patch` | rc=0；`data/` 空；patch 含 3 文件（2 改+1 新） | `orchestrator/v1/tests/test_ds_dev_354_stage.py` | 2026-12-22 16:50:47.323175816 | 3500 B | `16c753bf2df46272049a487fdce7bb44` |

---

## §七 独立复验补记（开发 · 2026-12-22 pm-review 触发 · 追加不改写，末尾优先）

> 触发：卡片进入 pm-review，按「不采信自述、亲自复跑」在**干净隔离 worktree**（`git worktree add --detach 4b118fe`，无 live status.json）对本单 patch 做独立复验。取证 worktree 留在 `/tmp`，结案同批删。

### 7-A 复验通过项（与本单 patch 直接相关）
- **A1 复现**：干净树不 apply patch 跑 `test_m6_346.py` → `6 failed, 13 passed, 70 subtests`（5 个类 B subfail：resp.jsonl/events.jsonl/deliver.jsonl/dedup.json/qa/req.jsonl + test_t3）。与 §E1 一致。
- **A2 修复**：apply patch 后同树跑 → `14 passed, 75 subtests`，**0 failed**；跑完 `find orchestrator/v1/state -name status.json` 为空（tearDown 精确清理生效，无残留）。
- **D-4 回归**：`test_ds_dev_354_stage.py`（T1–T4）+ `test_done_stage_352.py` → `18 passed, 9 subtests`；`v1bridge.py --selftest` → `18 passed`。
- **v1bridge 全部消费方无破坏**：`test_080_isolation_guard / test_dev337 / test_drift_hold_zombie_DSDEV331 / test_min_loop_contract / test_wakeup` 合跑 → `61 passed, 6 subtests`（干净树全绿；主仓此前 080 的 1 失败确系 `/tmp` 残叶，复验不复现）。
- **patch 零新增失败（§三-C）**：同一干净树 `pytest orchestrator/v1/tests/` patch 前 `13 failed/402 passed` → patch 后 `7 failed/407 passed/89 subtests`，差集恰为 m6_346 相关 6 项转绿，**无任何新增失败**。剩余 7 项为基线 4b118fe 固有的 agents.yaml 链漂移类（zcode_adapters e5/e6/hold×5 + zcode_oneshot t5/t7），**不 import v1bridge/m6_346，与本单无关**。
- **patch 完整性**：`git apply -R --check` 对当前主仓工作树可逆 → 交付 patch 与工作树三文件逐字节一致；`grep ^diff` = 3 文件（2 改 + 1 新），无越界。

### 7-B ⚠️ 并发漂移发现（§八 双会话竞态，须提请 PM 粗评/入库注意）
- 自交付件 §四/§六 定稿后，**主仓工作树已漂移**：`orchestrator/v1/adapters/zcode_oneshot.py`（+8/−2）与 `tests/test_zcode_oneshot.py`（+4）现被**其它会话未提交改动**（非本单 patch 内容）。
- 实测主仓全量现为 **8 failed / 407 passed**（较 §E4 的 3 failed/411 多出 5 个 `test_zcode_adapters` 失败），根因即上述 foreign `zcode_oneshot.py` 改动打破 zcode 适配器链用例——**与本单 D-3/D-4 无关**（已用干净 base worktree 的 patch 前后差集证明）。
- **对 §六 R6 自述的时效性更正**：原文「`git status` 对 done_receipt/wakeup/**zcode_oneshot**/agents.yaml 为空」在当下主仓对 `zcode_oneshot.py` **已不成立**（现 M）；该 M 属并发他单，本单 patch 未触碰。
- **入库硬提示**：PM 结案提交**只准点名 3 个在范围文件**（`v1bridge.py` / `tests/test_m6_346.py` / `tests/test_ds_dev_354_stage.py`），**严禁 `git add orchestrator/v1/` 或 `git add -A`**——否则会把 foreign zcode_oneshot 改动与整片管道状态卷入本单提交（AGENTS §八 撞车实录）。

### 7-C 三个必答声明（本次复验口径未变）
- **数据口径声明**：不涉行情/数据库；复验仅读 `git diff` / `git show 4b118fe` 提交物与 `/tmp` 干净 worktree 文件现状。
- **指标来源声明**：复验数字全部 `PYTHONPATH=orchestrator/v1 pytest … -q` 实测（见 §7-A 逐条），非采信提交方自述。
- **前视偏差声明**：复验用离线代码与测试断言，不涉历史行情时点，无前视。

> 结论：**本单交付（代码 + patch + 四件套）独立复验成立，A1–A6 / R1–R6 / §三-C 全过**；唯一新增风险为主仓工作树被他单 `zcode_oneshot.py` 改动污染导致 §E4/R6 数字过期，已如实标注并给出入库点名约束。状态提请 PM 由「执行中」按流程推进（开发不改索引）。
