# 结案评审：DS-DEV-357（返工）+ DS-QA-342 · D3 守卫时间口径 · PM

> **单**：DS-DEV-357（#696，返工）｜**R11**：DS-QA-342（#702）
> **R11 报告**：`复核报告-DS-QA-342-独立复核-DS-DEV-357返工D3守卫时间口径-测试质量.md`（5,248B / 12:13，结论 **PASS_WITH_CAVEAT（C-1 环境项）**，Evidence Matrix 7 行）
> **R11 回执**：`state/receipts/DONE_DS-QA-342.md`（在案）
> **返工交付**：`patch-DS-DEV-357-R7返工-D3守卫时间口径-开发.patch`（8,350B / 2 文件，已入主仓 commit `e633b9f`）
> **结论**：**PASS_WITH_CAVEAT 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #696 暂缓（停投）｜#702 待复核 |
| 台账 | DEV-112 返工交付 → PM-1585 粗评 PASS → PM-1586 放行 R11 → 本回合结案 |
| 交付件 | 返工 patch 8,350B（2 文件）；R11 报告 5,248B；回执在案 |

## §二 PM 抽样亲核（自己重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| 1 | 356 FAIL 缺陷是否根治（核心） | 用**真实卡 `pending_at`**（`DS-DEV-358.check = 1798067018.6435943`）直接调仓库现码：`_epoch_or_iso_threshold(epoch)` → `2026-12-23 23:03:38+00:00`；ISO `2026-12-24T00:00:00Z` → 正常；`None` → `None` → **两守卫阈值不再为 None** |
| 2 | 零扩围 | 在 `126e9bc` 干净 worktree 应用 R7 patch：仅 `wakeup.py`（+31/−2）+ `tests/test_dev357_fixes.py`；`manual_sign_required`/`pm_inbox`（359 的 F-5）在该 patch 中 0 命中 |
| 3 | 用例 | `orchestrator/v1` unittest **91 OK**；`tests/test_dev357_fixes.py` **16 OK**（新增 6 条覆盖 epoch/ISO 双口径） |
| 4 | 反例未破 | `parse_iso` 本体与其余 8 处调用未改；写入端 `time.time()` 未改 → 无第三套口径 |

## §三 CAVEAT 处置

- **C-1（R11 登记，不阻断）**：QA 环境全量 454 用例有 5 失败 + 1 error（缺 ZCode 宿主/pytest），失败点均在 `test_zcode_adapters` / `test_ds_dev_354_stage`，不在 patch 域；`test_dev357_fixes` 16/16 OK 已证明无回归。**处置：接受**，登记"宿主环境补跑全量留痕"为观察项（并入维护批次）。
- **过程缺陷（PM 侧）**：本卡在 `sign accept` 后被 index 暂缓解除流转中出现一次"卡片阶段与回执 stage 不符"（C-11），本回合以 `pending_at` 与 patch 域双重核对确认交付真实，未因流程瑕疵否定交付。

## §四 结案动作

1. 索引 #696 → **结案**、#702 → **结案**。
2. 卡片 `DS-DEV-357`、`DS-QA-342` → done。
3. 357 全链闭环：D1–D9 首版（#694/#695 结案）→ R11 FAIL（C4）→ R7 返工 → R11 PASS_WITH_CAVEAT → 结案。

*PM · 2026-12-24 · PM-1589 · 结案评审 DS-DEV-357 返工 + DS-QA-342*