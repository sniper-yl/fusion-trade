# 派单-caveatA修复-测试质量复核.md

&gt; 性质：策略线阶段1 gate 前置独立验证。R11 独立性声明必填，所有数字独立重跑，不采信开发自述。

---

## 验收口径
1. **必办A 等权确认**：`_factor_weights` 对任意因子池返回恒等权重；run3 s3_threshold 重跑 → 所有权重值 ≈ 1/N（浮点容差 &lt;1e-9）
2. **必办B 前视路径清零**：`grep shift\(-5\) src/selection/` → 零命中；全路径无 `factor_validation_results.icir` 加权读取
3. **必办C 全量测试 64 passed + 12 表零污染**：跑前后表计数完全一致
4. **必办D caveat_A 字段保留**：`run_backtest` 返回值中 `caveat_A` 字段继续存在，未删除
5. **独立性声明必填**：本复核报告由测试/质量会话独立产出，时序、全量探针自写，无 PM 代写痕迹

## 交付物
- `复核报告-caveatA修复-测试质量.md`
- 复核通过 → 更新 `gate单-阶段1-前置项登记.md` P1-0 状态为「已闭合」
