---
task_id: DS-DEV-353
stage: dev
role: dev
created_at: 2026-12-22T08:29:52Z
---

# 待执行：DS-DEV-353（dev，角色 dev）

完成后由**执行方会话自己**落盘 `sessions/dev/DONE_DS-DEV-353.md`，front-matter 必含 `task_id` / `role: dev`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

## PM-1521 返工指令（受理检查不过 → 打回 dev，2026-12-22T08:26:15Z）

- **打回原因（仅格式）**：`sign_gate.validate_deliverable` 校验交付件 §六 三必答，实测 fails =
  `缺三必答字段「数据口径声明」` + `缺三必答字段「指标来源声明」`（`未成交` 已命中）。
  现文写的是「**数据口径**」「**指标来源**」，机检要求字段名含「**声明**」二字。
- **需做（不涉代码返工）**：把 `虚拟团队/流转/交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md`
  §六 三节标题补全为「**数据口径声明**」「**指标来源声明**」「**未成交/未执行记录**」（正文可原样保留），
  同步更新交付件自登的 MD5 行；重新落盘 `sessions/dev/DONE_DS-DEV-353.md`（front-matter 含 `task_id: DS-DEV-353` /
  `stage: dev` / `role: dev`）。
- **勿动**：10 个代码文件与 patch 无需变更（patch MD5 若未变则保持；只重算交付件自身 MD5）。
- **重交后**：PM 重新受理检查 → 粗评 → 派 R11 **DS-QA-334**（索引 #683 预取未消耗）。
