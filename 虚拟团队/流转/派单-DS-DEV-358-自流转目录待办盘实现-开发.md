# 派单：DS-DEV-358 · 自流转目录待办盘实现（值班员 + 票 + 收件盘）· 开发

> **单号**：DS-DEV-358｜**索引**：#699｜**派发回合**：PM-1576｜**派发角色**：PM（系统线）
> **承接角色**：开发｜**性质**：代码实现（旁路 sidecar，**不推翻现有 orchestrator**）
> **设计基线**：commit `7561162`（DS-DEV-357 已入库；方案 A 协议 v1 已落盘）
> **上位协议（唯一判据源）**：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md`
> **R11**：另出 DS-QA-341（#700）

---

## §一 要做什么（一句话）

按协议 v1 实现"**票 + 领活 + 收件盘 + 值班员**"四件套，**先旁路跑**：现有 `orchestrator`/卡片/索引/台账照旧是状态记录，本批只新增"叫人、领活、收货、提醒"的代码，不改 `advance`/`v1bridge`/`state_map` 的既有语义。

## §二 交付物（4 个）

| # | 文件 | 职责 |
|---|---|---|
| T1 | `scripts/queue_ticket.py` | 票的生命周期：`init`（建目录）/`issue`（PM 发票）/`claim`（角色领活，同盘移动 + 租约 2h + `claimant`）/`seal`（**检查通过才写 DONE**）/`return`（退回，attempt+1）/`expire`（过期回盘）/`status` |
| T2 | `scripts/queue_monitor.py` | 值班员每轮四件事：看待办起会话 / 看超时回盘 / 看 outbox 做**机械体检**（协议 §五 表）→ 合格写 `pm_inbox` 摘要、不合格移 `bad/` / 记 `_log`；并发上限（dev1/qa2/de1/ar1）；排序 priority(P0 插队)+created_at FIFO+防饿死 3 次 |
| T3 | `scripts/role_prompt.py` | 生成"角色会话开场白"：`启动词（AGENTS §〇 模板全文）+ 一句'读完后去虚拟团队/流转/_queue 领 <role> 的票；领不到就报待命并退出'`；**不带单号** |
| T4 | 配置/文档 | `.gitignore` 增 `虚拟团队/流转/_queue/`（运行态不入 git）；`scripts/dispatch_template.md` 增一节「发票三步」（写派单件 → `queue_ticket.py issue` → 索引照旧）；`crontab` 示例（每分钟 `queue_monitor.py`）写进 `orchestrator/v1/config/` 示例文件，**不改现网 crontab** |

**允许改动域**：`scripts/queue_ticket.py|queue_monitor.py|role_prompt.py`（新）、`.gitignore`（仅一行）、`scripts/dispatch_template.md`、`orchestrator/v1/config/cron_queue_monitor.sh.example`（新）。**禁**改 `wakeup.py` / `orchestrator.py` / `v1bridge.py` / `state_map.py` / `three_read.py` / 纲领正文。

## §三 关键约定（写死，别自由发挥）

1. **领活是一次移动**：`os.replace(inbox/x.md → claimed/<role>/x.md)`，同盘移动天然只会成功一次；抢不到 → 打印"无任务，待命"并退 0（不轮询）。
2. **租约**：`lease_until = 领取时刻 + 2h`；过期由监控移回 `inbox`（attempt 不变），**同一票连续 3 次过期 → `bad/` 并报 PM**。
3. **盖 fail-closed**：`seal` 的检查项 = 协议 §五 表按角色；任一不过 → 退出码非 0、**不写 DONE**、不删除产物；检查脚本必须打印逐项结果。
4. **DONE 的 stage** = 票上的 `stage` 实值（**禁 `done`**），`status: done`。
5. **提醒不带单号**：PM 提醒 `【值班员】PM 有 N 件待验收`；角色提醒 `role=dev 有 N 张票可领`。
6. **监控不写**索引/台账/卡片，不判 PASS/FAIL，不派复核单。
7. **起会话**：复用 `zcode_oneshot`（不是新写 adapter）— 传 `setsid` + `timeout`（dev/qa/de 3600s、ar 1800s），prompt 用 T3 生成；必须从环境读 `ZCODE_BIN`（**缺 env 要报错，不得静默降级到 fs_queue**）。
8. **幂等**：同一票同一 attempt 只起一次会话（`claimed/` 里有记录即跳过）；监控每轮重复跑结果一致。

## §四 验收（E1–E9，全部要给命令 + 输出）

| E | 内容 |
|---|---|
| E1 | 票生命周期：`issue→claim→seal→return→claim(attempt=2)→seal` 全链在沙箱目录跑通 |
| E2 | **抢票**：两个进程同时 `claim` 同一票 → 恰好一个成功、另一个退"无任务"；票只存在于一个 `claimed/` 下 |
| E3 | **超时回盘**：把 `lease_until` 改为过去 → 监控移回 `inbox` 并记 `lease_expired`；3 次后进 `bad/` |
| E4 | **盖章 fail-closed**：缺交付件 / 空文件 / 首行错 / 矩阵缺 / patch apply 失败 / 回执 stage 写 `done` → 六种情况全部 `seal` 失败且**不产生 DONE** |
| E5 | **体检合格**：六项齐 → `pm_inbox/<tid>.md` 生成且含六字段（单号/角色/自称结论/机械检查/改动行数/风险标记） |
| E6 | **排序与并发**：P0 插队；同 P 级 FIFO；dev 并发 1（第 2 张票等前一张退出）；防饿死计数 |
| E7 | **不误伤**：监控 dry-run 跑真实 `_queue`（空）不写任何现有目录；`git status` 只多 `_queue/`（被 ignore） |
| E8 | **起会话真跑**（沙箱）：用假 `ZCODE_BIN` 脚本验证 `setsid+timeout+prompt` 三件到位（真 zcode 只做一次最小 prompt，不派真任务） |
| E9 | 回归：`orchestrator/v1` `unittest discover` 全绿（≥91）；`test_dev357_fixes` 全绿；禁改域零 diff |

## §五 交付契约

- **交付件**：`虚拟团队/流转/交付-DS-DEV-358-自流转目录待办盘实现-开发.md`（首行 `# 交付：DS-DEV-358 …`）
  - 必含 `## Evidence Matrix` 七列表格（E1–E5 在位）+ 三必答声明 + 逐项 E1–E9「命令/输出/判定」；
  - 必含「票格式与协议 v1 的逐条对照」（哪一条落在哪个函数）。
- **patch**：`流转/patch-DS-DEV-358-*.patch`（基线 `7561162`，`git apply --check` rc=0）。
- **诊断产物**：沙箱目录 `/tmp/queue358/` 的完整录像（票、日志、摘要样例）。
- **回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-358.md`，`stage: check`（**卡片当前阶段，禁 done**）、`status: done`、`role: dev`。
- **台账**：追加 `DEV-109` 回合。

## §六 边界

- 只做旁路，**不动现有骨架**；不写 `data/`；不碰 `SL-*`；不改纲领；不 `git add .`/`-A`；
- crontab 只给示例文件，**不改现网**；`_queue` 目录由 T1 `init` 在**沙箱**创建，真实目录由 PM 在彩排时建；
- 不做 skill（用户已拍板延后）；不做"干净单自动置待签"。

## §七 基线

- commit `7561162`；现有 `_queue` 未建（真目录由 PM 建）；`zcode_oneshot` 已支持 `--resume` 外的全部参数；`ZCODE_BIN` 由 `/home/super/.orca/wb-sign-notify/wakeup_env.sh` 提供。

*PM · 2026-12-24 · PM-1576 · 派 DS-DEV-358（方案 A 第 2 步：值班员实现）*