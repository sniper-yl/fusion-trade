# 派单：DS-QA-335 · DS-DEV-354 测试基础设施加固（D-3）+ 收取侧 stage 比对（D-4）· R11 独立复评

> **单号**：DS-QA-335　**复核对象**：DS-DEV-354（索引 #684，状态「执行中」→ 本单派出后由 PM 升「待复核」）
> **派发角色**：PM（台账 PM-1527）　**承接角色**：测试/质量　**性质**：R11 独立复评
> **独立性要求（R11）**：独立会话产出，不采信 dev/PM 自述；所有数字与结论独立重跑或构造探针，附可复跑证据。
> **基线 commit**：`0ab4ea8`（HEAD，仅含 PM 侧管道/索引/台账改动，与 354 文件域零交集）
> **被复核改动边界**：patch `patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch`（**MD5 `fd87dd1beb1d762544c4add6f01925a0`**，3 文件 = 2 改 + 1 新）；**改动已在 PM 主仓工作区未提交**（`M v1bridge.py` / `M tests/test_m6_346.py` / `?? tests/test_ds_dev_354_stage.py`），不是「只在 patch 里」
> **背景链**：`复核报告-DS-QA-333` §五 D-3/D-4（R11 登记的非阻断观察项）→ 用户 2026-12-22 点名「合并成一个 P3 单」→ PM-1515 立项（#684）→ PM-1517 建卡 → dev 交付 17:04/17:05 → **PM-1526 粗评 PASS**（`粗评-DS-DEV-354-测试基础设施与收取侧加固-PM.md`）→ 本单

---

## §一 复核对象

| 文件 | 改动 | 语义 |
|---|---|---|
| `orchestrator/v1/v1bridge.py` | +12/−1 | `validate()` 新增 front-matter stage 一致性：有 stage 且 ≠ 形参 `stage` → `stage_mismatch:` **拒收**（不进 warnings）；缺 stage → `stage_missing:` **只记 warning 不拒收** |
| `orchestrator/v1/tests/test_m6_346.py` | +21/−0 | `LiveWriteExclusion.setUp` 在磁盘无任何 `status.json` 时自落临时哨兵、`tearDown` 精确清理（方案 α，**不动生产判据**） |
| `orchestrator/v1/tests/test_ds_dev_354_stage.py` | 新 3500B / 4 例 | D-4 单测 T1–T4（stage_mismatch 拒 / stage_missing warning / 一致不变 / 基准=形参） |

**边界文件（本单硬约束零改）**：`orchestrator/v1/done_receipt.py`、`orchestrator/v1/wakeup.py`、`orchestrator/v1/drill/m6_e2e_drill.py`、`orchestrator/v1/config/agents.yaml`。

---

## §二 复评判据（B1–B6，逐项独立实测）

> PM 已在粗评 §二/§三/§四/§五 给出实测值，**QA 须独立重跑，不得引用 PM 数字**。标「**必做**」者为本单验收核心。

1. **B1 隔离环境根因可复现（必做，最高优先）**：**自建干净 worktree**（`git worktree add --detach /tmp/<自定> HEAD`，不复用 dev 或 PM 的 `/tmp/pm354_a1`），确认 `find . -name status.json` = 0、无 `state/zcode_app`，**不 apply patch** 跑 `tests/test_m6_346.py` → 必须复现 **6 failed / 13 passed / 70 subtests**，且 SUBFAILED 面为 `state/zcode_app/{dev/resp.jsonl,dev/events.jsonl,deliver.jsonl,dedup.json,qa/req.jsonl}` + `test_t3_e4_live_write_ignored_but_leak_caught`。**同时核根因**：`drill/m6_e2e_drill.py::_external_hb` 类 B 是否读**模块级** `V1_ROOT`（而非 `Drill.root`）→ 判「测试补环境」与「生产判据放宽」的界线是否站得住。
2. **B2 修复后双环境一致（必做）**：同一干净 worktree `git apply` patch（rc=0）后跑 `test_m6_346.py` + `test_ds_dev_354_stage.py` → **18 passed / 75 subtests**，且 **tearDown 后 `status.json` 残留 = 0**；PM 主仓（有真实 `status.json`）同两文件亦 **18 passed / 75 subtests**，且**未新建/未覆盖**真实 `status.json`（须给出主仓 `state/zcode_app/*/status.json` 的 mtime 前后对照）。
3. **B3 判据未放宽（必做）**：**独立列** F4 三条「绝不放宽」清单，逐条验 `_external_hb(rel)` 返回 `False`——至少含 `state/receipts/DONE_*.md`、`sessions/*/DONE_*.md`、`虚拟团队/05-台账.md`（及 `流转/05-台账.md`）、`state/leak_dir/x.md`、`流转/00-任务闭环索引.md`、`流转/01-任务变更流水.md`、`tasks/test/*`、`tasks/dev/*`、`state/deliver.jsonl`、`evil.jsonl`。**不得只跑 dev 新增用例**；并核 `TRUE_POLLUTION` 用例与全部负向断言**未被删改/恒真化/加 skip**（给 `git diff` 证据：删除行数、`assert` 计数、`skip` 计数）。
4. **B4 D-4 三态语义（必做）**：独立构造（不复用 `test_ds_dev_354_stage.py`）——① `fm.stage="check"` 在 `stage="dev"` 下 → `ok is False` 且 reason 含 `stage_mismatch:`、**且该串不在 `meta["warnings"]`**；② `fm` 缺 stage → `ok is True` + warnings 含 `stage_missing:`；③ stage 相等 → 无新增 reason/warning；④ 同一 DONE（路径段 `dev`、`fm.stage=dev`）以 `stage='dev'` 收 / `stage='check'` 拒 → 证明比较基准是**形参**而非文件名/路径（`infer_stage` / `done_receipt.py` 零改）。
5. **B5 零回归 + 3 红归因独立核（必做）**：主仓全量 `PYTHONPATH=orchestrator/v1 pytest orchestrator/v1/tests/ -q`；PM 实测 **3 failed / 412 passed / 89 subtests**，失败集 = `test_adapters.py::TestLoader::test_real_config_file_loads`、`test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads`、`test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file`。**须独立证伪归属**：在 HEAD **不 apply 本单 patch** 的工作树上复跑同三例 → 同样 3 red（证明是 PM-1519 把 `roles.dev.adapters` 临时只留 `fs_queue` 引起的既有漂移，非本单新增失败）。**注意**：若 `passed` 数与本单交付件自述（411）差 +1，须查明来源（见 §四-1）。
6. **B6 patch 双向 + MD5 + 未入库口径（必做）**：干净 HEAD 正向 `git apply --check` **rc=0**；**PM 主仓 `--check` 会报错**（改动已在工作区）——须判这是「已应用」而非「补丁损坏」，给证据（三文件 MD5 = `471d16f591ed75c5902d1e177653da35` / `a49e0eacefc1645dabfb5b5a0d465476` / `16c753bf2df46272049a487fdce7bb44`，与交付件 §七 一致）；patch 仅 3 个 `diff --git`，无 `data/`、无 `agents.yaml`、无 `SL-*`；`git status --short data/` 空。

---

## §三 取证窗纪律（本单专属）

- **工作区有第三方在途改动**：`orchestrator/v1/adapters/zcode_oneshot.py` 与 `orchestrator/v1/tests/test_zcode_oneshot.py` 在 354 交付后（17:10 / 17:16）被**另一会话**继续编辑，注释自述事由为「DS-TEST-5 事故」——**该单号在索引与 `虚拟团队/` 全目录零命中（未立项）**。判 B6/R6 时须**剔除该改动归因**（它不在 354 patch 内、mtime 晚于交付）；并在报告中单列一句结论（见 §五 观察项 O-2）。
- 探针一律落 `/tmp`，**禁向 `虚拟团队/流转/` 写任何临时件**；取证期间若发现 `流转/` 有非本单新增文件，先记录 mtime 再判。
- 干净 worktree 用完自行 `git worktree remove --force` + `git worktree prune`，不留残留。

---

## §四 交付要求

1. **报告落点**：`虚拟团队/流转/复核报告-DS-QA-335-DS-DEV-354-测试质量.md`（非 PM worktree 交付须同批导出，见 `纲领/05-公共条款.md` §一）。
2. **回执**：`orchestrator/v1/sessions/qa/DONE_DS-QA-335.md`（**PM-1527 实测更正**：卡片 `role=QA` → 收取侧期望目录是 `sessions/**qa**/`，`advance` 已把 `PENDING_DS-QA-335.md` 投到 `sessions/qa/`；front-matter 必含 `task_id: DS-QA-335` / `stage: check` / `role: qa`，与卡片当前态一致；骨架只校验收取、绝不代写）。
   > **2b. 回执双件（R7 补正 · PM-1530）**：**必须另写一件** `orchestrator/v1/sessions/qa/DONE_DS-DEV-354.md`，front-matter 为 `task_id: DS-DEV-354` / `stage: test` / `role: qa`——被复核单 354 的卡片当前在 `test` 态等这张回执（先例 `DONE_DS-DEV-351_20261221160502.md` / `DONE_DS-DEV-343.md` 同形）。**只写本单 335 那一件，354 的卡片会永远停在 `test`**（PM-1530 在 299 上实测踩过：单件回执使被复核单无法收口）。两件内容可同文，但 `task_id` / `stage` 必须各按其卡。骨架只校验收取，两件都由 QA 自己落盘。
3. **报告必含**：结论（PASS / PASS_WITH_CAVEAT / FAIL）、B1–B6 逐项实测与可复跑命令、三必答声明（数据口径声明 / 指标来源声明 / 未成交/未执行记录——本单属工程加固，后两栏写「不适用 + 理由」）、CAVEAT 清单、观察项。
4. **禁止**：不得改索引状态列 / 台账 / 交付件正文；不得判 gate、不得写库、不得消耗 R3、不得 `git add .` / `-A`、不得碰 `SL-*`、不得替 PM 结案。

---

## §五 PM 已登记、待 QA 给结论的观察项

- **O-1（C1，PM 侧债）**：`agents.yaml` 的 `roles.dev.adapters` 因 PM-1519（用户 2026-12-22 裁定 dev 走 GUI 单通道）与三个既有测试断言不一致，**在 HEAD 上本就 3 red**。请给结论：这 3 红应在「恢复三通道」还是「改断言并说明」路径上消解（QA 只出建议，处置由 PM 决定）。
- **O-2（C3）**：`zcode_oneshot.py` 在途改动 + 未立项单号 `DS-TEST-5`——请判该改动是否与 354/352 边界冲突、是否需 PM 另单核实立项归属或回滚。
- **O-3（C2）**：α 方案把「判据有效性」的证明责任留给生产侧（测试自落 `status.json` 哨兵）。若生产侧将来不再写 `status.json`，测试会假绿而真实 drill 静默失效。请判是否需要一条「生产 `status.json` 契约」守护。
- **O-4（C4）**：D-4 未覆盖「多 stage 目录错投」（dev 自曝，属合理裁剪）——确认即可，不必加严。

---

## §六 编号与归属

| 项 | 值 |
|---|---|
| 本单号 | DS-QA-335（索引 **#685**，PM 预取未消耗，本单物化） |
| 被复核单 | DS-DEV-354（索引 #684） |
| R11 预取链 | `派单-DS-DEV-354` §十 ⑤ 写定「派 R11 DS-QA-335（#685）」 |
| 结案预取 | 354 结案评审由 PM 执行，回合号 ≥ **PM-1528** |
| 归线 | `DS-QA-*` 属系统线（DS），由 PM 派单、PM 入库；**不含任何 `SL-*` 件** |
