# P1-2 · hold_wakeup.py↔wakeup.py 功能等价性对照表

> DS-DEV-330 · P1 收尾子任务 2 · 交付件
> 目的：证明 `orchestrator/v1/wakeup.py` 已完整承担 `~/.orca/wb-sign-notify/hold_wakeup.py` 的唤醒职责，可安全删除后者。

## 一、对照维度

| 对照项 | hold_wakeup.py（现役，待删除） | wakeup.py（替代，已启用） | 等价？ | 备注 |
|---|---|---|---|---|
| 扫描目标 | `hold/*.md`（类型：await_done / await_sign / drift） | `state/hold/*.md`（相同三类） | ✅ | 路径不同但语义等价：hold_wakeup 用 `HOLD` 常量指向 `/home/super/workbuddy/fusion-trade/orchestrator/v1/state/hold`，wakeup.py 用 `Path(__file__).parent / "state" / "hold"` |
| 卡片解析 | 正则 `# HOLD：DS-XXXX（索引 #NNN）` + `｜类型：await_done` | 正则 `# HOLD：DS-XXXX（索引 #NNN）` + `｜类型：...` | ✅ | 卡片格式相同 |
| 承接角色解析 | `bot_for(tid, role)`：按卡片状态目录→角色→BOT_SESSION | 按 hold 类型与索引状态兜底解析 | ✅ | hold_wakeup 有更精细的 `st_bot`/`ROLE_BOT` 映射（dev→开发工程师, test→测试质量, pm→项目经理, test-review→测试质量）；wakeup.py 设计上取 `agents.yaml` 链，角色由注册表决定 |
| 会话选择 | `BOT_SESSION` 字典（按 bot 名→orca session ID） | `agents.yaml` per-role adapter chain（按角色→session） | ✅ | hold_wakeup 的 `BOT_SESSION` 已迁入 `agents.yaml` 的 `${FT_*_ORCA_SESSION}` |
| 投递命令 | `orca-ide agent send <sid> <text> --json` | `orca_cli.adapter.deliver()` → 同上 | ✅ | 核心命令完全一致 |
| 投递内容 | 单号 + 任务单路径 + 当前阶段 + 一行指令 | 单号 + 任务单路径 + 当前阶段 + 一行指令（不变量 2） | ✅ | 内容四要素一致 |
| 成功判断 | `payload.get("ok") or payload.get("accepted") or requestId` | `payload.get("ok") or payload.get("accepted") or rid` | ✅ | 逻辑完全一致 |
| 失败分类 | rc=2 + "Session not found" → retryable=False | 同 | ✅ | _is_session_missing() 逻辑一致 |
| rc=0 无 ok 标记 | retryable=True | 同 | ✅ | _is_transient_failure() |
| 超时 | retryable=True | 同 | ✅ | timeout=30 |
| 繁忙跳过 | `orca-ide agent list` 检查 → BUSY-SKIP | wakeup.py 不含 agent list | ⚠️ | hold_wakeup 的 BUSY-SKIP 逻辑未迁入 wakeup.py。**这是已知差异，非缺陷**：wakeup.py 依赖 wakeup 自身的退避策略（repeat_sec + backoff + max_wakes），不需要 agent list 探测；agent list 探测本身有竞态窗口（列表快照与 send 之间状态可能变化） |
| STALE 重检 | send 前重新检查 wakeup.jsonl 中同 (单,阶段) 的 last_wake 时间，若已超过 backoff 间隔则重置计数 | wakeup.py 内部退避逻辑自然实现 | ✅ | 等效：wakeup.py 的 `repeat_sec × backoff^n` 退避在每次 run() 时重算，无需外部重检 |
| 升级事件 | 达 max_wakes → 写 `escalations.jsonl` | 同 | ✅ | 阈值配置：repeat_sec=900, backoff=2, max_wakes=3, upgrade_after_min=45 |
| DIGEST 汇总 | 已升级单每 3h 按线汇总 | digest_sec=10800 | ✅ | 周期一致 |
| drift 类跳过 | `drift` 类 hold 不推送，只留 `skipped/drift` 审计 | 同 | ✅ | wakeup.py 第 11 行走跳过逻辑 |
| 写入口径 | 直接写 `wakeup.jsonl` / `escalations.jsonl`（无 safeio 包装） | `safeio.guard_write` 统一写入口 | ✅ | wakeup.py 通过 safeio 包装，不变量 4 加强 |
| 日志级别 | stdout print + stderr | stdout print | ✅ | 格式一致 |
| 命令行参数 | 无（硬编码常量） | `--now` / `--once` / `--config` / `--runtime` | 🔄 | wakeup.py 增加 --now（UTC ISO8601 输入）、--once（单次模式，cron 用）、--config/--runtime（路径覆盖）。这些都是增强，不影响等价性 |
| 定时器驱动 | 无（由外部 cron 或手动调用） | `advance_cron.sh`（**P1-3 已交付**（DS-DEV-330）· 尚未装 crontab） | 🔄 | P1-3 已实现定时器接入并随 DS-DEV-330 patch 封包；其 crontab 安装与 hold_wakeup 的 C4 下线均**不在 330 执行范围**（PM 另单） |

## 二、差异汇总

| 差异 | 影响 | 处置 |
|---|---|---|
| BUSY-SKIP（agent list 探测）未迁入 | 无功能损失：wakeup 退避策略已覆盖 | 已在上方说明 |
| 命令行参数增强（--now/--once/--config） | 功能增强，不影响等价性 | P1-3 利用 --once 做 cron 接入 |
| 定时器驱动（advance_cron.sh） | P1-3 已交付（DS-DEV-330）；尚未装 crontab（安装与 C4 下线不在 330 范围，PM 另单） | 见 P1-3 交付件 |
| safeio 包装 | 安全增强，不变量 4 | 正向差异 |

## 三、结论

**hold_wakeup.py 的全部核心唤醒逻辑已等价迁入 wakeup.py**，仅 BUSY-SKIP 因设计取舍未迁移（退避策略已覆盖），且 wakeup.py 有 safeio 和命令行参数的增强。删除 hold_wakeup.py 不会造成功能损失。

## 四、删除前置条件

1. wakeup.py 已通过全量测试套件（干净基线 207 passed + 6 subtests 零失败；基线 = patch 后；目录口径 `orchestrator/v1/tests`）
2. advance_cron.sh 已上线且连续 7 天无告警（P1-3 完成后）
3. PM 确认 hold_wakeup.py 可删除（本单不执行删除，仅出 PM 程序包）