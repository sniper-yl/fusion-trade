# 派单 DS-DEV-030 · 前端数据流修复 + 端点数据可见性修复（开发）

| 项 | 值 |
|---|---|
| **单号** | **DS-DEV-030**（三重核查：流转文件 0 / 索引 0 / 台账 0；DEV 段前最大 029） |
| **索引条目** | #471（PM 派单后回写主表） |
| **台账回合** | PM-743（本派单回合） |
| **派发角色** | PM（系统线） |
| **承接角色** | 开发 |
| **性质** | 缺陷修复（含代码改动 → 必派 R11） |
| **优先级** | P1（用户实测界面数据不可见） |
| **触发** | 用户 2026-11-29 实测反馈「数据还是没有填充进去吗，真实的和模拟的，而且界面显示异常」 |
| **时点** | 2026-12-03 前 |

---

## 一、诊断结论（PM 实测取证，2026-11-29 15:4x）

| # | 现象 | 根因 | 证据 | 归属 |
|---|---|---|---|---|
| 1 | 界面裸样式（HTML 在、CSS 全丢） | 浏览器缓存旧 index.html，旧 hash 资源被 15:30 rebuild 清除 → CSS 404。**服务端三资源实测全 200**（`/`=425B、JS=2.1MB、CSS=6.8KB） | curl 实测 | 用户硬刷新即恢复；长效修复见 R-3 |
| 2 | 成交流水 No data | **前端真缺陷**：`WatchView.loadTrades()` L46 拉到 65 条后仅 `setTrades()` 组件本地 state，**从未 dispatch SET_TRADES 到全局 Context**；BottomBar L17 读 `state.trades` 恒 `[]` | API `/api/sim/trades` 实测 count=65（SIM 库）；prod trade_log=18 行 | **R-1** |
| 3 | 指数卡空（indices={}） | server.py L823 按 `today=日历今日` 取数（11-29 周日无数据）+ L825 硬编码 3 码（不含上证/深证成指/中证2000/北证50）。库内 index_daily 实有 **7 指数 32,903 行至 11-27**（python ro 实测） | DS-DE-222 交付 §四.1 已报备的两处设计限制 | **R-2** |
| 4 | 消息流空态 | 后端 `/api/messages`、`/ws/messages` 两端点未补（message_stream 表待建） | DS-DEV-029 续令① 交付 §一方向4 已登记 | **R-3** |

---

## 二、修复范围

### R-1：成交流水接通全局数据流（前端）

- `WatchView.loadTrades()` 拉取成功后，追加 `dispatch({ type: 'SET_TRADES', trades: t.items })` 同步全局 Context（保留本地 setTrades 不动，避免回归）
- BottomBar 成交流水列即可消费 `state.trades`（SIM 库 65 条真实记录；真实库 18 行属历史模拟标记行，按 AR-066 §五.1「如实展示不标注」口径一并展示与否由实现按现有端点为准——`/api/sim/trades` 即 SIM 库，不加新端点）
- 顺带核查：`state.watchlist`（app-state 已补字段）是否有同样"只写不读"的断链，一并修

### R-2：indices 端点改「最近交易日回退」+ 扩 7 指数（后端 web/server.py）

- L823 `today` 改为：**先查 `index_daily` 该 code 的 `MAX(trade_date)`**（最近交易日回退），返回体加 `as_of=实际取数日`（不再冒充今日）
- L825 硬编码 3 码 → 扩为 **7 指数**：`000001.SH / 399001.SZ / 899050.BJ / 000300.SH / 000905.SH / 000852.SH / csi932000`（库内实有，code 命名与 `index_daily` 兼容视图一致，python ro 实测 7 行全命中）
- **禁改** judgement / backtest / trades 等其他端点；mode=ro 不变

### R-3：小项一并清理

- `web/dist/index.html` 或 server 静态挂载加 `Cache-Control: no-cache`（治本裸样式复发）
- `/api/messages` 端点：message_stream 表不存在时返回 `{count:0, items:[]}` 空态（不报错、不建表——建表归数据工程另单）
- `/ws/messages` WebSocket 端点：同口径，表缺失时连接后即关或空推送
- console 3 类警告（key/TabPane/Spin tip）顺手清理

### R-4：清除铃铛 mock 通知（⚠️ R1 红线，PM Playwright 实测发现，QA-141 盲区）

- `web/src/components/layout/TopBar.tsx` L27-32 `mockNotifications` 硬编码 4 条假通知（"涨停预警 sh.600519 涨停，成交额 12.5 亿"等），铃铛未读数"3"即此假数据——**消息无源却展示不存在的涨停预警，违反 R1 禁造数 + AR-066 无源空态禁 mock**
- 修复：删除 mock 数组，通知列表改空态（与 useMessages 口径一致），未读数=0 或隐藏铃铛角标；待 `/api/messages` 端点就绪后接真实源
- `toggleTheme` L18-22 注释「需要 dispatch 更新主题状态」——补 dispatch 同步 Context（当前只改 DOM 属性，UI 状态可能不同步）

### R-5：TopBar 裸样式 + 深色主题实际未生效修复（PM Playwright 实测实锤，非浏览器缓存）

- 实测证据一（PM-744）：主区 AntD 组件样式正常，**TopBar 整条裸奔**（汉堡/浅色切换/搜索框/铃铛全为原始 HTML 元素样式）——`TopBar.css` 已 import 但样式未生效。排查方向：① JSX 实际渲染结构是否使用了 TopBar.css 定义外的类名 ② 该段 JSX 是否被组件库容器覆盖 ③ build 后 CSS 顺序
- 实测证据二（PM-745）：**深色主题切换后页面主体未变**——`data-theme="dark"` 属性与 `--echarts-bg=#1f2228` 变量均生效，但 `body` 背景仍为透明、主区仍白底黑字，仅 TopBar 裸区变深。对照 TradingView 全局深色（背景/面板/文字全切换），**实际未生效**。修复要求：`[data-theme="dark"]` 变量真正落到 body/LayoutShell/卡片/文字各层，切换后全局视觉变化，截图浅/深两态对照
- 验收：TopBar 视觉与 AntD 主题一致；深色主题全局生效（PM 实测两态截图对照）

### R-6：首页标的入口缺失（PM-745 实测发现，本单登记 + 续令② 承接）

- 首页实测无可点击股票入口（自选股空/成交流水 No data）→ **抽屉与全局联动对用户不可达**（Playwright 实测 no-clickable-stock-found）
- 本单不实现（属功能增强），登记为续令② 必做项：首页提供真实标的列表（消费 stock_daily/持仓真实数据，禁 mock），点击可打开抽屉触发联动

---

## 三、验收门槛

| # | 判据 | 方法 |
|---|---|---|
| 1 | BottomBar 成交流水显示 65 条 SIM 记录 | 浏览器实测 + 截图 |
| 2 | `/api/market/indices` 周日/非交易日返回 7 指数（as_of=2026-11-27） | curl |
| 3 | R-1 改动不破坏盯盘页既有功能 | WatchView 手工回归 |
| 4 | `/api/messages` 表缺失返回空态不报错 | curl |
| 5 | 红线：ECharts 唯一 / 三禁字段零渲染 / 禁 score·rank·方向词 / 生产库零写 / demo 零改 | grep + git diff |
| 6 | npm run build 通过 | 独立重跑 |
| 7 | **铃铛无假通知**（mockNotifications 删除，角标 0 或隐藏） | grep mock + 浏览器实测 |
| 8 | **TopBar 样式生效**（与主区 AntD 主题一致，浅/深色两态截图） | 浏览器实测 |
| 9 | **PM 浏览器实测验收**：交付后 PM 以 Playwright 实测截图+DOM 断言确认（成交流水有行/指数卡有值/TopBar 正常/console 0 错误）后才进粗评 | PM-744 流程 |
| 10 | R11 独立复核 | 测试/质量 |

---

## 四、禁止事项

1. 不改告警判据/指标计算/indicators/
2. 不建 message_stream 表（归数据工程，走六步）
3. 生产库零写（全程 mode=ro）
4. 不改 web/demo
5. 不造数：无数据空态如实展示

---

## 五、边界

- 后端仅改 `web/server.py` 的 indices + messages 相关段（judgement/backtest/trades 端点零触碰）
- 前端仅改 WatchView 数据流 + BottomBar 消费（既有六区布局不动）
- 含代码改动 → **必派 R11**

*PM · 2026-11-29 · PM-743 · 派 DS-DEV-030 前端数据流修复+端点数据可见性修复 · 必派 R11 · 12-03 前*
