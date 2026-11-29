# 派单 DS-INFRA-006 · 数据资产新鲜度视图与接口（P-05）→ 系统线

| 项 | 值 |
|---|---|
| **单号** | **DS-INFRA-006**（双查：流转 0 / 索引 0 / 台账 0） |
| **索引条目** | #477（PM 派单后回写主表） |
| **台账回合** | PM-768（本派单回合）；交付回合 **DEV-xxx**（交付时自取） |
| **派发角色** | PM（系统线） |
| **承接角色** | 系统线 |
| **性质** | 建视图 + 改接口（含代码改动 → 必派 R11） |
| **优先级** | **P1（第一批第 4 张）** |
| **前置** | DS-INFRA-004（P-02）补数完成 —— **但视图本体现可先建**，`lag` 会如实显示"落后 15"，属正确行为 |
| **依据** | `PM落地清单` §三 P-05；`派单-数据缺口-DS-INFRA-003.md` 动作 6；2026-11-30 06:5x PM 实测 |

---

## 〇、现状：接口返回的不是页面要的东西

```python
# web/server.py L1185
@app.get("/api/data/assets")
def data_assets():
    rows = conn.execute("""SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes
                           FROM data_source_registry WHERE notes NOT LIKE '%禁用%' ...""")
```

三个问题：

| 问题 | 实测 |
|---|---|
| **返回的是登记编号，不是表名** | `name` 列实际值是 `DA-BASE-10` / `DA-CMN-09` / `DA-CMN-14-exhibit` 这类资产代码，页面上无法对应到「stock_daily 日线」 |
| **没有 `latest` / `lag`** | 只有 `cover_start` / `cover_end`，那是**登记时写死的**，不随数据更新 |
| **覆盖面不足** | registry 共 52 行，但页面要的 13 张核心表**只登记了 3 张** |

这就是 UI v5 只能把那 13 行做成前端常量的原因。**本单把这 13 行变成后端真实返回值，前端结构不用改。**

---

## 一、13 张表实测基线（2026-11-30 06:5x，可直接作为验收对拍值）

| # | 表 | 库 | 日期列 | 最新日 | 落后（交易日） |
|---|---|---|---|---|---|
| 1 | `stock_daily` | PROD | `trade_date` | 2026-11-27 | 0（基准） |
| 2 | `min_bar` | MIN | `trade_date` | **2026-11-09** | **14** |
| 3 | `stock_xdxr_event` | PROD | **`ex_date`** | 2026-11-27 | 0 |
| 4 | `stock_l4_fund_flow_eastmoney` | PROD | `trade_date` | 2026-11-27 | 0 |
| 5 | `index_benchmark` | BENCH | `trade_date` | 2026-11-27 | 0 |
| 6 | `realtime_daily_snapshot` | RT | `trade_date` | **2026-11-29** ⚠️ | — |
| 7 | `stock_lhb_detail` | PROD | `trade_date` | 2026-11-11 | 12 |
| 8 | `stock_dzjy_detail` | PROD | `trade_date` | 2026-11-18 | 7 |
| 9 | `daily_market_cap` | PROD | `trade_date` | 2026-11-19 | 6 |
| 10 | `stock_st_history` | PROD | `trade_date` | 2026-11-19 | 6 |
| 11 | `stock_limit_up` | PROD | `trade_date` | **2026-11-06** | **15** |
| 12 | `stock_lianban` | PROD | `trade_date` | **2026-11-06** | **15** |
| 13 | `stock_zhaaban` | PROD | `trade_date` | **2026-11-06** | **15** |

**两处最容易写错**：
- **#3 `stock_xdxr_event` 的日期列是 `ex_date`，不是 `trade_date`**（写错会静默查空）
- **#6 的 `MAX(trade_date)` = 2026-11-29，那是周末脏行的日期**，比基准还"新"

---

## 二、改造范围

### R-1 建视图 `v_data_asset_freshness`

固定 13 行，字段：`table_name` / `db_alias` / `date_col` / `latest` / `lag` / `cover_start` / `source` / `is_stale`。

**三条硬口径：**

1. **`latest` 必须过滤非交易日**
   ```sql
   SELECT MAX(trade_date) FROM realtime_daily_snapshot
    WHERE trade_date IN (SELECT trade_date FROM trade_calendar)
   ```
   理由：#6 的脏行（11-29）会让 `latest` 超前于基准、`lag` 变成负数。**本单不能依赖 DS-INFRA-005 先把脏行清完**（两单并行），视图必须自己防御。

2. **`lag` 按 `trade_calendar` 数交易日，不得用自然日**
   ```sql
   SELECT COUNT(*) FROM trade_calendar
    WHERE trade_date > :latest AND trade_date <= :data_through
   ```

3. **`data_through` = `MAX(stock_daily.trade_date)`**，与 DS-INFRA-003 修正后的 `asof` 口径一致。

### R-2 改造 `/api/data/assets` 读视图

- 返回结构对齐前端 v5 的 `DATA_ASSETS` 形状（`t` / `from` / `latest` / `lag` / `scope` / `src` / `note`）
- **保留旧字段兼容**：`assets` 数组内同时给 `cover_start` / `frequency` / `quality_status`，避免其他调用方断掉
- 13 行必须齐，顺序稳定

### R-3 新增 `/api/data/freshness`

状态条需要的三项 + 逐表明细：

```json
{
  "dataThrough": "2026-11-27",
  "derivedLimitThrough": "2026-11-06",
  "derivedLimitLag": 15,
  "assets": [{"table":"stock_limit_up","latest":"2026-11-06","lag":15}, ...]
}
```

**口径裁定（已定，不讨论）：`derivedLimitThrough` 只取涨停三表**（`stock_limit_up` / `lianban` / `zhaaban`）的 `MAX(trade_date)` **最小值**。
市值 / ST **不进**状态条，只在资产表逐行显示。

### R-4 `is_stale` 判定

- `lag == 0` → `false`（正常）
- `1 <= lag <= 3` → `false`，但前端标黄
- `lag > 3` → `true`（标红）
- **判据在后端算完返回布尔值，前端不自行判断阈值**

---

## 三、硬边界

| 禁止 | 说明 |
|---|---|
| 不改 `data_source_registry` | 登记表保持原样，视图独立 |
| 不改前端 | v5 已按「后端给什么显示什么」设计 |
| 不把 `derivedLimitThrough` 扩到 5 张表 | 已裁定只取涨停三表 |
| 不用自然日算 `lag` | 必须查 `trade_calendar` |
| 不在视图里 JOIN 大表 | `min_bar` 87GB，只查 `MAX()`，禁止全表扫 |

---

## 四、验收门槛

| # | 判据 |
|---|---|
| 1 | 视图返回 **13 行**，表名与上表逐字一致 |
| 2 | 每行 `latest` 与《一、实测基线》表一致（补数后按新值） |
| 3 | `stock_xdxr_event` 的 `date_col = ex_date`，`latest = 2026-11-27` |
| 4 | `realtime_daily_snapshot` 的 `latest = 2026-11-27`（**不是 11-29**），`lag` 非负 |
| 5 | 涨停三表 `lag = 15`；`derivedLimitLag = 15` |
| 6 | `/api/data/freshness` 四项齐（`dataThrough` / `derivedLimitThrough` / `derivedLimitLag` / `assets`） |
| 7 | 页面状态条第四项「派生表」显示"落后 15 个交易日"，资产表 13 行每行有最新日期与落后 |
| 8 | 补数完成后（DS-INFRA-004 结案），`lag` 归零、`is_stale` 自动转 `false`，**前端零改动** |
| 9 | 视图查询响应 < 1 秒 |
| 10 | 零写库、不改 registry、不动 gate |
| 11 | R11 独立复核 |

---

## 五、交付后动作

1. PM 粗评
2. **必派 R11**
3. 结案后回写主表 #477

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-30 · PM-768 · 派 DS-INFRA-006（P-05，第一批④）· 关键：视图须自过滤非交易日，否则实时表 lag 为负 · 必派 R11*
