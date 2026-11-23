# 派单 · SL-DE-074 · D-9 数据就绪门禁核查（三段式基准验证前置，数据工程）

> **派发角色**：守门人（策略线）  
> **承接角色**：数据工程（独立执行会话）  
> **编号**：SL-DE-074（策略线数据工程段，前最大 SL-DE-073）  
> **优先级**：P0（阻塞 SL-AR-002 基准验证全流程）  
> **触发**：SL-AR-002 派单前置核查 §二 D-9 数据就绪门禁核查  
> **性质**：只读核查 + 缺口报告，**不写生产库、不跑因子**

---

## 一、核查目标

在 SL-AR-002 基准因子库批量验证启动前，确认验证环境已满足：

1. **验证 universe（[30亿,200亿] 实筛名单）已装齐** —— `universe_snapshot` 实筛名单覆盖 ≥2 年、截面单期 N≥30
2. **截面单期 N≥30** —— 每期有效标的数达标
3. **覆盖 ≥2 年日线** —— `stock_daily` 覆盖 ≥2 年（≥483 交易日）
4. **历史残缺期判死溯源** —— 识别 SL-DEV-026 等在数据残缺期判死的因子，标记「样本不足·未验证」，待数据齐后重测

---

## 二、核查清单（逐项实测，产出《D-9 核查报告》）

| # | 核查项 | 判据 | 实测方法 | 产出字段 |
|---|---|---|---|---|
| 1 | `universe_snapshot` 有效起点 | ≥2010-01-01 | `SELECT MIN(rebalance_date) FROM universe_snapshot WHERE included=1` | `universe_start` |
| 2 | 实筛名单覆盖年数 | ≥2 年 | `SELECT COUNT(DISTINCT rebalance_date) FROM universe_snapshot WHERE included=1` | `n_periods` |
| 3 | 截面单期最小 N | N≥30 | `SELECT MIN(cnt) FROM (SELECT COUNT(*) cnt FROM universe_snapshot WHERE included=1 GROUP BY rebalance_date)` | `min_n` |
| 4 | `stock_daily` 覆盖交易日 | ≥483 交易日（≥2 年） | `SELECT COUNT(DISTINCT trade_date) FROM stock_daily` | `daily_span` |
| 5 | `stock_daily` 起止日 | 起 ≤2010-01-04 | `SELECT MIN(trade_date), MAX(trade_date) FROM stock_daily` | `daily_start, daily_end` |
| 6 | 历史残缺期识别 | SL-DEV-026 等判死因子所在期是否满足以上 | 对比 `gate1_results.json` 中 `is_periods` 与上述核查 | `deficient_periods[]` |

---

## 三、交付物

- **《D-9 数据就绪门禁核查报告》**（`data/sl-de074/d9_check_report.json`），含：
  - 各核查项实测值 + 通过/不通过判定
  - `deficient_periods[]`：历史残缺期列表（若有）
  - `overall_pass: true/false` —— 任一核查不通过则 false
- 若 `overall_pass=false`：**不得启动 SL-AR-002 基准验证**，改派数据补齐单

---

## 四、执行约束

- **只读**：生产库 `mode=ro + query_only=1`，**不写任何库**
- **不跑因子、不改码、不判 gate、不触样本外**
- 产物落 `data/sl-de074/` 暂存区

---

## 五、编号与依据

- **编号**：SL-DE-074（策略线数据工程段，前最大 SL-DE-073）
- **依据**：SL-AR-002 派单 §二 前置核查；`SL-009` §六 D-9；`01-红线与约束.md` R1/R11
- **上游**：SL-AR-002（架构基准验证派单）的前置核查

---

*守门人派单 · 2026-11-18 09:4x · SL-DE-074 D-9 数据就绪门禁核查 · 数据工程独立执行、只读、不写库*
