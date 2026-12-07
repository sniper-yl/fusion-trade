# 交付：DS-DEV-069 · 资金流四档结构可视化（超大/大/中/小 + 主力净流入）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-069-资金流四档结构可视化-开发.md`（索引 #573 · 台账 PM-1043 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：端点+个股 tab 全闭环（四档 DB↔API 逐项一致、窗口切换、source/as_of 如实）；build EXIT=0；待 PM 受理（R11 预取 DS-QA-221）

---

## ⚠️ 首屏 · 结论先行

1. **后端只读端点**：`web/server.py` 新增 `GET /api/fundflow?code=&window_days=`（钳制 [5,120]，默认 20）——读 `stock_l4_fund_flow_eastmoney` 近 N 日，返回四档+主力序列+sources+as_of；**缺档 NULL 如实返 null 不造数**；无数据空数组（200 空态不 500）。
2. **资金流 tab**：StockDetailDrawer 新增「资金流」tab——四档柱状（超大/大/中/小）+ 主力净流入折线（右轴），ECharts token 走 getComputedStyle 注入；**窗口切换 Select（近 10/20/60 日）**；source/as_of 如实标注（含万元换算数值规范、tabular-nums）；底部事实口径脚注。
3. **实测**：四档 DB↔API **逐项一致**（sz.302132 12-04：超大 -9,428,397 / 大 -9,961,050 / 中 -18,043,422 / 小 37,432,870 / 主力 -19,389,447）；窗口切换 20→10 条；tab 渲染 四档✅ source✅ 窗口✅ 无解读文案✅ 图渲染✅；build EXIT=0。
4. **真改 4 文件**全在白名单（server.py / api.ts / StockDetailDrawer.tsx + 无新组件文件）；生产库零写、`stock_l4_fund_flow_eastmoney` 表零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-069 资金流四档结构可视化（系统线，PM 派单；索引 #573）
- **线别**：系统线
- **改了什么**（git 改动文件清单，3 文件全白名单）：
  - `web/server.py`：`@app.get("/api/fundflow")` fundflow(code, window_days)——只读查询，四档字段逐列 SELECT（缺档 NULL 如实），sources/distinct as_of 如实标注，窗口钳制 [5,120]
  - `web/src/api.ts`：`fundflow` 方法（类型 series 四档+main+source/as_of 全字段，模板字面量查询串）
  - `web/src/components/common/StockDetailDrawer.tsx`：ffData/ffWindow state + 并行拉取 + switchFfWindow 切换 handler + ECharts 渲染 effect（四档柱+主力折线右轴，token getComputedStyle 注入，万元 toWan 换算）+ 新增「资金流」tab（chart 容器+窗口 Select+source/as_of 标注+事实口径脚注+空态两级）
- **怎么验收**：§一 四档对照；§二 端点与 tab 渲染；§三 R1~R3；§四 build
- **自查结果**：四档逐项一致 ✅；窗口切换 ✅；tab 渲染 5 项全过 ✅；build EXIT=0
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——端点仅只读查询（prod_ro + mode=ro）；缺档 NULL 如实返 null 禁造数；source/as_of 如实标注（多源 eastmoney/eastmoney_dc/sina/ths 并存如实列出）；停更语义沿 X-3（as_of 显示，禁旧值冒充）
- **指标来源声明**：本轮**未动指标计算**——四档/主力为 stock_l4_fund_flow_eastmoney 事实字段原值；金额单位换算万（数值规范，064 口径）；**禁「主力流入=看涨」类解读文案**（UI 脚注「事实数值呈现，不含任何动向解读」）
- **未成交/未执行记录**：N/A（展示层功能，不产生信号）
- **遗留/风险**：见 §六（1 项如实登记）

---

## 一、四档数值 DB↔API 逐项一致（§三-A 对照表）

| 字段 | DB（只读查） | API（/api/fundflow） | 一致 |
|---|---|---|---|
| main_net_inflow | -19,389,447.0 | -19,389,447.0 | ✅ |
| super_large_net_inflow | -9,428,397.0 | -9,428,397.0 | ✅ |
| large_net_inflow | -9,961,050.0 | -9,961,050.0 | ✅ |
| medium_net_inflow | -18,043,422.0 | -18,043,422.0 | ✅ |
| small_net_inflow | 37,432,870.0 | 37,432,870.0 | ✅ |

（sz.302132 · 2026-12-04 · source=eastmoney_dc；脚本输出「逐项一致: True」）

## 二、端点与 tab 渲染实测（data/dsdev069/fundflow_evidence.txt）

```
==== /api/fundflow 端点实测 ====
sz.302132: 15 条（四档齐全 13 条）· source=eastmoney/eastmoney_dc/sina/ths · as_of=2026-12-04T22:07:02 ✅
窗口切换 window_days=10 → 10 条（≤20）✅

==== 资金流 tab 渲染 ====
tab: 四档=✅ source标注=✅ 窗口切换=✅ 无解读文案=✅ 图渲染=✅
摘录：四档净流入（万元）· 主力净流入（右轴）近 20 日 source: eastmoney / eastmoney_dc / sina / ths · as_of: 2026-12-04T22:07:02 · 窗口 20 日 · 15 条
      事实数值呈现，不含任何动向解读（事实台账版口径）
资金流 tab 截图 → fundflow_tab.png（133296B）
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 无资金流数据的股票 | 如实空态，禁 mock | 端点无数据→空数组；UI 两级空态「该股窗口内无资金流数据（如实空态）」/「加载中」 ✅ |
| R2 | 数据停更场景 | 「未更新」语义（X-3），禁旧值冒充 | as_of 实时显示 `2026-12-04T22:07:02`（数据截止如实标注，前端不以今日冒充） ✅ |
| R3 | 改 token 值/写库/业务逻辑 | git diff 零命中 | git diff 仅 3 白名单文件；styles.css 零改、生产库零写、表零触碰 ✅ |

**禁解读判定**（`看涨|建议|游资|实力` 于资金流 tab 面板，剥离免责声明句后）：0 命中 ✅（首轮误报系免责声明句本身含「解读」二字+「建议」页签导航词，修正作用域后复核通过）

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev069/`：fundflow_evidence.txt 359B / fundflow_tab.png 133296B（全非零）

## 六、遗留/风险（1 项如实登记，不阻断）

1. **多源并存**：sz.302132 窗口内 sources=eastmoney/eastmoney_dc/sina/ths 四源并存（表既有 state，非本单引入）——UI 按派单 §一.3 如实标注全部 source，**不做跨源口径混比**（禁混比口径沿 060 禁则）；四档字段齐全的行集中在 eastmoney_dc 源（13/15 条），ths 源缺档 NULL 如实返 null（柱状图该日无柱，禁补值）。

---

*开发 · 2026-12-06 · DEV-064 · DS-DEV-069 交付（资金流四档结构可视化）· 待 PM 受理（R11 预取 DS-QA-221）*
