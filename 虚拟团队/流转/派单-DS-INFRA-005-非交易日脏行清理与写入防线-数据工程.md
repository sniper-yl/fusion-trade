# 派单 DS-INFRA-005 · 非交易日脏行清理与写入防线（P-03）→ 数据工程

| 项 | 值 |
|---|---|
| **单号** | **DS-INFRA-005**（双查：流转 0 / 索引 0 / 台账 0） |
| **索引条目** | #475（PM 派单后回写主表） |
| **台账回合** | PM-768（本派单回合）；交付回合 **DE-xxx**（交付时自取） |
| **派发角色** | PM（系统线） |
| **承接角色** | 数据工程 |
| **性质** | 脏数据清理 + 代码防线（含代码改动 → 必派 R11） |
| **优先级** | **P1（第一批第 2 张，与 DS-INFRA-003 并行，无前置依赖）** |
| **依据** | `PM落地清单` §三 P-03；`派单-数据缺口-DS-INFRA-003.md` 动作 3、动作 4；2026-11-30 06:5x PM 实测 |

---

## 〇、必须先纠正一处方向性错误：`market_judgement` 的周日行不是脏数据

旧文档 P-03 写「`realtime_daily_snapshot` 在 11-28、11-29 各写了 2,731 行……`market_judgement` **也有一行周日的**」，把两者并列为同类脏数据。**实测两者性质相反，照旧文档删会破坏功能。**

### 对比证据

| 项 | `realtime_daily_snapshot` 11-28 行 | `market_judgement` 11-29 行 |
|---|---|---|
| `quote_ts` | **2026-11-27**（行情是前一天的） | — |
| `ingested_at` | **2026-11-28T15:04:32**（周六真写入） | 2026-11-29 08:38:46 |
| `source` | `realtime` / `vendor=sina_realtime`（无任何特殊标记） | **`dsde222_nontrading_day_view_v2`** |
| `stage` | — | 「放量普涨（**11-27 事实视图**）」 |
| `basis` 原文 | — | 「2026-11-29 为非交易日（周日）；本行为大盘研判端点当日取数的**视图行**，内容=最近交易日 2026-11-27 收盘事实」 |
| 内容比对 | 与 11-27 按 code 比对，**2,708 行 close 完全相同** | 明确声明是 11-27 事实 |
| 定性 | **真脏行** | **有意设计的视图行** |

**`market_judgement` 的 11-29 行必须保留。** 它的作用：用户在周日打开页面时能看到最近交易日的研判事实，而不是空白。删掉等于让周日页面变空。

**本单只删 `realtime_daily_snapshot` 的周末行，不动 `market_judgement`。**

---

## 一、已知脏数据清单（PM 实测，可直接作为盘点基线）

### 1.1 `store_sys_realtime.db` → `realtime_daily_snapshot`

| 日期 | 行数 | 性质 |
|---|---|---|
| 2026-11-27 | 2,708 | 正常交易日 |
| 2026-11-28（周六） | **2,731** | 脏行，内容=11-27 复制 |
| 2026-11-29（周日） | **2,731** | 脏行，内容=11-27 复制 |

- `trade_calendar` 中**不存在** 11-28、11-29（确认非交易日）
- 合计待删 **5,462 行**
- 根因：`scripts/rt_realtime_poll.py` **L204**
  ```python
  trade_date = datetime.now(CST).strftime("%Y-%m-%d")   # 直接用当天日期，无交易日判定
  ```
  该值在 L279–282 作为 `INSERT ... ON CONFLICT(code, trade_date)` 的主键之一，周末就写出周末行。

### 1.2 `fusiontrader_sim.db` → `trade_log`

4 行周末记录，全部 `source='manual'`，均为测试痕迹：

| entry_date | exit_date | code |
|---|---|---|
| 2026-11-28 | NULL | sh.600519 |
| 2026-11-28 | 2026-11-29 | sh.600519 |
| 2026-11-28 | NULL | sh.600519 |
| 2026-11-28 | NULL | sh.600001 |

> 注意：`trade_log` **没有 `trade_date` 列**，日期字段是 `signal_date` / `entry_date` / `exit_date`。按 `trade_date` 查会直接报 `no such column`。

---

## 二、改造范围

### R-1 只读盘点并出具清单

- 对 `realtime_daily_snapshot` 全库扫一遍，列出**所有** `trade_date` 不在 `trade_calendar` 中的行（不止 11-28/29，可能还有更早的历史周末行）
- 对 `fusiontrader_sim.db` 的 `trade_log` / `position_snapshot` 同样扫 `entry_date` / `exit_date` / 快照日期
- 输出清单：表 / 日期 / 行数 / 样例主键。**只读，不删。**

### R-2 备份后删除

- 先备份（`.bak-YYYYMMDD`），记录删除前后 `COUNT(*)` 与文件 sha256
- 仅删除 R-1 清单中确认的非交易日行
- **`market_judgement` 一行都不删**

### R-3 代码防线：`rt_realtime_poll.py`

- **L204 加交易日判定**：`trade_date` 必须存在于 `trade_calendar`（**不要用 `weekday()<5`**——调休日会误判，这条已在 DS-DE-155 踩过）
- 非交易日：跳过写入，记日志 `skip_non_trading_day`，退出码 0（不算失败）
- 加断言：`trade_date == date(quote_ts)`，不等则跳过并告警
- 保留 L295 的 30 天滚动清理

### R-4 SIM 库测试数据处理

- 4 行 `source='manual'` 的周末记录：**删除**（它们是录入测试的痕迹，不是真实决策记录）
- 删除前确认 `source` 确为 `manual`；若存在 `simulated` 的周末行，**不删，改为报告**（那可能是引擎 bug，需另单）

---

## 三、硬边界

| 禁止 | 说明 |
|---|---|
| 不删 `market_judgement` 任何行 | 11-29 是视图行，删了周日页面空白 |
| 不"补" 11-28 / 11-29 的数据 | 周末本来无行情 |
| 不删 `simulated` 来源的周末行 | 先报告，那属引擎 bug |
| 不用 `weekday()` 判交易日 | 调休会误判，必须查 `trade_calendar` |
| 不改前端 | v5 零改动 |
| 不动 `stock_daily` | 主表无周末行，不在本单范围 |

---

## 四、验收门槛

| # | 判据 |
|---|---|
| 1 | R-1 盘点清单出具，覆盖全库（不止 11-28/29） |
| 2 | `realtime_daily_snapshot` 中 `trade_date NOT IN (SELECT trade_date FROM trade_calendar)` 的行数 = **0** |
| 3 | `market_judgement` 的 11-29 视图行**仍在**，`source` 标记完好 |
| 4 | 备份文件存在，删前删后 `COUNT(*)` 差值与清单一致，sha256 留痕 |
| 5 | 非交易日试跑 `rt_realtime_poll.py`：**0 行写入**，日志有 `skip_non_trading_day` |
| 6 | 交易日试跑：正常写入，`trade_date == date(quote_ts)` 全部成立 |
| 7 | SIM 库 `trade_log` 无 `source='manual'` 的周末行 |
| 8 | 零写非目标表、不动 gate |
| 9 | R11 独立复核 |

---

## 五、交付后动作

1. PM 粗评
2. **必派 R11**
3. 结案后回写主表 #475

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-30 · PM-768 · 派 DS-INFRA-005（P-03，第一批②）· 纠正方向性错误：market_judgement 周日行是视图行不是脏行，须保留 · 必派 R11*
