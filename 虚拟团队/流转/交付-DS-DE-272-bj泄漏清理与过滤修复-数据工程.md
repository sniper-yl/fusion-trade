# 交付 DS-DE-272 · bj 泄漏清理 + fetch_dc_fundflow 过滤修复（数据工程）

> 取号 DE-282 · 索引 #557 · 上游 PM-1002（派单）/ QA-203 C1（定性）
> 日期：2026-12-05

## 一、清理

| 项 | 值 |
|---|---|
| DELETE SQL | `DELETE FROM stock_l4_fund_flow_eastmoney WHERE trade_date='2026-12-04' AND source='eastmoney_dc' AND code LIKE 'bj.%'` |
| 删除行数 | 363 |
| 12-04 DC | 5,664 → 5,301 |
| 全表 | 245,270 → 244,907 |
| 东财 | 192,617（不变 ✅） |

## 二、代码修复

`scripts/slde094_daily_ingest.py` `fetch_dc_fundflow()`：

1. SECUCODE 转 code 后加 `if code.startswith("bj."): continue`（北交所剔除）
2. 函数末尾加 assert：`bj_count==0`（入库前校验）
3. 根因：live 采集路径漏过滤（CSV 回补路径 `dsde271_dc_csv_ingest.py` 有 `_is_universe` 过滤）

## 三、复验

| 项 | 结果 |
|---|---|
| 12-04 DC dry-run | 5,301 行（bj=0）✅ |
| 全表 bj_dc | 0 ✅ |
| 全表 total | 244,907 ✅ |
| 东财 | 192,617 ✅ |

## 四、三必答

### 4.1 数据口径声明
- 北交所（bj. 前缀）不在 universe 口径（stock_meta status=1 + exchange in sh/sz + A 股前缀），一律剔除不入库
- 12-04 DC 行 = 5,301（5,664 采集层 − 363 北交所），与 11-30~12-03 CSV 回补口径一致（各日 ~5,223）

### 4.2 指标来源声明
- 清理：`DELETE` 前后 DB 查询（bj/dc/total/eastmoney 四指标）
- 代码修复：`fetch_dc_fundflow` L545-554（bj 过滤）+ L613-615（assert）
- 复验：dry-run 5,301 行 + 全表对账

### 4.3 未成交项
- 无（验收①②③④全过）
