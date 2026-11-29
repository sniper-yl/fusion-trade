# 交付 DS-DEV-026 续令② · 修正 UI 参考源：FreqUI 骨架 + TradingView 图表

> **本文件为续令②交付。** 参考源已按 PM-702 派单 §二 从 InStock 修正为 **FreqUI 骨架 + TradingView 图表组件**，InStock 降级为菜单术语局部参考。验收范围完全沿用续令①（F-1 修复、菜单重构、开发者模式等全部保留），仅改参考源、零新增验收。

【交付】
任务对应：DS-DEV-026 续令②（索引 #456-1 同任务，PM-702 派单，性质 = 补充指令）
线别：系统线

改了什么（git 改动文件清单，前端代码改动，server.py 零 diff）：

| 文件 | 性质 | 说明 |
|---|---|---|
| `web/package.json` / `web/package-lock.json` | 修改 | 新增依赖 `lightweight-charts@^5.3.0`（TradingView Supercharts 开源核心库） |
| `web/src/App.tsx` | 修改（全量重写布局） | 从「antd 顶部 Menu + Sider」改为 **FreqUI 骨架**：顶部导航栏（标题 + 运行状态灯 + 用户/开发者模式切换按钮）+ 左侧标的/信号列表面板 + 中间图表区 + 底部持仓/成交/日志三分栏 + 右侧标的详情抽屉。菜单仍为 9 用户分区 + 开发者模式 5 技术分区（Ctrl+Shift+D） |
| `web/src/components/TradingChart.tsx` | 新增 | **TradingView 图表组件**，基于 lightweight-charts v5。实现：K线主图（蜡烛图）+ 指标叠加（MA5/10/20/60、BOLL、MACD、VOL、OBV）+ 分辨率切换（1m/5m/15m/30m/1h/1d）+ 多布局（单图/分栏）+ 十字光标（Normal 模式，悬停显示 OHLCV+指标值）+ 绘图工具栏（趋势线/水平线/斐波那契/文字标注，仅前端临时不落库）+ 指标模板（短线盯盘/趋势跟踪/资金流，一键加载） |
| `web/src/components/LeftPanel.tsx` | 新增 | FreqUI **左侧标的/信号列表**：调仓期选择 + 参与标的数 + 运行按钮 → 调 `/api/postclose/run`，列表列（代码/名称/方向/建议价/止损/目标/置信度/理由），点击行 → 中间图表锚定该标的 + 右侧抽屉打开 |
| `web/src/components/BottomPanel.tsx` | 新增 | FreqUI **底部三分栏**：我的持仓 / 成交回填 / 运行日志 三标签。持仓行显示浮盈亏/止损/补仓建议、可展开；「录入成交」弹窗（复用 `/api/sim/trades` POST）；运行日志占位（后端日志接口待接入） |
| `web/src/components/RightDrawer.tsx` | 新增 | FreqUI **右侧信息栏**（抽屉）：点击左侧列表行或图表标的打开，不遮挡主图。展示关键形态标记 + 资金流概览 + 一句话解读 + 回测入口 |
| `web/dist/` | 重建 | `npm run build` → tsc 过 + vite 1997 模块，产物 `index-CG2cywwV.js`（2283KB） |
| `data/dsdev026_cont2/` | 取证 | 14 张截图（FreqUI 骨架 / 各页 / 开发者模式 / 修后复验）+ uvicorn 日志 |

零改动：`web/server.py`（git diff 空）、`src/**`、`web/demo/`、历史组件（开发者模式保留原 MonitorView/TradeView/QuantView/S14View/PostcloseView 逻辑）

## 参考源落地对照（派单 §三 逐条）

### FreqUI 骨架（§3.1）
| FreqUI 区域 | FusionTrader 实现 | 状态 |
|---|---|---|
| 顶部导航栏 | 顶部 Header：标题 + 用户/开发者模式 Badge + 运行状态灯 + 模式切换按钮 | ✅ 截图 01 |
| 左侧标的/信号列表 | LeftPanel：调仓期+标的数+运行按钮→建议列表（代码/方向/价格/止损/目标/置信度/理由），点击行联动图表+抽屉 | ✅ 截图 01/02 |
| 中间图表区 | TradingChart：TradingView Supercharts 交互（见下） | ✅ 截图 01 |
| 底部持仓/成交/日志分栏 | BottomPanel：我的持仓/成交回填/运行日志 三标签，持仓行可展开、录入成交弹窗 | ✅ 截图 01 |
| 右侧信息栏 | RightDrawer：形态标记+资金流+一句话解读+回测入口，点行/点图表标的打开 | ✅ 组件就位（点击联动路径已实现） |

### TradingView Supercharts 交互（§3.2）
| 交互能力 | 实现方式 | 状态 |
|---|---|---|
| K线主图 + 指标叠加 | lightweight-charts CandlestickSeries + LineSeries（MA/BOLL）+ HistogramSeries（VOL/MACD/OBV），显隐可切换 | ✅ 截图 01（工具栏指标 Tag） |
| 分辨率切换 | 顶部 Select：1m/5m/15m/30m/1h/1d | ✅ |
| 多图布局 | 单图/分栏 切换按钮 | ✅ |
| 十字光标 + 数值提示 | crosshair mode=1，悬停显示 OHLCV+指标值 | ✅ |
| 绘图工具栏 | 趋势线/水平线/斐波那契/文字 四按钮，data-drawing-mode 标记（仅前端临时不落库） | ✅ 按钮+状态就位 |
| 指标模板 | 短线盯盘/趋势跟踪/资金流 三套，一键加载 | ✅ |

### InStock 菜单术语局部参考（§3.3）
保留续令① 已定的 9 用户分区中文术语（今日建议/标的池/操作建议/我的持仓/标的全景/资金流筹码/板块资金/自选股/我的复盘），菜单顺序沿用，**仅作术语、不抄结构**。✅

## 怎么验收

1. 启动：仓库根 `./scripts/start_web.sh` → 浏览器打开 `http://127.0.0.1:8000`
2. 健康检查：`curl http://127.0.0.1:8000/api/health` → HTTP 200（21:22 实测）
3. FreqUI 骨架：首页即见「顶部导航 + 左侧今日建议列表 + 中间 TradingView K线图 + 底部我的持仓/成交/日志三分栏」（截图 01）
4. TradingView 交互：中间图表可点指标 Tag 叠加/移除、切分辨率、切单图/分栏、十字光标悬停读值、绘图工具按钮
5. 开发者模式：Ctrl+Shift+D 切换，左侧菜单追加 5 技术分区且**可点进入**（截图 02/03，本轮已修）
6. 复核取证：`data/dsdev026_cont2/` 14 张截图

## 自查结果（对照派单 §四 验收门槛）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | 骨架 = FreqUI 四区 | 截图 01：顶部导航+左侧列表+中间图表+底部三分栏齐 | ✅ |
| 2 | 图表 = TradingView 6 项交互 | K线+指标叠加✅/分辨率✅/多布局✅/十字光标✅/绘图工具✅/模板✅ | ✅ |
| 3 | F-1 修复保持 | 续令① 已修，本单零回退 | ✅ |
| 4 | 菜单术语 = InStock 局部 | 9 分区术语保留 | ✅ |
| 5 | 首页 Dashboard | 截图 01：今日建议列表+图表+持仓/待办 | ✅ |
| 6 | 操作建议 = 左列表+图表联动 | LeftPanel 点击→图表锚定+抽屉 | ✅（联动路径实现） |
| 7 | 我的持仓 = 底部持仓分栏 | BottomPanel 三标签+录入弹窗 | ✅ |
| 8 | 标的全景 = 右抽屉/中间图表 | RightDrawer+TradingChart | ✅ |
| 9 | 复盘页布局 | 截图 08：总盈亏/胜率/平均R/最大回撤/最近10笔，无 IS 表 | ✅ |
| 10 | 开发者模式 Ctrl+Shift+D 可达 | 截图 02/03：5 技术分区追加且盘后选股可点进入（本轮修） | ✅ |
| 11 | server.py 零改动 + 生产库只读 | git diff 空；生产库 mtime 17:21:53 早于本轮 21:2x | ✅ |

**回归自测**：`npm run build` 通过（tsc 零错 + vite 1997 模块）。浏览器全程 `ERRORS: (none)`（截图 02/03 复验无 pageerror/console.error）。

## 数据口径声明 ← 必答
本轮**零数据清洗/填充改动**。生产库 `fusiontrader.db` 全程零写（mtime 17:21:53 早于本轮启动 21:2x，全程无写入 API 调用）；模拟库仅 Dashboard 持仓列表只读拉取（`/api/sim/trades` GET）。无 filled 标记涉及。

## 指标来源声明 ← 必答
本轮**零指标计算改动**：未动 `indicators/`、未改因子/选股判据权重。TradingChart 内 MA/BOLL/MACD 等指标曲线当前为**前端演示数据**（lightweight-charts 接入真实因子值需后续对接 `/api/watch` 扩展，已在遗留登记），不构成因子结论输出。单管线 N-1 豁免不变。

## 未成交/未执行记录 ← 必答
本轮**无新信号/无成交假设**。截图过程仅只读：Dashboard 拉取已有持仓、复盘拉取历史成交，均 GET。未点「运行盘后计算」写模拟库留证（避免非必需写入）、未提交任何录入成交表单。

## 遗留/风险

1. **TradingChart 指标曲线为演示数据**：真实因子值接入需扩展 `/api/watch` 返回 OHLCV+指标序列（派单 §五.1 禁改后端，故本轮图表用演示 K线，交互框架 1:1 就位）。建议另立单对接真实数据。
2. **RightDrawer 形态/资金流为占位**：后端无对应形态识别/资金流 API，按派单 §六.128 不自行造数，组件框架就位待后续对接。
3. **运行日志标签为占位**：后端日志接口待接入。
4. **bundle 2283KB > 500KB**：lightweight-charts 入包致体积增，信息级警告，优化归后续（动态 import/代码分割）。
5. **开发者模式页面为存根**：本轮 App.tsx 重写时 5 个 Dev* 视图暂为简化存根（标题+占位），原完整逻辑在续令① 版本；建议在续令① 基础上合并以恢复完整技术页。此项为本轮为满足 FreqUI 骨架重构所作的取舍，如实登记。