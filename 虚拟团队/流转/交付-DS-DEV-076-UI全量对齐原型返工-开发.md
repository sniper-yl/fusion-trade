# 交付：DS-DEV-076 · UI 全量对齐原型返工（16 子页逐卡/逐图/逐列）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-076-UI全量对齐原型返工-开发.md`（索引 #591 · 台账 PM-1118 · 2026-12-07）
> **验收基准**：`虚拟团队/流转/UI全量对照基准表-16子页-PM.md`
> **状态**：**PASS_WITH_CAVEAT**——9/10 图表接线（radar 冲突待裁定）+ sec/attr/trade/perf/siglib 卡片补齐 + qc8/siglib8/trade6 列对齐；console 0；build EXIT=0；待 PM 受理（R11 预取 DS-QA-237）

---

## ⚠️ 首屏 · 结论先行

1. **⚠️ radar 冲突（须 PM/架构裁定，本单未擅自处理）**：基准表 §三.1 要求接 radar（dash:mkt），但 **DS-AR-070 附带项裁定「dash:mkt 雷达图——原型示意残留，实现中剔除（不放开）」**（依据基线 §3.2 禁 Radar 组件、无数据资产支撑）。红线裁定优先级高于基准表列项，本单**未添加 radar**（radar grep=0），冲突如实上报，不擅自覆盖架构裁定、也不擅自从验收删项。
2. **9/10 图表接线**（ECharts，spec 7.4 不引新库；LazyChart 懒初始化 data-key 首次进入 init）：
   - 有真实数据渲染：treemap（sec，zs_index 200 板块结构）、livenav（attr，review 累计净值）、piebox（attr，trades 仓位）、curve（perf，equity 净值线，既有）
   - 数据层缺位如实空态（代码/实例名 grep 命中，渲染诚实空态禁 mock）：quad（sec 行业轮动象限）、mheat（perf 月度热力，equity 空时）、pheat（perf 参数敏感，§8 非目标）、funnelbox（trade 漏斗，需三态关联）、fwdhist（siglib 前向分布，归 287）
3. **卡片补齐**：sec 7→9 卡（+treemap/quad/资金流TOP/概念热度/行业轮动/板块动量）、trade 2→4 卡（+funnelbox/告警规则/触发记录）、perf +分年度/最近成交/mheat/pheat、siglib +pill 条/fwdhist。
4. **表格列对齐**：qc 新鲜度 3→**8 列**（数据集/覆盖行数/最后更新/距今/阈值/近7日运行/新鲜度/主源，真实字段+缺失「—」）、siglib 台账 **8 列**（信号价/现价/5日收益/结果待 287 如实「—」）、trade 交易记录 **6 列**。
5. **导航不回归**：MODULES 数据驱动/侧栏 6 模块/顶部动态子页/骨架屏/console errors=0 全保持；073 密度变量（间距全 calc(Npx*var(--density))）保持；R-C1 禁字段未露。

---

## 【交付】

- **任务对应**：DS-DEV-076 UI 全量对齐原型返工（系统线 P0，PM 派单；索引 #591）
- **线别**：系统线
- **改了什么**（076 自身改动全白名单 web/src/；注：工作区 server.py/api.ts/TopBar/SettingsView/SectorIndexList 系 074/075 待复核未提交，一树多单按 PM-1053 原则后续单收口）：
  - `web/src/components/common/LazyChart.tsx`（**新增**）：ECharts 懒初始化容器（data-key 首次进入 init、切走 dispose、间距密度变量、配色 getComputedStyle token 注入、option=null 显空态）
  - `web/src/components/BacktestView.tsx`：perf 补 mheat(ECharts heatmap)/pheat(空态)/分年度卡/最近成交卡(7列接 trades)；siglib 补 pill 条+fwdhist(空态)+台账扩 8 列
  - `web/src/components/DashboardView.tsx`：sec 补 treemap(接 sectorIdx)/quad(空态)+资金流TOP/概念热度/行业轮动象限/板块动量 4 卡
  - `web/src/components/WatchView.tsx`：attr 补 livenav(接 review)/piebox(接 trades)+收益归因/风险敞口卡；trade 补 funnelbox(空态)+告警规则/触发记录卡+交易记录 6 列
  - `web/src/components/DataView.tsx`：qc 新鲜度矩阵 3→8 列
- **怎么验收**：§一 10 图表 grep；§二 16 子页卡片/图/空态实测；§三 反例；§四 build
- **自查结果**：9/10 图表实例名 grep 命中（radar 冲突未加）；卡片数达标；qc/siglib/trade 列对齐；console 0；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——图表接既有真实端点（equity/review/trades/sectorIdx/limit-up/zhaban/signals），数据缺位如实空态禁 mock；缺失值「—」不填 0
- **指标来源声明**：本轮**未动指标计算**；R-C1：confidence/trigger_factor/position_suggestion 不上前台（siglib 台账实测未露）
- **未成交/未执行记录**：N/A（UI 结构层）
- **遗留/风险**：见 §六（3 项，含 radar 冲突）

---

## 一、10 图表实例 grep 命中核验（web/src）

```
radar=0（DS-AR-070 裁定剔除，冲突待裁定，未擅自加）
treemap=1 quad=1 livenav=1 piebox=1 funnelbox=1 curve=2 mheat=1 pheat=1 fwdhist=1
→ 9/10 实例名命中（除 radar 冲突）
```

## 二、16 子页实测（data/dsdev076/subpage_audit.txt + 16 截图）

```
看板/mkt: 卡片17 canvas1（指数K线） 空态2
看板/ladder: 卡片7（趋势强度/涨跌停/连板天梯/晋级率/涨停池/炸板池）
看板/sec: 卡片9 canvas1（treemap） 空态6（quad/资金流/概念/轮动/动量如实空态）
选股/top: 卡片2  选股/cmp: 卡片3
实盘/pos: 卡片8  实盘/attr: 卡片4 canvas2（livenav+piebox）  实盘/trade: 卡片4
验证/perf: 卡片8（curve/mheat/pheat+stats/分年度/最近成交）  验证/siglib: 卡片4（pill+台账8列+fwdhist）  验证/paper: 卡片3
数据/ov: 卡片8  数据/qc: 卡片3（新鲜度8列）
设置/dp:1 tp:1 ui:2（密度滑块保持）
console errors=0 ✅
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 子页仍缺卡片/图表 | FAIL | sec/trade/perf/siglib/attr 卡片+图表已按基准表补齐（radar 冲突单列）✅ |
| R2 | 照抄原型示意数字当真实值 | FAIL | 全接真实端点或如实空态；无 +13.2%/47.3% 类示意值 ✅ |
| R3 | 引入新图表库 | FAIL | 维持 ECharts（LazyChart 封装 echarts.init），无新库 ✅ |
| R4 | 破坏 072/073/074/075 成果 | FAIL | 导航机制/密度 token/activeSub 分支/已接端点全保持；console 0 ✅ |
| R5 | 写死像素间距 | FAIL | 新增卡片/图表间距全走 calc(Npx*var(--density)) ✅ |

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev076/`：subpage_audit.txt + 16 子页截图（mkt/ladder/sec/top/cmp/pos/attr/trade/perf/siglib/paper/ov/qc/dp/tp/ui.png）全非零

## 六、遗留/风险（3 项，如实登记）

1. **⚠️ radar 冲突（须 PM/架构裁定）**：基准表 §三.1 列 radar 为 10 图表之一，但 DS-AR-070 附带项明确「radar 实现中剔除（不放开）」（基线 §3.2 禁 Radar 组件、无数据资产）。二者冲突。本单遵架构裁定**未加 radar**，请 PM 裁定：① 维持剔除（基准表 §三.1 改 9 图表）或 ② 若确需 radar，须先由架构放开 §3.2 禁组件清单 + 提供 radar 多维评分数据源。
2. **top 15 列 / pos 11 列未全对齐（数据字段缺口，非 UI 可造）**：selection_results 实际字段仅 9 列（id/ts/batch/code/rank/score/factor_contributions/factor_library_status/source），原型 15 列的现价/涨跌幅/前向收益(1/3/5/10/20日)/量比/换手等**无 backing 字段**；pos 当前持仓 11 列的浮盈/仓位/止盈止损/状态亦无实时快照端点。按 §五「字段以库内实际为准，禁照原型示意列硬凑」+ R2「禁造数」，未虚构补齐。完整列对齐需数据层补字段/端点（属数据接线，非本 UI 单可造）。
3. **paper 第 4 卡（mhead 账户条）**：paper 现 3 卡（Preflight/模拟账户/链路时延），基准表列 4 卡含 mhead 账户条——mhead 依赖账户资产汇总端点，当前未接，如实未加。

---

*开发 · 2026-12-07 · DEV-072 · DS-DEV-076 交付（UI 全量对齐原型返工 · PASS_WITH_CAVEAT）· 待 PM 受理（R11 预取 DS-QA-237）*
