---
task_id: SL-AR-043
stage: check
role: ar
pointer_path: 虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md
created_at: 2026-12-30T06:08:27Z
---

# 待执行：SL-AR-043（check，角色 ar）

完成后由**执行方会话自己**落盘 `sessions/ar/DONE_SL-AR-043.md`，front-matter **必含** `task_id` / `role: ar` / `stage: check`（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。
派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。
