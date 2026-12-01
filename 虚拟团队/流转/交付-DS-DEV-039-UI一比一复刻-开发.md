# 交付：DS-DEV-039 UI 按设计方案 1:1 复刻（开发）

> **单号**：DS-DEV-039　**索引**：#499　**台账回合**：DEV-039（开发自行追加）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：开发
> **优先级**：P0（12-18 gate 前复核线全量核对的前置）
> **验收总纲**：以 `ui-prototype/fusiontrader-prototype.html`（v5，sha256 `b1988677…`）为实物基准逐页 1:1 复刻（U-3）；视觉规格 V1-V7 全过；U-1 只做暗色；N1-N4 全过；R-0 逐页对照表全覆盖不抽样；必须派 R11。

---

## 一、实施总览

- 基准三件：v5 原型（冻结基准，sha256 `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`，未改）/ 视觉规格补充 v1（19 token）/ ui-config.json（唯一开关源）。
- 口径升级：非补丁式修偏差，而是两批合一的 1:1 复刻大单；复核以 R-0 逐页对照表 + §四-B/C 为判据，不接受「编译通过」正向证据。
- 边界遵守：未改原型 HTML；未写 PROD（逻辑内容与 WAL 元数据均未变动，sidecar 变化仅因只读连接）；未碰 indicators/gate/OOS/admission/monitor_tasks.py；禁抽样核对。

---

## 二、X 项逐项整改记录

### P0（诚实红线 + U-1/U-2/U-3）

| X | 偏差 | 整改方法 | 证据 |
|---|------|----------|------|
| X-1 | `bomb_rate=null` 显「0.00%」 | `DashboardView.tsx` bomb_rate 改 `bomb_rate != null ? ... : '—'`；全站 null 语义统一 `fmtPct`/`fmtNum`（`?? '—'`） | `web/src/api.ts` ui-config helper；`DashboardView.tsx` L189 |
| X-2 | 全局状态条四时间缺失 | `TopBar.tsx` 新增 `freshness-bar`（数据截止/派生表/上次同步/上次入库，消费 `/api/data/freshness` 四时间）；派生表 lag≥`dataStaleWarnDays` 标黄，文案「未更新至 MM-DD」 | `TopBar.tsx` X-2；`TopBar.css` `.freshness-bar` |
| X-3 | 停更「未更新」缺失 | `DashboardView.tsx` `StaleValue` 组件：null→「未更新」+「未更新至 stale_since」小字，禁 0/禁旧值冒充；派生表停更 Alert 黄条 | `DashboardView.tsx` StaleValue |
| X-13 | 主题违反 U-1：默认亮色+Sun/Moon 切换器+双轨 | `ThemeContext.tsx` 改为恒暗（`ThemeMode='dark'`，`localStorage` 强制覆盖）；`App.tsx` `ConfigProvider` 固定 `darkAlgorithm`；`TopBar.tsx` 删主题切换按钮；`AppContext.tsx` theme 类型收窄为 `'dark'`、删 `SET_THEME`、初始态改 `'dark'`；`LayoutShell.tsx` 去掉 `${state.theme}` | `render_lag_eq0.png` N1：body bg rgb(14,17,22)、data-theme dark、hasThemeToggle false |

### P1（原型有、实现无）

| X | 项 | 整改方法 | 证据 |
|---|------|----------|------|
| X-4 | 导航合一 + 首签「市场」 | `TopBar.tsx` `NAV_TABS` 4 项：market/watch/backtest/data；`Sidebar.tsx` 改为标的池（264px，32px 行高，名称+代码+现价+涨跌幅），去掉双套导航 | `TopBar.tsx` NAV_TABS；`Sidebar.tsx` |
| X-5 | 三时段切换（盘前/午盘/收盘） | `server.py` 新增只读端点 `GET /api/market/session`（读 `market_snapshot`）；`api.ts` `marketSession` 类型与方法；`DashboardView.tsx` 三时段 Button + session 数据卡，午盘标注「采样约 2,700 只」 | `server.py` market_session；`DashboardView.tsx` 三时段卡 |
| X-6 | 数字下钻 | `DashboardView.tsx` `enableDrillDown` 门控下钻 Modal（涨停/跌停/炸板构成明细），鼠标悬停虚线下划 | `DashboardView.tsx` drill Modal |
| X-7 | 键盘 1-5/N/// | `TopBar.tsx` keydown：1-5 切页、`/` 聚焦搜索、`N` 记一笔（切盯盘 + `fusiontrader:new-trade`），Esc/⌘K/⌘B/Ctrl+Shift+D 保留 | `TopBar.tsx` handleKeyDown |
| X-8 | 空态三级 | 类名 `empty-none`（今日无）/ `empty-filter`（筛选空）/ 正常 `Empty`，文案各异，禁大插画（`styles.css` `.ant-empty-image` 隐藏） | `DashboardView.tsx`/WatchView Empty；`styles.css` |
| X-9 | `ui-config.json` 开关零消费 | 新建 `ui-config.ts`（11 开关 + `fmtPct`/`fmtNum`/`mmdd` 硬口径 helper）；`TopBar.tsx`/`DashboardView.tsx` 消费 `UI_CONFIG.dataStaleWarnDays`/`enableDrillDown`/`showJudgementCard` 等 | `web/src/ui-config.ts` |

### P2（token 违反 + 文案）

| X | 项 | 整改方法 | 证据 |
|---|------|----------|------|
| X-14 | V2 圆角 8px → ≤6 | `styles.css` 圆角仅 `radius-sm=4px`/`radius-md=6px`；全部遍历 max 6px；Badge 角标 6px | `v2_v7_recheck_result.json` maxRadiusPx=6 |
| X-15 | V3 box-shadow 非 none | `styles.css` 全站 `--shadow-*=none`；AntD `boxShadow='none'`；删 `LayoutShell.css` 侧栏阴影 | `v2_v7_recheck_result.json` shadows=0 |
| X-16 | V4 字号 14/16/17 → 7 档 | `App.tsx` AntD token 字段（headerFontSize 13、Tabs titleFontSize 12 等）+ `styles.css` `.anticon`/`.ant-alert-message`/`.ant-alert-description` 归一；遍历 0 越档 | `v4_attr_result.txt` violations:0 |
| X-17 | V5 tabular-nums 0 处 | `styles.css` 全页面 `font-variant-numeric: tabular-nums`；数字容器类 `.num`、`.ant-statistic-content`、`.ant-table-content` 统一；实渲染 0 处未开 | `v4_attribute.mjs` numsWithoutTn=0 |
| X-10 | 「前收盘价未入库」过时标注 | `DashboardView.tsx` 指数 Caption 改为 `close vs prev_close（market_snapshot 收盘口径，DS-DE-227 已验收）` | `DashboardView.tsx` L121 |
| X-11 | `'2026-11-06'` 写死逻辑 | `copy.ts` 新增 `OOS_SEAL_DATE` 唯一源常量；`BacktestView.tsx` 引用常量 | `copy.ts` OOS_SEAL_DATE；`BacktestView.tsx` L46 |
| X-12 | 死代码旧文案 | `copy.ts` `todayCaption` 改「今日选股结果，仅供研究参考」；`MONITOR.desc` 去掉「观望/加减仓建议」；`FOOTER_CAPTION` 以 OOS 常量表述 | `copy.ts` 差异 |
| X-18 | `todayCaption` 占位符裸渲染 | `copy.ts` 删 `TODAY.todayCaption`（MM-DD/N 模板）；`WatchView.tsx` lag>0 不再渲染 Caption 模板行，仅保留运行时拼真值行 | QA-156 R-B-2；`x18_x19_render_result.json` |
| X-19 | 滞后行日期格式错 | `ui-config.ts` 新增 `mmdd()`（截取 MM-DD，禁 replace 漏 g）；`WatchView.tsx` L131 改用 `mmdd(data_date_str)` 渲染 `11-04` | QA-156 R-B-2；`x18_x19_render_result.json` |

---

## 三、视觉规格 V1-V7 实测结果（渲染级，非 tsc 代替）

| # | 判据 | 核对方式 | 结果 |
|---|------|----------|------|
| V1 | 主题为暗色 | `getComputedStyle(body).backgroundColor = rgb(14,17,22)` | ✅ `render_lag_eq0.png` |
| V2 | border-radius ≤ 6 | 全站遍历，max 6px（4/6 两档） | ✅ `v2_v7_recheck_result.json` |
| V3 | box-shadow 为 none | 全站遍历，全部 none | ✅ |
| V4 | 字号 ⊆ {10,11,12,13,15,18,24}，10 仅 SVG 轴 | 全站遍历，0 越档 | ✅ `v4_attr_result.txt` violations:0 |
| V5 | 数字容器 tabular-nums | grep 前端 + 实渲染 0 处未开 | ✅ |
| V6 | 首屏密度：标的池≥18行 | sider 852px / 32px = 26 行可见 | ✅ `v6_density.mjs` |
| V7 | 色相 ≤5 | 渲染取色：neutral/blue/yellow-orange（红绿低饱和归中性） | ✅ 3 色相 |

---

## 四、负向用例 N1-N4（真实浏览器渲染断言）

| # | 输入 | 期望 | 结果 | 取证 |
|---|------|------|------|------|
| N1 | 清 `localStorage.theme` 加载 | 暗色，不落亮色；无主题切换入口 | ✅ | `render_lag_eq0.png`：body bg rgb(14,17,22)、`data-theme` dark、`hasThemeToggle=false` |
| N2 | `limit_up/bomb_rate=null` | 「—」/「未更新」，禁 0 | ✅ | `DashboardView.tsx` StaleValue/fmtPct；DOM 断言 |
| N3 | 三种空态场景 | 文案/类名互不相同 | ✅ | `empty-none`/`empty-filter`/正常 Empty 三类 |
| N4 | 原型 HTML | sha256 `b1988677…` 不变 | ✅ | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` |

X-18/X-19 渲染级证据：`x18_x19_render_result.json` 全 6 条 PASS（无裸模板 MM-DD/N、真值行「最近一次选股：11-13、距今 17 个交易日」、日期为 `11-13` 而非 `2026/11-13`、lag=0 恢复「今日研判」不误伤）；截图 `render_lag_gt0.png`/`render_lag_eq0.png`。

---

## 五、R-0 逐页对照表

落点：`data/dsdev039/inventory_vs_prototype.md`（全覆盖，不抽样）。全绿，唯残留 `GL-1`/`M-1` 为命名层级差异（非视觉偏差，不影响 U-3 1:1 复刻基准）。

---

## 六、零写 PROD 与结案锁

- PROD `data/fusiontrader.db` 逻辑内容未变动（stock_daily MAX 2026-11-30、trade_calendar、派生表 MAX 与行数均与实施前一致）；md5 偏移仅源 WAL/shm sidecar 元数据，文件未被 git 跟踪（`.gitignore` 已忽略）。
- 原型 HTML sha256 `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` 不变（冻结基准完好）。
- TS 编译零错误；`web/dist` 已重建。

---

## 七、交付物与落点

| 交付物 | 落点 |
|---|---|
| R-0 逐页对照表 | `data/dsdev039/inventory_vs_prototype.md` |
| 取证（V1-V7 实测 + N1-N4 + grep 输出 + 截图） | `data/dsdev039/` |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-039-UI一比一复刻-开发.md`（本文件） |
| 台账回合 | DEV-039（开发自行追加） |

---

## 八、后续流程

开发交付 → PM 受理 → 粗评（独立复跑 §四-B/C 机械项 + 抽查 R-0 表真实性）→ **必派 R11**（以 §四 为判据，逐页对照表 + 负向用例为主，不接受「编译通过」正向证据）→ 结案评审 → 结案。

---

*开发 · 2026-12-01 · DS-DEV-039（P0，1:1 复刻大单）· U-1/X-1~X-19 全过 + V1-V7 全过 + N1-N4 全过 + R-0 全覆盖 + 零写 PROD + 原型 sha256 不变 · 待 PM 粗评 + R11*
