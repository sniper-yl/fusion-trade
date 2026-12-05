# 交付：DS-DEV-060 · 基线 R-4 表全量刷新（058 文档债收口）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-060-基线R4表刷新-开发.md`（索引 #562 · 台账 PM-1020 · 2026-12-05）
> **执行**：开发独立会话 · 2026-12-05
> **状态**：§四 R-4 表五小节全量刷新完成（以本会话现跑 grep 为准）；抽查 9/9 一致；R1/R2 反例实测成立；纯文档同步，**不派 R11**（05 §四：PM 核对即闭环）；待 PM 受理

---

## ⚠️ 首屏 · 结论先行

1. **R-4 表刷新结果**：§四 4.1~4.5 五小节 28 行全部按本会话**现跑 grep** 刷新——26 行「已接线/注入接线」（附命中数与代表文件）、2 行「未接线」如实保留（`--bg-mask` AntD 默认无需接线、`--warn-bg` TopBar.css:169 带 fallback 旧色）。
2. **防照抄纪律**：派单 §五 禁照抄 058 交付件表格——本单每行均本会话现跑 `grep -rn "var(--<token>)" web/src/`，证据落 `data/dsdev060/grep_r4_table.txt`。
3. **范围纪律**：git diff 仅 §四 R-4 表区域（L317 起）；§一 token 值、§二/三/五等其余章节零改动；web/src/styles.css 零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-060 基线 R-4 表全量刷新（系统线，PM 派单；索引 #562）
- **线别**：系统线
- **改了什么**（唯一改动文件 `docs/ui_design_baseline.md`，仅 §四 R-4 表区域）：
  - 4.1 背景类：bg-primary/secondary/tertiary/card/hover 五行「未接线」→「已接线」附 grep 命中（6/15/11/5/11）与代表文件；bg-mask/warn-bg 保留「未接线」注记
  - 4.2 文字类：text-primary/secondary/muted 三行「未接线」→「已接线」附命中（21/19/18）
  - 4.3 边框类：border-color/light/focus 三行「未接线」→「已接线」附命中（25/15/1，border-focus 注 `:focus-visible` 全局桥接新增消费点）
  - 4.4 颜色业务：color-red/green/blue 三行 + warn 四色行「未接线」→「已接线」附命中（8/4/8、各2）
  - 4.5 图表类：echarts-* 行「未接线」→「注入接线」附注入文件+处数（TradingChart L109-127 13处 / BacktestView L50-62 13处，DS-DEV-058 批B）
- **怎么验收**：§一 逐 token 刷新对照表（现跑 grep 数值）；§二 抽查表 9 token；§三 反例 R1/R2 实测
- **自查结果**：五小节全量刷新 ✅；抽查 9/9 一致 ✅；R1 反例成立（故意标错→抽查抓出→回滚归位）✅；R2 白名单外零改动 ✅
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯文档字面量刷新，零数据面动作
- **指标来源声明**：本轮**未动指标计算**——不涉任何计算代码；grep 证据为文档↔代码实况对照，非指标口径
- **未成交/未执行记录**：N/A（纯文档同步单）
- **遗留/风险**：无（DS-DEV-058 遗留2 闭环）

---

## 一、逐 token 刷新对照表（本会话现跑 grep · data/dsdev060/grep_r4_table.txt）

### 4.1 背景类

| Token | 文档现值（刷新后） | grep 命中 | 代表文件 |
|---|---|---|---|
| `--bg-primary` | 已接线 | 6 | App.tsx colorBgLayout、styles.css x3 |
| `--bg-secondary` | 已接线 | 15 | styles.css、WatchView.tsx、TradingChart.tsx |
| `--bg-tertiary` | 已接线 | 11 | WatchView.tsx、BacktestView.tsx、MainView.tsx |
| `--bg-card` | 已接线 | 5 | App.tsx colorBgContainer/Table headerBg、styles.css |
| `--bg-hover` | 已接线 | 11 | App.tsx rowHoverBg/Tag defaultBg、styles.css |
| `--bg-mask` | 未接线（AntD 默认，无需接线） | 0 | — |
| `--warn-bg` | 未接线（TopBar.css:169 带 fallback 旧色） | 0 | TopBar.css:169 |

### 4.2 文字类

| Token | 文档现值（刷新后） | grep 命中 | 代表文件 |
|---|---|---|---|
| `--text-primary` | 已接线 | 21 | App.tsx colorText、styles.css |
| `--text-secondary` | 已接线 | 19 | App.tsx colorTextSecondary/Tag defaultColor、WatchView.tsx |
| `--text-muted` | 已接线 | 18 | MainView.tsx、Sidebar.tsx、styles.css |

### 4.3 边框类

| Token | 文档现值（刷新后） | grep 命中 | 代表文件 |
|---|---|---|---|
| `--border-color` | 已接线 | 25 | App.tsx colorBorder、styles.css、TopBar.css |
| `--border-light` | 已接线 | 15 | App.tsx Table borderColor、BacktestView.tsx、Sidebar.tsx |
| `--border-focus` | 已接线 | 1 | styles.css `:focus-visible` 全局桥接（058 批A新增） |

### 4.4 颜色（业务）

| Token | 文档现值（刷新后） | grep 命中 | 代表文件 |
|---|---|---|---|
| `--color-red` | 已接线 | 8 | MainView.tsx、DashboardView.tsx、WatchView.tsx |
| `--color-green` | 已接线 | 4 | WatchView.tsx、DashboardView.tsx、Sidebar.tsx |
| `--color-blue` | 已接线 | 8 | App.tsx colorPrimary、styles.css |
| `--warn-red/orange/yellow/blue` | 已接线 | 各 2 | useMessages.ts LEVEL_COLORS、BottomBar.tsx:209 |

### 4.5 图表类

| Token | 文档现值（刷新后） | 注入证据 |
|---|---|---|
| `--echarts-*`（13 token） | 注入接线 | TradingChart.tsx L109-127（13 处）+ BacktestView.tsx L50-62（13 处）getComputedStyle 注入；canvas 中心像素实测 rgb(21,26,33)=--echarts-bg 深色值（data/dsdev058/token_wiring_evidence.txt） |

## 二、抽查表（9 token · data/dsdev060/spotcheck_table.txt · PM 可独立重跑）

| Token | 文档标注 | 现跑 grep | 一致 |
|---|---|---|---|
| bg-primary | 已接线 | 6 | ✅ |
| text-primary | 已接线 | 21 | ✅ |
| text-muted | 已接线 | 18 | ✅ |
| border-color | 已接线 | 25 | ✅ |
| border-focus | 已接线 | 1 | ✅ |
| color-red | 已接线 | 8 | ✅ |
| color-blue | 已接线 | 8 | ✅ |
| warn-red | 已接线 | 2 | ✅ |
| echarts-bg | 注入接线 | 13 | ✅ |

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | text-muted 故意标「未接线」→ 抽查 grep | 抽查抓出不一致 | 抽查 grep 命中 18 ≠ 文档「未接线」→ 抓出 ✅（回滚后文档恢复「已接线 命中 18」，文件与备份逐字一致） |
| R2 | 改 §一 token 值/族或 web 代码 → git diff | 零命中 | git diff 仅 §四 L317 起 R-4 表区域；web/src/styles.css 零触碰 ✅ |

---

*开发 · 2026-12-05 · DEV-055 · DS-DEV-060 交付（基线 R-4 表全量刷新）· 待 PM 受理（纯文档同步不派 R11）*
