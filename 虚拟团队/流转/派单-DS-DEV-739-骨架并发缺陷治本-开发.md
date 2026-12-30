```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/orchestrator.py"]
  parallel_ok: true
```

# 派单：DS-DEV-739 · 骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）· 开发

> **单号** DS-DEV-739｜**索引** #768｜**派单回合** PM-1781（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@953a4c45`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-739`
> **model_tier**：`strong`（闸门语义改动 + 新单测）
> **来源**：策略线守门人 2026-12-30 跨线提报 `虚拟团队/流转/提报-PM-骨架并发缺陷-advance与move_task撞车重复卡-守门人.md`（SL-454，台账回合 SL-454）

## §一 任务目标与范围

**根因（一条，两种表现）**：`orchestrator/v1/orchestrator.py` 的 `advance` 与 `move_task` 之间无互斥。

- `advance` 用 `iter_tasks()`（`:91` 定义，`:435` 循环前一次读全量）把卡片读进内存，随后按内存里的 `task["state"]` 原位写回（`:447` `save_task(task, task["state"], in_place=True)`）。
- 并行会话 `move_task`（`:117`）跨态迁卡后，`advance` 仍按旧内存态写回旧状态目录 → 同单号**重复卡**；残留卡按旧态持续触发闸门 HOLD。
- **同源表现**：`advance` 每次重算 HOLD 并覆盖写 `state/hold/<tid>.md`（`:451`/`:541`/`:549` 均 `idempotent=True`），不保留既有 HOLD 类型。裁定或人工设定的 HOLD（如 `arch_escalation`）会被刷成 `drift`/`await_sign`，裁定要求的「停在该态」语义丢失。

**范围**：只动 `orchestrator/v1/orchestrator.py`；不改 `queue_ticket.py`/`queue_monitor.py`（733 已结案入库，736/738 暂缓单另派）、不改 `data/`、不改 `纲领/`。

## §二 缺陷证据（三源可核）

**实证（SL-DEV-065 / #5089，2026-12-30）**：
1. 08:20:57Z cron `advance` 把 `state/hold/SL-DEV-065.md` 的 `arch_escalation` 覆盖为 `await_sign`（当日第二次）。
2. 08:50:28Z 同轮 cron `advance` 把 `pm-review` 卡原位写回（2,956 B，无 `gk_pause` 事件）与 `inbox` 卡（3,249 B，含 `gk_pause_SL-453` 事件）并存 → 同单号重复卡。
3. `advance --only SL-DEV-065` 报「pm-review/accept 未签字 → 拒绝推进（hold=await_sign + 报警）」。
4. 16:52Z 守门人把重复卡归档 `orchestrator/v1/tasks/archive/SL-DEV-065_20261230165217_dup_pm-review_gk_pause_SL-453.json`，保留 inbox 卡；复跑 `advance --only SL-DEV-065` rc=0、无 HOLD、三读一致。

**代码事实（PM 独立复核确认）**：`iter_tasks()` 快照（`:91`）；`save_task(..., in_place=True)` 同态原位重写（`:104-114`）；`move_task` 跨态保存后删旧源（`:117-148`）；`write_hold` 幂等语义（`:164-185`）只在同 `kind` 时保留、异 `kind` 归档 `_resolved/` 后重写 → 不同严重级 HOLD 被降级覆盖。

## §三 验收标准

**正例（交付方须给出证据：命令 + 输出）**：

| # | 验收项 | 期望行为 |
|---|---|---|
| C1 | `advance` 与 `move_task` 并发 | 并发迁卡不再产生同单号重复卡；任一时刻 `tasks/*/<tid>.json` 唯一 |
| C2 | `write_hold` HOLD 合并 | 已有更严重类型（如 `arch_escalation`）时 `advance` 重算不降级覆盖；追加原因/保留原 `kind` |
| C3 | 零回归 | `orchestrator/v1/tests/` 全量通过（含既有骨架单测） |
| C4 | 形式件齐全 | 交付件 = 交付说明 + 证据矩阵七列（路径/mtime/size/MD5）+ 完整 patch + 回执 |

**反例门槛（≥3 条，逐条给拒绝/告警证据）**：

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 并行执行 `move_task`（跨态）+ `advance`（全量扫描） | 不产生重复卡；若竞态窗口已触发，须可检测并自动去重（归档其一）而非静默双卡并存 |
| R2 | 对已有 `arch_escalation` HOLD 的单跑 `advance` | HOLD `kind` 保持 `arch_escalation`，不得降级为 `drift`/`await_sign`；原因追加而非覆盖 |
| R3 | 迁卡后立即复跑 `advance --only <tid>` | rc=0、无 HOLD、三读一致（`tasks/*/<tid>.json` 唯一） |
| R4 | 无任何缺陷场景（正常单跑 `advance`） | 行为不变（零回归：既有状态机语义不破坏） |

**判定**：C1–C4 全过 + R1–R4 全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 约束

- 只改 `orchestrator/v1/orchestrator.py`；禁改 `data/`、`scripts/`、`纲领/`、`config/`。
- 不得引入第三套复权口径、不得触碰生产库（只读 URI 之外禁写）。
- 不实现 SL-455（骨架噪音，另单 DS-DEV-740）。

## §五 交付物与取件指纹（G-4 基线）

| 路径 | size | md5 |
|---|---|---|
| `orchestrator/v1/orchestrator.py` | 76139 | `d3f98074400453eb8f4f6770008cd9f5` |

**基线**：`master@953a4c45`。交付时实算 MD5，不手抄。

## §六 验证命令

- `orchestrator/v1/tests/` 相关单测（`.venv/bin/python -m pytest orchestrator/v1/tests/ -q`）。
- 竞态复现：并发触发 `advance` + `move_task`，断言 `tasks/*/<tid>.json` 唯一。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审。
- 不代替 PM 或用户批准扩围；SL-455 属另一单，不在本单修。

## §十 Git 结案提交锁定

归属线：系统线（结案人=PM）。开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交。
