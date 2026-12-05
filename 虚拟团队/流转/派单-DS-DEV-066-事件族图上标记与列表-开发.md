# 派单：DS-DEV-066 · 事件族「图上标记 + 列表」双形态（解禁/停牌/预告/一致预期）

> **单号**：DS-DEV-066　**索引**：#570　**台账回合**：PM-1043
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（数据富展示第二波；数据全部在库未上界面）
> **优先级**：P1
> **执行前置**：**排 DS-DEV-062 结案后开工**（同改 TradingChart.tsx）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DEV-066 非白名单（pre_dispatch EXIT=0）
- [x] 索引实行已读：#570 原不存在
- [x] 数据源实测：`stock_unlock`/`stock_suspend`/`stock_disclosure_schedule`/`stock_consensus_eps`/`stock_yjyg_report`/`stock_yjkb_report` 全部在 fusiontrader.db（本会话 sqlite_master 实测）
- [x] 三源一致性确认：一致

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-06**

---

## §一 任务目标（双形态，业界三方印证：TradingView Events / Eikon 事件叠加价格图 / 富途业绩日）

1. **图上标记**：个股 K 线图（TradingChart）叠加事件标记层——解禁（stock_unlock）/停复牌（stock_suspend）/披露日程（stock_disclosure_schedule）/业绩预告（stock_yjyg_report，可选）按事件类型用不同图标/竖线标注，hover 显示事件摘要 tooltip
2. **事件列表**：个股详情区新增「事件日历」列表（日期倒序、类型筛选 chip、事件+日期+来源 source_tag 如实展示）
3. **一致预期**（stock_consensus_eps）：个股页展示 EPS 一致预期值与口径标注（若字段充分；不足则如实空态）
4. **数据窗口**：默认展示近 90 日 + 未来 60 日内事件，窗口可调

## §二 针对性硬化

- 禁 mock：事件类型无数据的（如某股无解禁记录）如实空态（沿 R-7 口径）
- TradingChart 事件标记走 **ECharts markPoint/markLine**，配色走 token（沿 057/058 getComputedStyle 口径）

## §三 验收门槛

### §三-A 正向门槛
- [ ] 选一只**实测有解禁记录**的股票，图上标记+列表双形态均有数据（贴对照）
- [ ] 选一只**无某类事件**的股票，对应形态如实空态
- [ ] 事件 tooltip 内容与表字段一致（禁编造字段）
- [ ] `npm run build` EXIT=0；截图（图上标记 + 列表）
- [ ] 取证 `data/dsdev066/` 全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 事件表为空/窗口无事件 | 空态，禁 mock |
| R2 | 图表无 K 线数据时事件标记 | 不渲染事件层（防裸标记） |
| R3 | 改 token 值/业务逻辑/写库 | git diff 零命中 |

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL。

## §五 执行约束

- ❌ 只读消费：后端仅只读查询端点，禁写库；禁 mock
- ❌ 禁改 token 值与族；事件标记色走 token 或 ECharts 注入口径
- ❌ 19:30~21:30 主链窗禁跑重活

## §六 交付物与取证

- `交付-DS-DEV-066-事件族图上标记与列表-开发.md`（首行「# 交付：DS-DEV-066」，三必答）
- 取证 `data/dsdev066/`
- 台账取号：**回合 DEV-061**（落盘前 grep 自证）

## §七 零越权边界

- 白名单：`web/src/components/TradingChart.tsx`（标记层）、`web/src/components/common/StockDetailDrawer.tsx` 或新事件面板组件、`web/src/api.ts`（注释锚点）、后端只读端点文件、`data/dsdev066/`
- 禁碰：DashboardView（062/063 区）、styles.css（064 预留）、生产库写路径、src/ 业务逻辑

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（预取 **DS-QA-217**）→ 结案评审 → 结案 → git。

## §九 依据

- 业界三方印证（已核实）：TradingView Events（tradingview.com/support/solutions/43000746975）、Eikon 事件叠加价格图、富途业绩日同屏
- 数据源在库实测（sqlite_master + 字段核验 2026-12-06）

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）
### ② 预取编号：结案 **PM-1044**｜锁定 2026-12-06
### ③ 结案判据
- [ ] §三-A 五项全 ☑
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-217）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/src/components/TradingChart.tsx | 修改（标记层） |
| 2 | 事件列表组件（新/改） | 新增/修改 |
| 3 | web/src/api.ts + 后端只读端点 | 修改/新增 |
| 4 | 虚拟团队/流转/交付-DS-DEV-066-*.md | 新增 |

---

*PM 派单 · 2026-12-06 · DS-DEV-066 · #570*

> **R7 范围补充（PM-1043，2026-12-06，开工前修订）**：事件类型增补两类**明细事实表**——增减持明细（`stock_dzjy_detail`，源表已至 12-04）、股东户数变动（`stock_gdhq_change`，源表至 12-01）。**边界切割**：本单只上「明细事实」（成交明细/户数变动记录），**不含**派生因子值（stock_dzjy_factor/stock_gdhq_factor——跨线事项，PM-1041 裁定 #2/#3 另议）；若明细与派生口径存疑，只展示明细原字段。
