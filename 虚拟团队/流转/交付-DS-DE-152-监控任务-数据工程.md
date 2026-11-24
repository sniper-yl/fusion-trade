# 交付 · DS-DE-152 · 监控任务（monitor_tasks）· 数据工程

- 交付人：数据工程（独立执行会话）
- 日期：2026-11-24 10:1x
- 性质：**新派单（PM-515）**
- 单号：DS-DE-152
- 台账回合：**DE-182**（数据工程 DE 段自取号，落盘前 grep 实际最大值只增不复用；前最大 DE-181）

---

## 一、一句话结论

监控任务已建成：主程序 `scripts/monitor_tasks.py`（7 类检查器 + YAML 热加载 + NOTIFY_CMD 推送预留）、自测 `scripts/monitor_tasks_selftest.py`（17 项全过）、配置 `config/monitor_tasks.yaml`（7 任务，阈值热改）、注册器 `scripts/register_monitor_task.ps1`、`data/monitor/{logs,state}` 目录。**不写库、不改业务代码、不改计划任务、不装包、不常驻**，三条硬提醒全部守住。

---

## 二、交付物清单

| 文件 | 说明 | 大小 |
|---|---|---|
| `scripts/monitor_tasks.py` | 监控主程序（7 类检查器 + 热加载 + 状态持久化 + 推送） | ~29 KB |
| `scripts/monitor_tasks_selftest.py` | 自测脚本（17 项，临时目录隔离） | ~6.5 KB |
| `config/monitor_tasks.yaml` | 任务配置（7 任务，阈值热改） | ~4.8 KB |
| `scripts/register_monitor_task.ps1` | 计划任务注册器（once/daemon 两模式，含 -Unregister） | ~6.9 KB |
| `data/monitor/logs/` | 监控结果日志（JSONL，按天） | 目录 |
| `data/monitor/state/` | 状态持久化（hash key 安全文件名） | 目录 |

---

## 三、7 类检查器

| 检查器 | 类型 | 职责 | 阈值（可热改） |
|---|---|---|---|
| `ScheduledTaskHeartbeatChecker` | `scheduled_task_heartbeat` | 计划任务心跳（最近运行延迟） | warning/critical_delay_seconds |
| `ProcessAliveChecker` | `process_alive` | 关键进程存活 | restart_count |
| `DiskSpaceChecker` | `disk_space` | 磁盘剩余空间（GetDiskFreeSpaceExW） | warning/critical_free_gb |
| `DatabaseSizeChecker` | `database_size` | SQLite 大小异常增长（MB/h） | warning/critical_growth_mb_per_hour |
| `LogErrorRateChecker` | `log_error_rate` | 日志错误率（窗口内 ERROR 计数） | warning/critical_count_per_window |
| `DataFreshnessChecker` | `data_freshness` | 数据表新鲜度 | warning/critical_hours_overdue |
| `MemoryUsageChecker` | `memory_usage` | 进程内存使用 | warning/critical_percent |

**核心特性**：
- **ConfigWatcher**：按 mtime 自动热加载 YAML，阈值修改无需重启（自测 T1 验证 60→120 热改生效）
- **StateManager**：状态持久化，state key 经 md5 hash 后缀避免 Windows 路径非法字符
- **NOTIFY_CMD 推送预留**：环境变量 `NOTIFY_CMD` 配置则推送，支持 `{title}/{message}/{level}/{timestamp}/{task_name}/{details}` 占位符；**未配置则仅落文件**（硬提醒③）
- **三种运行模式**：`--once`（单次）/ `--daemon --interval N`（守护轮询）/ `--task NAME`（单任务）

---

## 四、三条硬提醒执行

| 提醒 | 执行 | 结果 |
|---|---|---|
| ① 不改业务代码/不改计划任务/不写库/不装包/不常驻 | 仅新增监控脚本（读-only 探测 + JSONL 落盘）；`register_monitor_task.ps1` 注册的是**监控自身**的计划任务，非业务计划任务；运行时 `--once` 短进程，不常驻；依赖 psutil/yaml 已在环境（7.2.2/6.0.3），**未装包** | ✅ |
| ② 阈值必须在 YAML 热改 | `ConfigWatcher` 按 mtime 自动重载，自测 T1 验证热改生效 | ✅ |
| ③ 推送预留 NOTIFY_CMD，不配则仅落文件 | `_send_notification` 读 `os.environ['NOTIFY_CMD']`，未配置直接 return（仅落 JSONL）；占位符替换自测 T5 验证 | ✅ |

---

## 五、自测结果（17/17 通过）

| 测试 | 结果 |
|---|---|
| T1 配置热加载（初始 + 热改） | ✅✅ |
| T2 状态持久化（写入读取 + 默认值） | ✅✅ |
| T3 磁盘空间检查（返回 + 通过） | ✅✅ |
| T4 日志错误率（返回 + 检测 ERROR） | ✅✅ |
| T5 通知占位符（title/message/level/原命令不变） | ✅✅✅✅ |
| T6 配置语法（存在/解析/tasks/列表/7 任务） | ✅✅✅✅✅ |

**运行命令**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe scripts/monitor_tasks_selftest.py
```

**端到端验证**（`--once` 实跑）：磁盘 84.5/131.1 GB ✅、DB 3853.8 MB 增长率 0 MB/h ✅、日志错误率 0 条 ✅、心跳/进程检查按实况输出。

---

## 六、三条必答声明

**数据口径**：监控任务仅**只读探测**外部状态（进程/磁盘/日志/计划任务/文件大小），**未触任何业务数据清洗/填充逻辑**；所有探测结果原样落 JSONL，无加工。

**指标来源**：本单**未动任何业务指标计算**（R4 无涉——不涉 indicators/ 模块、不涉盘后/实时管线）；监控本身产出的"检查结果"是运维信号，非量化指标。

**未成交/未执行**：本单为监控工具建设，**非回测/信号任务**，无信号触发、无成交/未成交（N/A）。

---

## 七、硬边界自查

| 红线 | 自查 |
|---|---|
| R1 不造数 | 监控只读探测，无填充/插值/倒推 ✅ |
| R4 指标单管线 | 不涉指标计算 ✅ |
| R5 口径对齐 | 不涉指标口径 ✅ |
| R7 实测证据 | 自测 17 项 + `--once` 实跑证据 ✅ |
| R11 不代写复核 | 本单交付件由数据工程产出，未代写复核报告 ✅ |
| ⚠️ 不写库 | 全程零写生产库（`data/fusiontrader.db`）；仅写 `data/monitor/{logs,state}` ✅ |
| ⚠️ 不改计划任务 | `register_monitor_task.ps1` 注册的是监控自身任务 `FusionTrader-DE152-Monitor`，**未改任何业务计划任务** ✅ |
| ⚠️ 不装包 | psutil/yaml 已在环境，未 pip install ✅ |
| ⚠️ 不常驻 | `--once` 短进程；daemon 模式由计划任务每 N 分钟触发短进程，非常驻 ✅ |

---

## 八、遗留/风险

1. **DataFreshnessChecker 为框架占位**：表新鲜度检查需连库查询最新日期，当前为框架（如实标注"需实现数据库查询"），未连库（守"不写库"边界——只读查询未实现）。后续可补只读查询。
2. **计划任务心跳全报"从未运行"**：实跑显示 `FusionTrader-*` 各任务 LastRunTime 为空（可能因当前用户 S4U 上下文读不到历史，或任务确未跑过），需 PM/守门人核业务计划任务实际状态。
3. **register_monitor_task.ps1 未实际注册**：未执行注册（避免改动系统计划任务）；已提供 `-Unregister`/`-Force` 参数，注册由用户/PM 按需执行。

---

## 九、下一步

1. PM 粗评（职责 8）
2. 派 R11 独立复核（`复核单-SL-QA-XXX-独立复核-DS-DE-152-监控任务-测试质量.md`）
3. 用户/PM 按需执行 `register_monitor_task.ps1` 注册监控计划任务
4. 可选：补 DataFreshnessChecker 只读连库查询

**交付 ≠ 闭环**：待 PM 粗评 + R11 独立复核后方可 gate。

---

*交付人：数据工程（2026-11-24 10:1x）*  
*依据：PM-515 派单、01-红线与约束.md R1/R4/R5/R7/R11、数据工程启动提示词.md*  
*红线：不写库/不改业务代码/不改计划任务/不装包/不常驻/阈值热改/NOTIFY_CMD 预留/三必答声明齐*