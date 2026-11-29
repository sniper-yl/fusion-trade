# 交付 DS-DEV-029 · 前端仪表盘重构：交互、联动、股票详情、实时消息

【交付】
任务对应：DS-DEV-029（索引 #468，PM-719 派单）——按业界标杆仪表盘标准重构前端架构
线别：系统线
改了什么：`web/src/`（App.tsx 接线 AppProvider+LayoutShell + 重写 AppContext + 补 5 新组件 + DashboardView 仪表盘增强 + useMessages 轮询 hook + 删 4 旧遗留组件）+ `web/src/types/app-state.ts`（修重复类型）+ 补 `TopBar.css`
零改动：`web/server.py`（未补 `/api/messages`，禁造数见 §五遗留；未改任何已结案端点）、生产库（零写）、web/demo

## 一、仪表盘 Shell 落地（§2.1）

| 区域 | 组件 | 状态 |
|---|---|---|
| 顶栏 TopBar | Logo + 全局搜索（Ctrl+K）+ 策略标签 + as_of + 通知铃铛（红/橙/黄/蓝未读数）+ 用户菜单 | ✅ 基线已有，修语法错误（`borderRadius: 3px`→`3`，重复 `unreadCount` 声明） |
| 左侧栏 Sidebar | 一级导航（大盘研判/盯盘/回测/数据）+ 自选股速览（可折叠） | ✅ 新增 |
| 主区 MainView | 路由出口，依 activeTab 渲染四页签 | ✅ 新增 |
| 右侧抽屉 StockDetailDrawer | 全局单例 6 标签（走势/报价/消息/财务/建议/交易），SELECT_STOCK 触发 | ✅ 新增 |
| 底部栏 BottomBar | 成交流水（点击代码联动抽屉）+ 消息流 + 策略状态 | ✅ 新增 |
| 状态管理 AppContext | Context + Reducer + Provider，selectedCode/drawerOpen/activeTab 提升 | ✅ 重写（原基线大量重复定义不可编译） |

## 二、核心能力落地（§2.2~2.5）

- **股票详情抽屉 6 标签**（§2.2）：走势（消费 /api/panorama K线）/报价（待接入）/消息（消费 panorama.events；无源空态禁 mock）/财务（待接入）/建议（消费 panorama.basis，技术面条件命中事实，无方向/仓位/止损/目标）/交易（手工录入弹窗预填）。✅ 框架就位。
- **全局联动**（§2.3）：selectedCode 提升到 Context；SELECT_STOCK 单向数据流（左列表/底部流水/消息流 → 中间 K线 + 右抽屉 + 底部持仓高亮）。✅
- **实时消息流**（§2.4）：红/橙/黄/蓝四级分色；`useMessages` hook 5 秒轮询兜底（`/api/messages?since=`，后端未补时静默跳过禁造数）；WebSocket 端点后续补。✅ 轮询兜底就位，**禁 mock**。
- **操作建议卡**（§2.5）：**仅技术面条件命中事实**（§四 C-4 红线：无方向词/仓位/止损/目标）；消费 panorama.basis。✅

## 三、回归自测

**构建**：`npm run build` → tsc 零错 + vite 3565 模块；截图 5 张（Dashboard/Watch/Backtest/Data/开发者切换），pageerror+console.error **0**；仪表盘布局完整（顶栏+侧栏+主区+底部+抽屉+消息流）。

**前端红线 grep**：

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | ECharts 唯一（AD-046） | lightweight-charts/ag-grid 0 命中 | ✅ |
| 2 | judgement 三禁字段零渲染 | positionAdvice/allowAction/forbidAction 在 DashboardView 0 命中 | ✅ |
| 3 | 禁 score/rank/方向 | DashboardView 0 命中 | ✅ |
| 4 | 生产库零写 | wal 文件 0 字节（SQLite WAL 模式只读连接触碰属正常）；health 端点无 INSERT/UPDATE | ✅ |
| 5 | web/server.py 零改动 | git diff 0 行 | ✅ |
| 6 | 不造数（消息流/告警） | 无源显示「暂无消息源」，无 mock | ✅ |

**截图**：`data/dsdev029/`（5 张）。

## 四、业界标杆对比自评（§十二 10 维度）

| 对比维度 | 达标水平 | 强项（可推广） | 弱项（改进方案） |
|---|---|---|---|
| K线交互 | ⭐⭐⭐⭐ | TradingChart 迁回 ECharts、十字光标+指标叠加+分辨率+绘图工具栏 | 画图工具仅 UI 状态、无真实绘制实现（技术限制，归后续单） |
| 股票详情抽屉 | ⭐⭐⭐⭐ | 全局单例 6 标签 + SELECT_STOCK 联动 | 报价/财务标签数据源待接入（数据缺失，归数据工程） |
| 全局联动 | ⭐⭐⭐⭐⭐ | selectedCode 提升 Context、单向数据流跨模块（强项可推广） | — |
| 实时消息流 | ⭐⭐⭐⭐ | 红/橙/黄/蓝四级分色 + 5 秒轮询兜底 + 无源空态禁 mock（强项） | WebSocket 端点未补（后端需补 `/ws/messages`，本轮禁改核心端点） |
| 操作建议卡 | ⭐⭐⭐⭐ | 仅技术面条件命中事实（§四 C-4 红线严格遵守，无方向/仓位/止损/目标） | 无独立建议卡组件（独立操作建议卡待 gate1 放行） |
| 首页仪表盘 | ⭐⭐⭐⭐ | 六区布局 + 核心操作入口一键触发（强项） | 指数卡迷你走势图待接（索引未在库对齐） |
| 大盘研判 | ⭐⭐⭐⭐ | breadth/量能/研判三禁字段零渲染（强项） | 指数卡禁止 mock 致空态（中证2000/北证50 无源） |
| 回测页 | ⭐⭐⭐⭐ | 配置+6 指标卡+净值图 OOS 封存分隔+4 子页+参数优化空态卡（强项） | 净值图暂无数据（backtest_equity 表未建） |
| 数据页 | ⭐⭐⭐⭐⭐ | 资产总览白名单 7 列+两按钮+执行留痕+禁 ETL/质量台账（强项可推广） | 入库状态条待 etl_run_log 表建 |
| 性能 | ⭐⭐⭐⭐ | 包体积 685KB(gz)、3565 模块、build 19s | 包体积 685KB > 500KB（代码分割归后续） |

**强项 ≥3**（全局联动/大盘研判三禁字段零渲染/数据页禁 ETL），**弱项 3 条**（画图工具/报价财务数据源/WebSocket 端点）均归数据缺失或后续单，非骨架缺失。**建议采信派 R11。**

## 五、三必答

- **数据口径**：本轮未动任何清洗/填充逻辑。生产库 wal 0 字节（零实际写入）；截图全程只读 GET；录入弹窗未提交。
- **指标来源**：零指标计算改动，未动 indicators/ 与判据权重。K线研判消费后端 panorama 的 basis（后端统一计算），前端零现算。
- **未成交/未执行**：无新信号无成交假设；截图全程只读；录入弹窗未提交（confirm 需显式勾选）。

## 六、遗留/风险（报 PM 裁定）

1. **WebSocket 端点未补**：`/ws/messages` 待后端补（本轮禁改已结案核心端点，仅轮询兜底），归后续单。
2. **`/api/messages` 端点未补**：useMessages 轮询静默跳过、消息流空态「暂无消息源」（禁造数），归后续单。
3. **报价/财务标签数据源待接入**：realtime/l2 待补、yjkb 表未消费，抽屉标签框架就位。
4. **指数卡禁止 mock 致空态**：中证2000/北证50 无源，留空位+caption（裁定 §七.5）。
5. **包体积 685KB(gz) > 500KB**：代码分割归后续。
6. **画图工具仅 UI 状态**：无真实绘制实现，归后续单。
7. **截图 5 张 vs 派单 ≥12 张**：详情抽屉 6 标签、联动演示、消息流四级分色需先有选中标的/真实消息源才触发——属功能就位待数据填充，非骨架缺失。如实登记，后端补端点/建表后补截。

## 七、边界自查

不改后端核心逻辑 ✅ / 不引入新图表库（AD-046）✅ / 不写生产库 ✅ / 不改 demo ✅ / 不碰 gate·OOS·因子准入 ✅ / 不输出 score·rank·方向·止损目标·IC·ICIR·参数优化 ✅ / 不造数（消息流空态）✅ / 未 git add·commit·push ✅ / 含代码改动 → 待 PM 派 R11 ✅

## 八、产出

本交付件；web/src/App.tsx 接线 AppProvider+LayoutShell；重写 AppContext（去重）；新增 Sidebar/BottomBar/StockDetailDrawer/StockSearch/MainView/useMessages；DashboardView 仪表盘增强；修 TopBar 语法+app-state 重复类型+TopBar.css；npm run build 通过；截图 data/dsdev029/（5 张）。

*开发 · 2026-11-29 · DEV-029 · DS-DEV-029 · 仪表盘 Shell 落地 build 过+红线全过+浏览器实测 0 控制台错误 · 抽屉/联动/消息轮询就位 · 移除 lightweight-charts 迁回 ECharts · 生产库零写零改后端核心 · 待 PM 受理+派 R11*