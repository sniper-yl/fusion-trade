# 结案评审：DS-DEV-359（#701）+ DS-QA-343（#703）· M1/F-5 禁 PM 自动签 · PM

> **单**：DS-DEV-359（#701）｜**R11**：DS-QA-343（#703）
> **R11 报告**：`复核报告-DS-QA-343-独立复核-DS-DEV-359M1禁PM自动签-测试质量.md`（9,487B / MD5 `34fb0104be7ccd30ab6916c9e7c22bf3` / 20:51，结论 **PASS_WITH_CAVEAT**，7 列 Evidence Matrix E1–E5）
> **R11 回执**：`state/receipts/DONE_DS-QA-343.md`（1,328B / 20:51:57，`stage: test`、`status: done`）
> **结论**：**PASS_WITH_CAVEAT 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #701 暂缓（停投）｜#703 待复核 |
| 台账 | DEV-114 交付 → PM-1598 粗评PASS_WITH_CAVEAT → PM-1600 放行 R11 → 本回合结案 |
| 交付件 | 交付件 11,965B/`eb7fcef4e479`；patch 24,458B/`a13ed5eb83f6`；R11 报告 9,487B/`34fb0104be7c`；回执 1,328B |

## §二 PM 抽样亲核（自己重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| 1 | 取件指纹 | 交付件/patch MD5 与派单头一致；干净 worktree @ `f138601` `apply --check` rc=0、`apply` rc=0，解出物 **4/4 MD5 = 工作区** |
| 2 | M1 行为契约 | 定向 `test_dev359_fixes.py` **6 passed**（PM 亲跑）；生产实据 `state/pm_inbox/DS-QA-342.md`（654B）+ 本单两卡（各 658B）——M1 已在生产 cron 生效 |
| 3 | R3 不变式 | `wakeup.py` 内 `safeio.v1_write(` **count=1**（唯一写点）；未新增因子试验 |
| 4 | 全量回归 | `orchestrator/v1` 全量 **602 passed / 91 subtests（79.99s，PM 亲跑）**；R11 的 unittest 491 vs 484（同 5F+1E 环境预置缺口）方向一致，零新增失败 |
| 5 | R11 判据 | C1–C6/C8–C10 全过；C7 同意扩围 CAVEAT；C-3 未在报告内（回执路径缝隙由 PM 登记） |

## §三 CAVEAT 处置

- **C-1 扩围 4 文件 vs 白名单 2**：R11 逐 hunk 核对为**断言级改写 + 纯测试新增**（`test_wakeup.py` 2 处、`test_done_stage_352.py` 1 处，旧断言明文断言「pm+pm-review 会 spawn」即 M1 消灭的行为），无实现逻辑 → **接受，不返工**（同 PM-1598 判定）。
- **C-3 回执路径缝隙**：QA 会话把 DONE 写进 `state/receipts/`（非 `sessions/qa/`），`advance` 已正常收取（卡 `test` → `test-review`）→ 登记为路径缝隙（C-3 同族），**不阻断结案**。
- **C-4（新观察项，候选 C-16）**：`validate_evidence_matrix` 的 E3「行号 L<n> 须在正文行数内」规则误伤——报告 E5 行的 `（L305）` 实指 `wakeup.py:305`（代码行号），被当成报告正文行号 → `(False, ['证据矩阵引用行号 L305 超出正文行数 64'])`。**`sign close` 因此会被拒**，本单按既有兜底**走索引 sync 收口**；该误伤建议并入下一维护批次（根治：行号引用限定为「本文件行号」或改判据为「仅当 L<n> 前无文件前缀时」）。

## §四 结案动作

- 索引 #703 待复核 → **结案**；#701 暂缓 → **结案**；两卡 → **done**（QA 卡走索引 sync，不走 `sign close`，因 C-4 误伤）。
- **359 全链闭环**：派单 PM-1584 → 假交付判废 PM-1593 → 切片 M1 → 交付 DEV-114 → 粗评 PASS_WITH_CAVEAT PM-1598 → R11 PASS_WITH_CAVEAT DS-QA-343 → 结案 PM-1602/1603。
- **同批清理**：`/tmp/pm359chk`（干净 worktree）已 `remove --force`；QA 探针在 `/tmp/dsqa343_probe/`（结案同批删）。

*PM · 2026-12-24 · PM-1602/1603 · 结案评审 359+343*