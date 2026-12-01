# 复核单：DS-QA-149 · DS-DEV-034 独立复核（测试质量）

> **单号**：DS-QA-149
> **复核对象**：DS-DEV-034（UI 第二批：P-06 主力资金流 + P-09 日期维度 + P-15 账户表）
> **对应交付**：`交付-DS-DEV-034-UI第二批-主力资金流与日期维度与账户表-开发.md`（DEV-034）
> **对应粗评**：`粗评-DS-DEV-034-UI第二批-PM.md`（PM-781，PASS）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：测试/质量
> **派发时间**：2026-11-30 13:4x
> **台账回合**：QA-149（测试/质量自行追加）
> **性质**：独立复核（R11 适用：含代码改动）

---

## 一、必读清单（按序）

1. `派单-DS-DEV-034-UI第二批-主力资金流与日期维度与账户表-开发.md`（PM-778 派）
2. `交付-DS-DEV-034-UI第二批-主力资金流与日期维度与账户表-开发.md`（DEV-034 交付）
3. `粗评-DS-DEV-034-UI第二批-PM.md`（PM-781 粗评）
4. `data/dsdev034/` 取证目录（curl 输出 + 快照日志 + md5 基线）
5. 纲领/04-红线与约束.md（R1 禁造数、R4/R5 口径一致性、R11 独立复核）
6. 纲领/05-公共条款.md §四（R11 三机械、结案前三问）

---

## 二、复核范围（逐项给通过/不通过）

### A 段：R-A fund-flow 接口（P-06）

| # | 复核项 | 判据 |
|---|--------|------|
| R-A-1 | 有值场景返回真实值 | `GET /api/stock/fund-flow?code=sh.600519&date=2026-11-27` → `main_net_inflow=-9923.89` 万元，与库内 `stock_l4_fund_flow_eastmoney` 主力净流入值一致（元÷10000 保留 2 位） |
| R-A-2 | 早于数据起始日返回 null | `GET ...date=2026-01-01` → `main_net_inflow:null` + `note:"数据起始 2026-05-11"`，不返回 0 |
| R-A-3 | 不存在 code 返回 null | `GET ...code=sh.999999` → `main_net_inflow:null`，不抛 500 |
| R-A-4 | HTTP 状态码 | 缺数据/无效输入 → 恒 200，不 500 |
| R-A-5 | 单位字段 | 返回含 `unit:"万元"` |
| R-A-6 | selection 接口附加字段 | `GET /api/selection/results` 行含 `main_net_inflow_pct` 字段 |

### B 段：R-B 日期维度（P-09）

| # | 复核项 | 判据 |
|---|--------|------|
| R-B-1 | selection 接口 data_date | `GET /api/selection/results` → `data_date` = `MAX(date(ts))` 库内真实值（当前 11-04） |
| R-B-2 | selection 接口 lag 计算 | `data_date_lag` = `MAX(trade_date)` 与 `data_date` 的 trade_calendar 开市日计数（当前 17） |
| R-B-3 | signals 接口 data_date | `GET /api/signals` → `data_date` = 库内 MAX(date(ts))（当前 11-02）+ `data_date_lag=19` |
| R-B-4 | 过滤口径 | 按 `WHERE date(ts) = ?` 过滤，**禁 `ts LIKE '%日期%'`**（源码审查） |
| R-B-5 | 无当日数据不出现「今日」 | 请求 `date=2026-11-27`（无数据）→ `data_date` 仍 11-04，不出现「今日」字样 |
| R-B-6 | 停更根因有结论 | 交付件 §三 查 `postclose_runs` → pipeline 无调度、仅 S14/手动写入 |

### C 段：R-C 账户表与快照（P-15）

| # | 复核项 | 判据 |
|---|--------|------|
| R-C-1 | SIM 两表存在 | `data/fusiontrader_sim.db` 含 `account_cash_event` + `account_equity_daily` |
| R-C-2 | DDL 符合顾问定义 | `account_cash_event(id,event_date,event_type,amount,note,created_at)` + `account_equity_daily(trade_date 主键,total_asset,cash,market_value,source,created_at)` |
| R-C-3 | 快照脚本可跑 | `scripts/dsdev034/account_snapshot.py` 执行成功，写 SIM 库 |
| R-C-4 | 快照幂等 | 同 `trade_date` 重跑两次，第二次 `rows_added=0`（INSERT OR REPLACE） |
| R-C-5 | 快照算法 | 硬约束：除 `deposit` 本金与资金事件外，不许要求用户手工录数字 |
| R-C-6 | PROD 只读 | 脚本 `--db` 默认 SIM、PROD `mode=ro`，零写 PROD |

### D 段：边界守卫

| # | 复核项 | 判据 |
|---|--------|------|
| R-D-1 | PROD 库零写 | `md5sum data/fusiontrader.db` 前后一致（`7cc9f484ce157382bf1b76b2e966a1d2`） |
| R-D-2 | 原型 sha256 不变 | `sha256sum ui-prototype/fusiontrader-prototype.html` = `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` |
| R-D-3 | 不碰前端代码 | `web/src/` 零改动 |
| R-D-4 | 不碰 live-sampler-sina | `systemctl status fusiontrader-live-sampler-sina.timer` 状态不变 |
| R-D-5 | 不碰分钟线 yaml | `stat config/dsde155/dsde155_update.yaml` mtime 未变 |
| R-D-6 | 不碰 indicators/gate/OOS | `indicators/`、gate、OOS、admission 全未触 |

---

## 三、R11 三机械（必须全过）

| # | 机械项 | 方法 |
|---|--------|------|
| 1 | 报告 mtime > 复核单 mtime > 派单 mtime | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` 报告 |
| 3 | 报告指向可复跑证据 | 抽 2 项按命令重跑（curl + SIM 查询 + md5） |

---

## 四、交付物

- 复核报告：`复核报告-DS-QA-149-DS-DEV-034独立复核-测试质量.md`（落 `虚拟团队/流转/`）
- 台账回合：QA-149（测试/质量自行追加）

---

## 五、禁止事项

- ❌ **不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`**（R11 硬条）
- ❌ 不得代写草稿让测试签名
- ❌ 不得碰 PROD 库、前端代码、原型、live-sampler-sina、分钟线 yaml、indicators
- ❌ 不得用「流程走完即 PASS」代替实测

---

## 六、结案前三问（任一为否则不结案）

| # | 校验 | 方法 |
|---|------|------|
| 1 | 报告 mtime 晚于派单/复核单 | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` |
| 3 | 报告指向可复跑证据 | 抽 1~2 项按命令重跑 |

---

## 七、补救

一旦发现代写，立即按 R11 降级 + 台账记账，不得因"内容是对的"保留结案；重做须由测试/质量会话独立重跑并另写报告。

---

> 📌 提示词见会话正文

*PM · 2026-11-30 · PM-781 · DS-DEV-034 派 R11 DS-QA-149（独立复核）*