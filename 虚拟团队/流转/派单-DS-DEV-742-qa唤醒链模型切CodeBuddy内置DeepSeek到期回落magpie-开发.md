```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: "codebuddy-cli"
  workspace_paths: ["orchestrator/v1/adapters/", "orchestrator/v1/config/agents.yaml", "scripts/queue_monitor.py", "orchestrator/v1/tests/"]
  parallel_ok: true
```

> ⛔ **【作废·PM-1803】** 用户 2026-12-31 指令：开发环境六件由外部顾问准星承接、相关票作废，不走 PM 派单。**本派单文件仅留档，禁止任何会话/角色据此认领、施工、验收或重出票。**


# 派单：DS-DEV-742 · qa 唤醒链模型切 CodeBuddy 内置 DeepSeek（到期自动回落 magpie never-stuck） · 开发

> **单号** DS-DEV-742｜**索引** #775｜**派单回合** PM-1798（2026-12-31）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**（另派 DS-QA-381，预取号 #776）
> **施工基线** `master@bf7dfef3`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-742`
> **model_tier**：`standard`
> **来源**：用户 2026-12-31 指令「qa 唤醒链模型改 CodeBuddy 内置 DeepSeek，免费期到 1 月 15 日，到期切回 magpie never-stuck；dev/de 不动，走 magpie 主力组（已调整为 Kaggle/LongCat/词元所/魔搭优先）」
> **红线段**：系统线（dev 执行、qa 复核、PM 结案）；不占策略线 de 通道，不碰策略线在办 `SL-DEV-069` / `SL-DE-155`。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 索引同主题在办 | `grep -n "唤醒链模型\|DeepSeek" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单（DS-DEV-741/#773、DS-QA-380/#774 均已结案） | PM / PM-1798 |
| 编号占用 | 索引系统线最大 #774；`grep -rn "DS-DEV-742\|DS-QA-381" 虚拟团队/` | 未占用（本单占 #775，R11 预取 DS-QA-381/#776） | PM / PM-1798 |
| 台账水位 | 台账末回合 PM-1797（含补记） | 本回合取 PM-1798 | PM / PM-1798 |
| 白名单 | `grep -n DS-DEV-742 虚拟团队/白名单.md` | 不在白名单（常规单） | PM / PM-1798 |
| 现状核实 | `codebuddy --help` 支持模型列表 | 内置 DeepSeek：`deepseek-v4.1-flash`（免费档）/ `deepseek-v4.1-flash-paid`（付费档）/ `deepseek-v4-pro`；本次用 **`deepseek-v4.1-flash`**（非 `-paid`） | PM / PM-1798 |

## §一 任务目标

把 **qa 唤醒链的 CodeBuddy 模型选择**从代码硬编码 `custom-local:never-stuck` 改为**配置化 + 到期自动回落**：

1. **当前档（至 2027-01-15 当日止，Asia/Shanghai）**：qa 的 CodeBuddy 唤醒（两条路径都必须一致）使用 CodeBuddy **内置 DeepSeek** 模型 `deepseek-v4.1-flash`（免费期）。
2. **到期自动回落（自 2027-01-16 00:00:00 +08:00 起）**：同一唤醒链无需改代码/改配置/重启即自动切回 magpie 主力组 `custom-local:never-stuck`（延续原有 cost 0 口径）。
3. **单一来源**：模型选择逻辑只维护一处（配置在 `orchestrator/v1/config/agents.yaml` qa 链首 `codebuddy_oneshot` 条目的字段 + 一个共享解析函数），**adapter 与 queue_monitor 两条路径共用同一实现/同一配置**，不得各写一份硬编码、不得出现两处不一致。
4. **dev/de 与其余角色绝不改**：`dev`、`de`、`pm`、`ar`、`guardian`、`supervisor` 的适配器链与模型配置保持原样（`dev/de` 仍走 zcode 链 / magpie 主力组 `group/never-stuck`，该组优先级已由用户在平台侧调整，本单不动）；`agents.yaml` 的 `dev`/`de` 块 diff 必须为空。
5. **现状硬编码位置（已核实，须全部纳入改动面）**：
   - `orchestrator/v1/adapters/codebuddy_oneshot.py`（`_spawn` 第 281 行附近 `argv = base + [..., "-y", "--model", "custom-local:never-stuck", ...]`）；
   - `scripts/queue_monitor.py`（`_codebuddy_spawn` 第 270 行附近 `argv = ["setsid", "-f", "timeout", str(timeout_s), cbin, "-p", content, "-y", "--model", "custom-local:never-stuck", "--session-id", sid]`，qa 轮询投递实际走这里）；
   - 配置项需经 `orchestrator/v1/adapters/loader.py` 透传到 adapter（现 `_make` 只透传 `session`/`binary`，需扩展且不得破坏既有适配器/测试）。
6. **配置键建议（语义须按此，键名可按实现微调但交付件须写明）**：qa 链首条目增加
   `model: "deepseek-v4.1-flash"`、`model_until: "2027-01-15"`（含当日，按 Asia/Shanghai 自然日）、`model_after: "custom-local:never-stuck"`；解析函数接受可注入的 `now` 以便单测边界（`2027-01-15T23:59:59+08:00` → `deepseek-v4.1-flash`；`2027-01-16T00:00:00+08:00` → `custom-local:never-stuck`）。
7. **缺配置/非法配置 fail-safe**：配置缺失、yaml 损坏或字段非法时**不得抛异常中断唤醒**，回落 `custom-local:never-stuck`（与既有行为一致）并留可读告警/日志。
8. **文档与既有硬编码断言同步**：`codebuddy_oneshot.py` docstring、`agents.yaml` 注释、`queue_monitor.py` docstring 中「命令固定 `--model custom-local:never-stuck`」等旧口径须更新为新口径；`orchestrator/v1/tests/test_codebuddy_oneshot.py`、`test_codebuddy_poll_channel.py` 中硬编码断言须更新，并新增到期切换/回落边界测试。

## §二 取件指纹（施工件，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `orchestrator/v1/adapters/codebuddy_oneshot.py` | 18734 | 1798556850 | `b6abbb559275e5f53fe348f2bf95ac02` |
| `orchestrator/v1/adapters/loader.py` | 16940 | 1797413306 | `ad9fa8ed259be755d32bb0c9d97b1218` |
| `orchestrator/v1/config/agents.yaml` | 5948 | 1798530837 | `8de721afc7b81c0f672368abf164607f` |
| `scripts/queue_monitor.py` | 92444 | 1798693683 | `aca20aeaf9be5b9eaa8476b443660d7a` |
| `orchestrator/v1/tests/test_codebuddy_oneshot.py` | 12349 | 1798534819 | `75e7ad3c440f2d0ab9e8b69331331c84` |
| `orchestrator/v1/tests/test_codebuddy_poll_channel.py` | 10774 | 1798546388 | `966b8128cd43a5db305665dfab5481be` |

> 以上 6 件均为**待改/同步改**件（前 4 件实现，后 2 件既有断言同步 + 新增测试可放新文件 `orchestrator/v1/tests/test_qa_wakeup_model.py` 或并入现文件）。基线 `master@bf7dfef3`（派单时 HEAD）。新增文件不进本表，交付时在交付件实算指纹列出。

## §三 实现约束

- 只改：`orchestrator/v1/adapters/codebuddy_oneshot.py`、`orchestrator/v1/adapters/loader.py`、`orchestrator/v1/config/agents.yaml`（仅 qa 块 + 相应注释）、`scripts/queue_monitor.py`（仅 `_codebuddy_spawn` 模型选择与注释/必要读取逻辑）、`orchestrator/v1/tests/test_codebuddy_oneshot.py`、`orchestrator/v1/tests/test_codebuddy_poll_channel.py`；可新增：`orchestrator/v1/wakeup_model.py`（共享解析函数，或等价命名）+ 新增/扩充测试文件。
- **禁改**：`agents.yaml` 的 `dev`/`de`/`pm`/`ar`/`guardian`/`supervisor` 块；`orchestrator/v1/adapters/zcode_*.py`、`orca_cli.py`、`fs_queue.py`；`scripts/model_health.py`、`config/model_health.yaml`、`config/parallel_dispatch.yaml`、`scripts/conflict_check.py`、`scripts/queue_ticket.py`、`orchestrator/v1/orchestrator.py`、`data/`、`纲领/`、台账/索引/流水。
- 不新增第三方依赖；不改 cron/定时器注册；不改 `--session-id` 生成规则、不改指针消息内容、不改一次性通道的 detached spawn/墙钟护栏/完成判据（只换 `--model` 取值与来源）。
- 不在仓库内写入任何模型密钥/token（不变量 5）。
- 不改 `writes_tables`、不改票格式/claimant 机制。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 取件指纹 6/6 与 §二 逐行一致；改动面仅 §三 所列（新增件实算指纹列出）；patch 对基线 `git apply --check` rc=0 |
| C2 | qa 两条 CodeBuddy 路径（adapter `_spawn` 与 `queue_monitor._codebuddy_spawn`）在当前（≤2027-01-15 +08:00）均传入 `--model deepseek-v4.1-flash`；源码内无残留硬编码 `--model custom-local:never-stuck`（除 fallback 配置值/注释外） |
| C3 | 到期自动回落：`2027-01-16T00:00:00+08:00` 起两条路径均传 `--model custom-local:never-stuck`；边界测试覆盖 `2027-01-15T23:59:59+08:00`（仍是 deepseek）与 `2027-01-16T00:00:00+08:00`（已回落），无需改代码/重启 |
| C4 | 单一来源：模型/截止日/回落值来自 `agents.yaml` qa 链首条目，解析逻辑仅一处，adapter 与 queue_monitor 共用；无两处各自硬编码 |
| C5 | dev/de 等其余角色零变化：`agents.yaml` 的 `dev`/`de`/`pm`/`ar`/`guardian`/`supervisor` 块 diff 为空；`dev/de` 仍走原 zcode 链与 `group/never-stuck`；launcher 测试（`test_adapters.py`/`test_zcode_adapters.py`/`test_done_stage_352.py` 等）通过 |
| C6 | fail-safe：缺配置/配置非法（如 `model` 非字符串、`model_until` 解析失败）时回落 `custom-local:never-stuck` 且有可读告警，不抛异常、不中断唤醒；单测覆盖 |
| C7 | 回滚口径：把 qa 条目 `model` 改回/删去配置即回 `custom-local:never-stuck`（零代码改动）；交付件写明回滚步骤 |
| C8 | 文档/注释同步：adapter docstring、`agents.yaml` 注释、`queue_monitor.py` docstring 与代码行为一致；既有硬编码断言测试同步更新且不删测/不 skip |
| C9 | 全量回归：`.venv/bin/python -m pytest orchestrator/v1/tests/ -q` 实跑（记录 failed/passed；与基线对照说明差异是否环境既有）；新增/更新单测逐项列出实跑输出 |

## §五 反例门槛（必填，≥3）

| 编号 | 反例 | 预期 |
|---|---|---|
| R1 | 改到 `dev`/`de` 及其他角色链或模型 | 越界 → R11 打回，不得结案 |
| R2 | 期限内（2027-01-15 及之前）返回 `custom-local:never-stuck`，或到期后仍返回 `deepseek-v4.1-flash` | 失败，必须按日期正确切换 |
| R3 | adapter 与 queue_monitor 两条路径模型不一致（如只改一处） | 失败，必须单一来源、两条一致 |
| R4 | 缺配置/yaml 损坏时抛异常或硬失败中断唤醒 | 失败，必须 fail-safe 回落 `custom-local:never-stuck` |
| R5 | 模型切换污染策略线/触 `data/`、`纲领/`、台账/索引、写入密钥 | 越界 → 打回 |
| R6 | 只改实现未同步既有硬编码断言测试 / 删测 / skip 绕过 | 打回，单测须更新并新增边界测试 |

## §六 交付物与取证

- 交付件 `交付-DS-DEV-742-qa唤醒链模型切CodeBuddy内置DeepSeek到期回落magpie-开发.md`（首行 `# 交付：DS-DEV-742`、三必答、`## Evidence Matrix` 字面标题七列、E1–E5+ 齐全）。
- 正向非空 patch（对基线）、`DONE_DS-DEV-742.md`（只由 `queue_ticket.py seal` 生成，禁预写）、outbox 证据目录（新增/更新单测输出、全量回归输出、边界时间点选型实测日志或单测证据、adapter 与 queue_monitor 两条路径 `--model` 实算证据、回滚验证）。
- 单测实跑：新测试文件 + `test_codebuddy_oneshot.py` + `test_codebuddy_poll_channel.py` + 全量 `orchestrator/v1/tests/`。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审；开发只交付。
- 不改 `dev/de` 及策略线任何文件；不改 `data/`、`纲领/`、台账/索引/流水。
- 不自行扩围（本单只动 qa 通道模型与两种路径）；不自行改 cron；不提交（PM 点名提交）。

## §八 后续流程

受理（PM）→ 粗评（PM）→ R11 独立复核 DS-QA-381（预取 #776）→ 结案评审（PM）→ 结案。

## §九 依据

- 用户 2026-12-31 指令：qa 唤醒链模型改 CodeBuddy 内置 DeepSeek，免费期到 1 月 15 日，到期切回 magpie never-stuck；dev/de 不动（magpie 主力组已调整为 Kaggle/LongCat/词元所/魔搭优先）。
- 现状代码事实：`codebuddy_oneshot.py:281`、`queue_monitor.py:270` 硬编码 `--model custom-local:never-stuck`；`codebuddy --help` 支持模型含 `deepseek-v4.1-flash`（内置免费档，非 `-paid`）。
- 前置单：DS-DEV-727（CodeBuddy 唤醒通道 qa 灰度，#744，已结案）、DS-DEV-733（CodeBuddy 三件套修复，已结案）。

## §十 Git 结案提交锁定

- 归属线：系统线（结案人=PM；结案回合以结案时水位为准，预取 PM-1799 区间）。
- 交付物文件边界：`orchestrator/v1/adapters/codebuddy_oneshot.py`、`orchestrator/v1/adapters/loader.py`、`orchestrator/v1/config/agents.yaml`、`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_codebuddy_oneshot.py`、`orchestrator/v1/tests/test_codebuddy_poll_channel.py`（+ 新增共享解析模块与新测试文件），及本单流转件（交付件/派单/粗评/复核报告/patch）。
- 开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2026-12-31 · PM-1798 · DS-DEV-742*
