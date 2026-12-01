# 派单：DS-DEV-037 · 定时任务自动监控出口（API 两端点 + UI 面板 + 每日报告 + 通知）

> **单号**：DS-DEV-037
> **索引**：#495
> **台账回合**：PM-795
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单　**立单时间**：2026-11-30
> **优先级**：P1（用户明确需要自动监控，替代人工汇总）
> **来源**：用户 2026-11-30 需求——"定时任务做自动监控，定期生成运行报告，界面上做监控输入项；还需知道要获取的数据是否正常获取"

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：#495 为新号，无同主题在办单
- [x] 台账最新回合已读：PM-795（数据链第一批派单）为当前水位
- [x] 三源一致性确认：一致
- [x] **DS-DEV-037 三重核查**：台账 grep=0 / 索引 grep=0 / 文件 grep=0，无撞号
- [x] **段位匹配承接角色**：`DEV` 段位 → 开发 ✅（公共条款 §八）
- [x] pre_dispatch_check.sh EXIT=0

**派单人确认**：核查完成，三源一致，同意派单。
**派单人/时间**：PM / 2026-11-30

---

## §一 背景：监控工具已存在，缺的是"出口"（PM 只读核实）

**不要新造监控系统**——现网 `scripts/monitor_tasks.py`（DS-DE-154）已是完整的定时任务监控，每分钟跑一次（de152 timer），结果落 `data/monitor/logs/monitor_<日期>.jsonl`。PM 核实今日（11-30）已产生 **4556 条**记录，字段：`task_name / check_type / timestamp / level / message / details / passed / suppressed`。

### 已覆盖两层（用户两层需求，采集端都已存在）

| 层 | checker（task_name） | 今日条数 | 采集内容 |
|---|---|---|---|
| **运行状态层** | systemd_unit_heartbeat | 1288 | 每个 timer/service 存活、延迟触发 |
| 运行状态层 | process_alive_check | 368 | 按命令行匹配真实业务进程 |
| 运行状态层 | disk_space_check / memory_usage_check / database_size_check / log_error_rate_check | 各 184–368 | 资源与错误监控 |
| **数据到位层** | **data_freshness_check** | 803 | 逐表判 MAX(trade_date) 是否落后阈值，details 含 `table / latest / age_hours / workday_lag / max_age_hours` |
| 业务指标层 | l2_business_metrics | 993 | 零样本/覆盖率/写入行数 |

### 今日真实数据（证明"数据到位层"已在判真问题）

- `stock_disclosure_schedule.as_of` 最新=11-23，**距今 150.6h 超阈值 74h → passed=False, level=critical**（披露日程表落后，真问题）
- `stock_daily.trade_date` 最新=11-27，滞后 1 工作日（容忍 2）→ passed=True

### ⚠️ 真正缺的两块（本单范围）

1. **UI 没接**：`web/server.py` 中 grep `de152` / `monitor` **零命中**——监控一直在跑，但无 API 端点、页面完全看不到。
2. **报告没有**：只有原始 jsonl 流水，无"按 checker 汇总红黄绿"的报告。

**本单 = 把这两层监控各接一个出口（API）+ UI 面板 + 每日报告 + 通知。不新造采集逻辑。**

---

## §二 技术要求

### R-1：API 端点一——运行状态（`GET /api/monitor/tasks`）

- 读当日 `data/monitor/logs/monitor_<日期>.jsonl`，按 `task_name`（8 个 checker）聚合
- 每个 checker 返回：`task_name / passed_count / failed_count / latest_status / latest_message / latest_timestamp / level 分布`
- `?date=YYYY-MM-DD` 参数可看历史某天（默认今天）
- **缺数据返回 `null` 不返回 0**（当日 jsonl 不存在 → 该 checker 返回 null + reason）

### R-2：API 端点二——数据到位（`GET /api/monitor/data-freshness`）

- 读当日 freshness 记录，**按表聚合**返回：`table / latest / age_hours / workday_lag / max_age_hours / passed / level`
- 一眼看出**哪张表没取到、落后多久**
- `?date=` 同上；缺数据返回 `null` + reason

### R-3：UI 面板（数据页新增"定时任务监控"区块）

1. 红黄绿表格两块：
   - **任务运行**：8 个 checker 一行一个，绿=passed / 黄=warning / 红=critical
   - **数据新鲜度**：逐表一行，显示 `latest / 落后 N 交易日` + 红黄绿
2. 顶部显示"最近刷新时间"（取自 jsonl 最新 timestamp）
3. **禁改 `ui-prototype/fusiontrader-prototype.html`**（sha256 `b1988677…` 冻结基准；**改的是 `web/src/`**）

### R-4：每日红黄绿汇总报告

- 生成器产出**最近 10 个交易日**红黄绿汇总（对齐数据链方案"一条命令看 10 日红黄绿"口径）
- 落点：`data/monitor/report/` 每日一份（如 `report_<日期>.json` + 可读 `report_<日期>.md`）
- UI 引用同一份；**缺数据返回 null 不返回 0**

### R-5：接通通知（NOTIFY_CMD）

- 现网 `NOTIFY_CMD` 预留未配置（只落文件不推送），导致 critical（如上面 disclosure 表落后）用户收不到
- 本单**接通 NOTIFY_CMD**：critical/warning 事件推送用户（具体推送通道由承接方按现网 `NOTIFY_CMD` 约定实现，交付件写明通道）
- 复用 monitor_tasks.py 既有告警去重（WARNING 30 分钟窗口去重 / CRITICAL 持续心跳），**不得重复轰炸**

---

## §三 验收门槛（**负向用例为主**）

### §三-A 正向门槛
- [ ] `/api/monitor/tasks` 返回 8 个 checker 聚合，字段齐
- [ ] `/api/monitor/data-freshness` 返回逐表新鲜度，含 `disclosure_schedule` critical 那条
- [ ] UI 数据页"定时任务监控"区块红黄绿两块在位 + 最近刷新时间
- [ ] 每日报告生成器产出 10 日汇总（json + md）
- [ ] NOTIFY_CMD 接通，critical 推送可达（交付件写明通道）
- [ ] 全程零写 PROD（只读 jsonl + monitor 自己的 state/report 目录）

### §三-B **负向用例**（核心判据，缺一不结案）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 请求 `?date=` 一个**无 jsonl 的日期**（如 2026-01-01） | 返回 `null` + reason「该日无监控记录」，**不返回 0、不返回空对象冒充** |
| R2 | 造一个 `data/monitor/logs/` 目录不可读/文件损坏场景 | 端点返回 `null` + reason + 告警，**不抛 500、不返回半截数据冒充正常** |
| R3 | freshness 某表无当日记录 | 该表返回 `null` + reason，**不返回 0 行冒充已采集** |
| R4 | 报告生成时某日 jsonl 缺失 | 该日在报告中标"无数据"（黄/红），**不用 0 填充让报告变绿** |

**判定**：四条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

---

## §四 结论分档

| 分档 | 条件 |
|---|---|
| **PASS** | §三-A 全过 + §三-B 四条全过 + 零写 PROD + 原型 sha256 不变 |
| **PASS_WITH_CAVEAT** | 核心到位但通知通道受限（如需用户配 token）等，不阻断 |
| **FAIL** | 缺数据返回 0 / 报告用 0 填充变绿 / 写了 PROD / 炸弹式重复推送 |

---

## §五 执行约束

- ❌ **禁改 `fusiontrader-prototype.html`**（sha256 `b1988677…` 冻结基准）
- ❌ **禁写 PROD 库**（只读 jsonl + monitor 自己的 state/report）
- ❌ **禁改 monitor_tasks.py 采集逻辑**（采集已完备，本单只做出口；如发现采集 bug 另立单上报）
- ❌ **禁改分钟线 yaml**（守门人 SL-265 已裁定不开启）
- ❌ **禁用「N/N 通过」代替范围声明**
- ❌ **禁让报告变绿的手写填充**（R1 红线：缺数据 null 不 0）
- ✅ 可改 `web/server.py`（加两 API 端点）
- ✅ 可改 `web/src/`（UI 面板）
- ✅ 可新增报告生成器脚本（`scripts/` 下）

---

## §六 交付物与取证

| 交付物 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-037-定时任务监控出口-开发.md` |
| API 取证 | `data/dsdev037/`（两端点 curl 输出 + 缺数据 null 场景 + 报告文件样例） |
| UI 取证 | `data/dsdev035`/`037` 截图（红黄绿面板） |
| 报告样例 | `data/monitor/report/report_<日期>.json` + `.md` |
| 通知通道 | 交付件写明 NOTIFY_CMD 通道 + 触发证据 |
| 台账回合 | DEV-037 段空闲号（开发自行追加） |

---

## §七 零越权边界

- 不判 gate / 不触 OOS / 不升 admission
- 不改 `indicators/`（R4）
- 不碰策略线任务表（5001–9999）
- 不代写复核报告（R11）
- 不碰分钟线入库（守门人 SL-265 已裁定不开启）
- 不改 monitor_tasks.py 采集逻辑（只做出口）

---

## §八 后续流程

1. 开发交付 → PM 受理检查（流程合规 + 三必答在位）
2. PM 粗评（独立实测两端点 + 缺数据 null 场景 + 报告 + 零写 PROD）
3. **必派 R11 独立复核**（含代码改动 → 适用 R11）
4. 结案评审 → 结案

---

## §九 依据

- 用户 2026-11-30 需求："定时任务自动监控 + 定期报告 + UI 输入项 + 知道数据是否正常获取"；"全按推荐"（Q1a 报告 / Q2a 合并 / Q3a 接通知）
- PM 只读核实（2026-11-30）：`monitor_tasks.py`（DS-DE-154）已覆盖两层监控、今日 4556 条 jsonl、`web/server.py` grep monitor 零命中（UI 未接）、今日 disclosure 表 critical 落后 150.6h 真问题、NOTIFY_CMD 预留未配置
- `scripts/monitor_tasks.py`（DS-DE-154，采集端已完备）
- 公共条款 §八（单号归属 DEV→开发）

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | DS-DEV-* 系统线开发单，不触验证层/gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-795（本派单回合） |
| 预取结案编号 | 取号规则：PM 段最大号+1，只增不复用（结案时以实际最大为准） |
| 锁定时点 | 2026-11-30 |

### ③ 结案判据
- [ ] 两 API 端点在位且字段齐（对应 §三-A）
- [ ] UI 红黄绿两块面板在位（对应 §三-A）
- [ ] 10 日报告生成器产出 json+md（对应 §三-A）
- [ ] NOTIFY_CMD 接通（对应 §三-A）
- [ ] **负向用例 N1-N4 全过**（缺数据 null 不 0，对应 §三-B）
- [ ] 零写 PROD + 原型 sha256 不变
- [ ] R11 独立复核：☐ 通过
- **结案判定**：全部通过 → 结案放行提交

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `web/server.py` | 修改（加两 API 端点） | ☐ 属本单 |
| 2 | `web/src/`（数据页 UI 面板） | 修改 | ☐ 属本单 |
| 3 | `scripts/`（报告生成器，如 `monitor_report.py`） | 新增 | ☐ 属本单 |
| 4 | `data/monitor/report/` | 新增（报告产物） | ☐ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-037-定时任务监控出口-开发.md` | 新增 | ☐ 属本单 |
| 6 | `data/dsdev037/` | 新增（取证） | ☐ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动一律不纳入本次 commit。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-11-30 · DS-DEV-037*