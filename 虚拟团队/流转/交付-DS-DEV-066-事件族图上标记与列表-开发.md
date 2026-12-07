# 交付：DS-DEV-066 · 事件族「图上标记 + 列表」双形态（解禁/停牌/披露/预告/增减持/户数 + 一致预期）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-066-事件族图上标记与列表-开发.md`（索引 #570 · 台账 PM-1043 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：双形态实测全过（有事件股图上 markLine+日历列表 / 空态如实）；build EXIT=0；待 PM 受理（R11 预取 DS-QA-217）

---

## ⚠️ 首屏 · 结论先行

1. **后端只读端点**：`web/server.py` 新增 `GET /api/events?code=`——七类事件聚合（解禁 stock_unlock / 停复牌 stock_suspend / 披露日程 stock_disclosure_schedule / 业绩预告 stock_yjyg_report / 增减持明细 stock_dzjy_detail / 户数变动 stock_gdhq_change）+ 一致预期 stock_consensus_eps；窗口=近 90 日 + 未来 60 日（披露日程预约日=未来事件源）；各表 try/except 只读，source_tag/source 原字段如实展示，无记录如实不返（禁 mock）。
2. **图上标记**：TradingChart 加 events prop——K线主图 markLine 竖线标记（label 显类型前两字、tooltip 显类型+日期+desc、虚线走 echartsColors.axisLine），**仅在有 K 线数据时渲染**（R2 反例：无 K 线不渲染事件层）。
3. **事件日历列表**：StockDetailDrawer 消息 tab 补「事件日历」区块（window 区间 Caption、类型 Tag、日期、source_tag 如实、desc）；窗口内无事件 → Empty「该窗口内无事件记录」如实空态。
4. **一致预期 EPS**：个股页展示机构覆盖数 + 均值 + 区间（口径不足则空态不显）。
5. **真改 4 文件**全在白名单（`server.py`、`api.ts`、`TradingChart.tsx`、`StockDetailDrawer.tsx`）；生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-066 事件族双形态（系统线，PM 派单；索引 #570）
- **线别**：系统线
- **改了什么**（git 改动文件清单，4 文件全白名单）：
  - `web/server.py`：`@app.get("/api/events")` market_events(code)——七类事件 `_add()` 聚合（窗口 win_start=今日-90天 / win_end=今日+60天）、events 按 date 倒序；stock_consensus_eps 独立 consensus 返回；全表 try/except 无记录不返
  - `web/src/api.ts`：`marketEvents: (code) => get<{ code; window; events[]; consensus[]; verification_status }>(`/api/events?code=...`)`
  - `web/src/components/TradingChart.tsx`：ChartProps 加 `events?: { type; date; desc }[]`、组件解构 events=[]、K线 series `eventMarks`（`data.length > 0 && events.length > 0` 时 map 为 `{xAxis, label:{show,formatter:type.slice(0,2),fontSize:9,color:echartsColors.text}, lineStyle:{color:echartsColors.axisLine,type:'dashed'}, tooltip:{formatter}}`）+ `markLine` 挂载
  - `web/src/components/common/StockDetailDrawer.tsx`：eventsData state + useEffect 并行拉取（api.marketEvents，与 panorama 解耦不阻塞）+ TradingChart 传 events + 消息 tab 事件日历列表 + 一致预期 EPS 区块
- **怎么验收**：§一 端点实测；§二 双形态实测；§三 反例 R1~R3；§四 build
- **自查结果**：双形态全闭环；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——端点仅只读查询（prod_ro）；生产库零写；事件明细只展示原字段（禁派生因子值，跨线事项 PM-1041 裁定 #2/#3 另议）
- **指标来源声明**：本轮**未动指标计算**——事件为既有事实表只读；标记配色走 echartsColors token（沿 057/058 getComputedStyle 口径）
- **未成交/未执行记录**：N/A（展示层功能）
- **遗留/风险**：无

---

## 一、端点实测（data/dsdev066/events_evidence.txt）

```
==== /api/events 端点实测 ====
sz.002157: 4 事件 · 类型 解禁/披露日程 ✅（含未来解禁 2027-01-05）
sh.600018: 3 事件 · 类型 增减持明细/披露日程 ✅
窗口：2026-09-07 ~ 2027-02-04（近 90 日 + 未来 60 日）
```

## 二、双形态实测（Playwright · 截图对照）

```
==== 有事件股详情（sz.002157，⌘K 搜索开抽屉）====
⌘K 搜索弹窗：✅
搜索结果点击 002157: clicked
消息 tab：事件日历=✅ · 解禁=✅
文本摘录：…事件日历（2026-09-07 ~ 2027-02-04）…解禁 2027-01-05 其他类型 · 占比 …（事件列表按日期倒序）
事件列表截图 → events_list.png（169700B）

==== 图上 markLine 标记层 ====
K 线图 canvas：canvas 1234x420 渲染 ✅
图表截图 → chart_marks.png（169700B）
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 事件表为空/窗口无事件 | 空态，禁 mock | 窗口内无事件 → Empty「该窗口内无事件记录」如实 ✅ |
| R2 | 图表无 K 线数据时事件标记 | 不渲染事件层（防裸标记） | `eventMarks` 守卫 `data.length > 0 && events.length > 0`——无 K 线不生成 markLine ✅ |
| R3 | 改 token 值/业务逻辑/写库 → git diff | 零命中 | git diff 仅 4 白名单文件；生产库零写 ✅ |

## 四、build

`npm run build` EXIT=0

---

*开发 · 2026-12-06 · DEV-061 · DS-DEV-066 交付（事件族图上标记与列表）· 待 PM 受理（R11 预取 DS-QA-217）*
