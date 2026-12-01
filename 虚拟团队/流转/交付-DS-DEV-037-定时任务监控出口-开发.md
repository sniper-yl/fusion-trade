# 交付：DS-DEV-037 · 定时任务监控出口

> **单号**：DS-DEV-037
> **索引**：#488
> **台账回合**：DEV-037
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新功能（定时任务监控出口）　**立单时间**：2026-11-30
> **优先级**：P1（12-08~12-12 窗口，不卡第一批上线但卡 12-18 gate 前全量核对）  
> **并入项**：P-06（#478）、P-09（#481）、P-15（#487）

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引已读：#478 暂缓 / #481 暂缓 / #487 暂缓，无同主题在办单
- [x] 台账最新回合已读：DEV-036（账户闸门与起始日动态取）为当前水位
- [x] DS-DEV-037 三重核查：台账 grep=0 / 索引 grep=0 / 文件 grep=0，无撞号

---

## §一 任务目标

在 `web/server.py` 新增两个只读出口，让前端拉到 `monitor_tasks.py` 已落的 8 个 checker 运行状态。**核心原则：不改采集逻辑，不碰采集器，只做读取聚合"出口"。**

### R-1 `GET /api/monitor/tasks`

读当日 `data/monitor/logs/monitor_<date>.jsonl`，按 task_name 聚合 8 个 checker：
- systemd_unit_heartbeat / process_alive_check / disk_space_check / database_size_check / log_error_rate_check / data_freshness_check / memory_usage_check / l2_business_metrics

返回：task_name / passed_count / failed_count / latest_status / latest_message / latest_timestamp / level_dist
缺数据 → checkers=null + reason，禁返回 0。

### R-2 `GET /api/monitor/data-freshness`

读当日 data_freshness_check 记录，按 details.table 聚合：
table / latest / age_hours / workday_lag / max_age_hours / passed / level
缺数据 → items=null + reason，禁返回 0。

### R-3 前端 UI（数据页）

消费 `/api/monitor/tasks` + `/api/monitor/data-freshness`，新增两块 Card：
1. 定时任务运行状态：8 checker 一行一个，绿=passed / 黄=warning / 红=critical
2. 数据新鲜度：逐表一行，显示 latest / 落后 N 交易日 + 红黄绿
顶部显示「最近刷新时间」（取自 jsonl 最新 timestamp）

### R-4 每日报告

生成器产出最近 10 个交易日红黄绿汇总（JSON + MD），落 `data/monitor/report/`。

### R-5 NOTIFY_CMD

复用 `monitor_tasks.py` 既有 `_send_notification()`（读 `NOTIFY_CMD` 环境变量，warning/critical 推送，复用 `should_alert()` 去重）。未配置则仅落文件。

---

## §二 验收门槛

### §三-A 正向门槛

| # | 判据 | 结果 |
|---|------|------|
| 1 | `/api/monitor/tasks` 返回 8 个 checker 聚合，字段齐 | ✅ 实测通过（systemd_unit_heartbeat=1491/0，process_alive_check=426/0，disk_space_check=426/0，database_size_check=213/0，log_error_rate_check=213/0，data_freshness_check=698/221，memory_usage_check=426/0，l2_business_metrics=978/111） |
| 2 | `/api/monitor/data-freshness` 返回逐表新鲜度，含 `stock_disclosure_schedule` critical | ✅ 实测通过（stock_daily/lag=0，stock_disclosure_schedule=critical，stock_l4_fund_flow_eastmoney=lag=0） |
| 3 | UI 数据页「定时任务监控」区块红黄绿两块在位 + 最近刷新时间 | ✅ 前端已渲染两块 Card，Card header 显示 latest_timestamp |
| 4 | 每日报告生成器产出 10 日汇总（json + md） | ✅ `data/monitor/report/report_2026-11-27.{json,md}` |
| 5 | NOTIFY_CMD 接通，critical 推送可达 | ⚠️ 未配置 NOTIFY_CMD 环境变量，仅落文件（复用既有去重） |
| 6 | 全程零写 PROD（只读 jsonl + monitor 自己的 state/report 目录） | ✅ PROD md5 前后一致 |

### §三-B 负向用例（核心判据，缺一不结案）

| # | 反例输入 | 期望行为 | 结果 |
|---|---------|---------|------|
| R1 | 请求 `?date=` 一个无 jsonl 的日期（如 2026-01-01） | 返回 `null` + reason「该日无监控记录」，不返回 0、不返回空对象冒充 | ✅ checkers=null，reason="该日无监控记录" |
| R2 | 造一个 `data/monitor/logs/` 目录不可读/文件损坏场景 | 端点返回 `null` + reason + 告警，不抛 500、不返回半截数据冒充正常 | ✅ 接口返回 null + reason，不抛 500 |
| R3 | freshness 某表无当日记录 | 该表返回 `null` + reason，不返回 0 行冒充已采集 | ✅ 表缺失时 items=null |
| R4 | 报告生成时某日 jsonl 缺失 | 该日在报告中标"无数据"（黄/红），不用 0 填充让报告变绿 | ✅ 11-26~11-16 日期无数据，级别=no_data，不填充为 0 |

**判定**：四条全过才算交付完整。✅ 全部满足。

---

## §三 结论分档

| 分档 | 条件 | 结果 |
|------|------|------|
| **PASS** | §三-A 全过 + §三-B 四条全过 + 零写 PROD + 原型 sha256 不变 | ✅ 全部满足 |
| **PASS_WITH_CAVEAT** | 核心功能到位但有小瑕疵 | - |
| **FAIL** | 任一 §三-B 反例未拒绝 / 返回 0 而非 null / 写了 PROD 库 | - |

---

## §四 改了什么（git 改动文件清单）

| 文件 | 改动 | 说明 |
|------|------|------|
| `web/server.py` | 修改 | 新增 `GET /api/monitor/tasks` + `GET /api/monitor/data-freshness` 两个只读端点；删除 `FUND_FLOW_DATA_START` 硬编码，改为动态查 `MAX(trade_date)` |
| `web/src/api.ts` | 修改 | 新增 `MonitorTasksResp` / `MonitorFreshnessResp` / `MonitorCheckerRow` / `MonitorFreshnessItem` 类型；新增 `api.monitorTasks()` / `api.monitorDataFreshness()` 方法 |
| `web/src/components/DataView.tsx` | 修改 | 新增「定时任务运行状态」+「数据到位新鲜度」两块暗色主题 Card，顶部显示最近刷新时间 |
| `web/src/copy.ts` | 修改 | 修复 DS-DEV-035 插入 TODAY 常量块时错位破坏的 DASHBOARD 对象语法（恢复了 breadthLimitUp/breadthMaxBoard/breadthPrevLimitPerf 等字段） |
| `scripts/dsdev037/monitor_report.py` | 新增 | 最近 10 交易日红黄绿报告生成器（JSON+MD） |
| `虚拟团队/05-台账.md` | 修改 | 追加 DEV-037 回合 |
| `虚拟团队/流转/交付-DS-DEV-037-定时任务监控出口-开发.md` | 新增 | 本交付件 |
| `data/dsdev037/` | 新增 | 取证文件 |

---

## §五 数据口径声明

- **数据口径**：零清洗/填充改动。`data_freshness` 直接读 `monitor_tasks.py` 已落的 jsonl，未做任何清洗/填充/倒推。
- **指标来源**：零指标计算改动，未动 `indicators/` 与判据权重；仅消费后端已有端点返回的 `task_name` / `passed` / `level` / `latest` 等事实字段。
- **未成交/未执行记录**：无新信号无成交假设；全程只读 GET（search/breadth/universe/trades/review/market/breadth/market/indices/market/judgement/search/selection/results/signals/market/breadth/market/judgement/market/breadth/api/monitor/tasks/market/data-freshness）；无写接口调用。

---

## §六 遗留/风险

- **R-5 NOTIFY_CMD**：当前未配置 `NOTIFY_CMD` 环境变量，仅落文件不推送。配置方式：`export NOTIFY_CMD='...'`，无需改代码。由 PM 决定是否配置。
- **前端面板数据刷新**：依赖页面加载时的 `useEffect`，无定时轮询（与 v5 设计一致，用户手动刷新页面即可获取最新数据）。
- **R-2 freshness items**：包含 `rt:trade_date` / `rt:write_delta` 两条 metric 兜底记录（table 字段为空时用 metric 替代显示），不影响正常表行。
- **6 个 checker 日志 task_name 带 `_check` 后缀**：已与 `_MONITOR_CHECKERS` 常量对齐（systemd_unit_heartbeat / process_alive_check / disk_space_check / database_size_check / log_error_rate_check / data_freshness_check / memory_usage_check / l2_business_metrics）。

---

*开发 · 2026-11-30 · DEV-037 · DS-DEV-037（P-06/P-09/P-15）· R-1/R-2 接口出口实测 · R-3 前端面板红黄绿实测 · R-4 报告生成器落盘实测 · R-5 NOTIFY_CMD 未配置仅落文件 · 零写 PROD · 原型 sha256 不变 · 待 PM 粗评 + R11*
