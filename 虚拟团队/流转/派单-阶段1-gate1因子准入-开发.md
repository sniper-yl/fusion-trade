# 派单-阶段1-gate1因子准入-开发.md

&gt; 性质：策略线阶段1 gate1 第一关，因子准入。
&gt; 承接：gate单-阶段1-正式准入.md。

---

## 需求背景
现有 23 因子全库处于 pending 状态，无任何因子通过可用于策略判断的准入校验。gate1 的目标：把首批可采信因子从 pending 移动至 admitted。

## 必办
1. 复用现有因子校验管线 `src/factors/validation.py`，对等权权重后重新跑全 23 因子 IC 时序统计
2. 运行结果落库 `factor_validation_results`，所有 `is_latest=1` 旧版本自动归档为 0
3. 输出因子准入清单 CSV：因子名、IC、t-stat、ICIR、N 样本量
4. 产出 CLI 端到端入口，可一键重跑全因子准入
5. 全量测试通过，零造数，零未来数据泄漏

## 禁止
- 不得用未来数据标注任何因子 admitted
- 不得手工涂改 IC 统计结果
- 不得跳 gate 直接给所有因子标 admitted

## 交付物
- `交付-gate1因子准入-开发.md`
