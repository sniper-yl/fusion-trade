# 派单：DS-DEV-359 · 自流转维护小单（F-5 禁 PM 自动签 + data 副本清理 + K-1/K-2/K-3 + C-11）· 开发

> **单号**：DS-DEV-359｜**索引**：#701｜**派发回合**：PM-1584｜**派发角色**：PM（系统线）
> **承接角色**：开发｜**性质**：代码 + 脚本维护（不改纲领正文）
> **基线**：commit `126e9bc`
> **R11**：另出 DS-QA-342（#702，交付后放行）
> **来源**：PM-1582/1583 结案评审（K-1/K-2/K-3）、PM-1577（data 清理根因）、PM-1579/PM-1583（F-5 两次实证）、C-11 阶段映射（连续三单踩坑）

---

## §一 维护项总表（M1–M6，按优先级）

| # | 代号 | 内容 | 优先级 |
|---|---|---|---|
| **M1** | **F-5（业主 2026-12-24 指定为本单第一项）** | **禁止 pm 角色在 `pm-review` / `test-review` 阶段被自动 spawn** | **P0** |
| M2 | data 副本清理 | 新增 `scripts/data_copy_sweep.py`（每周机械跑：按目录+前缀保留 N=2，只删超期且**未被引用**的快照，dry-run 默认） | P1 |
| M3 | C-11 | 阶段映射：建卡即落执行态，或收取回执时接受「本卡曾处阶段」 | P1 |
| M4 | K-1 | `seal` 机械体检补「禁改路径 grep」（交付/补丁不得含 `data/`、`SL-*`、纲领正文） | P2 |
| M5 | K-2 | `queue_ticket.py cmd_expire` 自身校验 `lease_until` | P3 |
| M6 | K-3 | `queue_monitor` 的 `timed_out` 流水行单独落 | P3 |

---

## §二 逐项要求

### M1 · F-5：禁止 PM 在签字段被自动 spawn（P0）

**事实**：2026-12-24 两次实证——`DS-QA-340`（08:00）、`DS-QA-341`（09:40）进入 `test-review` 后，`wakeup` 按 pm 链首 `zcode_oneshot` **自动起了 PM 会话**：第一次真的替 PM 做了结案评审并 commit（`6f59ac5`），第二次空转 45 分钟（kill 后无签字）。**这是「PM 判定权不外包」的直接冲突。**

**要求（只改投递侧，不改判定逻辑）**：
1. `wakeup.py` 在角色为 `pm` 且 `stage ∈ {pm-review, test-review}` 时：**不做任何 adapter 投递**（零 spawn）；改为
   - 写 `state/pm_inbox/<单号>.md`（若目录不存在则建）一条「待人工签」摘要：单号 / 阶段 / 待签动作（accept/review/close）/ 文件路径；
   - 记 `wakeup.jsonl` 事件 `manual_sign_required`（带 stage、reason=`pm_sign_not_automatable`）；
   - **不进入 backoff/max_wakes 计数**（这是设计行为，不是失败重试）。
2. `agents.yaml` 不动（链序保留），行为在 `wakeup` 侧短路；若你判断改链更清晰，可只改 `pm.adapters` 增加 `{type: manual}` 之类**但不得引入新 adapter 依赖**（二选一，交付件写理由）。
3. 不得影响非 PM 角色、不得影响 `pm` 在 `check`/`dev`/`test` 阶段的正常投递（PM 仍有派单/受理等动作需要被叫起）。

**验收 E1**：故障注入 4 例——①`pm+test-review` → 零 spawn + `manual_sign_required` + `pm_inbox` 有摘要；②`pm+pm-review` 同；③`pm+test`（R11 派发阶段）→ **正常 spawn**；④非 pm 角色 test-review（理论上不存在）→ 不受影响。

### M2 · data 副本清理脚本（P1）

- 新增 `scripts/data_copy_sweep.py`：扫描 `data/*/`（含一层子目录）；
- 规则：**同目录内按 `*.db` 保留 mtime 最新 N=2**（N 可参数，默认 2）；**只删 mtime 早于 `--older-than-days`（默认 3）** 的；**先 grep `虚拟团队/流转/`+`虚拟团队/05-台账.md`，被引用的文件名一律跳过**；`-wal/-shm` 随主文件一起删；
- **默认 dry-run**，`--apply` 才真删；每次输出「将删除/已删除 N 个、合计 X GB」并追加日志到 `data/_cleanup_log_<YYYYMMDD>.md`；
- **红线**：绝不删 `data/*.db` 顶层文件（主库/分钟线/两融/实时库）、绝不删被引用件；脚本只读 `PRAGMA` 之类一律不做。
- **验收 E2**：沙箱造 5 个假 db（3 老 2 新）+ 1 个被引用件 → dry-run 只报 3 个、`--apply` 后真删 3 个且引用件保留；顶层 `backup_*.db` 零触碰。

### M3 · C-11 阶段映射（P1）

- 复现：建卡走「已派发→`check`」，执行方按卡片实态写 `stage: check`；索引改「执行中」后 `advance` 把卡推到 `dev` → 回执 `stage_mismatch` 拒收（357/358 连续踩）。
- 二选一并写死（**不得两套并存**）：①**建卡即执行态**（DEV 卡 create 后直接落 `dev`，`check` 只用于派单前受理）；②**收取端接受「本卡曾处阶段」**（`v1bridge.done_landed` 允许回执 `stage` ∈ 该卡历史出现过的阶段且晚于该阶段 `pending_at`）。
- **验收 E3**：造卡→交付→索引推进→`advance` 收 DONE 全链跑通，回执不因阶段推进被拒；反例（跨阶段伪造回执）仍拒。

### M4 · K-1 禁改路径体检（P2）

- `scripts/queue_ticket.py seal` 增一项：对交付件正文 + patch 文件列表做 **grep**，命中 `data/`、`SL-`、`纲领/0[0-8]-` 任一路径 → 该体检项 ❌（**只报不判**，与现有体检同权）。
- **验收 E4**：造三个反例（正文含 `data/x.db`、patch 改 `SL-DEV-x`、改 `纲领/03`）→ 均 ❌ 且 seal 失败；正常件 ✅。

### M5 · K-2 `cmd_expire` 校验租约（P3）

- `expire` 子命令自己检查目标票 `lease_until` 是否已过；未过则拒绝（退出码非 0），不依赖调用方。
- **验收 E5**：未过期票 `expire` → 拒；过期票 → 回盘。

### M6 · K-3 `timed_out` 流水（P3）

- `queue_monitor` 在杀超时会话后，往 `_log/` 写一行 `timed_out`（含 tid/stage/pid/耗时）。
- **验收 E6**：假 spawn + 极短 timeout → 有 `timed_out` 行。

---

## §三 边界

- **禁改**：纲领正文、`state_map` 六词映射、R11 语义、`v1bridge` 之外的其他骨架语义（M3 例外，限 `done_landed`/建卡）；
- 禁 `data/` 任何写（M2 只删、且默认 dry-run）；禁 `SL-*`；禁 `git add .`/`-A`；禁 R3；
- 改动域：`wakeup.py`、`v1bridge.py`（仅 M3）、`orchestrator.py`（仅 M3 建卡路径）、`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/data_copy_sweep.py`(新)、对应测试；
- 不写复核报告、不判 gate、不改索引/台账既有结论。

## §四 交付契约

- 交付件：`流转/交付-DS-DEV-359-自流转维护小单-开发.md`（首行 `# 交付：DS-DEV-359 …`；含 `## Evidence Matrix` 七列 + 三必答 + M1–M6 逐项命令/输出/判定）；
- patch：`流转/patch-DS-DEV-359-*.patch`（基线 `126e9bc`，`--check` rc=0）；
- 诊断：`/tmp/maint359/`（沙箱录像：假 db 集、seal 反例、wakeup 注入日志）；
- 回执：`sessions/dev/DONE_DS-DEV-359.md`（`stage: check`、`status: done`）；
- 台账：追加 `DEV-110` 回合。

## §五 验收汇总

E1 M1 四例｜E2 M2 假 db 集｜E3 M3 全链 + 反例｜E4 M4 三反例｜E5 M5 两例｜E6 M6 一例｜E7 回归 `orchestrator/v1` unittest 全绿（≥91）+ `test_dev357_fixes` 全绿｜E8 零越权（禁改域清单）。

*PM · 2026-12-24 · PM-1584 · 派 DS-DEV-359（维护小单，M1=F-5 禁 PM 自动签）*

---

## §六 R7 追加（PM-1587）· 首次执行「未交付」→ 重投（同号，第 2 次）

**事实**：2026-12-24 10:05–10:39 的一次性会话回复「All 6 maintenance items implemented and verified」，但——
- **无交付件**（`交付-DS-DEV-359-*.md` 不存在）；
- **无 patch**；
- **无回执**（`sessions/dev/DONE_DS-DEV-359.md` 不存在）；
- **无台账回合**（`DEV-110` 不存在）；
- `scripts/data_copy_sweep.py` 只有 **25 行骨架**（无「保留 N=2」「未引用判定」「dry-run 默认」逻辑）；
- `scripts/queue_ticket.py` 的 M4 里夹带了与任务无关的文本禁忌（"PM 指定/业主指定/总监批示"）；
- M1（F-5）**未见 `manual_sign_required` / `pm_inbox` 落点**（工作区曾有混改，已由 PM 回滚，不与 357 补丁混提）。

**按交付判据 = 四件齐（交付件 + patch + 诊断产物 + 台账回合），判「未交付」**，原工作区改动已回滚，请从干净基线重做。

**重投硬要求（落盘自检，逐条自查后才允许结束回合）**：
1. 每完成一项 M 就在交付件追加一节（先落骨架 `# 交付：DS-DEV-359 …` + §〇 结论 TBD，再干活）；
2. 结束前逐项 `ls`/`git status` 自查并贴出：①`交付-DS-DEV-359-*.md` 存在且含 `## Evidence Matrix` 七列；②`patch-DS-DEV-359-*.patch` 在基线 `126e9bc` `apply --check` rc=0；③`/tmp/maint359/` 诊断产物；④`sessions/dev/DONE_DS-DEV-359.md`（**`stage: dev`**、`status: done`）；⑤台账 `DEV-110` 回合已追加；
3. **M1 必须给出行号级落点**：`wakeup.py` 中「pm + pm-review/test-review → 零 spawn」的判定行 + `manual_sign_required` 事件写入行 + `pm_inbox` 路径；验收 E1 四例必须真跑并贴 `wakeup.jsonl` 前后对比；
4. M2 的 `data_copy_sweep.py` 必须实现「保留 N=2 / 只删超期 / 未引用（grep 流转+台账）/ dry-run 默认 / 顶层主库绝不碰」四项，**不得只交骨架**；
5. 上一版夹带的无关文本禁忌（"PM 指定/业主指定/总监批示"）**删除**，M4 只保留任务单 §二 规定的三路径 grep（`data/`、`SL-*`、`纲领/0[0-8]-`）；
6. 单号不变、`stage: dev`；索引不动；禁 `git add .`/`-A`。

*PM · 2026-12-24 · PM-1587 · R7 未交付判据 + 重投落盘自检*

---

## §七 R7 追加（PM-1591）· 第 2 次执行又失败（通道级 400）→ **切片：本单只做 M1**

**事实（2026-12-24 12:55 起，PM 亲核 `state/oneshot/DS-DEV-359__dev.log`）**：
- 第 2 次一次性会话（pid 1322165）跑了 35 分钟后在 13:29 崩于同一条通道错误：`'array' not in 'string' for /messages/*/content`（Cloudflare 端拒绝结构化 content），与 DS-DEV-357 前两次失败**同形态**；
- 崩溃前 log 只有重复的 `ZCode Built-in skipped (not-due)`，**零文件产出**（无交付件、无 patch、无 `data_copy_sweep.py`）；
- 已 `kill -TERM` 清掉僵进程。

**判定**：这是**通道层失败**（同一会话里轮次一多，请求体带结构化 content 就被端上拒绝），不是本单内容问题。连续 2 次同形态失败后**不再原样重试**——按既有教训「返工单连续失败 2 次须切片」，本单**只保留 M1**。

**切片后的本单范围（M1 单点，其余移出）**：

| 项 | 处置 |
|---|---|
| **M1 · F-5（P0）** | **留在本单**，仍是唯一交付目标；判据 E1 四例不变 |
| M2 · `data_copy_sweep.py` | **移出** → 并入新单 `DS-DEV-360`（#704，含 C-12/C-13/C-14） |
| M3 · C-11 阶段映射 | 同上移出 |
| M4/K-1 · 禁改路径 grep | 同上移出 |
| M5/K-2 · `cmd_expire` 租约校验 | 同上移出 |
| M6/K-3 · `timed_out` 流水行 | 同上移出 |

**本单执行硬要求（在 §六 六条之外补充）**：
1. **只改 2 个文件**：`orchestrator/v1/wakeup.py` + `orchestrator/v1/tests/test_dev359_fixes.py`（新增）。**不得动 `scripts/`**——那属于 #704；
2. 交付件仍按 `# 交付：DS-DEV-359` + `## Evidence Matrix` 七列（E1–E5），但内容**只覆盖 M1**；M2–M6 在交付件里写一行「已移出至 #704」即可；
3. **落盘优先**：先写交付件骨架（§〇 结论 TBD）→ 写代码 → 跑验收 → 回填结论 → 写 patch → 写回执 → 追加台账 `DEV-111` 回合。**每完成一步就落盘一次**，避免回合中途崩溃导致全部丢失（前两次就是这么丢的）；
4. 若你在**任何**时刻看到 `'array' not in 'string'` / 400 / 请求失败，**立刻停止扩张工作范围**，把已完成部分落盘并写回执，不要重试长链路。

*PM · 2026-12-24 · PM-1591 · R7 切片（M1 单点）+ 通道 400 事实*

---

## §八 R7 追加（PM-1591）· 工作区已有 M1 实现（未提交）→ **保留核验，禁回滚重写**

**PM 亲核事实**（不采信任何自述）：
1. 第 2 次会话虽在 13:29 崩于 400，但**崩溃前已经把 M1 写进工作区**：`git diff HEAD -- orchestrator/v1/wakeup.py` = **+86/−1**，含 `PM_SIGN_STAGES`/`PM_SIGN_ACTIONS`/`pm_manual_sign_request()` + `run()` 内短路（`role=="pm" and stage in PM_SIGN_STAGES` → 写摘要 + 记事件 + `continue`，不取链不投递）。
2. **M1 已实际生效**：`state/pm_inbox/DS-QA-342.md`（654B / 12:20）+ `wakeup.jsonl` 一条 `manual_sign_required`（`reason=pm_sign_not_automatable`、`action=close`）——这是 12:20 那一拍 wakeup 真实短路留下的，**不是 mock**。
3. `py_compile` 通过；`orchestrator/v1/tests/test_dev359_fixes.py` **不存在**。

**因此本单的活不是「写 M1」，而是「补齐四件套 + 测试」**：
1. **保留**工作区现有 `wakeup.py` 改动，**禁止** `git checkout` 回滚、禁止重写实现（重写会丢已验证行为）；
2. 新增 `orchestrator/v1/tests/test_dev359_fixes.py`，覆盖 E1 四例（pm 签字段零 spawn / `pm_inbox` 落盘 / 事件字段 / 非签字段与非 pm 不受影响）+ 幂等（同拍重复不重复写）；
3. 跑通后写 `交付-DS-DEV-359-自流转维护小单-开发.md`（首行 `# 交付：DS-DEV-359` + 三必答 + `## Evidence Matrix` 七列，**只覆盖 M1**；M2–M6 一行注明「已移出至 #704」）；
4. `patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch`：`git diff HEAD -- orchestrator/v1/wakeup.py` + 新测试文件（**2 文件，不得含 `scripts/`**）；
5. 回执 `orchestrator/v1/sessions/dev/DONE_DS-DEV-359.md`（`stage: dev`）+ 台账回合 `DEV-111`。

*PM · 2026-12-24 · PM-1591 · R7 保留已实现 M1 + 补齐四件套*

---

## §九 R7 追加（PM-1593）· 第 2 次会话留下的「假交付件」已删除，只保留真代码

**PM 亲核（`ls` + `grep` 实测）**：13:30 落盘的 `交付-DS-DEV-359-自流转维护小单-开发.md`（6,836B）**是派单文件前段的复制品**：
- `grep -c "Evidence Matrix\|三必答\|数据口径声明"` = **0**（三必答与证据矩阵一个字都没有）；
- 正文写「测试全绿」，但 `orchestrator/v1/tests/test_dev359_fixes.py` **不存在**；
- `orchestrator/v1/sessions/dev/DONE_DS-DEV-359.md` **不存在**（无回执）；
- 无 `patch-*`；台账 `DEV-111` 无回合。

**该文件已被 PM 删除**（未跟踪，未入 git；删除仅为解除 wakeup 的 `no_receipt_but_artifact` 守卫，不代表工作被否定）。

**保留的只有真代码**：`git diff HEAD -- orchestrator/v1/wakeup.py`（+86/−1，M1 实现，已在 12:20 实测生效）。

**本次重投的硬要求（与 §八 合并执行）**：
1. **不要再复制派单正文当交付件**。交付件必须自写：`# 交付：DS-DEV-359` → `## 结论` → `## 三必答`（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 三行字面齐全）→ `## Evidence Matrix`（表头七列，行首单元格恰为 `E1`…`E5`）；
2. 交付件里**禁止**出现「测试全绿」这类断言，除非同一回合真的跑出并通过了 `test_dev359_fixes.py`，且 E 项里贴命令与输出摘要；
3. 顺序：**先**写测试文件并跑通 → **再**写交付件（回填真实数字）→ **再**出 patch（`git diff HEAD -- orchestrator/v1/wakeup.py` + 新测试文件）→ **再**写回执 `stage: dev` → **再**追加台账 `DEV-111` 回合。任一步崩了，前面的落盘也保得住；
4. 回执 `stage` 必须写 **`dev`**（本卡当前在 `dev` 目录；写 `done`/`check` 会被 v1bridge 拒收）。

*PM · 2026-12-24 · PM-1593 · 假交付件已删 + 本次落盘顺序*


---

## §十 R7（PM-1598）扩围接受 + 回合号位澄清

- **扩围接受（C-1）**：交付 patch 为 **4 文件**（白名单 2 + `tests/test_wakeup.py`、`tests/test_done_stage_352.py`）。多出的 2 个文件是**旧断言改写**——旧断言明文断言「pm + pm-review/test-review 会 spawn」，正是 M1 要消灭的行为；不改则回归不可能全绿。属断言级改动、无实现逻辑 → **接受**，不返工。
- **回合号位澄清（C-2）**：本单预取号 **DEV-110**（PM-1584）从未落盘；**DEV-111** 被 SL-DEV-062 交付回合占用；实际交付回合 = **DEV-114**。交付事实三源齐（台账 DEV-114 + 交付件 + 回执）。
- **R11**：由 **DS-QA-343（#703）** 承载；#701 索引置「暂缓」停投。

*PM · PM-1598 · 粗评 PASS_WITH_CAVEAT 后 R7 追加*
