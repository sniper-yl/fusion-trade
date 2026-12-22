# orchestrator/v1 版本控制边界规约（versioning_policy）

> 编制：PM · 2026-12-21 · 回合 PM-1498。依据《工作区未提交改动版本控制裁定建议》立项，经 PM 独立 git 取证复核后定稿。
> 本文件是 orchestrator 工作区产物「纳入版本库 / 忽略」边界的**唯一源**，防止后续会话反复裁决。

## 0. 前提纠正（经 80 侧 git 取证）

- "256 处游离在 git 外"的笼统说法不成立。实测：149 未跟踪(??) + 100 已跟踪被改(M) + 7 已删除(D) = 256。
- `orchestrator/v1/state/` 主体**早已在版本控制内**（git ls-files 实测 310 个已跟踪，含 history.jsonl / alarm.jsonl / history_replay.jsonl）；游离的只是新增未跟踪部分。
- `.gitignore` 已有 `*.log`，但不匹配轮转文件 `*.log.1`，故 `advance_cron.log.1` 长期游离为 tracked-M。

## 1. 类别 A — 纳入版本控制（审计证据，不可忽略）

凡"可审计"的交付/复核/对账/任务卡/回执，一律纳入。把这类件 ignore 等于放弃本系统"可审计"的立身之本。

| 路径 | 性质 |
|---|---|
| `虚拟团队/流转/{派单,交付,粗评,复核单,复核报告,gate单,patch-*,登记,gate-*,drift-*}` | 系统线(DS-*)流转审计件 |
| `orchestrator/v1/state/receipts/DONE_*.md` | 交付回执（带 task_id/role/created_at 取证）——**非机器噪声** |
| `orchestrator/v1/sessions/*/{PENDING,DONE}_*.md` | 投递件 / 交付回执 |
| `orchestrator/v1/tasks/{done,rejected,check,archive}/*` | 任务卡与归档审计 |
| `orchestrator/v1/state/{todo,hold}/`、`state/rejected_*.json` | 待办 / 挂起 / 拒绝态审计 |
| `orchestrator/v1/state/bridge/recon/*.md` | 对账取证报告（PM 裁决） |
| `orchestrator/v1/state/bridge/out/*.md` | 桥侧状态核查结论（PM-1508 补：桥 per-card 核查报告，低量非 tick churn，审计可追溯） |
| `orchestrator/v1/config/versioning_policy.md` | 本文件自身（A/B/C 边界唯一源，改动属审计，PM-1508 补） |
| `虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/00-流转索引.md` | 流转索引（任务闭环主表 + 重建文件清单），审计核心件，PM-1508 补 |
| `虚拟团队/05-台账.md` | 台账（回合流水，规则与裁决依据的唯一流水源），审计核心件，PM-1510 补 |
| `虚拟团队/流转/01-任务变更流水.md` | 任务变更流水（五列，只增不删的状态变化留痕），审计核心件，PM-1510 补 |
| `orchestrator/v1/config/escalations.jsonl` | 升级审计 |

## 2. 类别 B — 加入 .gitignore（高频机器态 / 运行时缓存 / 可再生派生）

仅"可再生且无独立审计价值"的运行时态。审计信号已由 history.jsonl / alarm.jsonl 承载。

```
orchestrator/v1/state/wakeup.jsonl            # 高频投递流水（每 tick 追加）
orchestrator/v1/state/zcode_app/              # 角色适配器运行时：host.pid/req/resp/status.json/host.log/dedup.json
orchestrator/v1/state/bridge/heartbeat.json   # 心跳运行时
orchestrator/v1/state/bridge/watchdog_state.json
orchestrator/v1/state/chain_probe.json        # 链探针缓存（每次探针重写）
orchestrator/v1/state/agents_runtime.json     # 会话运行时映射
orchestrator/v1/state/advance_cron.last_rc    # 上轮返回码
orchestrator/v1/state/state_views.json        # render_state_views.py 派生视图（可再生）
orchestrator/v1/state/state_views.md
orchestrator/v1/state/oneshot/                # 一次性临时件
虚拟团队/流转/*.mtime_log                      # mtime 探针日志
*.log.[0-9]                                    # 日志轮转分片（advance_cron.log.1）
```

## 3. 类别 C — 已跟踪被改的 cron 态（提交）

93 tasks/done 卡 + history/alarm/history_replay.jsonl + hold/_resolved 等 cron 写回的已跟踪文件：属协调线结案提交，用 `git add -u orchestrator/`，**禁 `git add .` / `git add -A`**。

> PM-1508 补：`虚拟团队/流转/待转发清单.md`（`_pending_digest.py` 每 30min 自动生成刷新的摘要视图）亦属已跟踪 churn，归 C。

## 4. 归线纪律（AGENTS §八）

- 系统线（DS-*）由 PM 提交；策略线（SL-* / sldev*）须经守门人提交。
- PM 会话**不得** `git add` 任何 SL-* 流转/卡/回执；留予守门人归线。
- 提交前互认：先看 `git log --oneline -3` 与台账近 3 回合，确认无对方在途提交。

## 5. 推送口径（纲领 05 §二）

唯一推送远端 = gitea；origin(gitee)/github 不由本仓直接推送（被动镜像 0–5min）。判推送成败只看 `git ls-remote gitea`。
