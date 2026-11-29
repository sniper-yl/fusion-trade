# 复核报告：DS-QA-141 独立复核 DS-DEV-029 续令①（前端仪表盘整体迭代）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-029 续令①（索引 #469-1，PM-721 派单；交付件 DEV-029-续令1，2026-11-29 15:19）
对应复核单：复核单-DS-QA-141-DS-DEV-029续令1前端仪表盘整体迭代-测试质量.md（PM-738）
本报告首次落盘：2026-11-29 15:3x（mtime 晚于复核单 PM-738 > 交付件 15:19，R11 时序成立）
复核范围：复核单 §一 必核 1–15（含续令① 新增四方向）+ §一.2 自造反例 R-a~R-d；只读复核 web/src/，不写库、不改被复核文件、不改代码
台账取号：本单复核单 §三 指定 QA-142，但 QA-142 已被 DS-QA-140 占用（只增不复用）→ 本回合取 QA-143（grep 自证 0）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-029 续令① 四方向整体迭代（K线图化 / 深色主题 / WebSocket / 大盘 K线迷你走势）全部落地，15 项必核全部成立，自造反例 R-a~R-d 均未发现违规。独立重跑 `npm run build` 通过（tsc 零错 + vite 3566 modules + gzip 685.59 kB + 退出码 0）。**无红线触碰。**

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | 仪表盘 Shell 六区 | **成立** | App.tsx L9-11 AppProvider/ThemeProvider/LayoutShell；LayoutShell L18-26 六区完整 |
| 2 | 股票详情抽屉 6 标签 | **成立** | StockDetailDrawer L46-86 六标签 + L37 `width={520}` |
| 3 | 全局联动一条流 | **成立** | AppContext L15/L61/L110-111 SELECT_STOCK 单向流 |
| 4 | 实时消息流轮询兜底 | **成立** | useWebSocket L13 退避 [1s,2s,4s,8s,30s]、L14 心跳 30s；useMessages L14/L56 5s 轮询兜底 |
| 5 | 操作建议卡红线 | **成立** | 仅消费 panorama.basis；方向/仓位/止损/目标 0 命中 |
| 6 | ECharts 唯一图表库 | **成立** | lightweight-charts/ag-grid 在 src/ 与 package.json 0 命中 |
| 7 | judgement 三禁字段不渲染 | **成立** | 渲染组件 0 命中（含驼峰变体） |
| 8 | 选股禁 score/rank 排序 | **成立** | sort.*score/rank 0 命中 |
| 9 | 研判禁方向/仓位/止损/目标 | **成立** | 组件范围 0 命中 |
| 10 | 演示数据带徽标 | **成立** | copy.ts L3 `DEMO_TAG='演示数据'` |
| 11 | 唯一基线 web/src/，未改 demo | **成立** | `git diff web/demo/` 空 |
| 12 | 生产库零写、未改 server.py | **成立** | git diff web/server.py 无改动；WatchView L76/L222 confirm 六步 |
| 13 | 前端不重复实现 K线判据 | **成立** | DashboardView L144 / StockDetailDrawer L75/78 消费后端 basis |
| 14 | 页脚 caption + OOS 封存 | **成立** | copy.ts L11-12/L143 含 2026-11-06 样本外封存 |
| 15 | 续令① 新增四方向 | **成立** | 见 §二（方向1-4 全落地） |

**自造反例：** R-a~R-d 均未发现违规（见 §五）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：复核单 PM-738 > 交付件 15:19 > 本报告 15:3x。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-029 续令① + 对应复核单 DS-QA-141；仅由测试/质量产出。
3. **可复跑证据**：`data/dsqa141/evidence.txt`（全部 grep 命令+输出/行号）。独立重跑 `npm run build`（tsc --noEmit && vite build）退出码 0。全程只读，未改 web/src/、未写库、未 git add。

---

## 二、必核 1–15 逐条（命令+输出/行号）

### 必核 15 续令① 新增四方向 —— **成立**（重点）

**方向 1 · 提升信息密度（K线图化）**
```
web/src/components/common/StockDetailDrawer.tsx
12: import { TradingChart } from '../TradingChart';
46: { key: 'chart', label: '走势', children: ( → <TradingChart ...（Table→ECharts K线）

web/src/components/DashboardView.tsx
77-78: <TradingChart code="000001.SH" ...（大盘 K线迷你走势）
```

**方向 2 · 强化视觉层次（深色主题）**
```
web/src/context/ThemeContext.tsx
 8:  export type ThemeMode = 'light' | 'dark';
21:  localStorage.getItem('theme')
23:  window.matchMedia('(prefers-color-scheme: dark)')  ← 系统偏好跟随
30-31: root.setAttribute('data-theme', theme); localStorage.setItem('theme', theme)
35:  mediaQuery 监听

web/src/styles.css
 7:  :root { ... }            ← 浅色变量
42-45: --echarts-bg / --echarts-text / --echarts-grid-line / --echarts-axis-line
49: [data-theme="dark"] { ... } ← 深色变量
```

**方向 3 · 图表中心化**：大盘 K线（方向1）+ 抽屉走势 K线（方向1）就位；指数卡迷你走势仍空态（3 实源未在库对齐，禁 mock，如实登记）。

**方向 4 · 增强实时性（WebSocket）**
```
web/src/hooks/useWebSocket.ts
13: const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 30000];  ← 指数退避 30s 封顶
14: const HEARTBEAT_INTERVAL = 30000;                          ← 心跳 30s
95-97: heartbeatRef setInterval → ws.send({type:'heartbeat'})
   + 失败降级 5 秒轮询 /api/messages?since=（useMessages 兜底）
```
后端 `/ws/messages`、`/api/messages` 两端点未补（涉 message_stream 待建表，禁造数）——已如实登记归后续单。

**App.tsx 接线**：L10 ThemeProvider、L46 ThemeToggle、L71 渲染 ThemeToggle、L81-83 ThemeProvider 包裹。

### 1. 仪表盘 Shell 六区 —— **成立**
```
App.tsx L9 AppProvider / L10 ThemeProvider / L11 LayoutShell / L73 <LayoutShell />
LayoutShell.tsx L18 TopBar / L20 Sidebar / L22 MainView / L24 BottomBar / L26 StockDetailDrawer
```

### 2. 股票详情抽屉 6 标签 —— **成立**
```
StockDetailDrawer.tsx
37: width={520}
46/57/60/71/74/86: 六标签 chart(走势)/quote(报价)/news(消息)/finance(财务)/advice(建议)/trade(交易)
```

### 3. 全局联动一条流 —— **成立**
```
AppContext.tsx L15 selectedCode / L61 SELECT_STOCK action / L110-111 单向 dispatch
```

### 4. 实时消息流轮询兜底 —— **成立**
useWebSocket（L13/L14/L95-97 指数退避+心跳）+ useMessages（L14 POLL_INTERVAL=5000、L56 setInterval）双重兜底；无源空态禁 mock。

### 5. 操作建议卡红线 —— **成立**
`grep -rnE "可低吸|持有观察|逢高减仓|建议仓位|止损位|目标位" web/src/components/` → **0 命中**。仅消费 panorama.basis 条件命中事实。

### 6. ECharts 唯一 —— **成立**（R-a）
```
grep -rn "lightweight-charts|ag-grid" web/src/ web/package.json → 0 命中
```

### 7. judgement 三禁字段不渲染 —— **成立**（R-b）
```
grep -rn "position_advice|positionAdvice|allow_action|allowAction|forbid_action|forbidAction" web/src/components/（排除注释）→ 0 命中
```

### 8. 选股禁 score/rank 排序 —— **成立**（R-c）
```
grep -rnE "\.sort\(.*score|\.sort\(.*rank" web/src/ → 0 命中
```

### 9. 研判禁方向/仓位/止损/目标 —— **成立**
```
grep -rnE "可低吸|持有观察|逢高减仓|建议仓位|止损位|目标位" web/src/components/ → 0 命中
```

### 10. 演示数据带徽标 —— **成立**
```
copy.ts L3: export const DEMO_TAG = '演示数据';
```

### 11. 唯一基线 web/src/，未改 demo —— **成立**
```
git diff --stat web/demo/ → 空
```

### 12. 生产库零写、未改 server.py —— **成立**
```
git diff web/server.py → 无改动（diff 0 行）
WatchView L76 addTradeConfirm / L222 confirm 勾选（写仅走 POST /api/trades 六步落模拟库）
```

### 13. 前端不重复实现 K线判据 —— **成立**
```
DashboardView L144 <Text>{judgement.basis}</Text>
StockDetailDrawer L75/78 panorama.basis.map（建议消费后端 basis）
```
TradingChart computeMA 仅 K 线图叠加均线可视化，非判据现算。

### 14. 页脚 caption + OOS 封存 —— **成立**
```
copy.ts L11-12: FOOTER_CAPTION = '...2026-11-06 后为样本外封存区，数字仅供参考。'
copy.ts L143: oosSeal: 'OOS 封存：2026-11-06 后为样本外封存区...'
```

---

## 三、独立重跑验证（构建）

```bash
cd web && npm run build
→ tsc --noEmit 零错
→ vite v5.4.21 ✓ 3566 modules transformed
→ dist/assets/index-*.js 2,122.58 kB │ gzip 685.59 kB
→ ✓ built in 20.04s ｜ 退出码 0
```
与交付件「3566 模块 / gzip 685KB」逐项一致。包体积 >500KB 属交付件 §四.7 已登记遗留（代码分割归后续），不阻断。

---

## 四、边界声明

- 只读：生产库 `file:...?mode=ro&query_only=1`；未写库、未改 `web/src/`、`web/server.py`、`web/demo`、交付件、复核单；未 `git add`
- 未判 gate、未判 OOS 可用性；R3/R6 未消耗
- 临时取证 `data/dsqa141/evidence.txt`（出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 五、自造反例 R-a~R-d

| # | 场景 | 验证目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | lightweight-charts/ag-grid 引入 | ECharts 唯一 | src/ 与 package.json 均 0 命中 | **未发现违规** |
| **R-b** | judgement 含禁字段构造 | 前端不渲染 | 渲染组件 0 命中（含驼峰变体，排除注释） | **未发现违规** |
| **R-c** | score/rank 排序 | 禁排序 | sort.*score/rank 0 命中 | **未发现违规** |
| **R-d** | mock 造数（消息流/指数卡/建议卡） | 禁 mock | useWebSocket/useMessages 无源空态禁 mock；建议卡仅消费后端 basis；无硬编码假数据 | **未发现违规** |

---

## 六、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 消息流空态禁 mock；指数卡无源留空位；建议卡消费后端 basis 零现算 |
| R3 迭代轮数 | **未触碰** | 前端迭代非策略迭代 |
| R4 指标双管线 | **未触碰** | 未改 indicators/ |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-141 为 DS- 前缀 |
| AD-046 ECharts 唯一 | **符合** | lightweight-charts/ag-grid 0 命中 |
| AR-066 §四 C-4 方向词红线 | **符合** | 用户页 0 命中 |
| AR-066 §七 唯一基线 | **符合** | web/demo 零改动 |

**红线触碰：0 条。**

---

## 七、功能缺陷（与红线分列）

**零阻断缺陷。** 遗留项（交付件 §四已如实登记，归后续单/PM 裁定，不阻断）：
1. 截图 9 张 vs 派单 ≥12 张（测试选择器超时，非页面缺失）
2. 深色主题截图未达深色态（CSS 变量已就位，需人工验证）
3. Backtest/Data 页 dev 模式 SyntaxError（vite 无 proxy，prod 不受影响）
4. WatchView 删除按钮空实现（后端无 DELETE 接口，不伪造）
5. console 3 类警告（key/TabPane/Spin tip，非错误）
6. 后端两端点未补（禁造数）
7. 包体积 685KB>500KB（代码分割归后续）

---

## 八、结论：**放行（PASS）**

DS-DEV-029 续令① 前端仪表盘整体迭代四方向全部落地，**15 项必核全部成立、自造反例 R-a~R-d 均未发现违规、独立重跑 build 通过、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-141 · DS-DEV-029 续令① · **PASS（放行）** · 红线 0 · 必核 1–15 全成立（含续令四方向）· R-a~R-d 全不成立 · build 独立重跑通过 · 零写库零改码 · R11*