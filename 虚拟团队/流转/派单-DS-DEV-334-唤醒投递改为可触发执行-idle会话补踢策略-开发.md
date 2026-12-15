# 派单：DS-DEV-334 · 唤醒投递改为可触发执行（idle 会话补踢策略）

> **单号**：DS-DEV-334　**承接角色**：开发　**R11 适用**：是（涉代码改动 + 执行触发判据裁定）
> **派单人**：PM　**派单时间**：2026-12-15　**台账**：PM-1391（发现）→ 本单 PM-1392 派单　**索引**：#659（新建）
> **基线**：`1388e71`（PM-1391 唤醒链路投而不醒发现后 HEAD）
> 📌 提示词见会话正文

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 项 | 核实结果 | 方式 |
|---|---|---|
| 索引 | 系统线（1–4999）+ 策略线（5001–9999）两块任务表**均无**唤醒/投递/wakeup/适配器/补踢主题在办单；#659 空位可用（#658=DS-DEV-333 已派发） | `00-任务闭环索引.md` 两块表 grep「唤醒/投递/wakeup/适配器/session_send/补踢」非结案行 = 空 |
| 台账 | 末回合 PM-1391（主动 resume dev + 投而不醒发现）；PM-1392 本回合开 | `tail 05-台账.md` |
| 编号水位 | DS-DEV-333 占 #658（已派发）；DS-DEV-334 索引/台账计数均为 0 | `grep -c "DS-DEV-334"` = 0 |
| 纲领指纹 | `cd 虚拟团队/纲领 && sha256sum 0*.md` 与 `VERSION.md` 指纹清单逐行比对 → **00~08 九份正文全部一致**（读到已登记版本） | 2026-12-15 16:46 执行 |
| 发现来源 | PM-1391 回合实测证据链：wakeup 的 `session/send`（ZCode app-server stdio 协议）只把指针作 user 输入**入队**，对 **idle 会话不触发执行**；cron 16:10~16:25 已投两条「骨架投递」进 dev 历史，其后**无 assistant 回合**；仅 ZCode 原生 `SendToSession`（`delivery:start_now`）才令会话起 `main_turn` 调工具开工 | 台账 PM-1391 §一/§二 |

---

## §一 任务目标

让**自动唤醒链**（`scripts/advance_cron.sh` → `wakeup.py` → 角色适配器）对**处于 idle 的角色会话**的投递**能真正触发对方起执行**，不再依赖 PM 事后用 ZCode 原生 `SendToSession`（`start_now`）手动补踢。

**一句话**：把「投递=入队、靠外部 start_now 才醒」修成「投递即起执行」。

## §二 问题精确定义与边界（本单针对性硬化）

**复现事实（PM 实测，作为本单基线证据）**：
1. `ZcodeAppAdapter._deliver` 走 `session/resume` → `session/send`，返回 `accepted:true, stateRevision=N`；
2. 但被投会话若为 **idle**（非 executing），消息只进历史、**不产生 assistant 回合**、会话状态恒 idle、`updatedAt` 不跳、无 `main_turn`；
3. 对比：ZCode 原生 `SendToSession` 返回 `delivery:start_now`，同一会话**立即起 `main_turn`** 并调工具。

**判定**：`session/send`（app-server stdio 协议）语义为「入队 user 输入」，非「触发 agent 执行」。两者差一个「起执行」动作。

**本单要改的是「投递后是否起执行」这一段**，不改：
- `advance` 状态机（advance_cron.sh 里 advance 段、hold 卡生成、销卡逻辑）；
- crontab 调度（A 方案 `*/5` 第 4 行、观察期 12-15→12-22 不动）；
- 角色身份/职责/红线（agents/*.md 与纲领不动）。

## §三 验收门槛

> 全部达成 = 验收通过 → R11 独立复核 → 结案放行。

1. **真实链路起执行（核心，硬判据）**：构造/选定一个 **idle** 的角色会话，经 **cron/wakeup 真实链路**（`scripts/advance_cron.sh` → `wakeup.py` → `ZcodeAppAdapter`，**不靠外部 SendToSession 手踢**）投递一条 hold 卡指针；**对方会话必须真的起 `main_turn` 并调工具**（取证：对方 `model-io-*.jsonl` 出现新 `main_turn` 且 `finishReason` 为 tool-calls、`updatedAt` 跳动、或状态转 executing）。**仅 `session/send accepted` 不算通过**（这正是本单要消除的假阳性）。
2. **手段可裁定、有证据**：采用 A1（协议内触发执行方法/参数）或 A2（投递后检测无新回合则补踢）之一，**先检索后裁决**（05 §九）——检索 ZCode app-server 协议文档/源码，附检索命令 + 原始返回；选定手段写清「为何选它、为何弃另一」；检索无果的项标「未查证·待核」+ 证据链，禁凭空拍板。
3. **不回归三适配器**：`zcode_app` / `orca_cli` / `fs_queue` 投递行为不回归；现有全量测试通过，**新增测试**覆盖「投递→执行触发」（含 idle 会话起执行 + 已有会话重复投递幂等/不重复起回合）。
4. **不扰观察期**：本单代码改动**不得落在 PM 主仓工作区的 `orchestrator/v1/**`**（须独立 worktree 改+测+出 patch）；合入前 A 方案 7 天观察期的 live cron 行为不变。合入后观察期 wakeup 投递段行为按新逻辑核（判据③由「有 wakeup done」升级为「wakeup 后 idle 会话真起执行」）。
5. **测试基线**：定向新测试 + 全量 `orchestrator/v1` 测试 ≥ 当前基线 passed 数，0 新增失败。

## §四 结论分档

| 档 | 判据 | 处置 |
|---|---|---|
| PASS | §三 1–5 全过 + R11 独立复核 PASS | 结案放行，PM 合入 patch |
| PASS_WITH_CAVEAT | 核心判据 1 过，但 2 手段检索有「未查证·待核」项 / 3 新增测试覆盖不全 | 交付 + 如实登记缺口，PM 裁是否放行 |
| FAIL | 核心判据 1 不过（仍投而不醒）/ 4 扰观察期 / 回归 | 回边返工 |

## §五 执行约束

- **独立 worktree 改代码**：`git worktree add /tmp/dev334-<tag> HEAD`（或独立 checkout），在 worktree 内改 `orchestrator/v1/adapters/*` + `wakeup.py`（如需）+ 加测试，跑通后 `git diff > DS-DEV-334.patch`。**禁改 PM 主仓工作区 `orchestrator/v1/**`**（避免干扰 live cron）。
- **遇事先检索后裁决**（05 §九）：改协议调用前，检索 ZCode app-server 协议是否有触发执行的方法/参数（关键词：`session/send`、`start_now`、`execution`、`run`、`trigger`、app-server stdio 协议文档、`zcode_app.py` 现有 `session/resume`+`session/send` 组合）；附检索命令 + 原始返回；查不到标「未查证·待核」+ 证据链。
- **禁**：`git add .`/`git add -A`；改 `data/**`、`AGENTS.md`、`orchestrator/v1/state/**`、`orchestrator/v1/sessions/**`（运行态）、`DS-DEV-318.patch`、`虚拟团队/05-台账.md`（PM 专有）；改 agents/*.md 或纲领（越权，角色定义/规则不归开发单）。
- **不伪造**：验收取证必须真实跑链路拿原始返回，禁以假服务/桩冒充「idle 会话真起执行」。

## §六 交付物与取证

1. `DS-DEV-334.patch`（独立 worktree `git diff` 生成，含 adapters/* + wakeup.py（如需）+ 新增测试）。
2. 交付件（本文件后续追加交付段，或独立交付 md）：选定手段（A1/A2）+ 检索证据链 + 改动点说明 + 新增测试清单 + 验收取证（§三 1 的原始返回）。
3. 验收取证硬物：idle 会话经 cron/wakeup 链路投递后，对方 `model-io-*.jsonl` 新增 `main_turn`（finishReason=tool-calls）+ `updatedAt` 跳动的原始片段。
4. R11 独立复核报告（测试质量出）。

## §七 零越权边界

- 不判 gate、不写复核报告（R11 归测试质量）、不自审、不结案（结案归 PM）。
- 不扩缩 §十④ 交付物边界；不触验证层/数据层（本单纯适配层代码 + 测试）。
- 不改红线、术语、状态流程（04/00/01 纲领）。

## §八 后续流程

开发交付（patch+交付件+取证）→ 落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-334.md` → advance 销 hold 卡 → 测试质量 R11 独立复核 → PM 结案评审 → PM 按 §十 合入 patch + 入库。

## §九 依据

- 发现：台账 PM-1391（主动 resume dev + 投而不醒证据链）、PM-1390（唤醒链路 6 层根因修复）。
- 协议事实：`orchestrator/v1/adapters/zcode_app.py` 模块头 docstring（`session/resume` + `session/send` 返回 `accepted:true, stateRevision`）；`adapters/loader.py`（运行时注册表 + 兜底链）。
- 规则：`纲领/05-公共条款.md` §九（遇事先检索后裁决）、§一（提示词五要素）；`纲领/03-开发规范.md` §六（提交单位）、§⑥-A（归属裁决）；`scripts/dispatch_template.md` §十（Git 结案四字段）。
- 观察期约束：PM-1388 A 方案（7 天观察期 12-15→12-22，无兜底、状态干净）。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | DS-DEV 前缀（系统线 1–4999）；交付物=适配层代码 patch+交付件+取证；触验证层（测试）不触数据层；跨会话协作由 PM 收口 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | `grep -c '^## 回合 PM-'` → PM-1391（2026-12-15 16:4x 实测） |
| 预取结案编号 | **PM-1392**（最大号+1，只增不复用） |
| 锁定时点 | 2026-12-15（结案时若号段漂移则重算并说明；DS-DEV-333 结案已另行顺延） |

### ③ 结案判据（可勾选 pass 清单）
- [ ] 判据 1：idle 会话经 cron/wakeup **真实链路**投递后**真起 main_turn**（finishReason=tool-calls，`updatedAt` 跳动），非仅 `session/send accepted`（对应 §三.1）
- [ ] 判据 2：选定 A1/A2 手段 + 检索证据链完整（05 §九），弃选理由写明（对应 §三.2）
- [ ] 判据 3：三适配器不回归 + 新增测试覆盖「投递→执行触发」+ 全量 ≥ 基线 0 失败（对应 §三.3/§三.5）
- [ ] 判据 4：代码在独立 worktree 改+出 patch，未落 PM 主仓工作区 orchestrator/v1/**（对应 §三.4）
- [ ] 独立复核（R11，测试质量）：☐ 通过 / ☐ 不适用　→　**R11 适用**
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 时**只 add 这些**，禁 `add .`/`add -A`）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `orchestrator/v1/adapters/zcode_app.py` | 修改（核心） | ☐ 属本单 |
| 2 | `orchestrator/v1/adapters/base.py` | 修改（如需公共接口） | ☐ 属本单 |
| 3 | `orchestrator/v1/wakeup.py` | 修改（如补踢策略在此层） | ☐ 属本单 |
| 4 | `orchestrator/v1/tests/test_*334*.py`（新增测试，具体名以交付为准） | 新增 | ☐ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-334-*.md` | 新增 | ☐ 属本单 |
| 6 | `DS-DEV-334.patch` | 新增 | ☐ 属本单 |
| 7 | `虚拟团队/流转/复核报告-*DS-DEV-334*.md`（R11，QA 出） | 新增 | ☐ 属本单 |

> **禁 add**：`data/**`、`AGENTS.md`、`orchestrator/v1/state/**`（运行态）、`orchestrator/v1/sessions/**`（运行态 DONE/PENDING）、`DS-DEV-318.patch`（无关单）、`虚拟团队/05-台账.md`（PM 专有，PM 结案时另行 add）、`虚拟团队/流转/00-任务闭环索引.md`（PM 专有，PM 结案时改）。
> **边界声明**：结案提交仅覆盖上表 1–7；工作区其他未结案改动（含 DS-DEV-333 在途交付）一律不纳入本次 commit，如需一并另立派单。

---

*PM 派单 · 2026-12-15 · DS-DEV-334*
