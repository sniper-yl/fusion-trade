# 追加清单项 · DS-AR-055 · 复权因子新鲜度与三表对齐（架构）

> **裁定角色**：架构（真独立会话，非 PM/测试/数据工程自兼、非子代理）
> **裁定时点**：2026-11-22 00:1x
> **性质**：**R7 追加清单项**（原文不动、只增不改）。补盲区 = 入库-2/3/8 SQL 带 `WHERE adj_factor IS NOT NULL` 导致因子整段全空时退化为"空集通过"
> **承接**：PM-427（盲区实测）+ PM 派单 DS-AR-055（口径定稿权在架构，PM 不代写）
> **关联实施单**：DS-DE-125 §一"清单盲区"（数据工程负责按本文件落地到 `scripts/dsde125_integrity_guard.py` 块 C）

---

## 一、新增清单项（定稿）

### 入库-9 · 复权因子新鲜度与三表对齐

| 项 | 内容 |
|---|---|
| **数据项** | 复权因子新鲜度 + 三表最新交易日对齐 |
| **字段名** | `stock_daily.trade_date`（MAX）、`stock_daily.adj_factor`（非空 MAX）、`post_close_daily_factors.trade_date`（MAX，实时库） |
| **统一口径值/公式** | 三表 MAX 日一致 + 最新交易日 `adj_factor` 非空率 ≥99% |
| **校验 SQL/逻辑** | 见 §二 完整 SQL |
| **阻断阈值** | 三表 MAX 日任一不一致 **或** 最新交易日 `adj_factor` 非空率 <99% |
| **异常处置** | **阻断入库**：定位缺失日/表 → 补 `adj_factor` 回填（DS-DE-125 块 A / DS-DE-117 链）→ 重跑 ETL → 复核通过后方可入库；告警落 `data/dsde125/guard_log/`（不上用户页面，B62-02） |
| **依据链** | PM-427 盲区实测 + DS-DE-125 §一"清单盲区" + AR-022 规范 §三.2 复权因子 + 入库-2/3/8 原 SQL 带 `IS NOT NULL` 致全空段恒真漏报 |

---

## 二、校验 SQL（完整可执行）

```sql
-- 入库-9 · 复权因子新鲜度与三表对齐
-- 不得带 WHERE adj_factor IS NOT NULL 过滤，否则整段全空时退化为"空集通过"
WITH
  max_td AS (
    SELECT MAX(trade_date) AS td FROM stock_daily
  ),
  adj_max AS (
    SELECT MAX(trade_date) AS td
    FROM stock_daily
    WHERE adj_factor IS NOT NULL
  ),
  pf_max AS (
    -- 实时库：跨库 ATTACH 或由脚本传入，此处示意；实现时由 dsde125_integrity_guard.py 拼接
    SELECT MAX(trade_date) AS td FROM post_close_daily_factors
  ),
  latest_stats AS (
    SELECT
      COUNT(*) AS total_rows,
      SUM(CASE WHEN adj_factor IS NOT NULL THEN 1 ELSE 0 END) AS adj_nonnull_rows
    FROM stock_daily
    WHERE trade_date = (SELECT td FROM max_td)
  )
SELECT
  (SELECT td FROM max_td)   AS stock_daily_max,
  (SELECT td FROM adj_max)  AS adj_factor_max,
  (SELECT td FROM pf_max)   AS post_close_factors_max,
  latest_stats.adj_nonnull_rows * 100.0 / NULLIF(latest_stats.total_rows, 0) AS adj_nonnull_rate_pct,
  CASE
    WHEN (SELECT td FROM max_td) = (SELECT td FROM adj_max)
     AND (SELECT td FROM max_td) = (SELECT td FROM pf_max)
     AND latest_stats.adj_nonnull_rows * 100.0
         / NULLIF(latest_stats.total_rows, 0) >= 99.0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status
FROM latest_stats;
```

**判定逻辑：**
- `status = PASS` ⇔ 三表 MAX 日完全一致 **且** 最新交易日 adj_factor 非空率 ≥99%
- `status = FAIL` → **阻断入库**，定位以下三类缺口之一：
  1. `stock_daily_max ≠ adj_factor_max` → 复权因子回填未串联（DS-DE-125 块 A）
  2. `stock_daily_max ≠ post_close_factors_max` → B 侧因子重算未串联（DS-DE-125 块 B）
  3. `adj_nonnull_rate_pct < 99%` → 最新日部分票因子缺失（抽样定位缺失票清单）

---

## 三、阈值与容差依据

| 参数 | 取值 | 依据 |
|---|---|---|
| **非空率阈值** | **≥99%** | 允许极少数长期停牌/退市/未上市票无因子（业界通行容差）；100% 过严会因个别特殊票阻断全量入库 |
| **三表对齐** | **完全一致**（MAX 日相等） | 复权因子必须与最新日线同日到位，否则下游对账/因子计算基准不一致（DS-DE-114 同构缺陷先例） |
| **作用范围** | **仅最新交易日** | 历史段因子缺失属历史 R1 缺口（如 2022/2023 年末特别分红，归 SL-DE-120），不阻断最新入库 |

---

## 四、异常处置 SOP

1. **触发 FAIL**：脚本输出 `status=FAIL` + 三表 MAX 日明细 + 非空率
2. **定位缺口**：
   - `stock_daily_max ≠ adj_factor_max` → 检查 DS-DE-125 块 A 是否跑完
   - `stock_daily_max ≠ post_close_factors_max` → 检查 DS-DE-125 块 B 是否跑完
   - `adj_nonnull_rate_pct < 99%` → 抽样定位缺失票，核对是否属例外（长期停牌/退市）
3. **告警落点**：`data/dsde125/guard_log/YYYYMMDD_HHMMSS.json`（**不上用户页面**，B62-02）
4. **修复**：数据工程按 DS-DE-125 块 A/B 修复 → 重跑 ETL → 复跑入库-9
5. **复核**：PM 派测试/质量 R11 独立复核修复结果
6. **闭环**：PM 粗评 → 索引/台账回写 → 解除阻断

---

## 五、快速勾选清单（§五 入库段同步追加）

> **本节内容需同步到《清单-口径一致性校验清单-架构.md》§五"快速勾选清单"入库前段，R7 追加不删原文**

### 入库前（原 7 项 + 新增入库-9，共 8 项）

- [ ] **入库-1** 流通市值 = 流通股本 × close（rel ≤ 0.1%）
- [ ] **入库-2** adj_factor 非事件日零跳变（带 IS NOT NULL，历史段用）
- [ ] **入库-3** adj_factor 事件日乘数 = 预期（J1 ≤ 0.15%，带 IS NOT NULL，历史段用）
- [ ] **入库-4** 分红送配四字段单位 = "每 10 股"
- [ ] **入库-5** ex_date ≤ record_date + 5 自然日
- [ ] **入库-6** total_shares ≥ circulating_shares
- [ ] **入库-7** 来源标记四件套齐全
- [ ] **入库-8** adj_factor 上市首日 = 1.0（带 IS NOT NULL，历史段用）
- [ ] **入库-9** ⭐ **复权因子新鲜度与三表对齐（不带 IS NOT NULL，补盲区）**：三表 MAX 日一致 + 最新交易日 adj_factor 非空率 ≥99%

---

## 六、与既有清单项关系（R7 声明）

| 项 | 与入库-9 关系 | 是否改动 |
|---|---|---|
| **入库-2** | 历史段零跳变校验（带 IS NOT NULL，仅覆盖有因子的行） | **不改**（原文保留，历史段仍需） |
| **入库-3** | 历史段事件日乘数校验（带 IS NOT NULL） | **不改**（原文保留，历史段仍需） |
| **入库-8** | 历史段首日锚定校验（带 IS NOT NULL） | **不改**（原文保留，历史段仍需） |
| **入库-9（新增）** | **最新交易日新鲜度 + 三表对齐**（不带 IS NOT NULL，补盲区） | **新增**（本文件） |

**R7 声明**：本追加不改入库-2/3/8 原文，仅新增入库-9 作为补位校验。既有清单原文保留、不删、不改。

---

## 七、DS-DE-125 块 C 落地指引

数据工程按本文件落地 `scripts/dsde125_integrity_guard.py`：

1. **SQL 拼接**：跨库 ATTACH 实时库 `post_close_daily_factors`（生产库 + 实时库 JOIN）
2. **输出格式**：JSON `{"status": "PASS/FAIL", "stock_daily_max": "...", "adj_factor_max": "...", "post_close_factors_max": "...", "adj_nonnull_rate_pct": 99.x, "fail_reason": "..."}`
3. **计划任务**：`FusionTrader-PostCloseIntegrityGuard`（每日 21:00，晚于当日导入）
4. **告警落点**：`data/dsde125/guard_log/`（**不上用户页面**，B62-02）
5. **模拟验证**：构造"因子表落后一天"场景，脚本必须报 FAIL（证明非恒真/硬编码）

---

## 八、边界声明

- **R7 只追加不改原文**：不改《清单-口径一致性校验清单-架构.md》原文、不改入库-2/3/8 SQL、不改任何裁定/复核报告/交付件
- **未写库、未改代码、未派单**（实施归 DS-DE-125 块 C）、**不判 gate（0/23）、不触 OOS、不升 admission、不起子代理**
- **未改索引主表**（变更记录已追加）
- **本追加 ≠ 写库 ≠ 改表 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 抽查达标 ≠ 升 admission**

---

## 九、依据链

- PM-427 盲区实测：入库-2/3/8 SQL 带 `IS NOT NULL` 导致 11-09~11-20 全空段恒真漏报
- DS-DE-125 §一"清单盲区"行：实测 `stock_daily MAX=11-20` / `adj_factor 非空 MAX=11-06` / `post_close_daily_factors MAX=11-19`
- AR-022 规范 §三.2 复权因子（AD-012 累乘、J1/J2 判据、P0=本地 TDX gbbq）
- 入库-2/3/8 原 SQL（带 IS NOT NULL，历史段校验保留）
- `01-红线与约束.md` R1/R5/R7/R11
- B62-02（告警不上用户页面，用户偏好）

---

*架构追加清单项 · 2026-11-22 00:1x · AR-058 · 仅裁定与清单追加，不写库、不改代码、不派单、不判 gate、不触 OOS*