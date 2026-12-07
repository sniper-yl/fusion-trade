# 交付：DS-DEV-067 · 回测基准叠加与月度收益热力图（事实口径）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-067-回测基准叠加与月度热力图-开发.md`（索引 #571 · 台账 PM-1043 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：实现全闭环（端点 3 指数实测+切换+空态如实+R1/R2/R3 过）；build EXIT=0；**双线/热力图渲染受 backtest_equity 0 行限制如实登记（§六）**；待 PM 受理（R11 预取 DS-QA-218）

---

## ⚠️ 首屏 · 结论先行

1. **基准端点**：`web/server.py` 新增 `GET /api/index-benchmark?code=`——读 index_benchmark（store_sys_benchmark.db 只读 mode=ro），返回 `{trade_date, close}` 全量日线；3 指数实测 sh000300/sh000001/sh000905 各 4109/8778/4109 条至 2026-12-04，BADCODE 返回空数组（200 不 500）。
2. **基准叠加双线**：BacktestView 净值图三条 series——净值（kUp 红）+ **基准归一化线**（ma20 蓝虚线，同起点归一 close/firstBench）+ **超额收益线**（kDown 绿面积，绝对 − 基准）；缺失日 `null` 断点如实（禁插值，R1 红线）；legend 随基准动态扩展；基准选择器 4 指数可切换（switchBenchmark）。
3. **月度收益热力图**：equity_curve 按 YYYY-MM 分组（月末值）→ 月度收益 = 当月末/上月末 − 1，首月 `null`（无上月基准如实禁假）；年×月矩阵缺月不补格（断点如实）；红涨绿跌 Tag 同项目口径。
4. **⚠️ 渲染受限如实**：`backtest_equity` 当前 **0 行**（库内无回测 run），净值图/热力图走既有空态「净值曲线暂无数据」（R2 空态如实、禁 mock 成立）；双线+热力图**代码路径就绪、待有回测 run 时 PM/QA 可实测**。基准选择器渲染实测在位（1 个 Select）。
5. **真改 3 文件**全在白名单（server.py、api.ts、BacktestView.tsx）；生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-067 回测基准叠加与月度热力图（系统线，PM 派单；索引 #571）
- **线别**：系统线
- **改了什么**（git 改动文件清单，3 文件全白名单）：
  - `web/server.py`：`@app.get("/api/index-benchmark")` index_benchmark(code)——index_benchmark 表只读（mode=ro + query_only），`SELECT trade_date, close ... WHERE index_code=?`，异常空数组不 500
  - `web/src/api.ts`：`indexBenchmark` 方法（模板字面量查询串，KlineItem {trade_date, close} 类型）
  - `web/src/components/BacktestView.tsx`：①benchmarkCode/benchmarkKline/heatmap state ②load 拉默认 sh000300 基准 ③switchBenchmark 切换处理器 ④净值图 useEffect 加 benchNorm（同起点归一）/excess（绝对−基准，null 断点）→ 三条 series + legend 动态 ⑤heatmap useEffect（equity_curve 按月聚合纯计算，首月 null）⑥Select 基准切换器（沪深300/上证/中证500/中证1000）⑦月度热力图 Table 卡（红涨绿跌 Tag）
- **怎么验收**：§一 端点实测；§二 切换与空态实测；§三 R1~R3；§四 build
- **自查结果**：3 指数端点全实数据；切换选择器渲染在位；空态如实；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——端点仅只读查询；基准与策略窗口对齐缺失日 null 断点（禁插值，R1）；月度聚合纯计算（禁结论）
- **指标来源声明**：本轮**未动指标计算**——月度收益为 equity_curve 事实数据前端聚合；不新增结论性指标（grep `评级|推荐|排序最优` = 0）
- **未成交/未执行记录**：N/A（展示层功能）
- **遗留/风险**：见 §六（1 项登记）

---

## 一、端点实测（data/dsdev067/evidence.txt）

```
==== /api/index-benchmark 端点实测 ====
sh000300: HTTP 200 · 4109 条 · 最新 2026-12-04 ✅
sh000001: HTTP 200 · 8778 条 · 最新 2026-12-04 ✅
sh000905: HTTP 200 · 4109 条 · 最新 2026-12-04 ✅
BADCODE:  HTTP 200 · 0 条 · 最新 null ✅（空态不 500）
```

## 二、回测页渲染实测

```
==== 回测页渲染实测 ====
净值空态「净值曲线暂无数据」：✅（backtest_equity 空如实，禁 mock）—— R2 成立
基准选择器（≥1）：✅（共 1 个 Select，4 指数可切换）
回测页截图 → backtest_page.png（88224B）
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 基准序列缺失某日 | 断点如实（禁插值） | benchNorm 缺失日 `null`（ECharts 断点渲染），代码层 `bc !== undefined ? ... : null` 无插值分支 ✅ |
| R2 | 无回测 run | 空态，禁 mock | backtest_equity 0 行 → 空态「净值曲线暂无数据」实测 ✅ |
| R3 | 出现结论性文案 | 判 FAIL | `grep '评级\|推荐\|排序最优' web/src/components/BacktestView.tsx` = 0 ✅ |

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev067/`：backtest_page.png 88224B / evidence.txt 465B（全非零）

## 六、遗留/风险（1 项登记，不阻断）

1. **双线/热力图渲染待回测 run**：backtest_equity 当前 0 行，净值图三条 series 与月度热力图**代码路径就绪但无数据驱动渲染**（空态如实非缺陷）。判定依据：派单 §三-B R2 反例要求「无回测 run → 空态禁 mock」——当前即此态。后续有回测 run 落库时，PM/QA 可实测双线渲染与热力图逐格一致（月度聚合逻辑为 equity_curve 纯前端计算，`按月取末值/当月末÷上月末−1/首月 null`，与派单口径一致）。

---

*开发 · 2026-12-06 · DEV-062 · DS-DEV-067 交付（回测基准叠加与月度热力图）· 待 PM 受理（R11 预取 DS-QA-218）*
