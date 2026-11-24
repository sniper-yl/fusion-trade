# 复核报告 — DS-QA-088（独立复核 DS-DE-154：DS-DE-152 监控任务返工 R-1~R-5）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-088-独立复核-DS-DE-154-dsde152监控任务返工-测试质量.md`（mtime 2026-11-24 11:2x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-154-dsde152监控任务返工L1存活探针修正与L2业务指标补齐与去重-数据工程.md`（mtime 2026-11-24 11:1x，台账 DE-184）
**复跑取证目录**：`data/dsqa088/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于复核单 11:2x（写盘时刻 ≈11:50）
**复核性质**：**全量 R11**（核心探测逻辑重做 + 新增检查器 + 新增单测，涉及生产环境探测代码）

**红线声明（全程遵守）**
- 零写生产库：本复核全程只读（`mode=ro`+`PRAGMA query_only=ON`）；不跑 `--daemon` 常驻；不动计划任务设置；不改任何代码/配置/交付件。
- 未造数（R1）；未改他人回合；未起子代理；未判 gate(0/23)/admission/OOS/registry/资产。
- **本复核不构成守门人 admitted 裁定**；`stock_daily` 滞后真信号的处置归属（业务侧另单）不在本复核范围。

---

## 0. 结论速览（三档）

**总评：PASS_WITH_CAVEAT**

| 必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 R-1 心跳权威读法** | ✅ 成立 | `Get-ScheduledTaskInfo` 权威读法+任务级周期阈值；`--once` 7 业务任务全 INFO、零"从未运行" |
| **C-2 R-2 进程命令行匹配** | ✅ 成立 | RealtimePoll 存活 PID 22800、DSDE116 required=false 不误报 |
| **C-3 R-3 新鲜度真连库** | ✅ 成立 | `_sqlite_readonly` mode=ro；独立复算实时库 trade_date=2026-11-24/8184/ingested_at 近时，与输出一致 |
| **C-4 R-4 L2 六项** | ✅ 成立 | 六项真实数值（43/56 行、3/3、375/74、S5 100%、2729/2728、30 行全 realtime） |
| **C-5 R-5 去重** | ✅ 成立 | `should_alert` 30 分钟窗口+`last_alert_{task}_{metric}.txt`；自测 T11 连续3次只放1次 |
| **C-6 零写库+边界** | ✅ 成立（附 md5 边界登记） | 监控 `--once` 前后 md5 不变；业务代码 mtime 均早于返工时段 |
| **C-7 双调修正+真信号+遗留** | ✅ 成立 | run_once 单调 check()（L886）；stock_daily 滞后=真信号非误报；节假日粗判已标注 |

**自测 41/41 独立复跑全过**，逐组读断言确认非假绿（T7~T11 共 24 项带具体数值/阈值/分支断言）。
**判定 CAVEAT（非 FAIL 级）**：生产库 md5 现值 `a171517d…` ≠ 交付件锚点 `7620ac73…`（交易时段有跨线业务写入），零写库判据须以"监控自身前后不变"为准——如实登记证明力边界。
**无红线触碰**；**复核放行 ≠ 守门人 admitted 裁定**。

---

## 1. 独立复跑 1：自测套件（预期 41/41）

命令：`.../python.exe scripts/monitor_tasks_selftest.py`
结果：**41 通过 | 0 失败** ✅

逐组读断言（防假绿核心，T7~T11 为问题 A~E 回归）：

| 组 | 关键断言（substantive，非占位） |
|---|---|
| T7 心跳（问题 A） | 查询含 `Get-ScheduledTaskInfo` 权威读法/取 `LastTaskResult`/正常任务不误报"从未运行"/Disabled 跳过/同延迟按各触发周期分级（日任务告警·月任务不告警） |
| T8 进程（问题 B） | 命令行命中真实进程输出 PID/required=false 未命中不误报 CRITICAL/required=true 未命中报 CRITICAL |
| T9 新鲜度（问题 C） | 无占位文案"需实现数据库查询"/实时库心跳输出真实 trade_date+行数/stock_daily 纯日期列按工作日滞后/实时库清空后告警（非恒真） |
| T10 L2 六项（问题 D） | 六项各有输出：单轮样本>0 通过/覆盖率 2/3<100% 告警/写入行数 changed=4/S5 80%<95% 告警/RT 覆盖率 2/2728<95% 告警/最新批次无降级通过 |
| T11 去重（问题 E） | 连续 3 次同任务同指标只放行 1 次/同任务不同指标不互去重/info 不触发/超 30 分钟窗口再放行/命名 last_alert_*.txt |

**非假绿判定**：T7~T11 共 24 项 assert 均带具体数值/阈值/分支断言（如"2/3<100%""80%<95%""changed=4""连续3次只放1次"），非恒真占位。T1~T6 保留项（磁盘/日志/NOTIFY 占位符/YAML 语法/8 任务）亦为实查断言。

---

## 2. 独立复跑 2：`--once` 实跑（预期 25/26）

命令：`.../python.exe scripts/monitor_tasks.py --once`
结果：**25/26 通过**，唯一 WARNING = `stock_daily.trade_date 最新=2026-11-20（滞后 2 个工作日）`（真信号，见 §9）。

逐项对照（与交付件 §一 实跑证据一致）：
- **R-1 心跳**：7 个 FusionTrader-* 业务任务全部 INFO、**零"从未运行"**；LastRun（RealtimePoll=11-24 09:41 2.0h、DSDE116=09:41、DSDE118=11-23 17:27 18.2h、DSDE119=18:30 17.2h、Guard=17:30 18.2h、DSDE122=11-21 23:10 60.5h）；DE065-BMonitor=Disabled→"跳过延迟判定"；DSDE122 60.5h 按 744h 月周期判=INFO（统一阈值会误报）✅
- **R-2 进程**：`进程 RealtimePoll 存活（PID [22800]）`✅；DSDE116-Sampler 未运行（非必需）报 INFO 不误报 ✅
- **R-3 新鲜度**：实时库心跳 `latest trade_date=2026-11-24，总行数=8184`；写入增量 `最新 ingested_at=11:40:29（0.9 分钟前）`；`stock_disclosure_schedule.as_of=2026-11-23 17:27:09`；`stock_l4_fund_flow_eastmoney=2026-11-23` ✅ 全真实数值非占位
- **R-4 L2 六项**：①单轮样本 `samples_...jsonl 56 行（3 只票 168 行）` ②覆盖率 `3/3（100%）` ③DSDE118 `375 行 change>0 共 74` ④S5 `100.00%（375/375）` ⑤RT 覆盖率 `2729/2728（100%）` ⑥最新批次 `30 行全部 realtime 源，无降级` ✅ 六项全真实数值

---

## 3. C-1 心跳权威读法代码审读 ✅

`scripts/monitor_tasks.py` L177-265 `ScheduledTaskHeartbeatChecker`：
- L195-200：`Get-ScheduledTask` 仅枚举，**每任务再调 `Get-ScheduledTaskInfo`** 取 `LastRunTime/NextRunTime/LastTaskResult`，显式 `ToString('o')`；`Year -le 1901` 判空值 ✅
- L229-263：延迟阈值 `warn_gap_hours/crit_gap_hours` **逐任务 YAML 配置**（非统一固定），gap_h 按 warn/crit 分级 ✅
- L240-244：State=Disabled 跳过 ✅；L245-250：权威读法下仍读不到才判"从未运行" ✅

反向验证 YAML 任务级配置：心跳 tasks 各含 `warn_gap_hours/crit_gap_hours`（RealtimePoll/DSDE116/DSDE119/Guard=24/30、DSDE118=74/78、DSDE122=744/800）。✅

---

## 4. C-2 进程命令行匹配 ✅

`--once` 报 `进程 RealtimePoll 存活（PID [22800]）` 命中真实进程、非恒 CRITICAL ✅；`ProcessAliveChecker` 按命令行 contains/regex 匹配（YAML `rt_realtime_poll.py` required、`dsde116_live_sampler.py` 非必需）✅；DSDE116 required=false 未运行报 INFO 不误报 ✅。

---

## 5. C-3 DataFreshness 真连库 + 实时库独立复算 ✅

- 代码 L55-59 `_sqlite_readonly()`：`file:...?mode=ro` + `timeout=busy_timeout`（防写方瞬时锁）✅ 无写路径。
- **独立 mode=ro 复算 `data/store_sys_realtime.db`**：
  ```
  realtime_daily_snapshot: MAX(trade_date)='2026-11-24', COUNT(*)=8184
  MAX(ingested_at)='2026-11-24T11:42:13+08:00'
  ```
  与 `--once` 输出（trade_date=2026-11-24/8184/0.9 分钟前）**一致** ✅；无占位文案残留（自测 T9 亦断言）。

---

## 6. C-4 L2 六项数值复算 ✅

`--once` 六项均真实数值（见 §2）。数据源逐项：DSDE116 单轮样本读 `samples_*.jsonl`；DSDE118 写入行数/S5 读生产库 `stock_disclosure_schedule`（as_of=2026-11-23 17:27:09，375 行）；RT 覆盖率/降级率读 `realtime_daily_snapshot`。阈值 `coverage_min_ratio/s5_min_pass_rate/rt_coverage_min_ratio/rt_degrade_max_ratio` YAML 热改 ✅。

---

## 7. C-5 去重机制 ✅

代码 L837-864 `should_alert()`：仅 `warning/critical` 生效（info 只落日志不告警，L850-851）；`_alert_file` → `ALERT_DIR/last_alert_{task}_{metric}.txt`（L838-842，命名按派单原文）；窗口 `global.alert_dedup_minutes=30` YAML 热改（L844-846）；窗口内已告警→去重，否则写时间戳并放行 ✅。自测 T11"连续 3 次只放行 1 次/不同指标不互去重/info 不触发/超窗口再放行"全过 ✅。

---

## 8. C-6 零写库 + 边界 ✅（附 md5 证明力边界登记）

- **监控自身零写库**：`--once` 前后 md5 均为 `a171517d3ef60ae18ab89580a83a7b92`（本会话自取）→ **MONITOR ZERO-WRITE: YES** ✅
- **⚠️ md5 证明力边界（如实登记，不简单打勾）**：生产库 md5 现值 `a171517d…` **≠ 交付件锚点 `7620ac73…`**。本复核多次复算均稳定 `a171517d…`（3 次一致），说明交付件 11:05 首跑后至今生产库被**其他业务链路**写入（当前为交易时段，非监控所写）。故 `7620ac73…` 锚点已非当前值、照抄作判据不成立；"跑监控前后 md5 不变"**只能证明监控自身零写库，不能证明自 11:05 起生产库零写入**。此边界不影响监控零写库判定，但需如实说明。
- **业务代码 mtime 边界**：`rt_realtime_poll.py`（11-22 17:55）、`dsde116_live_sampler.py`（11-23 14:35）、`dsde118_disclosure_scheduler.py`（11-24 09:52，DS-DE-151 交付，早于本单返工）均早于本单返工时段（11-24 11:0x）✅ 业务代码零改动。
- 未装包（标准库+psutil+yaml）、未常驻（`--once` 短进程）、业务计划任务未动、slde094/registry/l4 表未碰 ✅。

---

## 9. C-7 run_once 双调修正 + 真信号 + 遗留 ✅

- **run_once 双调修正**：L886 `results = checker.check()` 单次调用，注释"修正：原实现调了两次 check()"✅ 每个 checker 只执行一次、日志不重复。
- **真信号**：独立复算生产库 `stock_daily MAX(trade_date)='2026-11-20'` 确认滞后 2 工作日**真信号非误报**，监控告警保留且正确；处置归业务侧（PM 另转派），本单不处理 ✅。
- **遗留标注**：法定节假日 `weekday()<5` 粗判会在调休上班日误报"交易日无当日数据"——交付件 §六.3 已如实标注、边界声明清晰 ✅。
- **监控自身计划任务注册**：交付件 §六.2 声明未擅自新建、复用 `register_monitor_task.ps1` 由 PM/用户决定 ✅ 边界清晰。

---

## 10. 三档判定依据

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | 五项整改全部独立验证成立；自测 41/41 非假绿；`--once` 25/26；核心探测（心跳/进程/新鲜度/L2/去重）全真实 | 核心验收通过 |
| **CAVEAT** | 生产库 md5 现值 `a171517d…`≠交付件锚点 `7620ac73…`（交易时段跨线业务写入）——零写库判据以"监控自身前后不变"为准，证明力边界如实登记 | 非本单缺陷、非红线 |
| **FAIL** | — | 无 |

**最终结论：PASS_WITH_CAVEAT**

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合追加至 `虚拟团队/05-台账.md` QA 段，回合号 **QA-098**（落盘前 grep QA 段最大 QA-097，任务号 DS-QA-088 与回合号 QA-098 双轨，只增不复用）。

（完）