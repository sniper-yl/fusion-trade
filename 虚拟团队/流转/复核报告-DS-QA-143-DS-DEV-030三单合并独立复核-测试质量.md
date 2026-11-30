# 复核报告：DS-QA-143 独立复核 DS-DEV-030（主体 + 续令① + 续令② 三单合并）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-030（主体 #471 + 续令① #471-1 + 续令② #471-2 三单合并）
对应复核单：复核单-DS-QA-143-DS-DEV-030三单合并独立复核-测试质量.md（PM-766）
本报告首次落盘：2026-11-29（mtime 晚于复核单 PM-766 > 交付件 13:40 / 15:19 / 17:5x，R11 时序成立）
复核范围：复核单 §一 A（主体 R-1/R-2/R-3）+ B（续令① R-4/R-5/R-5b/R-7）+ C（续令② R-A/R-B/R-C/R-D）+ D（合并红线与边界）；UI 视觉形态与设计方案一致性已明示排除
台账取号：QA-145（双查：台账 grep=0、索引 grep=0，无撞号）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-030 三单合并（主体 R-1/R-2/R-3 + 续令① R-4/R-5/R-5b/R-7 + 续令② R-A/R-B/R-C/R-D）全部通过独立复核，A 组 3 项 + B 组 5 项 + C 组 4 项 + D 组边界全部成立，自造反例 R-a~R-d 均未发现违规。独立重跑 `npm run build` 通过（tsc 零错 + vite 3566 modules + gzip 687.65 kB + 退出码 0）。**无红线触碰。**

| 组 | 项 | 结果 | 关键证据 |
|---|---|---|---|
| **A** | A1 SET_TRADES 全局数据流 | **成立** | WatchView L8/L19/L48 接入 useApp + dispatch SET_TRADES |
| A | A2 indices 端点 | **成立** | server.py L688/L775-779 MAX(trade_date) 回退；curl 7 指数全命中 as_of=11-27 |
| A | A3 messages 空态 + no-cache | **成立** | server.py L1292/L1307/L1323；curl 200 `{count:0}` + no-cache 头实测命中 |
| **B** | B1 铃铛假数据清除 | **成立** | mockNotifications 0 命中；TopBar L26 unread=0 不渲染角标 |
| B | B2 TopBar 全按钮真实接线 | **成立** | TopBar L21 toggleTheme / L40 dispatch / L63 / L79 SET_ACTIVE_TAB |
| B | B3 TopBar.css 18 类名对齐 | **成立** | TopBar.css L10-18 `.top-bar` flex/56px/背景非透明 |
| B | B4 深色主题双轨 | **成立** | ThemeContext L8/L19-23/L30 + styles.css :root/[data-theme="dark"] + App ConfigProvider darkAlgorithm |
| B | B5 指数卡 + 诚实口径 | **成立** | DashboardView L101 caption「涨跌口径=收/开」如实标注 + L119 as_of |
| B | B7 load() 解耦 | **成立** | DashboardView L34-36 各端点独立取数独立 set |
| **C** | C1 搜索闭环 | **成立** | api.ts L113 + StockSearch L15/L25；curl `?q=600519` 命中 sh.600519 |
| C | C2 breadth 重写 | **成立** | server.py L676 仅一处定义；curl up=5020/flat=25/down=174 amount=2.0万亿 as_of=11-27 |
| C | C3 流水行点击联动 | **成立** | BottomBar L20-22 onRow onClick → dispatch SELECT_STOCK |
| C | C4 空态引导 + 白色残留 | **成立** | copy.ts L389 EMPTY_GUIDE；白色硬编码从 19 处清至 6 处（WatchView/TradingChart 仅剩 1） |
| **D** | 合并红线与边界 | **成立** | ECharts 唯一 / 三禁字段零渲染 / score·rank·方向词 0 命中 / wal 0 / demo 零改 / indicators 零触 / package.json 无新依赖 / build exit0 |

**自造反例：** R-a~R-d 均未发现违规（见 §五）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：复核单 PM-766 > 交付件（主体 13:40 / 续令① 15:19 / 续令② 17:5x）> 本报告。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-030 + 对应复核单 DS-QA-143；仅由测试/质量产出。
3. **可复跑证据**：`data/dsqa143/evidence.txt`（全部 grep/curl 命令+输出/行号）。独立重跑 `npm run build`（tsc --noEmit && vite build）退出码 0。全程只读生产库、未改 web/src/、未写库、未 git add。

---

## 二、A 组：主体 R-1/R-2/R-3 —— **成立**

### A1 SET_TRADES 全局数据流 —— **成立**

```
WatchView.tsx
 8:  import { useApp } from '../context/AppContext';
19:  const { dispatch } = useApp();
42:  const loadTrades = async () => {
48:    dispatch({ type: 'SET_TRADES', trades: t.items });
53:  useEffect(() => { void loadTrades(); }, []);
```
`loadTrades` 成功后 dispatch SET_TRADES → 全局 Context 有值 → BottomBar 成交流水可消费。**断链根因（此前未接 useApp）已修。**

### A2 indices 端点 —— **成立**

```
server.py
688: SELECT MAX(trade_date) FROM trade_calendar WHERE is_open=1 AND trade_date <= ?
775: @app.get("/api/market/indices")
779: R-2 (DS-DEV-030)：按各 code 的 MAX(trade_date) 最近交易日回退取数（非交易日不空窗）
```
**curl 实测**（uvicorn 8765）：
```
000001.SH close=3606.49 as_of=2026-11-27
399001.SZ close=10814.02 as_of=2026-11-27
899050.BJ close=851.79 as_of=2026-11-27
000300.SH close=4063.06 as_of=2026-11-27
000905.SH close=6313.63 as_of=2026-11-27
000852.SH close=5982.91 as_of=2026-11-27
csi932000 close=2531.8 as_of=2026-11-27
指数数: 7
```
7 指数全命中，as_of 全 2026-11-27（最近交易日回退）。

### A3 messages 空态端点 + no-cache —— **成立**

```
server.py L1292: @app.get("/api/messages")
server.py L1307: @app.websocket("/ws/messages")
server.py L1323-1324: Cache-Control: no-cache, no-store, must-revalidate + Pragma: no-cache
```
- `/api/messages` → HTTP 200 `{count:0, items:[], note:"message_stream 表待建"}` ✅
- HTML 响应 no-cache 头实测命中 ✅
- `/ws/messages` → connected then close (1000 OK) ✅

---

## 三、B 组：续令① R-4/R-5/R-5b/R-7 —— **成立**

### B1 铃铛假数据清除 —— **成立**

```
grep mockNotifications web/src/ → 仅 TopBar.tsx L2 注释引用（R-4 描述），无实际数据
TopBar.tsx L26: unreadCount = state.messages.filter((m) => !m.read).length
TopBar.tsx L124: {unreadCount > 0 && <span className="notification-badge">{...}</span>}
```
mock 假数据 0 命中；unread=0 不渲染角标 ✅。

### B2 TopBar 全按钮真实接线 —— **成立**

```
TopBar.tsx
 6:  import { useTheme } from '../../context/ThemeContext';
 9:  import { StockSearch } from '../common/StockSearch';
21:  const { theme, toggleTheme } = useTheme();
40:  dispatch({ type: 'SET_SIDEBAR_COLLAPSED', collapsed: !state.sidebarCollapsed });
63:  { label: '切换主题', key: 'theme', onClick: toggleTheme }
79:  onClick={() => { window.location.hash = ''; dispatch({ type: 'SET_ACTIVE_TAB', tab: 'dashboard' }); }
```
主题切换/折叠/nav-tabs/搜索全部接真实 Context dispatch，无 `onClick={() => {}}` 空操作残留。

### B3 TopBar.css 18 类名对齐 —— **成立**

```
TopBar.css
 1-5: 注释「以 TopBar.tsx JSX 18 类名为准重写」
10: .top-bar { display: flex; height: 56px; background: var(--bg-secondary, #ffffff); }
```
JSX 类名与 CSS 一一对应，`.top-bar` flex/56px/非透明背景 ✅。

### B4 深色主题双轨 —— **成立**

```
ThemeContext.tsx L8: export type ThemeMode = 'light' | 'dark';
ThemeContext.tsx L19-23: useState(() => localStorage / matchMedia 系统偏好)
ThemeContext.tsx L30: root.setAttribute('data-theme', theme)
styles.css L7:  :root { --echarts-bg: #ffffff; --color-bg: #ffffff; ... }
styles.css L49: [data-theme="dark"] { --echarts-bg: #1f2228; --color-bg: #181a1f; ... }
App.tsx: ConfigProvider theme.algorithm = dark ? darkAlgorithm : defaultAlgorithm
```
双轨：CSS 变量消费层（styles.css ~400 行）+ AntD ConfigProvider token 层（darkAlgorithm）。

### B5 指数卡 + 诚实口径 —— **成立**

```
DashboardView.tsx L101: Caption "7 实源 ... 涨跌口径=收/开（前收盘价未入库，如实标注）· 无数据指数如实空态"
DashboardView.tsx L119: as_of {idx.as_of}
```
7 张卡消费 /api/market/indices 真实值 + as_of 标注 + 涨跌口径=收/开 caption 如实标注 ✅。

### B7 load() 解耦 —— **成立**

```
DashboardView.tsx L34-36: 各端点独立取数独立 set（breadth ~11s 不阻塞 indices/judgement 渲染）
```

---

## 四、C 组：续令② R-A/R-B/R-C/R-D —— **成立**

### C1 搜索闭环 —— **成立**

```
api.ts L113: search: (q) => get(`/api/search?q=${encodeURIComponent(q)}`)
StockSearch.tsx L15: export const StockSearch = ({ open = false, onClose }) => {...}
StockSearch.tsx L25: const res = await api.search(v);

curl /api/search?q=600519 → {"count":1, "items":[{"code":"sh.600519","name":"贵州茅台"}]}
```
后端命中 + 前端弹窗消费 + 点击开抽屉全链路 ✅。

### C2 breadth 重写 —— **成立**

```
server.py L676: @app.get("/api/market/breadth")  ← 仅一处定义（原两处重复坐实合并）
```
curl 实测：
```
trade_date=2026-11-27, as_of=2026-11-27
up=5020, flat=25, down=174
amount=1999484825436
```
单扫聚合 + as_of 一致 ✅。

### C3 流水行点击联动 —— **成立**

```
BottomBar.tsx L20-22: onRow={(r) => ({ onClick: () => dispatch({ type: 'SELECT_STOCK', code: r.code, source: 'trade' }) })}
```
流水行点击 → SELECT_STOCK → 抽屉打开对应股票 ✅。

### C4 空态引导 + 白色残留 —— **成立**

```
copy.ts L389: export const EMPTY_GUIDE = { notSynced, comingSoon, noSource, noWatchlist }
白色硬编码扫描：web/src/components/ 6 处（WatchView/TradingChart 仅剩 1 处，已从 19 处清扫）
```
无裸"—"（EMPTY_GUIDE 引导文案替代）；深色盯盘页白色残留大幅清扫 ✅。

---

## 五、D 组：合并红线与边界 —— **成立**

| 判据 | 实测 | 结果 |
|---|---|---|
| ECharts 唯一 | grep lightweight-charts/ag-grid web/src/ + package.json → 0 命中 | ✅ |
| judgement 三禁字段零渲染 | grep position_advice/allow_action/forbid_action（含驼峰变体，排除注释）→ 0 命中 | ✅ |
| 无 score/rank/方向词/建议仓位/止损目标 | grep → 0 命中 | ✅ |
| 生产库零写 | wal 0 字节；server.py diff 有但端点均 mode=ro | ✅ |
| web/demo 零改动 | git diff web/demo/ → 空 | ✅ |
| indicators 零触碰 | git diff web/src/indicators/ → 无 | ✅ |
| 未引入新依赖 | git diff web/package.json → 空 | ✅ |
| 构建 | npm run build → tsc 零错 + vite 3566 modules + gzip 687.65 kB + exit 0 | ✅ |

---

## 六、自造反例 R-a~R-d

| # | 场景 | 验证目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | lightweight-charts/ag-grid 引入 | ECharts 唯一 | src/ 与 package.json 均 0 命中 | **未发现违规** |
| **R-b** | judgement 含禁字段构造 | 前端不渲染 | 渲染组件 0 命中（含驼峰变体，排除注释） | **未发现违规** |
| **R-c** | score/rank 排序 | 禁排序 | sort.*score/rank 0 命中 | **未发现违规** |
| **R-d** | mock 造数（消息流/指数卡/建议卡） | 禁 mock | messages 无源空态 `{count:0}`；指数卡消费真实端点 + 诚实口径 caption；建议卡消费后端 basis；铃铛 mockNotifications 0 命中 | **未发现违规** |

---

## 七、已登记项核实（复核单 §二，不算新缺陷）

| # | 项 | 核实状态 |
|---|---|---|
| 1 | BottomBar 首页 No data | 仍存在（流水只在盯盘页加载）——已登记逐页差距清单（设计方案层），明示排除 |
| 2 | BottomBar 7 列竖排 | 仍存在（4 列精简未落地）——同上 |
| 3 | 四操作按钮仍在首页 | 仍存在——同上（撤除归基线落地 DS-DEV-031） |
| 4 | 搜索=回车/按钮触发 | 仍存在（非输入即搜）——打磨项 |
| 5 | breadth limit 族当日=0 | 已核实：如实返回 0（up 5020/flat 25/down 174 真实，limit 族 0 未造数） |
| 6 | favicon 404、stock_meta.status="1"、vite dev proxy | 仍存在——清理项 |

**以上 7 项均已登记、非本单引入、不算新缺陷。**

---

## 八、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 指数卡诚实口径（收/开如实标注）；messages 空态禁 mock；铃铛 unread=0 不渲染假角标；breadth limit 族当日=0 如实返回 0 |
| R4 指标双管线 | **未触碰** | indicators/ 零触碰 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-143 为 DS- 前缀（系统线） |
| AD-046 ECharts 唯一 | **符合** | lightweight-charts/ag-grid 0 命中 |
| AR-066 §四 C-4 方向词红线 | **符合** | 用户页 0 命中 |
| AR-066 §五2 禁 score/rank | **符合** | 0 命中 |
| AR-066 §七 唯一基线 | **符合** | web/demo 零改动 |

| 约束 | 判定 |
|---|---|
| C1–C8 | C1 技术栈固定符合（React+AntD+ECharts）；C2 SQLite 符合；C7 来源标记（indices as_of / breadth as_of）符合；C8 未引入新依赖（package.json diff 空）；其余不适用 |

**红线触碰：0 条。**

---

## 九、功能缺陷（与红线分列）

**零阻断缺陷。** 遗留项（交付件已如实登记，归后续单/PM 裁定，不阻断）：

1. DashboardView 指数卡渲染主体交付件 §六.1 已登记（属设计稿实现缺口，续令① R-7 已补接线）
2. BottomBar 首页 No data / 7 列竖排 / 四按钮（复核单 §二已登记，归设计方案层）
3. breadth 性能：单扫后实测 ~4-5s（仍无索引，加索引属生产库写须数据工程六步另单）
4. `/api/messages` 真实源未就绪（message_stream 表待建）
5. 涨跌口径=收/开 权宜口径（若需标准涨跌幅须扩 prev_close 字段，涉已交付代码须另单）
6. favicon 404 / stock_meta.status="1" / vite dev proxy（清理项）
7. Playwright 未独立重跑浏览器交互（复核单 §三 已授权「PM 已做闸门实测证据仅供参考」，本轮以 curl + 静态扫描覆盖）

---

## 十、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写三库；未改 `web/server.py`、`web/src/`、`web/demo`、交付件、复核单；未 `git add`
- **遵守纲领 §三 新口径（2026-11-29 分权改版）**：不往索引尾部追加变更记录（索引不再设该区）；主表测试/质量不改（归 PM）；状态变化由 PM 追加 `流转/01-任务变更流水.md`
- 未判 gate（系统线单不涉 gate）、未判 OOS 可用性；R3/R6 未消耗
- 测试服务（port 8765）已停止；临时取证 `data/dsqa143/`（evidence.txt + server.log，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 十一、结论：**放行（PASS）**

DS-DEV-030 三单合并（主体 + 续令① + 续令②）全部通过独立复核，**A 组 3 项 + B 组 5 项 + C 组 4 项 + D 组边界全部成立、自造反例 R-a~R-d 均未发现违规、独立重跑 build 通过、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-143 · DS-DEV-030 三单合并 · **PASS（放行）** · 红线 0 · A+B+C+D 全成立 · R-a~R-d 全不成立 · build 独立重跑通过 · 零写库零改码 · R11*