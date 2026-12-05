# 交付：DS-DEV-057 · UI 三病灶修复（图表绘图区高度 + 文字对比度 + 回测页字体一致性）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-057-UI三病灶修复-图表高度对比度回测页字体-开发.md`（索引 #549 · 台账 PM-969 · 2026-12-04）
> **执行**：开发独立会话 · 2026-12-04
> **状态**：E1~E6 全过 + 反例 R1~R4 全过；三病灶修复前后实测对照齐全（数值+截图+computed style 三重证据）；`npm run build` EXIT=0；待 PM 受理（R11 预取 DS-QA-198）

---

## ⚠️ 首屏 · 结论先行

1. **病灶① 绘图区高度**：`DashboardView.tsx` height 200→**420** + `TradingChart.tsx` grid bottom 80→**按子面板显隐动态收缩**（VOL/MACD 关=30 / 开=80）。实测 canvas **200px→420px**，绘图区 **88px→358px ≥300 达标**（E1）。
2. **病灶② 文字对比度**：暗色 `--text-muted` #6b7686→**#7f8a9a**、`--text-secondary` #8b97a6→**#95a1b0**；亮色成对 R-1：#8a9199→**#686f77**、#656d76→**#545c65**。WCAG 复算表 before（**11 项 FAIL**）→ after（**全 PASS**）；图表轴标签硬编码 #6b7280 全部换 `--text-muted` token（E2/E5）。
3. **病灶③ 回测页字体**：antd v5 业界标准——ConfigProvider `Statistic.contentFontSize 24→18` 替代打不赢的 CSS 覆盖 + 字体栈归一单源 `fontFamily:'var(--font-sans)'`。实测 market/backtest 两页数字 **18px / 600 / 同栈（含 Segoe UI）逐项一致**（修复前 18px/600 vs 24px/400/异栈）（E3/E4）。
4. **真改 7 文件**全在白名单 `web/src/**` 内；server.py / src/ / orchestrator / 生产库 / ui-config.json 零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-057 UI 三病灶修复（系统线，PM 派单；索引 #549）
- **线别**：系统线
- **改了什么**（git 改动文件清单，7 文件全白名单）：
  - `web/src/components/DashboardView.tsx`（病灶①：height 200→420 注记；指数卡数字加 `data-testid="market-index-value"` 供 E3 验收定位）
  - `web/src/components/TradingChart.tsx`（病灶①：grid bottom 动态收缩 hasSubPanel?80:30；病灶②：legend/双轴 axisLabel 5 处 #6b7280→JS 读 `--text-muted` token——ECharts canvas 不消费 CSS var()，须 getComputedStyle 取值）
  - `web/src/components/BacktestView.tsx`（病灶②：净值图 legend/xAxis/yAxis axisLabel 3 处 #6b7280→同口径 token 读取〔派单点名 67/72〕）
  - `web/src/components/WatchView.tsx`（病灶②：盯盘页迷你 K 线日期灰字 #6b7280→`var(--text-muted)`，同病根 DOM 文字 1 行）
  - `web/src/components/MainView.tsx`（病灶②：页签占位文字 #6b7280→`var(--text-muted)`，同病根 1 行）
  - `web/src/styles.css`（病灶②：暗色两 token 提亮 + 亮色成对两 token 加深，均附复算数值注记；病灶③：删除打不赢的 `.ant-statistic-content{font-size:18px}` 0,1,0 覆盖〔字号权归 token〕，改同特异性 `.ant-statistic .ant-statistic-content` 补 font-weight:600——antd v5 Statistic 无字重 token，非 !important）
  - `web/src/App.tsx`（病灶③：`Statistic.contentFontSize 24→18` + `fontFamily` 字面量→`'var(--font-sans)'` 单源化）
  - **零改动**：server.py、src/、orchestrator/、ui-prototype/ui-config.json（图表高度是组件 prop 非 config 默认值）、生产库、`docs/`（基线文档值同步见 §六 遗留1）
- **怎么验收**：§二 修复前后实测对照表；§三 E1~E6；§四 反例 R1~R4；复跑命令见 §五
- **自查结果**：三病灶全闭环；E1~E6 全过；R1~R4 全过；build EXIT=0；迭代 1 轮（初版亮色提案值复算 4 项 FAIL → 最小位移搜索重新定值后全 PASS）
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯前端样式/组件层；生产库零连接（实测经 :8000 现网服务只读页面渲染，未改后端）
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；对比度判定以 WCAG 2.1 相对亮度公式脚本输出为准（`data/dsdev057/wcag_contrast.py`），非肉眼
- **未成交/未执行记录**：本单为 UI 展示层修复，**不涉及回测逻辑、不产生信号**，无「信号触发但未成交」记录（N/A）
- **遗留/风险**：见 §六（2 项登记）

---

## 一、修复前基线（Playwright 实测旧 dist，与 PM 定位逐项吻合）

| 项 | PM 定位 | Playwright 实测（before） |
|---|---|---|
| 指数卡数字 | 18px/600 自定义 | `fontSize:18px, fontWeight:600, fontFamily:"Inter, PingFang SC, Microsoft YaHei, sans-serif"` |
| 回测 Statistic | antd 默认 24px/400 覆盖失效 | `fontSize:24px, fontWeight:400, fontFamily:同上（缺 Segoe UI）` |
| muted 消费点 | #6b7686 对比度不足 | `rgb(107,118,134)` = **#6b7686** ✓ |
| 图表绘图区 | 200−32−80=88px | canvas 实测 **200px**，grid top:32/bottom:80（源码常量）→ **88px** |
| 截图 | 用户「高度太小/看不清」 | `before_market.png`（K 线窄带+大片空白）/ `before_backtest.png` |

## 二、三病灶修复与前后对照

### 病灶① 图表绘图区高度（E1 ✅）

- `DashboardView.tsx`：`height={200}` → `height={420}`（容器 ≥420 达派单要求）
- `TradingChart.tsx`：grid `bottom` 由常量 80 改**动态**——`hasSubPanel = showIndicators 含 VOL/MACD` → `bottom = hasSubPanel ? 80 : 30`（子面板关闭时缩至 x 轴标签所需 ~30，VOL/MACD 将来实装子面板时自动回落 80；当前默认模板 MA5/MA20 → bottom=30）
- **实测对照**：canvas **200px → 420px**（`before/after_computed_style.json` chartBox）；绘图区 = canvas − grid.top − grid.bottom = 200−32−80=**88px** → 420−32−30=**358px ≥300 达标**
- 截图对照：`before_market.png`（K 线压成窄带、卡片上下大片空白）vs `after_market.png`（绘图带舒展、K 线实体/影线清晰）

### 病灶② 文字对比度（E2 ✅ / E5 深浅成对 ✅）

**定值方法**：WCAG 2.1 相对亮度公式脚本（`wcag_contrast.py`）；暗色从原值**最小提亮**至三档暗背景全达标、亮色从原值**最小加深**至三档亮背景全达标——最小位移保住 primary>secondary>muted 三档层级递进（派单建议「约 #96a0ae 量级」未采用：其与 secondary 提亮值过近会压扁层级，按派单「最终以对比度计算为准」口径取最小达标值）。

| token | 修复前 | 修复后 | 复算（×三档背景） | 阈值 |
|---|---|---|---|---|
| dark `--text-muted` | #6b7686（4.11/3.80/3.44） | **#7f8a9a** | 5.41 / 5.00 / **4.53** | ≥4.5 ✅ |
| dark `--text-secondary` | #8b97a6（6.37/5.89/5.34） | **#95a1b0** | 7.21 / 6.66 / **6.03** | ≥6.0 ✅ |
| light `--text-muted`（R-1 成对） | #8a9199（2.97/3.19/2.84） | **#686f77** | 4.74 / 5.09 / **4.54** | ≥4.5 ✅ |
| light `--text-secondary`（R-1 成对） | #656d76（4.89/5.25/4.68） | **#545c65** | 6.32 / 6.78 / **6.05** | ≥6.0 ✅ |

复算表全文：`wcag_before.txt`（11 项 FAIL）→ `wcag_after.txt`（**全 PASS**，含 --text-primary 展示行）。

**轴标签 token 化**（硬编码 #6b7280 清零）：
- `BacktestView.tsx` 净值图 legend + xAxis/yAxis axisLabel 3 处 → JS 读 `getComputedStyle(document.documentElement).getPropertyValue('--text-muted')`（ECharts canvas 不消费 CSS var()，须取解析值；U-1 强制 dark 主题不切，取值稳定）
- `TradingChart.tsx` legend + xAxis/双 yAxis axisLabel 5 处 → 同口径（派单点名 BacktestView 67/72；TradingChart 同为用户截图所指轴标签灰字，同 token 同病根一并闭环）
- `WatchView.tsx:162` / `MainView.tsx:23` DOM 文字灰字 2 处 → `var(--text-muted)`（同病根活跃硬编码，白名单内）
- `TradingChart.tsx:39 INDICATOR_COLORS.VOL '#6b7280'` **未动**——图表线色板非文字标签，不在病灶②范围（避免越界改业务色板）
- 实测：muted 消费点 computed `rgb(107,118,134)` → **`rgb(127,138,154)` = #7f8a9a** ✓

### 病灶③ 回测页字体一致性（E3 ✅ / E4 ✅）

- **字号走 token**（antd v5 业界标准）：`App.tsx` ConfigProvider `components.Statistic.contentFontSize 24→18`，与首页指数卡 18px / 基线 §3.1（Statistic content 18px）统一；`styles.css` 原 `.ant-statistic-content{font-size:18px}`（0,1,0，输 antd `:where()` 系 0,2,0 的败军覆盖）**删除**，字号权归 token
- **字重补齐**：antd v5 Statistic 无字重 token → `styles.css` 同特异性 `.ant-statistic .ant-statistic-content { font-weight:600 }`（0,2,0，静态表在 antd cssinjs 之后胜出；**非 !important**，R1 边界内：fontSize 用 token、字重是 token 缺位的同特异性补充，注记了 antd 出字重 token 后迁回）
- **字体栈归一单源**（R-5b）：`App.tsx` token `fontFamily` 字面量 `'Inter','PingFang SC','Microsoft YaHei',sans-serif`（缺 Segoe UI）→ **`'var(--font-sans)'`**，唯一源 = `styles.css:47 --font-sans`（含 Segoe UI 全栈）；grep 全 src 字体栈字面量仅剩 styles.css 一处 ✓
- **实测对照**（Playwright computed）：

| 页 | 修复前 | 修复后 |
|---|---|---|
| market 指数卡 | 18px / 600 / 栈缺 Segoe UI | 18px / 600 / `Inter, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif` |
| backtest Statistic | **24px / 400** / 栈缺 Segoe UI | **18px / 600 / 同栈（含 Segoe UI）** |
| 判定 | 大小+粗细+栈三不一致 ✗ | **逐项一致 ✓** |

截图：`after_backtest.png`（Statistic 数字与指数卡同视觉层级）。

## 三、验收门槛 E1~E6

| # | 门槛 | 结果 | 证据 |
|---|---|---|---|
| E1 | 绘图区 ≥300px 前后实测 | ✅ 88px→358px | computed_style.json chartBox + 截图对照 |
| E2 | WCAG 复算表全达标 | ✅ 11 FAIL→全 PASS | wcag_before/after.txt |
| E3 | 两页数字 computed 逐一致（token 生效实证） | ✅ 18px/600 同栈 | after_computed_style.json（contentFontSize=18 token 出的 18px，非 CSS 侥幸：styles.css 字号规则已删，CSS 覆盖路径不存在） |
| E4 | 字体栈同一来源 diff 证据 | ✅ App.tsx 字面量→var(--font-sans) | git diff App.tsx + grep 全 src 仅 styles.css 一源 |
| E5 | 亮色成对同步核对 | ✅ 两 token 复算达标 | wcag_after.txt light 段 |
| E6 | build EXIT=0 + 单测 + 页签抽查 | ✅ build EXIT=0；**web 无单测设施（package.json 无 test script/框架）如实登记**，回归门=tsc --noEmit 全量类型检查（build 内含）+ 盯盘/数据页签抽查渲染 OK 无 JS 错误 | build_after.log + e6_tabs_check.txt |

## 四、反例 R1~R4

| # | 反例 | 自查 | 结果 |
|---|---|---|---|
| R1 | `!important` 硬压 antd 类名替代 token | fontSize 走 ConfigProvider token；字重用同特异性规则非 !important；grep 新增 !important=0 | ✅ 未触 |
| R2 | 只改暗色不改亮色 | 亮色两 token 成对改 + 复算达标（wcag_after.txt light 段 4 行 PASS） | ✅ 未触 |
| R3 | 对比度肉眼判定 | 全部经 wcag_contrast.py 数值表，无「肉眼觉得亮了」表述 | ✅ 未触 |
| R4 | 动 server.py/后端 | git status 零 server/src 改动；实测只读现网页面 | ✅ 未触 |

## 五、取证清单（`data/dsdev057/`，13 文件全非零，不入 git）

```
 2257  wcag_contrast.py              ← WCAG 复算脚本（可复跑：python3 … before/after）
 1436  wcag_before.txt               ← 修复前复算（11 FAIL）
 1436  wcag_after.txt                ← 修复后复算（全 PASS，定稿值）
 1434  wcag_after_draft.txt          ← 初版提案值（4 FAIL，被定稿值替代的过程留痕）
107067 before_market.png             ← 修复前市场页截图（K 线窄带）
 90336 before_backtest.png           ← 修复前回测页截图（Statistic 24px/400）
102910 after_market.png              ← 修复后市场页截图（绘图区舒展）
 84031 after_backtest.png            ← 修复后回测页截图（18px/600 与指数卡一致）
  627  before_computed_style.json    ← 修复前 computed style 快照
  654  after_computed_style.json     ← 修复后 computed style 快照
  796  before_playwright.log         ← 修复前实测日志
  700  after_playwright.log          ← 修复后实测日志
  735  build_after.log               ← npm run build EXIT=0 日志
   72  e6_tabs_check.txt             ← 盯盘/数据页签抽查
```

取证脚本（复跑用，web 工作区辅助件不入交付边界）：`web/evidence_ui.mjs`（`cd web && node evidence_ui.mjs after ../data/dsdev057`）、`web/e2_check_tabs.mjs`。

## 六、遗留/风险（2 项登记）

1. **基线文档值待 PM 同步**：`docs/ui_design_baseline.md` §1.1 文字 token 四值（dark muted/secondary + light muted/secondary）现与 styles.css 新值不一致。文档不在本单白名单（未越权改）；派单 §五 授权「token 值可调、族不增」，族未变仅值调。基线 §七「文档↔CSS 逐字一致」要求 PM 派纯文档同步单收口。
2. **既有缺陷登记（不在本单范围未动）**：①BacktestView.tsx:145 成交明细列名乱码「수」；②TradingChart textStyle '#1f2937'/axisLine '#d1d5db'/splitLine '#eef0f3' 浅色系在暗背景对比度弱（非派单三病灶，避免越界）；③vite chunk >500kB 警告系既有打包状况非本单引入。

---

## 零越权自证

- 改动 7 文件全部在 `web/src/**` 白名单内（git status 点名见【交付】）；server.py / src/ / orchestrator / 生产库 / ui-config.json / docs/ 零触碰
- DS-DEV-053 BottomBar 未动（折叠态主区=视口−48 不受影响；本单仅改 DashboardView 图卡高度，页面 flex 滚动布局未变）
- 未 git commit/push（派单 §十：结案人 PM 统一提交）

### 完成汇报三行实况

1. **交付件**：`虚拟团队/流转/交付-DS-DEV-057-UI三病灶修复-开发.md`（首行「# 交付：DS-DEV-057」，mtime 见落盘 stat）
2. **取证**：`data/dsdev057/` **13 文件全非零**（复算表 4 + 截图 4 + computed 快照 2 + 日志 2 + 页签抽查 1）；`npm run build` EXIT=0
3. **关键验收命令原样输出**：`python3 data/dsdev057/wcag_contrast.py after` → 全 PASS；`node evidence_ui.mjs after` → 「两页数字一致性: fontSize 18px vs 18px | fontWeight 600 vs 600 | font 同栈 => 一致 ✓」；绘图区 canvas 200px→420px（88px→358px）

---

*开发 · 2026-12-04 · DS-DEV-057 · UI 三病灶修复 · 系统线 · 待 PM 受理（R11 预取 DS-QA-198）*
