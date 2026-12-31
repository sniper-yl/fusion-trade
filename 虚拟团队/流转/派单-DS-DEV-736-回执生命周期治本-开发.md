```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_ticket.py", "scripts/queue_monitor.py", "orchestrator/v1/tests/test_receipt_lifecycle.py"]
  # PM-1801：原 false 唯一原因 733 在途；733 已结案 + 用户指令优先治本三件 → 改 true，由 SYS-10 按真实 workspace/表冲突互斥（与 742 的 queue_monitor.py/tests 重叠仍自动不并行）
  parallel_ok: true
```

> ⛔ **【作废·PM-1803】** 用户 2026-12-31 指令：开发环境六件由外部顾问准星承接、相关票作废，不走 PM 派单。**本派单文件仅留档，禁止任何会话/角色据此认领、施工、验收或重出票。**


# 派单：DS-DEV-736 · 回执生命周期治本（SL-443 两件尾项 + SL-446 值班员机械退件绕过 05 §十二）· 开发

> **单号** DS-DEV-736｜**索引** #760｜**派单回合** PM-1763（立项暂缓）/ PM-1766（并入 SL-446）/ **PM-1801（暂缓解除·立刻派发）**
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@998d9dfb`（PM-1801 派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-736`
> **model_tier**：`strong`
> **来源（两套验收标准同时可追溯，缺一不可）**：
> - **SL-443**（`虚拟团队/流转/提报-PM-SL-DEV-065-旧回执误收与同轮退件死信-守门人.md` §二）——**D1/D2 + R1–R5**
> - **SL-446**（`虚拟团队/流转/提报-PM-值班员机械退件绕过05形式补齐与seal重试-守门人.md` §四）——**D3 + C4**
> **前置（已满足，PM-1801 更新）**：DS-DEV-733（#752）**已结案入库**，文件占用前置消除；用户 2026-12-31 指令「DS-DEV-736 回执生命周期（暂缓解除，立刻派）」，本单为**优先治本三件第 1 顺位**。PM 已以 `git show HEAD:<file>` 重取 §七 取件指纹（基线 `998d9dfb`）并解除暂缓出票。`parallel_ok` 改为 `true`（原 false 仅因 733 在途），与在跑单 `DS-DEV-742` 在 `scripts/queue_monitor.py`、`orchestrator/v1/tests` 存在真实路径重叠 → SYS-10 `pair_conflict` 自动判定冲突，742 未出清前不并行投 736；742 出清后若仅 `SL-DEV-069.2`（路径无重叠）在跑则可并行。

## §一 任务目标与范围

修 `scripts/queue_ticket.py` / `scripts/queue_monitor.py` 的**回执生命周期**三处缺陷（三处同文件同域，合并一单治）：

| 编号 | 缺陷 | 来源 |
|---|---|---|
| **D1** | **seal 成功清同 attempt 失效退件/旧回执**：同单、同阶段、同 attempt 重新 seal 成功 → 已被取代的旧退件/旧回执退出活动盘（**保留审计**），当前有效回执**恰好消费一次**；重复处理不得再推进或再报旧死信 | SL-443 §二 C1 |
| **D2** | **防跨轮回执误收 + `route_skipped` 不得静默放行**：上一轮真实 DONE 与盖章接缝回执先后到达时，签回后再扫不得把旧回执当新交付、不得作废有效返工票；无法证明归属的旧回执不得推进；`route_skipped`（repo-root 缺失跳过 patch 校验）不得作为无交付/无 patch 校验的合法通道 | SL-443 §二 C2 / R3 |
| **D3** | **受理前机械门不得把纯形式项作为入 bad 依据 + 手写 DONE 不得一次失败即销票**：`queue_monitor.py:1289-1338` 路由机械体检对 E 表格式/表头命名（`MATRIX_HEADER`）、三必答字段名缺等**纯形式项**直接写 `bad/` + `unlink` claimed 票 + 卡停 `dev`+`await_done` HOLD，**05 §十二「纯形式由受理人补齐、不退回」在 seal 前被架空**；且手写 DONE（未跑 `seal`）绕过 `cmd_seal` 的「失败留 claimed 原地重试（3 次上限）」保护 | SL-446 §四 C1/C2 |

**范围**（三文件）：`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_receipt_lifecycle.py`（新，D1–D3 + 反例全覆盖）。

> **优先级与相邻单边界（PM-1801 补）**：本单为用户指定「优先治本三件」第 1 顺位（第 2 件 `DS-DEV-744` seal 前证据机检前置也改 `queue_ticket.py`，排在**本单结案后**施工；第 3 件 `DS-DEV-745` 分段验收进模板改 `dispatch_template.md` 第 3 顺位；`DS-DEV-738` 排第四仍暂缓）。**本单不提前实现 744 的 seal 前验收项覆盖/指纹实算比对**，仅在 C1 纯形式与实质红线划分上为 744 留出调用点。

**不在范围**：改 `queue_ticket.py`/`queue_monitor.py` 的既有 `lease`/`attempt`/`claimant` 语义（只加不重写）；改 `orchestrator/v1/v1bridge.py`（735 在办，如跨轮判据需触 v1bridge 则**停报 PM 协调顺序**）；改 `dispatch_template.md`/`纲领/*`/`data/`。

## §二 前两次漏洞（历史误判 → 本单硬化）

- **误判 A（SL-446）**：`SL-DEV-065.3` 12:41 手写 DONE 落 outbox、12:42:05 值班员路由体检 2 项纯形式不过（E 表表头不符 `MATRIX_HEADER`、三必答三字段名缺），其余 6 项（patch apply/K-1/回执等）全过 → 直接写 `bad/`、unlink claimed 票、卡停 `dev`+`await_done` HOLD，未经受理进死信；**05 §十二 受理人根本没机会补**。**硬化**：纯形式项不得作为入 bad 依据（D3/C1）。
- **误判 B（SL-443）**：`SL-DEV-065` 09:52:22 签回 dev 后，09:55:03 误收 08:30:04 第二轮盖章接缝回执；09:56:08 原票 `.3` 因 `off_state:pm-review` 作废（未认领、无第三轮封章，不计补交）。**硬化**：同 attempt 旧回执清活动盘（留审计）+ 跨轮不误收（D1/D2）。

## §三 验收门槛

### §三-A 正向门槛（必填）

- **C1（D3 · 纯形式项不入 bad）**：`queue_monitor.py` 路由机械体检（及它调用 `check_delivery` 的方式）与 `05 §十二` 衔接——**E 表格式/表头命名、三必答字段名缺、`解释器` 行缺/版本不符**等纯形式项**不得**作为入 `bad/` 依据；改为**提示受理人补齐/自动补正并留痕**（与 DS-DEV-734 C7 `form_precheck.py` 三档口径同源）；**实算 `mtime/size/MD5`、E1–E5 证据缺失等实质/证据红线仍硬拦**，不在放宽之列。
- **C2（D3 · 手写 DONE 不得一次失败即销票）**：无合法 `seal` 回执 / `.accepted_manifest.json` 的手写 DONE 不得触发 monitor「直接路由 + 一次失败即入 `bad/` 销票」；要么要求 monitor 复用 `seal` 的「失败保留 claimed 原地重试（3 次上限）」语义，要么对无封章产物**不自动判退并告警 PM**（二选一，写清并配单测）。
- **C3（D1 · 同 attempt 旧退件/旧回执清理）**：同单同阶段同 attempt 重新 seal 成功 → 已被取代的旧退件/旧回执退出活动盘且**保留审计**；当前有效回执恰好消费一次；重复处理不再推进、不再报旧死信；**反例**：封章失败、他单/他阶段/他轮次、封章后的有效新退件不得误清；不得按同名批量清盘、不得删历史证据。
- **C4（D2 · 跨轮不误收 + `route_skipped` 不放行）**：签回后再扫不得把旧回执当新交付、不得作废有效返工票；无法证明归属的旧回执不得推进；`route_skipped` 不得作为无交付/无 patch 校验的合法通道（fail-closed 或转「待人工核」告警，写清口径）。
- **C5（C4 计次口径）**：**纯形式退件不计入「同一验收项补交次数」**（以实质失败计次）；历史已入 `bad/` 的纯形式件不回溯改状态，但台账注明不计次（与策略线对 `SL-DEV-065.3` 的处理一致）。
- **C6（零回归 + 形式件）**：`orchestrator/v1/tests/` 与 `scripts/` 既有相关测试全绿，给出实测命令 + 通过数（至少 `test_codebuddy_wakeup_hardening.py`、`test_codebuddy_poll_channel.py`、`test_dev360_fixes.py`、`test_seal_patch_applied.py` 及新增 `test_receipt_lifecycle.py`）；交付件含精确 `## Evidence Matrix`（七列 + `解释器` 行）+ 三必答 + 数据口径段。

### §三-B 反例门槛（必填，≥5 条）

- **R1**：为让纯形式项「不退回」而放宽**实质/证据红线**（`mtime/size/MD5` 实算不符、E1–E5 证据缺失、patch 不可应用）→ 不得，仍硬拦。
- **R2**：为让手写 DONE 不销票而把 monitor 改成「任何失败都不入 bad」→ 不得；实质失败仍须入 bad/按既有流程。
- **R3**：D1 清理时按同名批量清盘、或删除历史证据（审计不可追溯）→ 不得。
- **R4**：D2 为「防误收」而放宽 mtime/归属判据（允许无法证明归属的旧回执推进）→ 不得。
- **R5**：改测试断言、skip/xfail 既有用例来凑绿 → 不得。

## §四 约束（禁改）

- **禁改**：`lease`/`attempt`/`claimant` 既有语义（只加不重写）；`dispatch_template.md`、`纲领/*`、`data/`、`orchestrator/v1/v1bridge.py`（735 在办，若需触 → 停报 PM）。
- **并行**：733 已结案入库（PM-1801 前置满足）；`parallel_ok: true`，但仍受 SYS-10 冲突判定与角色上限约束（与 `DS-DEV-742` 的 `queue_monitor.py`/tests 重叠 → 自动互斥排队）；提交时逐一点名本单文件，禁 `git add .` / `git add -A`。

## §五 交付物

1. `scripts/queue_ticket.py`（D1/D2）
2. `scripts/queue_monitor.py`（D3）
3. `orchestrator/v1/tests/test_receipt_lifecycle.py`（C1–C6 + R1–R5）
4. 交付件 `虚拟团队/流转/交付-DS-DEV-736-回执生命周期治本-开发.md`（含 §三 每条实测输出 + SL-443/SL-446 两套标准对照）
5. 导出 patch `虚拟团队/流转/patch-DS-DEV-736-回执生命周期治本.patch`

## §六 验证命令（交付件须逐条给实测输出）

```bash
cd /home/super/workbuddy/fusion-trade
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_receipt_lifecycle.py -q
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py orchestrator/v1/tests/test_codebuddy_poll_channel.py orchestrator/v1/tests/test_dev360_fixes.py orchestrator/v1/tests/test_seal_patch_applied.py -q
.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-736
```

## §七 取件指纹（G-4 基线；733 结案后以 HEAD 重取回填）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/queue_ticket.py` | 64347 | 1798704220 | `4b59dc0760ea6846debd4ed115495669` |
| `scripts/queue_monitor.py` | 92444 | 1798704220 | `aca20aeaf9be5b9eaa8476b443660d7a` |

> PM-1801 已用 `git show HEAD:<file>` 按 `master@998d9dfb` 重取回填（两文件均与主仓工作区一致，m/mtime 列为 HEAD commit 时间戳，G-4 核 size+MD5）。基线 `998d9dfb`（若开工前主仓有本单之外的新 commit，开发在 `.worktrees/DS-DEV-736` 以开工时最新 master 或上述基线起树并在交付件写明实际基线 commit 与正打 patch rc=0）。

## §八 边界与验收口径（诚实标注）

- 仓库内可验证：C1–C6（pytest 实测）。
- 前置：DS-DEV-733（#752）已结案入库，C1/C2/C3/C4 口径均以**已含 733（DS-DEV-733）与 DS-DEV-741 改动的主仓现行 `queue_ticket.py` / `queue_monitor.py`** 为基线；不得回退 733/741 已上线的 claimant 心跳判活、seal 退避、SYS-11 并行投递分支。
- 若你认为边界不可接受，请在粗评/复核中明确，由 PM 升级用户裁定。

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-736-回执生命周期治本-开发.md` + 导出 patch |
| patch | `虚拟团队/流转/patch-DS-DEV-736-回执生命周期治本.patch` |
| 基线 | `master@998d9dfb`（PM-1801 派单基线；交付件写实际施工基线 commit） |
| 提交 | 仅本单文件，逐一点名；提交信息前缀以结案时 PM 台账水位为准（原预取 PM-1766 已过，派单 PM-1801）；不夹带 733 在途改动 |
