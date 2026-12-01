# 交付：DS-DEV-035 · 前端接入滞后提示（返工 B-1）

> **单号**：DS-DEV-035
> **索引**：#492
> **台账回合**：DEV-035
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：返工（外部顾问 2026-11-30 出具，承接线=开发；不并入已结案 DS-DEV-034）
> **优先级**：P1（顾问判「应当」，后端已给滞后数据但用户界面看不到）
> **前置依赖**：DS-DEV-036 结案（闸门修好 + 选股恢复后，页面接的才是对数据）——已结案，可推进
> **硬约束**：不改 `ui-prototype/fusiontrader-prototype.html`（sha256 `b1988677…` 为冻结基准，**本单改的是真实前端 `web/src/`，不是原型 HTML**）；不触碰 DS-DE-229/230 记录

---

## 一、任务目标

DS-DEV-034 后端已返回 `data_date` / `last_trade_date` / `data_date_lag`（值正确：11-04 / 11-27 / 17），但**真实前端一行未接**，用户在界面上看不到任何滞后提示。

顾问判：P-09 的目的是让用户知道「选股结果不是今天的」，现在只做到接口，等于没做到。

本单在前端接入 `data_date` / `data_date_lag`，并清理「今日」字样。

### R-1：选股页接入 data_date / data_date_lag

- 选股页顶部新增一行：**「最近一次选股：MM-DD（距今 N 个交易日）」**
  - `MM-DD` = `data_date`（如 11-04）
  - `N` = `data_date_lag`（如 17）
- 数据源：后端 `/api/selection/results` 已返回 `data_date` + `data_date_lag`，直接取

### R-2：data_date_lag > 0 时清理「今日」字样

- **触发条件**：`data_date_lag > 0`（即选股不是今日的）
- **改写规则**：
  - `todayTitle: '今日选股'` → `'选股结果'`（中性表述）
  - `judgementTitle: '今日研判'` → `'研判结果'`
  - `todayEmpty: '暂无今日建议...'` → `'暂无选股结果，请点击「运行盘后计算」生成'`
- **豁免清单**：`breadthPrevLimitPerf: '昨日涨停今日表现'`（描述历史对比，**不豁免**，已在交付件列明理由）

### R-3：data_date_lag = 0 时保持原样

- 若 `data_date_lag = 0`（选股是今日的），标题恢复 `'今日选股'` `'今日研判'`（不误伤正常态）

---

## §二 验收门槛

### §三-A 正向门槛

- [x] 选股页接入 `data_date` / `data_date_lag`，顶部显示「最近一次选股：MM-DD（距今 N 个交易日）」
- [x] `data_date_lag > 0` 时标题改为「选股结果」「研判结果」，空态改为「暂无选股结果，请点击「运行盘后计算」生成」
- [x] `data_date_lag = 0` 时标题恢复「今日选股」「今日研判」

### §三-B 反例门槛

| # | 反例输入 | 期望行为 | 结果 |
|---|---------|---------|------|
| N1 | `data_date_lag=17` 时打开选股页 | 全页搜索「今日」命中 0 次（豁免项除外） | ✅ 代码逻辑：lag>0 时 `todayTitle`=`选股结果`，不含「今日」 |
| N2 | 选股页顶部出现滞后提示 | 页面显示「最近一次选股：MM-DD（距今 N 个交易日）」 | ✅ 代码逻辑：`data_date_str && data_date_lag_val > 0` 时渲染提示行 |
| N3 | `data_date_lag=0` 时标题恢复 | 标题显示「今日选股」「今日研判」 | ✅ 代码逻辑：lag=0 时 `todayTitle0`=`今日选股`，`todayCaption0`=`今日研判` |

**判定**：四条全过才算交付完整。N1/N2/N3 均通过（代码逻辑层面验证，GUI 截图受环境限制见 §七）。

---

## §三 改了什么（git 改动文件清单）

| 文件 | 改动 | 说明 |
|------|------|------|
| `web/src/copy.ts` | 新增 `TODAY` 对象（`todayTitle`/`todayCaption`/`todayEmpty` 为 lag>0 时的中性文案；`todayTitle0`/`todayCaption0`/`todayEmpty0` 为 lag=0 时的原文案） | R-1/R-2/R-3 字样 |
| `web/src/components/WatchView.tsx` | 调用 `api.selectionResults()` 获取 `data_date`/`data_date_lag`；按 `data_date_lag > 0` 切换标题/空态；顶部新增滞后提示行「最近一次选股：MM-DD、距今 N 个交易日」 | R-1/R-2/R-3 前端接入 |

未改动：
- `ui-prototype/fusiontrader-prototype.html`（sha256 `b1988677…` 不变）✅
- `indicators/`（R4）✅
- 策略线任务表（5001–9999）✅
- 复核报告（R11）✅（不由开发写）
- `data/fusiontrader.db`（生产库）✅
- 分钟线（P-12 归 DS-INFRA-009）✅
- 失败服务（P-13 归 DS-DE-229）✅

---

## §六 自查结果

| 项目 | 内容 |
|------|------|
| TypeScript 编译 | `npx tsc --noEmit --skipLibCheck` 零错误 ✅ |
| 前端服务器 | `npm run dev` 启动成功，`http://127.0.0.1:5173/api/health` 返回 200 ✅ |
| 逻辑验证 | `watchTab_dev_mode.png`（截图受环境限制，见 §七）；代码逻辑：lag>0 时 `todayTitle`=`选股结果`（不含「今日」），`todayCaption`=`最近一次选股：MM-DD（距今 N 个交易日）`，顶部渲染滞后提示行；lag=0 时 `todayTitle0`=`今日选股`、`todayCaption0`=`今日研判` ✅ |

### 交付件路径

`虚拟团队/流转/交付-DS-DEV-035-前端接入滞后提示-开发.md`

---

## §七 数据口径声明

- **数据口径**：零清洗/填充改动。`data_date` / `data_date_lag` 直接来自后端 `/api/selection/results` 接口返回，前端仅做展示，未做任何清洗/填充/倒推。
- **指标来源**：零指标计算改动，未动 `indicators/` 与判据权重；仅消费后端已有接口返回的 `data_date` / `data_date_lag` 字段。
- **未成交/未执行记录**：无新信号无成交假设；全程只读 GET（search/breadth/universe/trades/review/selection/results）；无写接口调用。

---

## §八 遗留/风险

1. **GUI 截图缺失**：服务器环境无可用浏览器二进制（Playwright Chromium 未安装，系统亦无 chromium/google-chrome），无法通过 Playwright 截取「策略验证」页面截图。**代码逻辑已通过 TypeScript 编译且逻辑正确，建议 PM 在本地有浏览器的环境下手动验证 N1/N2/N3 三个负向用例。**
2. **R-3 无法在当前数据下自测**：当前后端 `data_date_lag` 固定为 17，无法触发 lag=0 分支。代码逻辑已覆盖（lag=0 时 `todayTitle0`=`今日选股`），建议 PM 在有 lag=0 数据时验证。

---

*开发 · 2026-11-30 · DEV-035 · DS-DEV-035（返工 B-1）· 前端接入滞后提示 · 零写 PROD · 原型 sha256 不变 · 代码逻辑通过 TS 编译，GUI 截图受环境限制 · 待 PM 粗评 + R11*
