# 复核报告 · DS-QA-261 · 独立复核 DS-DEV-291（live 实盘接口 + 前端实盘页接线）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 17:53 +0800
复核对象：DS-DEV-291（索引 #611）交付件 + 取证 `data/dsdev291/` + live 库只读实测
对应复核单：派单-DS-QA-261-独立复核-DS-DEV-291-live实盘接口与前端接线-测试质量.md（mtime 2026-12-10 17:28:52 +0800；PM-1258 补记，判据取自原派单 §三未改）
本报告 mtime：写入时刻 2026-12-10 17:53 +0800（晚于派单/复核单，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM 自述；PM 粗评仅作对照。所有数字均由复核方独立复跑、只读探针或库内对账得到。

---

## 三层结论

**事实（独立实测可证）**
1. **交互断言独立复跑**：`node evidence_291_live.mjs ../data/dsqa261` → `SUMMARY total=16 pass=16 fail=0`，`consoleErrors=[]`（QA 独立目录，未覆盖开发取证）。
2. **E1 四接口实跑**：`/api/live/trades` count=433；`/api/live/positions` count=3；`/api/live/equity` count=1、snapshot `total_asset=15906.45 / market_value=3986.0 / available_cash=11920.52 / unrealized_pnl=-314.97 / initial_capital=5005.0`；`/api/live/cash-flow` count=228（live_cash_event 161 + live_transfer 67，QA 库内独立复算一致）。四接口均带红线 caption「数据源：用户实盘记录（live 库只读）· 复权对齐见 live_trade.align_status · SIM 模拟数据不混入」+ `verification_status=未验证 · 仅供研究参考`。
3. **live 库零写入**：QA 复核前后 `md5sum` 四库完全一致——live `32c1007526fb361fd8bb65f468da940f`、PROD `2bfe5705c132037b8e90a7044e86991a`、SIM `6010fd01b10ddee36c04a42d001ca813`、benchmark `b00b05fee28a78a63cb5e82249b11f9e`。QA 只读探针 `PRAGMA query_only=1`、`PRAGMA quick_check=ok`、尝试 UPDATE 被拒 `attempt to write a readonly database`。
4. **E2 433 笔 xlsx 对账**：QA 自行读取 `data/raw/股票交易记录_去重.xlsx` 的「交易明细」sheet（433 行），按 `日期/时间/操作/股票名称/成交价/数量` 与 live_trade 全 433 行逐行比对 → `EXACT_ALL_MATCH=True`、`MISMATCH_COUNT=0`；随机抽样 12 行（seed=293，第 58/59/119/167/211/227/241/245/257/268/312/397 行）全部一致。
5. **E2 前端读 live**：交易页 433 笔标识 + 12 行/页渲染（E2d/E2e PASS）；未平仓 3 行（E2a PASS）；账户权益 6 卡（E2c PASS）。
6. **E3 SIM 分离 / 待核 / caption**：QA 实测 positions 首行 `澳洋顺昌 / quantity=500 / stock_code=None / match_status=unmatched / note=代码待核（live_stock_map unmatched，禁猜 code）`、trades 首行 `align_status=code_unmapped`；交互断言 E3a（待核行→待核说明、tabs=0）、E3b（表中「代码待核」）、E3c（SIM 61 笔独立表）全 PASS。
7. **E4 抽屉不回归**：已匹配持仓行→个股抽屉 5 页签（E4a `tabs=5`）、aligned 成交行→个股抽屉（E4b `tabs=5`）、console=0（E4c）。
8. **E5 构建/回归/取证**：`npm run build` → `BUILD_EXIT=0`；`evidence_verify_086r.mjs` → `OK=80 BAD=0`；开发取证 13 件非零、QA 取证 `data/dsqa261/` 零空件。
9. **缺失不填空**：positions 的 `market_value`/`unrealized_pnl` 为 `null`（UI 显「—」），未读 PROD 行情补数、未填 0；现金流水 `item='-'` 按原样呈现。

**推断（基于事实的分析，非实测结论）**
1. live 首行 `澳洋顺昌` 为 2015 年区间外买入、代码未映射（stock_code=None），E1 契约的「未平仓 3 行」与 equity 快照的「康强电子 200」口径不同，开发按派单公式聚合并如实并列展示，未强行对齐；该口径冲突已由 PM-1246 裁定 A（以 trades 聚合为准），本复核不重裁。
2. equity 响应字段为 `item`（单对象）而非 `items`（数组），与 trades/positions 结构不同；QA 已独立核对 `count=1` 且金额与交付一致，非缺陷。
3. PROD md5 `2bfe5705…` 与开发取证 `848a6647…` 的差异系定时任务在复核前对 PROD 的外部写入（派单已提示排除外部写入）；本复核前后四库 md5 不变，足以断言本次复核零写库。

**未知（未实测/不在本单范围）**
1. DS-DE-292（#610）契约尚未到账，positions 市值/浮盈亏留空待契约；本次按派单内联字段实现复核，不预判契约结论。
2. 单票市值/浮盈亏因 live 库无现价源显「—」；未读 PROD 行情（E1 要求 PROD 零触碰），有源后行为不在本单范围。
3. 用户视觉确认属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、功能与测试（E1~E5）

| 判据 | 结论 | 关键独立实测输出 |
|---|---|---|
| E1 四接口 + 只读 live | PASS | 433/3/1/228；live md5 前后一致、quick_check=ok、query_only=1、写被拒；PROD/SIM/benchmark md5 未变 |
| E2 实盘读 live | PASS | 433 笔全量对账 xlsx `EXACT_ALL_MATCH=True`（随机 12 行一致）；未平仓 3 行；权益 15906.45；12 行/页 |
| E3 SIM 分离/待核/caption | PASS | code_unmapped 行「代码待核」不猜 code（tabs=0）；SIM 61 笔独立表；红线 caption 四接口在位 |
| E4 build + 交互 | PASS | 已匹配行→个股抽屉 5 页签；console=0；086R 80 OK/0 BAD；BUILD_EXIT=0 |
| E5 交付件 + 取证 | PASS | 13 件开发取证非零；QA 独立取证 `data/dsqa261/` 零空；本报告 + QA DONE 已落 |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**派单 §三 必做四项**
1. **live 写前/写后 md5 + quick_check**：通过（四库 md5 前后完全一致；live quick_check=ok）。
2. **四接口实跑与字段口径**：通过（433/3/1/228；字段含 trade_date/direction/price/quantity/amount/fee/align_status；对照 DS-DE-292 契约按派单内联字段）。
3. **433 笔 xlsx 抽样对账**：通过（QA 自行抽样并扩展为全量逐行对账，0 差异，不采信自述）。
4. **缺失「—」不填 0 / 禁 mock**：通过（null 市值/PnL、code_unmapped 待核、现金流水 `-` 原样，无示意值）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数）/ R2 通过（N/A）/ R3 通过（N/A）/ R4 通过（未动 `indicators/`）/ R5 通过（N/A）/ R6 通过（N/A）/ R7 通过（取证齐全可复跑）/ R8 通过（N/A）/ R9 通过（N/A，本单不产生交易）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 17:53 > 派单 17:28:52）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合。**约束违反：0 条。**

**数据抽查**：QA 独立对账 433 行 xlsx vs live_trade（全量 + 随机 12 行）+ 四接口计数 + 四库 md5（6+ 项），未发现填充/造数。
**指标抽查**：positions 未平仓聚合与成本均价为 live_trade 既有记录的呈现层聚合，非新指标；未动 `src/indicators/`、`src/factors/`。
**口径校验抽查**：未平仓 3 行与 xlsx 明细逐行吻合；equity 快照金额与交付一致。

**产品视角评审**：是否符合产品定义：是（实盘页读 live、SIM 分离、待核不猜码按派单实现）；业界最佳实现对照：【适配】只读连接双保险（URI mode=ro + query_only）+ 呈现层聚合 + 红线 caption；易用性/可用性：达标（433 笔分页、待核说明、抽屉单层、80 行导航无裁切）。

---

## 结论

**PASS（放行）** —— E1~E5 全过，四接口与 433 笔 xlsx 对账零差异，live/PROD/SIM/benchmark 四库零写入，SIM 分离与待核口径如实，红线 0 触碰、约束 0 违反。

**遗留挂账（不判 FAIL）**：
1. positions 市值/浮盈亏待 DS-DE-292（#610）契约确认（PM-1246 裁定 A：以 trades 聚合为准）。
2. positions 成本均价 18.38 与 snapshot.position_cost 21.47 的差异待契约明确。
3. 单票现价源缺失，市值/浮盈亏显「—」，未读 PROD 行情（E1 要求 PROD 零触碰）。

本复核**不代签 PM close**、不改索引/流水；用户视觉确认属结案判据。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ cd web && node evidence_291_live.mjs ../data/dsqa261
PASS E1a GET /api/live/trades 200 且 433 笔 :: count=433
PASS E1b GET /api/live/positions 200 且未平仓 3 :: count=3
PASS E1c GET /api/live/equity 200 且快照 1 期 :: total_asset=15906.45
PASS E1d GET /api/live/cash-flow 200 合并 228 行 :: count=228
PASS E3a 代码待核行→待核说明 :: tabs=0
PASS E4a 持仓行（已匹配）→个股抽屉 5 页签 :: tabs=5
PASS E4b live 成交行（aligned）→个股抽屉 :: tabs=5
PASS E4c console/pageerror = 0 :: errors=0
SUMMARY total=16 pass=16 fail=0

$ md5sum data/fusiontrader_live.db data/fusiontrader.db data/fusiontrader_sim.db data/store_sys_benchmark.db   # 复核前后两次
32c1007526fb361fd8bb65f468da940f  live      2bfe5705c132037b8e90a7044e86991a  PROD
6010fd01b10ddee36c04a42d001ca813  SIM       b00b05fee28a78a63cb5e82249b11f9e  benchmark   （前后全同）

$ .venv/bin/python -c "…live 只读探针…"
QUICK_CHECK ok / QUERY_ONLY 1 / TRADES 433 / CASH 161 67 / EQUITY (1,15906.45)
WRITE_BLOCKED attempt to write a readonly database

$ .venv/bin/python -c "…xlsx 交易明细 vs live_trade 逐行对账…"
XLSX_ROWS 433 LIVE_ROWS 433
EXACT_ALL_MATCH True  MISMATCH_COUNT 0
SAMPLE_12 [(58,True),(59,True),(119,True),(167,True),(211,True),(227,True),(241,True),(245,True),(257,True),(268,True),(312,True),(397,True)]

$ curl -s http://127.0.0.1:8788/api/live/positions | … → first {'pos_key':'澳洋顺昌','quantity':500,'stock_code':None,'match_status':'unmatched','note':'代码待核（live_stock_map unmatched，禁猜 code）'}
$ curl -s http://127.0.0.1:8788/api/live/equity | … → count=1 item.total_asset=15906.45 caption 在位

$ npm run build → BUILD_EXIT=0
$ node evidence_verify_086r.mjs ../data/dsqa261 → OK=80 BAD=0
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_DS-DEV-291.md`；台账 QA-254；R11 待办卡移入 `state/todo/done/`；`data/dsqa261/` 独立取证。未改代码、未改交付件、未改索引/流水；未 commit/push（归 PM 结案人统一提交）。
