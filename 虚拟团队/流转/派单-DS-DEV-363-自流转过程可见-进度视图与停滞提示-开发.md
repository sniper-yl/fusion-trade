# 派单：DS-DEV-363 · 自流转过程可见（进度视图 + 活跃度 + 停滞提示）· 开发

> **单号**：DS-DEV-363｜**索引**：#710｜**派发回合**：PM-1618｜**派发角色**：PM（系统线）
> **承接角色**：开发（DEV/dev）｜**性质**：代码 + 单测（只读工具，不改执行链路）｜**优先级**：P1
> **基线**：master HEAD（派单时 `197ca8c`；开工前自行 `git rev-parse HEAD` 记录）
> **依据**：用户 2026-12-25 要求——在办单执行过程要能直接看到，不要每次问 PM；用户核定等 DS-DEV-362 结案后再派（避免两单同时改骨架文件）。DS-DEV-362 已结案（PM-1616），本单只新增只读工具，不改 `queue_monitor.py` / `orchestrator.py` 写入逻辑。

## §一 背景与目标

自流转现只落 4 个里程碑（issue / poll_sent / claim / DONE）；执行中段（worker 在改什么、最近活动、跑了什么测试、租约/超时还剩多少）无统一入口，用户只能问 PM。本单提供一个**只读**进度视图命令，把散落的状态汇总成一眼可读的输出：

`python3 scripts/task_progress.py <tid>`（单号）与 `--all`（在办单列表）。

**不写任何状态文件、不改票盘、不触发唤醒、不写库、不联网。**

## §二 范围与文件

| 文件 | 性质 | 要求 |
|---|---|---|
| `scripts/task_progress.py` | 新增 | 只读聚合视图（见 §三） |
| `scripts/test_dev363_unit.py` | 新增 | 隔离夹具测试（构造临时卡片/票盘/日志/工作区，不碰正式盘） |

**不修改** `scripts/queue_monitor.py`、`orchestrator/v1/*`、`agents/*.md`、纲领、cron、`_queue` 内文件。

## §三 功能要求（T1–T4）

**T1 状态汇总**（单号视图）：
- 卡片：在 `orchestrator/v1/tasks/*/` 找 `<tid>.json`，显示 state、`pm_step`、`last_check.ok/index_word`、`pending_at` 键、最近 3 条 history 事件。
- 索引：`虚拟团队/流转/00-任务闭环索引.md` 中该单号所在行的状态列（受控六词）与备注末 120 字。
- hold：`orchestrator/v1/state/hold/<tid>.md` 是否存在及原因首行。
- 票盘：扫描 `虚拟团队/流转/_queue/{inbox,claimed/<role>,outbox,bad,pm_inbox}`（及 `_log` 中该单号记录），显示 attempt、阶段、claimant、`claimed_at`、`lease_until` 与**剩余租约**（已过期标 EXPIRED）。
- 回执：`orchestrator/v1/sessions/<role>/PENDING_<tid>.md` / `DONE_<tid>.md`、`state/receipts/DONE_<tid>*.md` 是否存在及 mtime；outbox 目录内容。

**T2 执行活跃度**（用户最关心）：
- 自动发现隔离工作区（`data/*-wt`、`git worktree list` 输出的 worktree；如可关联单号——依据 worktree 内改动/派单/最近活动，给出足以让使用者辨认的列表），显示 `git diff --stat` 摘要与最近 5 个改动文件的 mtime（排除 `.git`、`__pycache__`、`.pytest_cache`、`.pytest_tmp`）。
- 最近 worker 日志：读取 `_queue/_log/poll-<role>-*.log` 最新文件的大小/mtime 与**最后 3 条可读事件**（如能解析出最后工具调用/活动则显示；解析不了则显示最后一行加文件 mtime），体现 worker 是否仍在动。
- 最近 60 分钟内被修改的与单号相关的文件（派单/交付/台账/任务卡）3 条含 mtime。

**T3 停滞/风险提示**（只提示，不阻断）：
- 票在 `inbox` 超过 N 分钟未领（默认 N=10，可 `--stale-min`）。
- 已领但工作区最近无文件改动超过 N 分钟、或租约已过期、或从 claim 起超过 `ROLE_TIMEOUT`（dev/qa/de 3600s、ar 1800s，取自 `queue_monitor.ROLE_TIMEOUT` 可导入则用，导入失败用本地常量并在输出标明）。
- `hold=drift` / `await_sign` 警示；`await_done` 显示为正常等待（不算警告）。
- 无任何票/卡该单号时明确报「未找到」。

**T4 CLI 契约**：
- `--json` 输出机器可读 dict；默认人类可读（每节标题 + 键值行）。
- `--repo-root` 可指定仓库根（默认脚本上两级）。
- `--all` 列在办单（卡片非 done 或索引非 结案/暂缓）；`--stale-min N`。
- 只读：运行前后不得改变仓库/票盘/任务卡/日志任何文件 mtime 与内容（测试用快照对比或至少断言不写）。
- 退出码：0 正常（含「未找到」与有警告）；2 参数/环境错误。

## §四 验收判据（PM 亲测逐条真跑）

| # | 判据 | 取证 |
|---|---|---|
| E1 | 单号视图完整 | 用沙箱夹具（卡 + inbox/claimed 票 + hold + poll 日志 + 临时 worktree）运行，输出含 T1/T2 各字段；`--json` 可解析 |
| E2 | 活跃度与停滞提示 | 构造：租约已过期；inbox 超时未领；worker 日志/工作区久未更新；drift hold；分别正确标注；`await_done` 不误报为警告 |
| E3 | 真实只读 | 对正式仓库跑 `task_progress.py DS-DEV-361`（当时在办）与 `--all`：输出合理；运行前后相关文件 mtime/内容不变（并给出 diff 证据） |
| E4 | 单测与回归 | `test_dev363_unit.py` 全过；`orchestrator/v1` 全量回归 0 新增失败（与基线失败集对比） |

## §五 约束

- 只读；**不写** `_queue`、`tasks`、`state`、`data/`、台账、索引；不调用 `seal`/`issue`/`claim`/唤醒/网络。
- 只改 §二 两个文件；不越界改 `queue_monitor.py` / `orchestrator.py`（DS-DEV-361 在办中，严禁同改骨架文件）。
- 独立隔离工作区开发；交付件/patch 按既定导出规则（三必答 + `## Evidence Matrix` 七列 E1–E4 + K-1 零命中）。
- 证据产物可复跑；临时 worktree 结案同批清理。

## §六 依据

- 用户 2026-12-25 反馈「看不到执行过程总得问你」+「等 DS-DEV-362 交付后再派」；
- `虚拟团队/流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md` R7（常驻轮询非用户硬约束）；`裁定-DS-AR-077` A1–A3；DS-DEV-362 结案（PM-1616）产物 `ticket_bridge.py` / 队列票盘结构。
- 风格参考业界：`systemd`/`kubectl logs`/CI 状态视图的只读聚合思路（不引入外部依赖，只用标准库）。

*PM · 2026-12-25 · PM-1618 派发*
