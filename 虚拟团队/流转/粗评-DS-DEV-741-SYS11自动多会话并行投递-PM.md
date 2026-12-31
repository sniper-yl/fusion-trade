# 粗评：DS-DEV-741 · SYS-11 自动多会话并行投递 · attempt 1

> **单号** DS-DEV-741（#773，系统线）｜**粗评回合** PM-1795（2026-12-31）｜**角色** PM（系统线）
> **复核对象**：outbox `DS-DEV-741.1`（交付件 `交付-DS-DEV-741-SYS11自动多会话并行投递-开发.md`、patch `patch-DS-DEV-741-SYS11.patch`、sources、logs、repro）
> **粗评结论**：**PASS（转 R11 DS-QA-380）**

## 一、受理检查（已过，`sign accept`）

交付件首行 `# 交付：DS-DEV-741`、三必答齐全、无占位残留；取件指纹 4/4 一致（queue_monitor.py `f111f984…`、model_health.py `194b697a…`、config/model_health.yaml `0a78a61d…`、conflict_check.py `ff9e986d…`）。
`patch-DS-DEV-741-SYS11.patch` 仅含 3 件：修改 `scripts/queue_monitor.py`、新增 `config/parallel_dispatch.yaml`、新增 `orchestrator/v1/tests/test_sys11_parallel_dispatch.py`；对当前 HEAD `git apply --check` **rc=0**。

## 二、PM 亲跑复核（隔离 worktree `.worktrees/PM-1795-741-verify`，不采信自述）

| 项 | 命令 | 结果 |
|---|---|---|
| 1 | `git apply patch` 到隔离 worktree | rc=0，改动面仅 §一 3 件 |
| 2 | `pytest orchestrator/v1/tests/test_sys11_parallel_dispatch.py -q` | **25 passed** |
| 3 | 复跑 `repro_sys11.py`（沙箱回放） | E1 同角色 2 条不同票并行 polled；E2 写-写冲突串行 1 条；E3 上限=2 第 3 张 `skipped.limit`；E4 熔断 open 投递 **0**（`skipped.circuit`）；E5 灰度关 1 条（`gray_off`）；E6 half_open 只 1 条探活 |
| 4 | 隔离 worktree 全量 `pytest orchestrator/v1/tests/ -q` | 4 failed / 889 passed / 3 skipped / 111 subtests |
| 5 | 同 worktree `git stash -u` 回基线与 patch 前复跑同 2 个测试文件 | **同样 4 failed**（`test_a4_agents_yaml_chain_heads` 1 + `test_g4_fingerprint_check` 3）→ **非本单引入**（worktree 内缺 gitignore 的 outbox 等环境性） |
| 6 | 主仓（无本单 patch）同 2 文件 | 21 passed（与项 5 对照，证失败为 worktree 环境态非回归） |

## 三、粗评意见（对照派单 §四 C1–C9 / §五 R1–R6）

- **C1 通过**：指纹 4/4，改动面 3 件，禁改面（model_health.py / model_health.yaml / conflict_check.py / queue_ticket.py / orchestrator.py / data/ / 纲领 / 台账 / 索引）零改动。
- **C2 通过**：`config/parallel_dispatch.yaml` 给 `de 2 / dev 2 / qa 2 / ar 1 / pm 0 / guardian 0 / supervisor 0`，另有 `_role_parallel_limit` 对 `pm/guardian/supervisor` 硬编码恒 0（`PARALLEL_NO_MULTI_ROLES`）。
- **C3 通过**：`_tickets_conflict` 调 SYS-10 `conflict_check.pair_conflict`，缺/非法块 fail-closed 不并行；回放 E2 写-写冲突串行。
- **C4 通过**：沿用 `apply_circuit`，open 可投数 0、half_open 只 1 条探活（E4/E6）。
- **C5 通过**：`enabled: false` 默认关、`gray_roles: [qa]`；回放 E5 灰度关与基线一致（只投 1 条 `gray_off`）。
- **C6 通过**：并行分支按 `poll|role|tid|attempt` 逐票冷却；单飞路径 `poll_claimed_busy`/`poll_single_flight` 判据保留。
- **C7 通过**：`poll_parallel` 日志含 role/claimed_live/limit/new_opened/inbox_count/skipped（limit/conflict/cooldown/gray_off/circuit）。
- **C8 通过**：未改 `queue_ticket.py`；单测 `test_r5_concurrent_claim_single_winner`（4 线程并发认领仅 1 成功）通过。
- **C9 通过**：沙箱回放 E1–E6 齐全（见 §二 项 3）。
- **反例 R1–R6**：R1 灰度关零变化（E5）、R2 上限第 3 张不投（E3）、R3 冲突不并行（E2）、R4 熔断 0 投递（E4）、R5 并发认领单 claimant（单测）、R6 禁改面零改动 → 均未触发。

## 四、R11 关注项（给 DS-QA-380）

1. 复核沙箱回放须**独立重跑**（不接受只读 Code 结论）。
2. 重点核 `enabled: false` 默认关时与基线的行为等价性、以及 `gray_roles` 仅 `qa` 的灰度边界（扩围须用户/PM 批准，本单不得自行扩）。
3. 复核 `_tickets_conflict` 的 fail-closed 路径（缺 conflict 块 / 模块不可用）。

*PM 粗评 · 2026-12-31 · PM-1795 · DS-DEV-741*
