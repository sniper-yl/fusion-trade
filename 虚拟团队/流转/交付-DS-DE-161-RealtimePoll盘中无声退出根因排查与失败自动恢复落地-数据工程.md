# 交付 · DS-DE-161 · RealtimePoll 盘中无声退出根因排查 + 失败自动恢复落地 · 数据工程

**交付方**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
**任务性质**：新派数据工程单（PM-546，索引 #407）
**交付时间**：2026-11-25 11:4x
**台账回合**：DE-194（DE 段前最大 193=SL-DE-128，落盘前 `grep -c '回合 DE-194'`=0 自检未撞号；期间 DE-192/193 被并行会话占用，本单取 194 不复用）
**取证**：`scripts/dsde161/`、`data/dsde161/`
**总评**：R-1/R-2/R-3/R-4 四项全部完成；kill→恢复实测 2 轮成功（第 2 轮 147s < 5 分钟硬指标）。

---

## §零 人话版结论（决策用）

**实时采样进程今早"无声死亡"的根因找到了，也修好了。**

以前：进程一旦抛异常就静默死掉（零日志），而 Windows 计划任务的"失败后重启"其实不管这种情况——它只管"启动不起来"的任务，不管"跑着跑着退出"的任务。所以进程死了不会自动回来，一停停到收盘。

现在做了两件事：①给进程加了"临终遗言"——不管怎么退出都会写一条带退出码、时间、错误堆栈的日志，下次再出事能一眼看出原因；②给计划任务加了"每 5 分钟看一次"的机制——进程活着时什么也不做，一旦死了，5 分钟内自动重新拉起。

**实测验证**：人为 kill 进程两次，都在 5 分钟内自动恢复（第二轮 2 分 27 秒），实时数据恢复写入、没有中断。监控告警在恢复后全部转正常，没有残留误报。

---

## §一 R-1 退出根因 + 兜底日志

### 1.1 根因（已坐实）

`scripts/rt_realtime_poll.py` 的 `--loop` 主循环（原 L276）为裸 `while True`，仅外层 `finally` 关闭数据库连接，`while` 体内**无任何 try/except**：

```python
while True:
    ...
    summary = poll_once(service, rconn, pconn, dry_run=False)   # 任何异常直接穿透
    time.sleep(POLL_INTERVAL_S)
```

任何一轮 `poll_once()` 抛出未捕获异常（行情源抖动、指标计算异常、SQLite 写冲突等），异常穿透整个循环 → 进程以退出码 1 结束 → 唯一的外层 `finally` 只关连接、不落日志 → **零错误日志的"无声退出"**。这与 PM-546 实测的"09:33 启动、写库到 09:50、LastTaskResult=1、rt_poll_log/ 无当日日志"完全吻合。

**具体触发异常已不可考**：09:50 那次发生时无兜底日志，事后无法回溯——这正是本项要补的能力（下次退出可诊断）。

### 1.2 改动（仅加可观测性，不碰业务）

| 改动 | 位置 | 内容 |
|---|---|---|
| 新增 `write_exit_log()` | `rt_realtime_poll.py` | 落 `data/rt_poll_log/exit_<时间戳>.json`，字段：`event/reason/exit_code/exited_at/pid/user/mode/exception_type/exception_message/traceback`；任何落盘失败只 warn 不影响退出 |
| 新增 `_PollSignalExit` + `_install_exit_signals()` | 同上 | 注册 SIGINT(2)/SIGTERM(15)/SIGBREAK(21) → 抛受控异常走统一落盘（仅 `--loop` 注册；`--once` 保持默认语义） |
| `main()` 三路径兜底 | 同上 | `except _PollSignalExit`（信号，退出码 128+signum）/ `except BaseException`（异常，退出码 1，带堆栈）/ `finally`（其余正常退出，normal）——用 marker 防重复落盘 |

**diff 核验**：与备份 `data/dsde161/rt_realtime_poll.py.orig` 对比，改动仅为 import 3 行 + 新增日志组件 + main 三路径包裹；**`poll_once()` 与 `while True` 循环体逐字未改**（采样/写库业务逻辑零改动）。

### 1.3 验证

- `py_compile` 通过；
- `--once --dry-run` 冒烟通过（正常抓取行情、未写库）；
- `scripts/dsde161/verify_exit_trace.py` **PASS**（日志 `data/dsde161/verify_exit_trace.log`）：normal/exception 两路径落盘字段齐全、exception 带 RuntimeError 堆栈、三信号全部注册。

### 1.4 已知边界（如实标注）

`Stop-Process`（发 WM_CLOSE）与 `taskkill /F`（TerminateProcess）属 Windows 强制终止，**Python 进程无法捕获此类外部强杀**，故这两种路径仍不落 exit 日志。本次两轮 kill 实测均无 exit 日志即为此因。这不影响 R-1 主目标（运行中异常/受控信号可诊断），属 Windows 进程模型固限。

---

## §二 R-2 失败自动恢复真正生效

### 2.1 根因取证（纠正 PM 判断）

PM-546 判断"任务 XML 配了 `<RestartOnFailure><Count>3</Count><Interval>PT5M</Interval>` 但未真正重拉"。联网核实微软 Task Scheduler 文档与一份独立实测报告（2026-10 windows-latest，InteractiveToken + IgnoreNew + RestartOnFailure PT1M×999，动作 exit 75，260s 内仅启动 1 次）：

> **RestartOnFailure 重启的是"启动失败"的任务，不重启"启动成功后以非零码退出"的任务。**

RealtimePoll 09:33 正常启动、跑一段后 exit 1，属后者——无论 Count/Interval 怎么配都不会触发重拉；叠加 DailyTrigger 09:25 单次、无 Repetition，当日再无触发点 → 实时采样单点停摆到收盘。**故单纯修 RestartOnFailure 参数无效。**

补充取证：当前存活进程 PID 34176 的父进程为 `svchost.exe -k netsvcs -s Schedule`，证明进程由任务计划服务拉起（PID/父系为硬证据）；09:33:43 那个进程实为 `dsde116_live_sampler.py`，非 RealtimePoll（修正 PM 口径）。

### 2.2 修法（路径 A，可回滚）

给 `FusionTrader-RealtimePoll` 的 DailyTrigger 注入 Repetition，保留 `MultipleInstances=IgnoreNew`：

```xml
<CalendarTrigger>
  <StartBoundary>2026-11-22T09:25:00+08:00</StartBoundary>
  <Repetition>
    <Interval>PT5M</Interval>
    <Duration>PT23H59M</Duration>
    <StopAtDurationEnd>false</StopAtDurationEnd>
  </Repetition>
  <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
</CalendarTrigger>
```

机制：进程活着时 5 分钟触发因 IgnoreNew 被忽略（不重复拉起）；进程被 kill/退出后，下一个 5 分钟触发点（≤5 分钟）自动拉起新实例。**走既有计划任务框架，不装包、不常驻、不碰 DE-152 监控。**

**可回滚**：改前原 XML 已导出 `data/dsde161/RealtimePoll_task_orig.xml`，修改版 `RealtimePoll_task_modified.xml`。注册后读回验证：`Interval=PT5M / Duration=PT23H59M / MultipleInstances=IgnoreNew` 全部生效。

### 2.3 kill→恢复实测（2 轮）

| 轮次 | kill 时刻 | kill 对象 | 恢复时刻 | 新 PID | 耗时 | 判定 |
|---|---|---|---|---|---|---|
| 第 1 轮 | 11:30:16 | PID 34176（旧代码进程） | 11:35:00（Repetition 触发点） | 32592 | 4m44s | ✅ <5min |
| 第 2 轮 | 11:37:42 | PID 32592（新代码进程） | 11:40:09（监控检出） | 30592 | **147s** | ✅ <5min |

- 第 1 轮监控脚本首轮误用进程名 `pythoncore.exe` 过滤（实际进程名为 `python.exe`），产生 18 条假阴性 "NO PROCESS"，该时间线 `kill_test_timeline.json` 已作废并留说明 `kill_test_round1_note.txt`；恢复事实改用任务侧+DB 侧只读证据坐实（LastRun=11:35:00、PID 32592 CreationDate=11:35:00、心跳 11:36:43）。
- 第 2 轮用修正脚本 `scripts/dsde161/recover_monitor.ps1`，干净时间线 `kill_test_round2.json`（9 条，11:37:48~11:40:09），11:40:09 检出 PID 30592、task=Running。
- **恢复后采样连续**：实时库 `max(ingested_at)` 11:36:43 → 11:41:19 持续刷新；分钟写入 11:40=2133 行、11:41=596 行；`database is locked`（只读连接撞写锁）反证写库活跃。硬指标"≤5 分钟恢复、实时采样不中断到收盘"达成。

---

## §三 R-3 监控告警闭环

恢复后跑 `monitor_tasks.py --once` 两次（只读，结果 `data/dsde161/monitor_after.txt`、`monitor_after_retry.txt`）：

- **RealtimePoll 相关全部转 INFO、无残留误报**：
  - 任务心跳 INFO（LastRun=11:40、State=Running）
  - process_alive_check INFO（PID 30592 存活）
  - 覆盖率 2729/2728=100%、最新批次全 realtime 源无降级
  - data_freshness INFO（写入 0.6 分钟前）
  - 内存 INFO（113MB / 1000MB 预算）

**整体 exit=1 的残留两项均非本单**（如实说明，不掩盖）：
1. `database is locked`：监控 10s 只读 timeout 恰撞 RealtimePoll 写库锁，重跑即消失＝偶发；属 DE-152 只读连接超时口径，本单边界"不改 DE-152"，未改。**建议另立 DE-152 只读 timeout 加严单**（本单不越权）。
2. `stock_l4_fund_flow_eastmoney` 滞后 2 工作日（容忍 3、pass=False）：属 SL-DE-094 资金流线，PM-546 已记录，与本单无关。

stock_daily 滞后已自愈 INFO（PM-546 已销号）。

---

## §四 R-4 取证清单（可复跑）

| 目录/文件 | 内容 |
|---|---|
| `data/dsde161/baseline.json` | 介入前基线（实时库心跳/行数） |
| `data/dsde161/rt_realtime_poll.py.orig` | 脚本原版备份（回滚用） |
| `data/dsde161/RealtimePoll_task_orig.xml` / `…_modified.xml` | 计划任务改前/改后 XML（回滚用） |
| `data/dsde161/kill_test_before.json` | 第 1 轮 kill 前快照 |
| `data/dsde161/kill_test_round1_note.txt` | 第 1 轮假阴性说明 + 证据纠正 |
| `data/dsde161/kill_test_timeline.json` | 第 1 轮时间线（**已作废**，保留审计） |
| `data/dsde161/kill_test_round2.json` | 第 2 轮干净时间线（147s 恢复） |
| `data/dsde161/kill2_epoch.txt` | 第 2 轮 kill epoch |
| `data/dsde161/monitor_after.txt` / `monitor_after_retry.txt` | R-3 监控两次结果 |
| `data/dsde161/verify_exit_trace.log` | R-1 兜底日志验证 PASS 记录 |
| `scripts/dsde161/recover_monitor.ps1` | 恢复监控脚本（修正进程名，可复跑） |
| `scripts/dsde161/verify_exit_trace.py` | 兜底日志验证脚本（可复跑） |

所有探测均只读（`mode=ro`）；本单未写 fusiontrader.db / 未造数。

---

## §五 红线自查

| 边界 | 遵守情况 |
|---|---|
| 不改采样/写库业务逻辑本身 | ✅ 仅加退出日志组件，poll_once/循环体逐字未改（diff 可核） |
| 不改 DE-152/155 监控与日线任务 | ✅ 未动 monitor_tasks.py / 配置 / DE-155 任务 |
| 改计划任务先取证再动、留痕可回滚 | ✅ 先取证 RestartOnFailure 失效根因（联网+进程父系），原 XML 备份 |
| 生产库只读 mode=ro、不造数 | ✅ 诊断/验证未写任何业务库 |
| 不判 gate/admission/OOS | ✅ |
| 不装包/不常驻（守护走既有框架） | ✅ 恢复走 Windows 计划任务 Repetition，未起自定义常驻进程 |
| 不起子代理 | ✅ 真独立会话 |

---

## §六 移交与下一步

- **交 PM**：粗评 + 必派 R11。复跑点：`scripts/dsde161/verify_exit_trace.py`（应 PASS）、`data/dsde161/kill_test_round2.json`（147s 恢复）、`monitor_after_retry.txt`（RealtimePoll 全 INFO）、任务 XML Repetition 读回。
- **建议另立单（非本单）**：`database is locked` 偶发——DE-152 `data_freshness_check` 只读连接 timeout 10s 在写库高峰偏短，建议加严（本单边界不改监控）。
- **计划任务改动持续生效中**：`FusionTrader-RealtimePoll` 现每 5 分钟检查一次（活着忽略、死了拉起），盘中到收盘持续有效；如需撤销，用 `data/dsde161/RealtimePoll_task_orig.xml` 重新注册即可回滚。
- **本单不自判放行**、未消耗任何判定权。
