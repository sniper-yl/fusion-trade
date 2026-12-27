# 派单 · DS-QA-355 · 独立复核 DS-DEV-718 接缝 A 收口 · 测试质量 · **attempt 3（R7 真 patch 已落地，C7 重判）**

> **单号** DS-QA-355｜**索引** #728｜**派单回合** PM-1674（2026-12-27 20:56）· **attempt 3**
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-718（#723）attempt 1｜**基线** 施工 `9cd2fd0`；clean 树 `f2b6aff`
> **前序**：attempt 2 判 **FAIL（C7）** —— 定稿 patch 内 `test_real_outbox_matches_reference` 仍是 `assert dirs`，未含自足化。**PM 已采纳该 FAIL 并完成真修复**（见 §零），attempt 3 只需重判 C7 + 复核两 patch 顺序入库。

## §零 R7 更正与本次变更（attempt 2 FAIL 已被采纳）

| 项 | attempt 2 前 | 本次（attempt 3） |
|---|---|---|
| PM 粗评 §五 的「已就地修复」声明 | **不实**：只写了说明性 patch，未落到文件（PM-1674 已在粗评 §六 更正） | 真修复已落到工作区 `orchestrator/v1/tests/test_dev718_manifest_roles.py:183-184` |
| 修复载体 | 说明性 `patch-…-R7.patch`（1,305 B，非 diff） | **真 diff** `patch-DS-DEV-718-R7-C7自足化-真patch.patch`（**574 B / `6a9fb9d4c7367403b92a09b48b26b8fa`**） |
| 入库口径 | 未定 | **718 定稿 patch `b695c0a4…` → R7 patch `6a9fb9d4…` 顺序 apply**；`queue_ticket.py` 仍为 718 原样 |
| C7 判据 | 定稿 patch 内已含 skip | **两 patch 顺序应用后 clean 树 0 FAILED**（4 passed / 3 skipped） |

## §一 取件自检五要素（**attempt 3 定版指纹，先复算再开工，不符即停手回报**）

1. **单号**：`DS-QA-355` attempt **3**（票 `_queue/inbox/DS-QA-355.3.md`）；
2. **被复核件**（718 交付件，未变）：`_queue/outbox/DS-DEV-718.1/交付-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.md`（**5,598 B / `16b0424ab157b47e020e809023af84f8`**）；
3. **718 定稿 patch**（未变）：`_queue/outbox/DS-DEV-718.1/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.patch`（**12,617 B / `b695c0a412ce532e5fbd8f0b01c8d69b`**）；
4. **R7 真 patch**（新增，本 attempt 核心）：`_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-R7-C7自足化-真patch.patch`（**574 B / `6a9fb9d4c7367403b92a09b48b26b8fa`**）；
5. **回执**：`_queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md`（251 B / `e9676c8c161e1253754a83867e9554ff`）；
   **证据件**：`虚拟团队/流转/_evidence/DS-DEV-718/` E1–E5 五件 2,937 B（MD5 见 attempt 2 报告 §一，未变）。

> 三项指纹（交付件 `16b0424a…` / 718 patch `b695c0a4…` / R7 patch `6a9fb9d4…`）任一不符 → 判「复核错单」，停手回报。

## §二 判据（attempt 3 范围：C7 重判 + 两 patch 一致性；其余沿用 attempt 2 的 PASS 结论，不重跑）

| # | 判据 | 要求 |
|---|---|---|
| C7a | R7 patch 可应用 | clean HEAD worktree（`f2b6aff`）：**先** `git apply b695c0a4…`、**再** `git apply 6a9fb9d4…`，两次 rc=0；应用后 `git diff --stat` = `queue_ticket.py` 32+/8− 与测试文件 1+/1−（或等价） |
| C7b | C7 结论翻转 | 同树跑 `test_dev718_manifest_roles.py`：**0 FAILED**（预期 4 passed / 3 skipped）；`test_real_outbox_matches_reference` 走 skip 而非 assert 崩 |
| C7c | 主仓不假绿 | 在**主仓工作区**（含 `_queue`）跑同一测试须全过（7 passed），且与 clean 树结论不矛盾（即 clean 树 skip 而非 FAIL） |
| C7d | 无夹带 | R7 patch 只动 `orchestrator/v1/tests/test_dev718_manifest_roles.py` 一个文件，`+++` 仅 1 行；`queue_ticket.py` 零改动 |
| C7e | 报告格式 | 首行 `# 复核报告：DS-QA-355`；`## Evidence Matrix` 七列实值；结论写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；须写明「attempt 2 FAIL 已由 PM 采纳并修复」 |
| C7f | 独立性 | 不采信 PM 的「已验证 4 passed/3 skipped」自述，须自跑贴输出 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-355.3/`，文件 `复核报告-DS-QA-355-R11独立复核-DS-DEV-718-接缝A收口-测试质量-attempt3.md`，随后 `seal --tid DS-QA-355 --role qa --repo-root /home/super/workbuddy/fusion-trade`（attempt 自动 =3）。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`；临时产物只放 `/tmp/qa355/`。
- 会话正文回报一行（结论 + clean 树计数 + C7b 判定）。

*PM · 2026-12-27 · PM-1674 · 派单 DS-QA-355（R11 attempt 3）*
