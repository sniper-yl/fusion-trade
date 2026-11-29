# 派单 DS-DEV-030 续令① · TopBar 修复 + 深色主题落地 + 铃铛假数据清除 + 指数卡接线（开发）

| 项 | 值 |
|---|---|
| **单号** | **DS-DEV-030 续令①**（续令不占新号；索引 **#471-1**） |
| **前置** | DS-DEV-030 主体（R-1/R-2/R-3 已完成并经 PM 实测通过，不返工） |
| **派发角色** | PM（系统线） |
| **承接角色** | 开发 |
| **性质** | 返工续令（含代码改动 → 与主体合并一次派 R11） |
| **优先级** | P1（用户页面直接可见的三项缺陷 + 指数卡接线） |
| **时点** | 2026-12-02 前 |

---

## 一、背景（PM-748 五步实测结论）

DS-DEV-030 主体交付的 R-1/R-2/R-3 经 PM 实测通过（成交流水 65 条真实渲染 / indices 7 指数 / 空态端点 / no-cache / console 0 error）。**R-4/R-5/R-5b 三项未执行**（执行窗口大概率基于 PM-743 初版派单），本次续令补齐 + 指数卡接线。

---

## 二、修复范围（四项，铁证清单直照做）

### R-4：铃铛假数据清除（⚠️ R1 红线）

- 删 `web/src/components/layout/TopBar.tsx` L27-32 `mockNotifications`（4 条假通知）
- 删 L193 写死角标 `{3 > 0 && <span className="notification-badge">{3}</span>}`（"3"为纯常量）
- L161 通知按钮 `onClick={() => {}}` 空操作：无源态下**隐藏铃铛角标**（`unread=0` 不渲染 badge），下拉留空态或禁用；待 `/api/messages` 真实源就绪后接线
- L187 主题切换 `onClick={() => {}}`：**接真实 toggle**（复用 App.tsx ThemeContext 的切换逻辑，或 dispatch）；L124 侧栏折叠空操作接 Sidebar 折叠 dispatch；搜索下拉 `{false && ...}` 死代码删除或接 StockSearch
- **验收**：grep 0 命中 mockNotifications；页面铃铛无角标；主题/折叠按钮真实生效

### R-5：TopBar 样式修复（JSX 与 CSS 两份半成品对齐）

- **铁证（PM-746 逐行比对）**：JSX 用 18 个类名（`top-bar/top-bar-left/top-bar-center/top-bar-right/sidebar-toggle/logo/nav-tabs/nav-tab/search-wrapper/search-trigger/search-placeholder/notification-wrapper/notification-trigger/notification-badge/theme-toggle/user-menu-wrapper/user-trigger/username`）；TopBar.css 仅 3 个类（`.topbar/.search-button/.search-placeholder`）且 `.topbar`≠`.top-bar`、内含语法错误（`gap: 8` 缺单位 / `padding: '6px 12px'` 带引号 / `border-radius: 6` 缺单位）
- **修复**：以 JSX 18 类名为准重写 TopBar.css——顶栏 56px 横排 flex（左：折叠+Logo；中：四导航 tabs；右：搜索+铃铛+主题+用户）、hover/active 态、浅/深主题变量取色（用 styles.css 既有 CSS 变量，R-5b 落地后两态均正常）
- **验收**：Playwright 实测 `.top-bar` computed display=flex、height=56px、背景非透明；截图浅/深两态

### R-5b：深色主题真实落地

- **实测现状（PM-745）**：`data-theme="dark"` 已切、`--echarts-bg=#1f2228` 已变，但 `body` 背景 rgba(0,0,0,0)、主区卡片仍白底——**变量定义了没人消费**
- **修复**：styles.css `[data-theme="dark"]` 变量真正映射到 body 背景/文字色、LayoutShell 各区、AntD 组件（ConfigProvider `theme.algorithm` 深色算法或 CSS 变量覆盖）、卡片/表格/边框各层
- **验收**：PM 实测切换后 body/主区/卡片肉眼可辨两态，对照截图

### R-7：指数卡接线（开发主体交付 §六.1 自登记项）

- DashboardView 核心指数卡当前为占位"—"：改为消费 `/api/market/indices`（R-2 已就绪，7 指数 as_of=11-27）
- 渲染：7 张指数卡（名称/收盘/涨跌幅），数据来自 benchmark 库真实值；无数据指数如实空态（禁 mock）
- 涨跌幅着色沿用涨红跌绿口径；`as_of` 如实标注取数日（非今日须明示）

---

## 三、验收门槛（PM 实测四点 + build + 红线）

| # | 判据 | 方法 |
|---|---|---|
| 1 | 铃铛无角标、mockNotifications 0 命中、主题/折叠按钮真实生效 | grep + Playwright 点击实测 |
| 2 | TopBar 横排布局正常（flex/56px/非透明背景），浅/深两态截图 | PM Playwright |
| 3 | 深色主题全局生效（body/主区/卡片两态肉眼可辨） | PM Playwright 两态截图 |
| 4 | 指数卡显示 7 指数真实值 + as_of 标注 | Playwright + curl 对照 |
| 5 | npm run build 通过；console 0 error | 独立重跑 |
| 6 | 红线：ECharts 唯一/三禁字段零渲染/禁方向词/生产库零写/demo 零改/server.py 仅 R-7 无需改（前端接线消费既有端点） | grep + git diff |
| 7 | 交付附截图 ≥4 张（浅色全景/深色全景/TopBar 特写/指数卡特写） | PM 核图 |

**完成后**：PM 五步实测全过 → 与主体合并一次派 R11（DS-QA-143 预留，取号时三重核查）→ 结案。

---

## 四、禁止事项

1. 不动 R-1/R-2/R-3 已交付代码（WatchView 数据流/indices 端点/messages 端点——回归即返工）
2. 不建 message_stream 表；不造数；生产库零写；不改 demo
3. 不改 indicators/、告警判据
4. TopBar.css 重写仅涉该文件与 TopBar.tsx 必要联动；styles.css 深色变量映射不破坏既有浅色态

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-29 · PM-748 · 派 DS-DEV-030 续令① · 补 R-4/R-5/R-5b/R-7 四项 · 12-02 前*
