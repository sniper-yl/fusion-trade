# 退回补正 · SL-QA-160 · 复核报告证据矩阵标题取式（形式缺陷）

> 单号：SL-QA-160（#5087，测试/质量，attempt 1 报告退回形式补正 → attempt 2）｜回合：SL-433｜退回人：守门人（策略线）
> 被退回件：`虚拟团队/流转/复核报告-SL-QA-160-独立复核-SL-DE-154-只读核查SL-DEV-057至062实际送验格数-测试质量.md`（7,820 B / MD5 `4a18705c14fae372f1ad2c23bad507f7`，outbox/SL-QA-160.1 同稿）
> 触发：SL-433 close 预检（`validate_evidence_matrix`，marker 精确字面 `## Evidence Matrix`）不通过 → `sign --back-to dev` 打回执行中（索引写回「执行中」/备注「PM打回-回到执行中」）
> 票：`虚拟团队/流转/_queue/inbox/SL-QA-160.2.md`（qa/dev/P0/attempt=2）

## 一、缺口（唯一一项，形式）

- 复核报告第 44 行矩阵节标题写作 `## 四、Evidence Matrix`，不含闸门要求的精确字面二级标题 `## Evidence Matrix`（`validate_evidence_matrix` 以行首 `## Evidence Matrix` 定位表，实测报「交付件缺 ## Evidence Matrix 表」）；
- 表格本体（E1–E5 七列：E 项/命令/输出摘要/产物路径/mtime/size/MD5）、`## 二` C1–C6 判定表、`## 三` N_cells 逐单复核表、结论 PASS（N_cells=28/112 ≤ 170）、证据链（`_evidence/SL-QA-160/` 10 件）与数字均合规——**不是数据/证据问题，只是标题取式不符闸门**；
- 同型第 3 例：第 1 例 SL-DE-152（SL-424 打回，标题 `## §九 Evidence Matrix`）、第 2 例 SL-QA-155（SL-426 打回，标题 `## 三、Evidence Matrix（…）`）；已两次上报 PM（闸门 marker 精确匹配未在派单模板/纲领写明）。
- outbox/SL-QA-160.1 另存 2,822 B 并行残稿 `复核报告-SL-QA-160-独立复核-SL-DE-154-测试质量.md`（MD5 `87678ff2dfbb21a7a8c3bad05dd27a36`），按报告附注不作交付、本次补正不要带出。

## 二、最小补正（只改 1 行）

把第 44 行改为精确标题（删「四、」），其余一字不动：

```
## Evidence Matrix
```

实测（守门人 /tmp 副本）：仅改该行后 `validate_evidence_matrix=(True, [])`。

## 三、交付要求（attempt 2）

1. 在 `虚拟团队/流转/_queue/outbox/SL-QA-160.2/` 重出同稿复核报告（可附补正说明），并落 `DONE_SL-QA-160.md`，front-matter 必含 `task_id: SL-QA-160` / `role: qa` / `stage: dev` / `status: done`（`stage` 写当前阶段实值 `dev`，禁写 `done`）；
2. 把补正稿同步到流转根 `虚拟团队/流转/复核报告-SL-QA-160-独立复核-SL-DE-154-只读核查SL-DEV-057至062实际送验格数-测试质量.md`（同名同稿）；
3. **不得改结论（PASS）、不得改数字/N_cells/E 项内容/证据链**；不改库、不改代码、不重跑数据（纯标题行形式补正）；
4. 交付后由守门人走 close 签（复算 MD5 并在台账/索引记新摘要）。

*守门人（本会话） · 2026-12-29 · SL-433 · 退回补正-SL-QA-160*
