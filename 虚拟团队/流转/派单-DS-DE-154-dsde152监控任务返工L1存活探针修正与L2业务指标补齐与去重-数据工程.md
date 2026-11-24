# 派单 · DS-DE-154 · DS-DE-152 监控任务返工（L1 存活探针修正 + L2 业务指标补齐 + 去重）· 数据工程

**派单方**：项目经理 PM（PM-520 台账回合）
**承接方**：数据工程
**单号**：DS-DE-154（DE 段下一位，全库前缀查重=0，`pre_dispatch_check.sh DS-DE-154` 三源一致）
**性质**：**粗评退回·整改**（非新功能、非修复 bug，是核心探测逻辑重做）

---

## 一、触发原因（PM-519 粗评退回）

DS-DE-152 监控探针（DE-182）PM 已粗评，结论 **❌ 不放行 · 退回整改**。粗评详情见 PM 会话正文（PM-519）——**本单不复制粗评全文，只列整改要求**。

**退回核心定性**：框架（7 检查器 + YAML 热加载 + NOTIFY_CMD 预留 + 自测 17/17）做得好、保留；但**检查的内容与用户真实诉求对不上**——PM 用 `--once` 独立实跑取证坐实 5 个问题（A~E），**既有噪音（误报）又漏真问题（漏报"没拿到数据"），等于没有监控甚至更糟**。核心需求（L1 六项只对上 1 项且全误报、L2 六项零实现、去重未做）未满足。

---

## 二、必须整改的五项（逐项对应 PM-519 问题 A~E）

### R-1 · 计划任务心跳改用权威读法，消除"从未运行"误报（问题 A）

- **现状**：`ScheduledTaskHeartbeatChecker`（monitor_tasks.py L154-164）只用 `Get-ScheduledTask`，对 `FusionTrader-*` 7 个业务任务全部误报 `🔴 CRITICAL 从未运行`；但 PM 实查这些任务当天都有真实 LastRunTime（DSDE116=09:41、RealtimePoll=昨天 13:52 等）。
- **根因**：`Get-ScheduledTask` 与 `Get-ScheduledTaskInfo` 的 LastRunTime 读取差异是 Windows 已知坑；**权威读法必须用 `Get-ScheduledTaskInfo`**。
- **整改**：
  1. 心跳检查改用 `Get-ScheduledTaskInfo` 读 `LastRunTime` / `LastTaskResult`；
  2. 按**每个任务各自的触发周期**判延迟（RealtimePoll 每日 09:25、DSDE116 每日 09:30/13:00、DSDE118 周一/三/五 16:00、DSDE119 每日 18:30 等），**不许用统一固定阈值**硬套所有任务（否则非触发日会误报延迟）；
  3. 补派单 L1 第 5 项判定：「任务 State=Running 超过 30 分钟且非交易时段（09:25-15:05）」→ 记告警；
  4. **验收反向验证**：整改后 `--once` 实跑，7 个业务任务**不应再出现"从未运行"**，且 LastRunTime 与 PM 实查一致。

### R-2 · 进程存活监控对齐真实业务进程（问题 B）

- **现状**：YAML `process_alive_check`（L51）监控进程名 `fusiontrader_scheduler`，该进程名**系统里不存在**，恒报 `🔴 CRITICAL 进程未找到`。
- **根因**：配置写了个想当然的进程名，未对齐业务真实进程。
- **整改**：
  1. 业务真实常驻进程是 **RealtimePoll**（`python.exe` 跑 `scripts/rt_realtime_poll.py`，当前 PID 22800）；
  2. `ProcessAliveChecker` 改为**按进程命令行匹配**（如匹配命令行含 `rt_realtime_poll.py` 的 python 进程），**不许只按固定进程名**匹配（业务是 python 跑脚本，进程名都是 python.exe）；
  3. YAML 配置改为业务真实进程标识（如 `rt_realtime_poll.py`），并可选监控 DSDE116 采样器进程（运行期）；
  4. **验收**：整改后 `--once` 实跑，RealtimePoll 存活时应报 INFO/PASS（命中真实进程），非恒 CRITICAL。

### R-3 · `DataFreshnessChecker` 真正实现只读连库（问题 C，用户最关心的"有没有拿到数据"）

- **现状**：代码 L497 三张表（`stock_disclosure_schedule` / `stock_daily` / `stock_l4_fund_flow_eastmoney`）全部只输出占位文案 `（需实现数据库查询）`，**未真正连库**。交付件 §八.1 自陈"当前为框架、未连库"。
- **根因**：把"守不写库边界"误解为"不连库"——**只读查询（`mode=ro`）完全符合边界**，占位等于核心探测没做。
- **整改**：
  1. `DataFreshnessChecker` **真正实现只读连库查询**（`sqlite3.connect('file:...?mode=ro', uri=True)`）；
  2. 落地派单 L1 两项核心心跳：
     - **实时库整体心跳**：`store_sys_realtime.db` 的 `realtime_daily_snapshot` 最新 `trade_date` == 今天（交易日）→ 否则记告警；
     - **RealtimePoll 实时写入**：交易时段 `realtime_daily_snapshot` 5 分钟内有新增（`ingested_at` 增量）→ 否则记告警；
  3. 其余表（`stock_disclosure_schedule` / `stock_daily`）新鲜度也用只读查询实现（最新日期 vs 预期）；
  4. **验收**：`--once` 实跑，DataFreshness 输出**真实数值**（最新日期、行数增量），非占位文案。

### R-4 · 补齐 L2 六项业务指标告警（问题 D，全部零实现）

- **现状**：交付的 7 检查器是通用运维探针（磁盘/内存/日志错误率/DB 大小/心跳/进程/数据新鲜度），**L2 六项业务数据质量指标一条没做**。而用户真实诉求恰是后者——"万一出问题**没获取到数据**"。
- **整改**：按派单 §二 L2 表格**补齐六项业务指标检查器**（全部只读探测）：
  1. **DSDE116 单轮样本数**：读最近 `data/dsde116/samples_*.jsonl` 行数，=0 → 告警（R-3 硬判据）；
  2. **DSDE116 采样覆盖率**：最近一轮几只票有样本 / 应有票数，<100% → 告警；
  3. **DSDE118 写入行数**：读 `stock_disclosure_schedule` 最近一次 run 新增/更新行数（`change_count>0`），=0 → 告警；
  4. **DSDE118 S5 通过率**：读最近 run 的 `actual_disclosure_date` 非空率，<95% → 告警；
  5. **RealtimePoll 覆盖率**：读最近一轮 `written` / 总标的，<95% → 告警；
  6. **RealtimePoll 降级率**：读 `realtime_daily_snapshot` 最近批次 `source` 分布，`post_close` 占比 >0% → 告警。
- **验收**：`--once` 实跑，L2 六项**每项都有真实数值输出**（非占位、非缺失），且阈值可在 YAML 热改。

### R-5 · 补去重机制（问题 E）

- **现状**：派单 §二推送通知要求「同任务同指标 30 分钟内不重复告警（`data/monitor/last_alert_{task}_{metric}.txt`）」，PM 实查 `data/monitor/state/` **未见 last_alert 去重机制**。当前每分钟触发会重复刷同一告警（配合 R-1 的 7 条误报，噪音爆炸）。
- **整改**：
  1. 实现 `data/monitor/last_alert_{task}_{metric}.txt` 去重：告警前查上次告警时间，30 分钟内同任务同指标不重复；
  2. 去重状态可落 `data/monitor/state/` 或独立文件，**结构可自定但机制必须真实生效**；
  3. **验收**：连续触发同一异常 3 次 → 只产出 1 条有效告警、其余被去重。

---

## 三、保留项（框架做得好，不必推翻）

以下**保留**，只改检查内容与补 L2，不要推倒重来：

- 7 检查器骨架、`ConfigWatcher` YAML 热加载、`StateManager`、`NOTIFY_CMD` 预留、自测框架、`--once` / `--daemon` / `--task` 三模式、`register_monitor_task.ps1`。

---

## 四、硬边界（不变，逐条守住）

| 红线 | 要求 |
|---|---|
| ❌ 不改业务代码 | 只改监控脚本，`src/data/realtime/`、`scripts/rt_realtime_poll.py`、`scripts/dsde116_*`、`scripts/dsde118_*` 一律不动 |
| ❌ 不改业务计划任务 | 只新增/改监控自身计划任务，业务任务触发器一律不动 |
| ⚠️ 生产库只读 | 连库一律 `file:...?mode=ro`（R-3 连库、R-4 读指标都必须只读），**禁止写生产库** |
| ❌ 不装包 | 只用标准库 + 已有 psutil/yaml，不 pip install |
| ❌ 不常驻 | 计划任务短进程触发、`--once`，不启动常驻守护 |
| ✅ 阈值 YAML 热改 | 所有阈值（含新增 L2 指标阈值）必须 YAML 可热改，不许写死代码 |
| ✅ NOTIFY_CMD 预留 | 不配则仅落文件，不报错 |

---

## 五、验收口径（PM 复核 + R11 独立复核）

| 项 | 验收方法 |
|---|---|
| R-1 心跳不误报 | `--once` 实跑，7 个业务任务不再报"从未运行"，LastRunTime 与 `Get-ScheduledTaskInfo` 实查一致；按各任务触发周期判延迟 |
| R-2 进程命中真实进程 | `--once` 实跑，RealtimePoll 存活时报 INFO/PASS（命中 `rt_realtime_poll.py`），非恒 CRITICAL |
| R-3 DataFreshness 真探测 | `--once` 实跑，输出 `realtime_daily_snapshot` 真实最新日期与行数增量（非占位文案） |
| R-4 L2 六项有输出 | `--once` 实跑，六项业务指标每项都有真实数值 |
| R-5 去重生效 | 连续触发同一异常 3 次 → 只 1 条有效告警 |
| 零写生产库 | 跑 10 分钟监控 → `md5sum data/fusiontrader.db` 前后一致（= `7620ac73…`） |
| 自测/回归 | 自测须新增针对问题 A~E 的回归用例（尤其心跳改 `Get-ScheduledTaskInfo` 后、L2 六项判定逻辑） |
| 边界未越 | 业务代码/业务计划任务/生产库写入/slde094/registry 未碰 |

---

## 六、交付物

1. `scripts/monitor_tasks.py`（R-1~R-5 整改后）
2. `config/monitor_tasks.yaml`（进程名对齐 + L2 六项阈值）
3. `scripts/monitor_tasks_selftest.py`（新增问题 A~E 回归用例）
4. `data/monitor/`：`--once` 实跑证据（JSONL 日志 + 告警/去重验证）
5. `data/dsde154/`：取证目录（实跑输出、md5 复算、边界 mtime）
6. 交付件落 `虚拟团队/流转/交付-DS-DE-154-…-数据工程.md`

台账回合号自取 DE 段下一位（落盘前 grep 实际最大值，只增不复用，撞号报 PM）。

---

## 七、给数据工程的提示词

> 📌 提示词（给数据工程，DS-DE-154 返工）：
> 你是 FusionTrader 的数据工程。任务性质：**粗评退回·整改**（PM-520，整改 DS-DE-152 监控探针核心探测逻辑）。
> 必读顺序：①本派单 `派单-DS-DE-154-…-数据工程.md`（逐条对照 R-1~R-5）②PM-519 粗评结论（见 PM 会话正文，核心定性=既有噪音又漏真问题）③原派单 `派单-DS-DE-152-…md` §二 L1/L2 表格（原核心需求）④`scripts/monitor_tasks.py` L146-225（心跳误报根因）⑤`config/monitor_tasks.yaml` L42-51（进程名错配）。
> 整改五项：**①心跳改 `Get-ScheduledTaskInfo` + 按各任务触发周期判延迟 + 补 Running>30min 判定；②进程监控按命令行匹配真实 RealtimePoll（`rt_realtime_poll.py`）、按固定进程名会恒误报；③DataFreshnessChecker 真正实现只读连库（mode=ro，实时库心跳+写入增量）；④补 L2 六项业务指标（零样本/覆盖率/写入行数/S5/降级率）；⑤补 last_alert 30 分钟去重**。
> ⚠️ 硬边界不变：不改业务代码、不改业务计划任务、生产库只读 mode=ro、不装包、不常驻、阈值 YAML 热改、NOTIFY_CMD 预留。框架部分（7 检查器骨架/热加载/自测/三模式）保留不必推翻。
> 交付物：整改后脚本 + YAML + 自测（新增问题 A~E 回归用例）+ `--once` 实跑证据（须显示心跳不误报、进程命中真实进程、DataFreshness 真数值、L2 有输出、去重生效）+ 交付件。台账回合号自取 DE 段下一位。

---

## 八、备注

- 本返工**不涉及** DS-DE-151 遗留三问题（首跑证据自动化跟踪 / DS-DE-153 遗留两项整改）——三单并行不阻塞。
- 框架部分做得好，退回**只针对核心探测逻辑**，不否定整体工程价值。

---

*派单落盘时间：2026-11-24 10:3x，PM-520*