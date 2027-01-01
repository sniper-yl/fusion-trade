---
task_id: SL-DEV-072
stage: check
role: dev
pointer_path: 虚拟团队/流转/派单-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md
created_at: 2027-01-01T16:13:48Z
---

# 待执行：SL-DEV-072（check，角色 dev）

完成后由**执行方会话自己**落盘 `sessions/dev/DONE_SL-DEV-072.md`，front-matter **必含** `task_id` / `role: dev` / `stage: check`（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。
派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。
