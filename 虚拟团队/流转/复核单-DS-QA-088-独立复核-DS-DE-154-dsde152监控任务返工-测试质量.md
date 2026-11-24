# 复核单 · DS-QA-088 · 独立复核 DS-DE-154（DS-DE-152 监控任务返工：L1 存活探针修正 + L2 业务指标补齐 + 去重）· 测试/质量

- **派单**：PM-525（项目经理，2026-11-24 11:2x）
- **承接**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
- **单号**：DS-QA-088（QA 段前最大 087→088、全库前缀查重=0、`pre_dispatch_check.sh DS-QA-088` 三源一致放行）
- **复核对象**：交付件 `交付-DS-DE-154-dsde152监控任务返工L1存活探针修正与L2业务指标补齐与去重-数据工程.md`（mtime 11:1x，台账 DE-184）+ `scripts/monitor_tasks.py`（返工版）+ `config/monitor_tasks.yaml` + `scripts/monitor_tasks_selftest.py` + `data/monitor/`（实跑证据）+ `data/dsde154/`（7 件取证）
- **派单依据**：派单-DS-DE-154（PM-520）、来源＝DS-DE-152 PM-519 粗评不放行退回（问题 A~E）
- **复核性质**：**全量 R11**（核心探测逻辑重做 + 新增检查器 + 新增单测，涉及生产环境探测代码）

---

## 一、必答项（逐项独立验证）

### C-1（核心）R-1 心跳权威读法、零误报
- **现状**：交付件称 7 个 FusionTrader-* 业务任务全部报 INFO、零"从未运行"；改用 `Get-ScheduledTaskInfo` 读 LastRunTime/LastTaskResult；延迟按各任务触发周期分别判（RealtimePoll/DSDE116/DSDE119/Guard=24/30、DSDE118 周一三五=74/78、DSDE122 月度=744/800）；补 Running>30min 非交易时段卡死判定；Disabled 跳过。
- **独立验证**：
  1. 读 `scripts/monitor_tasks.py` 心跳检查器代码，确认权威读法＝`Get-ScheduledTaskInfo`、延迟阈值按任务级 YAML 配置（非统一固定阈值）；
  2. 跑 `--once` 实跑（或复核交付件实跑取证 `data/dsde154/once_run_final.txt`），确认 7 个业务任务**无"从未运行"误报**、LastRunTime 与 `Get-ScheduledTaskInfo` 实查一致；
  3. 确认 Disabled 任务（DE065-BMonitor）不误报、月任务（DSDE122）按 744h 周期判延迟不误报；
  4. 反向验证：核对阈值 YAML 确为任务级配置（`warn_gap_hours/crit_gap_hours` 逐任务）。

### C-2（核心）R-2 进程命令行匹配真实业务进程
- **现状**：交付件称按命令行 contains/regex 匹配 `rt_realtime_poll.py`，命中 PID 22800；DSDE116 采样器（required=false）运行期命中 PID 18972。
- **独立验证**：
  1. 独立 `Get-CimInstance Win32_Process` 实查命令行含 `rt_realtime_poll.py` 的 python.exe 进程，确认存活与 PID；
  2. 读 `ProcessAliveChecker` 代码，确认匹配逻辑按命令行（非固定进程名）；
  3. 读 YAML 进程配置，确认真实进程标识（`rt_realtime_poll.py` required、`dsde116_live_sampler.py` 非必需）；
  4. 确认 `--once` 实跑对存活进程报 INFO/PASS 而非恒 CRITICAL。

### C-3（核心）R-3 DataFreshness 真连库、真实数值
- **现状**：交付件称 `DataFreshnessChecker` 真正实现 `mode=ro` 只读连库；实时库心跳（latest trade_date=2026-11-24、8184 行）+ 写入增量（ingested_at 0.3 分钟前）；三表新鲜度真实数值。
- **独立验证**：
  1. 读代码确认连库为 `file:...?mode=ro` + `PRAGMA query_only=ON`/`query_only`（无写路径）；
  2. **独立实查**：mode=ro 连 `data/store_sys_realtime.db` 复算 `realtime_daily_snapshot` 最新 trade_date/行数/max(ingested_at)，与交付件数值一致；
  3. 确认无占位文案"（需实现数据库查询）"残留；
  4. 确认 busy_timeout 重试逻辑在位（防 RealtimePoll 写方瞬时锁）。

### C-4（核心）R-4 L2 六项业务指标真实输出
- **现状**：交付件称六项全部真实数值：①DSDE116 单轮样本 43 行 ②覆盖率 3/3=100% ③DSDE118 最近 run 375 行 change>0 共 74 ④S5 通过率 100%（375/375）⑤RT 覆盖率 2729/2728=100% ⑥最新批次 27/28 行全 realtime 无降级。
- **独立验证**：
  1. 读 `l2_business_metrics` 检查器代码，六项判定逻辑逐项审读（阈值是否 YAML 热改）；
  2. 复核实跑输出（`data/dsde154/once_run_final.txt` L2 六项行），数值与交付件一致；
  3. 每项独立复算：读对应数据源（samples jsonl / stock_disclosure_schedule / realtime_daily_snapshot）验证数值真实；
  4. 确认阈值 `coverage_min_ratio/s5_min_pass_rate/rt_coverage_min_ratio/rt_degrade_max_ratio` 在 YAML 可热改。

### C-5（核心）R-5 去重机制真实生效
- **现状**：交付件称 30 分钟去重；同一 WARNING 连续 3 次触发仅第 1 次放行、第 2/3 次 suppressed；`last_alert_{task}_{metric}.txt` 落盘。
- **独立验证**：
  1. 读 `should_alert()` 与去重状态读写代码，确认机制（窗口 30 分钟、仅 warning/critical 生效、info 只落日志）；
  2. 复核实跑 JSONL 日志（`data/monitor/logs/monitor_20261124.jsonl`）的 `suppressed` 标记；
  3. 独立触发同异常 3 次（或用自测回归用例），确认仅 1 条有效告警；
  4. 确认去重状态文件落盘命名与派单原文一致（`data/monitor/last_alert_{task}_{metric}.txt`）。

### C-6 零写生产库 + 边界未越
- 跑监控（`--once`）前后 `md5sum data/fusiontrader.db` 应一致＝`7620ac73c05de56d2b960b88a63bd00b`（本单全程只读，复核亦只读）；
- 业务代码零改动：`scripts/rt_realtime_poll.py`（11-22）、`scripts/dsde116_live_sampler.py`（11-23）、`scripts/dsde118_disclosure_scheduler.py`（11-24 09:52）mtime 均早于本次返工交付时段；
- 业务计划任务触发器未动；未装包；未常驻；slde094/registry/l4 表未碰；
- 自测独立复跑：`scripts/monitor_tasks_selftest.py` 预期 **41/41**（含问题 A~E 回归 24 项 substantive assert，逐用例读断言非假绿）。

### C-7（PM-525 追加探测点）附带修正与遗留上报
- **附带修正**：交付件称原 `run_once()` 对每个 checker 调两次 `check()`（重复执行+重复落日志）已修复——请读代码确认只调一次；
- **真信号上报**：`stock_daily.trade_date` 最新=2026-11-20（滞后 2 个工作日）为监控告警的**真信号**（日线入库链路疑似停更），处置归业务侧（PM 另转派），本单不处理但须确认该告警保留且非误报；
- **遗留标注**：法定节假日 `weekday()<5` 粗判会在调休上班日误报——交付件已如实标注，请确认边界声明清晰。

---

## 二、CAVEAT 提示（交付件 §六 已登记，复核需覆盖）

1. **监控自身计划任务注册**：如监控需周期化（每 5 分钟 `--once`），复用 `register_monitor_task.ps1` 由 PM/用户决定，本单未擅自新建计划任务——请确认边界声明清晰；
2. **真信号处置归业务侧**：`stock_daily` 滞后告警的处置（日线入库链路排查）不在本单范围，请确认复核边界不越。

---

## 三、可复跑命令

```bash
# 1. 自测独立复跑（预期 41/41）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" scripts/monitor_tasks_selftest.py

# 2. --once 实跑（预期 25/26，唯一 WARNING=stock_daily 滞后真信号）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" scripts/monitor_tasks.py --once

# 3. 心跳权威读法实查（应与 --once 输出 LastRunTime 一致）
powershell -NoProfile -Command "Get-ScheduledTaskInfo -TaskName 'FusionTrader-*' | Select TaskName, LastRunTime, LastTaskResult"

# 4. 真实进程命令行实查
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? { $_.CommandLine -like '*rt_realtime_poll.py*' } | Select ProcessId, CommandLine"

# 5. 实时库真实数值独立复算（应=trade_date 2026-11-24 / 8184 行 / ingested_at 近时）
#    sqlite3 mode=ro: SELECT MAX(trade_date), COUNT(*) FROM realtime_daily_snapshot

# 6. 零写库（跑监控前后一致=7620ac73…）
md5sum data/fusiontrader.db

# 7. 去重状态与日志
ls -l data/monitor/last_alert_*.txt && grep -c suppressed data/monitor/logs/monitor_20261124.jsonl

# 8. 边界 mtime
stat -c "%y %n" scripts/rt_realtime_poll.py scripts/dsde116_live_sampler.py scripts/dsde118_disclosure_scheduler.py
```

---

## 四、边界声明

- 本复核全程只读（SQL `mode=ro` + `PRAGMA query_only=ON`；不跑 `--daemon` 常驻；不动计划任务设置；不改任何代码/配置/交付件）；
- 未造数（R1）；未改他人回合；未起子代理；未判 gate/admission/OOS/registry/资产；
- **本复核不构成守门人 admitted 裁定**；`stock_daily` 滞后真信号的处置归属（业务侧另单）不在本复核范围。

---

## 五、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-088-独立复核-DS-DE-154-dsde152监控任务返工-测试质量.md`（首屏「产出会话：测试/质量」+ 三档总评）
- 取证：`data/dsqa088/`
- 台账回合：QA 段自取号（落盘前 grep 实际最大，撞号报 PM）

---

*派单时间：2026-11-24 11:2x，PM-525*
