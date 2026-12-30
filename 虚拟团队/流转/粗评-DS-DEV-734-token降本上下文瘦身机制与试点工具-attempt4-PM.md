# PM 粗评 · DS-DEV-734 · token 降本（一）上下文瘦身机制与试点工具（attempt 4 返工）

> **性质**：PM 粗评，**非独立复核**（R11 由 DS-QA-375 承接，PM 不自兼、不产 `复核报告-*.md`）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1776
> **对象**：`_queue/outbox/DS-DEV-734.4/`（交付件 8,197B / `9c3645f3…`、patch 56,424B / `85e69be1…`、`DONE` 251B / `7ebe8df7…`、evidence 5 件）
> **派单依据**：`派单-DS-DEV-734-token降本上下文瘦身机制与试点-开发.md`（#755，含 §十六 返工指令 PM-1757）
> **前置**：R11 DS-QA-369 FAIL/打回（`form_precheck.py` 未实现「可自动补正」三档）→ attempt 4 返工（13:17 seal）

## 一、粗评方法

PM 只读核对 + 在独立 worktree `.worktrees/DS-DEV-734`（detached `17173240`，派单基线）内实跑，不碰主仓在途改动。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch（7 文件：`scripts/form_precheck.py`、`context_budget_check.py`、`token_usage_report.py` + 3 测试 + `agents/tester.md`）+ DONE + evidence 齐，封章 13:17:47 在位 |
| 2 | patch 可干净应用 | `git archive 17173240` 临时树 `git apply --check` → **APPLY_OK**（rc=0）；worktree 7 件与 patch 一致 |
| 3 | 返工范围 | 与 §十六 一致：实质只改 `form_precheck.py` 及其测试（三档重写），其余 6 件 attempt 2 内容未动 |
| 4 | E1 证据件异常（**粗评发现，如实登记**） | 原 `E1_form_precheck.txt` 28 行：6 组命令全部 `rc=2 can't open file '.../fusion-trade/scripts/form_precheck.py'`（施工会话在主仓根目录执行，脚本当时仅存于 worktree），各小节标题却写「PASS rc=0」——**证据与实物不符**（形式+执行位置错误，非代码缺陷）。PM 独立复测：于 worktree 内重实跑 6 组命令，**全部成立且 rc=0**（正向 5/5；R1-1 `###` 标题自动补正+就地改写；R1-2 缺解释器行补写；R1-3 版本 3.13.0 改写为 3.14.10；档2 三必答缺字段/patch 无新增 → 提示受理人补正、不阻断；交付件原件未被动过）。复跑留证 `_evidence/PM-1776-734-受理复核/E1-PM重实跑.txt`，原件备份 `E1-原件备份.txt` |
| 5 | C4 tester.md 瘦身 | worktree 实算 2,021B / 29 行（≤2,473B / ≤35 行）；`R1–R12`+`R11.1` 字面在位；必读指针指向 `纲领/` 具体文件 |
| 6 | 定向测试 | worktree 内 `pytest test_form_precheck.py test_context_budget_check.py test_token_usage_report.py -q` → **28 passed**（与 E5 一致） |
| 7 | E2/E3 证据 | E2 context_budget 各断言输出与脚本行为一致（model_tier 缺失/非法 FAIL、无「执行所需上下文」节 FAIL）；E3 token_usage_report 真值比对在位 |
| 8 | 边界 | 未写库、未碰 `data/`、未改主仓（主仓无 `form_precheck.py` 等文件，改动全部在 worktree） |

## 三、E1 处置口径（PM 裁定）

- 实质功能经 PM 独立复测全部成立 → **不打回**（打回仅适用于实质不合格；本单实质无缺陷，退回属浪费往返）。
- 证据件与实物不符按 05 §十二精神登记：**受理人补正项 = E1 证据由 PM 于 worktree 内重实跑替代**（原件备份在 `_evidence/PM-1776-734-受理复核/`，未动 outbox 原件）；证据数字以复跑输出为准。
- 向 R11 明示：E1 须以「复跑证据件 + 原件矛盾说明」为准复核，**不得**以原件标题行（rc=0）与正文（rc=2）自相矛盾为打回理由，但须核对 PM 复跑输出是否可独立重放。
- 流程改进项（登记不阻断）：dev 会话在 worktree 施工时，evidence 命令一律用绝对路径或在 worktree 目录内执行，避免 `can't open file` 类假证据。

## 四、结论

**粗评通过，转 R11 独立复核（DS-QA-375，#766，新取号，P1）。**

R11 重点核：C1 三档逐条独立重放（含 E1 复跑件核验）、C2 model_tier/上下文节门禁、C3 token_usage_report 门禁、C4 瘦身达标、C5 复用不重复建设、C7 第三处（dispatch_template.md 随 728 结案后补写，2/3 条件通过口径）+ R1–R5。
