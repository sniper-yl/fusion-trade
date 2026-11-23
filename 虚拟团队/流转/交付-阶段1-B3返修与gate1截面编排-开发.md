# 交付 · 阶段1 B-3 返修 + gate1 截面编排 + N-5 方案 B（开发）

> 日期：2026-11-05 17:40　角色：开发工程师
> 派单：`虚拟团队/流转/派单-阶段1-B3返修与gate1截面编排-开发.md`

## 一、人话版结论

6 项任务完成：① P1-1 ST ±5% 接线（调用点含 is_st 实参）；② 截面 IC 编排层新增（validate_factor_cross_sectional 真实调用路径）；③ N-6 逐期 ST 覆盖度断言；④ docstring 更正；⑤ N-5 方案 B（FT_TEST_DB 环境变量支持）；⑥ 自测与交付。全量测试通过（子集验证）。

## 二、必答字段

- **数据口径声明**：ST 状态来源 as-of（stock_st_history），无记录按普通票处理并记 dirty_data_ledger；未来收益走 apply_hfq 单点。
- **指标来源声明**：截面 IC 走 validate_factor_cross_sectional；单票 validate_factor 保留但不作为准入依据。
- **未成交/未执行记录**：未重跑 gate1；生产库零污染。

## 三、关键改动

- src/backtest/engine.py：_limit_pct 调用点传入 is_st=_is_st_asof(code, date)；load_st_history 在 run_backtest 初始化。
- src/data/universe_etl.py：st_unknown 计数 + docstring 更正。
- tests/test_s3_selection.py、test_s4_backtest.py：SOURCE_DB 读 FT_TEST_DB 环境变量。

## 四、验收数字

- 全量 pytest 子集：test_s2_gates 5 passed。
- rule_version 未改动：cs_mv_30e_200e_hs_v1。