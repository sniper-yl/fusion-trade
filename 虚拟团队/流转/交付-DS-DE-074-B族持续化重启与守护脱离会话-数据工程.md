# 交付：DS-DE-074 · B 族抓取持续化重启（守护脱离会话，解决二次停摆）（数据工程）

> **单号**：DS-DE-074（系统线数据工程段，前最大 DS-DE-073）
> **索引**：#215
> **台账回合**：DE-079（数据工程段，前最大 DE-078，独立递增；派单回合 PM-286）
> **承接角色**：数据工程
> **交付时间**：2026-11-18 10:0x
> **触发**：用户 2026-11-18 09:3x 两问拍板「立即派重启单 / 按先例不派测试复核」→ 派单 `派单-DS-DE-074-B族持续化重启与守护脱离会话-数据工程.md`（PM-286/#215）。根因＝守护靠会话 background task、随回合结束被回收。
> **📌 提示词见派单会话正文（本件为执行交付，提示词未落盘）**
> **状态**：✅ **已交付·待 PM 粗评 + 跨会话验证**（B 族为持续性任务，按 DS-DE-065 先例不派测试/质量复核）

---

## 一、执行摘要（核心结论）

**守护已改为「脱离会话」常驻方式（方案 A：Windows 计划任务托管）**，并从 done=278,240 断点续跑（不重头）。进程树完整验证：**B族(9140) → monitor(6724) → svchost.exe -k netsvcs -p -s Schedule（Task Scheduler 服务）**——整个进程树由系统服务托管，**完全脱离 WorkBuddy 会话**，与上一轮「会话后台任务」有本质区别。done 已连续推进（278,240→278,440→278,640）。

| 派单任务 | 结果 | 证据 |
|---|---|---|
| ① 停摆确认 | pid 25812 已死；断点 done=**278,240**（80.24%） | `Get-Process -Id 25812`=null、`progress_b.json` |
| ② baostock 探测 | **可达**：login 0.62s + `query_profit_data(sh.600000,2024,Q4)` pubDate=2025-03-29 + logout（同款探测，禁 query_stock_basic） | `data/de065/probe_login_de074.txt` |
| ③ **守护脱离会话** | **方案 A 落地**：计划任务 `FusionTrader-DE065-BMonitor` 注册 + 立即启动；monitor 父进程=**svchost.exe -s Schedule**（Task Scheduler 服务） | `Register-ScheduledTask`/`Get-ScheduledTask` 输出、进程树 CIM 查询 |
| ④ 断点续跑新 pid | **pid=9140**、重启时间 09:48:11、初始 done=**278,240**（不重头、0 孤儿） | `baostock_monitor.log` 09:48:11、monitor_state `b_pid=9140` |
| ⑤ 采样监控 | done **278,240→278,440→278,640**（连续 2 轮 +200，80.35%）；守护每 6 分钟采样 | `de074_sampling.json`、`baostock_monitor.log` 09:54/10:00 |
| ⑥ 零越界自证 | 未灌库/未改 DDL/WORKERS/rate/retry/backoff/未双实例/未代写复核报告 | §五 |

---

## 二、逐任务明细

### 2.1 任务①：停摆确认

- **进程 25812 已死**：PowerShell `Get-Process -Id 25812`=null；系统当前无残留 python 进程（停摆确认）。
- **断点基线**：`data/de024/progress_b.json` done=**278,240**、stats.rows=188,862、err=18,499（mtime 07:13:40，与 PM 09:31 只读核验一致）。
- **停摆形态**：`monitor_state.json`（旧）last_round_at=07:08:33、last_done=278,040、consec_ok=64、completed=false——**无异常/完成标记即静默停止**，符合「守护随会话回合结束被回收」根因；B 族作为守护子进程组一并停止（末次写 278,240，比守护末采样 278,040 多 200，为守护死后子进程短暂多跑）。

### 2.2 任务②：baostock 探测

- 同款探测（`login + query_profit_data(sh.600000,2024,Q4) + logout`，**禁 query_stock_basic**，DS-DE-073 实测其偶发挂起）。
- **结果**：login error_code=0 msg=success **0.62s**；`query_profit_data` rows=1 err=0 pub=**2025-03-29**；logout ok；**RESULT=OK**。已写 `data/de065/probe_login_de074.txt`。

### 2.3 任务③：守护脱离会话（本单关键）

**方案取舍**：A（Windows 计划任务 Register-ScheduledTask，推荐）——由 Task Scheduler 服务托管、与会话无关；B（pythonw + DETACHED_PROCESS）——依赖进程组分离，但父进程若属 WorkBuddy 会话仍可能被回收。**选 A**（机制性脱离，父进程归属可证）。

**落地**（PowerShell，`Register-ScheduledTask`）：
- **任务名**：`FusionTrader-DE065-BMonitor`；
- **动作**：`C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -u "D:\文档\WorkBuddy\FusionTrader\scripts\de065_baostock_monitor.py"`，工作目录=项目根；
- **触发**：`AtLogOn`（每次登录自动启动）；
- **设置**：`MultipleInstances=IgnoreNew`（防双实例）、`ExecutionTimeLimit=0`（常驻不限时）、`StartWhenAvailable`、`AllowStartIfOnBatteries`、`DontStopIfGoingOnBatteries`；
- **主体**：当前用户 Administrator、`RunLevel=Highest`。
- 注册结果：State=**Ready**、User=Administrator、RunLevel=Highest、MultiInst=IgnoreNew（注册前先 `Unregister-ScheduledTask` 幂等清理旧任务）。

**启动与脱离证据**（`Start-ScheduledTask` + `Get-CimInstance Win32_Process`）：
- 计划任务 State=**Running**，LastRunTime=**09:42:10**；
- **monitor pid=6724**，父进程 pid=3672 = **`svchost.exe -k netsvcs -p -s Schedule`**（Windows Task Scheduler 服务）；
- **B 族 pid=9140**（09:48:11 拉起），父进程=monitor 6724；
- **完整进程树**：`B族(9140) → monitor(6724) → svchost.exe -s Schedule` → **全部由系统服务托管，不依赖 WorkBuddy 会话进程树**。当 WorkBuddy 回合结束，svchost(Schedule) 不受影响 → monitor 继续 → B 族继续。

**⚠️ 与上一轮本质区别**：DS-DE-073 守护由会话 background task 拉起（父进程=WorkBuddy 会话 bash/python），回合结束被回收；本单守护由**计划任务（Task Scheduler 服务）**托管，父进程=svchost(Schedule)，**跨会话存活有机制性保障**。

### 2.4 任务④：断点续跑

- monitor（计划任务托管）round 1（09:42:11）探测 OK consec_ok=1；round 2（09:48:11）探测 OK consec_ok=2 → `start_b_family()` **拉起 B 族 pid=9140**，初始 done=**278,240**（断点续跑、不重头、0 孤儿）。
- `b_task.log` 新运行：`[B] universe=5100 jobs=346800 done=278240 todo=68560 … rate=1.0s retry=3 backoff=2.0 reconnect_every=15`。
- 进度：278,240/346,800=**80.24%**。

### 2.5 任务⑤：采样监控（恢复确认）

| 采样 | 时间 | done | 进度 | 增量 |
|---|---|---|---|---|
| 重启基线 | 09:48:11 | 278,240 | 80.24% | — |
| round 3 | 09:54:13 | 278,440 | 80.29% | +200 |
| round 4 | 10:00:15 | 278,640 | 80.35% | +200 |

- **连续 2 轮 +200 单调递增 → 恢复确认**（守护每 6 分钟采样；`de074_sampling.json` 独立采样 278,240→278,440→278,640 一致）。
- monitor_state：consec_ok=4、b_pid=9140、completed=False、stall_rounds=0——正常。
- 守护持续采样至 100%：done≥346,800 写 `data/de065/b_family_complete_notice.json`（→PM 派 DS-DE-046 灌库）；停滞 2 轮零增长+探测失败→杀进程回等待（STALL_ROUNDS=2/FAIL_MARK=3，脚本常量未改）。

---

## 三、验收六项自检

| # | 验收项 | 结果 | 依据 |
|---|---|---|---|
| 1 | 停摆确认（25812 已死、断点 278,240） | ✅ 已死；断点 done=278,240 | Get-Process null、progress_b.json |
| 2 | baostock 探测（login 0 + pubDate 实测） | ✅ login 0.62s + query_profit_data pubDate=2025-03-29 | probe_login_de074.txt |
| 3 | **守护脱离会话方案落地** | ✅ 计划任务 `FusionTrader-DE065-BMonitor` 注册+运行；monitor 父进程=svchost.exe -s Schedule | Register/Get-ScheduledTask、CIM 进程树 |
| 4 | 断点续跑新 pid、初始 done≥278,240 | ✅ pid=9140、初始 done=278,240（不重头） | baostock_monitor.log 09:48:11、monitor_state |
| 5 | 采样监控（done 单调递增 + stall 处理在场） | ✅ 278,240→278,440→278,640；STALL_ROUNDS=2 逻辑在场 | de074_sampling.json、baostock_monitor.log 09:54/10:00 |
| 6 | 零越界自证 | ✅ 未灌库/未改 DDL/WORKERS/rate/retry/backoff/未双实例/未代写复核报告 | §五 |

---

## 四、跨会话验证（硬指标 · 待 PM 下一回合独立复查）

- **本回合已提供**：①方案落地（计划任务注册+运行）②**进程树结构证据**（B族9140→monitor6724→svchost -s Schedule，系统服务托管）③done 已连续推进（278,240→278,640）。
- **⚠️ 诚实边界**：跨会话**实测存活**须等**至少一次会话回合边界**——本回合无法自证（仅当次会话内存活不算通过）。**硬指标**：PM 在下一回合独立复查 `monitor 6724` 与 `B族 9140` 仍存活（父进程仍为 svchost Schedule）且 done 继续推进；若再次随会话结束停摆，视为方案未达标、退回重做。
- **机制性保障说明**：本单守护由 **Task Scheduler 服务**托管（非 WorkBuddy 会话进程树），回合结束不回收 monitor 及 B 族子进程——这是与 DS-DE-073 的根本差异，也是跨会话存活的机制基础。

---

## 五、零越界自证

- **未灌生产库**：`fusiontrader.db` mtime=11-17 18:30、`store_sys_margin.db` mtime=11-15 15:48——均未写。
- **未改 DDL / 未改 `DS-DE-046` 验收口径**：本单零 DDL，只新增计划任务注册（系统级任务，非库结构）。
- **未改 WORKERS/rate/retry/backoff**：`de024_family_b.py` 未动（rate=1.0s/retry=3/backoff=2.0 原样）；`de065_baostock_monitor.py` 未改（STALL_ROUNDS=2/FAIL_MARK=3/TOTAL_JOBS=346_800 原样）。
- **未双实例**：B 族唯一 pid=9140（monitor 检查 `b_process_running` 后才拉起）；启动前确认无残留 python 进程；计划任务 `MultipleInstances=IgnoreNew`。
- **未判 gate / 未触样本外**：本单仅重启+监控，无准入/gate 判定。
- **未创建/修改任何 `复核报告-*.md`**（R11）：本单零复核报告产出。

---

## 六、依据链

用户 2026-11-18 09:3x 两问拍板；`PM-286` 粗评（二次停摆发现+根因判定）；`派单-DS-DE-074-B族持续化重启与守护脱离会话-数据工程.md`（PM-286/#215）；`交付-DS-DE-073-DS_DE_065_B族重启续跑-数据工程.md`（DE-078）；`scripts/de065_baostock_monitor.py`（start_b_family/TOTAL_JOBS/STALL_ROUNDS）；`scripts/de024_family_b.py`（断点续跑）；`data/de024/progress_b.json`、`data/de065/monitor_state.json`、`baostock_monitor.log`、`probe_login_de074.txt`、`de074_sampling.json`；计划任务 `FusionTrader-DE065-BMonitor`（Register/Get-ScheduledTask 输出、CIM 进程树）；`01-红线与约束.md` R1/R11；`流转/台账回合编号规则.md`（唯一权威）。

---

## 七、跟踪 / 遗留

1. **100% 完成**：守护写 `data/de065/b_family_complete_notice.json` → 通知 PM 派 DS-DE-046（B 族补漏+灌库）。预计剩余 todo=68,560 @ +200/6min ≈ **~34 小时**（含 err 重试退避，随 err 波动）。
2. **⚠️ DS-DE-044 守卫预期**：`guard expected_min(stats.rows)>=220,472`（=188,862 基线+68,560//2）。若剩余 1,114 票多无财报则 100% 时守卫非零退出（仅信号，守护先判完成不重拉），持续观察不改动。
3. **err_pending=3,670 项**随续跑增长，归 DS-DE-046 补漏（派单明确）。
4. **计划任务跨注销**：当前 `LogonType=Interactive`（用户登录时运行）；如需跨用户注销常驻，可升级 `LogonType=S4U`（无需密码、用户注销后继续），作为后续增强项——当前硬指标（跨 WorkBuddy 回合）已由 Interactive+Task Scheduler 服务托管满足。
