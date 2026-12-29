# 退回补正 · SL-DE-152 · 交付件证据矩阵标题取式（形式缺陷）

> 单号：SL-DE-152（#5079，数据工程，attempt 2 交付件退回补正 → attempt 4 补正）｜回合：SL-424｜退回人：守门人（策略线）
> 被退回件：`虚拟团队/流转/交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（17,032 B / MD5 `caae80052de2074ca83d0dcac72e1097`，outbox/SL-DE-152.2 副本同稿）
> 触发：SL-424 `sign --step close` 闸门拒签「证据矩阵不全：交付件缺 ## Evidence Matrix 表 → 打回 test」，随即 `sign --back-to dev` 打回执行中

## 一、缺陷（唯一一条，形式）

结案签字的证据矩阵闸门（`orchestrator/v1/orchestrator.py::validate_evidence_matrix`，marker 精确匹配字面 `## Evidence Matrix`；`config/EVIDENCE_GATE_SINCE=2026-12-23`，本交付件 mtime 2026-12-29 不在存量豁免内）判：

- 交付件第 193 行矩阵节标题写作 `## §九 Evidence Matrix`，不含字面子串 `## Evidence Matrix`；
- 表格本体（E1–E5 七列：E 项/命令/输出摘要/产物路径/mtime/size/MD5）与三必答均齐、内容合规——**不是数据/证据问题，只是标题取式不符闸门**（派单 §三 只写「Evidence Matrix（七列 E1–E5）」，未写死标题取式，守门人派单表述亦有责）。

实质内容不受影响：R11 SL-QA-157（#5082，已结案）复核结论 PASS_WITH_CAVEAT，8 项必核全 PASS（写前快照 9,372,573,696 B / quick_check=ok / MD5 `3c3e704d135d31968ab1afb26676c942`；baostock 121 日现查 diff=0；双库对拍窗外 4,003 行全同、st 差异恰 121 行授权集；幂等 dry-run 0 行待改；取证链 15 件 MD5 一致）。**本次退回只改标题，不动数据、正文、证据与 patch。**

## 二、补正要求（最小改动）

1. 把交付件矩阵节标题 `## §九 Evidence Matrix` 改为精确的 `## Evidence Matrix`（正文其余内容与表格原样保留；不要改动表格行内 `L<n>` 行号与反引号符号，闸门 E3 会校验它们能在正文定位）；
2. 同步检查是否有其他基于是次交付的副本需要同改（outbox/SL-DE-152.4 与流转根同稿）；
3. 重出交付：`outbox/SL-DE-152.4/`（`交付-SL-DE-152-…md` 改标题稿、`DONE_SL-DE-152.md`（front-matter `task_id: SL-DE-152` / `role: de` / `stage: dev` / `status: done`，勿写 `stage: done`）、原 patch 与 evidence 可沿用），并同步交付件到 `虚拟团队/流转/交付-SL-DE-152-…md`（C-6 接缝只认流转根副本）；补正后用 `python3 scripts/fingerprint_check.py dump --tid SL-DE-152` 机出指纹并登记新 MD5/size；
4. **不必重跑写库或数据校验**（只读复跑可选；数据已落库、幂等，不重写生产库）。

## 三、补正后流程

- 票：`虚拟团队/流转/_queue/inbox/SL-DE-152.4.md`（orchestrator 自动出票，de / stage=dev / P0 / attempt=4；手发 .3 已作废）；
- 守门人：受理 → 粗评（只核形式改动）→ QA-157 侧按新交付 MD5 做一次轻量补正确认 → 结案签字；
- 索引 #5079 现为「执行中」，签回执后按流程推进。

*守门人（策略线）· 2026-12-29 · SL-424*
