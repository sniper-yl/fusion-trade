# 派单 DS-INFRA-003 · 市场宽度接口「0 值」语义修正与 asof 口径归正（P-01）→ 系统线

| 项 | 值 |
|---|---|
| **单号** | **DS-INFRA-003**（双查：流转 0 / 索引 0 / 台账 0） |
| **索引条目** | #473（PM 派单后回写主表） |
| **台账回合** | PM-768（本派单回合）；交付回合 **DEV-xxx**（交付时自取） |
| **派发角色** | PM（系统线） |
| **承接角色** | 系统线 |
| **性质** | 接口修正（含代码改动 → 必派 R11） |
| **优先级** | **P0（第一批第 1 张，必须先于本批其余三张结案）** |
| **依据** | `ui-prototype/PM落地清单-上线前必做-2026-11-30.md` §三 P-01；`派单-数据缺口-DS-INFRA-003.md` 动作 1；2026-11-30 06:5x PM 实测 |

---

## 〇、先说清一件事：原文档对根因的描述不完整

`PM落地清单` 与 `派单-数据缺口-DS-INFRA-003.md` 都把「涨停显示 0 家」归因为**派生表停在 11-06**。PM 在派发前重读 `web/server.py` L676–745 实测后确认：

**主因不是派生表停更，而是 `asof` 取了日历日。**

```python
# web/server.py L688-692 现状
row = conn.execute(
    "SELECT MAX(trade_date) FROM trade_calendar WHERE is_open=1 AND trade_date <= ?",
    (datetime.datetime.now().strftime("%Y-%m-%d"),),
).fetchone()
asof = row[0] if row and row[0] else ...
```

实测（2026-11-30 06:5x）：

| 项 | 实测值 |
|---|---|
| `trade_calendar` 中 `<= 今天` 的最近开市日 | **2026-11-30**（今天，周一） |
| `stock_daily` 的 `MAX(trade_date)` | **2026-11-27** |
| 结论 | `asof=11-30`，但库里**没有任何 11-30 的数据** |

后果：`stock_daily WHERE trade_date='2026-11-30'` 返回 0 行 → `up/flat/down/volume/amount` 全 0；四张派生表查 11-30 也是 0 行 → `limit_up/limit_down/lianban/zhaaban` 全 0。

**这层缺陷比派生表停更更致命**：即使 P-02 把派生表补到 11-27，只要 `asof` 仍落在日历日 11-30，页面照样显示 0。**本单不修，P-02 等于白做。**

> 附带确认：`stock_limit_down`、`stock_unlock` 两表**均不存在**（`sqlite_master` 双查为空）。L717 的循环对它们执行 `SELECT COUNT(*)` 后抛异常，被 L730 `except Exception: pass` 吞掉，`limit_down` 恒为 0。

---

## 一、改造范围

### R-1 `asof` 改为取数据日（核心）

- 现状：`asof` = `trade_calendar` 中 `<= 今天` 的最近开市日 → 与库内实际数据脱钩
- 改为：`asof` = `MAX(trade_date) FROM stock_daily`（**数据真实截止日**）
- 同时返回两个新字段，供前端与运维区分：
  - `calendar_asof`：日历最近的交易日（今天）
  - `lag_sessions`：`calendar_asof` 与 `asof` 之间相差的交易日数（按 `trade_calendar` 计数，**不得用自然日**）
- **理由**：该接口回答的是「数据到哪天」，不是「今天是哪天」。混用两者正是"页面骗人"的根源。

### R-2 派生表逐表 `null` 语义

对每张派生表：先查自身 `MAX(trade_date)`，再与 `asof` 比较。

| 情形 | 返回 |
|---|---|
| `latest == asof` | 真实计数 |
| `latest < asof` | `null` + 该表 `stale_since: "<latest>"` |
| 表不存在 | `null` + `errors[]` 记 `{"field":"limit_down","reason":"missing_table"}` |

覆盖表：`stock_limit_up` / `stock_limit_down` / `stock_lianban` / `stock_zhaaban`。

> `stock_limit_down` 与 `stock_unlock` 建表归 **P-11（DS-INFRA-007）**，本单**只做不存在时的 null 返回**，不建表。

### R-3 异常不再静默

- 移除 L712、L730 两处 `except Exception: pass`
- 改为显式捕获，把错误收进返回值 `errors: [{field, reason}]`，**接口仍返回 HTTP 200**
- 禁止用 0 冒充"查询成功但结果为空"

### R-4 占位字段显式化

- `max_board: 0`、`prev_limit_perf: None` 目前是硬编码，调用方无法区分"真是 0"与"没实现"
- 改为 `null`，并在 `pending: ["max_board","prev_limit_perf"]` 中列出

---

## 二、硬边界

| 禁止 | 说明 |
|---|---|
| 不改涨跌口径 | `close > open` 的判断（L694）属 **P-04 / DS-INFRA-004**，本单不动 |
| 不写库 | 全程 `mode=ro`，零写 |
| 不改前端 | v5 已按「null → 未更新」设计，前端零改动是硬约束 |
| 不动 `/api/indices` | 该接口的 asof 回退逻辑另议，不在本单 |
| 不建表 | `stock_limit_down` / `stock_unlock` 建表归 P-11 |

---

## 三、验收门槛（逐条过，缺一不结案）

| # | 判据 | 判法 |
|---|---|---|
| 1 | `data_through`（或 `asof`）= `2026-11-27`，非 `2026-11-30` | curl 接口看返回值 |
| 2 | `lag_sessions` = 1（11-27→11-30 差 1 个交易日） | 手工按 `trade_calendar` 复核 |
| 3 | `limit_up` 为 `null`，且 `stale_since="2026-11-06"` | curl |
| 4 | `limit_down` 为 `null`，`errors` 含 `missing_table` | curl |
| 5 | `up/flat/down` 为 11-27 的真实聚合值（当日 5,219 只），**不为 0** | 与 `sqlite3` 直查对拍 |
| 6 | 派生表补更到 11-27 后（P-02 完成），`limit_up` 自动变真数字，**接口代码零改动** | 补更后重跑同一 curl |
| 7 | 前端页面涨停处显示「未更新至 11-06」，不显示 `0 家` | 截图 |
| 8 | 零写库、不改 `web/src/`、不动 gate | md5 + git diff |
| 9 | R11 独立复核 | 交付后必派 |

> 判据 5 只要求"非 0 且与直查一致"，不要求口径正确——口径正确归 P-04。

---

## 四、交付后动作

1. PM 粗评（对照上表逐条核）
2. **必派 R11**（含代码改动）
3. 结案后回写主表 #473 状态

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-30 · PM-768 · 派 DS-INFRA-003（P-01，第一批①）· 根因校正：asof 取日历日而非数据日 · 必派 R11*
