```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/ticket_bridge.py", "scripts/queue_ticket.py", "orchestrator/v1/tests/test_dev362_auto_issue.py"]
  parallel_ok: false
```

> ⛔ **【作废·PM-1803】** 用户 2026-12-31 指令：开发环境六件由外部顾问准星承接、相关票作废，不走 PM 派单。**本派单文件仅留档，禁止任何会话/角色据此认领、施工、验收或重出票。**


# 派单：DS-DEV-743 · 骨架出票链两处缺口修补（打回不出新票 + 返工票 G-4 误拒） · 开发

> **单号** DS-DEV-743｜**索引** #777（#776 已为 DS-DEV-742 的 R11 预取号 DS-QA-381 保留）｜**派单回合** PM-1800（2026-12-31）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**（另派 DS-QA-382，预取号 #778）
> **施工基线** `master@68b4fc3c`（派单时 HEAD；工作区有 069/742 在途改动属正常，worktree 从该 commit 起）｜**施工 worktree** `.worktrees/DS-DEV-743`
> **model_tier**：`standard`
> **来源**：守门人跨线知会 SL-485 报告的骨架缺口（`ticket_bridge.current_attempt` 把 outbox 同阶段已交货票当当前轮次 → 打回后不自动出票；手工出 `SL-DE-155.4` 又须 `--skip-fingerprint` 因 G-4 基线被本单自身改动推漂移）+ PM 只读代码核实确认两处属实
> **红线段**：系统线（dev 执行、qa 复核、PM 结案）；不碰策略线票/卡/文件（`SL-DE-155` 手工票保留原样，不追溯改盘）。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 代码事实 ① | 读 `orchestrator/v1/ticket_bridge.py` `current_attempt` L139–149 + `_entries` L120–135 + `ensure_ticket` L158–174 | **属实**：`current_attempt` 对 `outbox` 同阶段票直接 `return a`（outbox 的 stage 取自 `DONE_<tid>.md`）；`ensure_ticket` 见 `ticket_zone_state` 非空即返回 `status:"exists"` → 同阶段已入 outbox 的 attempt 永不再出新票 | PM / PM-1800 |
| 代码事实 ② | 读 `scripts/queue_ticket.py` `cmd_issue` L944–975（`_fingerprint_gate`）与 `ticket_bridge.ensure_ticket` | **属实**：手工 `issue` 走 `_fingerprint_gate`（attempt≥2 本单允许改动文件已被前轮改动 → G-4 不符，只能 `--skip-fingerprint`）；而 bridge `ensure_ticket` 直接 `atomic_create_ticket` 不经 `_fingerprint_gate` → 自动出票与手工出票口径不一致 | PM / PM-1800 |
| 索引/编号 | 索引系统线最大 #775（#776 备注为预取 DS-QA-381）；`grep DS-DEV-743/DS-QA-382/#777/#778` | 均未占用；本单占 #777，R11 预取 #778 | PM / PM-1800 |
| 台账水位 | 台账末回合 PM-1799（含补记） | 本回合取 PM-1800 | PM / PM-1800 |
| 白名单 | `grep -n DS-DEV-743 虚拟团队/白名单.md` | 不在白名单 | PM / PM-1800 |

## §一 任务目标（两处都要修，且首轮 G-4 与在跑票保护不得弱化）

### A. 打回/重入执行阶段后，骨架必须自动出「下一轮次」票

现状：`reconcile()`（L258）取 `attempt = current_attempt(queue_root, tid, stage)`，当上一轮同阶段票已 seal 落在 `outbox/` 后，`current_attempt` 复用该旧 `attempt`，`ensure_ticket` 因 `(tid, attempt)` 已在任一区而返回 `exists` → **不出新票**；`void_stale` 又只清 `inbox`，结果卡片回到执行阶段（粗评 fail / 受理打回 / close 失败打回等）后**一张票都没有**，只能人工 `queue_ticket.py issue --attempt N`。

修复语义要求（实现细节由开发设计，行为须满足）：
1. **在跑/未领票幂等不变**：`inbox` / `claimed` / `pm_inbox` 中已有同阶段票时，仍是当前轮次 → 复用该 `attempt`、不重发、不抢 `claimed` 有效租约、不产生重复票（连跑两次 `advance` 幂等）。
2. **仅落在 `outbox`（或 `bad`/`_state/void`）的同阶段旧轮次，且当前卡片处于执行阶段、`done_landed=False`、`eligibility` 判定可出票时**：视为「上一轮已终结」→ 新 `attempt` = 票盘该区及所有区既有最大 attempt **+ 1** → `ensure_ticket` 原子写新票到 `inbox`。
3. **不得误发新票的场景**：① `done_landed=True`（DONE 已落盘待收）或 `collect` 已判 accepted；② 卡片不在该执行阶段（`task.state != stage`）或已进 `pm-review`/`test-review`/`done`；③ 存在阻塞 hold（非 `await_done`）；④ 离态清票（`off_state`）路径仍作废 inbox 残留票且不新出。
4. 作废与审计：`void_stale` 保留新 `(stage, attempt)`、作废其余 inbox 旧票到 `_state/void/`，`outbox`/`claimed`/`bad` 目录文件**绝不挪动或删除**。

### B. 返工轮次手工 `issue` 的 G-4 机核口径与自动出票一致

现状：`queue_ticket.py issue --attempt 2` 调 `_fingerprint_gate`，把派单 §二 **首轮基线**的 size/MD5 与当前工作区比对；而本单前一轮合法改过的文件必然偏离首轮基线（如 `config/daily_chain.yaml`、`scripts/queue_monitor.py` 等允许修改文件），导致返工票**必被 G-4 硬拒**，只能 `--skip-fingerprint`；但自动出票（bridge `ensure_ticket`）根本不走 `_fingerprint_gate`，两者口径不一致。

修复要求：
1. **首轮（attempt=1）严格 G-4 不变**：尺寸/MD5 不符仍拒绝 `issue`，报错提示不变。
2. **返工轮次（attempt≥2）且存在更早历史轮次依据（如 `outbox`/`claimed`/`bad`/`_state/void` 已有 `<tid>.1..` 票或回执）时**：不硬拒「本单允许修改文件相对首轮基线漂移」，改为：派单 §二 登记的**所有文件必须存在（MISSING 仍硬拒）** + 逐项实算当前 size/MD5，把相对首轮基线的**漂移明细（路径 + 原 MD5/新 MD5）写入出票日志（`log_line` 字段）与 stdout 摘要**，票上保留可追溯记录；不允许用「跳过全部校验」实现（漂移明细必须实算、不得为空跑）。
3. **`attempt≥2` 但无任何历史轮次依据**（凭空给未开过首轮的单直接开 attempt 2）：按首轮口径严核 G-4（防绕过首轮指纹闸）。
4. **自动出票与手工出票一致**：bridge `ensure_ticket` 对返工轮次同样记录漂移摘要（或复用同一校验函数），不得一处有一处的没有；`--skip-fingerprint` 参数保留但不再是返工出票的必经手段，使用它仍须留痕理由（stdout/日志已含 `SKIP` 字样即可）。
5. `queue_ticket.py` 票面必填字段、`make_ticket_fm` 既有键、`claim`/`seal` 逻辑与 claimant 唯一机制**不改**（新增票面可选字段非必要不做；优先用日志与 stdout 留痕）。

## §二 取件指纹（施工件，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `orchestrator/v1/ticket_bridge.py` | 12665 | 1798212224 | `e54fe3a65f62b8a07732ee766215be36` |
| `scripts/queue_ticket.py` | 64347 | 1798610974 | `4b59dc0760ea6846debd4ed115495669` |
| `orchestrator/v1/tests/test_dev362_auto_issue.py` | 16228 | 1798212224 | `bb93fef8c038c23480043ab44306bb1b` |
| `scripts/fingerprint_check.py`（只读调用，不改） | 8527 | 1798501545 | `131acaad791f853f9c915889c9f32395` |

> 前 3 件为待改/同步改件；`fingerprint_check.py` 只读复用（若确需改，停手报 PM 说明理由并经确认，不得擅自扩面）。新增测试文件（如 `orchestrator/v1/tests/test_ticket_rework_issue.py`）不进本表，交付件实算指纹列出。

## §三 实现约束

- 只改：`orchestrator/v1/ticket_bridge.py`、`scripts/queue_ticket.py`、`orchestrator/v1/tests/test_dev362_auto_issue.py`（必要时同步既有断言，不删测不 skip）；可新增测试文件 `orchestrator/v1/tests/test_ticket_rework_issue.py`。
- **禁改**：`scripts/fingerprint_check.py`、`orchestrator/v1/orchestrator.py`（除非实现确需且经 PM 书面确认——本单默认不改）、`orchestrator/v1/queue_ticket*`（不存在，指 `scripts/` 下的票桥以外文件）、`config/parallel_dispatch.yaml`、`scripts/queue_monitor.py`、`scripts/conflict_check.py`、`data/`、`纲领/`、台账/索引/流水、**生产 `_queue/` 票盘（测试全部用 `/tmp` 沙箱 Queue）**。
- 不得在测试中触碰真实 `虚拟团队/流转/_queue/`（沙箱 `Queue(Path(tmp))` 隔离，禁对生产票写/移/删）。
- 不新增第三方依赖；不动 `--skip-fingerprint` CLI 参数签名；不改票 frontmatter 既有必填键名/语义。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 取件指纹：待改 3 件 + 只读件与 §二 一致（或说明 worktree 基线状态）；改动面仅 §三 所列；patch 对基线 `git apply --check` rc=0 |
| C2 | 缺口 A 主路径实测：沙箱模拟「attempt 1 出票→认领→seal 入 outbox（DONE stage=本阶段）→ advance 收 DONE 到 pm-review → 打回（review fail / close fail）回执行阶段」后跑 `reconcile`/`advance`，**自动在 `inbox` 生成 `attempt=2` 票**，不再 no-op；卡片保持原执行阶段不被误推 |
| C3 | 幂等与在跑保护：attempt 2 已在 inbox（未认领）时连续 3 次 `reconcile`/`advance` → **不**出 attempt 3；attempt 2 在 claimed（有效租约）时 → 不抢、不重复出票；只有一条有效当前轮次票 |
| C4 | 不误发场景：`done_landed=True`、卡片在 `pm-review`/`done`、阻塞 hold（如 `drift`）在场、派单指针缺失 → 均不出新票（且离态清票按原规则作废 inbox 票） |
| C5 | 缺口 B 主路径实测：某文件在派单 §二 登记后被前轮修改（MD5 变化）但存在 → `queue_ticket.py issue --attempt 2`（不带 `--skip-fingerprint`）**rc=0 成功出票**，stdout 与 `log_line` 出票记录均含**具体漂移明细**（文件名 + 原/新 MD5）；同一文件 **MISSING** → 仍硬拒（rc≠0） |
| C6 | 首轮与防伪：attempt=1 且 MD5 不符 → `issue` 仍硬拒 rc≠0；无历史轮次依据直接 `issue --attempt 3` → 按首轮严核、MD5 不符硬拒；`--skip-fingerprint` 兼容可用 |
| C7 | 一致性：bridge `ensure_ticket` 自动出的返工票与手工 `issue` 在 G-4 口径上同标准（不因 bridge 绕过校验而产生不一致语义；留痕信息一致或等价） |
| C8 | 回归与生产零污染：`test_dev362_auto_issue.py` + 新测试全过；全量 `.venv/bin/python -m pytest orchestrator/v1/tests/ -q` 输出与基线对比说明；全程生产 `_queue/` 未被测试写入（git status/目录清单前后核对） |

## §五 反例门槛（必填，≥3）

| 编号 | 反例 | 预期 |
|---|---|---|
| R1 | attempt 1 在 `inbox`/`claimed` 在跑，连续触发 `reconcile` | 不重复出 attempt 2，不抢 claimed |
| R2 | `done_landed=True` 或卡片在 `pm-review`，调用 `reconcile` | 不出新票、不丢卡、不伪造推进 |
| R3 | 返工票绕过缺失检查：`issue --attempt 2` 时派单登记的文件已被删掉 | 必须硬拒（MISSING 不可豁免） |
| R4 | 直接 `issue --attempt 5` 开一张无历史轮次的新单并声称 MD5 漂移豁免 | 必须按首轮严核拒绝 |
| R5 | 测试或实现改动删除/移动生产 `_queue/outbox` 或 `claimed` 文件、`make_ticket_fm` 改键名 | 越界 → 打回 |
| R6 | 改动触及 §三 禁改面（`orchestrator.py`、`fingerprint_check.py`、`queue_monitor.py` 等）未经 PM 确认 | 打回，不得结案 |

## §六 交付物与取证

- 交付件 `交付-DS-DEV-743-骨架出票链两处缺口修补-开发.md`（首行 `# 交付：DS-DEV-743`、三必答、`## Evidence Matrix` 字面标题七列、E1–E5+ 齐全，数据口径声明如实反映测试仅写 `/tmp` 沙箱、生产 `_queue` 零写）。
- 正向非空 patch（对基线 `68b4fc3c`）、`DONE_DS-DEV-743.md`（只由 `queue_ticket.py seal` 生成，禁预写）、outbox 证据目录（主路径复现脚本日志：打回前后 `inbox` 票号变化、连续 3 次幂等结果、手工返工 `issue` rc 与漂移日志输出、MISSING 硬拒输出、全量 pytest 结果、生产 `_queue` 零污染核对）。
- 开发在 worktree 内施工；交付件与 patch 按非 PM worktree 交接硬规则导出到 PM 主仓 `虚拟团队/流转/` 与 outbox。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审；开发只交付，不提交主仓。
- 不清理/不改动生产 `_queue/` 里 `SL-DE-155.4` 等任何现网票（手工票已发，保留原样）。
- 不改票格式必填字段、不改 claimant 机制、不改首轮 G-4 严格度。

## §八 后续流程

受理（PM）→ 粗评（PM）→ R11 独立复核 DS-QA-382（预取 #778）→ 结案评审（PM）→ 结案。

## §九 依据

- 守门人跨线知会 SL-485（2026-12-31，提交 `68b4fc3c`）：`ticket_bridge.current_attempt` 打回不出下一张票 + 手工出 `SL-DE-155.4` 被迫 `--skip-fingerprint`。
- PM 只读代码核实：`ticket_bridge.py` L139–149（outbox 在复用区）、L158–174（`ensure_ticket` 已存在即 no-op、不经 G-4）、L244–265（`reconcile` 流程）；`queue_ticket.py` L967–974（`_fingerprint_gate` 硬拒）。
- 用户已批准 dev 灰度并行与骨架治理路线（SYS-9/10/11 已落地）；dev 通道当前 dev 上限=2 已满（742.1 与 069.2 在跑），本单 `parallel_ok: false` 排队，待槽位释放自动投递，不与在跑两单冲突。

## §十 Git 结案提交锁定

- 归属线：系统线（结案人=PM；结案回合以结案时水位为准）。
- 交付物文件边界：`orchestrator/v1/ticket_bridge.py`、`scripts/queue_ticket.py`、`orchestrator/v1/tests/test_dev362_auto_issue.py`（+ 新增测试文件），及本单流转件（交付件/派单/粗评/复核报告/patch/测试证据）。
- 开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2026-12-31 · PM-1800 · DS-DEV-743*
