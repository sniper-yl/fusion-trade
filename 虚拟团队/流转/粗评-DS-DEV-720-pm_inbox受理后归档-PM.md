# 粗评：DS-DEV-720 · `pm_inbox` 受理后归档（修「PM 有 N 件待验收」假提醒）· PM

> **单号** DS-DEV-720｜**索引** #725｜**评审回合** PM-1671（2026-12-27 20:52）
> **交付件** `_queue/outbox/DS-DEV-720.1/交付-DS-DEV-720-pm_inbox受理后归档-开发.md`（6,790 B / `77f6f303826f809e9ca40263c2a964ff`）
> **patch** `patch-DS-DEV-720-pm_inbox受理后归档-开发.patch`（13,744 B / 2 文件：`scripts/queue_monitor.py` + 新建 `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`）
> **回执** `DONE_DS-DEV-720.md`（251 B）
> **基线** 派单 `9cd2fd0`；施工时 HEAD `1b836eb`
> **结论**：**PASS_WITH_CAVEAT**（C-1 证据跳号，非阻断）

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #725 **已派发**（PM-1669）→ **待复核** |
| 台账 | PM-1669 派单 → dev 20:32:36 领票 → 20:46 seal → 值班员受理「合格 []」→ `pm_inbox/DS-DEV-720.md` |
| 交付件 | 三件齐 + 证据 5 件（E1/E2/E4/E5/E6） |

## §二 PM 亲核（独立实跑）

| # | 亲核项 | 实测 |
|---|---|---|
| 1 | patch 文件域 | `+++` 两行 = `scripts/queue_monitor.py` + 新建测试，与白名单一致；无 `queue_ticket.py` 夹带（721 在改该文件） |
| 2 | clean HEAD 可应用 | `/tmp/dev720r`（HEAD `f2b6aff`）`git apply --check` rc=0、apply 成功 |
| 3 | 单测绿 | `/tmp/dev720r` 独立复跑 `test_dev720_pm_inbox_archive.py` + `test_dev716_seam_gates.py` = **15 passed** |
| 4 | 证据 MD5 复算 | E1/E2/E4/E5/E6 **5/5 一致**（size+MD5 逐件对拍） |
| 5 | 功能真做到 T20-1/2 | patch 内 `_accepted_tids` + 归档 `_accepted/` + `pm_pending` 只计未受理；单测覆盖幂等与不丢票 |

## §三 CAVEAT

| # | 内容 | 处置 |
|---|---|---|
| C-1 | 交付件 §四 登记 **E1–E6 六行**，但目录只有 **E1/E2/E4/E5/E6 五件**（E3 缺、跳号）——属证据件命名/登记不一致，非功能缺陷 | 非阻断；登记 R11 必核项（C-11）：确认 E3 是否应为 E4 重号、或交付件表格应改 5 行 |

## §四 结论

**PASS_WITH_CAVEAT**：C-1 非阻断。放行 R11（**DS-QA-357 / #730**，纯只读）。

*PM · 2026-12-27 · PM-1671 · 粗评 PASS_WITH_CAVEAT*
