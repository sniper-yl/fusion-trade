---
task_id: SL-DE-152
stage: dev
role: de
pointer_path: 虚拟团队/流转/派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md
created_at: 2026-12-29T08:22:43Z
---

# 待执行：SL-DE-152（dev，角色 de）

完成后由**执行方会话自己**落盘 `sessions/de/DONE_SL-DE-152.md`，front-matter **必含** `task_id` / `role: de` / `stage: dev`（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。
派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

> **⚠ 形式补正单（attempt 4，SL-424 打回）**：本票唯一要求见 `虚拟团队/流转/退回补正-SL-DE-152-交付件证据矩阵标题取式-守门人.md`（交付件矩阵节标题 `## §九 Evidence Matrix` → 字面 `## Evidence Matrix`，正文/数据/证据/patch 零改动，重出 outbox/SL-DE-152.4 并同步流转根）；原派单其余判据沿用、**不必重跑写库**。
