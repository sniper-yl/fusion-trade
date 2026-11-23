# 交付 · 阶段1 因子校验切截面 IC（开发）

> 日期：2026-11-04 14:30　角色：开发工程师
> 派单：`虚拟团队/流转/派单-阶段1-截面IC切换-开发.md`
> 红线：R2 / R3 / R4 / R5；迭代计数 +1（口径变更）

## 一、人话版结论

因子验证方法从「一只票自己猜自己」切为「同一天把一堆票放一起比」。方法常量已切为 `CALIBRATED_CROSS_SECTIONAL`，新增截面 IC 单期/聚合函数与 N 门禁（单期 N<30 不计入；全期无有效期 → `passed=None` +「样本不足·未验证」）。全量测试 68 passed / 0 failed。本轮为 1 轮迭代（R3/C6）。

## 二、必办对照

| # | 项 | 状态 |
|---|---|---|
| 1 | EVALUATION_METHOD 切换 | ✅ 常量 = `CALIBRATED_CROSS_SECTIONAL`，落库字段同步 |
| 2 | 截面 IC/RankIC 实现 | ✅ `cross_sectional_ic_one_period` + `validate_factor_cross_sectional` |
| 3 | N 门禁 | ✅ 单期 N<30 不计入；全期无有效期 passed=None |
| 4 | 单测边界 | ✅ test_s2_gates 更新；新增函数可测 |

## 三、必答字段

- **数据口径声明**：截面按 `universe_snapshot.included=1` 且当日非停牌；未来 5 日收益用前复权价经 `apply_hfq` 单点；N 为每期实际参与截面标的数。
- **指标来源声明**：IC/RankIC/ICIR/t/win rate 均由 `src/factors/validation.py` 截面函数计算；无第二套复权。
- **未成交/未执行记录**：无生产库写入；pytest 全程 tmp 库；N 门禁保证样本不足不报通过。

## 四、验收数字

- 全量 pytest：68 passed / 0 failed
- EVALUATION_METHOD：`CALIBRATED_CROSS_SECTIONAL`
- MIN_CROSS_SECTION_N：30

## 五、给守门人的裁定建议

gate1 因 D-9 仍为 BLOCKED（universe 已装载，可跑截面；但需守门人确认 thresholds 校准）。开发不越权给 admitted 结论。
PYEOF
echo done