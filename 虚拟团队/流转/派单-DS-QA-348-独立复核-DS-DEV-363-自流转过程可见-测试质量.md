# 复核单：DS-QA-348 · R11 独立复核 DS-DEV-363 自流转过程可见（进度视图 + 活跃度 + 停滞提示）

> **单号**：DS-QA-348｜**索引**：#712｜**派发回合**：PM-1627｜**派发角色**：PM（系统线）
> **承接角色**：测试/质量（QA）｜**性质**：R11 独立复核（**纯只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-363（#710）｜**交付件**：`交付-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.md`（MD5 `b1109633f62db9486cc33295030091da`，6,323 B）+ `patch-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.patch`（MD5 `ed4a4e3ef1398020381a98f6b886122e`，40,668 B，2 文件 / +958 −0）+ 回执 `DONE_DS-DEV-363.md`（`stage: check`、`status: done`）+ 台账 DEV 回合
> **基线**：patch 基线 = master HEAD `197ca8c`（PM 粗评已在 clean HEAD 归档 `git apply --check` rc=0）
> **粗评结论**：PASS_WITH_CAVEAT（PM-1626，`粗评-DS-DEV-363-自流转过程可见-进度视图与停滞提示-PM.md`）；**R11 须独立重跑，不得采信 PM/开发自述**

> ### ⚠️ 落盘硬要求
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-348-独立复核-DS-DEV-363-自流转过程可见-测试质量.md`（首行 `# 复核报告：DS-QA-348`）。
> 2. **取件自检五要素**：① 本单号 = DS-QA-348；② 交付件 MD5 = `b1109633…`；③ patch MD5 = `ed4a4e3e…`；④ 粗评件 PM-1626；⑤ 产物目录前缀 `DS-DEV-363`。任一不符 → 停手报 PM。
> 3. 复核**只读**：不写库、不改码、不 commit、不碰 `data/`。

## §一 复核判据（C1–C11）

| # | 判据 | 复核方式 |
|---|---|---|
| C1 | 交付四件齐（交付件/patch/DONE/台账回合）+ MD5 一致 | `md5sum` 对拍 |
| C2 | patch 可应用：clean HEAD worktree 或 `git archive` 上 `git apply --check` rc=0，应用后 2 文件与 outbox 声明一致 | `git archive HEAD \| tar -x` + `git apply` |
| C3 | K-1 禁改域：`data/` 0、`虚拟团队/纲领/` 0、`虚拟团队/agents/` 0、`scripts/queue_monitor.py` **0 改动**、`orchestrator/v1/*` **0 改动** | `git apply --stat` 仅 2 文件 |
| C4 | 三必答字面齐 | `grep` 三字段 |
| C5 | Evidence Matrix：字面 `## Evidence Matrix` + 7 列 | `validate_evidence_matrix` |
| C6 | 首行 `# 交付：DS-DEV-363 …` | `head -1` |
| C7 | E1–E4 可复现：独立重跑 `test_dev363_unit.py`（≥14 例）+ `task_progress.py --all` 只读冒烟 + 证据 MD5 对拍 | 重跑 + `md5sum` |
| C8 | 全量回归 0 新增失败：**失败集 diff 为空**（基线 vs 基线+patch） | 两 worktree 各跑 `pytest -q`，`grep ^FAILED` sort + diff |
| C9 | **只读性实证**：跑 `task_progress.py` 前后对卡片/索引/票盘/state 做快照比对，**零写入** | 快照 diff |
| C10 | outbox 一致性：outbox 交付件与主仓导出件 `cmp` 逐字节相等 | `cmp` |
| C11 | 受理闸门：卡片 `pm-review` + 五步子步齐 | 读卡片 JSON |

## §二 复核产出

- 报告落盘 `虚拟团队/流转/复核报告-DS-QA-348-独立复核-DS-DEV-363-自流转过程可见-测试质量.md`（首行 `# 复核报告：DS-QA-348`），含三必答、C1–C11 逐条、Evidence Matrix（7 列）、结论。
- 回执 `DONE_DS-QA-348.md`（`stage: check`、`status: done`）。

## §三 依据

- 派单 `派单-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.md`（§二 范围 / E1–E4）
- 粗评 `粗评-DS-DEV-363-自流转过程可见-进度视图与停滞提示-PM.md`（PM-1626）
- 结案评审 `结案评审-DS-DEV-361-DS-QA-347-自流转v2实施-常驻轮询唤醒-PM.md`（PM-1624，361 已结案）
- `纲领/01` §二 状态六词；`纲领/05` §四 R11 / §十 单号归属

*PM · 2026-12-26 · PM-1627 派发 R11*
