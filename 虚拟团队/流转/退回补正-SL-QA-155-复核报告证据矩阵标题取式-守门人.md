# 退回补正 · SL-QA-155 · 复核报告证据矩阵标题取式（形式缺陷）

> 单号：SL-QA-155（#5080，测试/质量，attempt 2 报告退回形式补正 → attempt 3）｜回合：SL-426｜退回人：守门人（策略线）
> 被退回件：`虚拟团队/流转/复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md`（11,193 B / MD5 `501d2efb0f185e7f0cb6450341b67ac0`，outbox/SL-QA-155.2 同稿）
> 触发：SL-426 close 预检（`validate_evidence_matrix`，marker 精确字面 `## Evidence Matrix`）不通过 → `sign --back-to dev` 打回执行中（索引写回「执行中」/备注「结案评审驳回」）
> 票：`虚拟团队/流转/_queue/inbox/SL-QA-155.3.md`（qa/dev/P0/attempt=3）

## 一、缺口（唯一一项，形式）

- 复核报告第 40 行矩阵节标题写作 `## 三、Evidence Matrix（本会话独立复跑产物，七列）`，不含闸门要求的精确字面二级标题 `## Evidence Matrix`（`validate_evidence_matrix` 以行首 `## Evidence Matrix` 定位表，实测报「交付件缺 ## Evidence Matrix 表」）；
- 表格本体（E1–E5 七列：E 项/命令/输出摘要/产物路径/mtime/size/MD5）、`## 二` 判据表、结论 FAIL、证据链与数字均合规——**不是数据/证据问题，只是标题取式不符闸门**；
- 同型第 2 例：第 1 例 SL-DE-152（SL-424 打回，标题 `## §九 Evidence Matrix`）；已上报 PM（闸门 marker 精确匹配未在派单模板/纲领写明）。

## 二、最小补正（只改 1 行）

把第 40 行改为精确标题（删「三、」与括号说明），其余一字不动：

```
## Evidence Matrix
```

实测（守门人 /tmp 副本）：仅改该行后 `validate_evidence_matrix=(True, [])`、`structure_gate.check_review_report` `ok=True`。

## 三、交付要求（attempt 3）

1. 在 `虚拟团队/流转/_queue/outbox/SL-QA-155.3/` 重出同稿复核报告（可附补正说明），并落 `DONE_SL-QA-155.md`，front-matter 必含 `task_id: SL-QA-155` / `role: qa` / `stage: dev` / `status: done`（`stage` 写当前阶段实值 `dev`，禁写 `done`）；
2. 把补正稿同步到流转根 `虚拟团队/流转/复核报告-SL-QA-155-…-测试质量.md`（同名同稿）；
3. **不得改结论（FAIL）、不得改数字/E 项内容/证据链**；不改库、不改代码、不重跑数据（纯标题行形式补正）；
4. 交付后由守门人走 close 签（复算 MD5 并在台账/索引记新摘要）。

*守门人（本会话） · 2026-12-29 · SL-426 · 退回补正-SL-QA-155*
