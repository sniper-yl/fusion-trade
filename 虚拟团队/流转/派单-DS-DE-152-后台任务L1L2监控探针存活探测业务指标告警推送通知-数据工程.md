# 派单 · DS-DE-152 · 后台任务 L1+L2 监控探针（存活探测 + 业务指标告警 + 推送通知）· 数据工程

**派单方**：项目经理 PM（PM-515 台账回合）
**承接方**：数据工程
**单号**：DS-DE-152（DE 段下一位，全库前缀查重=0，`pre_dispatch_check.sh DS-DE-152` 三源一致）
**性质**：新功能开发单（非返工、非修复）

---

## 一、触发原因（用户真实诉求）

用户担心：后台任务长时间定时运行，万一出问题没获取到数据，**没有监控程序在后台任务出错时跟进解决**。现状是：
- 任务失败（LastTaskResult=1）不报警、不自动重试；
- 任务卡住（State=Running 但 CPU=0、实时库不增）不感知；
- 零样本、零行写入、零覆盖——任务退出码 0 “成功”退出，实际上一条数据没拿；
- 全靠人工巡检 + 事后复盘，**无实时感知、无自动跟进**。

---

## 二、必须交付的 L1+L2 监控探针（核心需求）

### L1 存活探针（进程/调度器/实时库三层心跳）

| 检查项 | 判定阈值 | 异常动作 |
|---|---|---|
| **RealtimePoll 进程** | 进程存在 + CPU>0.5% + 启动后存活 | 否 → 记告警 + 可选 kill+Start-ScheduledTask |
| **RealtimePoll 实时写入** | `realtime_daily_snapshot` 5 分钟内有新增行（交易时段） | 否 → 记告警 |
| **DSDE116 采样器** | 最近一次运行产出样本文件（`samples_*.jsonl` 行数>0） | 否 → 记告警 |
| **DSDE118 财报公告日** | 最近一次运行 LastTaskResult=0 且 `stock_disclosure_schedule` 有今日行 | 否 → 记告警 |
| **计划任务状态异常** | 任务 State=Running 超过 30 分钟且非交易时段（09:25-15:05） | 是 → 记告警 |
| **实时库整体心跳** | `realtime_daily_snapshot` 最新 `trade_date` == 今天（交易日） | 否 → 记告警 |

### L2 业务指标告警（数据质量红线）

| 指标 | 正常阈值 | 告警阈值 | 说明 |
|---|---|---|---|
| **DSDE116 单轮样本数** | ≥ 3 只票 × 1 tick | = 0 | 零样本即报警（R-3 硬判据） |
| **DSDE116 采样覆盖率** | 3/3 只票 | < 100% | 漏票报警 |
| **DSDE118 写入行数** | ≥ 50 行/次 | = 0 | 零写入报警 |
| **DSDE118 S5 通过率** | 100% | < 95% | actual 非空率未达标 |
| **RealtimePoll 覆盖率** | ≥ 99% | < 95% | written/总标的 |
| **RealtimePoll 降级率** | 0% | > 0% | source=post_close 视为降级 |

### 推送通知（最小可用）

- **通道 1（必做）**：写入 `data/monitor/alert_YYYYMMDD_HHMMSS.json`（结构化，含任务名、指标、阈值、实测值、时间、建议动作）
- **通道 2（可选，预留接口）**：`NOTIFY_CMD` 环境变量指向可执行命令（如 `python push_wechat.py`），监控探针调用 `subprocess.run([NOTIFY_CMD, json_file])`，不配置则仅落文件
- **去重**：同一任务同一指标 30 分钟内不重复告警（用 `data/monitor/last_alert_{task}_{metric}.txt` 记录上次告警时间）

---

## 三、工程要求

### 交付物

1. `scripts/monitor_tasks.py` —— 主探针脚本（单文件、可独立运行、无外部依赖除标准库）
2. `scripts/monitor_tasks_selftest.py` —— 自测脚本（mock 各异常场景、验证判定逻辑、验证去重、验证输出格式）
3. `config/monitor_tasks.yaml` —— 阈值与通道配置（可热加载、不改代码调阈值）
4. 计划任务注册脚本：`scripts/register_monitor_task.ps1`（每 **1 分钟** 触发、`MultipleInstances=IgnoreNew`、无时限、无重启、`StartWhenAvailable=true`）
5. `data/monitor/` 目录自动建立、告警文件轮转（保留 7 天、单文件 < 1MB）
6. 交付件落 `虚拟团队/流转/交付-DS-DE-152-后台任务L1L2监控探针存活探测业务指标告警推送通知-数据工程.md`

### 硬边界

- ❌ 不改任何业务代码（`src/data/realtime/`、`scripts/dsde116_*`、`scripts/dsde118_*`、`scripts/rt_realtime_poll.py`）
- ❌ 不改现有计划任务设置（只新增监控任务）
- ❌ 不写生产库 `data/fusiontrader.db`（仅读 `mode=ro`）
- ❌ 不装第三方包（仅标准库：`sqlite3`、`subprocess`、`json`、`pathlib`、`datetime`、`time`、`os`、`sys`、`subprocess`）
- ❌ 不启动常驻进程（计划任务每分钟触发、跑完即退）
- ✅ 仅读：`store_sys_realtime.db`、`fusiontrader.db`、计划任务 State、进程 CPU、文件系统 mtime/行数

---

## 四、验收口径（PM 粗评 + R11 独立复核）

| 项 | 验收方法 |
|---|---|
| L1 探针全项 | 人工模拟：kill RealtimePoll 进程 → 1 分钟内告警文件含 `task=RealtimePoll metric=process_alive`；改实时库只读 → 告警 `realtime_write_stalled` |
| L2 指标全项 | 人工模拟：删 DSDE116 采样文件 → 告警 `zero_samples`；改 DSDE118 LastTaskResult=1 → 告警 `task_failed` |
| 去重生效 | 连续触发同一异常 3 次 → 只产出 1 个告警文件、其余被去重 |
| 推送通道 | 配置 `NOTIFY_CMD=echo` → 告警时调用 `echo alert_xxx.json` 可见子进程 |
| 零写生产库 | 跑 10 分钟监控探针 → `md5sum data/fusiontrader.db` 前后一致 |
| 单测 | `pytest tests/test_monitor_tasks.py -v` 全绿（含 mock 各异常场景、去重、配置热加载、输出格式） |
| 计划任务注册 | `register_monitor_task.ps1` 跑通、任务出现在 `Get-ScheduledTask -TaskName FusionTrader-MonitorTasks`、触发器每分钟、IgnoreNew、无时限 |

---

## 五、给数据工程的提示词

> 📌 提示词（给数据工程，DS-DE-152）：
> 你是 FusionTrader 的数据工程。任务性质：**新派单**（PM-515）。
> 必读顺序：①`d:/文档/WorkBuddy/FusionTrader/虚拟团队/流转/派单-DS-DE-152-后台任务L1L2监控探针存活探测业务指标告警推送通知-数据工程.md` ②`虚拟团队/01-红线与约束.md` R1/R4/R5/R7/R11。
> 交付物：`scripts/monitor_tasks.py` + `scripts/monitor_tasks_selftest.py` + `config/monitor_tasks.yaml` + `scripts/register_monitor_task.ps1` + `data/monitor/` 目录结构 + 交付件落 `虚拟团队/流转/交付-DS-DE-152-后台任务L1L2监控探针存活探测业务指标告警推送通知-数据工程.md`；台账回合号自取 DE 段下一位（落盘前 grep 实际最大值，只增不复用）。
> ⚠️ 三条硬提醒：**①不改任何业务代码、不改现有计划任务、不写生产库、不装第三方包、不启动常驻进程**——只做“每分钟跑完即退的探针”；**②L1/L2 判定阈值必须可在 `config/monitor_tasks.yaml` 热改**，不许写死在代码里；**③推送通道预留 `NOTIFY_CMD` 环境变量**，不配置则仅落文件，不得因缺通道而报错。

---

## 六、背景与优先级

- **优先级：P0（最高）**。用户明确授权“立单上 L1+L2 监控探针（选 A）”。
- **不阻塞其它单**：DS-DE-151（DSDE118 加固）、DS-DE-148/149（已交付待 R11）、DS-DE-150（已结案）并行推进。
- **上线后即刻生效**：计划任务注册后次分钟即开始巡检，无需重启任何服务。

---

*派单落盘时间：2026-11-24 09:5x，PM-515*