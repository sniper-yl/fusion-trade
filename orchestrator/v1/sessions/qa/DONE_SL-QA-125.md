---
task_id: SL-QA-125
stage: qa
role: qa
---
# DONE · SL-QA-125 · SL-AR-031 六门聚合补正复测第三轮独立复核

- R11 复核单：SL-QA-125
- R11 报告：虚拟团队/流转/复核报告-SL-QA-125-SL-AR-031-六门聚合补正复测第三轮独立复核-测试质量.md
- 台账回合：SL-QA-124（FAIL）→ AR-081（续）补完 → SL-327（亲核 PASS）→ SL-QA-125（本单）
- 结论：PASS_WITH_CAVEAT（有条件通过）
- 核心理由：SL-QA-124 FAIL 阻断项（六门聚合引用锁死 gates 不存在键 → KeyError）已闭环——禁键清零、build_h20 与 build_h5 逐字对称、探针 E 真库成熟期 OFFICIAL 走通无异常（alpha101_040 ic_mean=0.0566，六门按锁死键评估）
- 锁死判据零改动：config-sha 4e6e6c93…95a7 不变；R3-GUARD 在真行使链上（run() :582，篡改 rc=3 实测）
- fail-closed F1-F5 全 rc=6；锚点未覆盖（sha 869f402a 不变）；verify-manifest rc=0
- 登记项：D-2a（sessions/ar/ 缺副本）、D-2b（receipts DONE 字段不规范）、D-4（交付件 :173 旧口径残留，净数同）
- 取证：data/dsqa125/（含探针 E 真库证据、f1-f5、config_sha、verify_manifest、tamper_official、trial_rerun）
- 主单 #5021：gate 推进由守门人按 PASS_WITH_CAVEAT 执行，真行使待 h20 三期全熟
