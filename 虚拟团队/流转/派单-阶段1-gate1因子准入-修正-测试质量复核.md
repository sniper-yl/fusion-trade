# 派单-阶段1-gate1因子准入-文档修正复核-测试质量.md

&gt; 性质：测试/质量独立复核交付文档修正是否正确。
&gt; 依据：`复核报告-gate1因子准入-测试质量.md` + `交付-gate1因子准入-开发-修正.md`。

---

## 复核重点
1. **文档修正是否全部完成**：
   - ▢ 交付第四节 n_samples 范围：`459~474` → `419~478`
   - ▢ 交付第二节 gate 表 IC 值按 `data/factor_admission.csv` 逐行更正（flow_proxy=0.0537、dollar_volume_proxy=-0.1496，其余对照 CSV）
   - ▢ gate 表 `limit_up_flag/limit_streak` 注明 IC=NULL
2. **重跑端到端验证是否通过**：
   - ▢ CLI 一键入口 `python -m src.factors.admission` 端到端跑通，46 行落库、1012 行归档、47 行 CSV 输出
   - ▢ 全量测试 68 passed / 0 failed（跑前=跑后 12 表零增长）

## 交付物
- 复核报告 `复核报告-gate1因子准入-修正-测试质量.md`
- 复核通过 → 提交给策略线守门人做 gate1 放行裁定
