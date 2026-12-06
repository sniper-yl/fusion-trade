---
task_id: SL-DE-141
stage: test
role: qa
created_at: 2026-12-06T15:10:00Z
---

# 待执行：SL-DE-141（test，角色 qa）

完成后由**执行方会话自己**落盘 `sessions/qa/DONE_SL-DE-141.md`，front-matter 必含 `task_id` / `role: qa`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

## 依据链

- 派单：`流转/派单-SL-DE-141-gdhq派生表增量刷新-数据工程.md`（§十 锁定：R11 预取 SL-QA-119）
- 交付：`流转/交付-SL-DE-141-gdhq派生表增量刷新-数据工程.md`（SL-301，+32 行，MAX=12-04）
- 粗评：`流转/粗评-SL-DE-141-gdhq派生表增量刷新-守门人.md`（SL-303，PASS 档①，8 项独立抽查全吻合——自查非独立复核）
- 复核单：`流转/复核单-SL-QA-119-SL-DE-141-gdhq派生表增量刷新-测试质量.md`
- R11 todo：`state/todo/R11_SL-DE-141.md`（8 项复核范围）

## 隔离要求

只读（mode=ro&immutable=1）；不跑刷新脚本写库路径；不 sudo；取证 `data/slqa119/`（不入 git）。
