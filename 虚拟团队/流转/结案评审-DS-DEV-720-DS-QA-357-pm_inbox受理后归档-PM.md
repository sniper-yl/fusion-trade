# 结案评审：DS-DEV-720（#725）+ DS-QA-357（#730）· `pm_inbox` 受理后归档 · PM

> **单**：DS-DEV-720（#725）｜**R11**：DS-QA-357（#730）
> **R11 报告**：`_queue/outbox/DS-QA-357.1/复核报告-DS-QA-357-独立复核-DS-DEV-720-pm_inbox受理后归档-测试质量.md`（MD5 `e2eab26e31dbe3fe535c7030905cbd8f`，结论 **PASS_WITH_CAVEAT**，C1–C10 PASS / C11 CAVEAT 非阻断）
> **R11 回执**：DONE `f0bf264fb5584de7b4fdff78d1af3e8a`
> **交付件**：`_queue/outbox/DS-DEV-720.1/交付-DS-DEV-720-pm_inbox受理后归档-开发.md`（6,790 B / `77f6f303826f809e9ca40263c2a964ff`）
> **patch**：`patch-DS-DEV-720-pm_inbox受理后归档-开发.patch`（13,744 B / `8e5f1a115edc5872e654027b4e87098d`；2 文件）
> **结论**：**PASS_WITH_CAVEAT 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #725 **待复核**（PM-1671 粗评 PASS_WITH_CAVEAT）→ 本次 **结案**；#730 **已派发** → **结案** |
| 台账 | PM-1669 派批次二 → 20:32 领票 → 20:46 seal/受理；R11 PM-1671 派（20:52）→ 21:14 seal → 21:15 accepted |
| 交付件 | 6,790 B `77f6f303…`（与派单一致）；patch 13,744 B `8e5f1a11…`（与派单一致）；DONE `2c8324c6…` |

## §二 R11 结论（采信并复核）

- DS-QA-357 判 **PASS_WITH_CAVEAT**：C1 四件齐、C2 证据 MD5、C3 patch 解出物（新测 +179/−0 + `queue_monitor.py` +67/−1）、C4 受理即归档、C5 幂等、C6 零写库…C10 报告格式全 PASS。
- **PM 独立复核（本轮亲跑）**：
  - `/tmp/cl720`（clean HEAD `eb52d52`）`git apply` 13,744 B patch rc=0，落点 = `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`（新）+ `scripts/queue_monitor.py`（M）。
  - 同树 `pytest test_dev720_pm_inbox_archive.py` → **7 passed in 0.15s**。
  - 主仓 `scripts/queue_monitor.py` 与 clean 树 apply 结果差异 = **恰好 720 新增的两函数**（`_routed_attempt_any` / `_archive_pm_inbox`，+49 行左右）→ 说明主仓当前是 720 落码前的基线，patch 应用可复现、无夹带（`git diff` 无其他文件）。
  - 提交后须复核 `pm_inbox` 假提醒是否消失（T20-1 验收）：`_archive_pm_inbox` 落 `route_archive` 日志。

## §三 CAVEAT 处置（C-1 证据 E3 跳号）

| # | 内容 | 处置 |
|---|---|---|
| C-1 | 交付件 §四 登记 E1–E6 六行，目录只有 5 件独立 `证据-E*.txt`（无 `证据-E3-*`） | **非阻断，已定性**：QA-357 核实 **E3 证据物即 patch 文件本体**（`patch-…-开发.patch`，13,744 B / `8e5f1a11…`，size+MD5 与 E3 登记一致）。处置：交付件 §四 的 E3 行属性注记「产物路径 = patch 本体」；**不重派、不返工**，本评审记入此裁定 |

## §四 结案动作

1. 代码入库：`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`（点名提交）。
2. 交付件/patch/DONE/证据 5 件 + QA 报告复制到 `虚拟团队/流转/` 正式入库。
3. 索引 #725 / #730 → **结案**；台账本回合（PM-1676）。
4. 推送 `gitea master`。

*PM · 2026-12-27 · PM-1676 · 结案评审 DS-DEV-720 + DS-QA-357*
