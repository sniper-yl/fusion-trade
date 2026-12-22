# 派单：DS-DEV-354 · 测试基础设施加固（D-3 隔离 worktree 可跑）+ 收取侧加固（D-4 validate 比 frontmatter stage）· 开发

> **单号**：DS-DEV-354　**索引**：**#684**（PM 取号；#683 已被 `派单-DS-DEV-353` §十② 预取给 R11 DS-QA-334，不复用）　**台账回合**：PM-1515（派发）
> **派发角色**：PM（系统线）　**承接角色**：开发　**任务性质**：代码改动（测试基础设施 + 收取侧判据），P3
> **来源**：`复核报告-DS-QA-333-…-测试质量.md` §五 **D-3 / D-4**（R11 独立复核登记的两个非阻断观察项）；用户 2026-12-22 点名「D-3、D-4 合并成一个 P3 单」
> **立单时间**：2026-12-22　**基线**：`4b118fe`（= gitea master，DS-DEV-352 结案提交）
> **R11**：适用，预取 **DS-QA-335**（索引 #685）　**结案回合**：~~预取 **PM-1516**~~ → **≥PM-1517**（R7 注记见文末 §十②，2026-12-22 PM-1516 回合追加）
> **提示词**：见会话正文（场景 B）

> **⚠️ R7 更正注记（2026-12-22 PM-1518，**口径优先于 §六**）**：**回执落点 = `orchestrator/v1/sessions/dev/DONE_DS-DEV-354.md`**（与 `sessions/dev/PENDING_DS-DEV-354.md` 一致）。§六 写的 `orchestrator/v1/state/receipts/DONE_*.md` 是**骨架收取通过后的归档目录**（`v1bridge.collect` 收取时自己 `_move_keep` 过去），投到那里 `locate` **看不见**（只扫 `sessions/<role>/`）→ 回执等于没交、卡片会停在 `dev`。front-matter 必含 `task_id` / `stage: dev` / `role: dev`（`stage` 取 `orchestrator.py board` 显示的该单当前阶段；本单当前为 `dev`）。

> **⚠️ R7 追加注记（2026-12-22 PM-1519，执行通道变更）**：`config/agents.yaml` 的 `roles.dev.adapters` 已临时只留 `fs_queue`，骨架**不再自动投递**本单（`zcode_oneshot` 与本机常驻 GUI 开发会话并发时挂在启动阶段、零模型请求）。本单改由 **GUI 常驻开发会话**（`state/agents_runtime.json` 的 `dev.zcode_app = sess_23a54d25-…`）单通道执行，用户已把本单提示词排在该会话队列第 2 位。**注意**：本单 §乙 要改的 `v1bridge.validate` 就是当前回执收取判据所在文件，改完后自测须覆盖「回执落 `sessions/dev/` 被收取」这条正路。**结案回合下界：PM-1519 已被本回合占用 → ≥PM-1520；此后按「台账最大 PM 号 +1」取，不再逐回合改号。**

---

## §零 前置状态核实确认（PM 已核）

- [x] 白名单检查：DS-DEV-354 不在白名单，无需三读一核
- [x] 索引已读：系统线非结案在办 = DS-DEV-314（已派发）/ DS-DEV-353（已派发）/ DS-DEV-315、DS-DE-295、DS-DEV-350（暂缓）/ DS-QA-333 已结案 → **无同主题在办单**（353 改的是因子账务，与本单无交集）
- [x] 台账已读：PM-1514（最近回合，352 结案评审）
- [x] 取号实测：索引最大 **682** → 但 **#683 已被 `派单-DS-DEV-353` §十② 预取给 DS-QA-334**（尚未物化为索引行）→ 本单取 **#684**；`DS-DEV` 实测最大 **353** → **354**；R11 预取 **DS-QA-335**（#685）
- [x] `pre_dispatch_check.sh DS-DEV-354` **rc=0**（三源一致已人工确认）
- [x] 来源三源一致：R11 报告 §五 D-3/D-4（13:28）+ 台账 PM-1514 观察项登记 + 用户 2026-12-22 点名

---

## §一 任务目标（两项合并，同一根因族：**「判定正确性依赖了不该依赖的东西」**）

### 甲、D-3：测试基础设施 —— 消除「隔离 worktree 必失败」的磁盘依赖（P3 主体）

**现象（R11 DS-QA-333 实测，PM 结案评审复核）**：`orchestrator/v1/tests/test_m6_346.py::LiveWriteExclusion` 在**隔离 worktree** 下 5 个 subtest + `test_t3_e4_live_write_ignored_but_leak_caught` 必失败；在 **PM 主仓**（含 live `state/zcode_app/{ar,de,dev}/status.json`）同一文件 **14 passed / 75 subtests** 通过。

**根因（代码级，PM 只读复核）**：`orchestrator/v1/drill/m6_e2e_drill.py::_external_hb` 的**类 B**（适配器活状态树 `state/<host>/<role>/...`）判据是：

```python
host_dir = V1_ROOT / "state" / host
if host_dir.is_dir() and any(host_dir.rglob("status.json")):
    return True
```

即**依赖磁盘上真实存在** `state/<host>/**/status.json`。该文件是运行时产物、被 gitignore，隔离 worktree 天然不含 → 类 B 退化为 `False` → `events.jsonl` / `deliver.jsonl` / `dedup.json` / `qa/req.jsonl` 等本应剔除的路径被判为「真泄漏」→ 断言失败。（注：`status.json` 本身有类 D 兜底 `r.endswith("/status.json")`，所以失败集中在**同树的非 status 文件**。）

**影响面（为什么是 P3 但值得修）**：所有 worktree 型 R11（DS-DEV-352 起的标准做法，见 `复核报告-DS-QA-333` §一）跑全量基线时，这个文件恒定假红 → **「零新增失败」的判读要靠人工逐项排除**，一次误判就可能放过真回归，或误拒合格交付。

**本单要求（二选一，须论证，不得两项都做也不得都不做）**：

- **方案 α（测试侧）**：在 `test_m6_346.py` 的 setUp/tearDown 内**自落**一个临时的 `state/<host>/status.json`（落在该测试自己的虚拟 root 或 `tmp_path`，teardown 清理），使类 B 在任何环境下都走真实分支。优点：**不动生产判据**，零放宽风险。
- **方案 β（实现侧）**：把类 B 判据改为**不依赖磁盘存在**（如「`state/<host>/` 下 host 非保留名（bridge/hold/_orphaned）即视为适配器活状态树」）。优点：语义自洽；**风险是放宽**——必须正面论证不会掩盖真泄漏（用 §三-B 的反例逐条证明）。

> PM 倾向 **α**（改动面最小、不触碰刚结案的 `_external_hb` 语义），但**不代裁**：β 若论证充分同样可接受，由开发在交付件 §一 写明取舍与证据。

### 乙、D-4：收取侧加固 —— `v1bridge.validate` 补比回执 frontmatter 的 `stage`

**现状（`orchestrator/v1/v1bridge.py:118-144`）**：`validate` 已校验 `fm.task_id`、`done.parent.name`（角色目录）、`fm.role`、`mtime ≥ pending_epoch`，**但未比较 `fm["stage"]` 与期望 `stage`**。当前靠「同角色各阶段同名 `DONE_<tid>.md` + 收取即归档」间接保证阶段正确性（R11 C-3 结论：实质阶段内，非缺陷，登记为观察项）。

**风险**：一旦出现「同角色跨阶段回执滞留」（未归档、被下一阶段 locate 到），`validate` 会接受一个**属于上一阶段**的回执，把该阶段误判为已完成——正是 DS-DEV-352 要根治的「阶段盲」在**收取侧**的残留形态。

**本单要求**：

1. `validate` 增加 `fm["stage"]` 与期望 `stage` 的比较：
   - `fm` 有 `stage` 且 **≠ 期望** → **拒收**（reason 前缀用 `stage_mismatch:`，与既有 `naming_drift:` 同级语义）；
   - `fm` **缺 `stage`** → **不拒收**，但**记 warning**（`stage_missing:`），沿用 DS-DEV-352 A3 的 legacy 三态语义（`done_receipt.infer_stage`：时戳件→test、其余→unattributed），**不得因存量回执缺 stage 而全量拒收**；
2. `stage_mismatch:` **不进** `warnings` 白名单通道（与 `naming_drift:` 不同：命名漂移可证归属，阶段错配不可证），必须落在 `reasons` 的拒收集里；
3. 不得改变 `collect()` 的返回词表（`none` / `rejected` / `accepted`）；
4. 不得改 `done_receipt.py` 的复合键语义（352 刚结案，`(task_id, stage)` 唯一实现）。

---

## §二 代码事实（PM 派单时只读复核，开发可引用但须自行复核）

| # | 事实 | 取证位置 |
|---|---|---|
| F1 | 类 B 判据依赖磁盘 `state/<host>/**/status.json` 存在 | `orchestrator/v1/drill/m6_e2e_drill.py:340-347` |
| F2 | 类 D 兜底 `r.endswith("/status.json")` → `status.json` 自身不受类 B 退化影响；失败集中在同树的 `events.jsonl`/`deliver.jsonl`/`dedup.json`/`qa/req.jsonl` | 同上 `:362-364`；`tests/test_m6_346.py:60-82` |
| F3 | 测试自设虚拟 root（`self.d.root = Path("/tmp/m6_346_virtual_root")`），但 `_external_hb` 读的是模块级 `V1_ROOT`，**测试无法通过 root 隔离该判据** | `tests/test_m6_346.py:54-58`；`drill/m6_e2e_drill.py:340` |
| F4 | `_external_hb` 的三条「绝不放宽」清单（inbox/PENDING/派单/交付/台账；index/ledger/flow；deliver.jsonl 与 tasks/*/*.json） | `drill/m6_e2e_drill.py:303-306` |
| F5 | `validate` 现有四条拒收：`fm.task_id` 不符 / 角色目录不符 / `fm.role` 不符 / `mtime < pending_epoch`；`naming_drift:` 只记 warning 不拒收 | `v1bridge.py:125-138` |
| F6 | `collect()` 三态词表 `none`/`rejected`/`accepted`，拒收即 `_move_keep` 到 `tasks/rejected` | `v1bridge.py:147-158` |
| F7 | legacy 回执阶段推断唯一实现在 `done_receipt.infer_stage`（时戳件→test，其余→unattributed） | `done_receipt.py`（352 新增）；`tests/test_done_stage_352.py` A3 |
| F8 | 主仓实跑 `test_m6_346.py` = **14 passed / 75 subtests**；隔离 worktree = 6 failed（R11 实测，PM 结案评审引用） | `复核报告-DS-QA-333` §一 |

---

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **A1 D-3 根因可复现**：交付件须给出**改前**证据——在干净隔离 worktree（`git worktree add --detach <新基线>`，不 apply 本单 patch）跑 `test_m6_346.py` 复现 6 失败，并定位到类 B 退化（打印 `_external_hb` 对 4 条非 status 路径的返回 + `V1_ROOT/state/<host>` 是否存在）。
- [ ] **A2 D-3 修复后隔离 worktree 全绿**：同一 worktree 环境（**无** live `state/zcode_app/*/status.json`）跑 `test_m6_346.py` → **0 failed**；同时**主仓**跑该文件仍 **14 passed / 75 subtests**（不得为了隔离环境通过而在主仓改变判读）。
- [ ] **A3 D-3 未放宽（方案 β 必答，方案 α 亦须答）**：逐条证明 F4 三条「绝不放宽」清单**未被削弱**——`state/receipts/DONE_*.md`、`sessions/*/DONE_*.md`、`虚拟团队/流转/05-台账.md`、`state/leak_dir/x.md` 仍判 `False`（沿用 `TRUE_POLLUTION` 用例，不得删改）。
- [ ] **A4 D-4 阶段错配拒收**：新增用例——`fm.stage="check"` 的回执在 `stage="dev"` 下 `validate` → **拒收**，reason 含 `stage_mismatch:`，且该 reason **不在** `warnings` 里。
- [ ] **A5 D-4 legacy 兼容**：`fm` 缺 `stage` 的回执在任意 stage 下 **不拒收**，记 `stage_missing:` warning；`infer_stage` 的 A3 三态用例（无 stage 无时戳 / 时戳件 / stage+时戳）**全部仍绿**（`tests/test_done_stage_352.py` A3 一字不改）。
- [ ] **A6 不扩面**：`git diff --name-only` 只含本单文件域（预期 ≤3 个源文件 + ≤2 个测试文件）；`done_receipt.py`、`wakeup.py`、`adapters/zcode_oneshot.py`、`config/agents.yaml` **零改动**（352 边界）。

### §三-B 反例门槛（不得少于 5 条）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | `fm.stage` 与期望一致（`dev`↔`dev`） | `accepted`，无 `stage_mismatch:` |
| R2 | `fm.stage` 与期望不一致（`check`↔`dev`） | `rejected` + `stage_mismatch:` 在 reasons，**且 `tasks/rejected/` 落盘** |
| R3 | `fm` 无 `stage` + 当前阶段未完成 | `accepted`（或按既有语义 `accepted`）+ `stage_missing:` warning，**不得拒收** |
| R4 | 同角色跨阶段滞留：上一阶段回执**已归档** → 下一阶段 | 下一阶段 `locate` 返回 `None`（无 DONE），**不得**因旧文件被误判为已完成、也不得误拒 |
| R5 | 真泄漏路径（F4 三条清单） | `_external_hb` 仍 `False`（**双向**：既不得放宽成 True，也不得因修复而变成 False 的路径被误放宽） |
| R6 | 隔离环境（无 `state/<host>/status.json`）下的类 B 路径 | 与主仓**同结论**（这是 D-3 的验收本质：环境无关性） |

### §三-C 回归

- [ ] 全量 `pytest orchestrator/v1/tests` 亲跑，记录 passed/failed/subtests；**必须在两处各跑一轮**：① PM 主仓（含 live 状态）② 干净隔离 worktree（apply 本单 patch）——两轮失败集须**逐项一致**（这是 D-3 修完后的新基线，也是本单唯一有意义的回归口径）
- [ ] `tests/test_done_stage_352.py`（A3 三态）、`tests/test_wakeup_completion_contract.py`、`tests/test_zcode_oneshot.py` 全绿
- [ ] `python scripts/doc_maintenance_check.py` rc=0（若动过流转件）
- [ ] **零写库**：`git status data/` 为空；临时件只在 `/tmp`，结案同批删

---

## §四 结论分档

| 档 | 条件 |
|---|---|
| **PASS** | A1–A6 + R1–R6 全过 + 两轮全量失败集逐一致 + 零写库 |
| **PASS_WITH_CAVEAT** | 上述全过，存在不影响目标的可登记偏差（逐条写清） |
| **FAIL** | A1–A6 任一不过 / R1–R6 任一不过 / F4 三条放宽清单被削弱 / 改动了 `done_receipt.py`·`wakeup.py`·`zcode_oneshot.py`·`agents.yaml` / 动过 `data/` |

---

## §五 执行约束（硬）

1. **不动 352 已结案语义**：`done_receipt.py` 复合键、`wakeup.py` 判定、`zcode_oneshot.py` 契约、`agents.yaml` oneshot 行——**零改动**。若认为必须动，写交付件 §六 观察项，由 PM 裁定。
2. **不碰 D2/D3/D4 边界**：`three_read` / `dispatch*` / 其它单的文件不得顺手改。
3. **不放宽即不掩盖**：任何为了让测试变绿而扩大 `_external_hb` 白名单的做法一律 FAIL；修的是「环境依赖」不是「判据边界」。
4. **不引入第三套复权/口径**（AGENTS §二-11）；本单不涉数据，若误触即停手报 PM。
5. **零写库**；取证用 `/tmp` 副本或独立 worktree。
6. **不得删改既有断言以换取通过**：`test_m6_346.py` 的 `TRUE_POLLUTION` 与 F4 负向用例必须保留（可新增，不可删除或恒真化）。
7. **方案 α / β 二选一**，须在交付件 §一 写明取舍理由与证据；不得两项都做、不得都不做。

---

## §六 交付物与取证

- `虚拟团队/流转/交付-DS-DEV-354-测试基础设施与收取侧加固-开发.md`
  - 必含：影响面声明、A1–A6 逐条映射、R1–R6 实测、**两轮全量回归计数**、三必答（数据口径 / 指标来源 / 未成交——本单属工程加固，后两栏写「不适用+理由」）、如实登记（自曝项）、MD5 表、**方案选择理由**
- `虚拟团队/流转/patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch`（`git diff` 含新文件，MD5 写入交付件）
- 回执：`orchestrator/v1/sessions/dev/DONE_DS-DEV-354.md`（front-matter 必含 `task_id` / `stage: dev` / `role: dev`）——**落点按 R7 注记（PM-1518）读，非 `state/receipts/`**（后者是收取通过后的归档目录，见 §十④）
- **PM 可读落点硬规则**（`纲领/05 §一` 2/3）：patch + 交付件 + 回执同批导出到 `虚拟团队/流转/` 与 `orchestrator/v1/state/receipts/`；**未导出 = 未交付**。
- 取证临时件一律 `/tmp`，结案同批删除。

---

## §七 零越权边界（违反即返工）

1. 不写 `复核报告-*.md`、不写 `粗评-*.md`、不改索引状态列、不改台账（PM 件）。
2. 不写库、不 apply patch 入 PM 主仓（PM 结案时 apply）。
3. 不判 gate、不消耗 R3、不碰策略线文件（`SL-*`）。
4. 不改 `agents.yaml` / orchestrator 派单链（352 边界）。

---

## §八 后续流程

1. 交付 → PM 受理检查 + 粗评（亲跑 A1–A6 / R1–R6，**含两轮全量**）→ 派 R11 **DS-QA-335**（#685）→ 结案评审 → PM 结案提交（**PM-1516**）。
2. **R11 复核要点（预置）**：
   - R11 必须**自己建干净 worktree**（不复用开发的环境）复现 A1 → 验 A2，这是本单最容易「测试自证」的一条；
   - A3 须**独立列** F4 三条清单逐条验 False，不得只跑开发新增用例；
   - R11 自身跑全量时，本单修好之后应**两环境同结论**——若仍有差异，说明 D-3 未修干净（这本身就是判据）。
3. 本单结案后，D-3/D-4 两条观察项在台账 PM-1514 的登记上闭环（结案回合注明「D-3/D-4 已由 DS-DEV-354 处置」）。

---

## §九 依据与业界参考

| 依据 | 内容 |
|---|---|
| `复核报告-DS-QA-333` §五 D-3/D-4 | 两个观察项的原始登记（R11 独立实测） |
| `复核报告-DS-QA-333` §一 | 6 项失败的根因修正（worktree 隔离 artifact，非 live cron） |
| `复核报告-DS-QA-333` §三 C-3 | 「v1bridge 未比 frontmatter stage」为既有属性、实质阶段内 |
| `交付/派单-DS-DEV-352` | 复合键 `(task_id, stage)` 唯一实现 `done_receipt.py`；A3 legacy 三态语义 |
| 业界参考 ① **测试环境自洽（hermetic test）**：Google Testing Blog《Test Sizes》/ pytest 官方 `tmp_path` 夹具原则——测试不得依赖仓库外的运行时产物，否则 CI 与本地结论不一致。→【**照搬**】方案 α：由测试自落所需状态文件。 | |
| 业界参考 ② **判据与观测分离**：Dr. Charles Herring 等提出的「检测器不应依赖被测对象的产物存在性」（同族：monitoring 的 dead-man's switch 反模式）。→【**适配**】方案 β 若采用，须显式论证不放宽白名单。 | |
| 业界参考 ③ **消息幂等与阶段标识**：Airflow `TaskInstance(dag_id, task_id, run_id)` 三键、Temporal `workflow_id + run_id`——阶段/运行标识必须在**收取侧**校验，不能只靠投递侧自证。→【**照搬**】D-4：`validate` 比 `fm.stage`。 | |
| 反例（禁用） | 【原创】不得：删断言换绿 / 把 F4 清单并入白名单 / 用 `skipif` 跳过隔离环境失败 / 让 `validate` 依赖文件名推断阶段（须读 frontmatter） |

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
系统线（DS-*）· PM 提交（`git add` 逐个点名，禁 `add .` / `add -A`）

### ② 预取编号
开发单 **DS-DEV-354**（索引 **#684**）· R11 **DS-QA-335**（索引 **#685** 预取）· PM 结案回合 ~~**PM-1516**~~ → **≥PM-1517**

> **R7 更正注记（2026-12-22，PM-1516 回合追加）**：预取 **PM-1516** 已被 **PM-1516（DS-DEV-314 提示词补发）** 回合占用；本单结案回合按实际水位取 **≥PM-1517**。正文其余出现 PM-1516 处按此读。
>
> **R7 更正注记 ②（2026-12-22，PM-1517 回合追加）**：**PM-1517 已被 PM-1517（DS-DEV-353/354 补建卡入管道 + DS-DEV-355 派单）** 回合占用；本单结案回合按实际水位取 **≥PM-1518**。上一条注记中的「≥PM-1517」及正文其余出现处按此读。
>
> **R7 更正注记 ③（2026-12-22，PM-1518 回合追加）**：**PM-1518 已被 PM-1518（管道复位：353/354/355 索引词 2→1 + 开工实测登记）** 回合占用；本单结案回合按实际水位取 **≥PM-1519**。上文「≥PM-1517 / ≥PM-1518」及正文其余出现处按此读。
>
> **R7 更正注记 ④（2026-12-22，PM-1518 回合追加，与本单 D-4 直接相关）**：本单 D-4 将在 `v1bridge.validate` 增加 `fm.stage` 与期望 `stage` 的比较。**该判据一旦在结案时 apply 入主仓，卡片停在 `check` 而回执写 `stage: dev` 的回执会被 `stage_mismatch:` 拒收**。因此本单回执的 front-matter `stage` **必须等于 `orchestrator.py board` 显示的该单当前阶段**（当前为 `check`；PM 若已登记「执行中」并把卡片推进到 `dev`，则写 `dev`），不得照抄 §六 的示例值。此条为 352 复合键 `(task_id, stage)` 的正确读法，非新增口径。

### ③ 结案判据
- [ ] A1–A6 全过、R1–R6 全过、两轮全量失败集逐一致、零写库
- [ ] R11 报告（DS-QA-335）结论 ∈ {PASS, PASS_WITH_CAVEAT}
- [ ] patch MD5 与交付件登记一致，`git apply --check` 在结案基线 rc=0

### ④ 交付物文件边界（结案 commit 只 add 这些）
- 代码：以交付件 §七 MD5 表实际改动为准（预期 `orchestrator/v1/tests/test_m6_346.py`、`orchestrator/v1/v1bridge.py`，视方案可能含 `drill/m6_e2e_drill.py`；**不含** `done_receipt.py`/`wakeup.py`/`zcode_oneshot.py`/`agents.yaml`）
- 流转：`派单-DS-DEV-354-*.md`、`交付-DS-DEV-354-*.md`、`patch-DS-DEV-354-*.patch`、`粗评-DS-DEV-354-*-PM.md`、`复核单-DS-QA-335-*.md`、`复核报告-DS-QA-335-*.md`
- 回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-354.md`、`DONE_DS-QA-335.md`（如生成）
- 台账/索引/流水：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`

---

*PM · 2026-12-22 · DS-DEV-354 派单（D-3+D-4 合并 P3 范畴单）· 基线 `4b118fe` · 零写库 · R3 未消耗*
