---
task_id: DS-DEV-086
stage: test
role: qa
created_at: 2026-12-09T03:55:00Z
---

# 待执行：DS-DEV-086 返工（test，角色 qa）· R11 DS-QA-248

- **单号**：DS-DEV-086（返工轮次，索引 #602，PM-1185/1186/1187）
- **R11 委托**：`orchestrator/v1/state/todo/R11_DS-DEV-086R.md`
- **粗评**：`虚拟团队/流转/粗评-DS-DEV-086-返工二级菜单与图表着色-PM.md`（PASS_WITH_CAVEAT，PM-1187）
- **交付件**：`虚拟团队/流转/交付-DS-DEV-086-返工-开发.md`（01:58）+ `对照表-DS-DEV-086-返工-逐页对照-开发.md`
- **验收口径**：PM-1186 J6 —— 粗评与 R11 独立复核均须逐页打开原型 HTML + 线上 8788 对照（16 子页：卡片顺序/标题、图表实例渲染与着色、表格列名/列序、二级菜单布局），结构抽取仅作辅助；不得只复用粗评结论。
- **取证**：`data/dsdev086r/`（42 件，0 空文件）+ build.log + server_restart.log
- **时序**：DONE 落盘 mtime 须晚于本 PENDING（2026-12-09T03:55:00Z）；DONE 文件名 `DONE_DS-DEV-086.md`（无 R 后缀，task_id=DS-DEV-086），front-matter `task_id`/`role: qa` 必含。
- **结案门（ unchanged）**：QA-248 PASS + DS-DE-288 闭环 + 用户逐页视觉确认 8788 且说「一致」才结案 DS-DEV-086。

完成后由执行方会话自己落盘 `sessions/qa/DONE_DS-DEV-086.md`，front-matter 必含 `task_id` / `role: qa`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。
