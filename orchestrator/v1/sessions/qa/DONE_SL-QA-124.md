---
task_id: SL-QA-124
stage: qa
role: qa
---
# DONE · SL-QA-124 · SL-AR-031 B-1 补正复测独立复核

- R11 复核单：SL-QA-124
- R11 报告：虚拟团队/流转/复核报告-SL-QA-124-SL-AR-031-B1补正build_h20真实现复测独立复核-测试质量.md
- 台账回合：SL-320（gate 复裁退回）/ SL-325（亲核 PASS）/ SL-QA-124（本单）
- 结论：FAIL（打回）
- 核心理由：B-1 原桩已闭环（熟则真算非桩），但发现新阻断缺陷——OFFICIAL 六门聚合引用 LOCKED_CONFIG.gates 不存在键（:503/509/511），真行使 KeyError 崩溃，OFFICIAL 入口当天不可用
- 衍生阻断项：六门聚合门槛键与锁死区 G1-G5 对齐（删除三键引用或补全三键定义 + 重算 sha）
- 登记项：D-2a（sessions/ar/ 缺副本）、D-2b（receipts DONE 字段不规范）、D-3（banner TASK 常量残留）
- 取证：data/dsqa124/（13 件）
- 主单 #5021 状态：待复核（本单 FAIL 不推进 gate）
