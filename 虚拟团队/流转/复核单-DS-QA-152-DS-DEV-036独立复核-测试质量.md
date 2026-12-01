# 复核单：DS-QA-152 · DS-DEV-036 独立复核（测试质量）

> **单号**：DS-QA-152
> **复核对象**：DS-DEV-036（返工 A-1+A-2+C-1 合并：账户双闸门 + 起始日动态取）
> **对应交付**：`交付-DS-DEV-036-账户闸门与起始日动态取-开发.md`（DEV-036）
> **对应粗评**：PM 粗评 PASS_WITH_CAVEAT（PM-793 独立实测）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-11-30
> **台账回合**：QA-152（测试/质量自行追加）
> **性质**：独立复核（含代码改动 + SIM 库写（清理污染行）→ R11 适用）

---

## 一、必读（按序）

1. `派单-DS-DEV-036-账户闸门与起始日动态取-开发.md`（PM-788 派，PM-789 编号更正）
2. `交付-DS-DEV-036-账户闸门与起始日动态取-开发.md`（DEV-036 交付）
3. 外部顾问返工意见（A-1+A-2+C-1，2026-11-30）§二 A-1/A-2 + §四 C-1
4. `scripts/dsdev034/account_snapshot.py`（双闸门 gate_check）
5. `web/server.py`（`/api/account/equity` + `get_fund_flow_data_start`）
6. `data/dsdev036/` 取证（contaminated_row_before_delete.json 等 11 文件）
7. 纲领/04（R1 禁造数、R11）、纲领/05 §四（R11 三机械 + 结案前三问）

---

## 二、复核范围（**负向用例为主**，顾问 §六 明确不接受正向证据）

### A 段：双闸门（核心，负向用例）

| # | 复核项 | 判据 |
|---|---|---|
| **N1** | 无 deposit 时跑脚本 | equity_daily **新增 0 行**（COUNT 不变）；接口 `total_asset:null` + `reason:"未录入本金"` + `gate:A-1_no_deposit` |
| **N2** | 持仓日错配（10-30≠快照日）跑脚本/接口 | equity_daily **0 行**；接口 null + reason「持仓数据为 MM-DD，落后 N 个交易日」+ `position_snapshot_date` + `snapshot_lag_days` + `gate:A-2_position_date_mismatch`；**lag 必须按 trade_calendar 开市日计数（禁自然日），10-30→11-27=20 交易日** |
| **N3** | 清理后的 SIM 库 | `SELECT COUNT(*) FROM account_equity_daily` = **0** |

### B 段：污染行清理留痕（派单 §R-1 硬要求）

| # | 复核项 | 判据 |
|---|---|---|
| R-B-1 | 清理留痕齐全 | `contaminated_row_before_delete.json` 含：原值（total_asset/cash/market_value）/删除时间/操作人/原因 |
| R-B-2 | 双值如实登记 | 顾问所见原值（-1144.09/-22943.09/21799.0）与 PM-786 录本金后（18855.91/-2943.09/21799.0）**两值均如实登记**，未删顾问原文、未改顾问意见文件 |

### C 段：C-1 动态起始日

| # | 复核项 | 判据 |
|---|---|---|
| R-C-1 | 硬编码已删 | `FUND_FLOW_DATA_START = "2026-05-11"` 常量已不存在（grep 确认无定义） |
| R-C-2 | 改动态查询 | `get_fund_flow_data_start()` 用 `SELECT MIN(trade_date) FROM stock_l4_fund_flow_eastmoney`（mode=ro） |
| R-C-3 | 动态性证据 | 同一函数不同库不同值（PROD 2026-05-11 / test_db 2026-01-05）；接口 `note`/`data_start` 改动态 |

### D 段：边界守卫

| # | 复核项 | 判据 |
|---|---|---|
| R-D-1 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` |
| R-D-2 | 零写 PROD | `data/fusiontrader.db` md5 前后一致 `7cc9f484…` |
| R-D-3 | 未碰禁区 | indicators/、gate/OOS/admission、DS-DE-229/230 记录、顾问意见原文、config yaml、`web/src/`（本单零改，现存 M 属 DS-DEV-035） |
| R-D-4 | 不判 gate/OOS/admission | 交付件边界声明确认 |

### E 段：A-2 闸门现实状态（如实登记）

| # | 复核项 | 判据 |
|---|---|---|
| R-E-1 | A-2 当前恒拦 | position_snapshot 停 10-30（落后 20 交易日），快照将一直 0 行——**这是正确行为**（顾问 A-2 要求），持仓日更新归另单 |
| R-E-2 | A-1 当前不触发 | deposit 已存在（PM-786 录 +20000@11-27），A-1 由 N1 副本取证 |

---

## 三、R11 三机械（必须全过）

1. 报告 mtime > 复核单 mtime > 交付 mtime > 派单 mtime
2. 首屏有「产出会话：测试/质量」+ 复核对象 DS-DEV-036 + 对应复核单 DS-QA-152
3. 指向可复跑证据（脚本/SQL/接口 curl）

---

## 四、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-152-DS-DEV-036独立复核-测试质量.md`
- 台账回合：QA-152（测试/质量自行追加）

---

## 五、禁止事项

- ❌ 不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`（R11 硬条）
- ❌ 不得以「退出码 0 / 新增 1 行 / 字段齐全」作为双闸门生效证据（顾问 §六：本单必须负向用例）
- ❌ 不得碰原型 HTML / indicators / DS-DE-229/230 记录 / 顾问意见原文 / config yaml / 写 PROD
- ❌ 不得用「流程走完即 PASS」代替实测

---

## 六、结案前三问（任一为否则不结案）

1. 报告 mtime 晚于派单/复核单
2. 首屏有「产出会话：测试/质量」且非 PM
3. 报告指向可复跑证据（抽 1~2 项按命令重跑）

---

## 七、补救

一旦发现代写，立即按 R11 降级 + 台账记账，不得因"内容是对的"保留结案；重做须由测试/质量会话独立重跑并另写报告。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-11-30 · DS-QA-152*