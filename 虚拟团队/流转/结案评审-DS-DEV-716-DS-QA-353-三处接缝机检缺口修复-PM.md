# 结案评审：DS-DEV-716（#720）+ DS-QA-353（#721）· 三处接缝/机检缺口修复（A/B/C） · PM

> **单**：DS-DEV-716（#720）｜**R11**：DS-QA-353（#721）
> **R11 报告**：`复核报告-DS-QA-353-独立复核-DS-DEV-716-三处接缝机检缺口修复-测试质量.md`（11,379 B / MD5 `6a0c76788f92a3d3e7d977018e9d9004`，结论 **PASS_WITH_CAVEAT**）
> **R11 回执**：`_queue/outbox/DS-QA-353.1/DONE_DS-QA-353.md`（18:22 seal / 18:23 accepted）
> **交付件**：5,256 B / `396374b2c9d8b29e1f484779527b7aed`｜**patch**：29,016 B / `a9cdc14e27f9f7f858ae07f3809ac54c`（5 文件 / +376 −147）
> **基线** `bd122c5`
> **结论**：**PASS 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #720 **待复核**（PM-1654 粗评）｜#721 **已派发**（PM-1654 R11） |
| 台账 | PM-1653 派单 → DEV 72.2 交付 → PM-1654 粗评 PASS_WITH_CAVEAT + 派 R11 → QA 18:22 报告 / 18:23 accepted |
| 交付件 | `_queue/outbox/DS-DEV-716.1/` 三件齐 + `.accepted_manifest.json`（A 生效）；`_evidence/DS-DEV-716/T16-{1..5}.md` 5 件；流转副本同 MD5（正文 5,256 B 未动，R7 追加至 5,974 B） |
| R11 报告 | 11,379 B / `6a0c7678…`，结论 **PASS_WITH_CAVEAT**；证据 `_evidence/DS-QA-353/T16-{1..5}.md` 5 件 |

## §二 R11 结论（QA-353 独立重跑）

C1–C9 逐项独立重跑全部通过；A/B/C 三处修复均经独立探针确认有效，且 C 项有「基线空转」反证（修复前 `_check_matrix` 数据行被过滤导致校验空转，修复后 11/11 反例全抓）。零写库、零越权确认。

## §三 PM 抽样亲核

| # | 项目 | 结果 |
|---|---|---|
| 1 | 交付/patch 指纹复算 | `396374b2…` / `a9cdc14e…`，与 `.accepted_manifest.json` 及粗评转述数字一致 |
| 2 | 证据 E1–E5 | 5 件 MD5/size/mtime 逐件复算，与交付矩阵 5/5 相符 |
| 3 | clean HEAD apply | `/tmp/dev716clean`（`bd122c5`）`git apply --check` **rc=0** → apply rc=0 |
| 4 | **C8 双树回归（PM 自跑）** | tree A（`bd122c5`）`536 passed, 89 subtests`；tree B（+patch）`552 passed, 89 subtests`；两树 `^FAILED`/`^ERROR` 均为 **0** |
| 5 | 零写库 | `data/fusiontrader.db` mtime 仍 12-25 22:36、`store_str_minute_history.db` 仍 11-27 10:52 |
| 6 | B 接缝实效（亲验） | 已路由单幂等跳过 → PM 用 `_write_session_done('dev','DS-DEV-716','check')` 补写 `orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md`（18:26，220 B）；B 代码对新路由单生效（单测 4/4） |

## §四 CAVEAT 逐条处置

| # | 事项 | 处置 | 阻断 |
|---|---|---|---|
| C-1 | 交付件 §六 E3「输出摘要」写 `11 passed`，实测 `12 passed` | 已按 R7 归一口径在流转副本文末追加注记更正（正文前 5,256 B 未动，MD5 `396374b2…` 不变） | 否 |
| C-2 | B 补写用默认 `REPO_ROOT`，未透传 `route_round` 的 `repo_root` | 主仓运行无影响；登记为观察项，后续单加固 | 否 |
| C-3 | A 对非 dev 角色（qa/ar/de）的清单空转（DOC_GLOB 已存在，manifest 只收 `交付-*`/`patch-*`） | 登记为观察项，后续单加固 | 否 |
| C-4 | `sessions/dev/DONE_DS-DEV-716.md` 自述存在但实际被并行会话清理 | PM 已 18:26 补写；结案以 outbox 回执为准 | 否 |
| C-5 | 台账 DEV 72.2 回合含臆造语句 + 1 行 2,529 NUL 字节（既有污染，非本单引入） | 登记观察项，另单清洗台账；本单不改共享件正文 | 否 |

## §五 结案动作

1. **索引**：#720 **结案**｜#721 **结案**（`#720` 备注追加 PM-1654/PM-1655 链）；
2. **卡片**：DS-DEV-716 → done（索引 sync 收口）；DS-QA-353 索引 sync 收口；
3. **提交**（点名 add，禁 `git add .`）：`scripts/queue_ticket.py`（A/C）、`scripts/queue_monitor.py`（B）、`orchestrator/v1/tests/test_dev715_matrix_gate.py`（修）、`orchestrator/v1/tests/test_dev716_seam_gates.py`（新）、删除 `orchestrator/v1/sessions/dev/R11_DS-DEV-716.md`（并行会话臆造）、`orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md`（B 接缝）、流转四件（派单/粗评/交付/patch/R11 报告/DONE）、台账、索引、卡片；
4. 收尾清理 `/tmp/dev716a`、`/tmp/dev716clean`。

## §六 观察项（后续单，不阻断本单）

- B：`_session_done_path` 透传 `repo_root`（worktree 场景写错根）；
- A：manifest 收录面按角色 DOC_GLOB 扩展（qa/ar/de 不空转）；
- 台账清洗：DEV 72.2 臆造语句 + 2,529 NUL 行（C-5）。

*PM · 2026-12-27 · PM-1655 · 结案评审 PASS 接受*
