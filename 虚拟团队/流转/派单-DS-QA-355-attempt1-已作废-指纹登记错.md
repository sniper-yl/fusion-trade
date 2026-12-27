# 派单 · DS-QA-355 · 独立复核 DS-DEV-718 接缝 A 收口（受理清单按角色 `DOC_GLOB`）· 测试质量

> **单号** DS-QA-355｜**索引** #728｜**派单回合** PM-1665（2026-12-27 19:45）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-718（#723）attempt 1｜**基线** 施工 `9cd2fd0`（717 已入库）
> **前序**：PM-1664 粗评 PASS_WITH_CAVEAT（C-1 首轮夹带 717 hunk 已由 dev 重新定稿消除；**C-2 `test_real_outbox_matches_reference` 非自足，PM-1665 已按 R7 归一口径就地修复**：该测试在 `REAL_OUTBOX` 缺失时 skip 整项，`queue_ticket.py` 代码 0 改动）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-355`（票 `_queue/inbox/DS-QA-355.1.md`，领票后核对 attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-718.1/交付-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.md`（5,598 B / MD5 `c6205985d33c84776d7695466cdd7989`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`_queue/outbox/DS-DEV-718.1/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.patch`（9,304 B / MD5 `6f266ae49ce3fc4b8c4ac51f9029c4c2`）；
4. **回执**：`_queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md`（251 B / MD5 `5ff4fa7f7a583d356376e23a9f4d6461`）；
5. **证据件**：`虚拟团队/流转/_evidence/DS-DEV-718/E1/E2/E3.txt`（3 件 / 4,781 B）——逐件复算 MD5 与交付件 §四 表对拍；
   **R7 说明 patch**：`_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发-R7.patch`（2,090 B / MD5 `be3e08b397b27efec9c278c49e9e1487`，**说明性 patch**：给出 C-2 修复的具体改法与入库口径，非全量 diff）。

> 三项指纹（派单件 MD5 / 被复核交付件 MD5 / 产物目录前缀 `DS-DEV-718.1`）任一指向别单 → 判「复核错单」，停手回报。

## §二 判据 C1–C7（逐条给 PASS/FAIL + 证据）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE 回执 / 证据 3 件均存在，size 与交付件 §三 表一致 |
| C2 | 证据 MD5 复算 | E1–E3 逐件 `md5sum` 与交付件 §四 表逐行对拍（3/3） |
| C3 | patch 解出物 | `+++` 两行 = `orchestrator/v1/tests/test_dev718_manifest_roles.py`（新建）+ `scripts/queue_ticket.py`；在**干净 HEAD worktree**（`9cd2fd0`）`git apply --check` rc=0；**不得含 717 的 hunk**（grep `_session_done_path(role, tid, repo_root)` 应为 0） |
| C4 | T18-1 四角色收录 | 沙箱造 dev/qa/ar/de + 未知角色 outbox，`_artifact_manifest` 按 `DOC_GLOB` 收录正确（qa=复核报告、ar=裁定、dev/de=交付件+patch），无关文件排除 |
| C5 | T18-2 空转即拒 | 主交付件 0 匹配时 `check_delivery` 判失败并给原因，不写空清单 `[]` |
| C6 | 存量回归 | `test_dev716_seam_gates.py`、`test_dev717_repo_root_done.py`、`scripts/test_dev361_unit.py` 全绿；`_write_session_done`/seal 行为不变 |
| C7 | **clean worktree 0 FAILED（PM-1665 C-2 修复复核）** | 在 clean worktree（无 `_queue`、无 `_evidence`）跑 `test_dev718_manifest_roles.py`：**0 FAILED（skip 可接受）**；复算 R7 说明 patch 给出的改法（`_real_outbox_dirs()` 为空即 skip）是否已落在入库版本；未落 → C-7 FAIL 并给出最小改法 patch |
| C8 | 报告格式 | 首行 `# 复核报告：DS-QA-355`；含 `## Evidence Matrix` 七列（size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；判 PASS_WITH_CAVEAT 时每条 CAVEAT 写明是否阻断结案 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-355.1/`，文件 `复核报告-DS-QA-355-独立复核-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-测试质量.md`，随后 `seal --tid DS-QA-355 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`；临时产物只放 `/tmp/qa355/`。
- 会话正文回报一行（结论 + 关键计数 + C-7 PASS/FAIL）。

*PM · 2026-12-27 · PM-1665 · 派单 DS-QA-355（R11）*
