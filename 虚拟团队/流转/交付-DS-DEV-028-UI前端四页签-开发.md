# 交付 DS-DEV-028 · UI 前端四页签开发（DS-AR-066 §八 D-1~D-4 前端）

【交付】
任务对应：DS-DEV-028（索引 #464，PM-710 派单）——在唯一基线 `web/src/` 实现四页签前端，消费 DS-DEV-027 端点层
线别：系统线
改了什么：`web/src/`（App.tsx 重构 + 4 新 View 组件 + TradingChart 迁回 ECharts + copy.ts/api.ts 重写）+ `web/package.json`（移除 lightweight-charts）
零改动：`web/server.py`（未动）、`web/demo/**`（未动）、`src/**`、生产库（零写）

## 一、四页签落地（DS-AR-066 §八 D-1~D-4 前端）

| 页签 | 消费端点 | 落地要点 | 红线遵守 |
|---|---|---|---|
| 大盘研判 | `/api/market/breadth` `/indices` `/judgement` | 指数卡 3 张实源（沪深300/中证500/中证1000，中证2000/北证50 无源留空位+caption）；市场宽度；量能；研判仅 stage/basis/risk | ✅ 禁 mock；judgement 三禁字段端点白名单排除 + 前端仅文案注释不渲染 |
| 盯盘 | `/api/watch` `/api/panorama` `/api/sim/trades` `/api/review` + `POST /api/trades` | 左今日选股（演示数据带徽标）+ 中 K线 ECharts + 个股研判（技术面条件命中）+ 右持仓成交盈亏 + 录入弹窗（confirm=true + 六步写） | ✅ 禁 score/rank 排序；禁方向/仓位/止损/目标；演示徽标；写走六步管道 |
| 回测 | `/api/backtest/*` 5 条 | 配置条+指标卡 6 张（白名单）；净值图带 **OOS 封存区间视觉分隔**；成交明细/未成交放弃/实盘反哺三子页；**参数优化替换为空态卡**「参数优化属研究结论，见验证引擎后台」 | ✅ 禁结论/参数优化；OOS 禁「验证通过」 |
| 数据 | `/api/data/*` 5 条 | 资产总览（白名单 7 列）；同步按钮（返回 Windows PowerShell 命令，可复制，不建跨机通道）；入库按钮（数据集下拉，**hq_cache 独立成项**）；执行留痕（仅操作区） | ✅ **禁 ETL 状态/质量台账**（Alert「已移出页面（裁定 §三）」） |

通用布局（§2.1）：顶栏 Logo + 4 页签导航 + 策略标签 + `UNVERIFIED` 标记；页脚 `本页排序与展示不构成买入依据；回测区间：2026-11-06 后为样本外封存区，数字仅供参考。`；演示徽标 `DEMO_TAG='演示数据'`；**ECharts 唯一**（AD-046）。
开发者模式（§2.6）：`Ctrl+Shift+D` 切换，关闭时仅 4 用户页签，开启后左侧追加 5 技术分区。

## 二、代码改动清单

| 文件 | 性质 | 说明 |
|---|---|---|
| `web/src/copy.ts` | 重写 | 4 主页签 + 开发者模式 + 全部页面文案（含 FOOTER_CAPTION/DEMO_TAG/OOS 封存文案） |
| `web/src/api.ts` | 扩展 | 新增 14 端点调用 + 类型定义（panorama/market×3/backtest×5/data×5/addTradeConfirm） |
| `web/src/App.tsx` | 重构 | 顶栏 + 四页签路由 + 开发者模式切换；删除 9 个旧用户页签 |
| `web/src/components/DashboardView.tsx` | 新增 | 大盘研判页 |
| `web/src/components/WatchView.tsx` | 新增 | 盯盘页 |
| `web/src/components/BacktestView.tsx` | 新增 | 回测页 |
| `web/src/components/DataView.tsx` | 新增 | 数据页 |
| `web/src/components/TradingChart.tsx` | 重写 | **lightweight-charts → ECharts**（AD-046 红线），TV 风格交互以 ECharts 保留 |
| LeftPanel/BottomPanel/RightDrawer | 删除 | 旧 FreqUI 遗留组件，新架构不引用 |
| `web/package.json` / `package-lock.json` | 修改 | 移除 `lightweight-charts@^5.3.0` |

## 三、回归自测

**构建**：`npm run build` → tsc 零错 + vite 1992 模块；移除 lightweight-charts 后重跑通过。

**红线验证（前端代码 grep）**：

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | ECharts 唯一（AD-046） | `lightweight-charts`/`ag-grid` 在 src/ 与 package.json 均 0 命中 | ✅ |
| 2 | judgement 三禁字段不渲染 | `position_advice`/`allow_action`/`forbid_action` 仅文案注释（标「端点排除」），无渲染代码 | ✅ |
| 3 | 选股禁 score/rank 排序 | `sort.*score`/`sort.*rank` 0 命中 | ✅ |
| 4 | 研判仅条件命中（无方向/仓位/止损/目标） | 「可低吸/持有观察/观望/逢高减仓/建议仓位」0 命中 | ✅ |
| 5 | 演示数据带徽标 | `DEMO_TAG='演示数据'`；盯盘页 selection_results 16 行带徽标 | ✅ |
| 6 | 页脚 caption + OOS 封存 | `本页排序与展示不构成买入依据；...2026-11-06 后为样本外封存区...`；`oosSeal` 文案 | ✅ |
| 7 | 唯一基线 web/src/，未改 demo | web/demo 零改动 | ✅ |
| 8 | 前端不重复实现 K线判据 | 研判消费后端 `/api/panorama` 的 `basis`，前端零现算 | ✅ |

**浏览器实测（截图 6 张，`data/dsdev028/`）**：01 大盘研判 / 02 盯盘 / 03 回测 / 04 数据 / 05 开发者模式切换 / 06 开发者页。全程 pageerror/console.error **0**。四页签全部可切换无白屏（验收 #1 ✅）。

## 四、三必答

- **数据口径**：零清洗/填充改动。生产库零写（写入仅走 `POST /api/trades` 六步落模拟库）；同步/入库按钮仅返回命令/触发后端，不直写。
- **指标来源**：零指标计算改动，未动 indicators/ 与判据权重。研判消费后端 `/api/panorama` 的 `basis`（后端统一计算），前端零现算；技术面判据按 §四.3 写死后端，前端不重复实现。
- **未成交/未执行**：截图全程只读 GET；录入弹窗未提交（confirm=true 需显式勾选）；无新信号无成交假设。

## 五、遗留/风险（报 PM 裁定）

1. **截图 6 张 vs 派单 ≥9 张**：盯盘 K线区需选中标的（panorama 事件族表未建、basis 空态）、回测净值图待 `backtest_equity` 表建、数据页入库状态条待触发——3 类子状态属功能就位待数据填充，非骨架缺失。如实登记，后端表建后补截。
2. **TradingChart 迁回 ECharts**：原续令① 引入 lightweight-charts 违反 AD-046，本轮重写为 ECharts + 移除依赖，TV 风格交互以 ECharts 保留。
3. **盯盘全景数据空态**：`/api/panorama` 事件族表无数据，研判 basis 为空——端点已消费，数据待建表（归数据工程单）。
4. **回测净值图暂无数据**：`backtest_equity` 表未建（DS-DEV-027 遗留第 1 项），净值图框架就位。
5. **开发者模式 5 页面为存根**：沿用续令① 简化存根；本单范围为四页签。

## 六、边界自查

不改后端 ✅ / 不写生产库 ✅ / 不引入新图表库（AD-046，已移除 lightweight-charts）✅ / 不改 demo ✅ / 不碰 gate/OOS/因子准入 ✅ / 不输出 score/rank/方向/指令/IC/门槛/参数优化 ✅ / 不造数 ✅ / 不新建指标 ✅ / 未 git add/commit/push ✅ / 含代码改动 → 待 PM 派 R11 ✅

## 七、产出

本交付件；`web/src/App.tsx` 重构 + 4 新 View + TradingChart 迁回 ECharts + copy.ts/api.ts 重写 + package.json 移除 lightweight-charts；`npm run build` 通过；截图 `data/dsdev028/`（6 张）。

*开发 · 2026-11-29 · DEV-028 · DS-DEV-028 · 四页签落地 build 过+红线全过+浏览器实测 0 控制台错误 · 移除 lightweight-charts 迁回 ECharts · 生产库零写零改后端 · 待 PM 受理+派 R11*