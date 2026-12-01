# 复核单：DS-QA-155 · DS-DEV-037 独立复核（测试质量）

> **单号**：DS-QA-155
> **复核对象**：DS-DEV-037（定时任务自动监控出口：API 两端点 + UI 面板 + 每日报告 + 通知，索引 #495）
> **对应交付**：`交付-DS-DEV-037-定时任务监控出口-开发.md`（DEV-037）
> **对应粗评**：PM 自查 PASS_WITH_CAVEAT（PM-799：两 API 实测过、md5 悬案解除、原型不变）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-12-01　**台账回合**：QA-155（测试/质量自行追加）
> **性质**：独立复核（含代码改动 → R11 适用）

---

## 一、必读（按序）

1. `派单-DS-DEV-037-定时任务监控出口-开发.md`（PM-795 派）
2. `交付-DS-DEV-037-定时任务监控出口-开发.md`（DEV-037 交付）
3. `web/server.py`（`/api/monitor/tasks` + `/api/monitor/data-freshness`）、`web/src/components/DataView.tsx`、`scripts/dsdev037/monitor_report.py`
4. `data/monitor/logs/monitor_<日期>.jsonl`（数据源）+ `data/monitor/report/`
5. 纲领/04（R1 禁造数、R11）、纲领/05 §四（R11 三机械 + 结案前三问）

---

## 二、复核范围（**负向用例为主**，不接受「字段齐全」正向证据）

### A 段：两 API 端点（核心）

| # | 复核项 | 判据 |
|---|---|---|
| R-A-1 | `/api/monitor/tasks` 聚合 | 按 task_name 聚合 8 个 checker：passed_count/failed_count/latest_status/latest_message/latest_timestamp/level_dist |
| R-A-2 | `/api/monitor/data-freshness` 聚合 | 按 details.table 聚合：table/latest/age_hours/workday_lag/passed/level（今日 rt:trade_date 应 critical、stock_daily 应 info 可对照）|
| **N1** | **R-1 缺数据日期 → null 不 0** | `?date=2020-01-01`（无 jsonl）→ `checkers=null` + reason，**禁返回 0/空对象冒充** |
| **N2** | **R-2 缺数据日期 → null 不 0** | 同上 → `items=null` + reason |
| **N3** | 有效日但无 freshness 记录 | → `items=null` + reason |
| **N4** | 某 checker 当日无记录 | → 该 checker `passed_count=null` + reason |

### B 段：UI 面板 + 报告 + 通知

| # | 复核项 | 判据 |
|---|---|---|
| R-B-1 | UI 两块红黄绿 Card | DataView「定时任务运行状态」+「数据到位新鲜度」在位 + 最近刷新时间 |
| R-B-2 | 报告生成器 | `monitor_report.py` 输出 10 日红黄绿 json+md 落 `data/monitor/report/`；**缺日标「无数据」禁 0 填充变绿** |
| R-B-3 | NOTIFY_CMD | 交付件明示配置状态（未配则仅落文件属如实登记，不阻断；配置状态与实际 env 一致） |

### C 段：边界守卫

| # | 复核项 | 判据 |
|---|---|---|
| R-C-1 | 零写 PROD（本单） | 本单改动文件清单内无 PROD 写入；**当前 md5 `1c2602dd…` 系 11-30 20:00 dsde155 正常写 11-30 日线（PM-798 已查明），不计本单违规**，但复核须确认交付件声称时窗与改动清单自洽 |
| R-C-2 | 原型 sha256 不变 | `b1988677…51675b` |
| R-C-3 | monitor_tasks.py 采集逻辑未改 | git diff 零命中（本单只做出口） |
| R-C-4 | 不判 gate/OOS/admission | 交付件边界声明确认 |

---

## 三、R11 三机械（必须全过）

1. 报告 mtime > 复核单 > 粗评 > 交付 > 派单
2. 首屏「产出会话：测试/质量」+ 复核对象 DS-DEV-037 + 对应复核单 DS-QA-155
3. 指向可复跑证据（curl 实测 + jsonl 读取 + 源码 Read）

---

## 四、交付物
- 复核报告：`虚拟团队/流转/复核报告-DS-QA-155-DS-DEV-037独立复核-测试质量.md`
- 台账回合：QA-155（测试/质量自行追加）

---

## 五、禁止事项
- ❌ 不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`（R11 硬条）
- ❌ 不得以「字段齐全 / 退出码 0」代替负向用例 N1-N4（缺数据必须 null 不 0）
- ❌ 不得碰原型 HTML / monitor_tasks.py 采集逻辑 / 写 PROD / 代判 gate
- ❌ 报告缺日不得 0 填充变绿（R1）

---

## 六、结案前三问（任一为否则不结案）
1. 报告 mtime 晚于派单/复核单　2. 首屏「产出会话：测试/质量」且非 PM　3. 报告指向可复跑证据

## 七、补救
发现代写 → 立即 R11 降级 + 台账记账；重做须测试/质量会话独立重跑另写报告。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-QA-155*