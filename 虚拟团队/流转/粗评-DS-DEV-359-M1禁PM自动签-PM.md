# 粗评：DS-DEV-359 · 自流转维护小单（切片 M1/F-5 PM 签字段零 spawn）· PM

> **单**：DS-DEV-359（#701，执行中→待复核）｜**回合**：PM-1598
> **交付**：交付件 `交付-DS-DEV-359-自流转维护小单-开发.md`（11,965B / MD5 `eb7fcef4e479`）+ `patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch`（24,458B / `a13ed5eb83f6`）+ 回执 `sessions/dev/DONE_DS-DEV-359.md`（`stage: dev`）+ 台账回合 **DEV-114**
> **结论**：**PASS_WITH_CAVEAT**（A1–A7 全过；C-1 扩围 4 文件 vs 白名单 2、C-2 台账预取号 DEV-110 未落盘，均接受）
> **放行**：**DS-QA-343（#703）**；#701 索引置「暂缓」停投（R11 由 #703 承载，同 #694/#696 先例）

---

## A. 流程 / 交付面（PM 独立重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| A1 | 受理闸门 | 卡 `pm-review`、`pm_step=review`（`accept` 已签）；`sign --step review` 前置齐备 |
| A2 | patch 可应用（干净基线） | 独立 worktree `/tmp/pm359chk` @ `HEAD`（`f138601`）：`apply --check` rc=0 → `apply` rc=0；解出物 **4/4 MD5 = 工作区**（wakeup.py `5f36c60a5dcd`、test_dev359_fixes.py `95f399658cc4`、test_wakeup.py `e89d11e64cc5`、test_done_stage_352.py 同值）——归属坐实 |
| A3 | **扩围检查** | patch **4 文件** vs 派单白名单 **2 文件**：`wakeup.py`（+101/−2）+ `tests/test_dev359_fixes.py`（+228/−0）；多出 `tests/test_wakeup.py`（+30/−5）、`tests/test_done_stage_352.py`（+14/−9）——均为**旧断言改写**（见 C-1） |
| A4 | 回归 | 定向 `pytest tests/test_dev359_fixes.py` → **6 passed**（PM 亲跑）；`orchestrator/v1` 全量 → **602 passed, 91 subtests passed in 79.99s**（PM 亲跑，零回归） |
| A5 | M1 实现合规 | `wakeup.py`：`PM_SIGN_STAGES=("pm-review","test-review")`、`PM_SIGN_ACTIONS`、`pm_manual_sign_request()`；`run()` 内 `role=="pm" and stage in PM_SIGN_STAGES` 短路 → 写 `state/pm_inbox/<单号>.md` + 记 `manual_sign_required`（`reason=pm_sign_not_automatable`）→ **不取链、不投递、不写 `delivered`、不入 `backoff/max_wakes`** |
| A6 | R3 不变式 | `wakeup.py` 内 `safeio.v1_write(` 出现 **1 次**（唯一写点）；未新增因子试验、未消耗 R3、未写库、未碰 `data/` |
| A7 | 生产实据 | `state/pm_inbox/DS-QA-342.md`（654B，12:20）字段与本单实现一致；**本单自身两张卡已被 M1 改写**：`DS-DEV-359.md`（658B，16:31）、`DS-DEV-360.md`（658B，17:35）——生产 cron 下 M1 已生效（PM 卡零投递、改写待签） |

## B. 代码面亲核（抽样）

- `git diff` 逐行看过 `wakeup.py`：短路在 `run()` 主循环内、位于取链之前；`pm_inbox` 写入走 `safeio.v1_write`（原子写）；幂等由「同拍重复不重复写」覆盖（test E2）。
- 测试 `test_dev359_fixes.py` 228 行：E1 四例（pm+pm-review / pm+test-review / 非 pm 角色 / 非签字段 stage）+ 幂等；断言的是**行为契约**（零 adapter 调用、pm_inbox 落盘、事件字段），不是实现细节。

## C. CAVEAT（接受，不阻断）

- **C-1 扩围 4 文件 vs 白名单 2**：多出 `test_wakeup.py`（2 处）、`test_done_stage_352.py`（1 处）旧断言改写。旧断言明文断言「pm + pm-review/test-review 会 spawn」——**正是 M1 要消灭的行为**，不改则回归不可能全绿。改动为断言级（无实现逻辑、无新行为），接受。
- **C-2 台账预取号未落盘**：PM-1584 预取 **DEV-110** 给 359，从未落盘；**DEV-111** 被 SL-DEV-062 占用（其回合注明 110 归 359）。实际交付回合 **DEV-114** 已在台账（本回合 PM-1598 补记预取号作废与顺延）。三源齐：台账 DEV-114 + 交付件 + 回执。

## D. 结论与处置

- **结论**：**PASS_WITH_CAVEAT**。M1 实现正确、生产实据吻合、零越权（未改 `scripts/`、未改 `v1bridge`/`orchestrator`/`state_map`、未判 gate、未写库）。
- **处置**：
  1. 放行 **DS-QA-343（#703）** 独立复核（判据：复用 DS-QA-340 C1–C10 + M1 专项：四例行为契约 + 幂等 + 零投递 + 不入 backoff + R3 不变式）；
  2. #701 索引置「**暂缓**」停投（R11 由 #703 承载，同 #694/#696 先例）；
  3. 359 四件套（wakeup.py + 3 测试文件）+ 交付件 + patch 随本批入主仓。

*PM · 2026-12-24 · PM-1598 · 粗评 DS-DEV-359 PASS_WITH_CAVEAT*