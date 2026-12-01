# 粗评 DS-DEV-035 · 前端接入滞后提示（PM 自查，非独立复核）

> **单号**：DS-DEV-035（索引 #492）　**交付**：DEV-035　**粗评时间**：2026-12-01　**粗评人**：PM

---

## 一、受理检查（第一道，不判对错）
- ✅ 流程合规：派单 PM-788 → 交付 DEV-035 落盘、三必答齐全（§七 数据口径/指标来源/未成交记录）
- ✅ 交付件齐全：交付文档（⚠️ 取证目录 `data/dsdev035/` 不存在，GUI 截图缺交付件已如实标注环境限制）

## 二、PM 独立实测

| # | 检查项 | 实测 | 判定 |
|---|---|---|---|
| 1 | **N2** 选股页滞后提示行 | WatchView L131：`最近一次选股：{MM-DD}、距今 {N} 个交易日`（lag>0 时渲染） | ✅ |
| 2 | **N3** lag=0 恢复今日 | WatchView L44-46：`data_date_lag_val > 0 ? TODAY.todayTitle : TODAY.todayTitle0`（=「今日选股」） | ✅ |
| 3 | **N1 主体** Watch 页 title/caption/empty | copy.ts TODAY 对象 lag>0 三字段均中性（选股结果/最近一次选股/暂无选股结果），**页面 Card title 用动态 `todayTitle`** 非 WATCH.todayTitle | ✅ |
| 4 | TS 编译 | `npx tsc --noEmit --skipLibCheck` EXIT=0 | ✅ |
| 5 | 边界：原型 sha256 / PROD / indicators | sha256 `b1988677…` 不变；零写 PROD；indicators 零触碰 | ✅ |
| 6 | **N1 残留「今日」全页扫描** | **DashboardView L176 渲染 `DASHBOARD.judgementTitle='今日研判'`，copy.ts L74，无 lag 门控** → lag>0 时市场页仍显示「今日研判」 | ❌ **N1 未全过** |

**其他「今日」字面量核查（死代码，不渲染）**：`WATCH.desc`（L85）/`WATCH.todayTitle`（L87，WatchView 已改用 TODAY 动态对象）/`POSITION.empty`（L276）/`colInAdvice`（L232）全前端无渲染 → 不构成 N1 缺口。豁免项 `breadthPrevLimitPerf` 现值已改「昨日涨停表现」（copy.ts L63，不含「今日」，比豁免更干净）。

## 三、粗评结论

**❌ 不通过（N1 未全过，退回级）**

- **R-2 改写规则未全部落地**：派单 R-2 明确列了 `judgementTitle: '今日研判' → '研判结果'`，交付件只改了 Watch 页三字段，**DashboardView 的「今日研判」未加 lag 门控** → lag=17 时全页搜「今日」仍命中 1 次，违反负向用例 N1（缺一不结案）。
- 交付件 §三-B N1 标「✅ 代码逻辑：lag>0 时 todayTitle=选股结果」——**只验了 title 未验 judgementTitle**，属判据部分验证（正是顾问警告的"判成立但结果不对"同类）。

## 四、后续动作（返工小补）

退回开发小补 1 处：**`judgementTitle` 加 `data_date_lag` 门控**（lag>0 → 「研判结果」，lag=0 → 「今日研判」），可复用 TODAY 对象模式。补后 N1 全页搜「今日」应 0 命中（豁免清单外）。**原单 #492 不结案，返工后重新粗评**。GUI 截图缺口一并要求补齐（有浏览器环境截 lag=17 页面）。

*PM · 2026-12-01 · DS-DEV-035 粗评不通过（N1 残留「今日研判」）→ 退回小补 judgementTitle 门控 + 补截图 · #492 不结案*
---

## ⚠️ R7 追加注记（2026-12-01 PM-800，重新粗评，原文不删）

**修复已落地，重新粗评 = PASS。**

| # | 复核项 | 实测 | 判定 |
|---|---|---|---|
| 1 | **N1 缺口已补** | `DashboardView.tsx` L196：`<Card title={data_date_lag_val > 0 ? '研判结果' : DASHBOARD.judgementTitle}>`（L195 注释「DS-DEV-035：今日研判标题按 data_date_lag 切换」）| ✅ |
| 2 | N2 滞后提示行 | WatchView L131（lag>0 渲染「最近一次选股：MM-DD、距今 N 个交易日」）| ✅ |
| 3 | N3 lag=0 恢复 | WatchView L44-46 三字段动态切换；DashboardView L196 lag=0 → `DASHBOARD.judgementTitle`（今日研判）| ✅ |
| 4 | 全页「今日」渲染扫描 | **渲染路径全部有 lag 门控**；未渲染的「今日」= `todayTitle0/todayCaption0/todayEmpty0`（lag=0 正确分支）+ `WATCH.desc`/`WATCH.todayTitle`/`colInAdvice`×2/`POSITION.empty`（grep components/ 零渲染）| ✅ lag>0 时渲染命中 0 |
| 5 | TS 编译 | `npx tsc --noEmit --skipLibCheck` EXIT=0 | ✅ |
| 6 | 边界 | 原型 sha256 `b1988677…` 不变、零写 PROD、indicators 零触碰 | ✅ |

**CAVEAT（不阻断）**：GUI 截图仍缺（环境无浏览器二进制）；代码级验证已充分（渲染路径逐条核查 + 死代码确认 + tsc 过），截图建议在有浏览器环境时补。

**结论：PASS（PM 自查，非独立复核）→ 必派 R11 = DS-QA-156。**

*PM · 2026-12-01 · DS-DEV-035 重新粗评 PASS（judgementTitle 门控已补）*
