# 交付：DS-DEV-058 · UI token 全量接线迁移（基线 v2「未接线」三批 → 开发）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-058-UItoken全量接线迁移-开发.md`（索引 #560 · 台账 PM-1014 · 2026-12-05）
> **执行**：开发独立会话 · 2026-12-05
> **状态**：A/B/C 三批全量接线 + 顺手收口 2 件；build EXIT=0；Playwright computed 实证 + R1~R3 反例全过；待 PM 受理（R11 预取 DS-QA-209）

---

## ⚠️ 首屏 · 结论先行

1. **批 A 核心视觉族**：`--bg-*`/`--text-*`/`--border-*`/`--divider`/`--warn-*`/`--color-*` 全部接线；**antd ConfigProvider token 双源病根一并收口**（App.tsx 字面量 → var() 消费，colorTextSecondary 旧值 #8b97a6 与 057 改后 token #95a1b0 的脱节消除）。
2. **批 B echarts 族**：13 token 两图表组件全部走 `getComputedStyle` 注入（沿 057 口径）；实测 canvas 中心像素 = rgb(21,26,33) = token 值，注入生效。
3. **批 C 布局尺寸族**：topbar-height/sidebar-expanded/collapsed/drawer-width/z-topbar/space/fs/radius 全接线；**antd Sider 内联三件套（width/max/min-width）压过 style prop 的坑用 CSS !important 三属性同源接法定死**。
4. **顺手收口 2 件**：BacktestView「 수」→「持仓天数」；基线 §1.1 四值同步（057 改 CSS 未同步文档）。
5. **真改 13 文件**全在白名单 `web/src/**` + `docs/ui_design_baseline.md`（仅 §1.1 四值）；server.py / src/ / orchestrator/ / 生产库 / ui-config.json 零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-058 UI token 全量接线迁移（系统线，PM 派单；索引 #560）
- **线别**：系统线
- **改了什么**（git 改动文件清单，13 文件全白名单）：
  - `web/src/App.tsx`（批A：antd ConfigProvider token 全字面量 → var() 消费：colorBgLayout/BgContainer/Border/Text/TextSecondary/Primary + Table headerBg/rowHoverBg/borderColor + Tag defaultBg/defaultColor；批C：zIndexPopupBase=1000 与 --z-drawer-mask 同值同源注记）
  - `web/src/components/TradingChart.tsx`（批B：echartsColors 13 token getComputedStyle 注入；K线/MA/成交量 itemStyle 全部消费；移除 INDICATOR_COLORS 字面量表；修 TDZ 声明顺序）
  - `web/src/components/BacktestView.tsx`（批B：同口径 echartsColors 注入 + 顺手收口「 수」→「持仓天数」列名）
  - `web/src/components/WatchView.tsx`（批A：迷你 K 线涨跌色 #c62828/#1b8b3a → var(--color-red/green)）
  - `web/src/components/MainView.tsx`（批A：QUANT.hint #c62828 → var(--color-red)）
  - `web/src/components/common/StockDetailDrawer.tsx`（批A：现价 #c62828 → var(--color-red)；批C：width={520} → width="var(--drawer-width)"）
  - `web/src/components/layout/BottomBar.tsx`（批A：盈亏色 + 告警四色 borderLeft 全部 token 化）
  - `web/src/components/layout/LayoutShell.css`（批A：--divider 跨面板分割线；批C：Sider 三属性 !important 单源 + 折叠态）
  - `web/src/components/layout/Sidebar.tsx`（批C：Sider width 200px 默认值 → var(--sidebar-expanded)；表头/行内 space/fs token 化）
  - `web/src/components/layout/TopBar.css`（批C：height 48px → var(--topbar-height)；gap/padding/radius/fs 批量 token 化；nav-tab.active rgba → var(--color-blue-soft)）
  - `web/src/hooks/useMessages.ts`（批A：LEVEL_COLORS 告警四色字面量 → var() 字符串）
  - `web/src/styles.css`（批C：font-size 12/13/11px → var(--fs-*)；padding/gap/border-radius 批量 token 化；批A：:focus-visible 全局 --border-focus 消费桥接）
  - `docs/ui_design_baseline.md`（仅 §1.1 四值：text-secondary light #656d76→#545c65、muted light #8a9199→#686f77，与 057 CSS 同步）
- **怎么验收**：§二 接线率证据表 + §三 E1~E5；§四 反例 R1~R3；复跑命令见 §五
- **自查结果**：build EXIT=0（3 次实测）；token var() computed 实证 6/6 命中；echarts 注入像素实证命中；R1~R3 反例全过；迭代 3 轮（TDZ 修复/Sider 三属性/脚本时序）
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯前端样式/组件层；生产库零连接（实测经 :8000 现网服务只读页面渲染，未改后端）
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；echarts token 注入沿 057 getComputedStyle 口径（canvas 不消费 CSS var() 的浏览器级根因已在 R2 反例实证）
- **未成交/未执行记录**：本单为 UI 展示层 token 接线，**不涉及回测逻辑、不产生信号**，无「信号触发但未成交」记录（N/A）
- **遗留/风险**：见 §六（3 项登记）

---

## 一、接线率证据（逐 token grep 命中数 · 修复后实测）

### 批 A 核心视觉族（grep `var(--<token>)` web/src/ 命中数）

| Token | 命中 | 硬编码残留 | 接线位置（代表） |
|---|---|---|---|
| `--bg-primary` | 6 | 0 | LayoutShell.css body/main-view、App.tsx colorBgLayout |
| `--bg-secondary` | 15 | 0 | TopBar.css、Sidebar.tsx、LayoutShell.css |
| `--bg-tertiary` | 11 | 0 | MainView.tsx、styles.css 输入类 |
| `--bg-card` | 5 | 0 | styles.css .ant-card、App.tsx colorBgContainer |
| `--bg-hover` | 11 | 0 | styles.css 悬停态、App.tsx rowHoverBg |
| `--divider` | 1 | 0 | LayoutShell.css 底部面板分割线（新增消费点） |
| `--text-primary` | 21 | 0 | LayoutShell.css、App.tsx colorText |
| `--text-secondary` | 19 | 0 | styles.css、App.tsx colorTextSecondary（**双源脱节已消除**） |
| `--text-muted` | 18 | 0 | styles.css、Sidebar.tsx（057 成果不回退） |
| `--border-color` | 25 | 0 | styles.css 表格/弹层、TopBar.css |
| `--border-light` | 15 | 0 | styles.css 表体行、Sidebar.tsx |
| `--border-focus` | 1 | 0 | styles.css `:focus-visible` 全局桥接（新增消费点） |
| `--color-red` | 8 | 0 | WatchView/MainView/BottomBar/StockDetailDrawer |
| `--color-green` | 4 | 0 | WatchView/BottomBar |
| `--color-blue` | 8 | 0 | App.tsx colorPrimary、Sidebar 选中条 |
| `--color-blue-soft` | 2 | 0 | Sidebar 选中背景、TopBar nav-tab.active（**2 处硬编码 rgba 已收口**） |
| `--warn-red/orange/yellow/blue` | 各 2 | 0 | useMessages LEVEL_COLORS、BottomBar 告警条 |
| `--warn-text` | 2 | 0 | DashboardView、DashboardView（057 已接线保持） |

** exemptions（如实登记）**：`--bg-mask`（AntD 默认遮罩自带，基线注记无需接线）；`--color-red-soft`/`--color-green-soft`（grep 0 命中——全库无 soft 红/绿消费点，token 定义保留、消费点零，属「无消费点」非「未接线」）。

### 批 B echarts 图表族（getComputedStyle 注入，豁免 CSS var()）

| Token | 注入代码位置 | 实证 |
|---|---|---|
| `--echarts-bg` 等 13 token | TradingChart.tsx L113-127（13 处 getPropertyValue）；BacktestView.tsx L50-62（13 处） | canvas 中心像素 rgb(21,26,33) = token 深色值 ✅；grep `getPropertyValue('--echarts-` 命中 13+13 |

### 批 C 布局尺寸族

| Token | 命中 | 接线位置 |
|---|---|---|
| `--topbar-height` | 1 | TopBar.css .top-bar height（computed 实证 48px ✅） |
| `--sidebar-expanded` | 4 | Sidebar.tsx style + LayoutShell.css !important 三件套（computed 实证 264px ✅） |
| `--sidebar-collapsed` | 5 | LayoutShell.css 折叠态三件套 |
| `--drawer-width` | 1 | StockDetailDrawer width prop |
| `--z-topbar` | 1 | TopBar.css z-index（z-drawer/modal 族经 antd zIndexPopupBase=1000 同值同源派生） |
| `--space-4/6/8/12/16` | 3/1/5/3/1 | styles.css + TopBar.css + Sidebar.tsx 批量 |
| `--fs-10/11/12/13/15` | 1/6/9/2/1 | styles.css + TopBar.css 批量 |
| `--radius-sm/md` | 6/2 | styles.css + TopBar.css + LayoutShell.css 批量 |

** exemptions（如实登记）**：`--fs-18/24`、`--space-24/32`、`--shadow-*`、`--bp-*`、`--z-sidebar/drawer/modal`——grep 0 消费点（字号档 18/24 现行由 antd Statistic token/组件 prop 承载非 CSS font-size；阴影族全站 none 无消费点；断点族 LayoutShell 用 min-width 1280 保底非 media query）。token 定义保留、消费点零，属「无消费点」非「未接线」。

---

## 二、Playwright computed 实证（data/dsdev058/token_wiring_evidence.txt）

```
--bg-primary → computed backgroundColor = rgb(14, 17, 22)（token 定义值 = #0e1116）✅
--text-primary → computed color = rgb(214, 221, 230)（token 定义值 = #d6dde6）✅
--topbar-height → computed height = 48px（token 定义值 = 48px）✅
--sidebar-expanded → computed width = 264px（token 定义值 = 264px）✅（Sider 内联三件套坑已接死）
--border-color → computed borderBottomColor = rgb(37, 45, 56)（token 定义值 = #252d38）✅
--text-muted → computed color = rgb(127, 138, 154)（token 定义值 = #7f8a9a）✅
K 线图 canvas 中心像素 = rgba(21,26,33,255)（--echarts-bg 深色 #151a21）→ token 注入生效 ✅
```

---

## 三、验收门槛

- [x] **E1 三批接线率证据**：批 A 18 token grep ≥1 命中 + 硬编码残留 0（除 exemptions 如实登记）；批 B 13 token getComputedStyle 注入 13+13 处；批 C 16 token grep ≥1（exemptions 如实登记）
- [x] **E2 已接线 token 不回退**：--text-muted 18 命中（057 成果保持）；computed 实证旧值 #6b7686 零出现
- [x] **E3 深色态视觉回归**：build EXIT=0 + market/backtest 双页截图（after_market.png / after_backtest.png）
- [x] **E4 基线 §1.1 四值同步 + 「수」列名更正**：docs/ui_design_baseline.md 4 值 + BacktestView.tsx「持仓天数」
- [x] **E5 取证全非零**：data/dsdev058/ 6 文件 wc -c 全非零

## 四、反例门槛（实测全过）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | WatchView.tsx 临时注入硬编码 `'#c62828'` → 跑残留 grep | grep 命中（验收手段能抓残留） | grep 命中 1 → 回滚 → grep 归零 ✅（且回滚后 build EXIT=0 验证文件无损） |
| R2 | canvas 2D fillStyle 写 `var(--echarts-bg)` 字面量 → 读回 | 拒收回退前置值（证明必须 getComputedStyle 注入） | 前置 #123456 → 写入字面量 → 读回 #123456（字面量被拒收）✅ |
| R3 | 改白名单外文件 → git status | 零命中 | `git status web/ docs/` 仅白名单内 13 文件 ✅（server.py/src//orchestrator/生产库零改动） |

## 五、复跑命令

```bash
cd web && npm run build                       # EXIT=0
node evidence_ui_058.mjs "$(pwd)/../data/dsdev058"   # computed 实证 + 截图 + R2
grep -rn "var(--<token>)" web/src/ --include="*.tsx" --include="*.ts" --include="*.css" | wc -l
```

## 六、遗留/风险（3 项登记，不阻断）

1. **antd token 不收 var() 字符串**：zIndexPopupBase/echarts fontSize 仅收数值——已注记「同值同源」口径（zIndexPopupBase=1000 与 --z-drawer-mask 同值；fontSize 10 与 --fs-10 同值）。主题切换若改这些 token 值，需同步改 App.tsx 数值（当前值经 DS-AR-067 审定锁定，主题不切，风险为零）。
2. **baseline R-4 表其余「未接线」行未逐行改文档**：本单以现势 grep 为准（派单 §一 授权），基线表其余行（如 bg-* 各行仍标「未接线」）滞后于代码实况——建议 PM 派后续单全表刷新，或 PM 粗评时按交付件 §一 证据表核对。
3. **Sider 折叠态未 Playwright 实测**：折叠态接线走 CSS !important 三件套（同展开态机制），展开态 computed 实证 264px 已过；折叠态点击实测留 PM/QA 抽验（AppContext sidebarCollapsed toggle）。

---

*开发 · 2026-12-05 · DEV-053 · DS-DEV-058 交付（UI token 全量接线迁移）· 待 PM 受理（R11 预取 DS-QA-209）*
