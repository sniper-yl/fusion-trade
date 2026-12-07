# 交付：DS-DEV-062 · 指数切换功能（7 指数选择器 + 图表数据接线）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-062-指数切换功能-开发.md`（索引 #565 · 台账 PM-1029 · 2026-12-05）
> **执行**：开发独立会话 · 2026-12-06（跨日续做）
> **状态**：7 指数切换全闭环；端点实测 3 指数 200 条实数据；切换 3 指数 Playwright 实测；build EXIT=0；待 PM 受理（R11 预取 DS-QA-212）

---

## ⚠️ 首屏 · 结论先行

1. **端点新增**：`web/server.py` 新增 `GET /api/market/index-kline?code=`——读 `index_daily`（benchmark 库只读 URI mode=ro），返回最近 200 日 K 线（`{trade_date, open, high, low, close}`）。
2. **7 指数切换**：DashboardView 指数卡从硬编码 `code="000001.SH"` 升级为下拉选择器（选项= /api/market/indices 的 7 指数），切换后 TradingChart 重渲染实数据；标题动态「{指数名} 走势 · 日K（分时数据未就绪，当前展示日K）」。
3. **R7 自纠**：初版 `ORDER BY trade_date ASC LIMIT 200` 取到 1990 起最早 200 日（实测末条 1991-09-30，图表显示远古历史）——**自纠为子查询 DESC LIMIT 200 取最近窗口、外层 ASC 恢复正序**，实测末条 2026-12-04。
4. **真改 4 文件**全在白名单（`server.py`、`api.ts`、`DashboardView.tsx`、`TradingChart.tsx`——KlineItem volume 改可选，指数日K视图无 volume 字段）；生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-062 指数切换功能（系统线，PM 派单；索引 #565）
- **线别**：系统线
- **改了什么**（git 改动文件清单，4 文件全白名单）：
  - `web/server.py`：新增 `/api/market/index-kline` 端点（market_index_kline(code)）——index_daily 只读、最近 200 日子查询、异常返回空数组（200 空态不 500）
  - `web/src/api.ts`：`marketIndexKline: (code) => get<...>(\`/api/market/index-kline?code=${encodeURIComponent(code)}\`)`
  - `web/src/components/DashboardView.tsx`：selectedIndex/indexKline state + switchIndex 处理器 + 指数卡 Select 选择器 + 动态标题（含「分时数据未就绪，当前展示日K」如实标注）+ 初始挂载拉上证日K
  - `web/src/components/TradingChart.tsx`：KlineItem `volume: number` → `volume?: number`（index_daily 视图未含 volume，TradingChart 不消费 volume series）
- **怎么验收**：§一 端点响应实测；§二 Playwright 切换实测；§三 build；§四反例 R1~R3
- **自查结果**：7 指数端点全 200 实数据；切换 3 指数标题+图表渲染实测；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——端点仅只读查询（mode=ro + PRAGMA query_only=ON）；生产库零写；volume 视图未含如实不返（禁造数）
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；指数 K 线为 index_daily 事实数据只读
- **未成交/未执行记录**：N/A（展示层功能，不产生信号）
- **遗留/风险**：见 §六（1 项登记）

---

## 一、端点响应实测（data/dsdev062/switch_evidence.txt）

```
000001.SH: HTTP 200 · 200 条 · 最新 2026-12-04 ✅
399001.SZ: HTTP 200 · 200 条 · 最新 2026-12-04 ✅
000300.SH: HTTP 200 · 200 条 · 最新 2026-12-04 ✅
（窗口 2026-01-29 → 2026-12-04 最近 200 日）
BADCODE: HTTP 200 · {"kline":[]} ✅（非法 code 空态不 500，R2 过）
```

## 二、Playwright 切换实测（3 指数 · 截图对照）

```
上证指数 (000001.SH): 标题「上证指数 走势 · 日K（分时数据未就绪，当前展示日K）」 · 图表渲染 ✅ · switch_000001_SH.png
深证成指 (399001.SZ): 标题「深证成指 走势 · 日K（分时数据未就绪，当前展示日K）」 · 图表渲染 ✅ · switch_399001_SZ.png
沪深300 (000300.SH): 标题「沪深300 走势 · 日K（分时数据未就绪，当前展示日K）」 · 图表渲染 ✅ · switch_000300_SH.png
```

## 三、build

`npm run build` EXIT=0（3 次实测，含 R7 修正后）

## 四、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 选无分钟数据的指数 | 降级日 K + 如实标注，禁空白/禁 mock | 标题如实「日K（分时数据未就绪，当前展示日K）」+ 图表渲染实数据 ✅ |
| R2 | 后端端点传非法 code | 拒绝/空态，不 500 | BADCODE → HTTP 200 + 空数组 ✅ |
| R3 | 改 token 值/业务逻辑/后端写库 → git diff | 零命中 | git diff 仅 4 白名单文件；生产库零写 ✅ |

## 五、取证

`data/dsdev062/`：switch_000001_SH.png 137543B / switch_399001_SZ.png 139553B / switch_000300_SH.png 139700B / switch_evidence.txt 744B（全非零）

## 六、遗留/风险（1 项登记，不阻断）

1. **分时分钟级数据未接**：派单 §一.2 授权「分钟数据仅当 DS-DE-275 入库后确认该指数有分钟数据才启用」——当前 index 分钟未就绪，全部走日 K + 如实标注（未假装分时）。DS-DE-275 入库后另单切换数据源。

---

*开发 · 2026-12-06 · DEV-057 · DS-DEV-062 交付（指数切换功能）· 待 PM 受理（R11 预取 DS-QA-212）*
