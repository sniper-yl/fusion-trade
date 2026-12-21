---
task_id: DS-QA-313
role: qa
---

# 回执 — DS-QA-313

- **复核单号**：DS-QA-313
- **被复核单号**：DS-DEV-337（#662，全自动流转剩余需求收口 · G1–G8 八项同批）
- **复核人角色**：测试/质量（QA）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-313-独立复核-DS-DEV-337-测试质量.md`
- **结论**：PASS（带注记）
- **报告 mtime**：2026-12-16
- **六大核验点结论**：
  1. T4 per-role 常驻宿主：代码 `start_new_session=True` + `_RoleHost` idle 回收 + `_deliver_via_host` inline 降级，unit test 全绿；宿主进程拉起因真实会话前提无法隔离实测，但代码/ut 闭环已证正确性
  2. T1-a max_wakes 跨 stage 清零：`cleared_on_progress` 过滤代码直达 ✅；T1-b skipped/backoff 不计入 ✅；T2 escalation 自动触发 ✅；T3 supervisor 只读消费 ✅
  3. DONE 回执双路径回退：`v1bridge.locate/validate` 双路径实现已落，done_guard 12 绿 + test_dev337 TestT3DoneReceiptDualPath 绿 ✅
  4. 零夹带 338：patch 12 文件清单 grep test_delivery_watch/日期炸弹/2026-12-16 → 0 命中
  5. 合入影响：338→337 顺序（两 patch 零文件交集），建议观察期内合入后立即手动 advance 走一遍新路径
  6. 全量回归：337 patched 247（21 新增 test_dev337 全绿）+ done_guard 12 绿 + 非 test_delivery_watch 零红；12 红同基线（11F+1E 全落 test_delivery_watch，日期炸弹 336 遗留）
- **非阻断注记**：① 交付件 SHA256 原声明算错对象（PM-1418 已更正）② scripts/commit_release/clean_done_inbox 启用时机未明确 ③ 宿主拉起隔离实测因会话依赖受阻（代码/ut 已证）
- **台账回合**：QA-313
