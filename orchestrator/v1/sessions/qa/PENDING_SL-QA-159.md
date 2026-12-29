---
task_id: SL-QA-159
stage: check
role: qa
pointer_path: 虚拟团队/流转/派单-SL-QA-159-独立复核-SL-DE-153-累计试验数进alpha公式与数据完整性先核-测试质量.md
created_at: 2026-12-29T08:30:47Z
---

# 待执行：SL-QA-159（check，角色 qa）

完成后由**执行方会话自己**落盘 `sessions/qa/DONE_SL-QA-159.md`，front-matter **必含** `task_id` / `role: qa` / `stage: check`（**stage 必须写当前阶段实值，禁写 `done`**；`status: done` 是另一字段，另行写）。
派单文件见 front-matter `pointer_path`（角色自取时直接读该路径，不猜）。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

> 注（守门人 2026-12-29 SL-426）：被复核件标题取式补正——原 `## §八 Evidence Matrix` 改为精确 `## Evidence Matrix`（仅标题行；正文/表/证据不变）。新摘要：20,754 B / MD5 `c60d3e667509616b31d919f6ccfe4850`（outbox/SL-DE-153.1 同稿，已同步派单 §一.2）。

> 注（守门人 2026-12-29 SL-427）：用户已裁定 SL-DE-153 C3 选项 A（m_cum=170 / m_batch=2 / m=172 / α_Bonf=2.907e-4；附带条件 N_cells 核查 + N_cells>170 降级）。被复核件为**裁定落盘修订版**：23,856 B / MD5 `9bd3ee72955b5d9d176c1a0350795767`（outbox/SL-DE-153.1 同稿）；派单件同步更新 8,325 B / MD5 `4cc8927f8f272095b33c999dd5c7ba81`（必核 3 改为核裁定落地：§四 写死值、§六-A、`data/trials_ledger.json` 1,836 B / `d50a2b4f7584a39c0423cfbdc8dd45cc`、`resolve_n_trials()=170`、`纲领/03` 增行 + VERSION v2026-12-29.1、SL-DE-154 已出票）。请以修订版 + 更新版派单为准；之前 20,754 B 版作废。
