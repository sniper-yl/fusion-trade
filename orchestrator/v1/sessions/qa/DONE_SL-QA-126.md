---
task_id: SL-QA-126
stage: qa
role: qa
---
# DONE · SL-QA-126 · SL-AR-033 守卫修订（compare_to_anchor 期集演化分支）独立复核

- R11 复核单：派单-SL-QA-126（索引 #5024，台账回合 AR-086）
- R11 报告：虚拟团队/流转/复核报告-SL-QA-126-SL-AR-033守卫修订独立复核-测试质量.md
- 复核对象：SL-AR-033 交付件（22:37）+ 脚本 sha 3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881 / 945 行 / mtime 22:36:46
- 结论：PASS（A1–A8 全过、R1–R11 无一 FAIL）
- 核心理由：守卫修订四设计实测成立——①锚点已列期逐字段比对（rel 0.000–0.045，全 match）②n±10 演化通道（delta=7 放行 / delta=15 拦截，边界 fail-closed）③新增期 2026-11-20 显式登记 `_new_periods_excluded_from_anchor_check` 不进分母不静默 ④summary 锚点列期子集外推（0.006081/0.045644 ≠ 全三期均值 0.032802）+ 派生量宽通道（icir rel=5.07 < 10 放行）
- 反例拦截：篡改锚点 ic×2.5/翻号 → MISMATCH+POLLUTION_DETECTED（run() 全路径 rc=4）；篡改 LOCKED_CONFIG period_set → rc=3 R3-GUARD 拒绝
- 锁死判据零改动：config-sha 4e6e6c93…95a7 不变；锚点产物 sha 869f402a… 不变（mtime 11-28）
- 只读自证：TRIAL 复跑与篡改副本全路径 db size/mtime 不变
- 观察项：h20 仍 skipped（数据前沿 2026-12-18 未使 fwd20 三期全熟，成熟度硬闸拒绝）；DERIVED_REL_TOL=10 宽通道与 n±10 通道属守门人 gate 复裁项
- 取证：data/dsqa126/（probe_A6_tamper_anchor.py、probe_A6b_full_run_tamper.py、篡改副本 2 件、_a6b_out1/_a6b_out2 产物）
- 主单 #5023：gate 推进由守门人按 PASS 执行；#409 真行使待 h20 三期全熟后由守门人拍板
