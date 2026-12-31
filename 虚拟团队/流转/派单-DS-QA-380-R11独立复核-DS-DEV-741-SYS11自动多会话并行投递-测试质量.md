```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-741.1", ".worktrees/DS-DEV-741-R11", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-380 · R11 独立复核 DS-DEV-741（#773）SYS-11 自动多会话并行投递 · 测试质量

> **单号** DS-QA-380｜**索引** #774｜**派单回合** PM-1796（2026-12-31）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-741（#773，系统线）· attempt 1 交付（outbox `DS-DEV-741.1`；PM 受理+粗评 PASS PM-1796，`粗评-DS-DEV-741-SYS11自动多会话并行投递-PM.md`）
> **来源**：派单 `派单-DS-DEV-741-SYS11自动多会话并行投递-开发.md` §四 验收 C1–C9 + §五 反例 R1–R6；顾问规格 `顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §五
> **复核基线**：`master@a6e67e36` + patch `patch-DS-DEV-741-SYS11.patch`；独立 worktree `.worktrees/DS-DEV-741-R11`（已应用 patch）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #773 + board | PM 受理+粗评 PASS（PM-1796）→ r11 派发 → test（等 QA 报告） | PM 2026-12-31 |
| 独立 worktree | `git -C .worktrees/DS-DEV-741-R11 status --short` | patch 已应用（`scripts/queue_monitor.py` M、新增 `config/parallel_dispatch.yaml`、新增 `orchestrator/v1/tests/test_sys11_parallel_dispatch.py`） | PM 2026-12-31 |
| 解释器 | `.venv/bin/python -V` | 3.14.10 | PM 2026-12-31 |

## §一 复核范围

对 outbox `DS-DEV-741.1`（交付件/patch/sources/logs/repro）与 worktree `.worktrees/DS-DEV-741-R11`（基线 + patch）**独立重跑**，不采信开发/PM 自述。

**必核判据（对照派单 §四/§五）**：

| 编号 | 判据 | 复核要求 |
|---|---|---|
| C1 | 取件指纹 4/4 + 改动面 | 对 patch 与 sources/交付件逐件实算 MD5；禁改面（`model_health.py`/`config/model_health.yaml`/`conflict_check.py`/`queue_ticket.py`/`orchestrator.py`/`data/`/`纲领/`/台账/索引）零改动 |
| C2 | 上限配置化 | `config/parallel_dispatch.yaml` 给 `de 2/dev 2/qa 2/ar 1/pm 0/guardian 0/supervisor 0`；`pm/guardian/supervisor` 代码层硬编码恒 0（配 5 也无效） |
| C3 | 冲突判定接 SYS-10 | 调 `conflict_check.pair_conflict`；缺/非法块 fail-closed 不并行；冲突单不并行 |
| C4 | 熔断联动（SYS-9） | open 时该角色可投数=0；half_open 只 1 条探活；解除恢复 |
| C5 | 灰度默认关 | `enabled: false` 默认关零行为变化；`gray_roles: [qa]`（先 qa）；回滚=关开关；**不得自行扩围** |
| C6 | 冷却粒度 | 并行分支按 `poll\|role\|tid\|attempt` 逐票冷却；单飞路径 `poll_claimed_busy`/`poll_single_flight` 保留 |
| C7 | 可观测 | `poll_parallel` 日志含 role/claimed_live/limit/new_opened/inbox_count/skipped（limit/conflict/cooldown/gray_off/circuit） |
| C8 | claimant 唯一 | 未改 `queue_ticket.py`；并发认领同一票仅 1 个 claimant 成功（独立复跑并发测试） |
| C9 | **沙箱回放实测（硬门槛，不接受只读代码结论）** | 独立复跑 `repro_sys11.py`：①同角色 2 张不冲突单并行 polled ②冲突单不并行 ③上限=2 第 3 张 `skipped.limit` ④熔断 open 投递 0 ⑤灰度关 1 条对照 ⑥half_open 只 1 条 |

**反例门槛（逐条独立验证）**：R1 灰度关零变化、R2 上限=2 第 3 张不投、R3 冲突单不并行（write-write/write-read/同源/路径重叠/parallel_ok=false）、R4 熔断 0 投递、R5 并发认领单 claimant、R6 禁改面越界。

**独立回归**：隔离 worktree 全量 `.venv/bin/python -m pytest orchestrator/v1/tests/ -q`（记录 failed/passed 数，并说明与基线差异是否为环境性既有失败）；单测 `.venv/bin/python -m pytest orchestrator/v1/tests/test_sys11_parallel_dispatch.py -q`。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-741-SYS11自动多会话并行投递-开发.md` | 9067 | 1798692401 | `f1b7c8138d62f9f2b02d4984595b8b3e` |
| `虚拟团队/流转/patch-DS-DEV-741-SYS11.patch` | 39168 | 1798692343 | `0dd1c37c7e7d63550b20e40765e10418` |
| `.worktrees/DS-DEV-741-R11/scripts/queue_monitor.py` | 92444 | 1798692198 | `aca20aeaf9be5b9eaa8476b443660d7a` |
| `.worktrees/DS-DEV-741-R11/config/parallel_dispatch.yaml` | 1088 | 1798692198 | `6a4a1bf49f7f55cf90d946618223303d` |
| `.worktrees/DS-DEV-741-R11/orchestrator/v1/tests/test_sys11_parallel_dispatch.py` | 19446 | 1798692198 | `7fb22597efd05d81710a06bf22276667` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-741.1/repro_sys11.py` | 6732 | 1798691948 | `8233fce9a3084d15d61680ce24486460` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/replay_sys11.txt` | 5466 | 1798691978 | `22fe3b8d6b9a8b29059fef6fffe7e5f0` |

## §三 交付与结论口径

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-380-R11独立复核-DS-DEV-741-SYS11自动多会话并行投递-测试质量.md`（首行 `# 复核报告：DS-QA-380`；`## Evidence Matrix` 七列；三必答；结论段可识别 PASS/FAIL/BLOCK）。
- 结论必须含：C1–C9 逐条结果、R1–R6 逐条结果、独立回放证据（E 项）、全量回归数字、与基线的差异说明、R11 遗留项（如有）。
- 只读复核：不改 `scripts/`、`config/`、`data/`、纲领、台账、索引；证据落 `虚拟团队/流转/_evidence/DS-QA-380/`。

## §四 零越权边界

- 只做独立复核与报告，不判 gate、不签字放行、不改被复核代码；不得把开发自述当作独立证据。
- 不扩围、不改灰度开关（`enabled: false` 必须保持）。

## §五 Git 结案提交锁定

归属线：系统线（结案人=PM；预取结案编号以结案时水位为准）。QA 只交付复核报告，不提交业务代码。

*PM 派单 · 2026-12-31 · PM-1796 · DS-QA-380*
