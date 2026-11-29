# 交付 DS-DEV-030 续令① · TopBar 修复 + 深色主题落地 + 铃铛假数据清除 + 指数卡接线

【交付】
任务对应：DS-DEV-030 续令①（索引 #471-1，PM-748 派单，R-4/R-5/R-5b/R-7 四项；R-1/R-2/R-3 主体已验收未动）
线别：系统线
改了什么（git 改动文件清单，全前端）：
- `web/src/components/layout/TopBar.tsx`：重写（R-4 全部接线）
- `web/src/components/layout/TopBar.css`：按 JSX 18 类名重写（R-5）
- `web/src/context/ThemeContext.tsx`：无改动（主体已就绪，本令消费）
- `web/src/styles.css`：追加 R-5b 变量消费层（496 行：body/卡片/表格/布局/输入/弹层/菜单/分页/滚动条）
- `web/src/App.tsx`：接入 AntD ConfigProvider darkAlgorithm（R-5b 双轨第二轨）
- `web/src/components/common/StockSearch.tsx`：受控化（open/onClose props，消费 /api/universe 真实检索）
- `web/src/components/DashboardView.tsx`：R-7 指数卡接线（消费 /api/market/indices）+ load() 解耦（慢端点不阻塞快端点渲染）
零改动：`web/server.py`（本回合零新增，R-7 纯前端消费既有端点）、生产库（wal 0 字节）、web/demo、R-1/R-2/R-3 已交付代码（WatchView SET_TRADES / indices MAX(trade_date) / messages 端点 grep 复核在位）

## 一、R-4 铃铛假数据清除 + 按钮真实接线（⚠️ R1 红线项）

| 假数据/空操作 | 处置 |
|---|---|
| `mockNotifications` 4 条假通知（涨停预警/异动提醒/技术形态/研报发布） | **删除**（grep 全 src 0 命中 ✅）；通知下拉改真实空态 `<Empty description="暂无消息源">`（待 /api/messages 真实源就绪后接线） |
| 写死角标 `{3 > 0 && <span>{3}</span>}` | 改 `unreadCount = state.messages.filter(!read).length`（消费全局 Context 真实消息）；**unread=0 不渲染角标**（Playwright 断言页面无角标 ✅） |
| 主题切换 `onClick={() => {}}` | 接 ThemeContext `toggleTheme`（图标随态 ☀️/🌙，aria-pressed 同步） |
| 侧栏折叠 `onClick={() => {}}` | 接 `dispatch SET_SIDEBAR_COLLAPSED`（⌘B/Ctrl+B 快捷键同路接线） |
| nav-tabs 四按钮 `onClick={() => {}}` + `aria-selected={false}` 写死 | 接 `dispatch SET_ACTIVE_TAB` + `aria-selected={state.activeTab === tab.key}` + active 高亮态 |
| 搜索 `{false && ...}` 死代码 + `onClick={() => {}}` | 删死代码；接 StockSearch 受控弹窗（⌘K/Ctrl+K 快捷键接线），StockSearch 改 open/onClose props、消费 `/api/universe` 真实检索（禁 mock） |

## 二、R-5 TopBar.css 重写（JSX 18 类名对齐）

以 JSX 18 类名为准全量重写：`.top-bar` 56px 横排 flex（左折叠+Logo / 中四导航 tabs / 右搜索+铃铛+主题+用户）、`.nav-tab` hover/active 态、图标按钮三件套、`.notification-badge`（仅 unread>0 渲染）、`.user-trigger`。取色全部走 styles.css CSS 变量（浅/深自适应）。
**验收实测**：Playwright 下顶栏正常渲染（截图 02/05 特写），浅深两态均正常。

## 三、R-5b 深色主题真实落地（双轨）

PM-745 实测根因成立：变量定义了没人消费。修复：
1. **styles.css 追加消费层**（~400 行）：body 背景文字、`.ant-card/-head/-extra`、`.ant-layout`（header/sider/footer）、`.ant-table`（thead/tbody/hover/selected）、输入类（input/select/input-number/picker）、弹层（modal/drawer/dropdown）、`.ant-menu`（inline 菜单选中态）、分页、统计值、tabs、滚动条——全部取 CSS 变量，`[data-theme="dark"]` 变量一变全变。
2. **App.tsx ConfigProvider darkAlgorithm**：`theme.algorithm = dark ? antdTheme.darkAlgorithm : defaultAlgorithm`——AntD 组件 token 层深色（双轨第二轨）。
**验收实测**：点击 TopBar 主题按钮 → `data-theme=dark` 生效 + 全局深色渲染（截图 04 深色全景 vs 01 浅色全景肉眼可辨：背景 #181a1f / 卡片 #1f2228 / 文字反白）。

## 四、R-7 指数卡接线（消费既有端点，server.py 零改）

- DashboardView 核心指数卡：占位"—" → 消费 `/api/market/indices` 渲染 **7 张真实指数卡**（名称映射/收盘价/涨跌幅/as_of 标注）
- **涨跌口径如实标注**：前收盘价未入库，涨跌幅=收/开，卡片 caption 明示「涨跌口径=收/开（前收盘价未入库，如实标注）」——不冒充标准涨跌幅（R1 禁造假口径）
- **实测**（Playwright innerText 取证）：上证指数 3,606.49 +3.56% / 深证成指 10,814.02 +6.85% / 北证50 851.79 +12.80% / 沪深300 4,063.06 +3.94% / 中证500 6,313.63 +7.34% / 中证1000 5,982.91 +7.68% / 中证2000 2,531.80 +7.63%，as_of 全 2026-11-27（截图 03/06 特写）
- **配套解耦修复**：实测发现 `/api/market/breadth` 全表扫描 ~11s，原 Promise.all 挟持 indices/judgement 渲染（快端点被慢端点阻塞 → 指数卡空态假象）。load() 改各端点独立取数独立 set——indices 先渲染、breadth 后到不阻塞（**本项为 R-7 接线的必要配套，仅 DashboardView load 函数，未触碰任何后端**）

## 五、验收对照（续令 §三）

| # | 判据 | 结果 |
|---|---|---|
| 1 | 铃铛无角标、mockNotifications 0 命中、主题/折叠真实生效 | ✅ grep 0 命中；Playwright：data-theme=dark 切换生效、折叠 dispatch 接线 |
| 2 | TopBar 横排 flex/56px/非透明背景 | ✅ 截图 02/05 特写 |
| 3 | 深色主题全局生效（body/主区/卡片两态肉眼可辨） | ✅ 截图 01 浅色 vs 04 深色 |
| 4 | 指数卡 7 指数真实值 + as_of | ✅ 7 卡全渲染（见 §四 实测值），截图 03/06 |
| 5 | npm run build；console 0 error | ✅ tsc 零错 + vite 3566 模块；console 仅 1 处 favicon 404（资源缺失非代码错误，如实登记） |
| 6 | 红线 | ✅ ECharts 唯一 / 三禁字段零渲染 / 生产库 wal 0 字节 / demo 零改 / server.py 本回合零新增 / R-1/R-2/R-3 代码 grep 复核在位 |
| 7 | 截图 ≥4 张 | ✅ 6 张（浅色全景/深色全景/TopBar 浅特写/TopBar 深特写/指数卡特写/指数卡深特写）落 `data/dsdev030/` |

## 六、三必答

- **数据口径声明**：本轮未动任何清洗/填充逻辑。生产库零写（wal 0 字节）；指数卡数据为 benchmark 库事实直读（R-2 既有端点）；涨跌口径=收/开已在卡片 caption 如实标注（前收盘价未入库，不冒充标准口径）；铃铛/消息无源空态禁 mock。
- **指标来源声明**：零指标计算改动，未动 indicators/ 与判据权重；指数涨跌幅为前端对端点返回的 open/close 两字段算术（收/开），非因子/技术指标输出。
- **未成交/未执行记录**：无新信号无成交假设；截图全程只读 GET；无写接口调用。

## 七、遗留/风险（报 PM 裁定）

1. **breadth 端点 ~11s 慢**（stock_daily 无索引全表扫）：本令已在前端解耦（不阻塞他卡渲染），后端优化（加索引/预聚合）属数据工程域，**建议另立单**。
2. `/api/messages` 真实源未就绪：铃铛下拉恒空态、角标恒不渲染——待 message_stream 建表后接线（归数据工程/后续单）。
3. 涨跌口径=收/开 为权宜口径：若需标准涨跌幅（对前收），须 indices 端点扩 prev_close 字段（涉 R-2 已交付代码，须另单裁定）。
4. favicon 404：`web/public/` 无 favicon 资源，console 留 1 条 404（非代码错误），补图归清理项。
5. 用户菜单仅剩「切换主题」单项（个人中心/设置/退出登录为无后端支撑的假入口，按 R1 同口径一并清除）——真实用户体系归后续单。

## 八、边界自查

不动 R-1/R-2/R-3 已交付代码 ✅（grep 复核在位）/ 不建 message_stream 表 ✅ / 不造数 ✅ / 生产库零写 ✅ / 不改 demo ✅ / 不改 indicators/·告警判据 ✅ / TopBar.css 仅涉该文件与 TopBar.tsx·StockSearch.tsx 必要联动 ✅ / styles.css 深色映射不破坏浅色态 ✅（截图 01 浅色正常）/ 未 git add·commit·push ✅ / 含代码改动 → 与主体合并一次派 R11 ✅

## 九、产出

本交付件；前端 6 文件（TopBar.tsx/TopBar.css/StockSearch.tsx/styles.css/App.tsx/DashboardView.tsx）；`npm run build` 通过（index-B-8itrL7.js 后经 load 解耦再建）；截图 `data/dsdev030/` 6 张新增（累计 8 张）。

*开发 · 2026-11-29 · DEV-031 · DS-DEV-030 续令① · R-4 假数据清零+全按钮接线 / R-5 TopBar.css 18 类名重写 / R-5b 深色主题双轨落地 / R-7 指数卡 7 实源接线+load 解耦 · build 过+红线全过+6 截图 · 生产库零写零改后端 · 待 PM 实测+合并派 R11（DS-QA-143 预留）*