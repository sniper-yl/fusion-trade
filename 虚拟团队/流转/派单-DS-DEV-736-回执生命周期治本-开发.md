```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_ticket.py", "scripts/queue_monitor.py", "orchestrator/v1/tests/test_receipt_lifecycle.py"]
  parallel_ok: false
```

# 派单：DS-DEV-736 · 回执生命周期治本（SL-443 两件尾项 + SL-446 值班员机械退件绕过 05 §十二）· 开发

> **单号** DS-DEV-736｜**索引** #760｜**派单回合** PM-1763（立项暂缓）/ **PM-1766（并入 SL-446 + 补派单文件）**
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@<733 结案后 HEAD>`｜**施工 worktree** `.worktrees/DS-DEV-736`
> **model_tier**：`strong`
> **来源（两套验收标准同时可追溯，缺一不可）**：
> - **SL-443**（`虚拟团队/流转/提报-PM-SL-DEV-065-旧回执误收与同轮退件死信-守门人.md` §二）——**D1/D2 + R1–R5**
> - **SL-446**（`虚拟团队/流转/提报-PM-值班员机械退件绕过05形式补齐与seal重试-守门人.md` §四）——**D3 + C4**
> **前置（文件冲突）**：`scripts/queue_ticket.py` / `scripts/queue_monitor.py` 正被 **DS-DEV-733 attempt 2 在途改动**占用 → `parallel_ok: false`。**733 结案入库后本单才可施工**；届时 PM 以 `git show HEAD:<file>` 重取 §七 指纹并出票（PM-1766 已把 736 的派单文件、索引验收标准备齐，733 一结案即可派）。

## §一 任务目标与范围

修 `scripts/queue_ticket.py` / `scripts/queue_monitor.py` 的**回执生命周期**三处缺陷（三处同文件同域，合并一单治）：

| 编号 | 缺陷 | 来源 |
|---|---|---|
| **D1** | **seal 成功清同 attempt 失效退件/旧回执**：同单、同阶段、同 attempt 重新 seal 成功 → 已被取代的旧退件/旧回执退出活动盘（**保留审计**），当前有效回执**恰好消费一次**；重复处理不得再推进或再报旧死信 | SL-443 §二 C1 |
| **D2** | **防跨轮回执误收 + `route_skipped` 不得静默放行**：上一轮真实 DONE 与盖章接缝回执先后到达时，签回后再扫不得把旧回执当新交付、不得作废有效返工票；无法证明归属的旧回执不得推进；`route_skipped`（repo-root 缺失跳过 patch 校验）不得作为无交付/无 patch 校验的合法通道 | SL-443 §二 C2 / R3 |
| **D3** | **受理前机械门不得把纯形式项作为入 bad 依据 + 手写 DONE 不得一次失败即销票**：`queue_monitor.py:1289-1338` 路由机械体检对 E 表格式/表头命名（`MATRIX_HEADER`）、三必答字段名缺等**纯形式项**直接写 `bad/` + `unlink` claimed 票 + 卡停 `dev`+`await_done` HOLD，**05 §十二「纯形式由受理人补齐、不退回」在 seal 前被架空**；且手写 DONE（未跑 `seal`）绕过 `cmd_seal` 的「失败留 claimed 原地重试（3 次上限）」保护 | SL-446 §四 C1/C2 |

**范围**（三文件）：`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_receipt_lifecycle.py`（新，D1–D3 + 反例全覆盖）。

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
- **并行**：`parallel_ok: false`，**前置 DS-DEV-733 结案入库**；提交时逐一点名本单文件，禁 `git add .` / `git add -A`。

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

| 文件 | size（B） | MD5 |
|---|---|---|
| `scripts/queue_ticket.py` | 待取（733 结案后 HEAD 版本） | 待取 |
| `scripts/queue_monitor.py` | 待取（733 结案后 HEAD 版本） | 待取 |

> 两文件当前含 733 在途改动，**不得取工作区指纹**；733 结案入库后 PM 以 `git show HEAD:<file>` 重取并回填。

## §八 边界与验收口径（诚实标注）

- 仓库内可验证：C1–C6（pytest 实测）。
- 依赖：733 结案前本单暂缓施工（`parallel_ok: false`）；C2 的「手写 DONE 不自动判退」须在 733 C1 上线前后都可测（以现有 seal 语义为口径，不假设 733 已上线）。
- 若你认为边界不可接受，请在粗评/复核中明确，由 PM 升级用户裁定。

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-736-回执生命周期治本-开发.md` + 导出 patch |
| patch | `虚拟团队/流转/patch-DS-DEV-736-回执生命周期治本.patch` |
| 基线 | `master@<733 结案后 HEAD>` |
| 提交 | 仅本单文件，逐一点名；提交信息前缀 `PM-1766`；不夹带 733 在途改动 |
