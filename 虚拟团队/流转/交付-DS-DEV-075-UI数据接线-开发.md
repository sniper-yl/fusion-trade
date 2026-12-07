# 交付：DS-DEV-075 · UI 数据接线（空态子页接入现有数据，074 审计缺口兑现）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-075-UI数据接线-开发.md`（索引 #589 · 台账 PM-1114 · 2026-12-07）
> **执行**：开发独立会话 · 2026-12-07
> **状态**：三类空态子页接真实数据全过（siglib 30 条 / sec 200 板块 / ladder 涨停池 38+炸板池 19）；R-C1 禁字段未露；console 0；build EXIT=0；待 PM 受理（R11 预取 DS-QA-235）

---

## ⚠️ 首屏 · 结论先行

1. **A 类前端接线（既有端点）**：
   - siglib → `/api/signals`（实测 30 条）：信号统计区（条数/数据日期/距今交易日）+ 信号台账表（日期/代码/方向/来源**事实列**）；**R-C1**：confidence/trigger_factor/position_suggestion 不上前台（实测卡片未露）；命中率如实标注「signals 表无 outcome 列，不可计算，禁编造」。
   - sec → `/api/sector?mode=index`（zs_index 实测 200 板块）：板块指数热力表（代码/名称/来源/快照日，快照 2026-12-06 如实）。
2. **B 类后端补端点 + 前端接线（库内有数据无端点）**：
   - ladder 涨停池 → 新增 `GET /api/limit-up`（stock_limit_up 最新日 38 行）：代码/板块/连板/涨停%/今收/ST 表（字段以库内实际为准，非原型示意列）。
   - ladder 炸板池 → 新增 `GET /api/zhaban`（stock_zhaaban 最新日 19 行）：代码/板块/涨幅%/涨停价% 表。
3. **数据诚实**：端点只读（prod_ro+mode=ro）、无数据空数组（200 空态不 500）、as_of/快照日如实标注禁冒充、缺失值「—」不填 0、禁 mock。
4. **074 成果保持**：activeSub 视图分支结构未动（只在既有分支内替换空态为数据渲染）；导航机制未动；console 0。

---

## 【交付】

- **任务对应**：DS-DEV-075 UI 数据接线（系统线 P1，PM 派单；索引 #589；DS-DEV-074 粗评审计缺口兑现）
- **线别**：系统线
- **改了什么**（075 自身改动；注：工作区 DataView/WatchView/TopBar/SettingsView/SectorIndexList 系 074 待复核未提交，一树多单按 PM-1053 原则后续单收口）：
  - `web/server.py`：新增 `@app.get("/api/limit-up")` limit_up_pool(date) + `@app.get("/api/zhaban")` zhaban_pool(date)——stock_limit_up/stock_zhaaban 只读，默认最新交易日，字段以库内实际为准，异常空数组不 500
  - `web/src/api.ts`：`signals`/`limitUp`/`zhaban` 方法（类型含各实际字段；signals 类型含 R-C1 字段但前端不渲染）
  - `web/src/components/BacktestView.tsx`：signalsData state + load 内并行拉取 + siglib 分支空态→信号统计表+台账表（事实列）
  - `web/src/components/DashboardView.tsx`：limitUpData/zhabanData/sectorIdx state + load 内并行拉取 + ladder 分支涨停池/炸板池空态→真实数据表 + sec 分支板块族空态→板块指数热力表；Table 导入补
- **怎么验收**：§一 端点实测；§二 子页渲染实测；§三 反例 R1~R4；§四 build
- **自查结果**：三子页全接真实数据；R-C1 未露；console 0；build EXIT=0
- **数据口径声明**：端点仅只读查询（prod_ro + mode=ro）；无数据空数组如实；as_of/快照日如实标注禁冒充；缺失值「—」不填 0；禁 mock
- **指标来源声明**：本轮**未动指标计算**；信号/涨停/炸板/板块均为库内事实数据只读；**R-C1**：confidence/trigger_factor/position_suggestion 研究结论字段不上前台（实测卡片未露）
- **未成交/未执行记录**：N/A（展示层数据接线）
- **遗留/风险**：见 §六（1 项）

---

## 一、端点实测（data/dsdev075/data_wiring_evidence.txt）

```
/api/limit-up:  count 38 · trade_date 2026-12-04 · 首 {code sh.600198, board 主板, lianban..., limit_pct 0.1}
/api/zhaban:    count 19 · trade_date 2026-12-04 · 首 {code sh.603009, board 主板, pct_chg, limit_pct}
/api/signals:   count 30 · data_date 2026-12-06
/api/sector?mode=index: 200 板块（zs_index 880xxx，快照 2026-12-06）
```

## 二、子页渲染实测（Playwright · 截图 ladder_data/sec_data/siglib_data.png）

```
看板/连板梯队: 涨停池=✅ 炸板池=✅ 表格行数=16（涨停池 8 + 炸板池 8 分页）
  摘录: 趋势强度 上涨448 平盘21 下跌4,750 ... 涨停池（2026-12-04，38 只）... 炸板池（2026-12-04，19 只）
看板/板块与自选: 板块热力=✅ 行数=10
  摘录: 板块指数热力（zs_index 880xxx，200 个板块，快照 2026-12-06）880081 轮动趋势 tdx_local ...
验证/信号库: 统计区=✅ 台账=✅ R-C1禁字段未露=✅ 行数=10
  摘录: 信号统计 信号条数 30 数据日期 2026-12-06 距今(交易日) 0 命中率需信号结果回填字段... 信号台账（仅事实列；研究结论类字段依 R-C1 不上前台）日期 代码 方向 来源
console errors=0 ✅
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 空态子页仍空（未接线） | FAIL | siglib 30 条/sec 200 板块/ladder 38+19 行全部接真实数据 ✅ |
| R2 | mock/编造数据填充 | FAIL | 全走只读端点真实数据；命中率无 outcome 字段如实「不可计算禁编造」✅ |
| R3 | 端点写库/改数据口径 | FAIL | 两端点仅 prod_ro + mode=ro + query_only；SELECT 只读 ✅ |
| R4 | 改动 074 视图分支结构/导航机制 | FAIL | 仅在既有 activeSub 分支内替换空态为数据渲染；分支结构与导航未动；console 0 ✅ |

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev075/`：data_wiring_evidence.txt 1182B / ladder_data.png 99900B / sec_data.png 115575B / siglib_data.png 110219B（全非零）

## 六、遗留/风险（1 项，不阻断）

1. **信号命中率不可计算**：signals 表无 outcome/结果回填字段（仅 id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source）——命中率统计区如实标注「需信号结果回填字段，signals 表无 outcome 列，禁编造」。若后续有信号结果数据（另属数据层），可另立单补命中率计算。

---

*开发 · 2026-12-07 · DEV-071 · DS-DEV-075 交付（UI 数据接线）· 待 PM 受理（R11 预取 DS-QA-235）*
