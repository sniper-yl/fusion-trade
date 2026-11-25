# 派单 · DS-DE-161 · RealtimePoll 盘中无声退出根因排查 + 失败自动恢复落地 → 数据工程

**派单方**：项目经理（PM）
**承接**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
**派单时间**：2026-11-25 11:1x
**性质**：新派数据工程单（实时管道可用性缺口：盘中单点停摆 + 无有效自恢复）
**触发**：用户 2026-11-25 11:1x 拍板「执行 A」（跟进 DE152 监控抓到的 RealtimePoll 进程可用性问题）
**关联**：DS-DE-152/154（监控任务，已正确告警）；DE-155（日线更新，已使 stock_daily 滞后告警自愈）

---

## §零 一句话（决策用）

**实时采样进程 RealtimePoll 今早 09:33 启动、写库到 09:50 后无声退出（退出码 1、无错误日志），盘中再未恢复，实时采样停摆到收盘。监控（DE-152）已正确告警，但暴露两个缺口：①进程无声退出、不留日志，事后无法诊断；②计划任务虽配了 RestartOnFailure(3次/5分钟) 却未真正重拉，盘中单点故障持续。本单排查退出根因 + 让失败自动恢复真正生效，避免盘中实时采样单点停摆。**

---

## §一 PM 已坐实的事实（2026-11-25 实测）

| 事实 | 证据 |
|---|---|
| RealtimePoll 进程盘中退出 | 计划任务 `FusionTrader-RealtimePoll` LastRun=09:33:43、LastTaskResult=1、State=Ready（非 Running）；`process_alive_check` 找不到 `rt_realtime_poll.py` 进程 |
| 写库停摆 | `data_freshness_check`：最新 ingested_at=2026-11-25T09:50:28（83 分钟前 > 5 分钟阈值），交易时段停滞 |
| 无声退出无日志 | `data/rt_poll_log/` 仅 11-23 的 degrade JSON，**11-25 09:33~09:50 段无任何错误/退出日志** |
| 重启配置存在但未生效 | 任务 XML Settings 有 `<RestartOnFailure><Count>3</Count><Interval>PT5M</Interval>`，但退出后任务停 Ready、未重拉（RestartCount/Interval 字段在 Get-ScheduledTaskInfo 读为空） |
| 触发为每日单次 | DailyTrigger 09:25、无 Repetition 间隔 → 当日不再触发（NextRun=次日 09:25） |
| 监控告警正确（非误报） | DE-152 `process_alive_check`+`data_freshness_check` 均正确抓到进程死+写入停；exit=1 由 RealtimePoll 三项触发，**与 stock_daily 无关**（stock_daily 已自愈 INFO/PASS） |

---

## §二 任务项

**R-1 退出根因排查（无声退出不留痕）**：复现/定位 `rt_realtime_poll.py --loop` 在 09:50 退出的原因（异常未捕获？外层 while True 未兜底？OOM/未处理信号？）。要求：**给 `--loop` 主循环加退出兜底日志**（任何退出路径——异常/正常/信号——均落一条含退出码/堆栈/时间的日志到 `data/rt_poll_log/`），使下次退出可诊断。**不改采样/写库业务逻辑本身。**

**R-2 失败自动恢复真正生效**：使 RealtimePoll 进程盘中退出后能自动恢复。两条路径择一/组合，**先取证再定**：
- **路径 A（修计划任务重启）**：查证 RestartOnFailure 为何未生效（结果码判定？InteractiveToken 权限？任务引擎行为？），修正使退出后 5 分钟内重拉（≤3 次）。
- **路径 B（监控守护拉起）**：若计划任务重启不可靠，由 DE-152 监控的 `process_alive_check` 检出进程死时**触发拉起**（NOTIFY_CMD 或直接 Start-ScheduledTask），并做拉起幂等（MultipleInstances=IgnoreNew 已防重复）。
- **R-2 验收硬指标**：人为 kill 进程后，**≤5 分钟内自动恢复、实时采样不中断到收盘**；恢复过程留日志。

**R-3 监控告警闭环确认**：恢复机制落地后，DE-152 的 RealtimePoll 进程存活/写入停滞告警应在恢复后转正常（exit 转 0），不残留误报。**stock_daily 滞后告警已自愈（PM 已销号），不在本单范围。**

**R-4 取证留痕**：`scripts/dsde161/`（若涉及脚本）、`data/dsde161/`（退出根因取证 + 恢复演练记录 + kill→恢复实测日志），供 R11 复跑。

## §三 硬边界

**不改采样/写库业务逻辑本身**（只加退出兜底日志 + 恢复机制）、不改 DE-152/155 监控与日线更新任务、**改计划任务须先取证 RestartOnFailure 未生效原因再动、改动留痕可回滚**、生产库只读 mode=ro（本单不写业务库）、不造数、不判 gate/admission/OOS、不装包/不常驻（守护走既有监控/计划任务框架）、不起子代理。

## §四 验收

- RealtimePoll 退出根因有结论 + 退出兜底日志在位（下次退出可诊断）；
- 失败自动恢复**实测有效**：kill 进程后 ≤5 分钟自动恢复、采样不中断到收盘、恢复留日志；
- DE-152 相关告警恢复后转正常、无残留误报；
- 取证可复跑。**交付后粗评 + 必派 R11。**

## §五 关联

- **stock_daily 滞后告警**：已由 DE-155 使其自愈，PM 本回合销号，不属本单。
- **DE-152 监控**：告警正确，本单 R-2 路径 B 若走监控拉起，需与 DE-152 协调（不破坏其只读监控语义）。
- 监控告警只进 agent 侧/日志，**不进用户界面**（B62-02）。
