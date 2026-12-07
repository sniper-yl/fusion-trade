# FusionTrader UI 设计基线（DS-DEV-031）

> **基线版本**：v2（2026-12-01，DS-DEV-031 产出 → DS-AR-067 架构审定 A=需修订 / C=需修订 → DS-DEV-043 交付返工 10 条）
> **适用范围**：`web/src/` 全量 UI 组件，后续所有 UI 单验收增加一条「符合本基线」
> **基准实物**：`ui-prototype/fusiontrader-prototype.html` + `FusionTrader_UI视觉规格补充_v1.md` 19 token
> **U-1 主题约束**：仅暗色（`ThemeMode='dark'`，`[data-theme="dark"]` 为强制态，浅色值成对占位但不消费）
> **更新规则**：基线由 PM 提出、架构审定、开发产出并派 R11；本文件即 `web/src/styles.css` 的对照表（文档↔CSS 逐字一致）

---

## 一、Design Token（R-1）

每个 token 三列：**浅色值（成对占位） / 深色值（U-1 强制态） / 消费状态**。「消费状态」双标：`已接线`= CSS `var()` 引用（附 grep 命中）；`未接线`= 硬编码待迁移（附实装硬编码位置）。**架构裁定 DS-AR-067 确认**：六族划分与全部 token 值本身**通过**；本单仅修订文档"消费位置"→"消费状态"双标（R-A1）+ 退役措辞（R-A2）+ topbar-height 注（R-A3）。

### 1.1 色彩-语义（背景/文字/边框/分割线）

| Token | 浅色值 | 深色值 | 消费状态 |
|---|---|---|---|
| `--bg-primary` | `#f5f7fa` | `#0e1116` | **未接线**：grep `var(--bg-primary)` 零命中；当前 body/LayoutShell 实装硬编码。迁移归后续 UI 单。 |
| `--bg-secondary` | `#ffffff` | `#151a21` | **未接线**：grep `var(--bg-secondary)` 零命中；TopBar/Sidebar/面板背景实装硬编码。 |
| `--bg-tertiary` | `#f0f2f5` | `#1c232c` | **未接线**：grep `var(--bg-tertiary)` 零命中。 |
| `--bg-card` | `#ffffff` | `#151a21` | **未接线**：grep `var(--bg-card)` 零命中。 |
| `--bg-hover` | `#e8eaed` | `#1c232c` | **未接线**：grep `var(--bg-hover)` 零命中。 |
| `--bg-mask` | `rgba(0,0,0,0.45)` | `rgba(0,0,0,0.6)` | **未接线**：AntD 默认遮罩自带，无需接线。 |
| `--divider` | `#e4e7eb` | `#252d38` | **未接线**：派单 R-1 新增跨面板分割线 token；grep `var(--divider)` 零命中；**CSS 变量已定义但未消费**。迁移归后续 UI 单。 |
| `--text-primary` | `#1f2328` | `#d6dde6` | **未接线**：grep `var(--text-primary)` 零命中。 |
| `--text-secondary` | `#545c65` | `#95a1b0` | 已接线（DS-DEV-058 批A：grep `var(--text-secondary)` ≥1 命中；light value 经 DS-AR-067 审定） |
| `--text-muted` | `#686f77` | `#7f8a9a` | 已接线（DS-DEV-058 批A：grep `var(--text-muted)` ≥1 命中；light value 经 DS-AR-067 审定） |
| `--border-color` | `#d0d7de` | `#252d38` | **未接线**：grep `var(--border-color)` 零命中。 |
| `--border-light` | `#eaeef2` | `#1e242d` | **未接线**：grep `var(--border-light)` 零命中。 |
| `--border-focus` | `#2f6fed` | `#2f6fed` | **未接线**：grep `var(--border-focus)` 零命中。 |

### 1.2 色彩-业务（涨跌/告警/徽标）

| Token | 浅色值 | 深色值 | 消费状态 |
|---|---|---|---|
| `--color-red` | `#e5484d` | `#e5484d` | **未接线**：grep `var(--color-red)` 零命中；A股涨着色实装硬编码 `#e5484d`。 |
| `--color-green` | `#18a058` | `#18a058` | **未接线**：grep `var(--color-green)` 零命中。 |
| `--color-blue` | `#2f6fed` | `#2f6fed` | **未接线**：grep `var(--color-blue)` 零命中。 |
| `--color-blue-soft` | `rgba(47,111,237,0.10)` | `rgba(47,111,237,0.14)` | **未接线**：grep `var(--color-blue-soft)` 零命中。 |
| `--color-red-soft` | `rgba(229,72,77,0.10)` | `rgba(229,72,77,0.14)` | **未接线**：grep `var(--color-red-soft)` 零命中。 |
| `--color-green-soft` | `rgba(24,160,88,0.10)` | `rgba(24,160,88,0.14)` | **未接线**：grep `var(--color-green-soft)` 零命中。 |
| `--warn-red` | `#c62828` | `#c62828` | **未接线**（⚠️ 告警四色当前无 var() 接线）：BottomBar.tsx:59 硬编码 `m.level==='red'?'#c62828':...`；StockDetailDrawer.tsx:40 硬编码 `color:'#c62828'`；useMessages.ts:17 硬编码 `red:'#c62828'` |
| `--warn-orange` | `#e67e22` | `#e67e22` | **未接线**：BottomBar.tsx:59 硬编码 `m.level==='orange'?'#e67e22':...`；useMessages.ts:18 硬编码 `orange:'#e67e22'`；TradingChart.tsx:38 MA10 硬编码 `'#e67e22'` |
| `--warn-yellow` | `#f39c12` | `#f39c12` | **未接线**：BottomBar.tsx:59 硬编码 `m.level==='yellow'?'#f39c12':...`；useMessages.ts:19 硬编码 `yellow:'#f39c12'` |
| `--warn-blue` | `#3498db` | `#3498db` | **未接线**：BottomBar.tsx:59 硬编码 `m.level==='blue'?'#3498db':...`；useMessages.ts:20 硬编码 `blue:'#3498db'`；TradingChart.tsx:38 MA20 硬编码 `'#3498db'` |
| `--warn-bg` | `#fdf7e2` | `#241d10` | **未接线**：TopBar.css:169 硬编码 `var(--warn-bg, #241d10)` fallback 到旧色；styles.css:36 已定义 token 但未全量消费。 |
| `--warn-text` | `#b7791f` | `#d9a24a` | **未接线**：TopBar.css:168/177 硬编码 `var(--warn-text, #d9a24a)` fallback。 |

**注（R-A2 修订）**：原 `--color-orange` `#d9a24a` 与 `--warn-orange` `#e67e22` **值不同**（`d9a24a` ≠ `e67e22`），替代是**换色非等值**。退役按 §五 清单判据（grep `--color-orange`/`--color-yellow` 消费清零后可删）。前版过渡期措辞已删（架构裁定 DS-AR-067 §五）。

### 1.3 色彩-图表（ECharts）

| Token | 浅色值 | 深色值 | 消费状态 |
|---|---|---|---|
| `--echarts-bg` | `#ffffff` | `#151a21` | **未接线**：TradingChart.tsx 尚未 var() 注入（派单 §4.5 注"待 DS-DEV-039"，沿用） |
| `--echarts-text` | `#1f2328` | `#d6dde6` | **未接线**：同上 |
| `--echarts-grid-line` | `rgba(0,0,0,0.08)` | `rgba(37,45,56,0.6)` | **未接线**：同上 |
| `--echarts-axis-line` | `#d0d7de` | `#252d38` | **未接线**：同上 |
| `--echarts-k-up` | `#e5484d` | `#e5484d` | **未接线**：同上 |
| `--echarts-k-down` | `#18a058` | `#18a058` | **未接线**：同上 |
| `--echarts-ma5` | `#2f6fed` | `#2f6fed` | **未接线**：TradingChart.tsx:38 硬编码 MA5 独立值，待迁移 |
| `--echarts-ma10` | `#f0a020` | `#f0a020` | **未接线**：TradingChart.tsx:38 硬编码 `'#e67e22'` ≠ token `#f0a020` |
| `--echarts-ma20` | `#a030a0` | `#a030a0` | **未接线**：TradingChart.tsx:38 硬编码 `'#3498db'` ≠ token `#a030a0` |
| `--echarts-ma60` | `#606060` | `#606060` | **未接线**：TradingChart.tsx:38 硬编码 `'#9b59b6'` ≠ token `#606060` |
| `--echarts-volume-up` | `rgba(229,72,77,0.6)` | `rgba(229,72,77,0.6)` | **未接线** |
| `--echarts-volume-down` | `rgba(24,160,88,0.6)` | `rgba(24,160,88,0.6)` | **未接线** |
| `--echarts-crosshair` | `#6b7686` | `#6b7686` | **未接线** |

### 1.4 尺寸

**间距梯度**（消费：`padding`/`gap`/`margin`）：

> **R7 修订（DS-DEV-073 密度变量落地，2026-12-07）**：新建 `--density`（默认 1.0，滑块档位 紧凑0.85/标准1.0/宽松1.15，localStorage 保持），全部 `--space-*` 改 `calc(Npx * var(--density))` 单源；全站 padding/margin/gap 硬编码 px 迁移为 calc（CSS 22 + TSX 112 处，grep 残留 0——附件 §6.6 红线6「间距只走密度变量」）。字号 4 档不受密度影响（DS-AR-070 #2 裁定隔离）。

| Token | 值 | 消费状态 |
|---|---|---|
| `--density` | `1`（默认） | **已接线**（DS-DEV-073 新建；滑块驱动，localStorage `ft.density` 保持） |
| `--space-4` | `calc(4px * var(--density))` | **已接线**（DS-DEV-073 密度化） |
| `--space-6` | `calc(6px * var(--density))` | **已接线** |
| `--space-8` | `calc(8px * var(--density))` | **已接线** |
| `--space-12` | `calc(12px * var(--density))` | **已接线** |
| `--space-16` | `calc(16px * var(--density))` | **已接线** |
| `--space-24` | `calc(24px * var(--density))` | **已接线** |
| `--space-32` | `calc(32px * var(--density))` | **已接线** |

**字号梯度**（消费：`font-size`）：

| Token | 值 | 消费状态 |
|---|---|---|
| `--fs-10` | `11px` | **已接线**（DS-DEV-072 #2 裁定：10→11 角标归标签档，4 档收敛） |
| `--fs-11` | `11px` | **已接线**（标签档，DS-DEV-072 裁定 #2） |
| `--fs-12` | `12px` | **已接线**（辅助档） |
| `--fs-13` | `13px` | **已接线**（正文档，DS-DEV-072 裁定 #2 4 档收敛；回撤 064 的 14px） |
| `--fs-15` | `16px` | **已接线**（标题/大数字档，裁定 #2） |
| `--fs-18` | `16px` | **已接线**（归大数字档 16px，DS-DEV-072 裁定 #2） |
| `--fs-24` | `24px` | **已接线**（KPI 特例，裁定 #2 保留） |

> **R7 修订（DS-AR-070 #2 裁定，DS-DEV-072 落地 2026-12-07）**：七档收敛 **4 档**（标签 11 / 辅助 12 / 正文 13 / 大数字 16，KPI 24 特例），上表为裁定后现值；中文文本不套等宽字体（附件 §4.2）。

**圆角**（V2 全站 ≤6，仅 4/6 两档）：

| Token | 值 | 消费状态 |
|---|---|---|
| `--radius-sm` | `4px` | **未接线** |
| `--radius-md` | `6px` | **未接线** |
| `--radius-lg` | `6px` | **未接线**（占位） |

**阴影**（V3 全站 none）：

| Token | 值 | 消费状态 |
|---|---|---|
| `--shadow-sm` | `none` | **未接线**（占位） |
| `--shadow-md` | `none` | **未接线**（占位） |
| `--shadow-lg` | `none` | **未接线**（占位） |

### 1.5 布局常量

| Token | 值 | 说明 |
|---|---|---|
| `--topbar-height` | `48px` | **架构裁定 DS-AR-067 确认 48px 唯一值**（原型规格曾 56px，v5 已定为 48px）。**R-A3 修订**：`TopBar.css:10` 当前硬编码 `height:48px` **未引用本 token**（未接线），接线归后续 UI 单（前版近似值措辞已删） |
| `--sidebar-expanded` | `168px` | 一级模块导航展开宽度（**R7 修订：264→168，DS-AR-070 #4，DS-DEV-072 落地**；消费 `.side-modules`） |
| `--sidebar-collapsed` | `48px` | 图标轨宽度（**R7 修订：64→48，DS-AR-070 #4**；LayoutShell.css 消费） |
| `--drawer-width` | `min(780px, 92vw)` | StockDetailDrawer 宽度（**R7 修订：520px→min(780px,92vw)，DS-AR-070 #5**；1024 窗≤92vw 硬验收） |
| `--bottombar-height` | `280px` | BottomBar 高度（R-2b 紧凑规格落地后收敛 ~220px，见 §二-b） |
| `--main-gutter` | `0` | 主区与侧栏间无 gutter |
| `--z-topbar` | `100` | TopBar 层级（未接线，硬编码） |
| `--z-sidebar` | `90` | Sidebar 层级 |
| `--z-drawer-mask` | `1000` | Drawer 遮罩（未接线） |
| `--z-drawer-panel` | `1001` | Drawer 内容（未接线） |
| `--z-modal-mask` | `1000` | Modal 遮罩（未接线） |
| `--z-modal-panel` | `1002` | Modal 内容（未接线） |

### 1.6 响应式断点

| Token | 值 | 行为 | 消费状态 |
|---|---|---|---|
| `--bp-lg` | `1000px` | 侧栏收展断点：1000px 以下收 48px 图标轨（**R7 修订：1200→1000，DS-AR-070 #3**；LayoutShell.css @media 消费） |
| `--bp-md` | `900px` | 抽屉/弹窗适配点（≤900px 转 96vw/92vh，**R7 修订：768→900，DS-AR-070 #3**） |
| `--bp-sm` | `none` | 暂不支持，横向滚动保底 | N/A |

---

## 二、布局规范（R-2）

### 2.1 六区 Shell 区块树（文字版）

> **R7 修订（DS-AR-070 #1/#4/#5/#7 裁定，DS-DEV-072 落地 2026-12-07）**：结构由「TopBar 四页签 + Sidebar 标的池速览」重写为**两级导航**（侧栏一级 6 模块 + 顶部二级 16 子页，MODULES 后端返回前端禁写死）；侧栏 168px/图标轨 48px；抽屉宽 min(780px,92vw)、页签收敛 5 个。原四页签结构随裁定废止（Sidebar watchlist 数据不删，归业务子页承载）。

```
┌──────────────────────────────────────────────────────────────┐
│ TopBar (h=48px, z=100)                                       │
│  ├── .top-bar-left: [sidebar-toggle] [logo]                  │
│  ├── .top-bar-center: [二级 Tab：当前模块 16 子页之动态子集]  │
│  └── .top-bar-right: [freshness-bar] [search-trigger] [bell] [user] │
├────────────┬─────────────────────────────────────────────────┤
│ SideModules│ MainView (flex:1, overflow:auto, min-width=0)   │
│ (w=168px / │  ├── 看板 dash（mkt/ladder/sec）                │
│  48px 轨   │  ├── 选股 watch（top/cmp）                      │
│  6 模块    │  ├── 实盘 live（pos/attr/trade）                │
│  @1000px   │  ├── 验证 bt（perf/siglib/paper）               │
│            │  ├── 数据 data（ov/qc）                          │
│            │  └── 设置 set（dp/tp/ui）                        │
├────────────┴─────────────────────────────────────────────────┤
│ BottomBar (h=280px)                                          │
│  └── Tabs: 成交流水 / 消息流 / 策略状态                       │
├──────────────────────────────────────────────────────────────┤
│ StockDetailDrawer (w=min(780px,92vw), z=1001, placement=right)│
│  └── Tabs(5): K线+模型分 / 概况 / 财务 / 资讯 / 资金流        │
│     （概况含原「建议」条件命中事实卡 C-4；资讯含消息+事件族+龙虎榜）│
└──────────────────────────────────────────────────────────────┘
```

- **z-index 梯度**：TopBar(100) < Sidebar(90) < Drawer mask(1000) < Modal mask(1000) < Drawer panel(1001) < Modal panel(1002)
- **职责划分**：TopBar 二级子页导航/全局状态；SideModules 一级模块导航（MODULES 后端返回）；MainView 按模块:子页渲染；BottomBar 流水/消息/策略；Drawer 股票详情 5 页签

### 2.2 响应式断点行为（R7：1000/900 断点，DS-AR-070 #3）

| 断点 | TopBar | Sidebar | MainView | BottomBar |
|---|---|---|---|---|
| ≥1000px | 完整 | 168px 展开 | flex:1 | 280px 完整 |
| 900-999px | 完整 | 48px 图标轨（@media 收） | flex:1 | 280px 完整 |
| <900px | 横向滚动保底（body min-width 1000） | 48px 图标轨 | 支持 | 支持 |

> **R7 修订（DS-AR-070 #3 裁定）**：断点 1200/768 → **1000/900**（--bp-lg/--bp-md），随 DS-DEV-072 落地；body min-width 1280→1000。

### 2.3 四页签区块树

**大盘研判页**（DashboardView）：
```
├── 顶部区：同步数据→入库→选股→回测（AntD Steps，见 §二-b）
├── 状态条：StaleValue 组件（X-2/X-3，显示 data_date + lag）
├── 指数卡区：上证/深成/创业板/科创50 + breadth + advance-decline
├── 研判卡片：涨跌停统计 / 板块热度排行（TopBar nav-tab.active="大盘研判"时默认展开）
└── 操作建议卡：条件命中事实卡（C-4，**已通过 DS-AR-067 架构审定 → 本单 R-C7 不改动**，禁建议价/止损/目标，见 §三.2）
```

**盯盘页**（WatchView）：
```
├── 滞后提示行：「最近一次选股：MM-DD（距今 N 交易日）」（data_date_lag>0）
├── 选股结果表格：代码/名称/信号/状态/建议
├── 空态三级：empty-none（今日无）/empty-filter（筛选空）/无选股（建议数据页同步）
└── 研判结果卡：当日选股研判（data_date_lag=0 时显示「今日研判」）
```

**回测页**（BacktestView）：
```
├── K 线 + 买卖标记主图（TradingChart, height=400）
├── 策略面板：参数/权益曲线
└── 交易日志摘要
```

**数据页**（DataView）：
```
├── 执行留痕区：每日数据链 runlog（DS-DEV-037 / DS-DE-239）
├── 新鲜度面板：/api/monitor/data-freshness（DS-DEV-037）
├── 市场宽度 breadths（DS-DEV-032）
├── 派生表检查：market_snapshot / market_judgement（DS-DE-227）
└── 运维台账（数据链 runlog / ETL 入库 / 同步状态）—— **R-C7 已落定**：仅操作留痕，不上页做面板；与 §三.2 禁令统一
```

### 2.4 标准卡规格

| 卡类型 | 规格 | 间距消费 | 圆角 |
|---|---|---|---|
| 指数卡 | 190×96px，`--bg-card` 底，`--border-color` 边框 | 间距 `calc(16px * var(--density))`（DS-DEV-073 密度化） | `--radius-md`(6px) |
| 股票行卡 | 表格行，`height:28px`，行号/名称/现价/涨跌幅四列 | 间距 0（紧排） | 无（表格内） |
| 告警横幅 | Alert 组件，message 13px / description 12px / icon 11px | `padding:8px 12px` | `--radius-sm`(4px) |
| 操作建议卡 | **条件命中事实卡**（AR-066 C-4，B 项通过不返工）：只列触发条件事实，**禁建议价/止损/目标/方向词** | 卡片 12px 内边 | `--radius-md`(6px) |

---

## 二-b、盘后工作流 Steps 与 BottomBar 紧凑规格（R-2b）

本单**仅产出规格**，不改 JSX/TSX。落地由续令② R-C / 后续 UI 单按本规格实施。

### Steps 步骤条规格（研判页顶部）

- **组件**：AntD `Steps`，`status='process'`（当前步）/`status='finish'`（已完成）/`status='wait'`（未到达）/`status='error'`（失败）
- **四步顺序**：① 同步数据 → ② 入库 → ③ 选股 → ④ 回测
- **完成标记**：`icon={<CheckOutlined />}`（绿勾 `--color-green`）/ 执行中：`icon={<LoadingOutlined />}` 转圈 / 失败：红叉 `--color-red`
- **高度收敛**：48px（比当前四联大按钮条减半），放在研判页顶部，`position: sticky; top: var(--topbar-height)`
- **点击行为**：Steps 不可点击（纯展示），但提供「查看留痕」按钮 → 跳数据页执行留痕区（BottomBar 的交易标签）
- **禁用**：不输出方向词 / 不输出"建议操作" / 不输出 score/rank

### BottomBar 紧凑规格（成交流水标签）

- **组件**：继续 AntD `Table`，但收敛 7 列 → **4 列**
  | 新列 | 原列 | 渲染 |
  |---|---|---|
  | 日期 | exit_date | 短格式 `MM-DD`（原 100px 宽） |
  | 代码 | code | `Button type=link`，点击联动抽屉（原 90px） |
  | 方向 | direction | 隐藏（合并到盈亏着色；多=红/空=绿，与涨跌口径对齐） |
  | 盈亏 | entry+exit+qty+cost | 涨红跌绿着色，`tabular-nums`（原宽 70px） |
- **行高**：28px（当前 BottomBar 已按此执行），一屏可见 6-8 条
- **展开完整字段**：点击行 → 抽屉「交易」标签显示完整 7 列（续令② R-C 联动要求）
- **高度收敛**：BottomBar 总高从 280px 收敛到 ~220px（4 列收敛后高度减少）

---

## 三、组件映射表（R-3）

### 3.1 场景 → AntD 组件映射

| 场景 | 组件 | 关键参数 |
|---|---|---|
| 表格展示 | `Table` | size=`small`, bordered=true, rowHeight=28px, pagination={{ pageSize:8, showSizeChanger:false }} |
| 列表（标的池） | `div.grid` + `div.stock-item` | 行高 32px, grid=1fr 56px 56px, gap=6px |
| 抽屉（个股详情） | `Drawer` | width=`520`, placement=`right`, closable=true |
| 消息流 | `div` + 左边框 3px（四级告警色） | `padding:4px 8px`, `margin-bottom:4px` |
| 标签 | `Tag` | color 消费四级告警色；**禁彩色分类标签**（V7 色相控制，见 §3.2 禁用清单） |
| 页签 | `Tabs` | size=`small`, activeColor=`--color-blue`, inkBar=`--color-blue` |
| 输入框 | `Input` / `Select` / `InputNumber` | `background:var(--bg-tertiary)`, `border:var(--border-color)`, `font-size:12px` |
| 按钮 | `Button` | size=`small`, type=`primary` 消费 `--color-blue` 背景 |
| 卡片 | `Card` | size=`small`, head `--bg-secondary`, body padding=12px |
| 统计值 | `Statistic` | title 11px/secondary, content 18px/primary/tabular-nums |
| 空态 | `Empty` | image=SIMPLE（原型空态禁大插画）, description 12px/secondary |
| 加载 | `Spin` | tip 消费 `--text-secondary` |
| 下拉菜单 | `Dropdown` | background=`--bg-secondary`, border=`--border-color` |
| 分页 | `Pagination` | item active bg `--color-blue`, border-radius=4px |
| 步骤条 | `Steps` | 见 §二-b 规格 |

### 3.2 禁用清单（**R-C1~R-C6 补全 + R-C7 二选一改写**）

**禁输出**：
- 方向词（买/卖/做多/做空/BULLISH/BEARISH 文字或徽章）
- score / rank 排序表（排名可视化 → 直接违反"不引导用户"原则）
- **R-C1 补**：IC / ICIR / t / 门槛 / 通过率 / 因子有效性 等研究结论指标**禁上前台**（AR-066 §一.2：研究结论不上前台；前台仅消费已落地策略的实际表现）
- **R-C2 补**：OOS 封存 run（end_date > 2026-11-06）**禁「验证通过」标签**，界面须明示「含样本外封存区，数字仅供参考」；净值图封存段加视觉分隔（虚线 / 灰调 / 标签）（AR-066 §一.2 / 契约 §三）
- **R-C3 补**：**建议仓位禁上**（AR-066 §四.2：研究侧输出建议仓位属引导性，前台不得展示；前台仅显示实际持仓）
- **R-C4 补**：**今日研判 `position_advice` / `allow_action` / `forbid_action` 三字段端点白名单排除**（端点级屏蔽，非前端隐藏；AR-066 §四.2）
- **R-C5 补**：因子类「入选依据」维持 AR-046 块 4 禁令（gate1 前留空 + caption 标注"未过 gate1，不展示"），**且与 C-4 条件命中事实卡不混同**（数据源不同：因子快照 vs 行情现算，见 §2.4）
- **R-C7 改写**：数据页 §2.3 运维台账区块**仅操作留痕不上页做面板**；与本节「ETL 质量台账面板禁做面板」表述完全一致，消除原两处表述矛盾
- 建议卡输出建议价/止损/目标/止盈（只列条件命中事实，C-4 降级口径；B 项通过不返工）
- 彩色分类 Tag（V7：全站统一中性 `--bg-tertiary` 底 + `--border-color` 边 + `--text-secondary` 文字；仅四级告警色用于消息/横幅背景条）

**禁组件**：
- `Radar` / `Heatmap` / `Gauge` / `Funnel`（高频情绪图表，无数据资产支撑）
- `Sliders` / `Radio.Group` / 任何"调整参数"控件（回测参数手动输入禁 GUI）
- 任何 "参数优化结果" 可视化图表
- ETL 质量台账面板（仅留痕，不做面板；见 R-C7 改写后的唯一表述）

### 3.3 图表规范

**唯一图表库**：ECharts（AD-046 架构裁定，全站禁引入其他图表库）
**R-C6 补（点名）**：**Lightweight Charts / ag-Grid 禁用**——「其他图表库」涵盖不了表格库 ag-Grid，显式点名（AD-046 / AR-066 §七.1：表格用 AntD Table，图表用 ECharts，零例外）

**K 线图初始化基线**：
```jsx
const klineOption = {
  backgroundColor: 'var(--echarts-bg)',
  textStyle: { color: 'var(--echarts-text)' },
  grid: { top: 12, bottom: 28, left: 48, right: 12, borderColor: 'var(--echarts-grid-line)' },
  xAxis: { splitLine: { show: true, lineStyle: { color: 'var(--echarts-grid-line)' } }, axisLine: { lineStyle: { color: 'var(--echarts-axis-line)' } } },
  yAxis: { splitLine: { show: true, lineStyle: { color: 'var(--echarts-grid-line)' } }, axisLine: { lineStyle: { color: 'var(--echarts-axis-line)' } } },
  tooltip: { backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-color)', textStyle: { color: 'var(--text-primary)' } },
};
```

**迷你走势图 / 净值图**：同 `--echarts-*` 变量注入，lineWidth=1.5px, 禁用 areaStyle 填充（U-1 深色色块混乱）。

---

## 四、深色主题消费总表（R-4，**已通过 DS-AR-067，B 项不返工**）

**U-1 当前只消费 `[data-theme="dark"]`**（ThemeContext 强制）。下表列出每个 token 的消费状态（双标）：`已接线`= CSS `var()` 引用（附 grep 命中）；`未接线`= 硬编码待迁移（附实装位置）。**本单 R-A1 把原「消费位置」列升级为「消费状态」双标，不改变任一列含义**。

### 4.1 背景类

| Token | 消费状态（已接线 / 未接线） |
|---|---|
| `--bg-primary` | **已接线**：grep `var(--bg-primary)` 命中 6（App.tsx colorBgLayout、styles.css x3） |
| `--bg-secondary` | **已接线**：grep 命中 15（styles.css、WatchView.tsx、TradingChart.tsx） |
| `--bg-tertiary` | **已接线**：grep 命中 11（WatchView.tsx、BacktestView.tsx、MainView.tsx） |
| `--bg-card` | **已接线**：grep 命中 5（App.tsx colorBgContainer/Table headerBg、styles.css） |
| `--bg-hover` | **已接线**：grep 命中 11（App.tsx rowHoverBg/Tag defaultBg、styles.css） |
| `--bg-mask` | **未接线**（AntD 默认遮罩自带，1.1 注记无需接线） |
| `--warn-bg` | **未接线**：TopBar.css:169 `var(--warn-bg, #241d10)` 带 fallback（消费点仍走 fallback 旧色，1.2 注记） |

### 4.2 文字类

| Token | 消费状态 |
|---|---|
| `--text-primary` | **已接线**：grep `var(--text-primary)` 命中 21（App.tsx colorText、styles.css x3+） |
| `--text-secondary` | **已接线**：grep 命中 19（App.tsx colorTextSecondary/Tag defaultColor、WatchView.tsx） |
| `--text-muted` | **已接线**：grep 命中 18（MainView.tsx、Sidebar.tsx、styles.css） |

### 4.3 边框类

| Token | 消费状态 |
|---|---|
| `--border-color` | **已接线**：grep `var(--border-color)` 命中 25（App.tsx colorBorder、styles.css 表格/弹层、TopBar.css） |
| `--border-light` | **已接线**：grep 命中 15（App.tsx Table borderColor、BacktestView.tsx、Sidebar.tsx） |
| `--border-focus` | **已接线**：grep 命中 1（styles.css `:focus-visible` 全局桥接，DS-DEV-058 批A新增消费点） |

### 4.4 颜色（业务）

| Token | 消费状态 |
|---|---|
| `--color-red` | **已接线**：grep `var(--color-red)` 命中 8（MainView.tsx、DashboardView.tsx、WatchView.tsx） |
| `--color-green` | **已接线**：grep 命中 4（WatchView.tsx、DashboardView.tsx、Sidebar.tsx） |
| `--color-blue` | **已接线**：grep 命中 8（App.tsx colorPrimary、styles.css） |
| `--warn-red/orange/yellow/blue` | **已接线**：grep 各命中 2（useMessages.ts LEVEL_COLORS、BottomBar.tsx:209 告警条 borderLeft，DS-DEV-058 批A） |

### 4.5 图表类

| Token | 消费状态 |
|---|---|
| `--echarts-*`（13 token） | **注入接线**：canvas 不消费 CSS var()，走 `getComputedStyle(document.documentElement).getPropertyValue('--<token>')` 注入——TradingChart.tsx L109-127（13 处）、BacktestView.tsx L50-62（13 处），DS-DEV-058 批B；canvas 中心像素实测 rgb(21,26,33)=--echarts-bg 深色值（data/dsdev058/token_wiring_evidence.txt） |

---

## 五、示例 / 业务数据禁造声明

- 本文件**不含任何业务数据示例**。所有卡片/表格的示例值标注"示例"，实际数据由 `/api/*` 端点消费。
- **生产库零写**：本单只改 `styles.css`（追加）+ 写本文档，不改任何 `.tsx/.ts` 组件、不改生产库、不建表。
- **U-1 仅暗色**：浅色值成对占位但不启用，ThemeContext 强制 `data-theme='dark'`。未来启用浅色时，本文件浅色值直接生效，**不得覆盖既有组件逻辑**。
- **token 退役判据（R-A2 改写）**：`--color-orange` `#d9a24a` / `--color-yellow` `#d9a24a` 与 `--warn-orange` `#e67e22` / `--warn-yellow` `#f39c12` **值不同**（换色非等值替代）。退役判据 = grep `var(--color-orange)` / `var(--color-yellow)` 消费清零 + 硬编码清零后可删。前版过渡期措辞已删。

---

*基线文档 · DS-DEV-031（#472）产出 → DS-AR-067 架构审定（A=需修订/C=需修订/B=通过）→ **DS-DEV-043 返工交付**（R-A1~R-A3/R-C1~R-C7 共 10 条全落位）· 2026-12-01 · 待粗评后派 R11（DS-QA-164）· 基线 v2*
