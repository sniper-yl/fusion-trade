# 复核单 DS-QA-143 · DS-DEV-030 三单合并独立复核（主体+续令①+续令②）→ 测试/质量

| 项 | 值 |
|---|---|
| **单号** | **DS-QA-143**（兑现 PM-753/758 预留；三重核查：无复核报告/回合实际占用） |
| **复核对象** | **DS-DEV-030 三单合并**（#471 主体 + #471-1 续令① + #471-2 续令②），工作区未结案前端代码（web/server.py + web/src/ 16 文件改动） |
| **对应交付** | ① `交付-DS-DEV-030-前端数据流修复与端点数据可见性-开发.md`（主体）② `交付-DS-DEV-030-续令1-…-开发.md`（续令①）③ `交付-DS-DEV-030-续令2-…-开发.md`（续令②） |
| **派单方** | PM（系统线 · 兼产品） |
| **台账回合** | QA-145（QA-144 已被 DS-QA-142 占用） |
| **性质** | 前端+端点合并复核（含代码改动 → R11） |
| **时点** | 2026-12-03 前 |

---

## 一、复核范围（三单合并，覆盖全部已交付改动）

### A. 主体（R-1/R-2/R-3）

| # | 必核 | 判据 |
|---|---|---|
| A1 | SET_TRADES 全局数据流 | WatchView loadTrades 成功后 dispatch SET_TRADES；BottomBar 成交流水消费 state.trades 渲染 65 条真实数据（SIM 库） |
| A2 | indices 端点 | MAX(trade_date) 最近交易日回退 + 7 指数（000001.SH/399001.SZ/899050.BJ/000300.SH/000905.SH/000852.SH/csi932000）+ as_of=实际取数日 |
| A3 | messages 空态端点 + no-cache | `/api/messages` 表缺失返回 `{count:0}` 空态 200；HTML 响应带 `Cache-Control: no-cache`；`/ws/messages` 连接即关 |

### B. 续令①（R-4/R-5/R-5b/R-7）

| # | 必核 | 判据 |
|---|---|---|
| B1 | 铃铛假数据清除 | mockNotifications 全 src **0 命中**；写死 `{3}` 角标不存在；unread=0 不渲染 badge |
| B2 | TopBar 全按钮真实接线 | 主题切换接 ThemeContext、折叠接 dispatch、nav-tabs 接 SET_ACTIVE_TAB+active 态、搜索接 StockSearch 受控弹窗；无 `onClick={() => {}}` 空操作残留 |
| B3 | TopBar.css 18 类名对齐 | `.top-bar` display=flex/height=56px/背景非透明；类名与 JSX 一一对应；无 `.topbar` 旧类残留 |
| B4 | 深色主题双轨 | styles.css `[data-theme="dark"]` 变量消费层（body/卡片/表格/输入/弹层）+ App.tsx ConfigProvider darkAlgorithm；切换后 bodyBg 实际变化 |
| B5 | 指数卡 + 诚实口径 | 7 张卡消费 /api/market/indices 真实值 + as_of 标注 + 涨跌口径=收/开 caption 如实标注 |

### C. 续令②（R-A/R-B/R-C/R-D）

| # | 必核 | 判据 |
|---|---|---|
| C1 | 搜索闭环 | `/api/search?q=` 后端命中 + StockSearch 弹窗输入→结果→点击开抽屉全链路 |
| C2 | breadth 重写 | 无重复 `@app.get` 定义；单扫聚合（原 11.4s→~3s）；宽度/量能卡消费实值 + as_of 一致 |
| C3 | 流水行点击联动 | BottomBar `onRow` 点击 → SELECT_STOCK → 抽屉打开对应股票 |
| C4 | 空态引导 + 白色残留 | 无裸"—"（引导文案替代）；深色盯盘页内联硬编码白底 = 0 |

### D. 红线与边界（合并）

| 判据 |
|---|
| ECharts 唯一（lightweight-charts/ag-grid 0 命中）；judgement 三禁字段零渲染；无 score/rank/方向词/建议仓位/止损目标；生产库零写（wal 0 字节）；web/demo 零改；indicators 零触碰；未引入新依赖（package.json diff 仅既有依赖） |

---

## 二、已登记项（不算新缺陷，核实现状态即可）

| # | 项 | 处理 |
|---|---|---|
| 1 | BottomBar 首页 No data（流水只在盯盘页加载） | 已登记逐页差距清单（设计方案层修复） |
| 2 | BottomBar 7 列竖排（4 列精简未落地） | 同上 |
| 3 | 四操作按钮仍在首页 | 同上（撤除归基线落地） |
| 4 | 搜索=回车/按钮触发（非输入即搜） | 打磨项 |
| 5 | breadth limit 族当日=0 | 数据对齐待核（如实返回 0 未造数） |
| 6 | favicon 404、stock_meta.status="1"、vite dev proxy | 清理项 |
| 7 | **UI 视觉形态与设计方案（ui-prototype）的一致性不在本单范围**——用户将完善设计方案后另立复刻单 | 明示排除 |

---

## 三、复核方式（只读 + 独立重跑）

- 构建：`cd web && npm run build` 独立重跑（tsc 零错 + 产物生成）
- 接口：`uvicorn web.server:app --host 127.0.0.1` 独立起服 + curl 全端点实测
- 浏览器：Playwright 无头实测（首页/盯盘两页 + 深浅两态 + 搜索/联动交互）
- 静态：grep 红线项 / git diff 范围核对（仅 web/server.py + web/src/ + docs 不涉）
- 生产库：全程 mode=ro；零写
- **PM 已做闸门实测的证据**（/tmp 截图与本文引用）仅供参考，复核须独立重跑不采信

---

## 四、交付物

- `复核报告-DS-QA-143-DS-DEV-030三单合并独立复核-测试质量.md`（首屏三要素 + 三档总评）
- 台账回合 **QA-145**
- 取证 `data/dsqa143/`

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-29 · PM-766 · 派 DS-QA-143 三单合并独立复核 · 待真机一条（流水联动）由复核补验*
