---
task_id: SL-DE-152
stage: check
role: de
pointer_path: 虚拟团队/流转/派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md
created_at: 2026-12-28T23:09:24Z
---

# 待执行：SL-DE-152（check，角色 de）

完成后由**执行方会话自己**落盘 `sessions/de/DONE_SL-DE-152.md`，front-matter **必含** `task_id` / `role: de` / `stage: check`（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。
派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。
