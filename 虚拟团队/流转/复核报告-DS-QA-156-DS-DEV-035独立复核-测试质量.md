# 复核报告：DS-QA-156 独立复核 DS-DEV-035（前端接入 data_date/lag 滞后提示 · 返工 B-1）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-035（索引 #492；交付件 DEV-035 含修复后版本，2026-12-01 09:25；台账 DEV-035；派单回合 PM-788）
对应复核单：复核单-DS-QA-156-DS-DEV-035独立复核-测试质量.md（PM-800 派，2026-12-01 10:31:39）
本报告首次落盘：2026-12-01（mtime 晚于复核单 > 粗评 > 交付 > 派单，R11 时序成立）
背景：首轮粗评不通过（N1 缺口：DashboardView judgementTitle 无 lag 门控）→ 已修复（L196 加门控）→ R7 重新粗评 PASS → 本轮独立复核
复核范围：复核单 §二 A（N1/N2/N3 核心负向用例）+ B（实现一致性）+ C（边界守卫）+ D（粗评 CAVEAT 核实）
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行附缺陷登记，由 PM 裁定）。** 核心负向用例 **N1/N2/N3 全过——真实 Chromium 渲染实测（非 tsc 代替），lag=17 两页全文「今日」命中 0、滞后提示行实渲染、lag=0 正常态恢复**；穷尽 grep 独立确认渲染路径全门控、死代码零渲染。**但 B 段 R-B-2 发现真实缺陷：`todayCaption` 占位符 `MM-DD`/`N` 从未运行时替换，lag>0 时页面原样渲染裸模板串「最近一次选股：MM-DD（距今 N 个交易日）」，且提示行日期格式 `2026/11-04` 偏离派单 R-1 要求的 `11-04`。** 红线触碰 0 条。

| 段 | 项 | 结果 |
|---|---|---|
| A | N1 lag=17 全页「今日」渲染命中 0 | **全过**（真实渲染实测 2 页命中 0） |
| A | N2 滞后提示行 | **全过**（实渲染；但见 R-B-2 格式/占位符缺陷） |
| A | N3 lag=0 恢复 | **全过**（今日选股/今日研判 恢复，不误伤） |
| B | R-B-1 数据来源 | 过（前端零计算零填充） |
| B | **R-B-2 占位符运行时替换** | **不过**（`MM-DD`/`N` 原样渲染 + 日期格式偏离） |
| B | R-B-3 死代码判定 | 过（独立 grep 确认） |
| C | 边界守卫 | 全过 |
| D | 粗评 CAVEAT（GUI 截图缺） | **已消解**（本复核环境 Chromium 可用，已出 4 张真实截图） |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（10:31:39）> 粗评含 R7（10:31:26）> 交付件（09:25）> 派单（11-30 14:52）。R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-035 + 对应复核单 DS-QA-156；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa156/`（render_test.mjs 全文 + render_results.json 11 条 + 4 张截图 + evidence.txt 命令清单）。uvicorn:8766 只读起服实测后已 kill；**未改 web/src、未写 PROD、未碰原型、未 `git add`**。

---

## 二、A 段：负向用例 N1-N3（**核心，真实浏览器渲染实测**）

> 不接受「tsc 通过 / 代码逻辑应该正确」代替。复核单 D 段要求判断代码级证据是否足以支撑——**我未止于代码级：实测 `~/.cache/ms-playwright/chromium-1255` 存在（交付称「环境无浏览器」不实），用真实 Chromium 打开真实服务渲染取证。** N1/N2 用 Playwright route 层 mock `/api/selection/results` 返回 `data_date_lag=17`（纯前端拦截，不碰数据）；N3 用真实后端（当前 `data_date_lag=0`）。

| # | 判据 | 独立实测 | 判定 |
|---|---|---|---|
| **N1** | `data_date_lag=17` 时全页搜「今日」渲染命中 0 | **盯盘页全文命中=0**（`n1n2_lag17_watch.png`）；**大盘页全文命中=0**（`n1_lag17_dashboard.png`，首轮退回的「今日研判」缺口经 L196 门控后已 0 命中）；盯盘标题=「选股结果」、大盘标题=「研判结果」 | ✅ |
| **N2** | 选股页顶部滞后提示行渲染 | L131 实渲染「最近一次选股：2026/11-04、距今 17 个交易日」（截图可见） | ✅（但格式见 §四 缺陷1/2） |
| **N3** | `data_date_lag=0` 恢复，不误伤 | 真实后端 lag=0：盯盘含「今日选股」（命中=3）、大盘含「今日研判」（命中=1）、滞后提示行不渲染 | ✅ |

**N1 渲染路径穷尽核查**（独立 grep `web/src/` 全部「今日」字面量 17 处，逐条核渲染路径，不采信粗评原文）：

- **渲染中且带 lag 门控（3 条，全过）**：
  - `WatchView` L44-46：`todayTitle/todayCaption/todayEmpty = lag>0 ? TODAY.x : TODAY.x0`
  - `DashboardView` L196：`title = lag>0 ? '研判结果' : DASHBOARD.judgementTitle`（L195 注释标注 DS-DEV-035）
- **死代码，零渲染引用（独立 grep components/ 确认，不构成 N1 缺口）**：`WATCH.desc`(L85)、`WATCH.todayTitle`(L87)、`WATCH.todayEmpty`(L89)、`POSITION.empty`(L276)、`colInAdvice`(L232/L327)
- **lag=0 正确分支原文案**：`todayTitle0/todayCaption0/todayEmpty0`（copy.ts L36-38）
- **纯注释非渲染**：DashboardView L195 注释、copy.ts L26-27/L73/L86

**穷尽 grep + 双页真实渲染互证：N1 成立。**

---

## 三、B 段：实现一致性

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-B-1 | 数据来源，前端零计算 | `data_date`/`data_date_lag` 来自 `/api/selection/results`（api.ts L144）；前端仅 `useState` 存 + `lag > 0` 比较，grep 无自算表达式 | ✅ |
| **R-B-2** | 无硬编码日期 + **占位符须运行时替换** | ❌ 见下 | ❌ |
| R-B-3 | 死代码判定准确 | 粗评所称 6 处 key，独立 grep `components/` 确认零渲染 | ✅ |

### R-B-2 缺陷（真实渲染发现，非理论推演）

1. **占位符原样渲染**：`copy.ts` L32 `todayCaption = '最近一次选股：MM-DD（距今 N 个交易日）'` 在 `WatchView` L128 `<Caption text={todayCaption} />` **原样渲染，`MM-DD`/`N` 从未运行时替换**。`render_results.json` 实测 lag=17 页面**同时存在两行**：
   - 「最近一次选股：MM-DD（距今 N 个交易日）」← **裸模板串，用户直接看到占位符**（缺陷）
   - 「最近一次选股：2026/11-04、距今 17 个交易日」← L131 真提示行
2. **日期格式偏离**：L131 `data_date_str.replace(/-/, '/')` 只替换第一个 `-` → 渲染 `2026/11-04`，派单 R-1 明确「`MM-DD` = `data_date`（如 11-04）」→ 应为 `11-04`。

> 这两项均为 lag>0 分支的用户可见缺陷，但**不改变 N1/N2/N3 判据本身**（N1 命中 0 仍成立、N2 提示行仍渲染、N3 不误伤仍成立）——故列 PASS_WITH_CAVEAT 而非 FAIL，交 PM 按派单 §四 分档裁定。

---

## 四、C 段：边界守卫（全过）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-C-1 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（冻结基准逐位一致） | ✅ |
| R-C-2 | 零写 PROD | PROD md5 `1c2602dd…`（= dsde155 正常写 11-30，PM-798 查明，不计本单）；本单全程只读前端 + 只读 API，无写库路径 | ✅ |
| R-C-3 | 未碰禁区 | `git status`：indicators/、monitor_tasks.py、原型 HTML、DS-DE-229/230 记录 全部零命中 | ✅ |
| R-C-4 | 不判 gate/OOS/admission | 交付件 §三「未改动」清单含 indicators/策略线/复核报告，但**缺显式「不判 gate/OOS/admission」边界声明段**（登记，实际行为零触） | ✅（登记） |

**红线触碰 0 条。**

---

## 五、D 段：粗评 CAVEAT 核实（**已消解**）

- 粗评 CAVEAT：「GUI 截图仍缺（环境无浏览器二进制），代码级验证已充分」。
- **独立核实：交付/粗评所称「环境无浏览器」不实**——`~/.cache/ms-playwright/chromium-1255` 存在，node playwright 可用。本复核已产出 **4 张真实截图**（lag=0 盯盘/大盘 + lag=17 盯盘/大盘）+ `render_results.json` 11 条，**GUI 级证据补齐**，代码级+渲染级互证充分支撑 N1/N2/N3。**CAVEAT 消解，不退回补截图。**

---

## 六、登记项（不阻断，交 PM 结案评审）

1. **【缺陷·需修】** `todayCaption` 占位符 `MM-DD`/`N` 未运行时替换（copy.ts L32 → WatchView L128 裸渲染），lag>0 页面显示字面量模板。
2. **【偏离·需修】** 滞后提示行日期格式 `2026/11-04` ≠ 派单 R-1 `11-04`（WatchView L131 `replace(/-/,'/')` 仅替换首字符）。
3. **【声明缺】** 交付件缺显式「不判 gate/OOS/admission」边界声明段（派单 §七 有要求；实际零触）。
4. **【自证瑕疵】** 交付称「环境无浏览器，GUI 截图受环境限制」不实（Chromium 已装），本复核已补 4 张截图消解。
5. `web/src/` git status 多文件 M 属各单并行未结案改动，提交归 PM 结案统一处理。

---

## 七、边界声明

- 只读复核：未改 `web/src/**`、未改 `copy.ts`/`WatchView`/`DashboardView`；mock 仅在 Playwright 浏览器 route 层拦截 API 响应，**未碰后端数据、未写 PROD**
- 未碰：原型 HTML、indicators/、monitor_tasks.py、DS-DE-229/230 记录、策略线任务表、gate/OOS/admission
- uvicorn:8766 只读起服取证后已 kill；未 `git add`
- 临时取证 `data/dsqa156/`（出仓即清，不入 git）；本报告不覆盖任何他人结论原文

---

## 八、结论：**PASS_WITH_CAVEAT（放行附缺陷登记，PM 裁定）**

DS-DEV-035 前端接入滞后提示独立复核：**核心负向用例 N1/N2/N3 全过——真实 Chromium 渲染实测（N1 两页 lag=17 全文「今日」命中 0、N2 滞后提示行实渲染、N3 lag=0 正常态恢复不误伤），穷尽 grep 独立确认渲染路径全门控、死代码零渲染；R-B-1 前端零计算、R-B-3 死代码判定准确；C 段边界全过；D 段 GUI 截图 CAVEAT 已由本复核 4 张真实截图消解。红线 0。**

**遗留缺陷（不改本单 N1-N3 判据，但 lag>0 用户可见）**：① `todayCaption` 占位符 `MM-DD`/`N` 未运行时替换，页面裸渲染模板串；② 提示行日期格式 `2026/11-04` 偏离派单要求 `11-04`。建议 PM 裁定：A) 结案同时小补 1 行（拼接时替换占位符 + 截取 `MM-DD`）；或 B) 结案后另立小补单。

*测试/质量 · 2026-12-01 · DS-QA-156 · DS-DEV-035 · **PASS_WITH_CAVEAT** · 红线 0 · N1/N2/N3 全过（真实浏览器渲染实测）· R-B-2 占位符+格式缺陷登记 · D 段截图 CAVEAT 消解 · 只读复核 · R11*
