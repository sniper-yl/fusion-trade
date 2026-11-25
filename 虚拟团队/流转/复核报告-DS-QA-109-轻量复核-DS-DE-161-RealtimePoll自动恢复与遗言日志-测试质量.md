# 复核报告 · DS-QA-109 · 轻量复核 DS-DE-161（RealtimePoll 自动恢复与遗言日志）· 测试/质量

> **产出会话（真独立）**：FusionTrader **测试/质量** 角色真独立会话（非 PM、非架构、非开发、非数据工程代跑；未起子代理）。
> **复核对象**：`交付-DS-DE-161-RealtimePoll盘中无声退出根因排查与失败自动恢复落地-数据工程.md`（DEV 交付，mtime 2026-11-25 11:4x，台账 DE-194）
> **复核性质**：**轻量 R11 复核**（聚焦两点裁定，非全量重审）。运维可靠性单——不碰选股指标/前视/不写生产库，其余项以交付件自述＋协调线 PM 实质把关（PM-549 PASS）为准，本复核不重复全量重审。
> **复核时间**：2026-11-25 12:0x~12:2x（早于本报告的 mtime；晚于派单 11:1x 与交付件 11:4x）
> **总评**：**PASS**（两点均通过，0 阻断项，2 项非阻断观察项）

---

## 〇、取号与撞号自检（落盘前执行）

- 台账 QA 段回合号扫描：已用 103/104/105/106/107/**109**（**QA-109 已被并行会话占用**——台账 71947 行 `回合 QA-109 · DS-QA-108 独立复核 DS-DEV-017`，12:1x 写入，属 DEV-017 复核会话）。
- **故本回合号顺延取 QA-110**；任务号 **DS-QA-109** 台账+索引出现次数=0，未撞号。
- 说明：用户派单原文预估「当前最大 108→109」，实际并发会话在派单后写入了 QA-109，按「只增不复用」顺延，特此报 PM 知悉（不视为撞号违规）。

---

## 一、裁定 ①：自动恢复能复现 —— **通过**

### 1.1 计划任务 Repetition 只读读回（`Get-ScheduledTask` / CIM，**未改任何配置**）

| 字段 | 读回值 | 派单要求 | 裁定 |
|---|---|---|---|
| `State` | **Running** | Running | ✅ |
| `Triggers[0].StartBoundary` | 2026-11-22T09:25:00+08:00 | — | — |
| `Repetition.Interval` | **PT5M** | PT5M | ✅ |
| `Repetition.Duration` | **PT23H59M** | PT23H59M | ✅ |
| `Repetition.StopAtDurationEnd` | **False** | false | ✅ |
| `Settings.MultipleInstances` | **IgnoreNew** | IgnoreNew | ✅ |
| `Actions` | `pythoncore-3.14-64\python.exe` `scripts/rt_realtime_poll.py --loop` | — | ✅ |
| `Settings.RestartOnFailure.Count` | **0**（空） | — | 与 DE-161 说明一致：恢复靠 Repetition，非 RestartOnFailure |

五项读回值**逐字命中**派单要求。

### 1.2 第 3 轮 kill→恢复复现（本复核独立复跑，非采信交付件两轮）

`Stop-Process` 强杀当前 `RealtimePoll --loop` 进程，独立监控脚本轮询进程＋实时库心跳：

| 节点 | 实测值 |
|---|---|
| kill 时刻 | 2026-11-25 **12:11:54** |
| 被 kill 进程 | PID **30592**（CreationDate 11:40:00 ＝交付件第 2 轮 kill 恢复出的实例） |
| kill 前心跳 | `max(ingested_at)`＝**2026-11-25T12:11:35**，近 10 分钟 2729 行 |
| 恢复时刻 | 2026-11-25 **12:15:11**（新进程首次被观测到） |
| 新实例 | PID **28492**，CreationDate **12:15:00**＝Repetition 触发点 |
| **恢复耗时** | **218.6 s ≈ 3 分 39 秒 < 5 分钟** ✅ |

- 时间线 14 个采样点：kill 后 12:11:56~12:14:55 共 **11 个采样点进程列表为空**（`pids=[]`），心跳**冻结在 12:11:35** 不动 → 采样中断被诚实记录，未粉饰。
- 恢复后延后观察（12:19:04 探针）：`max(ingested_at)`＝**2026-11-25T12:18:37** → **心跳恢复刷新**，新实例真实写库、非僵死。
- 说明：12:15:11~12:16:01 心跳尚未刷新属新实例启动初始化未完成首个写库（`POLL_INTERVAL_S=4.0`），至 12:18:37 已确认恢复；且 12:11~12:19 处 A 股午间休市，行情本身无新增，不构成恢复失败证据。

### 1.3 三轮实测可复现性对照

| 轮次 | 执行方 | kill→恢复耗时 | <5min |
|---|---|---|---|
| 第 1 轮 | 数据工程 | 4m44s（284s） | ✅ |
| 第 2 轮 | 数据工程 | **147s** | ✅ |
| **第 3 轮** | **本复核（测试/质量）** | **218.6s** | ✅ |

**三轮全部 <5 分钟硬指标，自动恢复可复现**（三轮耗时差异源于 5 分钟触发点相位，机制一致）。

---

## 二、裁定 ②：遗言日志有效 —— **通过**

### 2.1 exit 日志字段齐全

实证样本 `data/rt_poll_log/exit_20261125_112752_507.json`（另 `exit_20261125_112837_928.json`）：

```json
{ "event": "rt_poll_exit", "reason": "normal", "exit_code": 0,
  "exited_at": "2026-11-25T11:27:52+08:00", "pid": 31024,
  "user": "Administrator", "mode": "once",
  "exception_type": null, "exception_message": null, "traceback": null }
```

派单要求 8 字段 `event/reason/exit_code/exited_at/pid/mode/exception_type/traceback` **全部在场**，另含 `user/exception_message` 共 10 字段。✅

### 2.2 复跑 `scripts/dsde161/verify_exit_trace.py` → **PASS**

本复核独立复跑输出（落 `data/dsqa109/QA109_verify_exit_trace_rerun.log`）：

```
normal_logged=true  normal_fields=true  normal_reason=normal  normal_code=0
exception_logged=true  exception_has_traceback=true  exception_type=RuntimeError
signals_installed=["2","15","21"]   sigterm_registered=true
VERIFY= PASS
```

即：正常退出路径落 `reason=normal/exit_code=0`；异常退出路径落 `reason=exception/exit_code=1` **且带完整堆栈**；SIGINT(2)/SIGTERM(15)/SIGBREAK(21) 信号处理器已注册。

### 2.3 业务逻辑逐字未改（diff 核验）

`diff data/dsde161/rt_realtime_poll.py.orig scripts/rt_realtime_poll.py`（落 `data/dsqa109/diff_poll_vs_orig.txt`）：

- **92 行新增 / 0 行删除** → 纯增量插入，原有代码**零字符被替换**；
- `poll_once` 函数签名与循环体 `while True` 结构**均未出现在差异行**（`grep` 差异行中无 `poll_once`、无 `while True`）；
- 唯一出现在差异行的循环相关语句是新增的 `for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", None)):`（信号注册组件），与业务逻辑无关。

「0 行删除」是「逐字未改」的强证据。✅

### 2.4 边界如实登记：强杀路径不落 exit 日志

- 第 3 轮 kill 用 `Stop-Process -Force`（＝TerminateProcess 强制终止），**kill 前后 `data/rt_poll_log/exit_*.json` 清单均为 2 个、无新增** → 该路径确实不落 exit 日志。
- 交付件 §一.4「已知边界」已**如实标注**此为 Windows 进程模型固限（`Stop-Process`/`taskkill /F` Python 无法捕获），且不影响 R-1 主目标（运行中异常／受控信号可诊断）——本复核独立复现坐实，**不阻断**。

---

## 三、观察项（非阻断）

- **O-1（取证受限）**：`Get-ScheduledTask.LastRunTime/LastTaskResult` 与 `Win32_ScheduledJob` 在本环境读回为空；`schtasks.exe` 被沙箱安全策略拦截（Program Blacklist）无法改用。已改用 `Repetition` 配置读回＋进程 CreationDate＋实时库心跳三路替代证据坐实恢复事实，不影响两点裁定。
- **O-2（设计行为，非缺陷）**：`verify_exit_trace.py` 会在自测后 `unlink` 清理其产生的 exit 日志（避免污染实证），故本复核复跑未见新增日志文件。这是防污染设计，`rt_poll_log/` 内现存 2 个 `exit_*.json` 为改造后真实运行产物。
- **O-3（范围外移交，已录台账）**：监控 `exit=1` 残留两项（`database is locked` 偶发撞写锁、`stock_l4` 滞后）非本单，交付件如实说明；PM-549 已录「另立 DE-152 只读 timeout 加严单」建议。本复核不改监控、不越界。

---

## 四、红线自查（本复核自身）

| 项 | 状态 |
|---|---|
| 生产库 `fusiontrader.db` 零写 | ✅ 全程 `mode=ro` 或未连接 |
| 只读核验计划任务（未改配置） | ✅ 仅 `Get-ScheduledTask`/CIM 读回 |
| kill 仅针对 RealtimePoll 采样进程 | ✅ 未动 DE-152/155 监控与日线任务 |
| 未起子代理 / 未装包 / 未常驻 | ✅ |
| 未跑 OOS 判定、未判 gate/admission/OOS | ✅ 不越界 |
| 未代改任何角色产出 | ✅ 仅在 `data/dsqa109/` 自建取证 |
| 报告 mtime 晚于派单/交付件 | ✅ |

---

## 五、移交与结论

**总评：PASS**——两点均独立复现坐实：① Repetition 五项配置读回逐字命中＋第 3 轮 kill→恢复 **218.6s<5min** 可复现（三轮 284s/147s/218.6s）＋恢复后心跳 12:18:37 恢复刷新；② exit 日志 10 字段齐全＋`verify_exit_trace.py` 复跑 **PASS**＋diff **92 增/0 删**证明业务逻辑逐字未改。强杀不落 exit 日志属 Windows 固限，交付件已如实标注，不阻断。

**移交 PM**：①本单 R11 已闭环，索引 #407 主表状态行归 PM 更新；②`database is locked` 另立 DE-152 加严单的建议已录台账（PM-549），本复核不代管；③计划任务改动持续生效中，回滚仍用 `data/dsde161/RealtimePoll_task_orig.xml`。

**边界声明**：本角色只复核、不代改脚本、不代改计划任务、不代判放行、不替守门人判达标。

**取证清单**（`data/dsqa109/`）：`diff_poll_vs_orig.txt`（92 增/0 删）、`QA109_verify_exit_trace_rerun.log`（VERIFY=PASS）、`QA109_pre_kill_probe.json`（PRE_KILL 心跳 12:09:52）、`kill_test_round3.json`（14 点时间线＋恢复证据）、`qa109_probe.py`/`qa109_kill_monitor.py`（可复跑脚本）。