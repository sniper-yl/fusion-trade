# 复核单：DS-QA-347 · R11 独立复核 DS-DEV-361 M3 自流转 v2 实施（常驻轮询唤醒）

> **单号**：DS-QA-347｜**索引**：#711｜**派发回合**：PM-1621｜**派发角色**：PM（系统线）
> **承接角色**：测试/质量（QA）｜**性质**：R11 独立复核（**纯只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-361（#706）｜**交付件**：`交付-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-开发.md`（MD5 `c8d59506c6e3f215067740f308fe042f`，11,162 B）+ `patch-DS-DEV-361-M3-自流转v2实施-开发.patch`（MD5 `44c3854aa811e1e0d522d433a5f5b13a`，34,270 B，7 文件 / +439 −27）+ 回执 `DONE_DS-DEV-361.md`（`stage: dev`、`status: done`）+ 台账 DEV 回合
> **基线**：patch 基线 = `197ca8c91b72a6ea26aad142f218e2f751a070d7`（master HEAD，PM 粗评已独立 `git apply --check` clean worktree rc=0）
> **粗评结论**：PASS_WITH_CAVEAT（PM-1620，`粗评-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-PM.md`）；**R11 须独立重跑，不得采信 PM/开发自述**

> ### ⚠️ 落盘硬要求
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-347-独立复核-DS-DEV-361-M3-自流转v2实施-测试质量.md`（首行 `# 复核报告：DS-QA-347`），再开始复核；报告结论**不得**先写 PASS 再找证据。
> 2. **取件自检五要素**：① 读派单件确认本单号=DS-QA-347；② 读被复核交付件 MD5=`c8d59506…`；③ 读 patch MD5=`44c3854a…`；④ 读粗评件确认 PM-1620；⑤ 确认产物目录前缀 `DS-DEV-361`。任一不符 → 停手报 PM（防复核错单）。
> 3. 复核**只读**：不写库、不改码、不 commit、不碰 `data/`。

## §一 复核判据（C1–C11）

| # | 判据 | 复核方式 |
|---|---|---|
| C1 | 交付四件齐（交付件/patch/DONE/台账回合）+ MD5 一致 | `md5sum` 对拍交付表 |
| C2 | patch 可应用：clean HEAD worktree `git apply --check` rc=0；应用后 7 文件与主仓工作区逐字节相同 | `git worktree add --detach /tmp/qa347 HEAD` + `git apply` + `diff` |
| C3 | K-1 禁改域：`data/` 0 文件、`虚拟团队/纲领/` 0 文件、`虚拟团队/agents/` 0 文件 | `git diff --stat` 白名单比对 |
| C4 | 三必答（数据口径/指标来源/未成交未执行）字面齐 | `grep` 三字段 |
| C5 | Evidence Matrix：字面 `## Evidence Matrix` + 7 列（E 项/命令/输出摘要/产物路径/mtime/size/MD5） | `validate_evidence_matrix` |
| C6 | 首行 `# 交付：DS-DEV-361 …` | `head -1` |
| C7 | E1–E8 证据可复现：独立重跑 W7 端到端 + 定向单测；E2–E8 6 个日志 MD5 对拍 | `md5sum` + 重跑 |
| C8 | 全量回归：clean HEAD 基线 vs HEAD+patch，**0 新增失败** | 两 worktree 各跑 `pytest -q`，diff 失败集 |
| C9 | 越权/范围：patch 仅 7 文件（agents.yaml + 4 测试 + queue_monitor + test_dev361_unit） | `git apply --stat` |
| C10 | outbox 一致性：outbox 交付件/交付副本 `cmp` 逐字节相等 | `cmp` |
| C11 | 受理闸门：卡片 `pm-review` + `pm_step=review`（若适用） | 读卡片 JSON |

## §二 复核产出

- 报告落盘 `虚拟团队/流转/复核报告-DS-QA-347-独立复核-DS-DEV-361-M3-自流转v2实施-测试质量.md`（首行 `# 复核报告：DS-QA-347`）。
- 报告须含：三必答、判据逐条（C1–C11，PASS/FAIL/证据）、Evidence Matrix（7 列）、结论（PASS / PASS_WITH_CAVEAT / FAIL）。
- 回执 `DONE_DS-QA-347.md`（`stage: test`、`status: done`）。

## §三 依据

- 派单件 `派单-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（§十四 M3、§十五 MSG_POLL 角色化）
- 交付件 `交付-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-开发.md`
- 粗评件 `粗评-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-PM.md`（PM-1620，PASS_WITH_CAVEAT）
- `纲领/01` §二 状态六词；`纲领/05` §四 R11 / §十 单号归属；`纲领/03` §六 提交归属
- `fusiontrade-r11-redlines` 记忆：复核错单识别法、证据矩阵机检严格性、探针堆积根因

*PM · 2026-12-26 · PM-1621 派发 R11*
