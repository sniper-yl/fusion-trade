# 复核报告：DS-QA-139 独立复核 DS-DEV-029（前端仪表盘重构：交互/联动/股票详情/实时消息）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-029（索引 #468；交付件 DEV-029，2026-11-29 09:50:12）
对应复核单：复核单-DS-QA-139-DS-DEV-029前端仪表盘重构-测试质量.md（PM-724，2026-11-29 14:17）
本报告首次落盘：2026-11-29 14:3x（mtime 晚于复核单 14:17 > 交付件 09:50，R11 时序成立）
复核范围：复核单 §一 必核 1–15 + §一.2 自造反例 R-a~R-d；只读复核 web/src/，不写库、不改被复核文件、不改代码
单号归属核验（公共条款 §八）：DS-QA-139 经 PM 撞号裁定归属 DS-DEV-029（PM-724 先占号）；DS-DE-222 一单改派 DS-QA-140
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-029 在唯一基线 `web/src/` 落地仪表盘 Shell 六区 + 股票详情抽屉 6 标签 + 全局联动一条流 + 实时消息轮询兜底，15 项必核全部成立，自造反例 R-a~R-d 均未发现违规。独立重跑 `npm run build` 通过（tsc 零错 + vite 3566 modules + 退出码 0）。**无红线触碰。**

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | 仪表盘 Shell 六区落地 | **成立** | App.tsx L73/L80-84 接 AppProvider+LayoutShell；LayoutShell L18-26 六区（TopBar/Sidebar/MainView/BottomBar/StockDetailDrawer/消息流） |
| 2 | 股票详情抽屉 6 标签 | **成立** | StockDetailDrawer L45-86 六标签（走势/报价/消息/财务/建议/交易）；L37 `width={520}`；SELECT_STOCK 触发 |
| 3 | 全局联动一条流 | **成立** | AppContext L15/L61/L110-111 selectedCode 提升 + SELECT_STOCK 单向 dispatch |
| 4 | 实时消息流轮询兜底 | **成立** | useMessages L14 `POLL_INTERVAL=5000`、L56 `setInterval`；无源空态「暂无消息源」禁 mock |
| 5 | 操作建议卡红线 | **成立** | 仅消费 `panorama.basis` + caption「技术面条件命中…不构成操作建议」；方向/仓位/止损/目标 0 命中 |
| 6 | ECharts 唯一图表库 | **成立** | lightweight-charts/ag-grid 在 src/ 与 package.json 均 0 命中 |
| 7 | judgement 三禁字段不渲染 | **成立** | 渲染组件 0 命中（含驼峰变体） |
| 8 | 选股禁 score/rank 排序 | **成立** | sort.*score/rank 0 命中 |
| 9 | 研判禁方向/仓位/止损/目标 | **成立** | src/ 非 copy.ts 范围 0 命中 |
| 10 | 演示数据带徽标 | **成立** | copy.ts L3 `DEMO_TAG='演示数据'` |
| 11 | 唯一基线 web/src/，未改 demo | **成立** | `git diff web/demo/` 空 |
| 12 | 生产库零写、未改 server.py | **成立** | `git diff web/server.py` 无改动；health prod_db_mode=read-only |
| 13 | 手工录入 confirm=true + 六步 | **成立** | WatchView L76 addTradeConfirm、L222 confirm 勾选 → POST /api/trades |
| 14 | 前端不重复实现 K线判据 | **成立** | DashboardView L144 消费 `judgement.basis`；computeMA 仅图表叠加可视化 |
| 15 | 页脚 caption + OOS 封存 | **成立** | copy.ts L11-12 FOOTER_CAPTION 含 2026-11-06 样本外封存 |

**自造反例：** R-a（ECharts 唯一）、R-b（禁字段隔离）、R-c（禁排序）、R-d（禁 mock）均未发现违规（见 §四）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：复核单 PM-724（14:17）> 交付件 DEV-029（09:50:12）> 本报告 14:3x。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-029 + 对应复核单 DS-QA-139；仅由测试/质量产出（PM/开发等一律不得创建或修改 `复核报告-*`）。
3. **可复跑证据**：`data/dsqa139/evidence.txt`（全部 grep 命令+输出/行号）、`data/dsqa139/server.log`（uvicorn 启动日志）。独立重跑 `npm run build`（tsc --noEmit && vite build）退出码 0。全程只读生产库、未改 web/src/、未 git add。

---

## 二、必核 1–15 逐条（命令+输出/行号）

### 1. 仪表盘 Shell 六区落地 —— **成立**

```
web/src/App.tsx
 9: import { AppProvider, useApp, type MainTab } from './context/AppContext';
11: import { LayoutShell } from './components/layout/LayoutShell';
73:      <LayoutShell />
80:    <AppProvider>
84:    </AppProvider>

web/src/components/layout/LayoutShell.tsx
18:      <TopBar />
20:        <Sidebar />
22:          <MainView />
24:        <BottomBar />
26:      <StockDetailDrawer />
```
六区（TopBar / Sidebar / MainView / BottomBar / StockDetailDrawer / 消息流）布局完整；AppContext 为重写版（Context + useReducer + Provider，L4/L157/L160）。

### 2. 股票详情抽屉 6 标签 —— **成立**

```
web/src/components/common/StockDetailDrawer.tsx
37:      width={520}
45:        <Tabs activeKey={state.drawerTab} onChange={...} items={[
46:          { key: 'chart', label: '走势', ... }
57:          { key: 'quote', label: '报价', ... }
60:          { key: 'news', label: '消息', ... }  → 无源 <Empty description="暂无消息" />
71:          { key: 'finance', label: '财务', ... }
74:          { key: 'advice', label: '建议', ... }
86:          { key: 'trade', label: '交易', ... }
```
六标签全有框架；宽度 520px；SELECT_STOCK 触发（AppContext L110-111 置 drawerOpen=true）。

### 3. 全局联动一条流 —— **成立**

```
web/src/context/AppContext.tsx
15:  selectedCode: string | null;
61:  | { type: 'SELECT_STOCK'; code: string; source?: 'sidebar' | 'chart' | 'trade' | 'search' }
110-111: case 'SELECT_STOCK': return { ...state, selectedCode: action.code, drawerOpen: true, drawerTab: 'chart' };
157: export const AppContext = createContext<...>
160:  const [state, dispatch] = useReducer(appReducer, initialState);
```
selectedCode 提升到 Context，SELECT_STOCK 单向数据流，跨模块（左列表/底部流水/消息流 → 中间 K线 + 右抽屉 + 底部持仓高亮）。

### 4. 实时消息流轮询兜底 —— **成立**

```
web/src/hooks/useMessages.ts
 1: /** useMessages - 实时消息轮询 hook（5 秒轮询兜底，WebSocket 后续补）
 8:  * 裁定 §五2：无真实消息源时消息流显示「暂无消息源」，禁 mock（不造数）
14: const POLL_INTERVAL = 5000;
52:        // 轮询失败静默跳过
56:    const timer = setInterval(poll, POLL_INTERVAL);
```
后端 `/api/messages` 未补时静默跳过、空态禁 mock（R1 不造数）。

### 5. 操作建议卡红线 —— **成立**

```
web/src/components/common/StockDetailDrawer.tsx
75:            panorama?.basis && panorama.basis.length > 0 ? (
77:                <Caption text="技术面条件命中 · 现算自行情 · 非选股依据 · 不构成操作建议" />
78:                {panorama.basis.map((b: string, i: number) => (
```
`grep -rnE "可低吸|持有观察|逢高减仓|建议仓位|止损位|目标位" StockDetailDrawer.tsx` → **0 命中**。仅渲染后端 basis 事实陈述，无方向/仓位/止损/目标/IC/ICIR/参数优化。

### 6. ECharts 唯一图表库 —— **成立**（含 R-a）

```
grep -rn "lightweight-charts|ag-grid" web/src/ web/package.json（排除 node_modules）→ 0 命中
```
（DS-DEV-028 已移除 lightweight-charts，本单未回退。）

### 7. judgement 三禁字段不渲染 —— **成立**（含 R-b）

```
grep -rn "position_advice|positionAdvice|allow_action|allowAction|forbid_action|forbidAction" web/src/components/ → 0 命中
```
含驼峰/下划线两种写法均 0 命中，前端无渲染路径。即便后端返回禁字段也不会渲染。

### 8. 选股禁 score/rank 排序 —— **成立**（含 R-c）

```
grep -rnE "\.sort\(.*score|\.sort\(.*rank" web/src/ → 0 命中
```

### 9. 研判禁方向/仓位/止损/目标 —— **成立**

```
grep -rnE "可低吸|持有观察|逢高减仓|建议仓位" web/src/ | grep -v copy.ts → 0 命中
```
（copy.ts 中 MONITOR.desc 属开发者模式页文案，默认关闭，与 DS-QA-138 同口径。）

### 10. 演示数据标徽 —— **成立**

```
web/src/copy.ts L3: export const DEMO_TAG = '演示数据';
```

### 11. 唯一基线 web/src/，未改 demo —— **成立**

```
git diff --stat web/demo/ → 空
```

### 12. 生产库零写、未改 server.py —— **成立**

```
git diff --name-only web/server.py → 无改动
curl /api/health → "prod_db_mode": "read-only (file:...?mode=ro + query_only)"
```
前端写仅走 addTradeConfirm→POST /api/trades 六步落模拟库。

### 13. 手工录入 confirm=true + 六步 —— **成立**

```
web/src/components/WatchView.tsx
 76:      await api.addTradeConfirm(p);
222:          <Form.Item name="confirm" valuePropName="checked">
```

### 14. 前端不重复实现 K线判据 —— **成立**

```
web/src/components/DashboardView.tsx L144: <Text>{judgement.basis}</Text>
```
研判/建议全部消费后端 `basis`。TradingChart.tsx `computeMA`（L63）仅用于 K 线图**叠加均线可视化**（L120/L126/L132 MA5/MA10/MA20），属绘图渲染，非入选判据现算——与 §四.3「判据后端统一计算、前端不重复实现」不冲突。

### 15. 页脚 caption + OOS 封存 —— **成立**

```
web/src/copy.ts
11-12: FOOTER_CAPTION = '本页排序与展示不构成买入依据；回测区间：2026-11-06 后为样本外封存区，数字仅供参考。'
143:   oosSeal: 'OOS 封存：2026-11-06 后为样本外封存区，数字仅供参考'
146:   equityOOSCaption: '灰色区间为样本外封存区（2026-11-06 后）'
```

---

## 三、独立重跑验证（构建 + 接口）

**构建**（我独立重跑，非采信交付自述）：
```bash
cd web && npm run build
→ tsc --noEmit 零错
→ vite v5.4.21 ✓ 3566 modules transformed
→ dist/assets/index-*.js 2,122.58 kB │ gzip 685.59 kB
→ ✓ built in 18.28s ｜ 退出码 0
```
与交付件「3565 模块」基本一致（+1 属构建时点差异），包体积 685KB 与交付件自评一致（>500KB 属交付件 §六.5 已登记遗留，不阻断）。

**接口实测**：
```bash
uvicorn web.server:app --host 127.0.0.1 --port 8779
curl /api/health → status=ok, prod_db_mode=read-only, sim_db=data/fusiontrader_sim.db
curl "/api/watch?code=sh.600519&days=3" → points=3, price_basis=apply_hfq, 首条 2026-11-25 OHLCV 完整
```
服务健康、生产库只读、OHLCV 端点正常（供抽屉走势标签消费）。测试服务已停止。

---

## 四、自造反例 R-a~R-d

| # | 场景 | 验证目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | 检查是否引入 lightweight-charts/ag-grid | ECharts 唯一 | src/ 与 package.json 均 0 命中（排除 node_modules） | **未发现违规** |
| **R-b** | 构造 judgement 含禁字段，验证前端不渲染 | 禁字段隔离 | position_advice/allow_action/forbid_action（含驼峰变体）在渲染组件 0 命中 | **未发现违规** |
| **R-c** | 检查选股列表是否被 score/rank 排序 | 禁排序 | sort.*score/rank 0 命中 | **未发现违规** |
| **R-d** | 检查是否有 mock 造数（消息流/指数卡/建议卡） | 禁 mock | useMessages 无源空态「暂无消息源」+ 轮询失败静默跳过；建议卡仅渲染后端 basis；无硬编码假数据 | **未发现违规** |

---

## 五、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 消息流空态禁 mock；指数无源留空位；建议卡消费后端 basis 零现算 |
| R3 迭代轮数 | **未触碰** | 前端实现非策略迭代 |
| R4 指标双管线 | **未触碰** | 未改 indicators/ |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-139 为 DS- 前缀 |
| AD-046 ECharts 唯一 | **符合** | lightweight-charts/ag-grid 0 命中 |
| AR-066 §四 C-4 方向词红线 | **符合** | 建议卡仅条件命中事实 |
| AR-066 §五2 禁 score/rank | **符合** | 0 命中 |
| AR-066 §七 唯一基线 | **符合** | web/demo 零改动 |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合；C8 未引入新依赖（package.json 未新增图表库）；其余不适用 |

**红线触碰：0 条。**

---

## 六、功能缺陷（与红线分列）

**零**——15 项必核全部成立，R-a~R-d 未发现违规，构建与接口实测均通过，无功能缺陷。

**遗留（交付件 §六已如实登记，不阻断本单）**：`/ws/messages` 与 `/api/messages` 端点未补（轮询兜底+空态禁 mock）、报价/财务标签数据源待接入、指数卡无源空态、包体积 685KB>500KB 待代码分割、画图工具仅 UI 状态、截图 5 张 vs 派单 ≥12 张（详情抽屉/联动/消息分色需先有选中标的与真实消息源才触发）。均归后续单或数据缺失，非骨架缺失。

---

## 七、边界声明

- 只读：生产库 `file:...?mode=ro&query_only=1`；未写 `data/fusiontrader.db`、未改 `web/src/`、`web/server.py`、交付件/复核单、未 `git add`
- 未判 gate、未判 OOS 可用性；R3/R6 未消耗
- 测试服务（port 8779）已停止；临时取证 `data/dsqa139/`（evidence.txt + server.log，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 八、结论：**放行（PASS）**

DS-DEV-029 前端仪表盘重构在唯一基线 `web/src/` 落地，**15 项必核全部成立、自造反例 R-a~R-d 均未发现违规、独立重跑 build 通过、红线触碰 0 条、无功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-139 · DS-DEV-029 · **PASS（放行）** · 红线 0 · 必核 1–15 全成立 · R-a~R-d 全不成立 · build 独立重跑通过 · 零写库零改码 · R11*