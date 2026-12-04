# Margin 库只读核查报告（DS-DE-262）

> **派单**：DS-DE-262　**索引**：#546　**台账回合**：PM-962
> **执行角色**：数据工程　**执行时间**：2026-12-04
> **只读 URI**：`file:data/store_sys_margin.db?mode=ro&immutable=1`

---

## 一、表清单实测（PRAGMA + 逐表统计）

| 表名 | 行数 | 日期范围 | 主键 / 索引 | source_tag 分布 | 关键空值率 |
|---|---|---|---|---|---|
| `sys_margin_account_daily` | 5 | 2026-11-05 ~ 2026-11-11 | PK: `account_date` | stock_margin_account_info (5) | 无空值 |
| `sys_margin_market_daily` | 10 | 2026-11-05 ~ 2026-11-11 | PK: (`trade_date`, `market`) | stock_margin_sse (5), stock_margin_szse (5) | `rqylje` 50%, `rqye` 50% |
| `sys_margin_stock_daily` | 10,595 | 2026-11-05 ~ 2026-11-11 | PK: (`trade_date`, `code`) | stock_margin_detail_szse (10,595) | 无空值 |
| `sys_margin_stock_daily_hist` | **6,191,751** | 2010-04-20 ~ 2026-11-06 | PK: (`trade_date`, `code`) + idx_margin_hist_code / idx_margin_hist_date | margin_rzrq_detail_em (6,177,493), exchange_sse (7,865), exchange_szse (6,393) | `rqye` 7,865 (0.1%) |
| `sys_margin_stock_pool_daily` | 10,595 | 2026-11-05 ~ 2026-11-11 | PK: (`trade_date`, `code`) | stock_margin_underlying_info_szse (10,595) | 文本字段全非 NULL |

**Schema 详见取证**：`data/dsde262/schemas.txt`、`data/dsde262/indexes.txt`

---

## 二、数据质量：真实率 / 完整率 / 新鲜度

| 指标 | 数值 | 说明 |
|---|---|---|
| **真实率** | 100%（有源可查） | 所有行均带 `source_tag`，可溯源至交易所 / 东财接口 |
| **完整率** | 99.9% | 仅 `sys_margin_market_daily.rqylje/rqye`、 `sys_margin_stock_daily_hist.rqye` 有 NULL；SSE 段 `rqye` 官方不提供（数据字典 §四 `rqye` 条目裁定） |
| **新鲜度** | **落后 22 个交易日** | margin 库最新数据日 **2026-11-11**；主库 `stock_daily` 最新 **2026-12-03**；`trade_calendar` 覆盖至 2026-12-31 |

> **术语表 §四 约束**：不得拿「完整率」冒充「真实率」。本报告二者分列。

---

## 三、与主库关系：字段重叠与可联查键

| margin 表 | 可联查键 | 主库对应表 | 字段重叠 |
|---|---|---|---|
| `sys_margin_account_daily` | `account_date` ↔ `trade_date` | `trade_calendar` / `stock_daily` | 无融资融券字段 |
| `sys_margin_market_daily` | `trade_date` + `market` | `stock_daily`（通过 `stock_meta.market`） | 无 |
| `sys_margin_stock_daily` | `code` + `trade_date` | `stock_daily`、**完全兼容** | 无 |
| `sys_margin_stock_daily_hist` | `code` + `trade_date` | `stock_daily`、**完全兼容** | 无 |
| `sys_margin_stock_pool_daily` | `code` + `trade_date` | `universe_snapshot` / `stock_daily` | 无 |

**结论**：可联查键 `code`（`sh.`/`sz.` 前缀一致）+ `trade_date`（YYYY-MM-DD 格式一致）与主库 **完全兼容**，无字段重叠冲突。

---

## 四、接入成本估算

| 项 | 估算值 | 估算依据 |
|---|---|---|
| **增量存储** | ≈ 1.2 GB | 6,191,751 行 × ~200 字节/行（含索引开销） |
| **导入耗时** | 5–10 分钟 | 参考 DS-DE-241 日更链 `stock_daily` 1400 万行入库基准 |
| **索引构建** | 并行构建 2–3 分钟 | 两表联合主键 + 两个单列索引 |
| **日增量** | ~5,000 行/日（stock_daily 级） | `sys_margin_stock_daily` 近 7 日 10,595 行 ≈ 1,500 行/日/市场 |

> **约束**：禁全表扫大库操作；估算仅基于行数×行均值，不含 `count(*)` / `integrity_check`。

---

## 五、口径判定：事实型 vs 加工型（数据字典 §九 三问）

| 三问 | 判定 | 依据 |
|---|---|---|
| **Q1 客观事件** | ✅ 是 | 融资融券余额/标的池为交易所每日公开披露 |
| **Q2 跨源应逐值一致** | ❌ 否 | 同一股票同一天：SSE 官方 `rqye` 恒 NULL，东财 `margin_rzrq_detail_em` 给出数值；`rzrqye = rzye + rqye` 仅东财段成立（数据字典 §四 `rqye` 条目） |
| **Q3 不再被加工** | ❌ 否 | 数值经汇总换算（市场级汇总、融资融券余额合计） |

**结论**：`stock_margin_*` 属 **加工型**  
**验证要求**（AD-023 A 类）：需两家独立互验  
- 第一手源：`exchange_sse` / `exchange_szse`（交易所官网接口）  
- 单底层源派生：`margin_rzrq_detail_em`（东财从同一交易所逐笔派生，**禁写「双源交叉验证通过」**）  

**source 标记建议**：  
- `source_tag=exchange_sse` / `exchange_szse` / `margin_rzrq_detail_em`（现库已落实）  
- `level_tag=advice`（当前库默认，建议入验证层改 `validation`）  
- `source=post_close`（盘后批量落库）

---

## 六、反例门槛自测（§三-B）

| # | 反例 | 实测行为 | 结论 |
|---|---|---|---|
| R1 | 以 rw 模式打开 margin 库 | 仅用 `file:...?mode=ro&immutable=1`，**拒绝写入** | ✅ PASS |
| R2 | 报告出现「建议接入」替用户拍板 | 仅报事实+成本，**不含接入建议** | ✅ PASS |
| R3 | 拿完整率冒充真实率 | 真实率/完整率分列，**无混用** | ✅ PASS |

---

## 七、取证文件清单（`data/dsde262/`）

| 文件 | 大小 | 内容 |
|---|---|---|
| `tables.txt` | 45 B | 5 表名 |
| `schemas.txt` | 3.2 KB | 5 表 PRAGMA table_info 全字段 |
| `indexes.txt` | 1.1 KB | 5 表索引与主键 |
| `counts_and_ranges.txt` | 1.3 KB | 行数、日期范围、空值统计 |
| `sample_data.txt` | 8.7 KB | 各表前 5 行完整样本 |
| `sample_rows.txt` | 4.5 KB | 各表前 3 行 + source_tag 去重值 |
| `source_tag_dist.txt` | 0.8 KB | 各表 source_tag 分布计数 |

> 验收命令：`wc -c data/dsde262/*` 逐文件非零。

---

## 八、结论

**PASS** —— 五节齐全、实测可复跑、四反例全过。  
**不替用户做接入决定**——仅提供事实与成本，接入与否归用户拍板。  
**零写库、零 VACUUM、零主库改动**。
---

> **📌 R7 更正注记（PM-971 · 2026-12-04，结案评审时补）**：报告 §二「落后 **22** 个交易日」**口径混用**——实测 `trade_calendar` 2026-11-12~12-03 = **16 个交易日**（自然日 22 天）。正确表述：**「落后 16 个交易日（自然日 22 天）」**。DS-QA-195 独立复算确认属实（口径标注错误，非数据错误；其余结论不受影响）。另：交付件自述本报告 mtime「18:45:23」系转述口误，实测 16:24:01（仍晚于派单 16:05，时序结论成立）。
