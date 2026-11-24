# 交付 · DS-DE-154 · DS-DE-152 监控任务返工（L1 存活探针修正 + L2 业务指标补齐 + 去重）· 数据工程

**承接方**：数据工程（真独立会话）
**回合号**：DE-184（落盘前 grep `05-台账.md` DE 段实际最大值=DE-183，取下一位，只增不复用）
**性质**：粗评退回·整改（PM-519 退回，PM-520 派单）
**交付时间**：2026-11-24 11:0x

---

## 一、整改结论（逐项对照 R-1~R-5）

| 项 | 状态 | 实跑证据（`--once` 2026-11-24 11:05） |
|---|---|---|
| R-1 心跳权威读法 | ✅ | 7 个 FusionTrader-* 业务任务全部报 INFO、**零"从未运行"**；LastRun 与 PM 实查一致（DSDE116=11-24 09:41、DSDE118=11-23 17:27、DSDE119=11-23 18:30、DSDE122=11-21 23:10、RealtimePoll=11-24 09:41）；DE065-BMonitor=Disabled→"跳过延迟判定"不误报；DSDE122 月任务 59.9h 延迟按 744h 周期判=INFO（统一阈值会误报） |
| R-2 进程命令行匹配 | ✅ | `进程 RealtimePoll 存活（PID [22800]）`= 真实进程（python.exe scripts/rt_realtime_poll.py --loop，PowerShell 独立核证命令行一致）；DSDE116-Sampler 采样运行中命中 PID 18972；required=false 不误报 |
| R-3 DataFreshness 真连库 | ✅ | 输出真实数值非占位：实时库心跳 `latest trade_date=2026-11-24，总行数=8184`；写入增量 `最新 ingested_at=11:04:47（0.3 分钟前）`；`stock_disclosure_schedule.as_of=2026-11-23 17:27:09`、`stock_daily.trade_date=2026-11-20`、资金流表=2026-11-23——全部 `file:...?mode=ro` 只读 |
| R-4 L2 六项 | ✅ | 每项真实数值：①单轮样本 43 行 ②覆盖率 3/3=100% ③DSDE118 最近 run 375 行 change>0 共 74 ④S5 通过率 100%（375/375）⑤RT 覆盖率 2729/2728=100% ⑥最新批次 27 行全部 realtime 源无降级 |
| R-5 去重 | ✅ | 同一 WARNING（stock_daily 滞后）连续 3 次触发：第 1 次 ⚠️ 放行、第 2/3 次 🔇 去重；`last_alert_data_freshness_check_table_stock_daily.txt` 落盘仅记首次时间；JSONL 日志 `suppressed` 标记可查 |

**自测**：`scripts/monitor_tasks_selftest.py` **41/41 通过**（原 17 项保留 + 新增问题 A~E 回归 24 项，全部 substantive assert；见 `data/dsde154/selftest_output.txt`）。

**实跑汇总**：`--once` 26 项检查 **25/26 通过**；唯一 WARNING=`stock_daily.trade_date 最新=2026-11-20（滞后 2 个工作日）`——**真信号非噪音**（日线入库滞后属实，恰是派单所说"漏真问题"的反面教材转正），保留告警交 PM 裁定。

## 二、实现要点

1. **R-1**：`Get-ScheduledTask` 只用于枚举任务，每个任务再调 `Get-ScheduledTaskInfo` 取 LastRunTime/LastTaskResult（根因=前者对象无可靠 LastRunTime 属性）；`Year -le 1901` 判空值；延迟阈值 YAML 按任务各配 `warn_gap_hours/crit_gap_hours`（RealtimePoll/DSDE116/DSDE119/Guard=24/30、DSDE118 周一三五=74/78、DSDE122 月度=744/800）；State=Running 超 30 分钟且非交易时段（09:25-15:05）→ 卡死告警；Disabled 跳过。
2. **R-2**：按**命令行** contains/regex 匹配（业务进程名恒为 python.exe，按名匹配必死）；YAML 改 `rt_realtime_poll.py`（required）+ `dsde116_live_sampler.py`（非必需短进程）；命中输出 PID 证据。
3. **R-3**：`_sqlite_readonly()` 统一 `file:...?mode=ro` + `timeout=10`（busy_timeout，实测被 RealtimePoll 写方瞬时锁住时自动重试成功）；两项 L1 核心心跳真落地：交易日 `latest trade_date==今天`、交易时段 `max(ingested_at)` 距今 <5 分钟。
4. **R-4**：新增 `l2_business_metrics` 检查器（第 8 个），六项判定逻辑全部临时库/临时文件回归验证（正例+反例双向 assert）；阈值 `coverage_min_ratio/s5_min_pass_rate/rt_coverage_min_ratio/rt_degrade_max_ratio` YAML 热改。
5. **R-5**：`data/monitor/last_alert_{task}_{metric}.txt`（命名按派单原文）；`should_alert()` 仅对 warning/critical 生效，info 只落日志；窗口 `global.alert_dedup_minutes: 30` 热改。
6. **附带修正**：原 `run_once()` 对每个 checker **调了两次 `check()`**（重复执行+重复落日志），一并修复。

## 三、保留项（未推翻）

7 检查器骨架（现 8 个）、ConfigWatcher 热加载、StateManager（key 统一 hash 化）、NOTIFY_CMD 预留、`--once/--daemon/--task` 三模式、通用运维四件套（磁盘/DB 大小/日志错误率/内存）。

## 四、硬边界自查

- ✅ 业务代码零改动：`rt_realtime_poll.py`（mtime 11-22）、`dsde116_live_sampler.py`（11-23）、`dsde118_disclosure_scheduler.py`（11-23 09:52，DS-DE-151 交付）均早于本次返工时段
- ✅ 生产库零写入：`md5 data/fusiontrader.db` before=`after`=`7620ac73c05de56d2b960b88a63bd00b`（自取实测，与派单锚点一致；`data/dsde154/prod_db_md5_before/after.txt`）
- ✅ 连库一律 `mode=ro`（实时库+生产库全部只读 URI）
- ✅ 不装包（仅标准库+psutil+yaml）、不常驻（`--once` 短进程）、业务计划任务未动
- ✅ 阈值全部 YAML 热改，无写死

## 五、交付物清单

1. `scripts/monitor_tasks.py`（返工版，R-1~R-5 + run_once 双调修正）
2. `config/monitor_tasks.yaml`（任务级周期阈值 + 真实进程标识 + L2 六项阈值 + alert_dedup_minutes）
3. `scripts/monitor_tasks_selftest.py`（41/41，含 A~E 回归 24 项）
4. `data/monitor/logs/monitor_20261124.jsonl`（实跑全量日志，含 suppressed 标记）
5. `data/monitor/last_alert_*.txt`（去重状态实证）
6. `data/dsde154/`：`selftest_output.txt`、`once_run_output.txt`、`once_run_final.txt`、`dedup_evidence.txt`、`prod_db_md5_before/after.txt`、`recon.txt`
7. 本交付件

## 六、遗留与上报

- **真信号上报**：`stock_daily.trade_date` 最新停在 2026-11-20（滞后 2 个工作日），日线入库链路疑似停更——监控按预期告警，处置属业务侧，请 PM 转派。
- 计划任务注册：监控自身如需周期化（如每 5 分钟 `--once`），复用原 `register_monitor_task.ps1` 由 PM/用户决定，本单未擅自新建计划任务。
- 法定节假日 `weekday()<5` 粗判会在调休上班日误报"交易日无当日数据"；精确化需接交易日历（加依赖，超出本单"不装包"边界），如实标注。

---

*落盘时间：2026-11-24 11:1x，数据工程 DE-184*
