```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_ticket.py", "scripts/queue_monitor.py", "orchestrator/v1/tests/test_segment_checkpoint.py"]
  parallel_ok: false
```

> ⛔ **【作废·PM-1803】** 用户 2026-12-31 指令：开发环境六件由外部顾问准星承接、相关票作废，不走 PM 派单。**本派单文件仅留档，禁止任何会话/角色据此认领、施工、验收或重出票。**


# 派单：DS-DEV-738 · 长单 checkpoint 分段交付（SYS-2）· 开发

> **单号** DS-DEV-738｜**索引** #762｜**派单回合** PM-1765（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@ababf272`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-738`
> **model_tier**：`strong`（机制改造 + 读既有 seal/claim/monitor）
> **来源**：用户 2026-12-30 指令「2) SYS-2 长单 checkpoint 分段交付正式立单（派单模板加分段封章续跑规范），与 733 心跳判活衔接」；规格 `虚拟团队/流转/顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` 判据 2（「>1 小时长单完成或 checkpoint 续跑」当前**未达成**，145 靠多 attempt 硬扛结案）。
> **前置（文件冲突）**：本单要改 `scripts/queue_ticket.py` / `scripts/queue_monitor.py`，二者正被 **DS-DEV-733 attempt 2 在途改动**占用 → `parallel_ok: false`。**DS-DEV-733 结案入库后本单才可施工**（派单时点待 733 结案，届时 PM 重取 HEAD 指纹；本文件已齐备可直接用）。

## §一 任务目标与范围

让**预计墙钟 > 1 小时的单**可以「分段封章 + 续跑」而不靠「多 attempt 硬扛」或「被墙钟杀」：实现 `scripts/dispatch_template.md` **§十五**（已由 PM-1765 写入，唯一规范）的段回执与续跑指针机制，并与 DS-DEV-733 心跳判活衔接。

**范围**（只改三文件）：

1. `scripts/queue_ticket.py`：
   - **段回执** `DONE_<tid>.p<k>.md`（`segment: k/total`、`status: partial`）的**认账**：`seal`/`check_delivery` 能识别段回执（不当作最终交付 DONE），不因段回执存在而误判「已交付」；
   - **续跑指针**：`claim` 返回（或 `status` 输出）当前已封章的最大段号 `resume 指针`，供执行方从 k+1 继续、不重做已完成段；
   - **段章不清未完成段**：段封章只记该段，不把 `pending_at`/状态推进成整单完成；最终 `DONE_<tid>.md` 仍走现有完整校验。
2. `scripts/queue_monitor.py`：与 733 心跳判活**衔接**——监控在判「会话在飞 / 可续跑」时纳入段回执指针（有段回执但无最终 DONE → 续跑提示而非回收；`HEARTBEAT_TTL_S`/租约口径沿用）。
3. `orchestrator/v1/tests/test_segment_checkpoint.py`（新）：C1–C5 全覆盖 + R1–R5 反例。

**不在范围**：改 `dispatch_template.md`（PM-1765 已写 §十五，唯一源，不改）；改 `纲领/*`（分段不改状态词）；改 `data/`；改其它单文件。

## §二 前两次漏洞（历史误判 → 本单硬化）

- **判据 2 未达成**：`顾问规格-SYS9-11` L26 明示「SYS-2 未做；145 靠多 attempt 硬扛结案，不算机制达成」——本单补 §十五 机制的实现，R11 按「段回执不冒充整单完成、续跑不丢段不重做」复核。
- **误判 A（把段当整单）**：段回执若被 `check_delivery` 当 `DONE_` → 会推进/结案一个未完成单。**硬化**：段回执**永不**触发整单推进，只能作 resume 指针（C1 + R1）。
- **误判 B（续跑重做已封章段）**：续跑若拿不到 resume 指针 → 重复劳动 + 可能覆盖已封章证据。**硬化**：`claim`/`status` 必须输出 resume 指针，续跑**先读指针**（C2 + R3）。

## §三 验收门槛

### §三-A 正向门槛（必填）

- **C1（段回执认账）**：`DONE_<tid>.p<k>.md`（`segment: k/total`, `status: partial`）被 `seal` 正确识别为段回执——**不**推进整单、**不**生成整单 DONE、**不**改索引状态；最终 `DONE_<tid>.md` 仍走现有完整校验不变。
- **C2（resume 指针）**：`claim`/`status` 输出 `resume: k`（当前已封章最大段号；无段回执时 `resume: 0`）。
- **C3（段封章不丢未完成段）**：段封章只记录该段产出，不把 `pending_at`/状态推进成整单完成；同票可多次段封章、按段号递增、幂等（重封同段不重复计）。
- **C4（与 733 心跳衔接）**：监控对「有段回执、无最终 DONE」的票判续跑提示（不误回收），口径沿用现有 `HEARTBEAT_TTL_S` / `LEASE_HOURS`；给出开关/默认值（默认开或灰度，写清）。
- **C5（零回归）**：`orchestrator/v1/tests/` 与 `scripts/` 既有相关测试全绿，给出实测命令 + 通过数（至少 `test_codebuddy_wakeup_hardening.py`、`test_codebuddy_poll_channel.py`、`test_seal_patch_applied.py`、`test_dev360_fixes.py` 及新增 `test_segment_checkpoint.py`）。
- **C6（形式件）**：交付件含精确 `## Evidence Matrix`（七列，首行 `解释器` 行）+ 三必答声明 + 数据口径段；`解释器` 行写 `.venv/bin/python` 实测版本（当前 3.14.10）。

### §三-B 反例门槛（必填，≥3 条）

- **R1**：段回执 `status: partial` **不得**触发整单推进/结案/索引状态变更（造一个只有 `p1` 段回执的票 → 不得产生 `receipts/DONE_`、不得推进卡）。
- **R2**：最终 `DONE_<tid>.md` 仍必须过现有完整校验，**不得**因新增段回执分支而放宽（缺交付件/缺 patch 仍 fail-closed）。
- **R3**：续跑**不得**重做已封章段、**不得**丢段（续跑前先读 resume 指针；测试：封章 p1/p2 后 claim，resume=2、从 3 起）。
- **R4**：段封章**不得**改 `queue_ticket.py` 既有 `seal` 的 `lease`/`attempt`/`claimant` 语义（只在段维度新增，不重写原有字段）。
- **R5**：**不得**改测试断言、**不得** skip/xfail 既有用例来凑绿；**不得**把 §十五 规范文本改掉（只实现、不改规范）。

## §四 约束（禁改）

- **禁改**：`scripts/dispatch_template.md`（§十五 已定版，只读）、`虚拟团队/纲领/*`（分段不改状态词）、`data/`、其它单文件。
- **并行**：`parallel_ok: false`——必须等 DS-DEV-733 结案入库后才施工（同一 `queue_ticket.py`/`queue_monitor.py`）；提交时逐一点名本单文件，禁 `git add .` / `git add -A`。
- **缩时**：分段只为不因会话上限被杀丢工作，**不**鼓励拖长会话；与 DS-DEV-734 token 降本并行推进、不冲突。

## §五 交付物

1. `scripts/queue_ticket.py`（C1–C3）
2. `scripts/queue_monitor.py`（C4）
3. `orchestrator/v1/tests/test_segment_checkpoint.py`（C5 + R1–R5）
4. 交付件 `虚拟团队/流转/交付-DS-DEV-738-SYS2长单checkpoint分段交付-开发.md`（含 §三 每条实测输出 + resume 指针演示）
5. 导出 patch `虚拟团队/流转/patch-DS-DEV-738-SYS2长单checkpoint分段交付.patch`

## §六 验证命令（交付件须逐条给实测输出）

```bash
cd /home/super/workbuddy/fusion-trade
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_segment_checkpoint.py -q
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py orchestrator/v1/tests/test_codebuddy_poll_channel.py orchestrator/v1/tests/test_dev360_fixes.py -q
.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-738
```

## §七 取件指纹（G-4 基线；派单时 HEAD 取指纹）

| 文件 | size（B） | MD5 |
|---|---|---|
| `scripts/queue_ticket.py` | 待取（733 结案后 HEAD 版本） | 待取 |
| `scripts/queue_monitor.py` | 待取（733 结案后 HEAD 版本） | 待取 |
| `scripts/dispatch_template.md` | 20953 | `dafb929710845625dfdb9874f0a78970` |

> `queue_ticket.py`/`queue_monitor.py` 当前含 733 在途改动，**不得在派单时取工作区指纹**；733 结案入库后 PM 以 `git show HEAD:<file>` 重取并回填本表。`dispatch_template.md` §十五 已定版，只读基线。

## §八 与 733 心跳判活衔接（要点）

- DS-DEV-733 C1 的「心跳超时→提前回收租约」生效后，本单 C4 的「有段回执无最终 DONE → 续跑提示」与之叠加：心跳新鲜 → 在飞；心跳超期且租约到期 → 回收；有段回执 → `claim` 带 `resume` 指针。
- 本单**不**改 733 的心跳/租约判定语义（R4），只加段维度。

## §九 边界与验收口径（诚实标注）

- 仓库内可验证：C1–C5（pytest 实测）。
- 跨层/依赖：733 结案前本单暂缓施工（`parallel_ok: false`）；C4 的「续跑提示」在 733 C1 生效前后都须可测（以现有 `HEARTBEAT_TTL_S`/`LEASE_HOURS` 为口径，不假设 733 已上线）。
- 若你认为 §九 边界不可接受，请在粗评/复核总指出，由 PM 升级用户裁定。

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-738-SYS2长单checkpoint分段交付-开发.md` + 导出 patch |
| patch | `虚拟团队/流转/patch-DS-DEV-738-SYS2长单checkpoint分段交付.patch` |
| 基线 | `master@ababf272`（733 结案后以 HEAD 重取） |
| 提交 | 仅本单文件，逐一点名；提交信息前缀 `PM-1765`；不夹带 733 在途改动 |
