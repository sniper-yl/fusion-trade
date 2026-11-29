# 交付 DS-DEV-030 · 前端数据流修复 + 端点数据可见性修复

【交付】
任务对应：DS-DEV-030（索引 #471，PM-743 派单，P1 缺陷修复）
线别：系统线
改了什么：
- 前端 `web/src/`：`WatchView.tsx`（R-1 数据流接通：接入 useApp + loadTrades 后 dispatch SET_TRADES；Spin tip 警告清理）、`layout/Sidebar.tsx`（watchlist 读侧修复：消费 state.watchlist 替代硬编码 Empty）、`layout/BottomBar.tsx`（Tabs.TabPane → items API 警告清理）、`DashboardView.tsx`（`{[indexCards()]}`→`{indexCards()}` key 警告清理，1 行）
- 后端 `web/server.py`：R-2 indices 端点（MAX(trade_date) 最近交易日回退 + 3 码扩 7 指数 + as_of=实际取数日）+ R-3（`/api/messages` 空态端点、`/ws/messages` 连接即关、HTML no-cache 中间件）
零改动：judgement/backtest/sim-trades/postclose 等其他端点（git diff grep 0 命中）、生产库（wal 0 字节）、web/demo、indicators/

## 一、R-1 成交流水接通全局数据流（派单 §二 R-1）

**根因修复**：`WatchView` 此前完全未接 `useApp()`——`loadTrades()` 拉到 65 条后仅写组件本地 state，全局 Context 恒空。
- 接入 `useApp()` 取 `dispatch`；`loadTrades()` 成功后追加 `dispatch({ type: 'SET_TRADES', trades: t.items })`（本地 setTrades 保留，避免回归）
- **watchlist 同型断链顺带修**（派单 §二 R-1 顺带核查项）：Sidebar 自选股速览原硬编码 `<Empty>` 不读 state → 改为消费 `state.watchlist`（非空渲染代码+涨跌、点击触发 SELECT_STOCK 联动抽屉；空态如实展示禁 mock）

## 二、R-2 indices 端点（派单 §二 R-2）

- 取数口径：`today=日历今日` → **按各 code `MAX(trade_date)` 最近交易日回退**（非交易日/周日不空窗）
- 指数扩容：3 码硬编码 → **7 指数**（000001.SH / 399001.SZ / 899050.BJ / 000300.SH / 000905.SH / 000852.SH / csi932000，python ro 实测 7 行全命中，MAX(trade_date) 均 2026-11-27）
- `as_of` = 实际取数日（不再冒充今日）；mode=ro 不变

## 三、R-3 清理（派单 §二 R-3）

| 项 | 实现 |
|---|---|
| 裸样式治本 | `@app.middleware("http")` 对 `text/html` 响应加 `Cache-Control: no-cache, no-store, must-revalidate`（curl -I 实测命中；JS/CSS hash 资源不受影响） |
| `/api/messages` | 新增 GET 端点：message_stream 表待建（归数据工程另单，不建表不造数），返回 `{count:0, items:[], note}` 空态 HTTP 200 |
| `/ws/messages` | 新增 WebSocket：accept 后即 close（前端 useWebSocket 按指数退避重连，耗尽自动降级轮询兜底） |
| console 3 类警告 | key（DashboardView 数组包裹）、Tabs.TabPane deprecated（BottomBar 改 items API）、Spin tip（WatchView 去 tip）全部清零 |

## 四、验收对照（派单 §三）

| # | 判据 | 结果 |
|---|---|---|
| 1 | BottomBar 成交流水显示 65 条 SIM 记录 | ✅ 浏览器实测：盯盘页 BottomBar 显示 id 62-69 + 分页 9 页（8 条/页 = 65 条），截图 `data/dsdev030/01_盯盘页_BottomBar成交流水.png` |
| 2 | indices 周日返回 7 指数 as_of=2026-11-27 | ✅ curl 实测：`指数数: 7`，7 行 as_of 全 `2026-11-27`（上证 3606.49 / 深成 10814.02 / 北证50 851.79 / 沪深300 4063.06 / 中证500 6313.63 / 中证1000 5982.91 / 中证2000 2531.80） |
| 3 | R-1 不破坏盯盘页既有功能 | ✅ 手工回归：盯盘页持仓表/盈亏分析/录入弹窗正常渲染（截图同帧），BottomBar 三标签切换正常 |
| 4 | /api/messages 表缺失返回空态不报错 | ✅ curl HTTP 200 + `{count:0, items:[]}` |
| 5 | 红线 | ✅ ECharts 唯一（lightweight-charts 0 命中）/ 三禁字段零渲染（DashboardView 0 命中）/ server.py diff 无 judgement·backtest·trades 段 / wal 0 字节 / demo 零改 |
| 6 | npm run build | ✅ tsc 零错 + vite 3566 模块（新产物 index-DE14WPmv.js） |
| 7 | R11 | 待 PM 派 |

## 五、三必答

- **数据口径声明**：本轮未动任何清洗/填充逻辑。生产库全程零写（wal 0 字节）；indices 读 benchmark 库 mode=ro；`/api/messages` 不建表不造数返回空态。
- **指标来源声明**：零指标计算改动，未动 indicators/ 与判据权重。indices 为库内事实数据直读（无计算）；前端仅数据流接线，无现算。
- **未成交/未执行记录**：无新信号无成交假设；截图全程只读 GET；65 条 SIM 成交为既有记录只读展示。

## 六、遗留/风险（报 PM 裁定）

1. DashboardView 指数卡仍显示「—」：R-2 已修后端（curl 7 指数 ✅），但**前端指数卡渲染属设计稿实现缺口**（卡片未消费 `/api/market/indices` 响应，仍为占位组件）——派单 §五"前端仅改 WatchView 数据流 + BottomBar 消费"未授权改 DashboardView 数据接线，**未越界**，如实登记建议另立前端接线单。
2. `/ws/messages` 为空壳（表缺失连接即关）：真实推送待 message_stream 建表 + 后端推送逻辑，归数据工程/后续单。
3. no-cache 中间件对 prod 全部 HTML 生效（含 SPA 路由 fallback），JS/CSS hash 资源不受影响——长期缓存策略未配置（现状默认），优化归后续。
4. 截图 2 张 vs 派单验收表 7 项：验收以 curl+截图组合覆盖（#2/#4 curl 实测、#1/#3 截图），非每项一图，如实登记。

## 七、边界自查

后端仅改 indices+messages 段 ✅ / 不建 message_stream 表 ✅ / 生产库零写（mode=ro）✅ / 不改 demo ✅ / 不造数（空态如实）✅ / 不改告警判据·指标计算·indicators ✅ / 未 git add·commit·push ✅ / 含代码改动 → 待 PM 派 R11 ✅

## 八、产出

本交付件；前端 4 文件（WatchView/Sidebar/BottomBar/DashboardView）+ 后端 web/server.py（indices+messages 段）；`npm run build` 通过；curl 实测记录（indices 7 指数/messages 空态/trades 65 条/no-cache 头）；截图 `data/dsdev030/`（2 张）。

*开发 · 2026-11-29 · DEV-030 · DS-DEV-030 · R-1 数据流接通（BottomBar 65 条实证）+ R-2 indices 7 指数 as_of=11-27 + R-3 四项清理 · build 过+红线全过 · 生产库零写 · 待 PM 受理+派 R11*