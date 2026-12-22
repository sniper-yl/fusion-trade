# 派单：DS-DEV-355 · 自流转收尾卫生 —— ① `state/bridge/` 运行时态出库 ② 派单 SOP 补「建卡」

> **单号**：DS-DEV-355　**索引**：**#686**（#683 已预取 DS-QA-334、#685 已预取 DS-QA-335，均未物化，不复用）　**台账回合**：PM-1517（派发）
> **派发角色**：PM（系统线）　**承接角色**：开发　**任务性质**：配置 + 文档 + 仓库索引卫生，P3
> **来源**：用户 2026-12-22 点名「起草第 3+4 步的派单」（指 PM 在会话中给出的 DSH 去除五步中的第 3、4 步）+ PM-1517 只读实测
> **立单时间**：2026-12-22　**基线**：`706d258`（= gitea master）
> **R11**：适用，预取 **DS-QA-336**（索引 #687）　**结案回合**：预取 **≥PM-1518**

> **⚠️ R7 更正注记（2026-12-22 PM-1518，**口径优先于 §六**；本单第二次投递专用）**：
> 1. **回执落点 = `orchestrator/v1/sessions/dev/DONE_DS-DEV-355.md`**（与 `sessions/dev/PENDING_DS-DEV-355.md` 一致）。§六 写的 `orchestrator/v1/state/receipts/DONE_DS-DEV-355.md` 是**骨架收取通过后的归档目录**（`v1bridge.collect` 收取时自己 `_move_keep` 过去），投到那里 `locate` **看不见**（只扫 `sessions/<role>/`）→ 上一次投递（`pid 3163430`，07:00:25Z）已把交付件 + patch + 回执全部产出，**唯独回执投错了目录**，卡片因此停在 `dev` 未收取。`state/receipts/DONE_DS-DEV-355.md`（07:15Z 那份）PM 不动、也不认作回执。
> 2. **本次只需「核验 + 在正确落点重投回执」，不得重做交付件**：`虚拟团队/流转/交付-DS-DEV-355-*.md`（22,238B）与 `patch-DS-DEV-355-*.patch`（233,343B，MD5 `168bf6ce6ddd…`）已在盘；请复核 A1–A6 仍成立（尤其 A1：17 个 bridge 文件磁盘仍在、`git ls-files` 为空；A4：主仓 `test_m6_346` 仍 14 passed/75 subtests），然后在正确落点重写回执（front-matter `task_id` / `stage: dev` / `role: dev`）。若复核发现交付件与磁盘现状不符，按实修正交付件并在「如实登记」栏写明。
> 3. **§乙 追加要求 5**（本单新增，须写进 `dispatch_template.md` 新节）：**「回执落点」必须是 `sessions/<role>/DONE_<单号>.md`**；`state/receipts/` 只是收取通过后的归档目录，不得作为投递点。这一条正是本单踩到的坑，A5 的「只增不删」口径不变。
> 4. **（PM-1519 追加）执行通道已切换**：`orchestrator/v1/config/agents.yaml` 的 `roles.dev.adapters` 已临时只留 `fs_queue`，骨架**不再自动投递**本单的 dev 回合——原因是 `zcode_oneshot` 与本机常驻 GUI 开发会话并发时**挂在启动阶段、零模型请求**（实测墙钟 22min / CPU 2s）。本次收尾回合请由 **GUI 常驻开发会话**（`state/agents_runtime.json` 的 `dev.zcode_app`）执行；交付件与 patch 已在盘，**只做核验 + 在正确落点重写回执**（注记 2 口径不变）。**结案回合下界：PM-1519 已被本回合占用 → ≥PM-1520；此后按「台账最大 PM 号 +1」取，不再逐回合改号。**

---

## §零 前置状态核实确认（PM 已核）

- [x] 白名单检查：DS-DEV-355 不在白名单，无需三读一核
- [x] 索引已读：系统线非结案在办 = #641 DS-DEV-314（已派发）/ #682 DS-DEV-353（已派发）/ #684 DS-DEV-354（已派发）/ #642 DS-DEV-315、#643 DS-DE-295、#677 DS-DEV-350（暂缓）→ **无同主题在办单**（353 改因子账务、354 改测试基础设施与 v1bridge，与本单文件域零交集）
- [x] 台账已读：PM-1516（最近回合）
- [x] 取号实测：索引系统线已物化最大 **#684**（#683/#685 为预取号未物化）→ 本单 **#686**；`DS-DEV` 实测最大 **354** → **355**；R11 预取 **DS-QA-336**（#687）
- [x] `pre_dispatch_check.sh DS-DEV-355` **rc=0**（人工判定三源一致 y）
- [x] 代码事实复核：见 §二（全部 PM 亲跑）
- [x] 基线：HEAD `706d258`，`test_m6_346.py` 实测 **14 passed / 75 subtests**（本单 A4 的对照基线）

> **派单人确认**：核查全过，同意派单。　**派单人/时间**：PM · 2026-12-22

---

## §一 任务目标（两件同单，同一根因族：**「机器动作没落在版本库与模板里」**）

### 甲、`orchestrator/v1/state/bridge/` 运行时态出库（P3 主体）

**现状**：该目录是 Windows 侧 DSH 桥（`host: dsh-windows`）写进 80 的**机器运行时态**，共 19 个文件，其中 **17 个已被 git 跟踪**（`recon/` 14 + `out/` 3），只有 `heartbeat.json` / `watchdog_state.json` 在 `.gitignore:43-44` 里。后果：桥每拍落盘都在污染 `git status`，且任何 `git add -u` 都会把桥产物顺带入库（`versioning_policy.md` §2 的警告已成事实）。

**本单要求**：

1. 对 17 个跟踪文件执行 **`git rm --cached`**（**磁盘文件必须保留**，见 A1 与 F4：`test_m6_346.py` 的 `LEAK_BRIDGE` 引用其中 3 个路径，删磁盘会改变测试前提）；
2. `.gitignore` 增 **整目录** 规则 `orchestrator/v1/state/bridge/`（既有 43–44 两行可保留不动，整目录行覆盖它们）；
3. `versioning_policy.md` §2 类别 B 清单同步：把「bridge 两个 json」升级为「bridge 整目录（含 recon/out）」，并注明本次变更依据；
4. **不得**把 `state/bridge/` 移走、改名或归档到别处——它是桥的落点，移走等于让桥写失败。

> **不要求停桥**：停 Windows 侧桥是用户侧动作（`pid 36288` / 计划任务），不在本单范围。本单的收益来自 `.gitignore` 整目录——**即使桥还在写，git 也不再被污染**（A3 用探针文件实测这条）。

### 乙、`scripts/dispatch_template.md` 补「派单三步 + 三条验证」

**现状**：`dispatch_template.md` 与 `纲领/05` 全篇 **没有「建卡」这一步**（grep `建卡` / `create --index-row` 零命中）。派单 = 落盘派单件 + 改索引状态列，而骨架推进只认 `tasks/*/*.json` → **不建卡 = 单子不进管道**。PM-1517 实测：DS-DEV-353/354 派单件落盘 14 小时、`tasks/` 七目录全空、`wakeup.jsonl` 零投递；建卡后 **40 秒内** 两单各产生 `delivered`（`stage=check` / `role=dev`）。

**本单要求**（新增一节，建议置于 §十 之后，编号 §十一）：

1. **三步**：① 落盘派单件 → ② 索引状态列改「已派发」→ ③ `create` 建卡：
   `.venv/bin/python orchestrator/v1/orchestrator.py create --index-row <N> --task-id <单号> --role <DE|DEV|QA|AR> --title "<简称>"`
2. **三条验证**（派单后 5 分钟内必须看到）：
   - `orchestrator.py board` 列出该单（状态与索引词对齐）；
   - `state/hold/<单号>.md` 出现（`await_done` 为正常态）；
   - `state/wakeup.jsonl` 出现该单 `delivered`，且 `stage` / `role` 正确。
3. **不建卡的后果**（写进模板，含 PM-1517 实测数据）；
4. **`create` 报「已存在于骨架」的处理**：说明该单已在管道，**不得重复建卡**，改用 `board` / `show` 查现状。

### 丙、为何两件同单（不拆）

1. 两者都是「DSH 退场后的收尾卫生」：甲清掉外部平台在版本库里的残留，乙补上外部平台消失后暴露出来的流程缺口（建卡原先被 DSH 看板投影"代劳"的假象掩盖）；
2. 文件域完全不重叠（`state/bridge/` + `.gitignore` + `versioning_policy.md` vs `dispatch_template.md`），拆单要跑两轮 R11，收益为负；
3. 都是 P3、都不改业务代码，合起来一次 R11 即可收口。

---

## §二 代码事实（PM 派单时亲跑，开发可引用但须自行复核）

| # | 事实 | 取证命令/位置 |
|---|---|---|
| F1 | `state/bridge/` 共 19 文件，**17 个被 git 跟踪**：`recon/` 14（DS-DEV-318×2、DS-DEV-345×4、DS-DEV-346×3、DS-DEV-351、DS-QA-331×2、SL-AR-031、SL-AR-032）+ `out/` 3（DS-DEV-351×3） | `git ls-files orchestrator/v1/state/bridge/` |
| F2 | `heartbeat.json` / `watchdog_state.json` **已在** `.gitignore:43-44`；`recon/` `out/` **未** ignore | `.gitignore:39-50`；`git status --porcelain --ignored orchestrator/v1/state/bridge/` 显示 `!!` 仅两个 json |
| F3 | **无代码依赖**：`orchestrator/v1/*.py` 与 `adapters/*.py` 对 `state/bridge` 零命中 | `grep -rn "state/bridge" orchestrator/v1/*.py orchestrator/v1/adapters/*.py` = 0 |
| F4 | `tests/test_m6_346.py:31-35` 的 `LEAK_BRIDGE` 引用 3 个 bridge 路径（含 `recon/DS-DEV-346-54aff7e6af.md`）→ **磁盘文件不得删** | `tests/test_m6_346.py:31-35` |
| F5 | 桥**仍在写**：`heartbeat.json` 实测 `ts 2026-12-22T06:39:33Z` / `host dsh-windows` / `pid 36288` / `mode loop` / `desired_cards 0` / `bridge_cards_total 26` | `cat orchestrator/v1/state/bridge/heartbeat.json` |
| F6 | 骨架推进只认 `tasks/*/*.json`：`iter_tasks()` 遍历 `STATE_ORDER` 各目录下 `*.json`；`create` 写 `tasks/inbox/`，参数 `--index-row/--task-id/--role/--title` | `orchestrator.py:82-92`、`:944-949` |
| F7 | `dispatch_template.md` 与 `纲领/05` 无「建卡」：grep `建卡` / `create --index-row` = 0 | `grep -rn "建卡\|create --index-row" scripts/dispatch_template.md 虚拟团队/纲领/` |
| F8 | PM-1517 实测（本单乙节的核心证据）：353/354 建卡前七目录全空、`wakeup.jsonl` 自 12-21T11:25 起零 `delivered`；建卡 + advance 后 **40 秒内** 两单 `delivered`（`stage=check`/`role=dev`/`channel=fs_queue`） | `wakeup.jsonl` 2026-12-22T06:53:13Z 两行 |
| F9 | `versioning_policy.md` §2 类别 B 清单只列 bridge 两个 json，未列整目录 | `versioning_policy.md:31-49` |
| F10 | `test_m6_346.py` 基线：主仓 **14 passed / 75 subtests**（本单 A4 对照） | `.venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q` |

---

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **A1 出库且磁盘保留**：17 个文件 `git rm --cached` 后，逐个 `Path.is_file()` 为 True；`git ls-files orchestrator/v1/state/bridge/` 返回 **空**；`git ls-files` 前后差集**恰为这 17 个路径**（不得多、不得少）。
- [ ] **A2 ignore 整目录**：`.gitignore` 出现 `orchestrator/v1/state/bridge/`；43–44 两行保留或合并，但**不得**因此放宽任何其他路径（diff 只增本单相关行）。
- [ ] **A3 污染已止（探针实测）**：在 `state/bridge/recon/` 与 `state/bridge/out/` 各建一个探针文件 → `git status --porcelain` **不出现**这两个文件 → 取证后删除探针（并核 `git status` 复原）。
- [ ] **A4 测试判据不变**：`test_m6_346.py` 主仓跑仍 **14 passed / 75 subtests**（磁盘文件未删，`LEAK_BRIDGE` 语义不变）。
- [ ] **A5 模板补节**：`dispatch_template.md` 新增「派单三步 + 三条验证 + 不建卡后果 + `create` 报重名处置」；既有 §零~§十 的**编号与语义一字不改**（给出 diff 证明只增不删）。
- [ ] **A6 policy 同步**：`versioning_policy.md` §2 把 bridge 由「两个 json」升级为「整目录（含 recon/out）」，注明变更日期与依据（本单 #686）。

### §三-B 反例门槛（不得少于 5 条）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | 用 `rm` / `git rm`（不带 `--cached`）删文件 | **FAIL**：磁盘文件必须全部仍在（A1 逐个 `is_file`） |
| R2 | `.gitignore` 只写 `recon/` 漏 `out/` | **FAIL**：A3 探针在 `out/` 仍出现在 `git status` |
| R3 | 顺手 `git rm -r --cached orchestrator/v1/state/` 之类超范围摘除 | **FAIL**：`git ls-files` 差集 > 17 |
| R4 | 为通过 A3 把整个 `orchestrator/v1/state/` 或 `orchestrator/` 加 ignore | **FAIL**：放宽面过大，会掩盖真实跟踪态变化 |
| R5 | 改 `dispatch_template.md` 既有节编号/语义（如 §十 被改号） | **FAIL**：A5 要求只增不删 |
| R6 | 删/改 `test_m6_346.py` 的 `LEAK_BRIDGE` 条目以"简化" | **FAIL**：测试零改动 |
| R7 | 把 `state/bridge/` 移到别处或改名 | **FAIL**：F5 桥仍在写，移走等于让桥写失败 |

### §三-C 回归

- [ ] 全量 `pytest orchestrator/v1/tests` 亲跑，记录 passed/failed/subtests；失败集与**本单开工前基线**（PM 已记：`test_m6_346.py` 14/75 全绿；全量基线请自行以 `git stash` 前的 HEAD 跑一次取得）逐项对照，**零新增失败**
- [ ] `python scripts/doc_maintenance_check.py` rc=0（本单动流转件）
- [ ] **零写库**：`git status data/` 为空；临时件只在 `/tmp`，结案同批删
- [ ] **不碰在办单现场**：`state/hold/DS-DEV-353.md` / `DS-DEV-354.md`、`tasks/*/DS-DEV-353|354.json`、`sessions/dev/PENDING_DS-DEV-35*.md` 一律不改不删（两单正在管道中跑）

---

## §四 结论分档

| 档 | 条件 |
|---|---|
| **PASS** | A1–A6 + R1–R7 全过 + 全量零新增失败 + 零写库 + 未碰在办单现场 |
| **PASS_WITH_CAVEAT** | 上述全过，存在不影响目标的可登记偏差（逐条写清） |
| **FAIL** | A1–A6 任一不过 / R1–R7 任一不过 / 磁盘文件被删 / 改动越界（含改测试、改纲领、碰在办单） |

---

## §五 执行约束（硬）

1. **磁盘优先**：`git rm --cached` 之外**禁止**任何形式的删除（含 `mv`、归档到 `流转/`）；本单不做"归档"，只做出库。
2. **不碰在办单**：353/354/314 正在管道中（353/354 已 `await_done`），其卡片、hold、PENDING、回执一律不动。
3. **不改纲领区**：`虚拟团队/纲领/*` 零改动（本单改的是 `scripts/dispatch_template.md`，不触发 `VERSION.md` 指纹连带）。
4. **不改业务代码**：`orchestrator/v1/*.py`、`adapters/*`、`tests/*` 零改动（`.gitignore` / `versioning_policy.md` / `dispatch_template.md` 三件以外）。
5. **禁 `git add .` / `git add -A`**；禁动 `data/`、禁碰分钟线库。
6. **不引入第三套口径**（AGENTS §二-11）；本单不涉数据与复权。
7. **零写库**；取证用 `/tmp`。

---

## §六 交付物与取证

- `虚拟团队/流转/交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`
  - 必含：A1–A6 逐条映射、R1–R7 实测、`git ls-files` 前后差集清单（17 行）、A3 探针取证（建/删两次 `git status` 输出）、全量回归计数、`dispatch_template.md` 只增 diff、三必答（数据口径 / 指标来源 / 未成交——本单属工程卫生，后两栏写「不适用+理由」）、如实登记（自曝项）、MD5 表
- `虚拟团队/流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch`
  - **注意**：`git rm --cached` 属索引变更，`git diff` 默认不体现；patch 须用 `git diff --cached --binary HEAD`（或等价方式）导出，并在交付件说明该 patch 的 apply 口径
- 回执：`orchestrator/v1/sessions/dev/DONE_DS-DEV-355.md`（front-matter 必含 `task_id` / `stage: dev` / `role: dev`）——**落点按 R7 注记（PM-1518）读，非 `state/receipts/`**（后者是收取通过后的归档目录，见 §十④）
- **PM 可读落点硬规则**（`纲领/05 §一`）：patch + 交付件 + 回执同批导出到 `虚拟团队/流转/` 与 `orchestrator/v1/state/receipts/`；**未导出 = 未交付**。
- 取证临时件一律 `/tmp`，结案同批删除。

---

## §七 零越权边界（违反即返工）

1. 不写 `复核报告-*.md`、不写 `粗评-*.md`、不改索引状态列、不改台账（PM 件）。
2. 不写库、不 apply patch 入 PM 主仓（PM 结案时 apply）。
3. 不判 gate、不消耗 R3、不碰策略线文件（`SL-*`）。
4. 不动 `orchestrator/v1/state/bridge/` 之外的任何 `state/` 子目录（`hold/`、`tasks/`、`dispatch/`、`sessions/` 全在办或含在办单数据）。
5. 不改 `agents.yaml` / `wakeup.py` / 适配器（352/354 边界）。

---

## §八 后续流程

1. 交付 → PM 受理检查 + 粗评（亲跑 A1–A6 / R1–R7）→ 派 R11 **DS-QA-336**（#687）→ 结案评审 → PM 结案提交（**≥PM-1518**）。
2. **R11 复核要点（预置）**：
   - 必须**自己重建** `git ls-files` 差集，不接受交付件的清单转述；
   - A3 须**独立建探针**（不得复用开发建的），并在两个子目录（`recon/`、`out/`）各建一个；
   - 必须实测 17 个磁盘文件仍在（逐个 `test -f`），这是本单最容易"顺手删干净"的红线；
   - 须核 `git status` 在探针删除后**完全复原**（无残留 `??` 条目）。
3. 本单结案后，DSH 退场五步中的第 3、4 步闭环；第 5 步（补建卡）已于 **PM-1517** 完成（353/354 已进管道），第 1 步（停 Windows 桥）为用户侧动作、第 2 步（删 `dsh-verify-workspace/` 空目录树）已于 PM-1517 完成。

---

## §九 依据与业界参考

| 依据 | 内容 |
|---|---|
| `评估-DSH自流转方案-可行性结论与建议-2026-12-19-PM.md` §2.3 | 桥产物落仓内 `state/bridge/`，"两份 recon 报告已是未跟踪文件，可能被别的会话 `git add -u` 顺带入库"——**该风险已成事实**（17 个已被跟踪） |
| 同件 §一 | recon 只读对账层**保留**（不删功能），本单只处理其产物的版本控制归属，不动桥 |
| `versioning_policy.md` §2 | 类别 B（高频机器态 / 运行时缓存 / 可再生派生）应入 `.gitignore`；本单把 bridge 从"两个 json"补全为"整目录" |
| `orchestrator.py:82-92` / `:944-949` | 骨架推进的唯一输入是 `tasks/*/*.json`；`create` 是唯一建卡入口 |
| 台账 PM-1517 | 建卡前 14 小时零投递、建卡后 40 秒 `delivered` 的实测对照 |
| 业界参考 ① **生成物不入库**：Git 官方 `gitignore` 文档与「Don't commit generated files」通行实践——构建/运行时产物应由工具重新生成，入库只会造成噪声与冲突。→【**照搬**】bridge 整目录入 `.gitignore`。 | |
| 业界参考 ② **`git rm --cached` 语义**：Git 官方 `git-rm` 文档明确 `--cached` 仅从索引移除、保留工作区文件。→【**照搬**】A1 用 `--cached`，R1 把 `rm`/`git rm` 判 FAIL。 | |
| 业界参考 ③ **流程固化为清单**：CI/CD 与运维领域的 runbook/checklist 实践（如 Google SRE Workbook 的 "playbook" 与 automation-vs-checklist 分级）——高频、易漏、可机械校验的步骤应写进模板并由脚本兜底。→【**适配**】先写进 `dispatch_template.md`（人工可执行），脚本化（`dispatch --id --stage`，裁定-DS-QA-331 §四 D4）另单。 | |
| 反例（禁用） | 【原创】不得：为让探针消失而 ignore 整个 `state/`；把 bridge 移到 `流转/` 当"归档"（桥会写失败）；删 `LEAK_BRIDGE` 用例换取通过 |

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
系统线（DS-*）· PM 提交（`git add` 逐个点名，禁 `add .` / `add -A`）

### ② 预取编号
开发单 **DS-DEV-355**（索引 **#686**）· R11 **DS-QA-336**（索引 **#687** 预取）· PM 结案回合 **≥PM-1518**

> 说明：#683 / #685 已分别预取给 DS-QA-334 / DS-QA-335（未物化），按「编号只增不复用」本单顺延取 #686 / #687。
>
> **R7 更正注记 ①（2026-12-22，PM-1518 回合追加）**：
> 1. **回执 `stage` 取值**：§六 示例写 `stage: dev`，但 352 复合键 `(task_id, stage)` 的**正确读法是「等于卡片当前阶段」**。本单卡片当前在 `check`（索引词「已派发」/台账证据级 1），因此回执写 **`stage: check`**；若 PM 随后登记「执行中」并把卡片推进到 `dev`，才写 `stage: dev`。判据唯一来源：`orchestrator.py board` 显示的该单当前阶段。**不得**照抄示例值——已投递的回执若 `stage` 与卡片不符，在 DS-DEV-354 的 `stage_mismatch:` 判据落地后会被拒收。
> 2. **结案回合下界**：`PM-1518` 已被「管道复位」回合占用，本单结案按实际水位取 **≥PM-1519**（上文 §八-1 与 §十② 的 `≥PM-1518` 按此读）。

### ③ 结案判据
- [ ] A1–A6 全过、R1–R7 全过、全量零新增失败、零写库
- [ ] R11 报告（DS-QA-336）结论 ∈ {PASS, PASS_WITH_CAVEAT}
- [ ] patch MD5 与交付件登记一致，`git apply --cached --check` 在结案基线 rc=0
- [ ] 结案提交须含 **17 个 `git rm --cached`**（`git diff --cached --name-status` 显示 17 个 `D`）——这是本单唯一"删除"性质的提交内容，但磁盘文件不动

### ④ 交付物文件边界（结案 commit 只 add 这些）
- 配置/文档：`.gitignore`、`orchestrator/v1/config/versioning_policy.md`、`scripts/dispatch_template.md`
- 流转：`派单-DS-DEV-355-*.md`、`交付-DS-DEV-355-*.md`、`patch-DS-DEV-355-*.patch`、`粗评-DS-DEV-355-*-PM.md`、`复核单-DS-QA-336-*.md`、`复核报告-DS-QA-336-*.md`
- 回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-355.md`、`DONE_DS-QA-336.md`（如生成）
- 索引变更：`orchestrator/v1/state/bridge/recon/*.md`（14 个）、`orchestrator/v1/state/bridge/out/*.md`（3 个）——**仅索引移除（`git rm --cached`），磁盘保留**
- 台账/索引/流水：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`

---

*PM · 2026-12-22 · DS-DEV-355 派单（DSH 退场收尾：bridge 出库 + 派单 SOP 补建卡）· 基线 `706d258` · 零写库 · R3 未消耗*
