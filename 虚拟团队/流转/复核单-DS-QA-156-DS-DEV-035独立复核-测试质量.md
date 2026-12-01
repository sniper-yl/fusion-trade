# 复核单：DS-QA-156 · DS-DEV-035 独立复核（测试质量）

> **单号**：DS-QA-156
> **复核对象**：DS-DEV-035（返工 B-1：前端接入 data_date/lag 滞后提示，索引 #492）
> **对应交付**：`交付-DS-DEV-035-前端接入滞后提示-开发.md`（DEV-035，含修复后版本）
> **对应粗评**：`粗评-DS-DEV-035-前端接入滞后提示-PM.md`（PM-800 重新粗评 PASS，含 R7 追加注记）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-12-01　**台账回合**：QA-156（测试/质量自行追加）
> **性质**：独立复核（含代码改动 → R11 适用）
> **背景**：首轮粗评不通过（N1 缺口：DashboardView `judgementTitle` 无 lag 门控）→ 已修复（L196 加门控）→ 本轮重新复核。

---

## 一、必读（按序）

1. `派单-DS-DEV-035-前端接入滞后提示-开发.md`（PM-788 派）
2. `交付-DS-DEV-035-前端接入滞后提示-开发.md`（DEV-035 交付，含修复）
3. `粗评-DS-DEV-035-前端接入滞后提示-PM.md`（含首轮不通过 + R7 重新粗评 PASS 两段）
4. `web/src/copy.ts`（TODAY 对象 L29-38 + WATCH/DASHBOARD 原对象）
5. `web/src/components/WatchView.tsx`（L44-46 三字段切换 + L126-131 滞后提示行）
6. `web/src/components/DashboardView.tsx`（L195-196 judgementTitle 门控）
7. 纲领/04（R11）、纲领/05 §四（R11 三机械 + 结案前三问）

---

## 二、复核范围（**负向用例为主**，不接受「字段齐全/编译通过」正向证据）

### A 段：负向用例（核心，缺一不结案）

| # | 复核项 | 判据 |
|---|---|---|
| **N1** | `data_date_lag=17` 时全页搜「今日」**渲染命中 0** | 逐条核所有**渲染路径**：`judgementTitle`（DashboardView L196 门控）/`todayTitle`+`todayCaption`+`todayEmpty`（WatchView L44-46 门控）；确认未渲染的「今日」字面量（`todayTitle0/todayCaption0/todayEmpty0` 为 lag=0 正确分支；`WATCH.desc`/`WATCH.todayTitle`/`colInAdvice`/`POSITION.empty` 须 grep components/ 证明零渲染）|
| **N2** | 选股页顶部显示滞后提示 | 「最近一次选股：MM-DD（距今 N 个交易日）」lag>0 时渲染 |
| **N3** | `data_date_lag=0` 时标题恢复 | WatchView →「今日选股」；DashboardView →「今日研判」（不误伤正常态）|

### B 段：实现一致性

| # | 复核项 | 判据 |
|---|---|---|
| R-B-1 | 数据来源 | `data_date`/`data_date_lag` 取自 `/api/selection/results`，前端零计算/零填充 |
| R-B-2 | 无硬编码日期 | 前端源码无写死日期字面量（todayCaption 模板含 MM-DD 占位属文案模板，须确认运行时替换）|
| R-B-3 | 死代码判定准确 | 粗评所称「无渲染」的 key，复核独立 grep 确认 |

### C 段：边界守卫

| # | 复核项 | 判据 |
|---|---|---|
| R-C-1 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` |
| R-C-2 | 零写 PROD | `data/fusiontrader.db` 本单零写（当前 md5 变化系 dsde155 正常写 11-30，PM-798 已查明，不计本单）|
| R-C-3 | 未碰禁区 | indicators/、gate/OOS/admission、DS-DE-229/230 记录 |
| R-C-4 | 不判 gate/OOS/admission | 边界声明确认 |

### D 段：粗评 CAVEAT 核实

- GUI 截图缺（环境无浏览器）→ 复核须判断：代码级证据（渲染路径逐条 + 死代码 grep + tsc）是否足以支撑 N1/N2/N3；若可，则不阻断并如实登记 CAVEAT；若不可，退回要求补截图。

---

## 三、R11 三机械（必须全过）

1. 报告 mtime > 复核单 > 粗评 > 交付 > 派单
2. 首屏「产出会话：测试/质量」+ 复核对象 DS-DEV-035 + 对应复核单 DS-QA-156
3. 指向可复跑证据（grep 命令 + 源码 Read + tsc 输出）

---

## 四、交付物
- 复核报告：`虚拟团队/流转/复核报告-DS-QA-156-DS-DEV-035独立复核-测试质量.md`
- 台账回合：QA-156（测试/质量自行追加）

---

## 五、禁止事项
- ❌ 不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`（R11 硬条）
- ❌ 不得以「字段齐全 / tsc 通过 / 代码逻辑"应该"正确」代替 N1-N3 逐条实测
- ❌ 不得碰原型 HTML / 写 PROD / 改 web/src（只读复核）
- ❌ 不得用「流程走完即 PASS」代替实测

---

## 六、结案前三问（任一为否则不结案）
1. 报告 mtime 晚于派单/复核单　2. 首屏「产出会话：测试/质量」且非 PM　3. 报告指向可复跑证据

## 七、补救
发现代写 → 立即 R11 降级 + 台账记账；重做须测试/质量会话独立重跑另写报告。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-QA-156*