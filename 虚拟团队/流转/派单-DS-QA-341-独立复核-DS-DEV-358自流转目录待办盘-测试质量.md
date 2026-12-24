# 复核单：DS-QA-341 · R11 独立复核 DS-DEV-358 自流转目录待办盘实现

> **单号**：DS-QA-341｜**索引**：#700｜**派发回合**：PM-1581｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**只读**：不写库、不改码、不 commit、不写真实 `_queue` 业务票）
> **被复核单**：DS-DEV-358（#699）｜**交付件**：`交付-DS-DEV-358-自流转目录待办盘实现-开发.md` + `patch-DS-DEV-358-…patch`（基线 `7561162`，6 文件）
> **上位协议（判据源）**：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md`

> ### ⚠️ 落盘硬要求（沿用 PM-1564）
> 1. 开工第一件事：先落报告骨架 `虚拟团队/流转/复核报告-DS-QA-341-独立复核-DS-DEV-358自流转目录待办盘-测试质量.md`（`## §〇 结论` 写 `TBD`），再跑探针；
> 2. 每完成一项 C 判据追加落盘一次，禁止攒到最后；
> 3. 收尾三查：报告非空 / `sessions/qa/DONE_DS-QA-341.md`（`stage: test`、`status: done`）/ §〇 结论已填；
> 4. 报告必含 `## Evidence Matrix` 七列表格。

---

## §一 判据 C1–C9

| # | 判据 | 复核方法 |
|---|---|---|
| C1 | 三件齐 + MD5 + patch 在 `7561162` 干净 worktree `apply --check`/`apply` rc=0（6 文件） | 独立 `md5sum` + 独立 worktree |
| C2 | **票生命周期**（协议 §二/§三）：`init→issue→claim→seal→return→claim(attempt=2)` 全链跑通；票字段齐全（tid/role/stage/priority/attempt/pointer/created_at） | 沙箱自跑（禁用真实 `_queue`） |
| C3 | **抢票唯一性**：两进程并发 `claim` 同一票 → 恰一个成功、另一个"无任务待命"；`claimed` 恰 1 份 | 并发探针 + 目录实测 |
| C4 | **租约与超时**：`lease_until` 过期回 `inbox`、记 `lease_expired`；**连续 3 次 → `bad/`**；不无限重排 | 改时间戳探针 3 轮 |
| C5 | **盖章 fail-closed**：六种缺陷（缺件/空文件/首行错/矩阵缺/patch 失败/回执 stage 写 `done`）全部 `seal rc≠0` 且**零 DONE**；合格件 `seal rc=0` 且 DONE `stage` = 票上阶段 | 六反例 + 一正例 |
| C6 | **值班员四件事与排序**：看待办起会话（不含单号）/超时回盘/收件盘体检→`pm_inbox` 六字段摘要/流水；P0 插队、同 P 级 FIFO、防饿死 3 次；并发上限 dev1/qa2/de1/ar1 | 自造 ticket 集合 + `--dry-run/--json` |
| C7 | **零误伤**：真实 `_queue` 只被 `init` 建空目录；`git status` 无 `_queue` 泄漏；监控**不写**索引/台账/卡片、不判 PASS/FAIL、不派单（读码 + grep） | 只在真实目录做 dry-run |
| C8 | **起会话边界**：`setsid` + `timeout`（dev/qa/de 3600、ar 1800）+ `--prompt`（**不含单号**）+ 从 env 读 `ZCODE_BIN`（缺 env 必须报错，不得静默降级 fs_queue） | 假 bin 探针 + 读码 |
| C9 | **零回归/零越权**：`orchestrator/v1` unittest 全绿（≥91）；禁改域（`wakeup.py`/`orchestrator.py`/`v1bridge.py`/`three_read.py`/`state_map.py`/纲领正文）零 diff | 独立复跑 + `git diff` |

## §二 必含章节

结论（PASS / FAIL / PASS_WITH_CAVEAT）· C1–C9 可复跑命令与输出 · 三必答声明 · `## Evidence Matrix` 七列（E1–E5）· 与协议 v1 §一–§十 的逐条对照（哪条落在哪个函数/参数）· CAVEAT 登记。

## §三 边界

- 只读：不改代码、不写库、不 commit、**不在真实 `_queue` 里发票/claim/seal**（只允许 `init` 建空目录 + dry-run）；
- 禁碰 `SL-*`、禁 R3、禁改索引/台账；
- 报告落点：`虚拟团队/流转/复核报告-DS-QA-341-独立复核-DS-DEV-358自流转目录待办盘-测试质量.md`；
- 回执：`sessions/qa/DONE_DS-QA-341.md`（`stage: test`）。

## §四 基线

- 工作区 `/home/super/workbuddy/fusion-trade`；基线 commit `7561162`；取证物建议 `/tmp/qa341r/`。

*PM · 2026-12-24 · PM-1581 · 派 R11 独立复核 DS-DEV-358（C1–C9）*