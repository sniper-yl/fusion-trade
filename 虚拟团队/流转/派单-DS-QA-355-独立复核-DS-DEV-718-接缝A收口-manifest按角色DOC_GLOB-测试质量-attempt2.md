# 派单 · DS-QA-355 · 独立复核 DS-DEV-718 接缝 A 收口（受理清单按角色 `DOC_GLOB`）· 测试质量 · **attempt 2（指纹已对齐）**

> **单号** DS-QA-355｜**索引** #728｜**派单回合** PM-1667（2026-12-27 20:30）· **attempt 2**
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-718（#723）attempt 1｜**基线** 施工 `9cd2fd0`（717 已入库）
> **前序**：PM-1665 粗评 PASS_WITH_CAVEAT + R7 就地修 C-2；**DS-QA-355 attempt 1（HOLD 停手）**——PM 按 attempt-1 报告 §二 三处登记误差已逐项回填，**本件（attempt 2）是唯一定版指纹源**。

## §零 归因说明（attempt-1 停手回报的三处误差，PM 逐项回填，**不改动 attempt-1 报告本体**）

| # | attempt-1 指出的不一致 | 实测现状（本件 §一 为准） | 回填 |
|---|---|---|---|
| 1 | 交付件：派单登记 4,530 B `fea9d3fe…`，磁盘 5,598 B `16b0424a…` | dev 会话 19:24 初版 2,857 B → 19:31 定稿 5,598 B（`fea9d3fe` 是 717 的 MD5，PM 19:45 登记错） | §一 第 2 项 = `16b0424a…` / 5,598 B |
| 2 | patch：派单登记 9,304 B `6f266ae4…`，磁盘 12,617 B `b695c0a4…` | 718 dev 19:30 初版 patch 9,304 B → 19:31 前定稿 12,617 B（含 717 hunk 重定稿消除 + C-2 测试自足化修正） | §一 第 3 项 = `b695c0a4…` / 12,617 B |
| 3 | 证据件：派单写「E1/E2/E3 三件 4,781 B」，磁盘 **E1–E5 五件 2,937 B** | dev 会话 19:28 采样 3 件 4,781 B → 19:31 前重排为 5 件 2,937 B；`_evidence/DS-DEV-718/` 现 5 件（E1–E5） | §一 第 5 项 = E1–E5 五件（逐件 size 已列） |

**C-2 修复归属**：PM 的 R7 就地修（`test_real_outbox_matches_reference` 非自足改 skip）**已包含在 `b695c0a4…` 定稿 patch 内**（dev 定稿时把 718 测试 + C-2 自足化一起重出）；`DS-DEV-718.2-r7/patch-…-R7.patch`（1,305 B `be3e08b3…`）为**说明性载体**，与定稿 patch 内容一致，**不单独 apply**。→ 718 入库口径 = **`b695c0a4…` 单 patch 全量**。

## §一 取件自检五要素（**attempt 2 定版指纹，先复算再开工，不符即停手回报**）

1. **单号**：`DS-QA-355` attempt **2**（票 `_queue/inbox/DS-QA-355.2.md`）；
2. **被复核件**：`_queue/outbox/DS-DEV-718.1/交付-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.md`（**5,598 B / `16b0424ab157b47e020e809023af84f8`**）；
3. **patch**：`_queue/outbox/DS-DEV-718.1/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.patch`（**12,617 B / `b695c0a412ce532e5fbd8f0b01c8d69b`**，2 文件：`scripts/queue_ticket.py` + 新建 `orchestrator/v1/tests/test_dev718_manifest_roles.py`）；
4. **回执**：`_queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md`（251 B / `e9676c8c161e1253754a83867e9554ff`）；
5. **证据件**：`虚拟团队/流转/_evidence/DS-DEV-718/E1-T18-1.txt`（703 B / `8f5d20d5782733452d96b7f1d9d29230`）/ `E2-T18-2.txt`（847 B / `4506e8432f3b8b9e95628d7018d22c74`）/ `E3-full-suite.txt`（973 B / `4058721459659b4f9c48c123546f404d`）/ `E4-patch-apply.txt`（322 B / `d19f6226761f2097e94f69d43a73148b`）/ `E5-outbox.txt`（92 B / `20a5a323d3c7f2284d4520400975b2c6`）——**五件**，逐件复算 MD5 与交付件 §四 表对拍；
   **R7 说明 patch**：`_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发-R7.patch`（**1,305 B / `be3e08b397b27efec9c278c49e9e1487`**，说明性，不 apply）。

> 三项指纹（被复核交付件 MD5 `16b0424a…` / 产物目录前缀 `DS-DEV-718.1` / 证据 5 件集合）任一不符 → 判「复核错单」，停手回报。

## §二 判据 C1–C8（逐条给 PASS/FAIL + 证据；attempt 2 范围 = 定稿 patch + 说明 R7）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE / 证据 5 件均存在，size 与交付件 §三 表一致 |
| C2 | 证据 MD5 复算 | E1–E5 逐件 `md5sum` 与交付件 §四 表逐行对拍（**5/5**） |
| C3 | patch 解出物 | 定稿 patch `+++` 两行 = `scripts/queue_ticket.py` + 新建 `test_dev718_manifest_roles.py`；在**干净 HEAD worktree**（`9cd2fd0`）`git apply --check` rc=0；**不得含 717 的 hunk**（grep `_session_done_path(role, tid, repo_root)` 应为 0） |
| C4 | T18-1 四角色收录 | 沙箱造 dev/qa/ar/de + 未知角色 outbox，`_artifact_manifest` 按 `DOC_GLOB` 收录正确（qa=复核报告、ar=裁定、dev/de=交付件+patch），无关文件排除 |
| C5 | T18-2 空转即拒 | 主交付件 0 匹配时 `check_delivery` 判失败并给原因，不写空清单 `[]` |
| C6 | 存量回归 | `test_dev716_seam_gates.py`、`test_dev717_repo_root_done.py`、`scripts/test_dev361_unit.py` 全绿；seal/DONE 行为不变 |
| C7 | **clean worktree 0 FAILED（C-2 自足化复核，必核）** | 在 clean worktree（无 `_queue`/`_evidence`）跑 `test_dev718_manifest_roles.py`：**0 FAILED（skip 可接受）**；且验证定稿 patch 里 `test_real_outbox_matches_reference` 已含 `_real_outbox_dirs()` 为空即 `pytest.skip` 的自足化修正（若缺 → C-7 FAIL，附最小改法 patch） |
| C8 | 报告格式 | 首行 `# 复核报告：DS-QA-355`；含 `## Evidence Matrix` 七列（size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；判 PASS_WITH_CAVEAT 时每条 CAVEAT 写明是否阻断结案 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-355.2/`，文件 `复核报告-DS-QA-355-R11独立复核-DS-DEV-718-接缝A收口-测试质量-attempt2.md`，随后 `seal --tid DS-QA-355 --role qa --repo-root /home/super/workbuddy/fusion-trade`（attempt 自动 =2）。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`；临时产物只放 `/tmp/qa355/`。
- 会话正文回报一行（结论 + 关键计数 + C-7 PASS/FAIL）。

*PM · 2026-12-27 · PM-1667 · 派单 DS-QA-355（R11 attempt 2，指纹定版）*
