# 交付：DS-DEV-071 · 个股抽屉「财务」tab 实现（一致预期 EPS 摘要）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-071-财务tab实现-开发.md`（索引 #582 · 台账 PM-1082 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：财务 tab 占位落地为 EPS 一致预期摘要；端点+tab+空态实测全过；build EXIT=0；待 PM 受理（R11 预取 DS-QA-229）

---

## ⚠️ 首屏 · 结论先行

1. **后端只读端点**：`web/server.py` 新增 `GET /api/finance?code=`——读 `stock_consensus_eps`（只读 mode=ro），按 `year DESC` 返回该股各年一致预期（mean/区间 min~max/机构数/行业均值/source/as_of/fetch_date）；无数据空数组（200 空态不 500，禁 mock 禁 0 冒充）。
2. **财务 tab 实现**：`StockDetailDrawer.tsx` 财务 tab 由 `<Empty description="财务摘要待接入" />` 占位 → **EPS 一致预期摘要表**（年份/机构数/一致预期元/区间/行业均值/口径 source 六列，tabular-nums）+ source/as_of/fetch_date 如实标注行 + 事实口径脚注「不构成盈利预测建议」；两级空态（「暂无一致预期数据（如实空态，禁 mock）」/「加载中」）。
3. **实测**：sh.600519 → 3 条（2028/2027/2026 最新在前，均值 74.80/70.78/66.84，source=ths_profit_forecast）端点与 tab 逐项一致；R1 sh.600000 → 0 条空态如实；tab 渲染 4 项全过（EPS标题/表格/source标注/无0冒充）；build EXIT=0。
4. **真改 3 文件**全在白名单（server.py / api.ts / StockDetailDrawer.tsx 财务 tab 区）；**零触碰其他 tab**（066/068/069/070 成果保持）；生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-071 财务 tab 实现（系统线，PM 派单；索引 #582）
- **线别**：系统线
- **改了什么**（git 改动文件清单，3 文件全白名单）：
  - `web/server.py`：`@app.get("/api/finance")` finance(code)——stock_consensus_eps 只读，`ORDER BY year DESC`，字段逐列 SELECT（null 如实返 null 禁 0 冒充），异常空数组
  - `web/src/api.ts`：`finance` 方法（consensus 类型含 year/institution_cnt/eps_min/eps_mean/eps_max/eps_industry_avg/source/as_of/fetch_date，模板字面量查询串）
  - `web/src/components/common/StockDetailDrawer.tsx`：financeData state + 并行拉取（与 panorama/events/lhb/fundflow/sector 解耦）+ 财务 tab 替换占位为 EPS 摘要表（六列 Table + 口径标注行 + 事实脚注 + 两级空态）
- **怎么验收**：§一 端点与逐项一致；§二 tab 渲染；§三 R1~R3；§四 build
- **自查结果**：端点 3 条与库内逐项一致 ✅；tab 4 项全过 ✅；R1 空态如实 ✅；build EXIT=0
- **数据口径声明**：端点仅只读查询（prod_ro + mode=ro）；无数据空数组如实（禁 mock、禁填 0 冒充——EPS null 显「—」）；source/as_of/fetch_date 如实标注（ths_profit_forecast / current_snapshot / 2026-11-19）
- **指标来源声明**：本轮**未动指标计算**——EPS 为 stock_consensus_eps 机构汇总事实值原样展示；口径标注「一致预期（机构汇总口径）」如实，**禁编造口径、禁盈利预测建议**（脚注「不构成盈利预测建议」）
- **未成交/未执行记录**：N/A（展示层功能）
- **遗留/风险**：无（数据量薄 120 行属库内实况，空态口径沿 066/069）

---

## 一、端点实测与逐项对照（data/dsdev071/finance_evidence.txt）

```
==== /api/finance 端点实测 ====
sh.600519: 3 条（最新年份在前）✅
  2028 · 机构 42 · 均值 74.8 · 区间 69.14~85.21 · source ths_profit_forecast
  2027 · 机构 44 · 均值 70.78 · 区间 67.23~77.06 · source ths_profit_forecast
  2026 · 机构 44 · 均值 66.84 · 区间 64.62~70.79 · source ths_profit_forecast
R1 无数据 sh.600000: 0 条（空态如实，禁 mock）✅
```

**DB↔API 逐项一致**（§三-A 对照，sh.600519）：2028 行 42/74.8/69.14~85.21/行业 8.75；2027 行 44/70.78/67.23~77.06/8.04；2026 行 44/66.84/64.62~70.79/7.5——与 PRAGMA 只读查询样本逐项一致（本会话实测）。

## 二、tab 渲染实测（截图 finance_tab.png 153491B / finance_empty.png 121616B）

```
==== 财务 tab 渲染 ====
tab: EPS标题=✅ 表格=✅ source标注=✅ 无0冒充=✅
摘录：一致预期 EPS（机构汇总口径 · source 如实标注）
      年份 机构数 一致预期(元) 区间 行业均值 口径
      2028 42 74.80 69.14 ~ 85.21 8.75 ths_profit_forecast
      2027 44 70.78 67.23 ~ 77.06 8.04 ths_profit_forecast
      2026 44 66.84 64.62 ~ 70.79 7.50 ths_profit_forecast
      source: ths_profit_forecast · as_of: current_snapshot · fetch_date: 2026-11-19

==== R1 无数据股空态 ====
R1 空态「暂无一致预期数据」：✅ · 暂无一致预期数据（如实空态，禁 mock）
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 无数据股显示 0/编造值 | 判 FAIL | sh.600000 → 0 条，UI「暂无一致预期数据（如实空态，禁 mock）」；EPS null 显「—」非 0 ✅ |
| R2 | 后端写库/改口径 | 判 FAIL | 端点仅 `prod_ro()` + `mode=ro` + `PRAGMA query_only=ON`；SELECT 只读原值 ✅ |
| R3 | 改 token 值/业务逻辑/其他 tab | 判 FAIL | git diff 仅 3 白名单文件（server.py/api.ts/StockDetailDrawer 财务 tab 区）；styles.css 零改；066/068/069/070 tab 区零触碰 ✅ |

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev071/`：finance_evidence.txt 1009B / finance_tab.png 153491B / finance_empty.png 121616B（全非零）

---

*开发 · 2026-12-06 · DEV-067 · DS-DEV-071 交付（财务 tab 实现）· 待 PM 受理（R11 预取 DS-QA-229）*
