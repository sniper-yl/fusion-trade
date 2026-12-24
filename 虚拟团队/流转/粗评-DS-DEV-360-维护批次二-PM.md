# 粗评：DS-DEV-360 · 自流转维护批次二（M2–M6 + C-11/C-13/C-14/C-15）· PM

> **单**：DS-DEV-360（#704，执行中→待复核）｜**回合**：PM-1598
> **交付**：交付件 `交付-DS-DEV-360-自流转维护批次二-开发.md`（10,859B / MD5 `5da6672afb90`）+ `patch-DS-DEV-360-自流转维护批次二-开发.patch`（56,496B / `48a9574d61d8`，7 文件）+ 回执 `sessions/dev/DONE_DS-DEV-360.md`（`stage: dev`）+ 台账回合 **DEV-113**
> **结论**：**PASS_WITH_CAVEAT**（M2–M6/C-11/C-13/C-14/C-15 逐项过；C-1 台账预取号 DEV-112 未落盘已补记；C-12 原验收判据不可满足，PM-1598 判据更正）
> **放行**：**DS-QA-344（#705）**；#704 索引置「暂缓」停投（R11 由 #705 承载）

---

## A. 流程 / 交付面（PM 独立重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| A1 | 受理闸门 | 卡 `pm-review`、`pm_step=review`（`accept` 已签） |
| A2 | 代码已入主仓 | 7 个 patch 文件 **全部 `git cat-file -e HEAD:<p>` 命中**（orchestrator.py / v1bridge.py / close_release.py / queue_monitor.py / queue_ticket.py / data_copy_sweep.py / test_dev360_fixes.py） |
| A3 | 工作区 == 已应用态 | `git apply -R --check <patch>` **rc=0**（反向干净）；patch 无坏行 `^+@@`（0 处） |
| A4 | 回归 | 定向 `pytest tests/test_dev360_fixes.py` → **30 passed**（PM 亲跑）；`orchestrator/v1` 全量 → **602 passed, 91 subtests passed in 79.99s**（PM 亲跑，零回归） |
| A5 | 白名单 | 派单白名单 = M2–M6 + C-12/C-13/C-14/C-15 的 7 个文件，**无越界**（未碰 `wakeup.py`——M1 属 #701，本单按派单 §三 排除） |

## B. 逐项亲核（抽样，非采信自述）

| 项 | 亲核点 | 实测 |
|---|---|---|
| M2 | `scripts/data_copy_sweep.py`（311 行） | `KEEP_N=2`、`KEEP_DAYS_DEFAULT=7`、dry-run 默认（不带 `--apply` 只打印）、`is_top_level_db()` 排除 `data/fusiontrader.db`/`store_str_minute_history.db`；grep 未引用路径才删 |
| M3 | `v1bridge.stage_carryover`（+60） | 「曾处阶段」语义：卡 dev + 回执 check → True；回执 test（从未处过）→ False；未来阶段 → False |
| M4 | K-1 禁改路径 | 守卫在 `safeio.FORBIDDEN_PATHS`（既有实现），本单只补测（`test_dev360_fixes.py:196`），未重写 |
| M5 | `queue_ticket.py` `expire` 租约校验 | 未到期拒绝 + `--force` 强回盘 + 坏值 `lease_unknown` 留痕 |
| M6 | `queue_monitor.py` `timed_out` 流水独立落盘 | 缺 `repo_root` fail-fast（C-15） |
| C-11 | `v1bridge.py:234` | 阶段映射按「曾处阶段」收取回执 |
| C-12 | `orchestrator.validate_evidence_matrix` | `_EVIDENCE_COLUMN_SYNONYMS` 同义集合；**真实 QA-342 报告** → `(False, ['证据矩阵表头缺列：命令、输出摘要、产物路径、mtime、size、MD5'])`；**七列样例** → `(True, [])`；**缺 MD5 样例** → `(False, ['证据矩阵表头缺列：MD5'])` |
| C-13 | `close_release._find_deliverable` | 改走 `accept_prefixes(role)` 单一源（QA 段认 `复核报告-`），不再另立口径 |
| C-14 | `orchestrator.validate_deliverable_head` | 首行角色分流：`复核报告-*` 认 `# 复核报告：<tid>`（与交付件口径分离） |
| C-15 | `queue_monitor` | 缺 `repo_root` → fail-fast（防把印章已过的好票判死进 bad） |

## C. CAVEAT（接受 / 判据更正）

- **C-1 台账预取号 DEV-112 未落盘**：PM-1594 预取 DEV-112，从未落盘；实际交付回合 **DEV-113** 已在台账（PM-1598 补记）。三源齐：台账 DEV-113 + 交付件 + 回执。
- **C-2（判据更正，非交付缺陷）**：派单 §二 C-12 原验收判据「用真实 QA-342 报告 → 通过」**不可满足**——该报告为 **5 列结构**（编号/验收项/方法/结果/证据），结构性缺 产物路径/mtime/size/MD5 四列（PM 亲跑 `validate_evidence_matrix(真实报告)` = False 证实）。同义词机制本身可用（七列样例 True / 缺 MD5 拒）。按 AR-134 先例，**原判据作废**，更正为：**七列样例过 / 缺任一语义列拒**；**前瞻规则：新 R11 报告一律七列 Evidence Matrix（E1–E5 行首恰为 E1…E5）**。R7 已落派单件 §七。

## D. 结论与处置

- **结论**：**PASS_WITH_CAVEAT**。7 项维护 + 4 项缺陷修复全部落地且已入 HEAD；零越界（未碰 `wakeup.py`、未判 gate、未写库、未碰 `data/`、未消耗 R3）。
- **处置**：
  1. 放行 **DS-QA-344（#705）** 独立复核（判据：M2–M6/C-11/C-13/C-14/C-15 逐项 + C-12 按 R7 更正后判据 + 全量零回归）；
  2. #704 索引置「**暂缓**」停投；
  3. **#706（DS-DEV-361）硬前置 = 本单 R11 通过并结案**，届时放行。

*PM · 2026-12-24 · PM-1598 · 粗评 DS-DEV-360 PASS_WITH_CAVEAT*