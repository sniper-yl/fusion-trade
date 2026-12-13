# 派单：DS-DEV-317 · 自流转适配层 M3：wakeup.py 唤醒器

> **单号**：DS-DEV-317
> **索引**：#645
> **台账回合**：PM-1359（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（功能实现）　**立单时间**：2026-12-14
> **优先级**：P0
> **上游来源**：用户 2026-12-14「并行派317+318」

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查通过：非白名单任务（`pre_dispatch_check.sh DS-DEV-317` rc=0）
- [x] 索引实行已读：#645 状态「暂缓」（PM-1350 暂缓登记；前置 DS-DEV-316 入库已完成 → 本单转正）
- [x] 台账最新回合已读：PM-1358（DS-DEV-320 结案）；台账无 DS-DEV-317 执行回合
- [x] 交付件/报告 mtime 已读：本单尚无交付件
- [x] 三源一致性确认：☑ 一致（索引暂缓 / 台账仅派单与暂缓登记 / 无交付件，符合「未派发」）
- [x] hm_map 专项核查：不涉及
- [x] 范围裁定已核对：**只按设计 §4.6 实现 `wakeup.py`，不做 M4 orca 迁移、不读仓外脚本**（PM-1351 补记·用户 2026-12-13 指令）

> **派单人确认**：已完成上述核查，三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-14 00:40

---

## §一 任务目标

把设计 §4.6「唤醒与升级流程」落成 `orchestrator/v1/wakeup.py`：扫描 hold → 解析承接角色 → 走 `agents.yaml` 适配器链投递指针 → 退避重复 → 升级留痕。**只做唤醒器，不迁 orca、不碰数据面判定。**

### 1.1 必须实现的规格（设计 §4.6 原文逐条）

| # | 规格 | 落地要求 |
|---|---|---|
| S1 | 扫 `state/hold/*.md`（`await_done` / `await_sign` / `drift`） | 解析 hold 文件的类型行与单号；未知/损坏 hold 跳过并留痕，不中断其他 hold |
| S2 | 按卡片当前状态目录解析承接角色 | `check`/`dev` → dev；`test` → qa；`pm-review`/`test-review` → pm；卡片缺失时按 hold 类型与索引状态兜底并留痕 |
| S3 | 查 `agents.yaml` 取适配器链，依次 `deliver` 指针消息 | 复用 DS-DEV-316 的 `adapters/loader.py::load_chain`；首个 `ok=True` 即停；`retryable=False` 立即换下一适配器 |
| S4 | 成功记 `state/wakeup.jsonl`（单号、阶段、通道、时间），按 `repeat_sec × backoff^n` 退避重复 | 同 `(单号, 阶段)` 在窗口内不重复投递；n = 已成功投递次数 |
| S5 | 达 `max_wakes` 或 `probe=needs_attention` → 写 `state/escalations.jsonl`；board 显示 `esc=N` | 升级事件字段：单号/阶段/角色/原因(`max_wakes`\|`needs_attention`)/已唤醒次数/时间 |
| S6 | `drift` 类 hold **不推送** | 零投递，但留一条 `skipped/drift` 审计记录（便于查「为什么没推」） |

### 1.2 参数来源

一律取 `agents.yaml` 的 `wakeup:` 段（DS-DEV-316 已给样例：`repeat_sec: 900`、`backoff: 2`、`max_wakes: 3`、`upgrade_after_min: 45`、`digest_sec: 10800`），由 `loader.load_wakeup()` 读取；**代码内不得硬编码这些数值**。缺配置 → 用文档缺省值 + 告警，不崩。

### 1.3 非目标（本单不做）

- 不做 M4：不迁 `orca_cli`、不读 `~/.orca/` 下任何脚本或日志；
- 不改 `advance`/`sign`/`three_read`/`v1bridge`/`state_map`/`sign_gate`/`heartbeat`/`safeio`；
- 不改适配器实现（base/null/fs_queue/loader 语义不动，只在必要时新增导入）；
- 不改 `orchestrator.py` 除 `cmd_board` 之外的任何函数（`cmd_board` 仅允许**只读**加 `esc=N` 显示，≤10 行）；
- 不写 DONE、不改卡片、不改 hold、不改台账/索引/流水；
- 不接 cron/systemd（切换属 M6）。

---

## §二 影响面声明（开工前写进交付件开头，05 §十.1）

| # | 文件 | 性质 | 允许改动范围 |
|---|---|---|---|
| 1 | `orchestrator/v1/wakeup.py` | 新增 | 全部（本单主体） |
| 2 | `orchestrator/v1/tests/test_wakeup.py` | 新增 | 单测 + 假适配器夹具 |
| 3 | `orchestrator/v1/orchestrator.py` | 修改 | **仅 `cmd_board`**，只读 `state/escalations.jsonl` 显示 `esc=N`，≤10 行 |

**禁止触碰**：`adapters/*`（含 `loader.py`/`base.py`/`fs_queue.py`/`null.py`）、`config/agents.yaml`、`orchestrator/proto/`、`虚拟团队/纲领/`、`虚拟团队/05-台账.md`、真实索引/流水、策略线表、`scripts/`。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

| # | 验收项 | 判据（须给命令 + 输出） |
|---|---|---|
| E1 | hold 扫描 + 角色解析 | 夹具造 4 类 hold（await_done@dev / await_sign@pm-review / await_done@test / drift）→ 角色分别 dev/pm/qa/跳过；损坏 hold 跳过且不中断 |
| E2 | 投递成功路径 | 假适配器链 [A(ok), B] → A 被调用一次、B 零调用；`wakeup.jsonl` 恰 +1 行，字段（单号/阶段/角色/通道/时间）齐全 |
| E3 | 链式降级 | A 返回 `retryable=False` → 立即调 B；全部失败 → 记 failure 记录、**不抛异常**、退出码 0 |
| E4 | 退避 | 注入时钟（`--now` 或环境变量）连续三次运行：第 2/3 次在窗口内零投递；跨窗口后重投，`n` 递增 |
| E5 | 升级 + board | 唤醒达 `max_wakes` → `escalations.jsonl` +1 行、原因 `max_wakes`；`probe=needs_attention` → 原因 `needs_attention`；`board` 输出含 `esc=N`（无升级的单不显示该字段） |
| E6 | drift 不推送 | drift hold 零投递、零升级；`wakeup.jsonl` 有且仅有 `skipped/drift` 记录 |
| E7 | 回归 | DS-DEV-316 的 41 项 adapters 用例 + 显式套件全绿；`git diff` 核心六文件 + `proto/` + `adapters/` 为空；`orchestrator.py` diff 仅 `cmd_board`；平台专名/绝对路径 grep 零命中 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为 |
|---|---|---|
| R1 | hold 文件缺单号 / 类型行非法 / 空文件 | 跳过该 hold + 留痕；其他 hold 照常处理；退出码 0 |
| R2 | 适配器链全部失败（含抛异常被基类转结果） | 无异常上抛、无状态变更、退出码 0、failure 记录落盘 |
| R3 | 构造「写 `tasks/`、`state/hold/`、`DONE_*`」的调用尝试 | 代码路径不存在；用 `test_done_guard` 复跑证明 DONE 代写被 `safeio` 拒绝 |
| R4 | 同一窗口内重复运行 5 次 | 只投递 1 次（幂等），`wakeup.jsonl` 不出现重复成功行 |
| R5 | `agents.yaml` 缺失 / 损坏 / 变量未注入 | `load_chain` 降级到 `fs_queue`（或返回告警），wakeup 不崩、退出码 0 |

**判定**：E1–E7 + R1–R5 全过才算交付；任一未验 = 交付不完整。

---

## §四 结论分档

- **PASS**：E1–E7 + R1–R5 全过，附真实夹具 before/after 证据；
- **PASS_WITH_CAVEAT**：功能全过但有非阻断项（逐条登记，不得写纯 PASS）；
- **FAIL**：任一门槛未过。

---

## §五 执行约束

1. **独立 worktree**：基线 `HEAD = c0b5b8d`（PM-1358 流转索引重跑）；交付 patch 仅含本单改动。
2. **平台无关**：`wakeup.py` 内不得出现任何平台专名与绝对路径（平台差异全部在适配器与 yaml）。
3. **不变量 2/3/4**（设计 §4.1）：投递只含「单号 + 任务单路径 + 当前阶段」；不注入提示词与判据正文；适配器异常不得阻塞；推送面缺失时退出码仍为 0。
4. **数据面只读**：wakeup 不得写 `tasks/`、`state/hold/`、`DONE_*`、台账、索引、流水。
5. **时钟可注入**：退避/升级测试不得依赖真实 `sleep`（总测试时长 < 10s）。
6. **不采信自述**：交付件须附真实命令与输出，并写清「覆盖了什么、没覆盖什么」。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md`（首行 `# 交付：DS-DEV-317`，含影响面回执 + 三必答 + `## Evidence Matrix` 七列表头 + R7 返工注记位）；
2. `虚拟团队/流转/DS-DEV-317.patch`（写明基线 commit / branch / worktree）；
3. 取证件目录 `data/dsdev317/`（夹具 hold 样例、wakeup.jsonl / escalations.jsonl 前后副本、命令输出、MD5；`data/` 不进 git）；
4. 交付前逐文件 `wc -c data/dsdev317/*` 自检，0 字节 = 未取证。

---

## §七 零越权边界

- 不碰 `虚拟团队/纲领/`、台账、真实索引/流水、策略线表；
- 不改适配器实现、不改 `config/agents.yaml`、不改 `orchestrator.py` 除 `cmd_board` 外的任何函数；
- 不 commit / 不 push / 不 `git add .` / 不 `git add -A`；
- 不写 `复核报告-*`（R11 唯一产出者是测试/质量）；
- 不修改本派单文件。

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-296）→ 结案评审（预取 PM-1360）→ 入库`。

---

## §九 依据

1. `虚拟团队/任务全自动流转闭环的设计方案.md` v1.1 §4.6（唤醒与升级流程）、§4.7（降级语义）、§4.1（五不变量）；
2. 台账 PM-1351（范围裁定：只实现 §4.6，不做 orca 迁移）；
3. `纲领/01-状态与流程定义.md` §三（状态与角色对应）、`纲领/05-公共条款.md` §三 第 4 条；
4. `纲领/03-开发规范.md` §八 约束 1（平台无关）；
5. 代码事实：`orchestrator/v1/adapters/{base,null,fs_queue,loader}.py` + `config/agents.yaml`（DS-DEV-316 已入库，`load_chain`/`load_wakeup` 可直接用）；`wakeup.py` 尚不存在。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM） |
| 判定依据 | `DS-DEV-*` 系统线代码单；交付物为 `orchestrator/v1/` 代码 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1359（本单派单回合） |
| 预取结案编号 | **PM-1360**（原预取 PM-1352 已过期，按只增不复用重算） |
| 编号重算注记 | **PM-1361 补记（粗评回合后）**：PM-1360 已被粗评 + 派 R11 回合占用，结案收口按只增不复用顺延重算为 **PM-1362**（DS-DEV-318 结案占 PM-1361）；R11 仍为 DS-QA-296 |
| 锁定时点 | 2026-12-14（2026-12-14 编号重算注记） |

### ③ 结案判据
- [ ] E1–E7 全过（含夹具前后对照）
- [ ] R1–R5 全过（含拒绝/降级证据）
- [ ] R11 DS-QA-296 独立复核 PASS
- [ ] 核心六文件 + `adapters/` + `proto/` 零改动；`orchestrator.py` 仅 `cmd_board` 变更
- [ ] 交付件 + patch + 取证件同批导出 `虚拟团队/流转/`

### ④ 交付物文件边界（结案 commit 只 add 下列文件，禁 `add .` / `add -A`）
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `orchestrator/v1/wakeup.py` | 新增 |
| 2 | `orchestrator/v1/tests/test_wakeup.py` | 新增 |
| 3 | `orchestrator/v1/orchestrator.py` | 修改（仅 `cmd_board`） |
| 4 | `虚拟团队/流转/派单-DS-DEV-317-自流转适配层M3唤醒器-开发.md` | 新增 |
| 5 | `虚拟团队/流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md` | 新增 |
| 6 | `虚拟团队/流转/DS-DEV-317.patch` | 新增 |
| 7 | `虚拟团队/流转/复核报告-DS-QA-296-独立复核-DS-DEV-317-测试质量.md` | 新增 |
| 8 | `虚拟团队/05-台账.md` / `流转/00-任务闭环索引.md` / `流转/01-任务变更流水.md` | 修改（PM 回合） |
| 9 | 骨架状态文件（`tasks/*DS-DEV-317*`、`sessions/*/PENDING_DS-DEV-317.md`、`state/todo/R11_DS-DEV-317.md` 等） | 新增/移动 |

---

> **提示词见会话正文**（按 `纲领/05` §一，任务单文件不重复提示词正文）。
