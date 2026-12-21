# 交付：DS-DEV-335 · subagent 唤醒方案验证（A3）

> 承接角色：开发　｜　线别：系统线　｜　索引：#660　｜　R11 适用：是
> 派单：`虚拟团队/流转/派单-DS-DEV-335-subagent唤醒方案验证-开发.md`（PM-1398）
> 基线：`f0404ec`（DS-DEV-334 patch 已合入）；实验期仓库 HEAD 前进至 `441ca08`，本单**零代码改动**，不受影响
> 交付时间：2026-12-15

## 【交付】本回合标准字段

- **任务对应**：DS-DEV-335（subagent 唤醒方案验证 A3 · 验证单，非改生产代码）
- **线别**：系统线
- **改了什么**：**PM 主仓工作区一行代码都没改**。改动仅两类：① 新增交付件本文件；② 新增取证目录 `data/dsdev335/`（不入库）。全部实验落在 `/tmp` 临时工作区（`/tmp/ft335-e5-*`、`/tmp/ft335-e6-*`）与新会话内；实验脚本在 `/tmp/ft335_exp/`（仓库外）。
- **怎么验收**：`data/dsdev335/` 内 E1–E7 原始 JSON + `R_static_retrieval.md` 静态证据逐条可读；复现命令见交付件 §四-3（每条实验一个脚本，可直接 `python3` 重跑，只读协议探测）；结论对照派单 §三 判据 1–6，本件 §一~§五 一一对应。
- **自查结果**：判据 1–6 自查逐项见 §六；其中判据 2/3/4/5 自查通过，判据 1 有 2 项标「未查证·待核」（§五），不影响总结论。**自查非独立复核**，R11 由测试质量出具。
- **数据口径声明**：本单**未触碰任何行情/复权/因子数据**，未连 `data/fusiontrader.db`、未连 `data/store_str_minute_history.db`，无 SQL、无写库、无 `adj_factor`/`level_tag` 相关动作。不存在引入第三套复权口径的可能（R11.1 不适用）。
- **指标来源声明**：本单**不产出任何收益/胜率/回测指标**。全部数值（会话 ID、时间戳、消息条数、耗时、错误码 `-32010`/`-32004`、md5、行数）来自实测原始返回与 `sha256sum`/`md5sum`/`wc -l` 直取，无估算值。
- **未成交记录**：本单为机制验证单，**无任何下单/委托/成交**，无未成交记录需要说明。
- **工作区 / 分支 / commit（基线）**：`/home/super/workbuddy/fusion-trade` · `master` · 派单基线 `f0404ec`（交付时 HEAD `441ca08`）
- **PM 主仓落点**：`虚拟团队/流转/交付-DS-DEV-335-subagent唤醒方案验证-开发.md`（本件）+ `data/dsdev335/`（证据，不入库）
- **patch 路径 + MD5**：**本单不产出 `DS-DEV-335.patch`**。理由：派单 §一.2.4 与 §三判据 4 为「可行给 PoC / 不可行给否定结论」二选一，实测判定 A3 作为**唤醒方案不可行**（§四），条件不成立；且 §二 明确本单不改 live `orchestrator/v1/**`。若 PM 仍要「混合形态」的接入 PoC，属新单范围（见 §四-4）。

---

## §〇 先回答用户原话两问（带证据指针）

### ①「zcode有subagent的概念吗，用subagent是不是可以更好解决问题」

**有，概念完整；但作为唤醒方案不能更好解决问题，这条路是协议级死路。**

- 有：ZCode 4.2.0 确有 subagent 机制——`Agent` 工具（`subagent_type` 选 profile，本会话实测可取 `Explore` / `general-purpose`），另有 `CreateWorkflow`/`AmendWorkflow`/`FillWorkflowHole`（动态工作流，默认 `--workflow-mode disabled`）。证据 `R_static_retrieval.md` R5/R7；实测 E1（证据 `E4_agent_metadata_after.json`）。
- 不能更好解决问题，三条独立否证（任一即足以否定）：
  1. **spawn 必须由一个已在跑的回合产生**。全库 `taskType:"subagent_child"` 只有 **1 处**赋值（`zcode.cjs@13833594`），位于运行中的 agent 配置对象内；28 条协议方法里**没有任何一条能 spawn 子代理**（`session/subagents` 是只读列表）。E7 实证：同一会话 idle 态连续采样 40s → `revision=0, children=[], ended_total=0`（零自发 spawn）；一条 `session/send` 起回合后 10s 内 → `revision=2`，子代理出现且 `toolCallId=chatcmpl-tool-b42abd9fcb2a29d4`。**回合在前、子代理在后**，subagent 在「起回合」这一步的**下游**，不可能替代唤醒机制。
  2. **子会话对外部进程只读**。E3 与 E5 各自独立复现：`session/send` 投给 `sess_subagent_agent_*` → **`-32010 Subagent sessions are read-only`**，源码头对头是守卫 `function kse(e){return e==="subagent_child"||e==="workflow_child"||e==="nested_workflow_child"}`。注意它**连 `workflow_child` 一起封**，所以「改用动态工作流子代理」这条变体同样被挡。
  3. **cron/wakeup 是外部进程，不是任何会话的父**。子代理只能由父会话在自己的回合里 spawn 与续命（E4 实证父可续命），骨架链路里没有「父回合」可用来驱动它。

### ②「子代理不可以常驻吗」

**可以「留下」，不能「常驻待唤」——它不是可被唤醒的 worker。**

- 会留下（可复盘）：子会话在父会话的 `ended` 记录里持久存在（E2：`ended_total=1`、`status=success`、`startedAt/endedAt` 齐全），`session/resume` 能读到完整历史（E2 实测 12 条消息、`sessionKind=subagent_child`、`status=idle`）。产物按 `resultBudget.artifact.retention:"session"` 随父会话保留。
- 但不常驻：
  - **不进会话清单**：E2 `session/list` 50 条里 `subagent_prefixed_ids = []`，`child_in_list=false`——外部按 ID 都难发现它。
  - **不可外部投递**：`-32010`（E3、E5 各一次独立复现）。
  - **续命要靠父在跑**：E4 用 `SendMessage` 成功复活已 completed 的子代理（新 `parentToolUseId=call_35e816329d5a474893ecf413`，回 `RESUME_OK 2026-12-15T14:34:24.522Z`），但这是**父在自己的回合内**发起的；而且 metadata 记录被**覆盖**（`createdAt` 重置为 14:34:17.440Z），不是追加一个常驻实体。
  - **有硬回合上限**：`maxTurns: n.maxTurns ?? config.subagents?.maxTurns ?? 4`——默认 4 轮，天生是「干完就完」的一次性形态。
- 对照之下真正可被外部唤醒的是**顶层会话**：E6 实测 A 进程 create+跑一轮后进程被 kill（`exit -15`），B 全新 app-server 进程 `session/resume` **成功**（`sessionKind=interactive`, `status=idle`, 7 条消息），`session/send` 后消息 7→9、`updatedAt` 跳动 → **跨进程唤醒并驱动一个已存在的 idle 顶层会话，在协议内成立**。这正是常驻角色会话的形态，也是 334 走的路。

---

## §一 判据 1：机制查证（三类逐条，已查证 / 待核分列）

| # | 对象 | 结论 | 证据 |
|---|---|---|---|
| 1 | `Agent` 工具（`subagent_type`） | ✅ 已查证：模型工具，`readOnly:true`、`sideEffectScope:"session"`、`concurrentSafe:true`、`timeout:{kind:"none"}`、`cancellation:{supported:!0}`；`Task` 是它的 Claude-Code 兼容别名（`createTaskToolEntryFromAgent`） | `R_static_retrieval.md` R5（`zcode.cjs@8213583` 原文） |
| 2 | 动态工作流 subagent topology | ✅ 已查证：工具名 `CreateWorkflow/AmendWorkflow/FillWorkflowHole` 在 core/cli bundle 各命中 1 次（实现存在）；`--workflow-mode` **默认 disabled**；其子代理 `taskType=workflow_child` **同样被 `-32010` 守卫拒收投递** | R7、R3；`zcode --help` 原文 |
| 3 | 会话工具 `CreateSession`/`ForkSession`/`SendToSession`/`SendMessage` | ✅ 已查证：`SendMessage` 只能由**父会话在自己回合内**驱动子代理（E4）；`SendToSession`/`CreateSession` 属会话工具面，其协议底座是 `session/send`/`session/create`（E5/E6 直接以协议实测该底座） | E4、E5、E6 |
| 4 | 子代理生命周期 | ✅ 已查证：`running`(running/waiting/blocked) → `ended`(success/failed/cancelled/**lost**)；记录挂在父会话、带 `toolCallId`；子会话结束后转 `status=idle` 保留历史 | R2、E2 |
| 5 | 常驻性 | ✅ 已查证：不进 `session/list`、不可外部 `session/send`、`retention:"session"`、`maxTurns` 默认 4 → **非常驻 worker 形态** | E2、E3、R4、R5 |
| 6 | 外部唤醒能力 | ✅ 已查证：子会话 `-32010` 拒收（两次独立复现）；顶层会话可跨进程 resume+send 起回合 | E3、E5-6b、E6 |
| 7 | 官方 `docs/dynamic-workflow/*.md` 文档正文 | ⚠️ **未查证·待核**：`server-core.js` 引用该目录 24 次，但 release 目录下**无 `docs/`**（磁盘不存在，`os.path.isdir` 实测 False）。未取到官方设计文，本单结论**不依赖**该文档 | R8、R9 |
| 8 | 业界同类实现外部检索 | ⚠️ **未查证·待核**：本单以本机二进制 + 活体协议实测为准，未做外网检索。判定所需事实全部来自本机一手返回，无需外部佐证即可结论 | — |

## §二 判据 2：实测可归因（E1–E7）

所有实验任务均为**无害探针**（读一个 `/tmp` token 文件 / 回一行确认串 / 跑一条只读 `date`），无业务任务、无派单、无写库。

| 实验 | 目的 | 归因要素（会话 ID · 消息序列 · 时间戳） | 原始返回 |
|---|---|---|---|
| **E1** | spawn→执行→返回 | 父 `sess_1038e082…`（dev 角色会话）→ 子 `sess_subagent_agent_09094a2e…`；`parentToolUseId=call_70cf99192a784d3e8f06dec1`；`createdAt 14:30:27.719Z`；回包 `PROBE_RESULT: DS-DEV-335-PROBE-OK-7413` / `PROBE_DONE 14:30:39.420Z`；`duration_ms=18697`、`subagent_tokens=37068`、`tool_uses=2` | `E4_agent_metadata_after.json`、`E4_agent_output.txt`、`E2_external_probe_child.json` |
| **E2** | 生命周期与外部可见性 | `session/list` 50 会话，`child_in_list=false`、`subagent_prefixed_ids=[]`；`session/subagents(dev)` → `running=[]`、`ended.total=1`、`startedAt=1797345027707`/`endedAt=1797345046668`（18.961s）、`status=success`、`toolCallId` 同 E1；`session/resume(子)` → `sessionKind=subagent_child`、`status=idle`、12 条消息 | `E2_external_probe_child.json` |
| **E3** | 外部进程能否唤醒子会话 | `session/send(子)` → **`ok=false, code=-32010, "Subagent sessions are read-only"`**；随后 12 次轮询（60s）`C_moved=false`，消息数 12→12，`updatedAt` 未跳（**投递被拒且无任何状态变化**） | `E3_external_wake_child.json` |
| **E4** | 父能否给已死子代理续命 | 回执原文「was stopped (completed); **resumed it in the background** with your message」；新 `parentToolUseId=call_35e816329d5a474893ecf413`；回包 `RESUME_OK 2026-12-15T14:34:24.522Z` + `RESUME_SEQ 2`（上下文仍在）；`metadata.createdAt` 被覆盖为 `14:34:17.440Z` | `E4_agent_output.txt`、`E4_agent_metadata_after.json` |
| **E5** | 新建会话的 spawn 因果次序 | 子会话 `sess_subagent_agent_83f23e6b…`（Explore, success, `toolCallId=call_0d83ed0e4510433c808a171b`, 1797345544011→1797345550163=6.152s）；**`session/subagents` 在 send 前 → `-32004 Session not found`**；send `accepted=true, stateRevision=1`；轮询 t=10s `ended_total=0, messages=7` → t=20s `ended_total=1, messages=10`；对子会话外部 send 再次 **`-32010`** | `E5_chain_spawn.json` |
| **E6** | 顶层会话能否被**跨进程**唤醒（对照组） | A 进程 create `sess_736ea454-3cd8-4327-b97c-e7197290b65e` + send → 7 条消息（回合真起）；A 进程 kill（`exit -15`）；**B 全新 app-server** `session/resume` → ok（`status=idle, sessionKind=interactive, 7 msgs`）；B `session/send` → `accepted=true`；8.2s 后 `messages=9`、`updatedAt 1797345657385→1797345674786` → **`B_woken=true`** | `E6_crossproc_wake.json` |
| **E7** | **命门**：idle 父会话能否自发 spawn | 同一会话 idle 基线（`A_status=idle`, 9 条消息）连续 3 次采样（0/20/40s）：`revision=0, children=[], running_n=0, ended_total=0` → **零自发 spawn**；`session/send` → `accepted=true`；10s 后 `revision=2`，子 `sess_subagent_agent_cb75ae39…`（Explore, success, `toolCallId=chatcmpl-tool-b42abd9fcb2a29d4`, 1797345941693→1797345942925=1.232s），消息 9→14 | `E7_idle_spawn.json` |

**E7 是本单的判定性实验**：它把「idle 父会话 → 无子代理」和「投一条 → 起回合 → 立刻有子代理」放在**同一个会话**上做前后对照，排除了会话差异，直接证明 subagent 是回合的**产物**而非回合的**替代**。

## §三 判据 3：四维对比 + 推荐

| 维度 | 留存 334（idle 会话补踢 + 投递后存活窗口） | 改 subagent（A3） | 混合（唤醒仍走 334，回合内用 subagent 并行产能） |
|---|---|---|---|
| **可靠唤醒** | ✅ 已在真实 cron 链路自然验证生效：台账 PM-1398 续记 `wakeup.jsonl 13:25:19Z delivered … 投递后存活 20.0s（回合已起）`，dev rollout 13:25:33/13:25:40 两个 model_io 完成；本单 E6 另证跨进程 resume+send 可起回合 | ❌ **不适用**：无任何协议入口可从外部 spawn（R1 全表面 28 法无一能创建子代理）；且 idle 会话不会自发 spawn（E7）。要子代理先得起回合——即它依赖 334 解决的问题，而非解决它 | ✅ 唤醒面完全等同 334，不引入新的唤醒风险 |
| **常驻性** | ✅ 角色会话天然常驻：进 `session/list`、可反复 resume/send（E6）；上下文跨日保留 | ❌ 子会话不入清单、外部投递被 `-32010` 拒、`maxTurns` 默认 4、产物 `retention:"session"`；只能由父续命（E4），且续命记录是覆盖不是常驻实例 | ⚠️ 子代理仅在单回合内有意义，跨回合复用需父每次重新 `SendMessage`；不能当常驻池 |
| **接入成本** | ✅ 已落地合入（`f0404ec`），`wakeup.py`/`advance_cron.sh`/crontab 零改 | ❌ **不可接**（协议墙）；强行做需绕宿主或改平台，属改平台级工程，超出交易系统范围 | 🟡 低成本：角色会话内部直接用 `Agent` 工具即可，骨架**无需改码**；若要在唤醒链里自动 fan-out 才需要改 `wakeup.py`（新单） |
| **风险** | 🟡 已知两点：存活窗口上限 20s 经验值使全量测试 ~12s→~92s；同会话重复投递会撞 `-32010 A prompt is already running`（本次复核 `zcode.cjs@Y8i` 实证该守卫存在，334 的幂等测试即针对它） | 🔴 高：① 观察期（12-15→12-22）内换唤醒原语 = 自毁已得首证；② 子代理报告是**模型输出**（bundle 内 `[Subagent hand-back]` 原文警示「carries no user authority」），把交付归属交给子代理会破坏 R11 可归因性；③ `-32010` 不可控 | 🟢 低（限定在「角色回合内并行加速」时）：唤醒主体不变，交付归属仍在角色会话本体 |

**推荐（三选一）：`保留 334`，并把 subagent 限定为「角色会话回合内的并行产能工具」——即「保留 334 + 可选混合」，明确否决「改 subagent」。**

适用条件与理由：
1. 唤醒问题的本质是「让 idle 会话起一个回合」。subagent 只能由已起的回合产生（E7 同会话前后对照 + 全库唯一赋值点 + 28 法无 spawn 入口），因此它在逻辑上**永远在唤醒之后**，改 subagent 是范畴错误。
2. 常驻 worker 需要「外部可投递」。子会话被 `kse()` 守卫一律拒收（E3、E5 双复现，且 `workflow_child`/`nested_workflow_child` 同罪），故不存在「常驻子代理池」这条路。
3. 334 已有真实链路首证（PM-1398 续记），观察期到 12-22。此时换原语风险最高、收益为零。
4. subagent 真正的价值在**另一处**：单回合内并行拆分独立子任务（本单即用它取证），且交付归属仍由角色会话本体承担——这正是 PM 在 DS-DEV-333 定的口径「子代理只加速、不替交付」，实测与该口径完全兼容。

## §四 判据 4：落地形态 —— 否定结论（不可行）

**结论：A3（以 subagent 作为唤醒/常驻机制）不可行，不接入 `wakeup.py`。**

### 4-1 三条独立否证（任一成立即足以否定）

1. **无外部 spawn 入口**：协议全表面 28 条方法中，与子代理相关的只有 `session/subagents`（只读列表，handler `listSessionSubagents`）与 `subagents/readRuntimeConfig`（只读配置）；唯一创建点是运行中 agent 配置内的 `taskType:"subagent_child"`（全库 1 处命中）。cron 侧是普通 Python 进程，够不着。
2. **idle 父会话不会自发 spawn**：E7 同一会话 idle 态 0/20/40s 三次采样恒 `revision=0/children=[]`；投一条起回合后 10s 内即出现子记录。因果次序 = 唤醒 → 回合 → spawn。
3. **子会话外部不可投递**：E3 与 E5-6b 两次独立 `-32010 Subagent sessions are read-only`；源码守卫 `kse(e)` 覆盖 `subagent_child`/`workflow_child`/`nested_workflow_child` 三类，连变体一起封死。

### 4-2 若强行接入会发生什么（预判，供 PM 留档）

`wakeup.py` 拿不到 spawn 能力 → 投递仍只能落到顶层角色会话 → 等价于回到 334 的路径；若改为「让角色会话自己去 spawn 子代理再交活」，则交付件由子代理产出，触发 05 §四 R11 可归因性问题（bundle 原文即警示子代理回包属模型输出、不携带用户权威），且观察期内自毁已得首证。

### 4-3 复现步骤（R11 可照跑，全部只读或投无害探针）

```bash
export ZCODE_BIN=/home/super/.zcode/server/bin/zcode
# R1/R3/R5 静态：grep 协议表面与守卫
python3 - <<'PY'
core=open("/home/super/.zcode/server/releases/4.2.0-linux-x64-c7fc93608985/runtime/server-core.js").read()
cjs=open("/home/super/.zcode/server/releases/4.2.0-linux-x64-c7fc93608985/runtime/zcode.cjs").read()
print('subagent_child 赋值点:', cjs.count('taskType:"subagent_child"'))      # 期望 1
print('只读守卫:', 'Subagent sessions are read-only' in cjs)                  # 期望 True
print('三类 taskType 全封:', 'e==="subagent_child"||e==="workflow_child"||e==="nested_workflow_child"' in cjs)  # True
PY
# E2/E3：外部可见性与投递被拒
python3 /tmp/ft335_exp/E2_probe_child.py        # child_in_list=false；resume 子可读
python3 /tmp/ft335_exp/E3_external_wake_child.py # B_send → -32010
# E6/E7：顶层会话跨进程可唤醒 + idle 不自发 spawn（命门）
python3 /tmp/ft335_exp/E6_crossproc_wake.py
python3 /tmp/ft335_exp/E7_idle_spawn.py
```
脚本副本已存 `data/dsdev335/scripts/`（见 §六）。

### 4-4 混合形态若要落地，怎么做（设计说明，非本单实施）

唤醒链**不改**（继续 334）；只在派单提示词层面授权角色会话「本单内可用 `Agent` 并行拆分、交付归属与 DONE 落盘仍由本体负责」。零代码、零 crontab、零观察期风险。需要骨架改码的形态（唤醒时自动起 worker）本单**不建议**：E6 已显示「跨进程直接驱动顶层会话」这条路本身是通的，真要并行产能应走 `session/create` 一次性 worker 会话，而不是子代理——但那是新单范围。

## §五 未查证·待核（如实分列）

| 项 | 状态 | 已做 | 影响 |
|---|---|---|---|
| 官方 `docs/dynamic-workflow/*.md` 正文 | 未查证·待核 | release 目录内无 `docs/`（实测 False），core 引用 24 处仅为注释指针 | 不影响结论：三条否证全部来自本机二进制 + 活体协议实测 |
| 外部进程能否读到「已随父会话销毁」的子会话 | 未查证·待核 | 未销毁父会话验证（禁碰现役角色会话，E5/E6 的临时父会话已随进程 kill 结束，其子记录仍可读但未再长期跟踪） | 只影响「能留多久」，不影响「能否被唤醒」——后者由 `-32010` 已决定性封死 |
| `--workflow-mode onDemand/alwaysOn` 下的实际行为 | 未查证·待核 | 仅取到 CLI 默认值 `disabled` 与工具名存在性；未在启用态实测 spawn | 不影响结论：守卫按 `taskType` 封，`workflow_child` 同样拒收 |

## §六 判据自查 + 观察期不扰自证（判据 5/6）

- [x] 判据 1：机制查证三类逐条有证据，已查证（6 项）/ 待核（2 项）分列 → §一
- [x] 判据 2：E1–E7 均有会话 ID + 消息序列 + 时间戳原始 JSON，非口头声称；命门由 E7 同会话前后对照直证 → §二
- [x] 判据 3：四维对比 + 明确推荐（保留 334 + 可选混合，否决改 subagent）+ 理由与适用条件 → §三
- [x] 判据 4：判定**不可行**，给出否定结论 + 三条独立否证 + 复现步骤 → §四
- [x] 判据 5：观察期未扰 —— `state/violations.jsonl` md5 前后一致 `3c61a2f7efe2285a064bee41d5c9a9dc`；`git status --porcelain orchestrator/v1/adapters orchestrator/v1/tests orchestrator/v1/wakeup.py orchestrator/v1/advance.py orchestrator/v1/config scripts/advance_cron.sh` **全空**；crontab 未动（`crontab -l | md5sum` = `21ab7aa813d8483f832b0769080b4f47`）；`state/agents_runtime.json` md5 `a54b638da058cc25063a39a03be2b900` 未改
- [x] 判据 6：交付件在 PM 主仓 `虚拟团队/流转/` 可读；证据 `data/dsdev335/` 落盘非零（含 E1–E7 原始 JSON、静态检索件、脚本副本、MANIFEST）

### 边界自证与主动登记（请 R11/PM 复核）

派单 §二 写「禁碰现役角色会话（PM / dev / qa）」。本单有三处涉及 dev 会话本体，主动登记如下，请裁定是否越界：

1. **E1/E4**：在**本 dev 会话自己的回合内**调用 `Agent`/`SendMessage`——这是我作为执行方完成验证的正常工具使用（父=自己，非外部注入），但父会话确实是现役 dev 角色会话。
2. **E2**：从外部 app-server 进程对 dev 会话做了 `session/subagents` 与 `session/resume`（**只读**，无 send、无状态变化）。
3. **E3**：对 dev 会话名下已结束的**子会话**发起 `session/send`——被 `-32010` 拒绝，实测未产生任何状态变化（消息数 12→12、`updatedAt` 未跳）。这条严格说是一次「对外部会话的写尝试」，只是被协议挡下；我选它是因为它正是判据 2 要求的「外部进程能否唤醒子代理」直证，且目标是本单自己派生的探针子会话，不涉及 PM/QA。

E5/E6/E7 全部在 `/tmp` 独立工作区的新建会话内完成，未触碰 PM/QA 会话、未投递任何真实业务任务。副作用登记：`session/create` 在共享会话存储里留下 2 个临时顶层会话（`sess_a26da872-15bb-406a-b185-48d9e12220fb`、`sess_736ea454-3cd8-4327-b97c-e7197290b65e`，工作区 `/tmp/ft335-e5-*`、`/tmp/ft335-e6-zs7epjv_`），均为探针、无业务内容；如需清退请 PM 定点执行（本单不自行动 `session/close`/`releaseUnderDirectory`，避免未授权写操作）。

## §七 改动文件清单 / 四字段

本单应入库文件（供 PM 点名 add，禁 `git add .` / `-A`）：

1. `虚拟团队/流转/交付-DS-DEV-335-subagent唤醒方案验证-开发.md`（本件）

**不入库**：`data/dsdev335/**`（AGENTS §二-2：`data/` 永不进 git）。
**不产出**：`DS-DEV-335.patch`（理由见【交付】patch 字段与 §四）。

| 四字段 | 值 |
|---|---|
| 单号 | DS-DEV-335（索引 #660，系统线） |
| 结案回合取号 | 派单 §十② 预取 **PM-1398**，但 PM-1398 已被**派单回合本身 + 其续记**占用；台账实测本线真实最大号 = **PM-1398**（`grep -oE 'PM-[0-9]+' \| sort -t- -k2 -n \| uniq \| tail` 会带出 `PM-2026`，那是文件名《…-给PM-2026-12-09.md》的误匹配，非回合号）。→ 按 §十② 重算：**结案请取 PM-1399 或届时水位后的新号** |
| 基线 commit | `f0404ec`（交付时 HEAD `441ca08`，本单零代码改动，不受前进影响） |
| 交付件 sha256 | 见 `data/dsdev335/MANIFEST.txt` |

---

*本件为验证单交付件，非复核报告；R11 由测试质量出具（QA 将取 DS-QA-311），开发不自审、不判 gate、不 commit/push。*
