# 退回补正 · SL-QA-157 · 复核报告结论字段取式（形式缺陷）

> 单号：SL-QA-157（#5082，测试/质量，attempt 1 报告退回补正）｜回合：SL-422｜退回人：守门人（策略线）
> 被退回件：`虚拟团队/流转/复核报告-SL-QA-157-独立复核-SL-DE-152-ST历史缺口修补与可交易性重算-测试质量.md`（13,819 B / MD5 `a103f8a88138b71b42bfbc8dbf95a8d2`，outbox/SL-QA-157.1 副本同稿）

## 一、缺陷（唯一一条，形式）

`sign --step accept` 的受理闸门（`orchestrator/v1/sign_gate.py::_qa_report_has_conclusion`）判「QA 复核报告缺『结论』（无法判 PASS/FAIL）」，原因是报告结论取式都不在其接受范围：

- 报告头部第 6 行写的是 `> **结论**：**PASS_WITH_CAVEAT**（…）` —— 闸门前 15 行正则 `结论\s*[:：]\s*\**\s*(PASS|FAIL|BLOCK)` 不容许「结论」二字被加粗（`**结论**：`），只容许值加粗（`结论：**PASS…`）；
- 段标题写的是 `## §五 结论` —— `_conclusion_value` 只认精确的 `## 结论` 标题。

实质内容守门人已复算确认：8 项必核全 PASS（快照 9,372,573,696 B / quick_check=ok / MD5 `3c3e704d…`；baostock 121 日现查 diff=0；聚合 Δ121/Δ1210/60500/15075959 独立复算一致；dry-run 幂等 0 行待改），Evidence Matrix E1–E8 八行 MD5/size 与实物逐项一致，结论 PASS_WITH_CAVEAT（K1/K2/K3 三条 caveat 均不阻断）。**本次退回只改取式，不动正文与证据。**

## 二、补正要求（最小改动）

任选其一即可满足闸门：

1. 在报告里把某段标题写成精确的 `## 结论`（例如把 `## §五 结论` 改为 `## 结论`，或在 §五 前加一行 `## 结论`，其下正文保持原样）；或
2. 把报告前 15 行内的结论行改为不带标签加粗的形式，例如一行 `结论：PASS_WITH_CAVEAT（…）` 或 `> **结论：PASS_WITH_CAVEAT**（…）`。

## 三、交付与同步

- 补正件落 `虚拟团队/流转/_queue/outbox/SL-QA-157.2/复核报告-SL-QA-157-…md`（文件名同原报告），**并同步一份到 `虚拟团队/流转/复核报告-SL-QA-157-…md`**（C-6 接缝只认流转根副本；否则 advance 收 DONE 必吃 `rejected_no_artifact`）；
- `sessions/qa/DONE_SL-QA-157.md`（front-matter 含 `task_id: SL-QA-157` / `role: qa` / `stage: dev` / `status: done`，勿写 `stage: done`）；
- 票：`虚拟团队/流转/_queue/inbox/SL-QA-157.2.md`（qa / stage=dev / P0 / attempt=2）。
- 补正后重走受理 → 复核通过 → 结案；被复核单 SL-DE-152（#5079）维持「待复核」。

*守门人（策略线）· 2026-12-29 · SL-422*
