```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-740.2", "虚拟团队/流转/_evidence/PM-1786-740-粗评", "虚拟团队/流转/粗评-DS-DEV-740-骨架噪音治本-PM.md", ".worktrees/DS-DEV-740-R11"]
  parallel_ok: true
```

# 派单：DS-QA-377 · R11 独立复核 DS-DEV-740（#769）骨架噪音治本（三读读③命名兼容 + 待转发清单 action_for）· 测试质量

> **单号** DS-QA-377｜**索引** #770｜**派单回合** PM-1786（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-740（#769，系统线）· attempt 2 交付（outbox `DS-DEV-740.2`，seal 23:07；PM 粗评通过 PM-1786，`粗评-DS-DEV-740-骨架噪音治本-PM.md`）
> **来源**：`提报-SL-455-骨架噪音-三读读③命名与待转发清单.md`（守门人提报，PM-1782 立单）+ 派单 §三 C1–C5 + R1–R4

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #769 + `orchestrator.py show` | PM 受理通过 + 粗评 PASS（PM-1786）→ 已 r11 派发 → test（等 QA 报告） | PM 2026-12-30 |
| 施工基线 | `git log -1 953a4c45` | `953a4c45`（PM-1780） | PM 2026-12-30 |
| 独立 worktree 状态 | `git -C .worktrees/DS-DEV-740-R11 status --short` | patch 已应用（`three_read.py` M、`_pending_digest.py` M、`test_dev740_skeleton_noise.py` ??）；3 文件 md5 见 §二 | PM 2026-12-30 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | `3.14.10` | PM 2026-12-30 |

## §一 复核范围与判据

对 `_queue/outbox/DS-DEV-740.2/`（交付件/patch/DONE/evidence 4 件）与 worktree `.worktrees/DS-DEV-740-R11`（基线 `953a4c45` + patch 应用后）独立重跑，**不采信开发/PM 自述**：

1. **C1**（读③ QA 号命名兼容）：`three_read.read_artifacts` 在「按被审单号直接匹配」之外，能由 `派单-<QA号>-*<被审单号>*` 反解 QA 号补入 reports（去重、仅收同含两号）；复现 `SL-AR-041` reports=1；原直接匹配路径与时序/污染字段口径不变。
2. **C2**（`_pending_digest.action_for` role 映射）：按单号段 role 映射会话名（无硬编码「数据工程会话」）。
3. **C3**（已认领判定）：查 `_queue/claimed/<role>/<tid>.*.md`，check/dev 已认领改出「等 DONE」。
4. **C4**（inbox 兼容词表）：用 `state_map` 兼容词表判兼容，兼容则不列「注册推进」。
5. **C5**（回归 + 观察项）：`test_three_read_077/078/085_shorthand/344` + `test_pending` + 新增 `test_dev740_skeleton_noise.py` 全绿；**记录**既有的 R11.1 亚秒时序倒挂（非本单引入，PM 裁定不在本单返工）。
6. **R1–R4**：零越界（仅 2 源 + 1 新增测试）、不碰 `data/`、不改 `纲领/`、不改票格式、不写台账/索引/流水、证据真实（实际运行输出，rc 非 0 无效）。

## §二 取件指纹（G-4，逐件实核）

| 路径 | size | md5 |
|---|---|---|
| `.worktrees/DS-DEV-740-R11/orchestrator/v1/three_read.py` | 37995 | `a22169797e4d91fdc8c23dabac9b9804` |
| `.worktrees/DS-DEV-740-R11/scripts/_pending_digest.py` | 13814 | `42625e636b67c878e9a955a8e82aca25` |
| `.worktrees/DS-DEV-740-R11/orchestrator/v1/tests/test_dev740_skeleton_noise.py` | 8040 | `9562ae786482d4074a5c802f38e2846c` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-740.2/交付-DS-DEV-740-骨架噪音治本-开发.md` | 8458 | `bce40179eb2a764beaf606d5e470aaf4` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-740.2/patch-DS-DEV-740-20261230.patch` | 17795 | `2ab3b76dfb78c3fda120e03a50af1722` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-740.2/DONE_DS-DEV-740.md` | 255 | `3de42bc30ecbfedadd4bd01b9c081ab8` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-740.2/evidence-DS-DEV-740-tests.log` | 194 | `48073d0ed28d9021ef503e5b17cd5d8d` |
| `虚拟团队/流转/粗评-DS-DEV-740-骨架噪音治本-PM.md` | 2312 | `4032ec7e9ac5ee716815b8bfe370549f` |

## §三-A 正向门槛（须全部 PASS）

- 独立重跑：`pytest orchestrator/v1/tests/test_three_read_077.py test_three_read_078.py test_three_read_085_shorthand.py test_three_read_344.py test_pending.py test_dev740_skeleton_noise.py` → 全绿（≥84 passed / 4 subtests）。
- 逐条复现 C1–C5：C1 `SL-AR-041` reports 命中、C2 无硬编码会话名、C3 已认领出「等 DONE」、C4 inbox 兼容词表、C5 记录非本单引入的亚秒倒挂。
- 零越界：改动仅 2 源 + 1 新增测试；`data/`、`纲领/`、票格式未触碰。

## §三-B 反例门槛（须给出 ≥3 条）

1. 反例 1：报告按 QA 号命名且被审单号出现在派单文件名 → `read_artifacts` 仍判「无 复核报告」（须由本 patch 消除）。
2. 反例 2：`_pending_digest.action_for` 对 `DS-DE-*` 单号硬编码「数据工程会话」或对已认领 check/dev 票仍报「注册推进」（须由本 patch 消除）。
3. 反例 3：inbox 分支把兼容词（如「结案/已派发」）误列「注册推进」（须由本 patch 消除）。
4. 反例 4：改动触及授权外文件（`data/`、`纲领/`、`orchestrator/v1/orchestrator.py` 等）→ FAIL。

## §五 执行约束

- 🐍 Python 一律 `.venv/bin/python`；禁裸 `python3`/`python`；禁升系统 Python。
- 证据文件须含实际运行输出（命令 + 输出 + rc），`rc` 非 0 的证据无效。
- 只读复核，不改源码；发现问题写报告。
- 报告须含 `## 结论`、`## Evidence Matrix`（七列表头）、三必答声明、解释器行。

## §六 交付物与取证

- `虚拟团队/流转/复核报告-DS-QA-377-R11独立复核-DS-DEV-740-骨架噪音治本-测试质量.md`
- `DONE_DS-QA-377.md`（`stage: check`、`status: done`）落 `_queue/outbox/DS-QA-377.1/`
- 证据目录 `虚拟团队/流转/_evidence/DS-QA-377/`

## §七 零越权边界

只读复核；不写台账/索引/流水；不碰 `data/`；不改 `纲领/`；不修改被复核单源码；worktree 用完不删（PM 结案时清）。

## §八 后续流程

交付 → PM 受理检查 → 结案评审（`sign close`）→ 结案。

## §九 依据

`虚拟团队/流转/派单-DS-DEV-740-骨架噪音治本-开发.md`（PM-1782）、`提报-SL-455-骨架噪音-三读读③命名与待转发清单.md`、`虚拟团队/纲领/05-公共条款.md` §四/§十二、§十三。

## §十 Git 结案提交锁定

| 字段 | 值 |
|---|---|
| 归属线 | 系统线（PM 入库） |
| 预取编号 | PM-1787 |
| 交付物边界 | 复核报告 + DONE + 证据目录（不进 `data/`） |
| 提交人 | PM（结案时） |

## §十一 派单三步 + 出票

① 派单件已落盘；② 索引 #770 状态列改「已派发」；③ `orchestrator.py create --index-row 770 --task-id DS-QA-377 --role QA --title "R11 独立复核 DS-DEV-740 骨架噪音治本"`；出票：`queue_ticket.py issue --tid DS-QA-377 --stage check --priority P1 --pointer ... --role qa --attempt 1 --by PM --title ...`。

*PM · 2026-12-30 · PM-1786*
