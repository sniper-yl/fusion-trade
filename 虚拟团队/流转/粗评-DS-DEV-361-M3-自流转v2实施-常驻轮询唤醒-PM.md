# 粗评：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· M3 返工 · PM

> **单号** DS-DEV-361｜**索引** #706｜**评审回合** PM-1620（2026-12-26）
> **交付件** `虚拟团队/流转/交付-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-开发.md`（11,162 B / MD5 `c8d59506c6e3f215067740f308fe042f`）
> **patch** `虚拟团队/流转/patch-DS-DEV-361-M3-自流转v2实施-开发.patch`（34,270 B / MD5 `44c3854aa811e1e0d522d433a5f5b13a`，7 文件 / +439 −27）
> **回执** `虚拟团队/流转/DONE_DS-DEV-361.md`（`stage: dev` / `status: done`）
> **基线** `197ca8c`（master HEAD）
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #706 **执行中**（PM-1619 修复 PM-1617 未落索引的漂移：暂缓→执行中） |
| 台账 | PM-1597 派单 → PM-1609/1610/1611 退回链 → PM-1617 恢复执行中 → PM-1619 通道热修复 + 端到端实证 → 本回合粗评 |
| 交付件 | 交付 11,162 B / patch 34,270 B / DONE 251 B，四件齐（票 `_queue/outbox/DS-DEV-361.2/`） |

## §二 亲核（PM 独立，不采信自述）

| 项 | 命令 | 实测 | 判定 |
|---|---|---|---|
| patch 可应用 | `git worktree add --detach /tmp/dev361_verify HEAD` + `git apply --check` | **rc=0**（clean HEAD 全部 7 文件应用成功） | ✓ |
| patch 内容 | `diff` 应用后文件 vs 主仓工作区 | `queue_monitor.py` / `agents.yaml` / `test_dev361_unit.py` **逐字节相同** | ✓ |
| 矩阵机检 | `validate_evidence_matrix(交付件路径)` | **`(True, [])`** | ✓ |
| E1–E8 指纹 | `md5sum _evidence/DS-DEV-361/*` | 6 个日志文件 MD5 与交付表 E2–E8 **逐项一致** | ✓ |
| 定向测试 | `pytest test_dev361_unit.py + test_adapters.py + test_dev357_fixes.py + test_done_stage_352.py + test_zcode_adapters.py`（clean worktree） | **131 passed in 21.84s**（含 W7 端到端） | ✓ |
| 全量测试 | `pytest -q`（`orchestrator/v1`，主仓 venv） | **617 passed / 91 subtests passed / 0 failed**；交付 E6 在其自建副本 `/tmp/dev361_head2`（非 git worktree）为 **526 passed / 89 subtests / 0 failed** —— 两者**均 0 failed**，主仓多出 91 条系测试集环境差异（副本非当前 HEAD 的干净快照） | ✓ |
| M3-1 两红 | E4 摘要（`two_red_fixed.log`） | `test_done_stage_352` 4 用例 + `test_zcode_adapters` 10 用例 **OK**；`guardian`/`supervisor` 断言钉死 `zcode_app` 链首 | ✓ |
| §十五 X6 | `grep -n '<你的角色>' scripts/queue_monitor.py` | **0 命中**；`msg_poll("qa")` 含 `claim --role qa` | ✓ |
| 端到端 | `queue_monitor --poll-cooldown-s 1800` 真跑 | `poll_sent role=dev channel=zcode_oneshot`（10:15:54）→ dev 领票（10:16:12）→ worker 交付 | ✓ |

## §三 结论

**PASS_WITH_CAVEAT**。交付四件齐、patch 可应用、内容与工作区逐字节一致、定向 131 + 全量 617（主仓）/526（交付副本）测试**均 0 failed**、X6 占位符 0 命中、端到端真跑通。

**关键背景（PM 说明）**：本交付的 seal 机械体检曾判 `patch 可应用（基线 --check）` 失败并移入 `bad/`。经 PM 复核，该失败系 **seal 在脏工作区跑 `git apply --check`**（工作区已含 PM 热修复的同一批改动）导致的**假阴性**；在 clean HEAD worktree 上 `git apply --check` **rc=0**，patch 内容有效。交付本身无缺陷。

## §四 CAVEAT

- **C-1（文档笔误，不阻断）**：交付 §十.1 称 W7 端到端在 `orchestrator/v1/tests/`，实测在 `scripts/test_dev361_unit.py:415-461`（同属交付 patch，功能与证据均有效）。
- **C-2（机制，不阻断交付，转机制单）**：seal 的 `patch 可应用` 检查在脏工作区跑 `git apply --check`，当工作区已含同一批改动时恒假阴性。建议后续把 seal 的检查改为 clean baseline worktree（或在 `EVIDENCE_GATE_SINCE` 机制内处理）。
- **C-3（数字口径，不阻断）**：交付 E6 称「526 passed」，系其自建副本 `/tmp/dev361_head2`（非 git worktree）跑得；PM 在主仓 `orchestrator/v1` 独立复跑为 **617 passed / 91 subtests / 0 failed**。两者**均 0 failed**，差异系测试集快照不同，不构成回归；建议交付数字注明运行环境与 collect 数。

## §五 后续动作

1. 放行 R11 独立复核（另行派单，QA 承接）。
2. R11 通过后结案：patch 入主仓 → 7 文件入库 → 索引 #706 待复核/复核通过 → 结案。
3. 热修复（PM-1619）随本单正式入库（勿只合 `agents.yaml`）。
4. 加防回归：worker 开工前禁 `git checkout -- scripts/queue_monitor.py`。
5. #707（DS-QA-345）继续暂缓至本单结案；#710（DS-DEV-363）补录索引行后放行。

*PM · 2026-12-26 · PM-1620 · 粗评 PASS_WITH_CAVEAT*
