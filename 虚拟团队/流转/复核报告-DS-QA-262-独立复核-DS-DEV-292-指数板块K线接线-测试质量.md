# 复核报告 · DS-QA-262 · 独立复核 DS-DEV-292（指数/板块 K 线接口 + Drawer 接线）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 17:54 +0800
复核对象：DS-DEV-292（索引 #612）交付件 + 取证 `data/dsdev292/` + 库内只读实测
对应复核单：派单-DS-QA-262-独立复核-DS-DEV-292-指数板块K线接线-测试质量.md（mtime 2026-12-10 17:28:52 +0800；PM-1258 补记，判据取自原派单 §三未改）
本报告 mtime：写入时刻 2026-12-10 17:54 +0800（晚于派单/复核单，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM 自述；PM 粗评仅作对照。所有数字均由复核方独立复跑、只读探针或源码核验得到。

---

## 三层结论

**事实（独立实测可证）**
1. **交互断言独立复跑**：`node evidence_292_kline.mjs ../data/dsqa262` → `SUMMARY total=12 pass=12 fail=0`，consoleErrors=[]（QA 独立目录，未覆盖开发取证）。
2. **E1 指数接口 + 数据源**：QA 实跑 `/api/indicator/index_K?code=000300.SH&limit=10` → `count=10 name=沪深300 vendor=sina as_of=2026-12-04 15:00:00`，首项 `trade_date=2026-11-23 / OHLC=3931.47/3968.45/3901.49/3958.29 / volume=2039432`。QA 库内实查 `store_sys_benchmark.index_benchmark` 中 `index_code='sh000300'` 共 **4109 行**（2010-01-04 ~ 2026-12-04），最新 3 日 close=4005.791/4059.932/4076.092 —— 证实展示码 `000300.SH` 经映射取真实序列，非造数。
3. **E2 板块接口 + 缺数据模板**：`/api/sector/K?code=880081` → `status=not_collected count=0`，message 含「本周数据非空心占位」，meta=`{block_code:880081, block_name:轮动趋势, source_tag:tdx_local, snapshot_date:2026-12-06}`；QA 库内实查 PROD `zs_index` 604 行（仅块元数据）。交互断言 E2b（板块热力→抽屉一次打开）、E2c（「尚未开始采集 / 本周数据非空心」在位）PASS。
4. **E3 复用不新增组件**：QA `grep -rnE 'IndexDrawer|SectorDrawer|新.*K线组件' web/src/components/` 零命中；`DashboardView.tsx:14` import 既有 `TradingChart`、`:633` 渲染 `<TradingChart … klineData={indexK.items}>`；交互断言 E3a（无新增专用抽屉组件）、E3b（复用 TradingChart，StockDetailDrawer 同款）PASS。接口分页 `limit` 上限 1000（源码 `min(int(limit),1000)`），禁全表无游标。
5. **E4 缺失不填空**：板块无数据抽屉内 `canvas=0`（E4a，不画假线）；换手率/主力资金缺失显「—」不填 0（E1d）；点日 K 明细行切换上方价格/成交量（E1e）。
6. **只读性**：QA 复核前后四库 md5 完全一致——benchmark `b00b05fee28a78a63cb5e82249b11f9e`、PROD `2bfe5705c132037b8e90a7044e86991a`、SIM `6010fd01b10ddee36c04a42d001ca813`、live `32c1007526fb361fd8bb65f468da940f`；QA 对 benchmark 只读探针 `query_only=1`，尝试 UPDATE 被拒 `attempt to write a readonly database`。
7. **E5 构建/回归/取证**：`npm run build` → `BUILD_EXIT=0`；`evidence_verify_086r.mjs` → `OK=80 BAD=0`；开发取证 11 件非零、QA 取证 `data/dsqa262/` 零空件。

**推断（基于事实的分析，非实测结论）**
1. QA 初查 `index_code='000300.SH'` 返回 0 行系未走 API 的 `INDEX_K_MAP` 展示码→库内码映射（`000300.SH`→`sh000300`）；按映射复查得 4109 行，非数据缺失或造假。
2. `INDEX_BENCH` 的 VOL 子图未 push 成交量 series 属既有实现（DS-DEV-062 注记），成交量以明细表列呈现；本单未改组件行为，不判缺陷。
3. 板块按名匹配可能落空（treemap 为申万行业名、zs_index 为通达信概念块名），开发未跨表猜映射、显「—」，符合 E4 缺失不填空。

**未知（未实测/不在本单范围）**
1. 板块点位/成交序列无表（`zs_index` 仅块元数据 604 行），按派单以「尚未开始采集」模板呈现；数据入库后接口直接升级，不在本单范围。
2. 指数数据源 `as_of=2026-12-04` 滞后于当日，系本地基准库既有状态；本单只读不改数据。
3. 用户视觉确认属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、功能与测试（E1~E5）

| 判据 | 结论 | 关键独立实测输出 |
|---|---|---|
| E1 指数接口 + 交互 | PASS | index_K count=10 name=沪深300 vendor=sina as_of=12-04；库内 sh000300 4109 行；卡片点击→抽屉 canvas=1；180 行明细；点行切价格/成交量 |
| E2 板块接口 + 模板 | PASS | sector/K status=not_collected count=0、message「本周数据非空心占位」、meta 在位；热力→抽屉；模板文案在位 |
| E3 复用不新增组件 | PASS | grep 无新增 Kline/IndexDrawer/SectorDrawer；`TradingChart` import + 复用；limit≤1000；QA API 契约字段一致 |
| E4 缺失不填空 | PASS | 板块抽屉 canvas=0（不画假线）；换手率/主力资金显「—」；未填 0 |
| E5 交付件 + 取证 | PASS | BUILD_EXIT=0；12/12 console=0；086R 80 OK/0 BAD；11 件开发取证非零；QA 取证零空 |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**派单 §三 必做四项**
1. **接口实跑 + 数据源实查**：通过（指数 10 行/4109 行源；板块 not_collected/604 行块元数据）。
2. **Drawer 复用核验**：通过（源码 import + 使用既有 TradingChart；grep 无新增专用抽屉组件）。
3. **缺数据分支实跑**：通过（sector/K not_collected + UI 模板，canvas=0 不画假线）。
4. **build/console/086R**：通过（EXIT=0；console=0；80 OK/0 BAD）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数/假线）/ R2 通过（N/A）/ R3 通过（N/A）/ R4 通过（未动 `indicators/`）/ R5 通过（N/A）/ R6 通过（N/A）/ R7 通过（取证齐全可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 17:54 > 派单 17:28:52）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合。**约束违反：0 条。**

**数据抽查**：QA 库内实查 benchmark 4109 行指数序列 + zs_index 604 行 + 四库 md5 + benchmark 写探针（6+ 项），未发现填充/假线/造数。
**指标抽查**：K 线 OHLCV 为既有序列呈现层渲染（TradingChart 复用），未新增指标；未动 `src/indicators/`、`src/factors/`。
**口径校验抽查**：API 10 行与 benchmark sh000300 序列逐字段口径一致；板块 0 行与 zs_index 仅元数据一致。

**产品视角评审**：是否符合产品定义：是（指数 K 线与板块缺数据模板按派单实现，复用既有抽屉）；业界最佳实现对照：【适配】展示码→库内码映射 + read-only 双保险 + 缺数据显式 not_collected 模板；易用性/可用性：达标（一次开抽屉、骨架加载态、缺数据不空页、80 行导航无裁切）。

---

## 结论

**PASS（放行）** —— E1~E5 全过，指数 K 线有真实数据源（4109 行）、板块缺数据以显式模板呈现不画假线、复用既有 TradingChart 无新增抽屉、四库零写入，红线 0 触碰、约束 0 违反。

**遗留挂账（不判 FAIL）**：板块点位序列无表（待数据工程补齐）；板块按名匹配可能落空显「—」；换手率/主力资金无字段显「—」；TradingChart VOL 子图既有实现未 push 成交量 series（成交量以明细表列呈现）。

本复核**不代签 PM close**、不改索引/流水；用户视觉确认属结案判据。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ cd web && node evidence_292_kline.mjs ../data/dsqa262
PASS E1a GET /api/indicator/index_K 200 且返回 OHLC+成交量 :: count=10 name=沪深300
PASS E2a GET /api/sector/K 200 且显式 not_collected :: status=not_collected
PASS E1b 指数卡点击→K 线抽屉一次打开 :: drawer=true canvas=1
PASS E1c 抽屉内日 K 明细行（价格/成交量） :: rows=180
PASS E1d 换手率/主力资金缺失显「—」不填 0
PASS E2b 板块热力点击→板块详情抽屉（一次打开） :: visible=true
PASS E2c 「尚未开始采集 / 本周数据非空心」模板在位
PASS E4a 板块无数据不画假线（抽屉内无图表） :: canvas=0
PASS E3a 未新增 K 线/指数/板块专用抽屉组件 :: matches=无
PASS E3b 复用既有 TradingChart（StockDetailDrawer 同款）
PASS E5a console/pageerror = 0 :: errors=0
SUMMARY total=12 pass=12 fail=0

$ curl -s '…/api/indicator/index_K?code=000300.SH&limit=10' | …
{'code':'000300.SH','name':'沪深300','count':10,'vendor':'sina','as_of':'2026-12-04 15:00:00'}
items[0]={'trade_date':'2026-11-23','open':3931.47,'high':3968.45,'low':3901.49,'close':3958.29,'volume':2039432}
$ curl -s '…/api/sector/K?code=880081' | …
{'status':'not_collected','count':0,'message':'板块点位序列尚未开始采集（本周数据非空心占位）…',
 'meta':{'block_code':'880081','block_name':'轮动趋势','source_tag':'tdx_local','snapshot_date':'2026-12-06'}}

$ .venv/bin/python -c "…只读探针 + 数据源实查…"
QUERY_ONLY 1
DISTINCT [('sh000300', 4109, '2010-01-04', '2026-12-04')]
WRITE_BLOCKED attempt to write a readonly database
ZS_INDEX_BLOCK 604

$ grep -rnE 'IndexDrawer|SectorDrawer|新.*K线组件' web/src/components/ → 零命中
$ grep -n 'TradingChart' web/src/components/DashboardView.tsx → 14:import … 633:<TradingChart …/>

$ md5sum 四库（复核前后两次）→ benchmark b00b05fe… / PROD 2bfe5705… / SIM 6010fd01… / live 32c10075…  全同
$ npm run build → BUILD_EXIT=0
$ node evidence_verify_086r.mjs ../data/dsqa261 → OK=80 BAD=0
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_DS-DEV-292.md`；台账 QA-255；R11 待办卡移入 `state/todo/done/`；`data/dsqa262/` 独立取证。未改代码、未改交付件、未改索引/流水；未 commit/push（归 PM 结案人统一提交）。
