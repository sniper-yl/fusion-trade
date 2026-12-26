# 粗评：DS-DEV-363 · 自流转过程可见（进度视图 + 活跃度 + 停滞提示）· PM

> **单号** DS-DEV-363｜**索引** #710｜**评审回合** PM-1626（2026-12-26）
> **交付件** `虚拟团队/流转/交付-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.md`（6,323 B / MD5 `b1109633f62db9486cc33295030091da`）
> **patch** `虚拟团队/流转/patch-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.patch`（40,668 B / MD5 `ed4a4e3ef1398020381a98f6b886122e`，2 文件 / +958 −0）
> **回执** `虚拟团队/流转/DONE_DS-DEV-363.md`（`stage: check` / `status: done`，13:01:38 盖章）
> **基线** `197ca8c`
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #710 **已派发**（PM-1623 放行） |
| 台账 | PM-1618 派单 → PM-1623 放行（暂缓→已派发）→ 本回合粗评 |
| 交付件 | 交付 6,323 B / patch 40,668 B / DONE 255 B；票 `_queue/outbox/DS-DEV-363.2/`（attempt=2）|

## §二 亲核（PM 独立，不采信自述）

| 项 | 命令 | 实测 | 判定 |
|---|---|---|---|
| **C-2 seal 修复首验** | `queue_monitor` seal 机械体检（13:01） | **seal 通过**（不再因脏工作区假阴性）；`_check_patch` 走 clean HEAD 归档校验 | ✓ |
| patch 可应用 | `git archive HEAD \| tar -x -C /tmp/arch363` + `git apply --check` | **rc=0**；`git apply` **rc=0** | ✓ |
| 改动范围 | `git apply --stat` | **仅 2 文件**：`scripts/task_progress.py`（671+）、`scripts/test_dev363_unit.py`（287+）；**未改** `queue_monitor.py`/`orchestrator/v1/*`/agents/纲领 | ✓ |
| 单测 | `/tmp/arch363` 跑 `scripts/test_dev363_unit.py` | **14 passed in 2.66s** | ✓ |
| 只读冒烟 | `task_progress.py --all --repo-root /tmp/arch363` | 正常输出 16 张在办单（card/index/hold/tickets/warnings） | ✓ |
| 矩阵机检 | `validate_evidence_matrix(交付件)` | **`(True, [])`** | ✓ |
| 证据指纹 | `md5sum _evidence/DS-DEV-363/*` | 8 件，`dev363_patch.patch` = `ed4a4e3e…` 与交付 patch 一致 | ✓ |
| 全量 0 新增失败 | E4 基线 vs 工作区：`grep ^FAILED` 两日志 sort + diff | **失败集完全相同**（同为 5 个 `test_zcode_adapters` 环境用例：e5_deliver_accepted / e6_approval_signal / e6_session_not_found_permanent / hold_after_delivery_max_is_bounded / hold_after_delivery_waits_for_idle）；基线 521 passed / 工作区 521 passed | ✓ |
| 主仓全量 | `pytest -q`（`orchestrator/v1`，主仓 361 patch 已入） | **617 passed / 91 subtests / 0 failed** | ✓ |

## §三 结论

**PASS_WITH_CAVEAT**。只新增 2 个只读文件、零改执行链路；patch clean HEAD 可应用；单测 14 全过；只读冒烟正常；证据矩阵机检通过；全量回归 **0 新增失败**。

**关键验证点达成**：这是 **PM-1622 C-2 修复（clean HEAD 归档校验）在真交付上的首次生效** —— 本单 seal 一次通过，未再出现 361 的「脏工作区假阴性 → 误移 bad/」重演。

## §四 CAVEAT

- **C-1（环境事实，不阻断）**：E4 基线/工作区两侧各有 **5 个 `test_zcode_adapters` 环境失败**（`alive=False` 干净 worktree 无运行时注册表），**两侧失败集完全相同**，属已知环境红，非本单引入。
- **C-2（交付口径提示）**：E4 日志写明 `521 passed / 5 failed`，与主仓 `617 passed / 0 failed` 口径不同（主仓含更多测试且运行时注册表就位）；两侧失败集 diff 为空是 0 新增失败的有效证据，建议后续交付把「失败集 diff」直接写进 §E4。

## §五 后续动作

1. 放行 R11 独立复核（另行派单）。
2. R11 通过后结案：patch 2 文件入主仓 → #710 结案。
3. 361 已结案（PM-1624/1625），本单与之文件域不相交。

*PM · 2026-12-26 · PM-1626 · 粗评 PASS_WITH_CAVEAT*