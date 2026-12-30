```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/three_read.py", "scripts/_pending_digest.py"]
  parallel_ok: true
```

# 派单：DS-DEV-740 · 骨架噪音治本（三读读③命名兼容 + 待转发清单 action_for）· 开发

> **单号** DS-DEV-740｜**索引** #769｜**派单回合** PM-1782（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P2｜**R11 适用**
> **施工基线** `master@953a4c45`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-740`
> **model_tier**：`strong`（判定逻辑改动 + 新单测）
> **来源**：策略线守门人 2026-12-30 跨线提报 `虚拟团队/流转/提报-PM-骨架噪音-三读读③命名口径与待转发清单误报-守门人.md`（SL-455，台账回合 SL-455；问题 1 最早于 SL-364 台账登记移交 PM）

## §一 任务目标与范围

**问题 1（三读 读③ 命名口径）**：`orchestrator/v1/three_read.py` 的 `read_artifacts`（`:572-604`）只按 `复核报告-*<被审单号>*` 匹配；策略线 R11 报告按 QA 单号命名（`复核报告-SL-QA-147-*`），故被审单 `SL-AR-041`（#5062，卡 `tasks/done/SL-AR-041.json`，索引「结案」）找不到报告 → `read③`（`:675-683`）判「索引「结案」但无 复核报告-*SL-AR-041*」→ 每 5 分钟 cron `advance` 判 `drift` HOLD。

**问题 2（待转发清单误报）**：`scripts/_pending_digest.py` 的 `action_for`（`:99-118`）：
- `check` 态 PENDING 文案硬编码「数据工程会话」，不按 role 映射（dev→开发会话）；
- 不看票盘 `_queue/claimed/<role>/`，已认领仍列「转发 PENDING」；
- `inbox` 分支不判 `state_map.STATE_COMPATIBLE_WORDS` 兼容，兼容态仍列「注册推进」。

**范围**：只动 `orchestrator/v1/three_read.py` 与 `scripts/_pending_digest.py`；不改 `queue_ticket.py`/`orchestrator.py`（另单 739）、不改 `data/`、不改 `纲领/`。

## §二 缺陷证据（三源可核）

**实证（SL-AR-041 / #5062）**：`state/history.jsonl` 2026-12-30 08:51:14Z 起持续记 `hold kind=drift`；`state/hold/SL-AR-041.md` 常驻，原因固定「读③ 索引「结案」但无 复核报告-*SL-AR-041*」。实物存在：`复核报告-SL-QA-147-龙虎榜席位历史回补口径裁定-测试质量.md`；关联件 `派单-SL-QA-147-独立复核-SL-AR-041-…-测试质量.md`、`结案评审-SL-AR-041-…-守门人.md`。

**实证（待转发清单误报）**：`SL-DEV-066`（#5093 · check）票 16:51:16 已被自动 dev 通道认领（`_queue/claimed/dev/SL-DEV-066.1.md`，claimant `pid-504103`），worktree 17:03 已建，仍列「转发 PENDING：…PENDING_SL-DEV-066.md → 数据工程会话」；`SL-DEV-065`（#5089 · inbox）已对齐仍列「注册推进」。

**代码事实（PM 独立复核确认）**：`read_artifacts` 仅按被审单号 `_tid_pat(tid)` 匹配 `复核报告-*.md`（`:574-585`）；`action_for` `check` 分支 :108 硬编码「数据工程会话」、:106 只查 `pending_files` 不查 `claimed/`、:117 `inbox` 分支不判兼容。

## §三 验收标准

**正例（交付方须给出证据：命令 + 输出）**：

| # | 验收项 | 期望行为 |
|---|---|---|
| C1 | 读③ 兼容 QA 单号命名 | 对 `done` 卡（如 SL-AR-041），`read_artifacts` 经 `派单-<QA号>-*<被审单号>*` 反解出 QA 号并计入该单 `reports` → 不再误判 drift HOLD |
| C2 | `action_for` role 映射 | `check`/`dev` 态按 role 映射会话名（dev→开发会话 / qa→测试/质量会话 / ar→架构会话 / pm→PM 会话），无硬编码 |
| C3 | `action_for` 已认领检测 | `check`/`dev` 态先查 `_queue/claimed/<role>/<tid>.*.md`，已认领不再出「转发 PENDING」，改出「等 DONE」或不列 |
| C4 | `action_for` inbox 兼容 | `inbox` 分支用 `state_map.STATE_COMPATIBLE_WORDS` 判兼容，兼容则不列「注册推进」 |
| C5 | 零回归 | 相关单测全过；已结案单（SL-AR-041）不再被 5 分钟 cron 判 drift |

**反例门槛（≥3 条，逐条给拒绝/告警证据）**：

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 报告按 QA 单号命名、被审单 `done`+索引「结案」 | 不判 drift HOLD；`reports` 计数 ≥1 |
| R2 | `check` 态已有 `claimed/<role>/<tid>.*.md` | 不列「转发 PENDING」 |
| R3 | `inbox` 态与索引兼容 | 不列「注册推进」 |
| R4 | 无缺陷场景（正常单） | 行为不变（零回归） |

**判定**：C1–C5 全过 + R1–R4 全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 约束

- 只改 `orchestrator/v1/three_read.py` 与 `scripts/_pending_digest.py`；禁改 `data/`、`orchestrator/v1/orchestrator.py`、`纲领/`、`config/`。
- 不得引入第三套复权口径、不得触碰生产库（只读 URI 之外禁写）。
- 不实现 SL-454（骨架并发，另单 DS-DEV-739）。

## §五 交付物与取件指纹（G-4 基线）

| 路径 | size | md5 |
|---|---|---|
| `orchestrator/v1/three_read.py` | 36838 | `de2e30de734124bc107bb9b821eb3ac5` |
| `scripts/_pending_digest.py` | 10622 | `0f9ae31d3aed8d97d6d5c2cc59112999` |

**基线**：`master@953a4c45`。交付时实算 MD5，不手抄。

## §六 验证命令

- `orchestrator/v1/tests/` 相关单测（`.venv/bin/python -m pytest orchestrator/v1/tests/ -q`）。
- 复现：对 `SL-AR-041` 跑 `advance --only SL-AR-041`，断言无 drift HOLD；对 `SL-DEV-066`/`SL-DEV-065` 跑待转发清单生成，断言无误报。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审。
- 不代替 PM 或用户批准扩围；SL-454 属另一单，不在本单修。

## §十 Git 结案提交锁定

归属线：系统线（结案人=PM）。开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交。
