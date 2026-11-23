# gate 单 · 阶段1 gate1 因子级预注册（B-2 完成后追加）

> 建档：**项目经理（兼产品 · 兼架构）**　日期：2026-11-06 02:20
> 依据：`gate单-阶段1-gate1-预注册.md` §五（待追加）、`审查-阶段1-B4-PM.md` §二任务1（截面编排）
> 说明：本预注册为 gate1 重跑前置必要条件，须于重跑前落盘。

---

## 一、预注册规则（R3/R6）
1. 本次 gate1 重跑涉及的因子清单（23 个，见注 1）
2. 每个因子的预期：
   - 因子窗口：`trade_date <= rebalance_date`（截面截断，无前视 R2）
   - 收益窗口：`trade_date > rebalance_date` 后 5 日收益，经 `apply_hfq` 单点（无 reb 后数据混入 R4）
   - 单期 N 门禁：≥ 30（D-9，自动剔除）
3. 试验次数：本次 gate1 重跑**计入总试验次数 1 次**（R6 自定义因子上限 20 个，23 因子 +3 计入）

---

## 二、23 个因子清单（来源：`universe_snapshot.included=1` × 23 因子）
本次重跑将跑全部 23 个因子的截面 IC，单期 N≥30 则给出布尔准入结论，N<30 则 passed=None + 「样本不足·未验证」。

**清单（代码：`CROSS_SECTION`）**：
`amount_ma5`, `amount_ma10`, `amount_ma20`, `amount_ma60`, `amount_ma120`,
`close_ma5`, `close_ma10`, `close_ma20`, `close_ma60`, `close_ma120`,
`volume_ma5`, `volume_ma10`, `volume_ma20`, `volume_ma60`, `volume_ma120`,
`high_ma5`, `high_ma10`, `high_ma20`,
`low_ma5`, `low_ma10`, `low_ma20`,
`turnover_value`, `adj_factor`

注 1：清单为 `src/factors/pipeline.py` 中 `compute_factors` 输出的 23 个默认因子；本次重跑无自定义因子，R6 试验次数增量 =1。

---

## 三、预注册确认
本预注册已落盘 → 满足 `gate单-阶段1-gate1-预注册.md` §四所有前置条件：
1. ✅ N-5 方案 B 落盘（精简库 2.27 MB，测试后 C 盘零增长）
2. ✅ B-2 完成（factors/admission/selection/backtest 四方接入 `universe_snapshot`）
3. ✅ 测试/质量独立复核（已完成，86 passed + 4 条 SQL 证据）
4. ✅ 因子级预注册（本文件已落盘）

**下一步**：通知守门人用生产库全量成分股（2,735 只 × 24 期 ×23 因子）重跑 gate1，输出 gate1 复核报告（明示流动性 4.5% 口径、因子单期 N 分布、IC 通过率）。
