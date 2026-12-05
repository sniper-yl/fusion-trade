# 派单：DS-DE-272 · fundflow bj 泄漏清理 + fetch_dc_fundflow 过滤修复（数据工程）

> **索引行**：#557 · **性质**：返工修复（QA-203 C1 定性派单）· **派发**：PM-1002 · **2026-12-05**

## 一、背景
QA-203（DS-DE-271 R11）实证：12-04 当日采集路径入库 363 条北交所（bj. 前缀）行，违反 universe 口径与派单 §2.2「bj 过滤」声明（CSV 回补路径 11-30~12-03 bj=0 过滤干净，仅 live 采集路径漏过滤）。PM 裁定：清理 + 修代码。

## 二、任务
1. **清理**：`DELETE FROM stock_l4_fund_flow_eastmoney WHERE trade_date='2026-12-04' AND source='eastmoney_dc' AND code LIKE 'bj.%'`（363 条，DELETE 前 md5+行数留证，DELETE 后复验 bj=0 且非 bj 行零改动）
2. **修代码**：`fetch_dc_fundflow()`（scripts/slde094_daily_ingest.py）bj 过滤未生效——查明原因（SECUCODE 前缀格式？过滤位置在分页后失效？）并修复，加单测级断言（bj 行不入库）
3. **复验**：12-04 DC 行 = 5,301（bj=0）；全表 total 减 363；东财 192,617 零改动

## 三、边界
R1 零造数；只删 bj 行，禁动其他行；修复后跑一次当日采集 dry-run 验证过滤生效。

## 四、验收
① 12-04 bj=0 ② fetch_dc_fundflow 过滤代码修复+断言 ③ 全表数对账 ④ 台账回合（标题带判级词「交付」）
